"""Upload every rendered batch video as it appears. Ledger keeps it idempotent."""
import json, os, subprocess, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import youtube_upload as Y

BASE = os.path.dirname(os.path.abspath(__file__))
BATCH = os.path.join(BASE, "data", "batch80.json")
LEDGER = os.path.join(BASE, "data", "uploaded.json")
OUT = os.path.join(BASE, "media", "products", "out")
SUBCAT_PAGE = {"air-fryers": "kitchen", "coffee-makers": "kitchen", "blenders": "kitchen"}


def load(p, default):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def title_for(p):
    name = p["name"].split("|")[0].strip()
    name = " ".join(name.split()[:9]).rstrip(",–-")
    return f"{name} Review 2026 — Worth It or Skip It?"


def valid(p):
    """A file may only be uploaded once ffmpeg has finished writing it."""
    if not os.path.exists(p) or os.path.getsize(p) < 200_000:
        return False
    age = time.time() - os.path.getmtime(p)
    if age < 90:                      # still being written, or just finished
        return False
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", p], capture_output=True, text=True)
    try:
        return float(r.stdout.strip()) >= 60
    except ValueError:
        return False


def prune_ledger(done, cfg):
    """Drop entries whose video YouTube deleted or failed to process."""
    ids = [(k, v["video"]) for k, v in done.items() if v.get("video")]
    if not ids:
        return done
    tok = Y.access_token(cfg)
    alive = set()
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        q = ("https://www.googleapis.com/youtube/v3/videos?part=status&id="
             + ",".join(v for _, v in chunk))
        try:
            r = json.loads(urllib.request.urlopen(
                urllib.request.Request(q, headers={"Authorization": "Bearer " + tok}), timeout=60
            ).read().decode())
            for it in r.get("items", []):
                if it["status"].get("uploadStatus") == "processed":
                    alive.add(it["id"])
        except Exception as e:
            print("ledger prune failed:", str(e)[:80], flush=True)
            return done
    dropped = [k for k, v in done.items() if v.get("video") and v["video"] not in alive]
    for k in dropped:
        done.pop(k, None)
    print(f"ledger: {len(dropped)} entries dropped (deleted by YouTube), {len(done)} kept", flush=True)
    return done


def main():
    batch = load(BATCH, [])
    done = load(LEDGER, {})
    cfg = Y.load_env()
    done = prune_ledger(done, cfg)
    json.dump(done, open(LEDGER, "w", encoding="utf-8"), indent=1)
    token = None
    idle = 0
    while True:
        token = token or Y.access_token(cfg)
        progressed = False
        for p in batch:
            asin = p["asin"]
            if asin in done:
                continue
            mp4 = os.path.join(OUT, asin + ".mp4")
            if not valid(mp4):
                continue
            page = f"{Y.SITE}/{SUBCAT_PAGE.get(p['subcategory'], 'home')}/{p['subcategory']}/"
            try:
                vid, _ = Y.upload(mp4, p["subcategory"], "public", token,
                                  title=title_for(p), page=page)
                Y.first_comment(vid, page, token)
                done[asin] = {"video": vid, "title": title_for(p), "at": time.strftime("%Y-%m-%d %H:%M")}
                json.dump(done, open(LEDGER, "w", encoding="utf-8"), indent=1)
                progressed = True
                print(f"[{len(done)}/{len(batch)}] {asin} -> {vid}", flush=True)
            except Exception as e:
                print(f"FAIL {asin}: {str(e)[:120]}", flush=True)
                try:
                    token = Y.access_token(cfg)
                except Exception:
                    pass
            time.sleep(4)
        if len(done) >= len(batch):
            print("all uploaded", flush=True)
            return
        idle = 0 if progressed else idle + 1
        if idle >= 20:            # ~10 min with nothing new -> render finished early
            print(f"stopping: nothing new for 10 min, {len(done)}/{len(batch)} uploaded", flush=True)
            return
        time.sleep(30)


if __name__ == "__main__":
    main()
