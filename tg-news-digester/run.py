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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "posts/data-career-backstage-297-review.yaml")
    parser.add_argument("--settings", type=Path, default=ROOT / "settings/test-channel.example.json")
    parser.add_argument("--send", action="store_true", help="Send the accepted draft to the configured test channel")
    args = parser.parse_args(argv)
    try:
        config = json.loads(args.settings.read_text(encoding="utf-8"))
        env_name = config.get("chat_id_env")
        if not isinstance(env_name, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]*", env_name):
            raise ValueError("Invalid chat_id_env in test-channel settings")
        cache = Cache(args.cache)
        if args.send:
            bundle = cache.bundle()
            channel = os.environ.get(env_name, "").strip()
            if not re.fullmatch(r"-100[0-9]+", channel):
                raise ValueError(f"Set {env_name} to the private test channel's numeric -100… chat ID; an invite link is not a chat ID")
        else:
            state = cache.read()
            bundle = {"source": state["source"], "messages": state["current"]["messages"]}
        with tempfile.TemporaryDirectory(prefix="tg-run-") as directory:
            path = Path(directory) / "draft.json"
            path.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
            command = [str(path)]
            if args.send:
                command.extend(["--send", "--channel", channel])
            return publish.main(command)
    except (OSError, ValueError, AttributeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
