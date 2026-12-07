"""Publishers for the zero-approval channels: Mastodon, Telegram, Tumblr, Facebook Page.

Each reads its credentials from marketing.env and posts one queue row.
Nothing here needs app review — only an account and a token.

python3 publishers_extra.py mastodon --day 3 [--dry-run]
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(BASE, "pins", "queue.csv")
ENV = os.path.join(BASE, "marketing.env")
START = __import__("datetime").date(2026, 12, 5)


def load_env():
    cfg = {}
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("MASTODON_BASE", "MASTODON_TOKEN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
              "FB_PAGE_ID", "FB_PAGE_TOKEN", "TUMBLR_BLOG", "TUMBLR_TOKEN"):
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    return cfg


def post_mastodon(cfg, row, dry):
    base, tok = cfg.get("MASTODON_BASE", "https://mastodon.social"), cfg.get("MASTODON_TOKEN")
    text = f"{row['title']}\n\n{row['link']}"
    if len(text) > 480:
        text = f"{row['title'][:300]}\n\n{row['link']}"
    if dry:
        return "dry", f"statuses text={len(text)}c base={base} token={'set' if tok else 'MISSING'}"
    if not tok:
        return "skip", "MASTODON_TOKEN not set"
    body = urllib.parse.urlencode({"status": text}).encode()
    req = urllib.request.Request(f"{base.rstrip('/')}/api/v1/statuses", data=body,
                                 headers={"Authorization": f"Bearer {tok}",
                                          "Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            out = json.loads(r.read().decode())
        return "sent", out.get("url", "")[:80]
    except urllib.error.HTTPError as e:
        return "failed", f"HTTP {e.code} {e.read().decode()[:150]}"


def post_telegram(cfg, row, dry):
    tok, chat = cfg.get("TELEGRAM_BOT_TOKEN"), cfg.get("TELEGRAM_CHAT_ID")
    text = f"*{row['title']}*\n\n{row['description'][:220]}\n\n{row['link']}"
    if dry:
        return "dry", f"sendMessage chat={chat or 'MISSING'} token={'set' if tok else 'MISSING'}"
    if not tok or not chat:
        return "skip", "TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set"
    body = urllib.parse.urlencode({"chat_id": chat, "text": text,
                                   "parse_mode": "Markdown", "disable_web_page_preview": "false"}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=body, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            out = json.loads(r.read().decode())
        return ("sent", f"message_id {out.get('result', {}).get('message_id')}") if out.get("ok") else ("failed", str(out)[:150])
    except urllib.error.HTTPError as e:
        return "failed", f"HTTP {e.code} {e.read().decode()[:150]}"


def post_tumblr(cfg, row, dry):
    """Tumblr needs an OAuth1 consumer key + token; here we use a pre-minted bearer token."""
    blog, tok = cfg.get("TUMBLR_BLOG"), cfg.get("TUMBLR_TOKEN")
    if dry:
        return "dry", f"blog={blog or 'MISSING'} token={'set' if tok else 'MISSING'}"
    if not blog or not tok:
        return "skip", "TUMBLR_BLOG / TUMBLR_TOKEN not set"
    body = json.dumps({"content": [{"type": "text", "text": f"{row['title']}\n\n{row['description']}"},
                                   {"type": "link", "url": row["link"]}],
                       "tags": "amazonfinds,ad,review"}).encode()
    req = urllib.request.Request(f"https://api.tumblr.com/v2/blog/{blog}/posts", data=body,
                                 headers={"Authorization": f"Bearer {tok}",
                                          "Content-Type": "application/json",
                                          "User-Agent": "smartdealhunter/1.0"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            out = json.loads(r.read().decode())
        return "sent", str(out.get("response", {}).get("id", ""))[:40]
    except urllib.error.HTTPError as e:
        return "failed", f"HTTP {e.code} {e.read().decode()[:150]}"


def post_facebook(cfg, row, dry):
    pid, tok = cfg.get("FB_PAGE_ID"), cfg.get("FB_PAGE_TOKEN")
    if dry:
        return "dry", f"page={pid or 'MISSING'} token={'set' if tok else 'MISSING'}"
    if not pid or not tok:
        return "skip", "FB_PAGE_ID / FB_PAGE_TOKEN not set"
    body = urllib.parse.urlencode({"message": f"{row['title']}\n\n{row['description'][:300]}",
                                   "link": row["link"], "access_token": tok}).encode()
    req = urllib.request.Request(f"https://graph.facebook.com/v19.0/{pid}/feed", data=body, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            out = json.loads(r.read().decode())
        return "sent", str(out.get("id", ""))[:60]
    except urllib.error.HTTPError as e:
        return "failed", f"HTTP {e.code} {e.read().decode()[:200]}"


ROUTES = {"mastodon": post_mastodon, "telegram": post_telegram,
          "tumblr": post_tumblr, "facebook_page": post_facebook}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ROUTES:
        print(__doc__); print("channels:", ", ".join(ROUTES)); return 2
    channel = sys.argv[1]
    dry = "--dry-run" in sys.argv
    day = None
    if "--day" in sys.argv:
        day = int(sys.argv[sys.argv.index("--day") + 1])
    else:
        day = (__import__("datetime").date.today() - START).days
    rows = list(__import__("csv").DictReader(open(QUEUE, encoding="utf-8")))
    due = [r for r in rows if int(r["day"]) == day and r["channel"] == channel and r["status"] == "queued"]
    cfg = load_env()
    print(f"{channel}: {len(due)} due on day {day}")
    ok = bad = 0
    changed = False
    for r in due:
        kind, msg = ROUTES[channel](cfg, r, dry)
        print(f"  [{kind:<6}] {msg}")
        ok += kind in ("sent", "dry"); bad += kind == "failed"
        if kind == "sent":
            r["status"] = "sent"; changed = True
    if changed:
        import csv as _csv
        with open(QUEUE, "w", newline="", encoding="utf-8") as fh:
            w = _csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
        print("queue updated")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
