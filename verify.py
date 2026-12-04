#!/usr/bin/env python3
"""
Compliance + technical gate for the built site. Exits 1 if anything would put the
Associates account or the index in danger. Run after every build:

    python3 build.py && python3 verify.py

This is the automated equivalent of reading every page before publishing.
"""
import json, os, re, sys
from html.parser import HTMLParser

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
fails, warns = [], []


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.imgs, self.jsonld, self.titles = [], [], [], []
        self.decriptions = 0
        self.h1 = 0
        self.disclosure = False
        self.meta_robots = ""
        self._in = None
        self._buf = ""

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "a":
            self.links.append((d.get("href", ""), d.get("rel", ""), d.get("target", "")))
        elif tag == "img":
            self.imgs.append(d.get("src", ""))
        elif tag == "script" and d.get("type") == "application/ld+json":
            self._in = "jsonld"
            self._buf = ""
        elif tag == "title":
            self._in = "title"
            self._buf = ""
        elif tag == "h1":
            self.h1 += 1
        elif tag == "meta":
            if d.get("name") == "description":
                self.decriptions += 1
            elif d.get("name") == "robots":
                self.meta_robots = d.get("content", "")

    def handle_endtag(self, tag):
        if tag == "script" and self._in == "jsonld":
            self.jsonld.append(self._buf)
            self._in = None
        elif tag == "title" and self._in == "title":
            self.titles.append(self._buf.strip())
            self._in = None

    def handle_data(self, data):
        if self._in in ("jsonld", "title"):
            self._buf += data
        if "Amazon Associate" in data or "As an Amazon Associate" in data:
            self.disclosure = True


def main():
    if not os.path.isdir(OUT):
        print("no out/ — run build.py first")
        return 1

    pages = []
    for root, _, files in os.walk(OUT):
        for f in files:
            if f.endswith(".html"):
                pages.append(os.path.join(root, f))

    urls_in_sitemap = set()
    sm = os.path.join(OUT, "sitemap.xml")
    if os.path.exists(sm):
        with open(sm, encoding="utf-8") as fh:
            urls_in_sitemap = set(re.findall(r"<loc>([^<]+)</loc>", fh.read()))
    else:
        fails.append("sitemap.xml missing")

    for path in pages:
        rel = os.path.relpath(path, OUT).replace(os.sep, "/")
        raw = open(path, encoding="utf-8").read()
        p = P()
        p.feed(raw)

        # 1. disclosure
        if not p.disclosure:
            fails.append(f"{rel}: no Amazon Associates disclosure")

        # 2. every affiliate link must be tagged, sponsored, and open in a new tab
        for href, rel_attr, target in p.links:
            if "amazon." in href and "/dp/" in href:
                if f"tag={tag_value()}" not in href and "tag=" not in href:
                    fails.append(f"{rel}: Amazon link with no associate tag -> {href[:70]}")
                if "sponsored" not in rel_attr.lower():
                    fails.append(f"{rel}: Amazon link missing rel=sponsored -> {href[:70]}")
                if "nofollow" not in rel_attr.lower():
                    fails.append(f"{rel}: Amazon link missing rel=nofollow -> {href[:70]}")
                if target != "_blank":
                    warns.append(f"{rel}: Amazon link without target=_blank")
                if "tag=REPLACE" in href:
                    fails.append(f"{rel}: placeholder associate tag still in output")

        # 3. images must be Amazon-hosted (IP licence)
        for src in p.imgs:
            host = re.sub(r"^https?://", "", src).split("/")[0].lower()
            if not (host.endswith("media-amazon.com") or host.endswith("amazon-adsystem.com")
                    or host.endswith("images-amazon.com")):
                fails.append(f"{rel}: re-hosted/non-Amazon image -> {src[:60]}")

        # 4. JSON-LD must parse
        for blob in p.jsonld:
            try:
                json.loads(blob)
            except Exception as e:
                fails.append(f"{rel}: invalid JSON-LD ({e})")

        # 5. no stored prices anywhere (Operating Agreement)
        if re.search(r"\$\s?\d[\d,]*\.\d{2}", raw):
            fails.append(f"{rel}: looks like a hard-coded price — prices must resolve to the live listing")

        # 6. basic on-page
        if p.h1 != 1:
            fails.append(f"{rel}: {p.h1} h1 tags (expected 1)")
        if not p.titles:
            fails.append(f"{rel}: no <title>")
        if p.decriptions != 1:
            fails.append(f"{rel}: {p.decriptions} meta descriptions (expected 1)")
        if 'rel="canonical"' not in raw:
            fails.append(f"{rel}: no canonical")
        if "noindex" in p.meta_robots and any(rel.lstrip("./") in u for u in urls_in_sitemap):
            fails.append(f"{rel}: noindex page present in sitemap")

    # 7. sitemap must not reference files that do not exist
    for u in urls_in_sitemap:
        slug = u.split("/", 3)[-1] if u.count("/") > 2 else ""
        cand = os.path.join(OUT, slug.replace("/", os.sep)) if slug else os.path.join(OUT, "index.html")
        if not slug:
            cand = os.path.join(OUT, "index.html")
        elif not cand.endswith(".html") and os.path.isdir(cand):
            cand = os.path.join(cand, "index.html")
        if not os.path.exists(cand):
            fails.append(f"sitemap references missing file: {u}")

    print(f"pages checked      : {len(pages)}")
    print(f"sitemap URLs       : {len(urls_in_sitemap)}")
    print(f"warnings           : {len(warns)}")
    for w in warns[:10]:
        print("  ~", w)
    print(f"FAILURES           : {len(fails)}")
    for f in fails[:40]:
        print("  x", f)

    if fails:
        print("\nBUILD BLOCKED — fix the failures above before deploying.")
        return 1
    print("\nAll gates passed. Safe to deploy.")
    return 0


def tag_value():
    cfg = os.path.join(os.path.dirname(OUT), "config.json")
    try:
        return json.load(open(cfg, encoding="utf-8")).get("associate_tag", "")
    except Exception:
        return ""


if __name__ == "__main__":
    sys.exit(main())
