#!/usr/bin/env python3
"""Pick a blog post for the daily LinkedIn draft cron.

Outputs a compact source packet for an agent to turn into a LinkedIn post.
Maintains light rotation state so the same post is not chosen repeatedly.

Configuration via environment variables:
  BLOG_FEED_URL      RSS feed URL (required if no search index)
  BLOG_SEARCH_URL    search.json URL (preferred; falls back to RSS)
  BLOG_SITE_NAME     short name for your site, used in state file name
  BLOG_STRIP_PATTERN optional regex pattern to strip from body text (site boilerplate)
  STATE_FILE         override the full state file path

Usage: blog-source.py [--no-state] [--max-chars N]
"""
from __future__ import annotations

import argparse
import html
import json
import os
import random
import re
import sys
import textwrap
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

FEED_URL = os.getenv("BLOG_FEED_URL", "https://example.com/feed.xml")
SEARCH_URL = os.getenv("BLOG_SEARCH_URL", "https://example.com/search.json")
SITE_NAME = os.getenv("BLOG_SITE_NAME", "my-blog")
STRIP_PATTERN = os.getenv("BLOG_STRIP_PATTERN", "")

_state_name = f"{SITE_NAME}-linkedin-draft-state.json"
STATE_PATH = Path(os.getenv("STATE_FILE", str(Path.home() / "clawd" / "data" / _state_name)))
USER_AGENT = f"blog-source/{SITE_NAME}"


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "nav", "footer", "header", "svg"}:
            self.skip_depth += 1
        if tag in {"p", "li", "h1", "h2", "h3", "blockquote", "br"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "nav", "footer", "header", "svg"} and self.skip_depth:
            self.skip_depth -= 1
        if tag in {"p", "li", "h1", "h2", "h3", "blockquote"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth:
            s = data.strip()
            if s:
                self.parts.append(s + " ")

    def text(self):
        raw = html.unescape("".join(self.parts))
        raw = re.sub(r"\n\s*\n+", "\n\n", raw)
        raw = re.sub(r"[ \t]+", " ", raw)
        return raw.strip()


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "ignore")


def strip_html(markup: str) -> str:
    parser = TextExtractor()
    parser.feed(markup or "")
    return parser.text()


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text())
    except Exception:
        return {"used_urls": []}


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True))
    tmp.replace(STATE_PATH)


def parse_search_index() -> list[dict]:
    """Use the site's search index when available; it has real post bodies."""
    data = json.loads(fetch(SEARCH_URL))
    items = []
    for row in data:
        title = (row.get("title") or "").strip()
        link = (row.get("url") or "").strip()
        content = strip_html(row.get("content") or "")
        typ = row.get("type") or ""
        if not title or not link:
            continue
        if typ != "posts":
            continue
        if len(content) < 280 or content.lower().strip() in {"view the original content"}:
            continue
        items.append({
            "title": title,
            "url": link,
            "pubDate": row.get("date", ""),
            "content": content,
            "type": typ,
            "tags": row.get("tags", ""),
            "categories": row.get("categories", ""),
        })
    items.sort(key=lambda x: x.get("pubDate", ""), reverse=True)
    return items


def parse_feed() -> list[dict]:
    root = ET.fromstring(fetch(FEED_URL))
    channel = root.find("channel")
    if channel is None:
        raise RuntimeError("No RSS channel found")
    items = []
    for item in channel.findall("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        desc = strip_html(item.findtext("description") or "")
        if title and link and len(desc) >= 280:
            items.append({"title": title, "url": link, "pubDate": pub, "content": desc})
    return items


def load_items() -> list[dict]:
    try:
        items = parse_search_index()
        if items:
            return items
    except Exception as e:
        print(f"WARN: search index unavailable, falling back to RSS: {e}", file=sys.stderr)
    return parse_feed()


def choose(items: list[dict], state: dict, no_state: bool = False) -> dict:
    used = set(state.get("used_urls", [])) if not no_state else set()
    pool = [i for i in items if i["url"] not in used]
    if not pool:
        pool = items
        if not no_state:
            state["used_urls"] = []
    pool = pool[:80]
    return random.choice(pool)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-state", action="store_true", help="Do not read/write rotation state")
    ap.add_argument("--max-chars", type=int, default=4000)
    args = ap.parse_args()

    state = load_state()
    items = load_items()
    if not items:
        raise RuntimeError(f"No usable posts found at {FEED_URL}")
    picked = choose(items, state, args.no_state)

    page_text = picked.get("content") or ""
    if STRIP_PATTERN:
        page_text = re.sub(STRIP_PATTERN, "", page_text)
    page_text = re.sub(r"\s+", " ", page_text).strip()
    excerpt = textwrap.shorten(page_text, width=args.max_chars, placeholder=" …")

    packet = {
        "selected_at": datetime.now(timezone.utc).isoformat(),
        "source": SITE_NAME,
        "title": picked["title"],
        "url": picked["url"],
        "pubDate": picked.get("pubDate", ""),
        "content_excerpt": excerpt,
    }
    print(json.dumps(packet, indent=2, ensure_ascii=False))

    if not args.no_state:
        used = state.get("used_urls", [])
        used.append(picked["url"])
        state["used_urls"] = used[-300:]
        state["last_pick"] = {"title": picked["title"], "url": picked["url"], "at": packet["selected_at"]}
        save_state(state)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        raise SystemExit(1)
