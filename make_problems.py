"""Problem pages: 'my X is doing Y' -> what to check -> what to do -> which ones avoid it.

Writes static/fix/<slug>/index.html (copied into out/ by build.py and added to the sitemap).
"""
import csv, html, json, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "static", "fix")
SITE = "https://smartdealhunter.github.io"

PROBLEMS = [
    {
        "slug": "air-fryer-coating-flaking",
        "title": "Air fryer basket coating is flaking — is it safe, and what to do",
        "desc": "What flaking nonstick means for food safety, when to replace the basket, and which air fryers avoid the problem entirely.",
        "cat": "kitchen/air-fryers",
        "symptom": "Black or grey specks in the food, bare metal showing through the basket, or the coating coming off in sheets.",
        "checks": [
            ("Hairline scratches, no bare metal", "Safe to keep using with care. Switch to silicone or wooden utensils and stop stacking the basket inside other pans."),
            ("Visible bare aluminium or large flakes", "Stop cooking in it. Replace the basket or the machine — once the layer lifts it also stops releasing food, so you are scrubbing harder and speeding up the damage."),
            ("Flaking near the rivets or rim", "The structural stress points fail first. That is where a coating is most likely to lift next, so check there before each wash."),
        ],
        "avoid": "The coating — not the motor — is what ends an air fryer's life. Ceramic-coated baskets are the safest bet; a bare-aluminium interior has nothing to flake. Searching a listing's reviews for 'peeling' and 'flaked' tells you more than the spec sheet.",
    },
    {
        "slug": "air-fryer-not-crisping",
        "title": "Air fryer not crisping food — the number that actually explains it",
        "desc": "Why food comes out steamed instead of crispy, what wattage and basket crowding do, and how to check before buying another one.",
        "cat": "kitchen/air-fryers",
        "symptom": "Food comes out soft, pale, or steamed even at the highest setting and full time.",
        "checks": [
            ("Are you crowding the basket?", "Food that touches food steams. Cook in a single layer with gaps — that alone fixes most 'not crisping' complaints."),
            ("How many watts?", "Every time you open the basket the heat escapes. Below ~1,400W the element takes long enough to recover that batch cooking turns into steaming."),
            ("Is the crisp plate in?", "The perforated plate lifts food off the drip tray so air can flow underneath. Without it the bottom of the food sits in moisture."),
        ],
        "avoid": "Check whether the wattage is published at all — listings that omit it are the ones that tend to disappoint. 1,750W and up recovers fast enough that opening the basket mid-cook does not cost you the crisp.",
    },
    {
        "slug": "blender-burning-smell",
        "title": "Blender smells like burning or stops mid-use — why, and what to buy next",
        "desc": "What a hot smell from a blender means, the duty cycle most manuals hide, and the specs that predict whether it will happen again.",
        "cat": "kitchen/blenders",
        "symptom": "A hot or burning smell, the motor stopping mid-blend, or the base getting hot after thick mixtures.",
        "checks": [
            ("Thick mixtures are the test", "Nut butters, frozen fruit and ice stop the blades, and a stalled motor draws maximum current. Most burning smells are a stalled blade, not a fault."),
            ("Duty cycle", "Budget and mid-range blenders are rated for short runs — often 1 minute on, 1-2 off. Running past it cooks the windings. That limit is in the manual, not on the box."),
            ("Wattage is peak, not continuous", "A 1,200W claim is a peak figure. What matters is whether the motor keeps its speed when the jar is loaded."),
        ],
        "avoid": "Look for a motor warranty that covers the base separately, and a jar that is not scratched. Clutch designs that slip before the motor stalls are the cheapest insurance.",
    },
    {
        "slug": "dog-harness-chewed",
        "title": "Dog chews through every harness — what actually survives",
        "desc": "Why harnesses get chewed, which design resists it, and the training step that fixes the cause rather than the symptom.",
        "cat": "pet/dog-harnesses",
        "symptom": "A harness chewed through — at the chest strap, the buckle, or the front clip — usually within weeks.",
        "checks": [
            ("Only worn on walks", "Dogs chew harnesses left on at home. Take it off when you get in and the chewing problem usually disappears with it."),
            ("Front-clip vs back-clip", "A back-clip harness gives a puller leverage. A front clip turns them back toward you and is the only type that helps with pulling."),
            ("Chew warranty", "Several brands replace a chewed harness once, for the price of shipping. Ask before you buy — it is the single best predictor of how they handle wear."),
        ],
        "avoid": "Metal buckles over plastic, a Y-shaped chest piece that does not sit in the armpits, and a brand that sells replacement parts. Bitter-apple spray on the straps helps during the chewing phase.",
    },
    {
        "slug": "coffee-maker-descale-stuck",
        "title": "Descale cycle won't finish or won't start — what to check first",
        "desc": "The usual causes of a coffee machine stuck in descale mode, and the checks that fix it without opening the machine.",
        "cat": "kitchen/coffee-makers",
        "symptom": "The descale light flashes but the cycle will not start, or the machine stops halfway through and asks to begin again.",
        "checks": [
            ("Tank to MAX, seated properly", "Most machines will not start or continue a cycle unless the tank is filled to the MAX line and sitting correctly on its valve."),
            ("Wait — it runs in bursts", "Several machines flush in bursts and look finished. Leaving it until a full tank has gone through is often the entire fix."),
            ("Empty, dry, refill", "The common reset: pull the tank, dry the inside, put it back empty, let the machine recognise it as empty, then refill. It usually resumes."),
        ],
        "avoid": "Descaling frequency depends on water hardness, not the calendar. Using citric acid or the manufacturer's solution at the manual's dilution is cheaper than the repeat service visits.",
    },
    {
        "slug": "vacuum-lost-suction",
        "title": "Vacuum lost suction — the five things it usually is",
        "desc": "How to find where suction is being lost, in order, before spending money on a new machine.",
        "cat": "home/vacuums",
        "symptom": "The vacuum runs but picks up less, the head feels glued to the floor, or dust escapes back out.",
        "checks": [
            ("Clog in the hose or neck", "Disconnect the hose and feel for suction at the body. If it is strong there, the blockage is in the head or hose — usually hair at the joint."),
            ("Filters", "A clogged filter starves airflow and makes the motor run hot. Wash or replace per the manual; a filter that looks fine can still be blocked."),
            ("Belts and brush roll", "Turn the head over. A stretched belt or hair wrapped around the brush stops pick-up and smells faintly of rubber."),
            ("Bag or bin seal", "A bag that is over-full, or a bin not clicked shut, leaks pressure right at the intake."),
        ],
        "avoid": "Bagless machines need filter cleaning every few uses or they lose suction quietly. Sealed systems and bagged vacuums hold their airflow longer between services.",
    },
]


def page(p, items):
    checks = "".join(
        f'<div class="chk"><b>{html.escape(a)}</b><p>{html.escape(b)}</p></div>' for a, b in p["checks"])
    prods = "".join(
        f'<li><a href="/p/{r["asin"]}.html">{html.escape(r["name"].split("|")[0][:80])}</a>'
        f' <span>· {r.get("stars","")}★</span></li>' for r in items)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(p['title'])} | Smart Deal Hunter</title>
<meta name="description" content="{html.escape(p['desc'])}">
<link rel="canonical" href="{SITE}/fix/{p['slug']}/">
<style>
:root{{--bg:#070B10;--fg:#fff;--mut:#8FA3B6;--acc:#34d399}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:17px/1.62 "Segoe UI",system-ui,sans-serif}}
main{{max-width:820px;margin:0 auto;padding:44px 22px 80px}}
a{{color:var(--acc)}}h1{{font-size:40px;line-height:1.12;letter-spacing:-.02em;margin:18px 0 14px}}
.lede{{color:var(--mut);font-size:19px;margin:0 0 26px}}
.disc{{font-size:13px;color:var(--mut);border:1px solid #1d2a36;border-radius:10px;padding:10px 14px;margin-bottom:26px}}
h2{{font-size:24px;margin:36px 0 12px}}h3{{font-size:18px;margin:26px 0 8px;color:var(--acc)}}
.chk{{border-left:3px solid var(--acc);padding:2px 0 2px 16px;margin:16px 0}}
.chk b{{display:block}}.chk p{{margin:4px 0 0;color:#C7D2DE}}
ul{{padding-left:20px}}li{{margin:8px 0}}.cta{{display:inline-block;background:var(--acc);color:#04140C;font-weight:800;
padding:14px 22px;border-radius:12px;text-decoration:none;margin-top:10px}}
.foot{{margin-top:46px;font-size:13px;color:#4B5F72}}
</style></head><body><main>
<p><a href="/">← Smart Deal Hunter</a></p>
<h1>{html.escape(p['title'])}</h1>
<p class="lede">{html.escape(p['desc'])}</p>
<p class="disc">As an Amazon Associate I earn from qualifying purchases. Links on this site are affiliate links.</p>
<h2>What you are seeing</h2><p>{html.escape(p['symptom'])}</p>
<h2>Check these, in order</h2>
{checks}
<h2>What to look for instead</h2><p>{html.escape(p['avoid'])}</p>
<h2>Models that avoid this</h2><ul>{prods}</ul>
<p><a class="cta" href="/{p['cat']}/">See the full ranked table →</a></p>
<p class="foot">Smart Deal Hunter · every product ranked on published specs, bestseller position and
the complaints buyers repeat. We say when we have not tested a product ourselves.</p>
</main></body></html>"""


def main():
    rows = [r for r in csv.DictReader(open(os.path.join(BASE, "data", "products.csv"), encoding="utf-8"))
            if r.get("verified", "").lower() == "y"]
    made = 0
    for p in PROBLEMS:
        want = p["cat"].split("/")[-1]
        items = sorted([r for r in rows if r["subcategory"] == want], key=lambda x: int(x["rank"] or 99))[:3]
        d = os.path.join(OUT, p["slug"])
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page(p, items))
        made += 1
        print(f"  /fix/{p['slug']}/  ({len(items)} products)")
    print(f"\n{made} problem pages")


if __name__ == "__main__":
    main()
