#!/usr/bin/env python3
"""
Test a Pinterest v5 token: what it can see, what it can do.

Works with the quick-activation token (read-only scopes) as a diagnostic, and with
the full OAuth token afterwards. Reads PINTEREST_TOKEN from marketing.env.

    python pinterest_check.py
"""
import json, os, sys, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(ROOT, "marketing.env")
API = "https://api.pinterest.com/v5"
WANTED = ["Espresso at Home", "Workshop & Power Tools", "Kitchen Appliances",
          "Home Improvement", "Car Gear & Dash Cams"]


def env():
    d = {}
    for line in open(ENV, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip().strip('"').strip("'")
    return d


def get(url, token):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode("utf-8", "ignore")[:220]}
    except Exception as e:
        return 0, {"error": f"{type(e).__name__}: {e}"}


def main():
    cfg = env()
    tok = cfg.get("PINTEREST_TOKEN", "")
    if not tok or tok.startswith("REPLACE"):
        print("No PINTEREST_TOKEN in marketing.env.")
        print("Paste the token from developers.pinterest.com after generating it:")
        print("  PINTEREST_TOKEN=pina_...")
        return 2

    print(f"token: {tok[:10]}…{tok[-6:]} ({len(tok)} chars)\n")

    st, me = get(f"{API}/user_account", tok)
    if st == 200:
        print(f"account  : @{me.get('username','?')}  ({me.get('account_type','?')})")
    else:
        print(f"account  : HTTP {st} {str(me)[:120]}")

    st, boards = get(f"{API}/boards?page_size=100", tok)
    if st != 200:
        print(f"boards   : HTTP {st} {str(boards)[:180]}")
        return 1

    boards = boards if isinstance(boards, dict) else {}
    items = boards.get("items", [])
    names = {b.get("name"): b.get("id") for b in items}
    print(f"boards   : {len(items)}")
    for n, i in names.items():
        mark = "  <- needed" if n in WANTED else ""
        print(f"   {n}  ->  {i}{mark}")

    missing = [w for w in WANTED if w not in names]
    print(f"\nneeded boards present: {len(WANTED) - len(missing)}/{len(WANTED)}")
    if missing:
        print("missing:", ", ".join(missing))
        print("\nCreate them in the Pinterest UI (Boards -> Create), or authorise the app with")
        print("boards:write via pinterest_auth.py and they will be created automatically.")

    print("\nwrite capability: the quick-activation token cannot create pins. "
          "Publishing needs the OAuth flow (pinterest_auth.py).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
