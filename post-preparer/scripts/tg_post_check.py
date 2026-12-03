#!/usr/bin/env python3
"""Check a draft drafts/<topic>/vN.md against Telegram length limits.

Usage:
  tg_post_check.py <draft.md>...   # exit 1 if any part is over the limit
  tg_post_check.py --hook          # PostToolUse hook: reads tool JSON on stdin, exit 2 to report back
"""
import json
import re
import sys
from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parent.parent / "config" / "config.yaml"


def load_cfg(path=CONFIG):
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    if "tg_post" not in cfg:
        raise ValueError(f"section 'tg_post' missing in {path}")
    return cfg["tg_post"]


def tg_len(text):
    # Telegram counts UTF-16 code units; markdown markers are counted too — conservative.
    return len(text.encode("utf-16-le")) // 2


def split_draft(text, cfg):
    """Return (post, comment|None): post = between 1st and 2nd separator, comment = section under comment_heading."""
    sections, cur = [], None
    for line in text.splitlines():
        if line.strip() == cfg["section_separator"]:
            if cur is not None:
                sections.append("\n".join(cur).strip())
            cur = []
        elif cur is not None:
            cur.append(line)
    if cur is not None:
        sections.append("\n".join(cur).strip())
    if not sections:
        raise ValueError(f"no '{cfg['section_separator']}' separators found")
    post = sections[0]
    comment = next(
        (s[len(cfg["comment_heading"]):].strip() for s in sections[1:] if s.startswith(cfg["comment_heading"])),
        None,
    )
    return post, comment


def check(text, cfg):
    """Return list of (part, length, limit, ok)."""
    post, comment = split_draft(text, cfg)
    rows = [("post", tg_len(post), cfg["max_chars"])]
    if comment is not None:
        rows.append(("comment", tg_len(comment), cfg["comment_max_chars"]))
    return [(p, n, lim, n <= lim) for p, n, lim in rows]


def report(path, rows):
    return "; ".join(f"{path}: {p} {n}/{lim}{'' if ok else ' OVER'}" for p, n, lim, ok in rows)


def main(argv):
    cfg = load_cfg()
    if argv == ["--hook"]:
        path = json.load(sys.stdin).get("tool_input", {}).get("file_path", "")
        if not re.search(cfg["draft_path_regex"], path):
            return 0
        rows = check(Path(path).read_text(encoding="utf-8"), cfg)
        if all(ok for *_, ok in rows):
            return 0
        print(f"Telegram limit exceeded — shorten or move lists to '{cfg['comment_heading']}': {report(path, rows)}",
              file=sys.stderr)
        return 2
    bad = False
    for path in argv:
        rows = check(Path(path).read_text(encoding="utf-8"), cfg)
        print(report(path, rows))
        bad |= not all(ok for *_, ok in rows)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
