"""Generate per-product video cards (HTML) from products.csv.

No Amazon listing photography is used: every visual is our own typography and
data (name, rating, bestseller rank, published specs). That keeps the video
publishable under both Amazon's IP License and YouTube's policy.

Output: media/cards/products.html  +  media/products/manifest.json
"""
import csv, html, json, os, re, sys

BASE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(BASE, "data", "products.csv")
CFG = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
OUT_HTML = os.path.join(BASE, "media", "cards", "products.html")
MANIFEST = os.path.join(BASE, "media", "products", "manifest.json")

SPEC_RE = re.compile(
    r"(\d[\d,.]*\s?(?:W|watts?|Qt|qt|quarts?|QT|in\b|inch(?:es)?|lb|lbs|PSI|psi|RPM|V\b|mAh|"
    r"cu\.?\s?ft|L\b|liters?|litres?|GHz|GB|mm|cm|ft|oz|Ah))")

PITCH = {
    "air-fryers": ("a family dinner without heating the whole oven",
                   "you want a rotisserie or a full-size dehydrator"),
    "coffee-makers": ("one cup fast without a cafe run",
                      "you grind beans fresh every morning and want full control"),
    "blenders": ("smoothies and sauces without sieving",
                 "you need to crush ice all day at a juice bar"),
    "stand-mixers": ("bread dough and cake batter without wearing out your arm",
                     "you only ever whisk cream by hand"),
    "vacuums": ("pet hair and crumbs without dragging a cord",
                "you have only bare floors and no pets"),
    "skin-care": ("a straightforward routine that does not irritate",
                  "you are chasing a prescription-strength active"),
    "bedding": ("a bed that sleeps cool and stays on a deep mattress",
                "you need hotel-stiff ironed sheets"),
    "pressure-cookers": ("beans and stews in a third of the time",
                         "you mostly cook rice and pasta"),
}


def specs_of(row):
    found = []
    for m in SPEC_RE.finditer(row.get("name", "") + " " + row.get("specs", "")):
        s = re.sub(r"\s+", " ", m.group(1)).strip()
        if s.lower() not in [f.lower() for f in found]:
            found.append(s)
    return found[:3]


def clean_name(n):
    n = n.split("|")[0]
    n = re.sub(r"\s*[-–,]\s*(Black|Grey|Gray|White|Silver|Stainless.*|Red|Blue)$", "", n, flags=re.I)
    return re.sub(r"\s+", " ", n).strip()[:78]


def build(rows, label, cat, total):
    S = []
    for r in rows:
        name = clean_name(r["name"])
        stars = r.get("stars", "") or "—"
        rank = r.get("rank", "")
        specs = specs_of(r)
        good, skip = PITCH.get(r["subcategory"], ("everyday use", "you need professional capacity"))
        S.append([("hook", name, rank, total),
                  ("rating", stars, rank),
                  ("specs", specs),
                  ("who", good, skip),
                  ("cta1", None, None),
                  ("price", None, None),
                  ("cta2", name, None)])
    return S


CSS = """
*{margin:0;padding:0;box-sizing:border-box}
body{width:1920px;background:#070B10;font-family:"Segoe UI",system-ui,sans-serif}
.c{width:1920px;height:1080px;padding:90px 100px;display:flex;flex-direction:column;align-items:center;
   justify-content:center;color:#fff;position:relative;
   background:radial-gradient(1000px 760px at 82% 4%,rgba(52,211,153,.16),transparent 62%),
              radial-gradient(760px 560px at 0% 100%,rgba(56,189,248,.09),transparent 60%),#070B10}
.row{display:flex;gap:64px;align-items:center;width:100%}
.row.solo{display:block}
.col{flex:1;min-width:0}
.shot{width:720px;height:800px;flex:none;border-radius:32px;background:#F7FAFC;
      display:flex;align-items:center;justify-content:center;padding:36px;
      box-shadow:0 34px 70px rgba(0,0,0,.45)}
.shot img{max-width:100%;max-height:100%;object-fit:contain}
.tag{font-size:26px;letter-spacing:.30em;color:#34d399;font-weight:700;text-transform:uppercase;margin-bottom:26px}
h1{font-size:76px;line-height:1.06;font-weight:800;letter-spacing:-.025em}
h1.xl{font-size:104px}
.big{font-size:280px;font-weight:800;line-height:.86;color:#34d399;letter-spacing:-.05em}
.stars{font-size:56px;color:#F5C451;font-weight:800;margin-top:6px;letter-spacing:.03em}
.lead{font-size:34px;line-height:1.42;color:#C7D2DE;margin-top:28px;max-width:1500px}
.rule{width:120px;height:7px;background:#34d399;border-radius:4px;margin:30px 0}
.chips{display:flex;gap:22px;margin-top:44px;flex-wrap:wrap}
.chip{background:rgba(52,211,153,.10);border:2px solid rgba(52,211,153,.42);color:#8FF0C6;
      padding:22px 36px;border-radius:16px;font-size:40px;font-weight:800;letter-spacing:.01em}
.cta{margin-top:40px;background:#34d399;color:#04140C;font-weight:800;font-size:42px;
     padding:26px 44px;border-radius:18px;display:inline-block}
.url{font-size:34px;color:#34d399;font-weight:700;margin-top:34px;word-break:break-all}
.foot{position:absolute;bottom:48px;left:110px;font-size:22px;letter-spacing:.24em;color:#4B5F72;text-transform:uppercase}
.two{display:flex;gap:60px;margin-top:34px}
.two > div{flex:1;background:rgba(255,255,255,.04);border-radius:22px;padding:40px}
.two h3{font-size:26px;letter-spacing:.22em;text-transform:uppercase;color:#8FA3B6;margin-bottom:18px}
.two p{font-size:36px;line-height:1.36;color:#fff}
"""


def card_html(scene, data, label, cat, img=None):
    kind = scene[0]
    foot = '<div class="foot">Smart Deal Hunter</div>'
    url = f"smartdealhunter.github.io/{cat}/"
    inner = ""
    if kind == "hook":
        name, rank, total = scene[1], scene[2], scene[3]
        inner = f"""<div class="tag">{html.escape(label)} &middot; #{rank} of {total} compared</div>
<h1 class="xl">{html.escape(name)}</h1><div class="rule"></div>
<div class="lead">What the listing actually says &mdash; and who should skip it.</div>"""
    elif kind == "rating":
        stars, rank = scene[1], scene[2]
        inner = f"""<div class="tag">Buyer rating</div>
<div class="big">{html.escape(str(stars))}</div>
<div class="stars">&#9733; out of 5 &middot; #{rank} in its category</div><div class="rule"></div>
<div class="lead">A rating is an average. It tells you most buyers were satisfied &mdash; not that you will be. The complaints matter more.</div>"""
    elif kind == "specs":
        chips = "".join(f'<div class="chip">{html.escape(s)}</div>' for s in (scene[1] or []))
        if not chips:
            chips = '<div class="chip">see the full spec sheet</div>'
        inner = f"""<div class="tag">What the spec sheet says</div>
<h1>Three numbers worth knowing.</h1><div class="chips">{chips}</div>
<div class="lead" style="margin-top:46px">Everything else on the box is either a restatement or a marketing decision.</div>"""
    elif kind == "who":
        good, skip = scene[1], scene[2]
        inner = f"""<div class="tag">Fit</div><h1>Buy it if &mdash; skip it if.</h1>
<div class="two"><div><h3>Buy it if</h3><p>{html.escape(good[0].upper()+good[1:])}.</p></div>
<div><h3>Skip it if</h3><p>{html.escape(skip[0].upper()+skip[1:])}.</p></div></div>"""
    elif kind == "cta1":
        inner = f"""<div class="tag">Everything I compared</div>
<h1 class="xl">The full ranked table is pinned in the first comment.</h1>
<div class="rule"></div><div class="lead">Every product, the specs each one publishes, and the complaints buyers repeat.</div>"""
    elif kind == "price":
        inner = f"""<div class="tag">Price</div><h1>No price on screen &mdash; on purpose.</h1>
<div class="rule"></div><div class="lead">Amazon prices change weekly, so a number burned into a video is wrong within days. The page linked in the first comment shows today's price.</div>"""
    elif kind == "cta2":
        name = scene[1]
        inner = f"""<div class="tag">Link in the first comment</div>
<h1>{html.escape(name)}</h1><div class="rule"></div>
<div class="lead">The ranked table, the specs and the complaints are on the page. If you buy through that link, the site earns a commission &mdash; it costs you nothing.</div>
<div class="cta">Open the pinned comment &rarr;</div>
<div class="url">{url}</div>"""

    photo = f'<div class="shot"><img src="{img}"></div>' if (img and kind in ("hook", "specs", "cta2")) else ""
    cls = "row" if photo else "row solo"
    return f'<div class="c"><div class="{cls}"><div class="col">{inner}</div>{photo}</div>{foot}</div>'


def main(sub="air-fryers", cat="kitchen", label="Air fryers", limit=5):
    rows = [r for r in csv.DictReader(open(CSV, encoding="utf-8"))
            if r["subcategory"] == sub and r.get("verified", "").lower() == "y"]
    rows.sort(key=lambda x: int(x["rank"] or 99))
    rows = rows[:limit]
    total = len([r for r in csv.DictReader(open(CSV, encoding="utf-8"))
                 if r["subcategory"] == sub and r.get("verified", "").lower() == "y"])

    scenes = build(rows, label, cat, total)
    imgdir = os.path.join(BASE, "media", "products", "img")
    parts, manifest = [], []
    for idx, (row, sc) in enumerate(zip(rows, scenes)):
        asin = row["asin"]
        photo = ""
        for ext in (".png", ".jpg", ".jpeg"):
            p = os.path.join(imgdir, asin + ext)
            if os.path.exists(p):
                photo = "file:///" + p.replace("\\", "/")
                break
        manifest.append({"asin": asin, "name": clean_name(row["name"]),
                         "slug": sub, "cat": cat, "scenes": len(sc), "index": idx,
                         "photo": os.path.basename(photo) if photo else ""})
        for s in sc:
            parts.append(card_html(s, row, label, cat, photo))
    os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    open(OUT_HTML, "w", encoding="utf-8").write(
        f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
        + "".join(parts) + "</body></html>")
    json.dump(manifest, open(MANIFEST, "w", encoding="utf-8"), indent=1)
    print(f"{len(rows)} products x 7 scenes = {len(parts)} cards -> {OUT_HTML}")
    for m in manifest:
        print(f"  {m['asin']}  {m['name'][:60]}")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], a[2], int(a[3])) if len(a) >= 4 else main()
