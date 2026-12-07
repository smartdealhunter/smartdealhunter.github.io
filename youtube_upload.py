"""Upload a rendered video to YouTube and pin the affiliate link in the first comment.

python3 youtube_upload.py <video.mp4> <category-slug> [--private|--unlisted|--public]

Reads GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN from marketing.env.
Stdlib only: resumable upload via urllib.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(ROOT, "marketing.env")
SITE = "https://smartdealhunter.github.io"
DISCLOSURE = "As an Amazon Associate I earn from qualifying purchases."

LABELS = {
    "air-fryers": ("Air Fryers", "kitchen"), "coffee-makers": ("Coffee Makers", "kitchen"),
    "blenders": ("Blenders", "kitchen"), "pressure-cookers": ("Electric Pressure Cookers", "kitchen"),
    "stand-mixers": ("Stand Mixers", "kitchen"), "rice-cookers": ("Rice Cookers", "kitchen"),
    "skin-care": ("Skin Care", "beauty"), "hair-care": ("Hair Care", "beauty"),
    "makeup": ("Makeup", "beauty"), "vacuums": ("Vacuums & Carpet Cleaners", "home"),
    "bedding": ("Bedding", "home"), "dog-beds": ("Dog Beds", "pet"),
    "exercise-fitness": ("Exercise & Fitness", "fitness"), "car-seats": ("Car Seats", "baby"),
    "strollers": ("Strollers", "baby"), "table-saws": ("Table Saws", "tools"),
    "impact-drivers": ("Impact Drivers", "tools"), "espresso-machines": ("Espresso Machines", "kitchen"),
    "grills-outdoor-cooking": ("Grills", "yard"), "generators": ("Generators", "yard"),
}


def load_env():
    cfg = {}
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET"):
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    # the YouTube project owns these; fall back to the Blogger project's client
    cfg["CLIENT_ID"] = cfg.get("YT_CLIENT_ID") or cfg.get("GOOGLE_CLIENT_ID", "")
    cfg["CLIENT_SECRET"] = cfg.get("YT_CLIENT_SECRET") or cfg.get("GOOGLE_CLIENT_SECRET", "")
    return cfg


def access_token(cfg):
    data = urllib.parse.urlencode({
        "client_id": cfg["CLIENT_ID"], "client_secret": cfg["CLIENT_SECRET"],
        "refresh_token": cfg["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode())["access_token"]


def upload(path, slug, privacy, token, title=None, page=None):
    label, cat = LABELS.get(slug, (slug.replace("-", " ").title(), "home"))
    page = page or f"{SITE}/{cat}/{slug}/"
    title = title or f"Best {label} 2026 — {label} Worth Buying (and What to Skip)"
    desc = (f"{title}\n\nThe specs that actually matter, who it suits, and who should skip it.\n\n"
            f"Full ranked table with specs, ratings and the complaints buyers repeat:\n{page}\n\n"
            f"Current price is on that page, because it changes.\n\n{DISCLOSURE}\n"
            f"#amazonfinds #AD #affiliate")
    tags = [label, f"best {label.lower()}", "review", "2026", "buying guide", "amazon"]

    size = os.path.getsize(path)
    meta = {"snippet": {"title": title[:100], "description": desc[:4900], "tags": tags,
                        "categoryId": "22"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
    init = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos"
        "?uploadType=resumable&part=snippet,status",
        data=json.dumps(meta).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"},
        method="POST")
    session = urllib.request.urlopen(init, timeout=60).headers["Location"]

    with open(path, "rb") as fh:
        put = urllib.request.Request(session, data=fh.read(), method="PUT",
                                     headers={"Content-Type": "video/mp4", "Content-Length": str(size)})
        with urllib.request.urlopen(put, timeout=900) as r:
            out = json.loads(r.read().decode())
    vid = out["id"]
    print(f"uploaded: https://youtu.be/{vid}  ({privacy})")
    return vid, page


def first_comment(vid, page, token):
    text = (f"Full ranked table — specs, ratings and the complaints buyers repeat:\n{page}\n\n{DISCLOSURE}")
    body = {"snippet": {"videoId": vid,
                        "topLevelComment": {"snippet": {"textOriginal": text}}}}
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, method="POST")
    try:
        out = json.loads(urllib.request.urlopen(req, timeout=60).read().decode())
        cid = out["id"]
        print(f"first comment posted: {cid}")
        return cid
    except urllib.error.HTTPError as e:
        print("comment failed:", e.code, e.read().decode()[:200])
        return None


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    path, slug = sys.argv[1], sys.argv[2]
    privacy = "unlisted"
    for flag in ("private", "public", "unlisted"):
        if f"--{flag}" in sys.argv:
            privacy = flag

    def arg(name):
        return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None

    title_override, page_override = arg("--title"), arg("--page")
    if not os.path.exists(path):
        print("no such file:", path)
        return 2
    cfg = load_env()
    for k in ("CLIENT_ID", "CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        if not cfg.get(k):
            print(f"missing {k} — run python3 youtube_auth.py first")
            return 2
    tok = access_token(cfg)
    vid, page = upload(path, slug, privacy, tok, title=title_override, page=page_override)
    first_comment(vid, page, tok)
    print(f"\nNext: open the video, pin that comment. URL: https://youtu.be/{vid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
