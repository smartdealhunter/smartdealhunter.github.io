#!/usr/bin/env python3
"""
Build Blogger queue rows for EVERY content page on the site.

Reads the generated HTML in out/ (title + meta description + canonical), skips
non-content pages (home, about, method), and appends one queue row per page,
staggered one per day after the existing schedule.

    python3 make_blogger_queue.py --dry-run
    python3 make_blogger_queue.py
"""
import csv, glob, html as H, os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
QUEUE = os.path.join(ROOT, "pins", "queue.csv")
SKIP_FILES = {"about.html", "method.html", "404.html"}
ROOT_SKIP = {"index.html"}          # the homepage only
POST_TIME = "13:00"


def category_slugs():
    import json
    cfg = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
    return {c["slug"] for c in cfg["categories"]}


def read_pages():
    cats = category_slugs()
    pages = []
    for path in sorted(glob.glob(os.path.join(OUT, "**", "*.html"), recursive=True)):
        rel = os.path.relpath(path, OUT).replace(os.sep, "/")
        if os.path.basename(rel) in SKIP_FILES or rel in ROOT_SKIP:
            continue
        # skip category hubs like tools/index.html — keep tools/drills/index.html
        parts = rel.split("/")
        if len(parts) == 2 and parts[1] == "index.html" and parts[0] in cats:
            continue
        src = open(path, encoding="utf-8").read()
        title = re.search(r"<title>(.*?)</title>", src, re.S)
        desc = re.search(r'<meta name="description" content="([^"]*)"', src)
        canon = re.search(r'<link rel="canonical" href="([^"]*)"', src)
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", src, re.S)
        if not (title and canon):
            continue
        clean = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", s))).strip()
        kind = "product" if rel.startswith("p/") else "guide"
        if kind == "product" and not h1:
            continue
        pages.append({
            "kind": kind,
            "rel": rel,
            "title": clean(title.group(1)),
            "description": clean(desc.group(1)) if desc else "",
            "link": canon.group(1),
        })
    return pages


def main():
    dry = "--dry-run" in sys.argv
    pages = read_pages()
    rows = list(csv.DictReader(open(QUEUE, encoding="utf-8")))
    cols = list(rows[0].keys())
    have = {r["link"] for r in rows if r["channel"] == "blogger"}
    next_day = max(int(r["day"]) for r in rows) + 1

    added = []
    for p in pages:
        if p["link"] in have:
            continue
        added.append({
            "day": next_day, "time_utc": POST_TIME, "channel": "blogger",
            "image": "", "title": p["title"][:150],
            "description": p["description"][:400], "link": p["link"],
            "board": "", "status": "queued",
        })
        next_day += 1

    print(f"content pages found : {len(pages)}")
    print(f"already queued      : {len(have)}")
    print(f"new blogger posts   : {len(added)}")
    print(f"schedule            : day {added[0]['day'] if added else '-'} .. "
          f"day {added[-1]['day'] if added else '-'} (one per day)")
    for a in added[:5]:
        print(f"   day {a['day']:>2}  {a['title'][:62]}")

    if dry or not added:
        return 0
    with open(QUEUE, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows + added)
    print(f"\nqueue.csv updated: {len(rows)} -> {len(rows) + len(added)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
