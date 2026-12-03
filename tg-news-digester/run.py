#!/usr/bin/env python3
"""Preview the current review draft, or explicitly send its accepted version."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile

import publish
from review import Cache

ROOT = Path(__file__).resolve().parent


def local_settings(path, channel_key):
    """Read only the two supported literal assignments, without evaluating shell code."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as stream:
        lines = stream.readlines()
    values = {}
    for line in lines:
        match = re.fullmatch(r'\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*(?:\r?\n)?', line)
        if not match or match.group(1) not in {"TG_BOT_TOKEN", channel_key}:
            continue
        key, value = match.groups()
        if key in values:
            raise ValueError(f"Duplicate {key} in local .env")
        if len(value) >= 2 and value[0] in "\"'" and value[-1] == value[0]:
            value = value[1:-1]
        values[key] = value
    return values


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "posts/data-career-backstage-297-review.yaml")
    parser.add_argument("--settings", type=Path, default=ROOT / "settings/test-channel.example.json")
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--send", action="store_true", help="Send the accepted draft to the configured test channel")
    parser.add_argument("--unapproved-test", action="store_true", help="Send current draft to the test channel without acceptance")
    args = parser.parse_args(argv)
    if args.unapproved_test and not args.send:
        parser.error("--unapproved-test requires --send")
    try:
        config = json.loads(args.settings.read_text(encoding="utf-8"))
        env_name = config.get("chat_id_env")
        if not isinstance(env_name, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]*", env_name):
            raise ValueError("Invalid chat_id_env in test-channel settings")
        cache = Cache(args.cache)
        if args.send:
            if args.unapproved_test:
                state = cache.read()
                bundle = {"source": state["source"], "messages": state["current"]["messages"]}
            else:
                bundle = cache.bundle()
            settings = local_settings(args.env_file, env_name)
            channel = os.environ.get(env_name, settings.get(env_name, "")).strip()
            if not re.fullmatch(r"-100[0-9]+", channel):
                raise ValueError(f"Set {env_name} in the environment or .env to the confirmed private test channel's numeric -100… ID")
        else:
            state = cache.read()
            bundle = {"source": state["source"], "messages": state["current"]["messages"]}
        with tempfile.TemporaryDirectory(prefix="tg-run-") as directory:
            path = Path(directory) / "draft.json"
            path.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
            command = [str(path)]
            if args.send:
                command.extend(["--send", "--channel", channel])
            if not args.send or os.environ.get("TG_BOT_TOKEN") or not settings.get("TG_BOT_TOKEN"):
                return publish.main(command)
            # publisher reads its token from the environment; restore it immediately afterwards.
            previous_token = os.environ.get("TG_BOT_TOKEN")
            os.environ["TG_BOT_TOKEN"] = settings["TG_BOT_TOKEN"]
            try:
                return publish.main(command)
            finally:
                if previous_token is None:
                    del os.environ["TG_BOT_TOKEN"]
                else:
                    os.environ["TG_BOT_TOKEN"] = previous_token
    except (OSError, ValueError, AttributeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
