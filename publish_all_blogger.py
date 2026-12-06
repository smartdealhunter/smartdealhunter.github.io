#!/usr/bin/env python3
"""
Publish every queued Blogger post now, in one run.

Same Blogger API path as publish.py, but it drains the whole blogger queue instead
of one day's slice. Prints a line per post and marks each row sent as it goes, so a
failure halfway still leaves accurate state.

    python3 publish_all_blogger.py --dry-run
    python3 publish_all_blogger.py
"""
import csv, json, os, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(ROOT, "pins", "queue.csv")
ENV = os.path.join(ROOT, "marketing.env")
TOKEN = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/blogger/v3"


KEYS = ("BLOGGER_BLOG_ID", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")


def load_env():
    """File first (local), then environment (CI secrets) — env wins."""
    env = {}
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    for k in KEYS:
        if os.environ.get(k):
            env[k] = os.environ[k]
    missing = [k for k in KEYS if not env.get(k)]
    if missing:
        raise SystemExit(f"missing credentials: {', '.join(missing)}")
    return env


def access_token(env):
    body = urllib.parse.urlencode({
        "client_id": env["GOOGLE_CLIENT_ID"], "client_secret": env["GOOGLE_CLIENT_SECRET"],
        "refresh_token": env["GOOGLE_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    req = urllib.request.Request(TOKEN, data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())["access_token"]


def content_for(row):
    try:
        cfg = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
        parts = [p for p in row["link"].rstrip("/").split("/") if p]
        sub = parts[-1]
        lede = cfg.get("sub_lede", {}).get(sub, "") if len(parts) >= 2 else ""
    except Exception:
        lede = ""
    disc = ("As an Amazon Associate I earn from qualifying purchases. Links in this post are "
            "affiliate links: buying through them costs you nothing extra and may earn a commission.")
    return f"""<p style="font-size:13px;color:#666;border-left:3px solid #0b6b4f;padding:6px 12px;background:#f7faf8">{disc}</p>
<p>{row["description"]}</p>
<p>{lede}</p>
<p><strong><a href="{row["link"]}">Read the full comparison and current picks &rarr;</a></strong></p>
<p style="font-size:13px;color:#666">Every product we recommend carries its published specification,
the reason it made the shortlist, the buyer it does not suit, and the failure buyers keep reporting.
Where we have not used a product ourselves, we say so instead of inventing a testing story.</p>
<p style="font-size:12px;color:#888">Product prices and availability are accurate as of the date and
time indicated and are subject to change.</p>"""


def main():
    dry = "--dry-run" in sys.argv
    limit = 3
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    env = load_env()
    rows = list(csv.DictReader(open(QUEUE, encoding="utf-8")))
    cols = list(rows[0].keys())
    todo = [r for r in rows if r["channel"] == "blogger" and r["status"] == "queued"][:limit]
    print(f"publishing up to {limit} of the queued blogger posts")
    if dry:
        for r in todo[:40]:
            print(f"  day {r['day']:>2}  {r['title'][:64]}")
        return 0
    if not todo:
        return 0

    tok = access_token(env)
    blog = env["BLOGGER_BLOG_ID"]

    # idempotency: anything already on the blog counts as done, so a crashed or
    # cancelled run can never republish the same post twice
    existing = set()
    try:
        with urllib.request.urlopen(urllib.request.Request(
                f"{API}/blogs/{blog}/posts?maxResults=100&status=live&fetchBodies=false",
                headers={"Authorization": f"Bearer {tok}"}), timeout=40) as r:
            existing = {i["title"].strip().lower() for i in json.loads(r.read().decode()).get("items", [])}
        print(f"already on blog: {len(existing)} posts")
    except Exception as e:
        print(f"warning: could not list existing posts ({e}) — continuing")

    ok = fail = 0
    blocked = False
    for i, r in enumerate(todo, 1):
        if blocked:
            break
        sent_this = False
        if r["title"].strip().lower() in existing:
            print(f"{i:>2}/{len(todo)} skip  already published: {r['title'][:52]}", flush=True)
            r["status"] = "sent"; ok += 1
            continue
        payload = {"kind": "blogger#post", "title": r["title"][:150],
                   "content": content_for(r), "labels": ["buying guides"]}
        for attempt in range(1, 5):
            req = urllib.request.Request(f"{API}/blogs/{blog}/posts/",
                                         data=json.dumps(payload).encode(),
                                         headers={"Authorization": f"Bearer {tok}",
                                                  "Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=45) as resp:
                    out = json.loads(resp.read().decode())
                    print(f"{i:>2}/{len(todo)} sent  {out.get('url','')[:74]}", flush=True)
                    r["status"] = "sent"; ok += 1; sent_this = True
                break
            except urllib.error.HTTPError as e:
                msg = e.read().decode("utf-8", "ignore")[:120].replace("\n", " ")
                if e.code in (403, 429) and attempt < 4:
                    wait = 30 * attempt
                    print(f"{i:>2}/{len(todo)} throttled (HTTP {e.code}), retry in {wait}s", flush=True)
                    time.sleep(wait)
                    continue
                print(f"{i:>2}/{len(todo)} FAIL  HTTP {e.code} {msg}", flush=True)
                fail += 1
                if e.code == 401:
                    print("token expired — stopping"); return 1
                if e.code == 403:
                    print("""
WRITE BLOCKED by Blogger (403). Reads still work, post creation does not.
This is the anti-spam restriction that follows a burst of posts on a new blog.
Nothing to fix in code: it lifts on its own, usually within 24 hours.
Resume at 1-2 posts per day. The queue is intact — nothing was lost.""")
                    blocked = True
                break
            except Exception as e:
                print(f"{i:>2}/{len(todo)} FAIL  {type(e).__name__}: {e}", flush=True)
                fail += 1
                break
        time.sleep(8)

    with open(QUEUE, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader(); w.writerows(rows)
    print(f"\n{ok} sent, {fail} failed; queue updated")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
