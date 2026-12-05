#!/usr/bin/env python3
"""
Automated publisher for the channels that permit it: Pinterest + Facebook Page.

Reddit, Quora and Facebook groups are deliberately NOT here: automating those is
what gets accounts banned, and no scheduler makes that true.

Credentials live in marketing.env (gitignored) — never in chat, never in the repo:

    PINTEREST_TOKEN=pina_...
    PINTEREST_BOARDS={"Espresso at Home":"123456","Workshop & Power Tools":"7890",...}
    FB_PAGE_ID=1234567890
    FB_PAGE_TOKEN=EAAG...

Usage:
    python publish.py --dry-run          # show what would post today, no requests
    python publish.py --dry-run --day 3  # simulate a specific day
    python publish.py                    # post everything due today, then mark it sent
"""
import base64, csv, json, os, sys, urllib.error, urllib.request
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(ROOT, "pins", "queue.csv")
ENV = os.path.join(ROOT, "marketing.env")
PINTEREST = "https://api.pinterest.com/v5"
GRAPH = "https://graph.facebook.com/v19.0"


def load_env():
    cfg = {}
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("PINTEREST_TOKEN", "PINTEREST_BOARDS", "FB_PAGE_ID", "FB_PAGE_TOKEN",
              "BLUESKY_HANDLE", "BLUESKY_APP_PASSWORD"):
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    return cfg


def post_json(url, payload, headers, timeout=40):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", **headers},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "ignore")
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}"


def post_pin(row, cfg, dry):
    boards = json.loads(cfg.get("PINTEREST_BOARDS", "{}"))
    board_id = boards.get(row["board"])
    if dry and not board_id:
        board_id = "(board id not set)"
    if not board_id:
        return "skip", f"board '{row['board']}' has no id in PINTEREST_BOARDS"
    img = os.path.join(ROOT, row["image"])
    if not os.path.exists(img):
        return "skip", f"missing image {row['image']}"
    b64 = base64.b64encode(open(img, "rb").read()).decode()
    payload = {
        "board_id": board_id,
        "title": row["title"][:100],
        "description": row["description"][:500],
        "link": row["link"],
        "media_source": {"source_type": "image_base64", "content_type": "image/png", "data": b64},
    }
    if dry:
        return "dry", f"POST /v5/pins board={board_id} img={len(b64)//1024}KB title='{row['title'][:40]}'"
    st, body = post_json(f"{PINTEREST}/pins", payload,
                         {"Authorization": f"Bearer {cfg['PINTEREST_TOKEN']}"})
    return ("sent" if st in (200, 201) else "failed"), f"HTTP {st} {body[:200]}"


def post_fb(row, cfg, dry):
    img = os.path.join(ROOT, row["image"])
    if not os.path.exists(img):
        return "skip", f"missing image {row['image']}"
    if dry:
        return "dry", f"POST /{cfg.get('FB_PAGE_ID','(page id not set)')}/photos message='{row['title'][:34]}' link={row['link']}"
    if not cfg.get("FB_PAGE_ID") or not cfg.get("FB_PAGE_TOKEN"):
        return "skip", "FB_PAGE_ID / FB_PAGE_TOKEN missing"
    # Facebook photo upload takes multipart; keep it simple with urllib's encoder
    import uuid
    boundary = uuid.uuid4().hex
    msg = f"{row['title']}\n\n{row['description']}\n\n{row['link']}"
    parts = []
    for name, val in (("message", msg), ("link", row["link"]),
                      ("access_token", cfg["FB_PAGE_TOKEN"])):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{val}\r\n")
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"source\"; "
                 f"filename=\"{os.path.basename(img)}\"\r\nContent-Type: image/png\r\n\r\n")
    body = "".join(parts).encode() + open(img, "rb").read() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(f"{GRAPH}/{cfg['FB_PAGE_ID']}/photos", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return "sent", f"HTTP {r.status}"
    except urllib.error.HTTPError as e:
        return "failed", f"HTTP {e.code} {e.read().decode('utf-8','ignore')[:200]}"
    except Exception as e:
        return "failed", f"{type(e).__name__}: {e}"



BSKY = "https://bsky.social/xrpc"


def xrpc(method, payload, token=None, timeout=40):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{BSKY}/{method}", data=json.dumps(payload).encode(),
                                 headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "ignore"))
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode("utf-8", "ignore")[:300]}
    except Exception as e:
        return 0, {"error": f"{type(e).__name__}: {e}"}


def post_bluesky(row, cfg, dry):
    """Free AT Protocol posting: handle + app password, no API key, no approval."""
    img = os.path.join(ROOT, row["image"])
    if not os.path.exists(img):
        return "skip", f"missing image {row['image']}"
    text = f"{row['title']}\n\n{row['link']}"
    if len(text) > 290:
        text = f"{row['title'][:210]}\n\n{row['link']}"
    if dry:
        return "dry", (f"createRecord text={len(text)}c img={os.path.getsize(img)//1024}KB "
                       f"handle={cfg.get('BLUESKY_HANDLE','(not set)')}")

    st, session = xrpc("com.atproto.server.createSession",
                       {"identifier": cfg["BLUESKY_HANDLE"], "password": cfg["BLUESKY_APP_PASSWORD"]})
    if st != 200 or "accessJwt" not in session:
        return "failed", f"login HTTP {st} {str(session)[:160]}"
    token, did = session["accessJwt"], session["did"]

    # upload the image as a blob
    body = open(img, "rb").read()
    req = urllib.request.Request(f"{BSKY}/com.atproto.repo.uploadBlob", data=body,
                                 headers={"Authorization": f"Bearer {token}",
                                          "Content-Type": "image/png"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            blob = json.loads(r.read().decode())["blob"]
    except Exception as e:
        return "failed", f"uploadBlob {type(e).__name__}: {e}"

    # make the URL clickable: facets need UTF-8 byte offsets
    idx = text.find(row["link"])
    facet = []
    if idx >= 0:
        start = len(text[:idx].encode("utf-8"))
        facet = [{"index": {"byteStart": start, "byteEnd": start + len(row["link"].encode("utf-8"))},
                  "features": [{"$type": "app.bsky.richtext.facet#link", "uri": row["link"]}]}]

    record = {"$type": "app.bsky.feed.post", "text": text,
              "createdAt": row.get("_now") or __import__("datetime").datetime.utcnow()
                            .strftime("%Y-%m-%dT%H:%M:%S.000Z"),
              "embed": {"$type": "app.bsky.embed.images",
                        "images": [{"alt": row["title"][:200], "image": blob}]}}
    if facet:
        record["facets"] = facet

    st, body = xrpc("com.atproto.repo.createRecord",
                    {"repo": did, "collection": "app.bsky.feed.post", "record": record}, token)
    return ("sent" if st == 200 else "failed"), f"HTTP {st} {str(body)[:160]}"


def main():
    dry = "--dry-run" in sys.argv
    day = None
    if "--day" in sys.argv:
        day = int(sys.argv[sys.argv.index("--day") + 1])
    cfg = load_env()
    START = date(2026, 12, 5)
    today = day if day is not None else (date.today() - START).days
    if today < 0:
        print(f"schedule starts {START} — nothing due before then")
        return 0

    rows = list(csv.DictReader(open(QUEUE, encoding="utf-8")))
    due = [r for r in rows if int(r["day"]) == today and r["status"] == "queued"]
    print(f"day {today}: {len(due)} post(s) due")
    if not dry and not cfg:
        print("\nNo marketing.env found. Create it with PINTEREST_TOKEN and friends.")
        return 2

    results = []
    for r in due:
        route = {"pinterest": post_pin, "facebook_page": post_fb, "bluesky": post_bluesky}
        fn = route.get(r["channel"])
        if not fn:
            print(f"  [skip  ] unknown channel {r['channel']}")
            continue
        kind, msg = fn(r, cfg, dry)
        print(f"  [{kind:<6}] {r['channel']:<14} {msg}")
        if kind == "sent":
            r["status"] = "sent"
        results.append((kind, r))

    if not dry:
        changed = {id(r): r for k, r in results if k == "sent"}
        if changed:
            for r in rows:
                if id(r) in changed:
                    r["status"] = "sent"
            with open(QUEUE, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
                w.writeheader(); w.writerows(rows)
            print(f"\nmarked {len(changed)} as sent")

    ok = sum(1 for k, _ in results if k in ("sent", "dry"))
    bad = sum(1 for k, _ in results if k == "failed")
    print(f"\nsummary: {ok} ok, {bad} failed")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
