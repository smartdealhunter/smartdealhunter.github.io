"""Batch render: 80 product videos, fully headless.

Per product: narration (edge-tts) -> 7 HTML cards -> Chrome headless screenshots -> ffmpeg.
Resumable: skips any product whose mp4 already exists.

python3 make_batch.py [limit]
"""
import csv, json, os, re, subprocess, sys, html as H

BASE = os.path.dirname(os.path.abspath(__file__))
BATCH = os.path.join(BASE, "data", "batch80.json")
IMGDIR = os.path.join(BASE, "media", "products", "img")
OUTDIR = os.path.join(BASE, "media", "products", "out")
ADIR = os.path.join(BASE, "media", "audio")
FDIR = os.path.join(BASE, "media", "batch_frames")
CDIR = os.path.join(BASE, "media", "batch_cards")
for d in (OUTDIR, ADIR, FDIR, CDIR):
    os.makedirs(d, exist_ok=True)

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
EDGE = os.path.join(os.environ.get("LOCALAPPDATA", ""),
                    r"hermes\installs\67141ed746067f97\environments\464564ab18a6474ebe66daddd19da972\venv\Scripts\edge-tts.exe")

PITCH = {
    "air-fryers": ("a family dinner without heating the whole oven", "you want a rotisserie or a full-size dehydrator"),
    "coffee-makers": ("one good cup fast, without a cafe run", "you grind single-dose and want full control over extraction"),
    "blenders": ("smoothies and sauces without sieving", "you need to crush ice all day at a juice bar"),
}
LABEL = {"air-fryers": ("air fryer", "Kitchen"), "coffee-makers": ("coffee maker", "Kitchen"), "blenders": ("blender", "Kitchen")}

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
body{width:1920px;height:1080px;overflow:hidden;font-family:"Segoe UI",system-ui,sans-serif;background:#070B10}
.c{width:1920px;height:1080px;padding:90px 100px;display:flex;align-items:center;color:#fff;position:relative;
   background:radial-gradient(1000px 760px at 84% 2%,rgba(52,211,153,.17),transparent 62%),
              radial-gradient(700px 520px at 0% 100%,rgba(56,189,248,.09),transparent 60%),#070B10}
.row{display:flex;gap:60px;align-items:center;width:100%}
.col{flex:1;min-width:0}
.shot{width:700px;height:800px;flex:none;border-radius:30px;background:#F7FAFC;display:flex;
      align-items:center;justify-content:center;padding:34px;box-shadow:0 30px 66px rgba(0,0,0,.45)}
.shot img{max-width:100%;max-height:100%;object-fit:contain}
.tag{font-size:25px;letter-spacing:.30em;color:#34d399;font-weight:700;text-transform:uppercase;margin-bottom:24px}
h1{font-size:74px;line-height:1.07;font-weight:800;letter-spacing:-.025em}
h1.xl{font-size:98px}
h1.sm{font-size:60px}
.big{font-size:270px;font-weight:800;line-height:.86;color:#34d399;letter-spacing:-.05em}
.stars{font-size:46px;color:#F5C451;font-weight:800;margin-top:10px}
.lead{font-size:33px;line-height:1.42;color:#C7D2DE;margin-top:26px}
.rule{width:116px;height:7px;background:#34d399;border-radius:4px;margin:28px 0}
.chips{display:flex;gap:20px;margin-top:40px;flex-wrap:wrap}
.chip{background:rgba(52,211,153,.10);border:2px solid rgba(52,211,153,.42);color:#8FF0C6;
      padding:20px 34px;border-radius:15px;font-size:38px;font-weight:800}
.cta{margin-top:36px;background:#34d399;color:#04140C;font-weight:800;font-size:40px;
     padding:24px 42px;border-radius:17px;display:inline-block}
.url{font-size:32px;color:#34d399;font-weight:700;margin-top:30px}
.foot{position:absolute;bottom:44px;left:100px;font-size:21px;letter-spacing:.24em;color:#4B5F72;text-transform:uppercase}
.two{display:flex;gap:52px;margin-top:30px}
.two>div{flex:1;background:rgba(255,255,255,.045);border-radius:20px;padding:36px}
.two h3{font-size:24px;letter-spacing:.22em;text-transform:uppercase;color:#8FA3B6;margin-bottom:16px}
.two p{font-size:34px;line-height:1.36}
"""


def clean(n):
    return re.sub(r"\s+", " ", n.split("|")[0]).strip()[:80]


def specs_of(name):
    out = []
    for m in re.finditer(r"(\d[\d,.]*\s?(?:W|Qt|qt|quarts?|QT|oz|lbs?|in\b|PSI|psi|RPM|V\b|mAh|L\b|liters?))", name):
        s = re.sub(r"\s+", " ", m.group(1)).strip()
        if s.lower() not in [o.lower() for o in out]:
            out.append(s)
    return out[:3]


def narration(p):
    name, stars, rank, sub = clean(p["name"]), p["stars"] or "—", p["rank"], p["subcategory"]
    noun, _ = LABEL[sub]
    good, skip = PITCH[sub]
    sp = specs_of(p["name"])
    spec_line = (", ".join(sp) + "." if sp else "the listing publishes very little beyond the headline figure.")
    return (
        f"{name}. This is the number {rank} {noun} on the list I put together — rated {stars} out of five by buyers, "
        f"and ranked by bestseller position rather than by what the box claims. Here is what actually matters. "
        f"That number in front of you — {stars} stars — is an average. It tells you most people were satisfied. "
        f"It does not tell you whether you will be, and the complaints are where the truth lives. "
        f"On the specification: {spec_line} "
        f"Buy it if you want {good}. Skip it if {skip}, because a {noun} will not do that job no matter what the listing implies. "
        f"I have ranked every product in this category on one page, with the specifications each one publishes and the complaints buyers keep repeating. "
        f"That link is pinned in the first comment. Use it — the current price is on the page, not in this video, because prices move every week. "
        f"If you buy through that link it costs you nothing, and the site earns a small commission. That is what pays for these videos."
    )


def card(kind, p, img, total):
    name, stars, rank = clean(p["name"]), p["stars"] or "—", p["rank"]
    safe = H.escape(name).replace("-", "&#8209;")   # keep 6-in-1 on one line
    noun, cat = LABEL[p["subcategory"]]
    good, skip = PITCH[p["subcategory"]]
    sp = specs_of(p["name"])
    foot = '<div class="foot">Smart Deal Hunter</div>'
    url = f"smartdealhunter.github.io/{cat.lower()}/{p['subcategory']}/"
    if kind == 0:
        inner = f'<div class="tag">{noun.title()}s &middot; #{rank} of {total} compared</div><h1 class="xl">{safe}</h1><div class="rule"></div><div class="lead">What the listing actually says &mdash; and who should skip it.</div>'
    elif kind == 1:
        inner = f'<div class="tag">Buyer rating</div><div class="big">{H.escape(str(stars))}</div><div class="stars">&#9733; out of 5 &middot; #{rank} in its category</div><div class="rule"></div><div class="lead">An average tells you most buyers were satisfied. Not that you will be. The complaints matter more than the score.</div>'
    elif kind == 2:
        chips = "".join(f'<div class="chip">{H.escape(s)}</div>' for s in sp) or '<div class="chip">see the spec sheet</div>'
        inner = f'<div class="tag">The spec sheet</div><h1>Three numbers worth knowing.</h1><div class="chips">{chips}</div><div class="lead" style="margin-top:44px">Everything else on the box is a restatement or a marketing decision.</div>'
    elif kind == 3:
        inner = f'<div class="tag">Fit</div><h1 class="sm">Buy it if &mdash; skip it if.</h1><div class="two"><div><h3>Buy it if</h3><p>{H.escape(good[0].upper()+good[1:])}.</p></div><div><h3>Skip it if</h3><p>{H.escape(skip[0].upper()+skip[1:])}.</p></div></div>'
    elif kind == 4:
        inner = '<div class="tag">Everything I compared</div><h1 class="xl">The full ranked table is pinned in the first comment.</h1><div class="rule"></div><div class="lead">Every product, the specs each one publishes, and the complaints buyers repeat.</div>'
    elif kind == 5:
        inner = '<div class="tag">Price</div><h1>No price on screen &mdash; on purpose.</h1><div class="rule"></div><div class="lead">Amazon prices change weekly, so a number burned into a video is wrong within days. The linked page shows today\'s price.</div>'
    else:
        inner = f'<div class="tag">Link in the first comment</div><h1 class="sm">{safe}</h1><div class="rule"></div><div class="lead">The ranked table, the specs and the complaints are on the page. Buying through that link costs you nothing.</div><div class="cta">Open the pinned comment &rarr;</div><div class="url">{url}</div>'
    photo = f'<div class="shot"><img src="file:///{img}"></div>' if (img and kind in (0, 2, 6)) else ""
    return f'<div class="c"><div class="row"><div class="col">{inner}</div>{photo}</div>{foot}</div>'


def build(p, total):
    asin = p["asin"]
    img = ""
    for ext in (".png", ".jpg", ".jpeg"):
        c = os.path.join(IMGDIR, asin + ext)
        if os.path.exists(c):
            img = c.replace("\\", "/")
            break

    mp3 = os.path.join(ADIR, f"b-{asin}.mp3")
    if not os.path.exists(mp3):
        txt = narration(p)
        r = subprocess.run([EDGE, "--voice", "en-US-AriaNeural", "--text", txt, "--write-media", mp3],
                           capture_output=True, text=True)
        if not os.path.exists(mp3):
            print(f"  TTS FAILED {asin}: {r.stderr[:120]}")
            return False

    frames = []
    for k in range(7):
        hpath = os.path.join(CDIR, f"{asin}_{k}.html")
        open(hpath, "w", encoding="utf-8").write(
            f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{card(k, p, img, total)}</body></html>")
        fpath = os.path.join(FDIR, f"{asin}_{k}.png")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                        "--force-device-scale-factor=1", "--window-size=1920,1080",
                        f"--screenshot={fpath}", "file:///" + hpath.replace("\\", "/")],
                       capture_output=True)
        if not os.path.exists(fpath):
            print(f"  SHOT FAILED {asin} card {k}")
            return False
        frames.append(fpath)

    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "default=nw=1:nk=1", mp3], capture_output=True, text=True).stdout.strip() or 0)
    w = [0.11, 0.13, 0.14, 0.17, 0.14, 0.13, 0.18]
    lines = []
    for k, fr in enumerate(frames):
        lines += [f"file '{fr}'", f"duration {round(dur*w[k],2)}"]
    lines.append(f"file '{frames[-1]}'")
    lst = os.path.join(CDIR, f"{asin}.txt")
    open(lst, "w").write("\n".join(lines) + "\n")
    out = os.path.join(OUTDIR, f"{asin}.mp4")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                        "-i", mp3, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                        "-pix_fmt", "yuv420p", "-r", "25", "-c:a", "aac", "-b:a", "128k",
                        "-shortest", "-movflags", "+faststart", out], capture_output=True, text=True)
    if not os.path.exists(out):
        print(f"  FFMPEG FAILED {asin}: {r.stderr[:160]}")
        return False
    print(f"  OK {asin} {dur:5.1f}s photo={'y' if img else 'n'} {os.path.getsize(out)//1024}KB")
    return True


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    batch = json.load(open(BATCH, encoding="utf-8"))[:limit]
    total = len(batch)
    ok = 0
    for i, p in enumerate(batch, 1):
        if os.path.exists(os.path.join(OUTDIR, p["asin"] + ".mp4")):
            print(f"[{i}/{total}] skip {p['asin']} (exists)"); ok += 1; continue
        print(f"[{i}/{total}] {p['asin']} {clean(p['name'])[:52]}")
        if build(p, total):
            ok += 1
    print(f"\nrendered {ok}/{total}")


if __name__ == "__main__":
    main()
