"""Render 1000x1500 Pinterest pin images from our own data (typographic, no stock photos).

python3 make_pins.py [count]
Writes static/pins/<cat>-<sub>.png and data/pins.csv (title, description, link, image)
"""
import csv, json, os, subprocess, sys, html as H

BASE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
LABELS = CFG.get("sub_labels", {})
OUT = os.path.join(BASE, "static", "pins")
TMP = os.path.join(BASE, "data", "pintmp")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
for d in (OUT, TMP):
    os.makedirs(d, exist_ok=True)

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
body{width:1000px;height:1500px;overflow:hidden;font-family:"Segoe UI",system-ui,sans-serif}
.p{width:1000px;height:1500px;padding:80px 74px;display:flex;flex-direction:column;justify-content:flex-start;
   color:#fff;background:radial-gradient(700px 600px at 80% 4%,rgba(52,211,153,.20),transparent 62%),
              radial-gradient(600px 500px at 0% 100%,rgba(56,189,248,.10),transparent 60%),#070B10}
.tag{font-size:30px;letter-spacing:.28em;color:#34d399;font-weight:700;text-transform:uppercase}
h1{font-size:118px;line-height:1.02;font-weight:800;letter-spacing:-.03em;margin-top:34px}
.n{font-size:200px;font-weight:800;color:#34d399;line-height:.9;letter-spacing:-.05em;margin-top:64px}
.lbl{font-size:54px;color:#C7D2DE;margin-top:20px;line-height:1.28}
.rule{width:120px;height:9px;background:#34d399;border-radius:5px;margin:44px 0}
.foot{font-size:40px;color:#C7D2DE;margin-top:22px;line-height:1.3}
.url{font-size:38px;color:#34d399;font-weight:700;margin-top:26px;letter-spacing:.01em}
"""


def label(sub):
    return LABELS.get(sub) or " ".join(w.capitalize() for w in sub.split("-"))


def page_html(tag, title, num, label_txt, foot):
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body><div class="p">
<div><div class="tag">{H.escape(tag)}</div><h1>{title}</h1><div class="rule"></div>
<div class="lbl">{H.escape(label_txt[:1].upper() + label_txt[1:])}</div></div>
<div><div class="n">{num}</div><div class="lbl">{H.escape(foot)}</div>
<div class="url">smartdealhunter.github.io</div></div></div></body></html>"""


def shot(html_str, out_png):
    tmp = os.path.join(TMP, "p.html")
    open(tmp, "w", encoding="utf-8").write(html_str)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                    "--force-device-scale-factor=1", "--window-size=1000,1500",
                    f"--screenshot={out_png}", "file:///" + tmp.replace("\\", "/")],
                   capture_output=True)
    return os.path.exists(out_png)


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    rows = [r for r in csv.DictReader(open(os.path.join(BASE, "data", "products.csv"), encoding="utf-8"))
            if r.get("verified", "").lower() == "y"]
    subs = {}
    for r in rows:
        subs.setdefault((r["category"], r["subcategory"]), []).append(r)
    plan = []
    for (cat, sub), items in sorted(subs.items(), key=lambda x: -len(x[1])):
        if len(items) < 8:
            continue
        items = sorted(items, key=lambda x: int(x["rank"] or 99))
        top = items[0]
        plan.append({"cat": cat, "sub": sub, "count": len(items), "top": top["name"].split("|")[0][:60],
                     "stars": top.get("stars", "")})
    plan = plan[:limit]
    made = []
    for i, p in enumerate(plan, 1):
        fname = f"{p['cat']}-{p['sub']}.png"
        out = os.path.join(OUT, fname)
        if not os.path.exists(out):
            num = f"{p['count']}"
            h = page_html(f"{p['cat']} · buying guide", label(p["sub"]),
                          num, f"{label(p['sub']).lower()} compared on published specs and buyer complaints",
                          f"Top pick: {p['top']} · {p['stars'] or 'n/a'}★")
            if not shot(h, out):
                print("FAIL", fname); continue
        made.append({"title": f"Best {label(p['sub'])} 2026: {p['count']} Compared",
                     "description": (f"{p['count']} {label(p['sub']).lower()} ranked on the specs each one publishes, "
                                     f"Amazon bestseller position and the complaints buyers repeat. Top pick: {p['top']}.")[:480],
                     "link": f"https://smartdealhunter.github.io/{p['cat']}/{p['sub']}/",
                     "image": f"https://smartdealhunter.github.io/pins/{fname}",
                     "board": CFG.get("pinterest_board", "Smart Deal Hunter Picks")})
        print(f"[{i}/{len(plan)}] {fname}")
    with open(os.path.join(BASE, "data", "pins.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["title", "description", "link", "image", "board"])
        w.writeheader(); w.writerows(made)
    print(f"\n{len(made)} pins -> data/pins.csv")


if __name__ == "__main__":
    main()
