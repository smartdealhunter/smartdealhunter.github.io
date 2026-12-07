"""Exchange a short-lived Facebook user token for a non-expiring Page token.

Needs in marketing.env:
    FB_APP_ID
    FB_APP_SECRET
    FB_SHORT_TOKEN   (paste once from Graph API Explorer)

Writes:
    FB_PAGE_ID, FB_PAGE_TOKEN   (page tokens derived from a long-lived user
                                 token do not expire)

python3 fb_auth.py
"""
import json, os, sys, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(ROOT, "marketing.env")
GRAPH = "https://graph.facebook.com/v19.0"


def load_env():
    cfg = {}
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("FB_APP_ID", "FB_APP_SECRET", "FB_SHORT_TOKEN"):
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    return cfg


def save(key, value):
    lines = open(ENV, encoding="utf-8").read().splitlines() if os.path.exists(ENV) else []
    for i, line in enumerate(lines):
        if line.startswith(key + "="):
            lines[i] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    open(ENV, "w", encoding="utf-8").write("\n".join(lines) + "\n")


def get(path, params):
    url = f"{GRAPH}/{path}?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=45) as r:
        return json.loads(r.read().decode())


def main():
    cfg = load_env()
    missing = [k for k in ("FB_APP_ID", "FB_APP_SECRET", "FB_SHORT_TOKEN") if not cfg.get(k)]
    if missing:
        print("missing in marketing.env:", ", ".join(missing))
        print("\nSteps:")
        print(" 1. developers.facebook.com/apps -> Create app -> type 'Business'")
        print(" 2. Settings -> Basic -> copy App ID and App Secret")
        print(" 3. tools -> Graph API Explorer -> pick the app")
        print("    add permissions: pages_show_list, pages_read_engagement, pages_manage_posts")
        print("    Generate Access Token -> copy it as FB_SHORT_TOKEN (valid ~1 hour)")
        print(" 4. run this script again")
        return 2

    # 1. short user token -> long-lived user token (60 days)
    try:
        long_lived = get("oauth/access_token", {
            "grant_type": "fb_exchange_token",
            "client_id": cfg["FB_APP_ID"],
            "client_secret": cfg["FB_APP_SECRET"],
            "fb_exchange_token": cfg["FB_SHORT_TOKEN"],
        })
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:300]
        print("token exchange failed:", e.code, body)
        if "190" in body:
            print("-> the short token has expired; generate a fresh one in Graph API Explorer")
        return 1
    user_token = long_lived["access_token"]
    print("long-lived user token: ok")

    # 2. list pages this user administers
    try:
        pages = get("me/accounts", {"access_token": user_token, "fields": "id,name,access_token"})
    except urllib.error.HTTPError as e:
        print("page listing failed:", e.code, e.read().decode()[:250])
        return 1

    items = pages.get("data", [])
    if not items:
        print("\nNo Page found for this account.")
        print("A personal profile cannot be posted to by API — create a Page first:")
        print("  facebook.com/pages/create -> name it, category 'Shopping & Retail'")
        print("Then re-run this script.")
        return 1

    print(f"\nPages found: {len(items)}")
    for p in items:
        print(f"  - {p['name']}  ({p['id']})")

    page = items[0]
    save("FB_PAGE_ID", page["id"])
    save("FB_PAGE_TOKEN", page["access_token"])
    print(f"\nCHOSEN PAGE: {page['name']}  ({page['id']})")
    print("page token saved — it does not expire as long as the app is not deleted")
    print("queue rows must use channel=facebook_page")
    return 0


if __name__ == "__main__":
    sys.exit(main())
