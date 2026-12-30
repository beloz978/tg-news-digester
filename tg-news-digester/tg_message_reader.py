#!/usr/bin/env python3
"""Read one public Telegram post as Markdown, plain text, HTML, or JSON."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from html import escape, unescape
from html.parser import HTMLParser
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class ReaderError(ValueError):
    """A safe, user-facing fetch or extraction failure."""


@dataclass(frozen=True)
class Post:
    source_url: str
    channel: str
    message_id: int
    html: str


def parse_url(value: str) -> tuple[str, str, int]:
    try:
        parts = urlsplit(value)
        segments = parts.path.strip("/").split("/")
        if (parts.scheme != "https" or parts.hostname not in {"t.me", "www.t.me"}
                or parts.username or parts.password or len(segments) != 2
                or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{3,31}", segments[0])
                or not segments[1].isdigit() or parts.port):
            raise ValueError
        channel, raw_id = segments
        message_id = int(raw_id)
        if message_id <= 0:
            raise ValueError
    except (ValueError, AttributeError):
        raise ReaderError("Use a public post URL like https://t.me/channel_name/123") from None
    canonical = f"https://t.me/{channel}/{message_id}"
    return canonical, channel, message_id


class _MessageParser(HTMLParser):
    """Select a matching Telegram widget message and parse only its text node."""

    def __init__(self, channel: str, message_id: int) -> None:
        super().__init__(convert_charrefs=True)
        self.target = f"{channel}/{message_id}"
        self.depth = 0
        self.container_depth: int | None = None
        self.body_depth: int | None = None
        self.preview_depth: int | None = None
        self.matches = 0
        self.parts: list[str] = []
        self.stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.depth += 1
        attr = dict(attrs)
        classes = set((attr.get("class") or "").split())
        if self.container_depth is None and attr.get("data-post") == self.target:
            self.container_depth = self.depth
            self.matches += 1
        if self.container_depth is None:
            return
        if self.body_depth is None and "tgme_widget_message_text" in classes:
            self.body_depth = self.depth
            return
        if self.body_depth is None:
            return
        if self.preview_depth is None and ({"tgme_widget_message_link_preview", "tgme_widget_message_video_player"} & classes):
            self.preview_depth = self.depth
        if self.preview_depth is not None:
            return
        if tag == "br":
            self.parts.append("\n")
        elif tag in {"p", "div"} and self.parts:
            separator = "\n\n" if tag == "p" else "\n"
            if not self.parts[-1].endswith(separator):
                self.parts.append(separator)
        elif tag in {"b", "strong"}:
            self.parts.append("<strong>"); self.stack.append("</strong>")
        elif tag in {"i", "em"}:
            self.parts.append("<em>"); self.stack.append("</em>")
        elif tag in {"code", "pre"}:
            self.parts.append(f"<{tag}>"); self.stack.append(f"</{tag}>")
        elif tag == "a":
            href = attr.get("href") or ""
            if safe_link(href):
                self.parts.append(f'<a href="{escape(href, quote=True)}">'); self.stack.append("</a>")

    def handle_endtag(self, tag: str) -> None:
        if self.body_depth == self.depth:
            self.body_depth = None
        elif self.container_depth == self.depth:
            self.container_depth = None
            self.preview_depth = None
        elif self.preview_depth == self.depth:
            self.preview_depth = None
        elif self.body_depth is not None and self.preview_depth is None and self.stack:
            # HTMLParser has no parent stack; close formatting on corresponding tags.
            closing = {"b": "</strong>", "strong": "</strong>", "i": "</em>",
                       "em": "</em>", "code": "</code>", "pre": "</pre>", "a": "</a>"}.get(tag)
            if closing in self.stack:
                idx = len(self.stack) - 1 - self.stack[::-1].index(closing)
                self.parts.extend(self.stack[idx:])
                del self.stack[idx:]
        self.depth = max(0, self.depth - 1)

    def handle_data(self, data: str) -> None:
        if self.body_depth is not None and self.preview_depth is None:
            self.parts.append(escape(data, quote=False))


def safe_link(url: str) -> bool:
    try:
        parsed = urlsplit(unescape(url))
        return parsed.scheme in {"https", "http"} and bool(parsed.hostname) and not parsed.username
    except ValueError:
        return False


def extract(html_text: str, canonical: str, channel: str, message_id: int) -> Post:
    parser = _MessageParser(channel, message_id)
    try:
        parser.feed(html_text)
        parser.close()
    except Exception as exc:
        raise ReaderError("Telegram returned malformed post markup") from None
    if parser.matches == 0:
        raise ReaderError("Requested post is unavailable, deleted, or not present in the public page")
    if parser.matches != 1:
        raise ReaderError("Public page contains ambiguous copies of the requested post")
    if parser.body_depth is not None or parser.stack:
        raise ReaderError("Telegram returned malformed post markup")
    if not parser.parts:
        raise ReaderError("Requested post has no readable text or uses unsupported page markup")
    body = "".join(parser.parts).strip()
    body = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", body)
    return Post(canonical, channel, message_id, body)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = urlsplit(newurl).hostname
        if urlsplit(newurl).scheme != "https" or host not in {"t.me", "www.t.me", "telegram.me", "www.telegram.me"}:
            raise ReaderError("Telegram redirected outside its public site")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(canonical: str, channel: str, message_id: int) -> Post:
    url = f"https://t.me/s/{channel}/{message_id}"
    request = Request(url, headers={"User-Agent": "tg-message-reader/1.0", "Accept": "text/html"})
    try:
        with build_opener(_NoRedirect).open(request, timeout=12) as response:
            if response.status != 200:
                raise ReaderError(f"Telegram returned HTTP {response.status}")
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ReaderError("Telegram page exceeded the 2 MB limit")
            return extract(raw.decode("utf-8", errors="replace"), canonical, channel, message_id)
    except HTTPError as exc:
        if exc.code in {404, 410}:
            raise ReaderError("Requested post is unavailable or deleted") from None
        raise ReaderError(f"Telegram returned HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError):
        raise ReaderError("Could not fetch the public Telegram post") from None


def render(post: Post, fmt: str) -> str:
    body = post.html
    if fmt == "html":
        return body
    if fmt == "plain":
        return unescape(re.sub(r"</?(?:strong|em|code|pre|a)(?: [^>]*)?>", "", body).replace("<br>", ""))
    # HTML is the normalized safe intermediate; emit Telegram's inline formatting as Markdown.
    out = re.sub(r"<strong>(.*?)</strong>", r"**\1**", body, flags=re.S)
    out = re.sub(r"<em>(.*?)</em>", r"*\1*", out, flags=re.S)
    out = re.sub(r"<code>(.*?)</code>", r"`\1`", out, flags=re.S)
    out = re.sub(r'<a href="([^"]+)">(.*?)</a>', r"[\2](\1)", out, flags=re.S)
    out = re.sub(r"\]\(([^)]*)\)", lambda m: "](" + m.group(1).replace("(", "%28").replace(")", "%29") + ")", out)
    return unescape(out)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("url", help="direct public post URL")
    cli.add_argument("--format", choices=("markdown", "plain", "html", "json"), default="markdown")
    args = cli.parse_args(argv)
    try:
        canonical, channel, message_id = parse_url(args.url)
        post = fetch(canonical, channel, message_id)
        output = render(post, "markdown" if args.format == "json" else args.format)
        if args.format == "json":
            import json
            output = json.dumps({"source_url": post.source_url, "channel": post.channel,
                                 "message_id": post.message_id, "format": "markdown", "body": output}, ensure_ascii=False)
        print(output)
        return 0
    except ReaderError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
