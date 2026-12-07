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
              "BLUESKY_HANDLE", "BLUESKY_APP_PASSWORD", "BLOGGER_BLOG_ID", "GOOGLE_CLIENT_ID",
              "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"):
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
    img = os.path.join(ROOT, row["image"]) if row.get("image") else ""
    has_img = bool(img) and os.path.exists(img)
    text = f"{row['title']}\n\n{row['link']}"
    if len(text) > 290:
        text = f"{row['title'][:210]}\n\n{row['link']}"
    if dry:
        return "dry", (f"createRecord text={len(text)}c img={'yes' if has_img else 'none'} "
                       f"handle={cfg.get('BLUESKY_HANDLE','(not set)')}")

    if not cfg.get("BLUESKY_HANDLE") or not cfg.get("BLUESKY_APP_PASSWORD"):
        return "skip", "BLUESKY_HANDLE / BLUESKY_APP_PASSWORD not set"
    st, session = xrpc("com.atproto.server.createSession",
                       {"identifier": cfg["BLUESKY_HANDLE"], "password": cfg["BLUESKY_APP_PASSWORD"]})
    if st != 200 or "accessJwt" not in session:
        return "failed", f"login HTTP {st} {str(session)[:160]}"
    token, did = session["accessJwt"], session["did"]

    # upload the image as a blob (optional — text-only posts are fine on Bluesky)
    blob = None
    if has_img:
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
                            .strftime("%Y-%m-%dT%H:%M:%S.000Z")}
    if blob:
        record["embed"] = {"$type": "app.bsky.embed.images",
                           "images": [{"alt": row["title"][:200], "image": blob}]}
    if facet:
        record["facets"] = facet

    st, body = xrpc("com.atproto.repo.createRecord",
                    {"repo": did, "collection": "app.bsky.feed.post", "record": record}, token)
    return ("sent" if st == 200 else "failed"), f"HTTP {st} {str(body)[:160]}"



# ---------------- Blogger (Google index, free) ----------------

GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
BLOGGER_API = "https://www.googleapis.com/blogger/v3"
AMZ_DISC = ("As an Amazon Associate I earn from qualifying purchases. Links in this post are "
            "affiliate links: buying through them costs you nothing extra and may earn a commission.")

DISCLOSURE_HTML = (
    '<p style="font-size:13px;color:#666;border-left:3px solid #0b6b4f;padding:6px 12px;background:#f7faf8">'
    + AMZ_DISC + '</p>')


def google_access_token(cfg, dry):
    if dry:
        return "(dry-run token)"
    body = urllib.parse.urlencode({
        "client_id": cfg["GOOGLE_CLIENT_ID"],
        "client_secret": cfg["GOOGLE_CLIENT_SECRET"],
        "refresh_token": cfg["GOOGLE_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(GOOGLE_TOKEN, data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode()).get("access_token")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"token HTTP {e.code}: {e.read().decode('utf-8','ignore')[:200]}")


def blogger_content(row):
    """Short excerpt that links back — never the full page. Duplicate HTML would compete
    with the canonical version on the site, so this is deliberately a summary."""
    cfg_path = os.path.join(ROOT, "config.json")
    lede = ""
    try:
        cfg = json.load(open(cfg_path, encoding="utf-8"))
        sub = [p for p in row["link"].rstrip("/").split("/") if p][-1]
        lede = cfg.get("sub_lede", {}).get(sub, "")
    except Exception:
        pass
    return f"""{DISCLOSURE_HTML}
<p>{row["description"]}</p>
<p>{lede}</p>
<p><strong><a href="{row["link"]}">Read the full comparison and current picks &rarr;</a></strong></p>
<p style="font-size:13px;color:#666">Every product we recommend carries its published specification,
the reason it made the shortlist, the buyer it does not suit, and the failure buyers keep reporting.
Where we have not used a product ourselves, we say so instead of inventing a testing story.</p>
<p style="font-size:12px;color:#888">Product prices and availability are accurate as of the date and
time indicated and are subject to change.</p>"""


def post_blogger(row, cfg, dry):
    blog_id = cfg.get("BLOGGER_BLOG_ID")
    if dry and not blog_id:
        blog_id = "(blog id not set)"
    if not blog_id:
        return "skip", "BLOGGER_BLOG_ID missing"
    if not dry and not all(cfg.get(k) for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")):
        return "skip", "Google OAuth credentials missing"
    content = blogger_content(row)
    payload = {"kind": "blogger#post", "title": row["title"][:150],
               "content": content, "labels": ["buying guides"]}
    if dry:
        return "dry", (f"POST /blogs/{blog_id}/posts/ {len(content)}c html "
                       f"title='{row['title'][:38]}'")
    try:
        token = google_access_token(cfg, dry)
    except Exception as e:
        return "failed", str(e)[:200]
    req = urllib.request.Request(f"{BLOGGER_API}/blogs/{blog_id}/posts/", data=json.dumps(payload).encode(),
                                 headers={"Authorization": f"Bearer {token}",
                                          "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            out = json.loads(r.read().decode())
            return "sent", f"HTTP {r.status} {out.get('url','')[:80]}"
    except urllib.error.HTTPError as e:
        return "failed", f"HTTP {e.code} {e.read().decode('utf-8','ignore')[:200]}"
    except Exception as e:
        return "failed", f"{type(e).__name__}: {e}"


def main():
    dry = "--dry-run" in sys.argv
    day = None
    if "--day" in sys.argv:
        day = int(sys.argv[sys.argv.index("--day") + 1])
    cfg = load_env()
    START = date(2026, 12, 5)
    today = day if day is not None else (date.today() - START).days
    env_day = os.environ.get("PUBLISH_DAY", "").strip()
    if env_day.isdigit():
        today = int(env_day)
    if today < 0:
        print(f"schedule starts {START} — nothing due before then")
        return 0

    rows = list(csv.DictReader(open(QUEUE, encoding="utf-8")))
    chan = None
    if "--channel" in sys.argv:
        chan = sys.argv[sys.argv.index("--channel") + 1]
    due = [r for r in rows if int(r["day"]) == today and r["status"] == "queued"
           and (not chan or r["channel"] == chan)]
    print(f"day {today}: {len(due)} post(s) due" + (f" for {chan}" if chan else ""))
    if not dry and not cfg:
        print("\nNo marketing.env found. Create it with PINTEREST_TOKEN and friends.")
        return 2

    results = []
    for r in due:
        route = {"pinterest": post_pin, "facebook_page": post_fb, "bluesky": post_bluesky,
                 "blogger": post_blogger}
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
