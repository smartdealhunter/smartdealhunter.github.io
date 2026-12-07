"""Harvest Amazon bestseller nodes -> data/bs2/<node>.json (stdlib + curl)."""
import json, os, re, html, subprocess, sys, time

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "data", "bs2")
os.makedirs(OUT, exist_ok=True)


def fetch(node, root="home-garden"):
    dest = os.path.join(OUT, f"{node}.html")
    if os.path.exists(dest) and os.path.getsize(dest) > 50000:
        return dest
    url = f"https://www.amazon.com/gp/bestsellers/{root}/{node}/"
    subprocess.run(["curl", "-s", "--compressed", "-o", dest, "-A", UA,
                    "-H", "Accept-Language: en-US,en;q=0.9", url], check=False)
    time.sleep(4)
    return dest


def parse(path):
    raw = open(path, encoding="utf-8", errors="ignore").read()
    items = []
    # cards are marked by data-asin="ASIN"; take the block up to the next one
    marks = [(m.start(), m.group(1)) for m in re.finditer(r'data-asin="([A-Z0-9]{10})"', raw)]
    for idx, (pos, asin) in enumerate(marks):
        end = marks[idx + 1][0] if idx + 1 < len(marks) else pos + 6000
        card = raw[pos:end]
        title = re.search(r'p13n-sc-css-line-clamp-3[^>]*>(.*?)</div>', card, re.S)
        if not title:
            title = re.search(r'alt="([^"]{8,200})"', card)
            name = html.unescape(title.group(1)) if title else ""
        else:
            name = html.unescape(re.sub(r"<[^>]+>", "", title.group(1)))
        name = re.sub(r"\s+", " ", name).strip()
        if not name or len(name) < 8:
            continue
        img = re.search(r'images/I/([A-Za-z0-9+_-]{9,25}?)[._]', card)
        image = f"https://m.media-amazon.com/images/I/{img.group(1)}.jpg" if img else ""
        rate = re.search(r'aria-label="([45](?:\.\d)?) out of 5 stars(?:,\s*([\d,]+) ratings)?', card)
        items.append({
            "asin": asin,
            "name": name[:190],
            "image_url": image,
            "stars": float(rate.group(1)) if rate else "",
            "reviews": (rate.group(2) or "").replace(",", "") if rate else "",
            "rank": len(items) + 1,
        })
    return items


if __name__ == "__main__":
    nodes = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    all_out = {}
    for node, root in nodes.items():
        p = fetch(node, root)
        got = parse(p)
        all_out[node] = got
        print(f"{node:<14} {len(got):>3} products -> {os.path.basename(p)}")
    with open(os.path.join(OUT, "harvest.json"), "w", encoding="utf-8") as fh:
        json.dump(all_out, fh, indent=1)
    print("\nwrote data/bs2/harvest.json")
