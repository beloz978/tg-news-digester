#!/usr/bin/env python3
"""Preview an editorial JSON bundle; publish only with --send (Python 3.10+)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from http.client import HTTPException
from html.parser import HTMLParser
from html import unescape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class PublishError(ValueError):
    """A user-facing error that must never contain a bot token."""


class MessageHTML(HTMLParser):
    """Validate the deliberately small HTML subset used by these posts."""

    ALLOWED = {"b", "i", "a", "code", "pre"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.stack: list[str] = []
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in self.ALLOWED:
            raise PublishError(f"Unsupported HTML tag: {tag}")
        if tag == "a":
            if len(attrs) != 1 or attrs[0][0] != "href":
                raise PublishError("Links require one href attribute")
            url = urlsplit(attrs[0][1] or "")
            if url.scheme != "https" or not url.hostname:
                raise PublishError("Links must use absolute HTTPS URLs")
            if "a" in self.stack:
                raise PublishError("Nested links are unsupported")
        elif attrs:
            raise PublishError(f"Attributes are unsupported on {tag}")
        if any(t in self.stack for t in ("code", "pre")):
            if not (self.stack[-1] == "pre" and tag == "code"):
                raise PublishError("Code blocks cannot contain formatting")
        elif tag in {"code", "pre"} and self.stack:
            raise PublishError("Code blocks cannot nest inside formatting")
        self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if not self.stack or self.stack.pop() != tag:
            raise PublishError(f"Unbalanced HTML tag: {tag}")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        raise PublishError("Use newlines instead of self-closing HTML tags")

    def handle_comment(self, data: str) -> None:
        raise PublishError("HTML comments are unsupported")

    def handle_decl(self, decl: str) -> None:
        raise PublishError("HTML declarations are unsupported")

    def handle_data(self, data: str) -> None:
        # Literal angle brackets should be escaped for Telegram's HTML parser.
        if any(char in data for char in "<>&"):
            raise PublishError("Escape literal angle brackets and ampersands")
        self.parts.append(data)

    def handle_entityref(self, name: str) -> None:
        if name not in {"lt", "gt", "amp", "quot"}:
            raise PublishError(f"Unsupported HTML entity: {name}")
        self.parts.append(unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        try:
            value = int(name[1:], 16) if name.startswith(("x", "X")) else int(name)
            if value == 0 or 0xD800 <= value <= 0xDFFF:
                raise ValueError
            self.parts.append(chr(value))
        except (ValueError, OverflowError):
            raise PublishError("Invalid numeric HTML entity") from None


def validate_message(text: str) -> int:
    parser = MessageHTML()
    parser.feed(text)
    parser.close()
    if parser.stack:
        raise PublishError("Unclosed HTML tags")
    rendered = "".join(parser.parts)
    # Conservative limit: count supplementary characters as two UTF-16 units.
    units = len(rendered.encode("utf-16-le")) // 2
    if not rendered.strip() or units > 4096:
        raise PublishError(f"Message must contain 1–4096 UTF-16 units, got {units}")
    return units


def load_messages(path: Path) -> list[str]:
    bundle = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(bundle, dict):
        raise PublishError("Post must be a JSON object")
    messages = bundle.get("messages")
    if not isinstance(messages, list) or not messages:
        raise PublishError("Post requires a nonempty messages array")
    for index, message in enumerate(messages, 1):
        if not isinstance(message, str):
            raise PublishError(f"Message {index} must be a string")
        try:
            validate_message(message)
        except ValueError as exc:
            raise PublishError(f"Message {index}: {exc}") from None
    return messages


def send_message(token: str, channel: str, text: str) -> int:
    payload = {
        "chat_id": channel,
        "text": text,
        "parse_mode": "HTML",
        "link_preview_options": {"is_disabled": True},
    }
    request = Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
    except HTTPError as exc:
        detail = f"Telegram returned HTTP {exc.code}."
        if exc.code == 429:
            try:
                retry_after = json.load(exc).get("parameters", {}).get("retry_after")
                if isinstance(retry_after, int) and retry_after > 0:
                    detail += f" Wait at least {retry_after} seconds."
            except (ValueError, AttributeError, OSError):
                pass
        # HTTPError/URLError strings can contain the URL, including the token.
        raise PublishError(detail + " No automatic retry was attempted; inspect the channel.") from None
    except (URLError, OSError, HTTPException, ValueError):
        raise PublishError(
            "Delivery was not confirmed. Inspect the channel before retrying; "
            "the message may already have been sent."
        ) from None
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise PublishError("Telegram did not confirm delivery. Inspect the channel.")
    sent = result.get("result")
    message_id = sent.get("message_id") if isinstance(sent, dict) else None
    if type(message_id) is not int:
        raise PublishError("No message_id returned. Inspect the channel before retrying.")
    return message_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("post", type=Path, help="JSON file with messages")
    parser.add_argument("--send", action="store_true", help="Actually publish to Telegram")
    parser.add_argument("--channel", help="@channel or -100...; defaults to TG_CHANNEL_ID")
    parser.add_argument("--start-at", type=int, default=1, help="Resume at this 1-based message")
    args = parser.parse_args(argv)
    try:
        messages = load_messages(args.post)  # Validate the entire series before any send.
        if not 1 <= args.start_at <= len(messages):
            raise PublishError("--start-at is outside this message series")
        if not args.send:
            for index in range(args.start_at, len(messages) + 1):
                print(f"--- {index}/{len(messages)} (HTML preview) ---")
                print(messages[index - 1])
            return 0
        token = os.environ.get("TG_BOT_TOKEN", "").strip()
        channel = (args.channel or os.environ.get("TG_CHANNEL_ID", "")).strip()
        if not token or not channel:
            raise PublishError("Set TG_BOT_TOKEN and TG_CHANNEL_ID (or --channel)")
        for index in range(args.start_at, len(messages) + 1):
            if index > args.start_at:
                time.sleep(1.1)
            try:
                message_id = send_message(token, channel, messages[index - 1])
            except PublishError as exc:
                raise PublishError(
                    f"Stopped at message {index}: {exc} "
                    f"After checking delivery, use --start-at N for the first unsent message."
                ) from None
            print(f"Sent {index}/{len(messages)}: message_id={message_id}", flush=True)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
