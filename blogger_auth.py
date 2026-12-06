#!/usr/bin/env python3
"""
One-time Blogger authorisation. Replaces the OAuth Playground dance.

You only need a Client ID + Client Secret from Google Cloud Console. This script then:

  1. starts a tiny local server on http://localhost:8765
  2. prints (and opens) the Google consent URL
  3. you click Allow
  4. it captures the code, exchanges it for a refresh token
  5. writes GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / GOOGLE_REFRESH_TOKEN into marketing.env
  6. verifies by calling the Blogger API against your Blog ID and printing the blog name

Usage:
    python blogger_auth.py                       # reads client id/secret from marketing.env
    python blogger_auth.py <client_id> <secret>  # or pass them directly
"""
import json, os, re, sys, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(ROOT, "marketing.env")
SCOPE = "https://www.googleapis.com/auth/blogger"
REDIRECT = "http://localhost:8765"
AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
BLOG_ID_DEFAULT = "6567708631395571788"

code_holder = {}



import re as _re

ID_RE = _re.compile(r"^\d{10,}-[a-z0-9_-]{10,}\.apps\.googleusercontent\.com$")
SECRET_RE = _re.compile(r"^GOCSPX-[A-Za-z0-9_-]{20,}$")


def mask(v):
    if not v:
        return "(empty)"
    if len(v) <= 14:
        return v[:3] + "..." + v[-2:]
    return f"{v[:14]}...{v[-9:]} ({len(v)} chars)"


def validate_credentials(cid, sec):
    """Catch the four mistakes before Google returns invalid_client."""
    problems = []
    cid_s, sec_s = cid.strip(), sec.strip()

    if cid != cid_s or sec != sec_s:
        problems.append("value has leading/trailing whitespace — copy again without spaces")
    if (cid_s.startswith(("'", '"')) or cid_s.endswith(("'", '"'))):
        problems.append("value still has quotes around it — paste the raw value only")

    if sec_s.startswith("GOCSPX-") and not cid_s.startswith("GOCSPX-"):
        pass  # normal shape
    if cid_s.startswith("GOCSPX-"):
        problems.append("the CLIENT ID slot holds a client SECRET (GOCSPX-...) — arguments are swapped")
    if sec_s.endswith(".apps.googleusercontent.com") and not cid_s.endswith(".apps.googleusercontent.com"):
        problems.append("the CLIENT SECRET slot holds the client ID — arguments are swapped")
    if not ID_RE.match(cid_s):
        problems.append("CLIENT ID is not in the expected form: 123456789012-abc123.apps.googleusercontent.com")
        if cid_s.isdigit():
            problems.append("  -> looks like a PROJECT NUMBER or a blog id, not a client id")
        elif cid_s.endswith("apps.googleusercontent.com") and "-" not in cid_s.split(".")[0]:
            problems.append("  -> missing the '-xxxxxxxx' suffix after the dash")
    if not SECRET_RE.match(sec_s):
        problems.append("CLIENT SECRET is not in the expected form: GOCSPX-xxxxxxxxxxxxxxxxxxxx")
        if not sec_s.startswith("GOCSPX-"):
            problems.append("  -> the secret always starts with GOCSPX- ; this is something else")
    return problems, cid_s, sec_s


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "code" in q:
            code_holder["code"] = q["code"][0]
            body = b"<h2>Authorised.</h2><p>Close this tab and return to the terminal.</p>"
            self.send_response(200)
        else:
            err = q.get("error", ["no code"])[0]
            code_holder["error"] = err
            body = f"<h2>Failed: {err}</h2>".encode()
            self.send_response(400)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def read_env():
    d = {}
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip().strip('"').strip("'")
    return d


def write_env(updates):
    lines = []
    seen = set()
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            m = re.match(r"^([A-Z_]+)=", line.strip())
            if m and m.group(1) in updates:
                lines.append(f"{m.group(1)}={updates[m.group(1)]}\n")
                seen.add(m.group(1))
            else:
                lines.append(line)
    for k, v in updates.items():
        if k not in seen:
            lines.append(f"{k}={v}\n")
    open(ENV, "w", encoding="utf-8").write("".join(lines))


def main():
    env = read_env()
    cid = sys.argv[1] if len(sys.argv) > 2 else env.get("GOOGLE_CLIENT_ID", "")
    sec = sys.argv[2] if len(sys.argv) > 2 else env.get("GOOGLE_CLIENT_SECRET", "")
    blog = env.get("BLOGGER_BLOG_ID") or BLOG_ID_DEFAULT

    if not cid or not sec or "REPLACE" in cid:
        print("=== Blogger authorisation ===")
        print("\nNo Client ID / Secret yet. Get them in 4 clicks:")
        print("  1. console.cloud.google.com -> create project (any name)")
        print("  2. APIs & Services -> Library -> search 'Blogger API v3' -> Enable")
        print("  3. APIs & Services -> OAuth consent screen -> External -> add your own email as test user")
        print("  4. APIs & Services -> Credentials -> Create credentials -> OAuth client ID -> Desktop app")
        print("\nThen run:  python blogger_auth.py <client_id> <client_secret>")
        print(f"\nBlog ID already set: {blog}")
        return 2

    print("=== Blogger authorisation ===")
    print(f"blog id : {blog}")
    print(f"client id  : {mask(cid)}")
    print(f"client secret: {mask(sec)}")
    problems, cid, sec = validate_credentials(cid, sec)
    if problems:
        print("\nSTOPPED before calling Google — the credential is malformed:")
        for pr in problems:
            print("  x", pr)
        print("\nRe-copy from: console.cloud.google.com -> APIs & Services -> Credentials")
        print("             -> OAuth 2.0 Client IDs -> the row with type 'Desktop app'")
        return 2
    print("format: OK")
    print("\nStarting local server on", REDIRECT)
    srv = HTTPServer(("127.0.0.1", 8765), Handler)
    srv.timeout = 1

    auth_url = (f"{AUTH}?client_id={urllib.parse.quote(cid)}&redirect_uri={urllib.parse.quote(REDIRECT)}"
                f"&response_type=code&scope={urllib.parse.quote(SCOPE)}"
                f"&access_type=offline&prompt=consent")
    print("\nOpen this URL and click Allow:\n\n" + auth_url + "\n")
    try:
        import webbrowser
        webbrowser.open(auth_url)
    except Exception:
        pass

    print("waiting for you to approve (5 minutes max)...")
    import time
    start = time.time()
    while not code_holder and time.time() - start < 300:
        srv.handle_request()

    if "code" not in code_holder:
        err = code_holder.get("error", "timed out")
        print("no code received:", err)
        if err == "access_denied":
            print("""
403 access_denied — the Google account you signed in with is not a test user
on this OAuth app. Fix in 3 clicks:

  console.cloud.google.com -> APIs & Services -> OAuth consent screen
  -> Audience (or "Test users") -> + ADD USERS -> paste the exact Gmail you
     sign in with -> Save -> wait ~60 s -> run this command again

Notes:
  - "Publishing status: Testing" is fine. You do not need to publish or verify.
  - If you signed in with a different Gmail than the one that owns the project,
    that Gmail must be added to the list, not the owner.
  - Up to 100 test users are allowed; the token still works indefinitely after
    the first consent.""")
        return 3

    body = urllib.parse.urlencode({
        "code": code_holder["code"], "client_id": cid, "client_secret": sec,
        "redirect_uri": REDIRECT, "grant_type": "authorization_code"}).encode()
    req = urllib.request.Request(TOKEN, data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            tok = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        print("token exchange failed:", e.code, e.read().decode("utf-8", "ignore")[:300])
        return 3

    refresh = tok.get("refresh_token")
    if not refresh:
        print("no refresh_token returned — remove the app's previous grant and retry "
              "(Google only issues one on first consent).")
        return 3

    write_env({"BLOGGER_BLOG_ID": blog, "GOOGLE_CLIENT_ID": cid,
               "GOOGLE_CLIENT_SECRET": sec, "GOOGLE_REFRESH_TOKEN": refresh})
    print("refresh token saved to marketing.env")

    # verify against the real blog
    print("\nverifying against Blogger ...")
    with urllib.request.urlopen(urllib.request.Request(
            f"https://www.googleapis.com/blogger/v3/blogs/{blog}",
            headers={"Authorization": f"Bearer {tok['access_token']}"}), timeout=30) as r:
        b = json.loads(r.read().decode())
    print(f"OK — blog '{b.get('name')}' at {b.get('url')}")
    print("\nNext: add these 4 values as GitHub repo Secrets, then the cron posts for you.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
