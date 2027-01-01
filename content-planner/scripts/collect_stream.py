#!/usr/bin/env python3
"""Collect article candidates for a stream from its public sources; print only the new ones.

Usage:
  collect_stream.py <stream>         # fetch, remember and print new candidates
  collect_stream.py <stream> --all   # print everything collected earlier, offline
"""
import argparse
import json
import os
import re
import sys
from html import unescape
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

import yaml

import content_plan

HREF = re.compile(r'href="(https?://[^"]+)"')


def text_of(markup):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def links_of(markup, skip_hosts):
    links = (unescape(link) for link in HREF.findall(markup))
    return list(dict.fromkeys(link for link in links if urlsplit(link).hostname not in skip_hosts))


def item(key, date, title, links, via):
    return {"key": key, "date": date, "title": title, "links": links, "via": via}


def parse_channel_page(page, skip_hosts):
    """Return [(post id 'channel/123', date, first line, external links)] for posts that have text."""
    posts = []
    for block in page.split('<div class="tgme_widget_message_wrap')[1:]:
        post = re.search(r'data-post="([^"]+)"', block)
        body = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', block, re.S)
        date = re.search(r'<time datetime="(\d{4}-\d\d-\d\d)[^"]*" class="time"', block)
        if post and body and date:
            title = text_of(re.split(r"<br\s*/?>", body.group(1))[0])
            posts.append((post.group(1), date.group(1), title, links_of(body.group(1), skip_hosts)))
    return posts


def collect_channel(source, cfg, fetch, seen):
    rules, skip = cfg["channel"], cfg["skip_hosts"]
    url, items = rules["page_url"].format(channel=source["channel"]), []
    for _ in range(rules["max_pages"]):
        page = fetch(url)
        ids = [int(number) for number in re.findall(r'data-post="[^"/]+/(\d+)"', page)]
        if not ids:
            raise ValueError(f"{url}: no posts found — no public preview or the markup changed")
        for post, date, title, links in parse_channel_page(page, skip):
            if post in seen or not links:
                continue
            originals = []
            for link in links:
                if urlsplit(link).hostname == rules["retelling_host"]:
                    originals += links_of(fetch(quote(link, safe=":/%?=&")), skip)
            links = list(dict.fromkeys([o for o in originals if o not in links] + links))
            items.append(item(post, date, title, links, rules["post_url"].format(post=post)))
        if f"{source['channel']}/{min(ids)}" in seen:
            break
        url = rules["older_url"].format(channel=source["channel"], before=min(ids))
    return items


def collect_radio_t(source, cfg, fetch, seen):
    rules, skip, items = cfg["radio_t"], cfg["skip_hosts"], []
    for show in json.loads(fetch(rules["episodes_url"].format(count=rules["count"]))):
        date, number = show["date"][:10], show["show_num"]
        for topic in re.findall(r"<li>(.*?)</li>", show["body"], re.S):
            for link in links_of(topic, skip):
                title = re.search(r"<a [^>]*>(.*?)</a>", topic, re.S).group(1)
                items.append(item(f"show:{link}", date, text_of(title), [link], show["url"]))
        log_url = rules["chat_log_url"].format(number=number)
        for classes, body in re.findall(
            r'<tr class="([^"]*)">.*?<td class="warning"[^>]*>(.*?)</td>', fetch(log_url), re.S
        ):
            if "bot" not in classes.split():  # the bot repeats show topics and listener topics
                for link in links_of(body, skip):
                    items.append(item(f"chat:{link}", date, text_of(body), [link], log_url))
    for page in json.loads(fetch(rules["topics_url"].format(count=rules["count"]))):
        votes = json.loads(fetch(rules["votes_url"].format(page=quote(page["url"], safe=""))))
        for comment in votes["comments"]:
            links = links_of(comment["text"], skip)
            if not comment["pid"] and links and comment["score"] >= rules["min_score"]:
                title = f"+{comment['score']} {text_of(comment['text'])}"
                items.append(item(f"topic:{comment['id']}", page["date"][:10], title, links, page["url"]))
    return list({i["key"]: i for i in items if i["key"] not in seen}.values())


COLLECTORS = {"channel": collect_channel, "radio_t": collect_radio_t}


def fetcher(cfg):
    def fetch(url):
        if urlsplit(url).scheme != "https":
            raise ValueError(f"refusing a non-https URL: {url}")
        request = Request(url, headers={"User-Agent": cfg["user_agent"]})
        try:
            with urlopen(request, timeout=cfg["timeout_seconds"]) as response:
                return response.read().decode("utf-8", errors="replace")
        except HTTPError as exc:
            if exc.code != 404:
                raise
            print(f"404, skipped: {url}", file=sys.stderr)  # one deleted page must not block the stream
            return ""
    return fetch


def update(stream, source, cfg, state_dir, fetch):
    """Collect new items and remember them; nothing is saved if a fetch fails, so a rerun retries."""
    path = state_dir / f"{stream}.json"
    known = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    new = COLLECTORS[source["kind"]](source, cfg, fetch, known)
    known.update({i["key"]: i for i in new})
    state_dir.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(known, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    return new


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("stream")
    cli.add_argument("--all", action="store_true", help="print the saved candidates without fetching")
    args = cli.parse_args()
    try:
        streams = content_plan.load_cfg()["streams"]
        if args.stream not in streams:
            raise ValueError(f"unknown stream '{args.stream}', expected one of {sorted(streams)}")
        cfg = yaml.safe_load(content_plan.CONFIG.read_text(encoding="utf-8"))["collector"]
        state_dir = content_plan.ROOT / cfg["state_dir"]
        if args.all:
            items = list(json.loads((state_dir / f"{args.stream}.json").read_text(encoding="utf-8")).values())
        else:
            items = update(args.stream, streams[args.stream]["collect"], cfg, state_dir, fetcher(cfg))
    except (ValueError, KeyError, OSError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    for i in sorted(items, key=lambda i: i["date"], reverse=True):
        print(f"- {i['date']} {i['title'][:160]}\n  {' '.join(i['links'])}\n  via {i['via']}")
    print(f"{len(items)} candidates", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
