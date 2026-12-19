#!/usr/bin/env python3
"""Build games.json from the HTML games in the games/ folder.

A game is either games/<name>.html or games/<name>/index.html.
Its card on the home page comes from tags in the game's <head>:

  <title>ชื่อเกม</title>
  <meta name="description" content="คำอธิบายสั้น ๆ">
  <meta name="game:title" content="ชื่อบนการ์ด">      (optional, overrides <title>)
  <meta name="game:emoji" content="🎈">              (optional)
  <meta name="game:grade" content="ป.1">             (optional)
  <meta name="game:subject" content="ภาษาอังกฤษ">    (optional)
  <meta name="game:order" content="1">               (optional, smaller shows first)
  <meta name="game:hidden" content="true">           (optional, hide from the home page)

Files whose name starts with "_" are skipped.
"""
import datetime
import json
import os
import re
import sys
from html.parser import HTMLParser
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAMES_DIR = os.path.join(ROOT, "games")
OUT = os.path.join(ROOT, "games.json")


class HeadReader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.title = ""
        self._in_title = False
        self._done = False

    def handle_starttag(self, tag, attrs):
        if self._done:
            return
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = a.get("name", "").strip().lower()
            if name and name not in self.meta:
                self.meta[name] = a.get("content", "").strip()
        elif tag == "body":
            self._done = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "head":
            self._done = True

    def handle_data(self, data):
        if self._in_title and not self._done:
            self.title += data


def read_game(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read(200_000)
    reader = HeadReader()
    try:
        reader.feed(text)
    except Exception:
        pass
    return reader


def clean(value, limit):
    value = re.sub(r"\s+", " ", value or "").strip()
    return value[:limit]


def main():
    games = []
    if os.path.isdir(GAMES_DIR):
        for entry in sorted(os.listdir(GAMES_DIR)):
            if entry.startswith((".", "_")):
                continue
            full = os.path.join(GAMES_DIR, entry)
            if os.path.isfile(full) and entry.lower().endswith((".html", ".htm")):
                slug = os.path.splitext(entry)[0]
                rel = "games/" + quote(entry)
            elif os.path.isdir(full) and os.path.isfile(os.path.join(full, "index.html")):
                slug = entry
                full = os.path.join(full, "index.html")
                rel = "games/" + quote(entry) + "/index.html"
            else:
                continue

            r = read_game(full)
            m = r.meta
            if m.get("game:hidden", "").lower() in ("true", "1", "yes"):
                continue
            title = m.get("game:title") or r.title.split(" — ")[0].split(" | ")[0] or slug
            try:
                order = float(m.get("game:order", ""))
            except ValueError:
                order = 1000.0
            games.append({
                "slug": slug,
                "title": clean(title, 80),
                "description": clean(m.get("description", ""), 240),
                "emoji": clean(m.get("game:emoji", ""), 16) or "🎮",
                "grade": clean(m.get("game:grade", ""), 30),
                "subject": clean(m.get("game:subject", ""), 40),
                "path": rel,
                "order": order,
            })

    games.sort(key=lambda g: (g["order"], g["title"]))
    data = {
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "games": games,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"games.json: {len(games)} game(s)")
    for g in games:
        print(f"  - {g['slug']}: {g['title']}")


if __name__ == "__main__":
    sys.exit(main())
