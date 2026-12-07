"""Post N Bluesky updates from the site's own pages. Idempotent via ledger.

python3 bsky_batch.py 80
"""
import csv, json, os, sys, time, urllib.error, urllib.parse, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(BASE, "marketing.env")
LEDGER = os.path.join(BASE, "data", "bsky_posted.json")
SITE = "https://smartdealhunter.github.io"
CFG = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
LABELS = CFG.get("sub_labels", {})
SITE_NAME = CFG.get("site_name", "Smart Deal Hunter")
XRPC = "https://bsky.social/xrpc"


def env():
    d = {}
    for line in open(ENV, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip().strip('"').strip("'")
    return d


def login(cfg):
    req = urllib.request.Request(f"{XRPC}/com.atproto.server.createSession",
                                 data=json.dumps({"identifier": cfg["BLUESKY_HANDLE"],
                                                  "password": cfg["BLUESKY_APP_PASSWORD"]}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    s = json.loads(urllib.request.urlopen(req, timeout=45).read().decode())
    return s["accessJwt"], s["did"]


def targets():
    """Build a queue of 80 items: category pages first, then top products."""
    rows = list(csv.DictReader(open(os.path.join(BASE, "data", "products.csv"), encoding="utf-8")))
    rows = [r for r in rows if r.get("verified", "").lower() == "y"]
    cats, seen = [], set()
    for r in rows:
        key = (r["category"], r["subcategory"])
        if key in seen:
            continue
        seen.add(key)
        cats.append(key)
    items = []
    for cat, sub in cats:                      # one per category page
        lab = LABELS.get(sub) or " ".join(w.capitalize() for w in sub.split("-"))
        items.append({
            "text": f"Best {lab} 2026 — ranked on published specs, bestseller position and the "
                    f"complaints buyers actually repeat. No invented testing claims.",
            "link": f"{SITE}/{cat}/{sub}/", "kind": "category"})
    for r in sorted(rows, key=lambda x: int(x["rank"] or 99)):   # then top products
        items.append({
            "text": f"{r['name'].split('|')[0].strip()[:150]} — rated {r['stars'] or 'n/a'} on Amazon. "
                    f"Full comparison and what buyers complain about:",
            "link": f"{SITE}/{r['category']}/{r['subcategory']}/", "kind": "product"})
    return items


def post(token, did, text, link):
    idx = text.find(link)
    if idx < 0:
        text = text + "\n\n" + link
        idx = text.find(link)
    start = len(text[:idx].encode("utf-8"))
    facet = [{"index": {"byteStart": start, "byteEnd": start + len(link.encode("utf-8"))},
              "features": [{"$type": "app.bsky.richtext.facet#link", "uri": link}]}]
    record = {"$type": "app.bsky.feed.post", "text": text,
              "createdAt": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
              "facets": facet, "langs": ["en"]}
    req = urllib.request.Request(f"{XRPC}/com.atproto.repo.createRecord",
                                 data=json.dumps({"repo": did, "collection": "app.bsky.feed.post",
                                                  "record": record}).encode(),
                                 headers={"Authorization": f"Bearer {token}",
                                          "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())["uri"]


def main():
    want = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    cfg = env()
    token, did = login(cfg)
    done = json.load(open(LEDGER, encoding="utf-8")) if os.path.exists(LEDGER) else {}
    pool = targets()
    sent = 0
    for item in pool:
        if sent >= want:
            break
        key = f"{item['link']}|{item['kind']}|{item['text'][:40]}"
        if key in done:
            continue
        try:
            uri = post(token, did, item["text"], item["link"])
            done[key] = {"uri": uri, "at": time.strftime("%Y-%m-%d %H:%M")}
            sent += 1
            print(f"[{sent}/{want}] {item['kind']:<8} {item['link'][-44:]} -> {uri[-13:]}", flush=True)
            json.dump(done, open(LEDGER, "w", encoding="utf-8"), indent=1)
            time.sleep(2.5)
        except urllib.error.HTTPError as e:
            print("FAIL", e.code, e.read().decode()[:120], flush=True)
            if e.code == 429:
                time.sleep(60)
            elif e.code == 401:
                token, did = login(cfg)
    print(f"\nposted {sent}, ledger now {len(done)}")


if __name__ == "__main__":
    main()
