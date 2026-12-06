#!/usr/bin/env python3
"""
One-time Pinterest authorisation. Also fetches your board IDs automatically.

You only need a Client ID + Client Secret from developers.pinterest.com. This script:

  1. starts a local server on http://localhost:8766/callback
  2. prints the consent URL (and opens it)
  3. captures the code, exchanges it for an access token
  4. lists your boards and writes NAME->ID pairs into marketing.env as JSON
  5. verifies by printing each board it found

Usage:
    python pinterest_auth.py                          # read client id/secret from marketing.env
    python pinterest_auth.py <client_id> <client_secret>

If Pinterest rejects the loopback redirect, it prints what to add to the app's
"Redirect URIs" field and stops — that is a one-line fix in their dashboard.
"""
import base64, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(ROOT, "marketing.env")
REDIRECT = "http://localhost:8766/callback"
AUTH = "https://www.pinterest.com/oauth/"
TOKEN = "https://api.pinterest.com/v5/oauth/token"
API = "https://api.pinterest.com/v5"
SCOPES = "pins:write,boards:read,boards:write"
WANTED_BOARDS = ["Espresso at Home", "Workshop & Power Tools", "Kitchen Appliances",
                 "Home Improvement", "Car Gear & Dash Cams"]
held = {}


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "code" in q:
            held["code"] = q["code"][0]
            body = b"<h2>Pinterest authorised.</h2><p>Return to the terminal.</p>"
            self.send_response(200)
        else:
            held["error"] = q.get("error", ["no code"])[0]
            body = f"<h2>Failed: {held['error']}</h2>".encode()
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
    lines, seen = [], set()
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            m = re.match(r"^([A-Z_]+)=", line.strip())
            if m and m.group(1) in updates:
                lines.append(f"{m.group(1)}={updates[m.group(1)]}\n"); seen.add(m.group(1))
            else:
                lines.append(line)
    for k, v in updates.items():
        if k not in seen:
            lines.append(f"{k}={v}\n")
    open(ENV, "w", encoding="utf-8").write("".join(lines))


def main():
    env = read_env()
    cid = sys.argv[1] if len(sys.argv) > 2 else env.get("PINTEREST_CLIENT_ID", "")
    sec = sys.argv[2] if len(sys.argv) > 2 else env.get("PINTEREST_CLIENT_SECRET", "")

    if not cid or not sec or "REPLACE" in cid:
        print("=== Pinterest authorisation ===")
        print("\nNo client id/secret yet. Get both in ~4 minutes:")
        print("  1. developers.pinterest.com -> My apps -> Create app")
        print("     (name/description can be anything; you can leave it unsubmitted for personal use)")
        print("  2. In the app, add this exact Redirect URI:  " + REDIRECT)
        print("  3. Copy the App ID (client id) and App secret key")
        print("\nThen run:  python pinterest_auth.py <client_id> <client_secret>")
        return 2

    print("=== Pinterest authorisation ===")
    print(f"client id: {cid[:8]}...{cid[-4:]} ({len(cid)} chars)")
    url = (f"{AUTH}?client_id={urllib.parse.quote(cid)}&redirect_uri={urllib.parse.quote(REDIRECT, safe='')}"
           f"&response_type=code&scope={urllib.parse.quote(SCOPES)}")
    print("\nOpen and approve:\n\n" + url + "\n")
    try:
        import webbrowser; webbrowser.open(url)
    except Exception:
        pass

    if "--manual" in sys.argv:
        print("Paste the FULL url your browser landed on after approving (it contains ?code=...):")
        pasted = input("> ").strip()
        m = re.search(r"[?&]code=([^&]+)", pasted)
        if m:
            held["code"] = m.group(1)
            print("code captured")
        else:
            print("no ?code= found in that url")
    else:
        print("waiting for approval (5 minutes)...")
        srv = HTTPServer(("127.0.0.1", 8766), H); srv.timeout = 2
        start = time.time()
        while not held and time.time() - start < 300:
            srv.handle_request()

    if "code" not in held:
        err = held.get("error", "timed out")
        print("no code:", err)
        if err in ("invalid_client", "unauthorized_client"):
            print("  -> client id/secret wrong, or the app is still in draft without a redirect URI set")
        return 3

    basic = base64.b64encode(f"{cid}:{sec}".encode()).decode()
    body = urllib.parse.urlencode({"grant_type": "authorization_code", "code": held["code"],
                                   "redirect_uri": REDIRECT}).encode()
    req = urllib.request.Request(TOKEN, data=body, headers={
        "Authorization": f"Basic {basic}",
        "Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            tok = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        print("token exchange failed:", e.code, e.read().decode("utf-8", "ignore")[:300])
        return 3

    access = tok.get("access_token")
    if not access:
        print("no access_token in response:", str(tok)[:200]); return 3

    # fetch boards -> build the name->id map the publisher expects
    boards = {}
    bookmark = None
    while True:
        q = {"page_size": 100}
        if bookmark:
            q["bookmark"] = bookmark
        b_req = urllib.request.Request(f"{API}/boards?" + urllib.parse.urlencode(q),
                                       headers={"Authorization": f"Bearer {access}"})
        try:
            with urllib.request.urlopen(b_req, timeout=30) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            print("could not list boards:", e.code, e.read().decode("utf-8", "ignore")[:200])
            break
        for b in data.get("items", []):
            boards[b.get("name", "")] = b.get("id", "")
        bookmark = data.get("bookmark")
        if not bookmark:
            break

    # create any board the queue needs but the account does not have yet
    missing = [b for b in WANTED_BOARDS if b not in boards]
    if missing:
        print(f"\ncreating {len(missing)} missing board(s): {', '.join(missing)}")
        for name in missing:
            try:
                req_b = urllib.request.Request(f"{API}/boards",
                                               data=json.dumps({"name": name, "description": ""}).encode(),
                                               headers={"Authorization": f"Bearer {access}",
                                                        "Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req_b, timeout=30) as r:
                    nb = json.loads(r.read().decode())
                    boards[nb.get("name", name)] = nb.get("id", "")
                    print(f"   created: {nb.get('name')} -> {nb.get('id')}")
            except urllib.error.HTTPError as e:
                print(f"   could not create '{name}': HTTP {e.code} {e.read().decode('utf-8','ignore')[:120]}")
            except Exception as e:
                print(f"   could not create '{name}': {e}")

    print(f"\nboards found: {len(boards)}")
    for name, bid in boards.items():
        print(f"   {name}  ->  {bid}")

    write_env({"PINTEREST_CLIENT_ID": cid, "PINTEREST_CLIENT_SECRET": sec,
               "PINTEREST_TOKEN": access, "PINTEREST_BOARDS": json.dumps(boards, ensure_ascii=False)})
    print("\nsaved to marketing.env")

    if boards:
        print("\nPinterest channel is ready. Next: add PINTEREST_TOKEN and PINTEREST_BOARDS as repo secrets.")
    else:
        print("\nNo boards yet — create 5 boards in Pinterest, then run: python pinterest_auth.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
