"""One-time YouTube OAuth: loopback flow -> refresh token.

Prereq: YouTube Data API v3 enabled in the SAME Google Cloud project whose
client id/secret are already in marketing.env (the Blogger one works).
Run:  python3 youtube_auth.py
You click Allow once in the browser. Nothing is pasted into chat.
"""
import http.server, json, os, socketserver, sys, threading, urllib.error, urllib.parse, urllib.request, webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(ROOT, "marketing.env")
PORT = 8767
SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.force-ssl"]
REDIRECT = f"http://localhost:{PORT}/callback"


def load_env():
    cfg = {}
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"):
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    # YouTube project credentials win over the Blogger ones when both exist
    cfg["GOOGLE_CLIENT_ID"] = cfg.get("YT_CLIENT_ID") or cfg.get("GOOGLE_CLIENT_ID", "")
    cfg["GOOGLE_CLIENT_SECRET"] = cfg.get("YT_CLIENT_SECRET") or cfg.get("GOOGLE_CLIENT_SECRET", "")
    return cfg


def save(key, value):
    lines, found = [], False
    if os.path.exists(ENV):
        lines = open(ENV, encoding="utf-8").read().splitlines()
    for i, line in enumerate(lines):
        if line.startswith(key + "="):
            lines[i] = f"{key}={value}"
            found = True
    if not found:
        lines.append(f"{key}={value}")
    open(ENV, "w", encoding="utf-8").write("\n".join(lines) + "\n")


code_holder = {}


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        code_holder.update({k: v[0] for k, v in q.items()})
        body = b"<h2>Authorised. Close this tab and return to the terminal.</h2>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        threading.Thread(target=self.server.shutdown, daemon=True).start()

    def log_message(self, *a):
        pass


def main():
    cfg = load_env()
    cid, secret = cfg.get("GOOGLE_CLIENT_ID"), cfg.get("GOOGLE_CLIENT_SECRET")
    if not cid or not secret:
        print("Missing GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET in marketing.env.")
        print("Those already exist from the Blogger setup — check the file.")
        return 2

    url = ("https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent"}))
    print("\n1. A browser tab will open. Sign in with the account that owns the channel.")
    print("2. Approve access to YouTube.\n")
    print("If it does not open, paste this URL:\n" + url + "\n")
    try:
        webbrowser.open(url)
    except Exception:
        pass

    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        httpd.timeout = 300
        httpd.serve_forever()

    if "error" in code_holder:
        print("Authorisation failed:", code_holder["error"])
        return 1
    code = code_holder.get("code")
    if not code:
        print("No code returned.")
        return 1

    data = urllib.parse.urlencode({"code": code, "client_id": cid, "client_secret": secret,
                                   "redirect_uri": REDIRECT, "grant_type": "authorization_code"}).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        tok = json.loads(urllib.request.urlopen(req, timeout=60).read().decode())
    except urllib.error.HTTPError as e:
        print("Token exchange failed:", e.code, e.read().decode()[:300])
        if e.code == 403 or "invalid_scope" in str(e.code):
            print("\n-> Enable 'YouTube Data API v3' in the same Google Cloud project, then retry.")
        return 1

    rt = tok.get("refresh_token")
    if not rt:
        print("No refresh_token returned — revoke the app's access and run again.")
        return 1
    save("YOUTUBE_REFRESH_TOKEN", rt)
    print("refresh token saved to marketing.env")

    # prove which channel this is
    ch_req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true",
        headers={"Authorization": f"Bearer {tok['access_token']}"})
    try:
        ch = json.loads(urllib.request.urlopen(ch_req, timeout=45).read().decode())
        item = (ch.get("items") or [{}])[0]
        snip, st = item.get("snippet", {}), item.get("statistics", {})
        print(f"\nCHANNEL READY: {snip.get('title')}  ({item.get('id')})")
        print(f"  subs={st.get('subscriberCount')} videos={st.get('videoCount')} views={st.get('viewCount')}")
    except Exception as e:
        print("channel lookup failed:", e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
