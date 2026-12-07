"""Discover subcategory nodes under Amazon bestseller roots. Saves data/roots2.json."""
import json, os, re, html, subprocess, time, sys

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "data", "roots2")
os.makedirs(OUT, exist_ok=True)

ROOTS = {
    "hi": "468240",
    "sporting-goods": "3375251",
    "beauty": "11072101011",
    "office-products": "1064954",
    "baby-products": "165796011",
    "lawn-garden": "2972638011",
    "appliances": "2619525011",
}


def fetch(root, node):
    dest = os.path.join(OUT, f"{root}_{node}.html")
    if os.path.exists(dest) and os.path.getsize(dest) > 50000:
        return dest
    subprocess.run(["curl", "-s", "--compressed", "-o", dest, "-A", UA,
                    "-H", "Accept-Language: en-US,en;q=0.9",
                    f"https://www.amazon.com/gp/bestsellers/{root}/{node}/"], check=False)
    time.sleep(4)
    return dest


def parse_nodes(path, root):
    raw = open(path, encoding="utf-8", errors="ignore").read()
    out = {}
    for m in re.finditer(r'<a[^>]+href="[^"]*zgbs/([a-z\-]+)/(\d+)[^"]*"[^>]*>(.*?)</a>', raw, re.S):
        lab = html.unescape(re.sub(r"<[^>]+>", " ", m.group(3)))
        lab = re.sub(r"\s+", " ", lab).strip()
        if 2 < len(lab) < 45 and m.group(2) not in out:
            out[m.group(2)] = {"root": root, "label": lab}
    return out


if __name__ == "__main__":
    allnodes = {}
    for root, node in ROOTS.items():
        p = fetch(root, node)
        got = parse_nodes(p, root)
        size = os.path.getsize(p)
        print(f"{root:<18} {len(got):>3} subnodes  ({size//1024}KB)")
        allnodes.update(got)
    json.dump(allnodes, open(os.path.join(BASE, "data", "roots2.json"), "w", encoding="utf-8"),
              indent=1)
    print(f"\ntotal subnodes: {len(allnodes)}")
