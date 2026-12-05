#!/usr/bin/env python3
"""
IndexNow submitter — pushes every URL in out/sitemap.xml to the IndexNow endpoints.
Bing, Yandex, Seznam, Naver and DuckDuckGo use this; Google does NOT participate.

Free, no account, no API key beyond the key file the build already emits.
IndexNow is why Bing can index a new page in hours instead of weeks.

    python3 indexnow.py --dry-run     # show what would be sent
    python3 indexnow.py               # submit for real (needs the site to be live)
"""
import json, os, re, sys, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
ENDPOINT = "https://api.indexnow.org/indexnow"   # fans out to all participating engines
HOST = "https://binqo72.github.io"


def main():
    dry = "--dry-run" in sys.argv
    cfg = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
    key = (cfg.get("indexnow_key") or "").strip()
    base = cfg.get("base_url", "").rstrip("/")

    if not key:
        print("no indexnow_key in config.json — run build.py first, or set one")
        return 1
    if not os.path.exists(os.path.join(OUT, "sitemap.xml")):
        print("out/sitemap.xml missing — run build.py first")
        return 1
    if not os.path.exists(os.path.join(OUT, f"{key}.txt")):
        print(f"out/{key}.txt missing — the key file must be live for verification")
        return 1

    with open(os.path.join(OUT, "sitemap.xml"), encoding="utf-8") as fh:
        urls = re.findall(r"<loc>([^<]+)</loc>", fh.read())
    urls = [u for u in urls if u.startswith(base)] or urls

    host = re.sub(r"^https?://", "", urls[0]).split("/")[0] if urls else ""
    payload = {
        "host": host,
        "key": key,
        "keyLocation": f"{base}/{key}.txt",
        "urlList": urls[:10000],
    }

    print(f"host      : {host}")
    print(f"key file  : {payload['keyLocation']}")
    print(f"urls      : {len(payload['urlList'])}")

    if dry:
        print("\n--dry-run: nothing sent. Payload preview:")
        print(json.dumps({**payload, "urlList": payload["urlList"][:4]}, indent=1))
        return 0

    req = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json; charset=utf-8"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"\nHTTP {r.status} — accepted")
            return 0
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:300]
        print(f"\nHTTP {e.code}: {body}")
        if e.code == 403:
            print("403 = key file not reachable. Confirm the site is deployed and "
                  f"{payload['keyLocation']} returns the key.")
        elif e.code == 422:
            print("422 = URLs do not belong to that host, or key mismatch.")
        return 1
    except Exception as e:
        print(f"\nfailed: {type(e).__name__}: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
