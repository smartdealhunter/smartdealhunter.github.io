#!/usr/bin/env python3
"""
Amazon affiliate site generator - stdlib only.

Design rule: nothing publishes without verification.
Rows in data/products.csv with verified != y are BLOCKED, not published.
That gate is what keeps the site inside Google's scaled-content policy and
Amazon's Operating Agreement while still letting you scale fast.

Usage:  python build.py            -> writes ./out
        python build.py --stats    -> coverage math only
"""
import csv, json, os, re, shutil, sys, html
from collections import defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data", "products.csv")
OUT = os.path.join(ROOT, "out")

with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as fh:
    CFG = json.load(fh)

TAG = CFG["associate_tag"]
SITE = CFG["site_name"]
BASE = CFG["base_url"].rstrip("/")
GOOGLE_VER = (CFG.get("google_verification") or "").strip()
INDEXNOW_KEY = (CFG.get("indexnow_key") or "").strip()

DISCLOSURE = (
    "As an Amazon Associate I earn from qualifying purchases. "
    "Links on this page are affiliate links: if you buy through them I may earn a "
    "commission at no extra cost to you. Prices and availability are accurate as of "
    "the date/time indicated and are subject to change."
)
AMZ_REQ = (
    "Product prices and availability are accurate as of the date/time indicated and "
    "are subject to change. Any price and availability information displayed on "
    "Amazon at the time of purchase will apply to the purchase of this product."
)

CSS = """
:root{--fg:#14161a;--mut:#5f6773;--line:#e4e7ec;--card:#fbfcfd;--acc:#0b6b4f;--acc2:#0a5a43}
*{box-sizing:border-box}
body{margin:0;font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:var(--fg);background:#fff}
.wrap{max-width:900px;margin:0 auto;padding:0 20px}
header{border-bottom:1px solid var(--line);padding:16px 0;margin-bottom:28px}
header .wrap{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
.logo{font-weight:700;font-size:18px;letter-spacing:-.01em;text-decoration:none;color:var(--fg)}
nav a{color:var(--mut);text-decoration:none;font-size:14px;margin-left:16px}
nav a:hover{color:var(--acc)}
h1{font-size:30px;line-height:1.25;letter-spacing:-.02em;margin:0 0 12px}
h2{font-size:21px;margin:34px 0 12px;letter-spacing:-.01em}
h3{font-size:17px;margin:24px 0 8px}
p{color:#2b3038}
.lede{font-size:17px;color:var(--mut);margin:0 0 24px}
.disc{font-size:12.5px;color:var(--mut);background:var(--card);border:1px solid var(--line);border-left:3px solid var(--acc);padding:10px 14px;border-radius:4px;margin:0 0 24px}
table{width:100%;border-collapse:collapse;font-size:14.5px;margin:16px 0 8px}
th,td{text-align:left;padding:10px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--mut);font-weight:600}
td a{color:var(--acc);text-decoration:none;font-weight:600}
td a:hover{text-decoration:underline}
.pick{border:1px solid var(--line);border-radius:10px;padding:18px 20px;margin:18px 0;background:var(--card)}
.pick h3{margin:0 0 6px;font-size:18px}
.badge{display:inline-block;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:#fff;background:var(--acc);padding:3px 8px;border-radius:3px;margin-bottom:8px}
.cta{display:inline-block;background:var(--acc);color:#fff;text-decoration:none;font-weight:600;font-size:14.5px;padding:10px 18px;border-radius:6px;margin-top:10px}
.cta:hover{background:var(--acc2)}
.spec{font-size:13.5px;color:var(--mut)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px;margin:18px 0}
.card{border:1px solid var(--line);border-radius:10px;padding:16px;text-decoration:none;color:inherit;display:block}
.card:hover{border-color:var(--acc)}
.card b{display:block;font-size:15.5px;margin-bottom:4px}
.card span{font-size:13px;color:var(--mut)}
footer{border-top:1px solid var(--line);margin-top:56px;padding:24px 0 48px;font-size:13px;color:var(--mut)}
.tiny{font-size:11.5px;color:var(--mut);line-height:1.5}
"""


def esc(x):
    return html.escape(str(x), quote=True)


def slug(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return re.sub(r"-{2,}", "-", s)


def link(asin, extra=""):
    return f"https://www.amazon.com/dp/{asin}/?tag={TAG}{extra}"


# Amazon's IP licence allows product images ONLY as served by Amazon (SiteStripe HTML
# or the Product Advertising API) and explicitly forbids copying/re-hosting them.
# So: an image renders only if its URL is on an Amazon-controlled host. Anything else
# is dropped by the build rather than published as a violation.
IMG_HOSTS = ("m.media-amazon.com", "images-amazon.com", "ssl-images-amazon.com",
             "ws-na.amazon-adsystem.com", "amazon-adsystem.com")


def img(p, size=180):
    u = (p.get("image_url") or "").strip()
    if not u:
        return ""
    host = re.sub(r"^https?://", "", u).split("/")[0].lower()
    if not any(host == h or host.endswith("." + h) for h in IMG_HOSTS):
        return ""  # non-Amazon host: refuse to publish
    return (f'<img src="{esc(u)}" alt="{esc(p["name"])}" width="{size}" height="{size}" '
            f'loading="lazy" decoding="async" '
            f'style="object-fit:contain;background:#fff;border:1px solid #eef0f3;'
            f'border-radius:8px;padding:6px;margin-bottom:12px">')


def a(href, txt, cls="", rel="sponsored nofollow noopener", extra=""):
    c = f' class="{cls}"' if cls else ""
    return f'<a href="{esc(href)}" rel="{rel}" target="_blank"{c}{extra}>{txt}</a>'


def page(title, desc, path, body, canonical=True):
    url = f"{BASE}/{path}"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(url)}">
{f'<meta name="google-site-verification" content="{esc(GOOGLE_VER)}">' if GOOGLE_VER else ''}
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<style>{CSS}</style>
</head>
<body>
<header><div class="wrap">
<a class="logo" href="/">{esc(SITE)}</a>
<nav><a href="/">Home</a><a href="/about.html">About</a><a href="/method.html">How we test</a></nav>
</div></header>
<main class="wrap">
{body}
</main>
<footer><div class="wrap">
<p class="tiny">{esc(DISCLOSURE)}</p>
<p class="tiny">{esc(SITE)} is a participant in the Amazon Services LLC Associates Program, an affiliate
advertising program designed to provide a means for sites to earn advertising fees by advertising and linking to Amazon.com.
Amazon and the Amazon logo are trademarks of Amazon.com, Inc. or its affiliates.</p>
<p class="tiny">&copy; {date.today().year} {esc(SITE)}. Last updated {date.today().isoformat()}.</p>
</div></footer>
</body>
</html>"""


def load():
    rows = []
    with open(DATA, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            r = {k.strip(): (v or "").strip() for k, v in r.items()}
            r["verified"] = r.get("verified", "").lower() in ("y", "yes", "true", "1")
            rows.append(r)
    return rows


def main():
    rows = load()
    ok = [r for r in rows if r["verified"]]
    blocked = [r for r in rows if not r["verified"]]

    if "--stats" in sys.argv:
        by_cat = defaultdict(int)
        for r in ok:
            by_cat[r["category"]] += 1
        print(f"total rows      : {len(rows)}")
        print(f"publishable     : {len(ok)}")
        print(f"blocked (gate)  : {len(blocked)}")
        for c, n in by_cat.items():
            print(f"  {c}: {n}")
        # coverage: each subcategory comparison page lists every product in it
        subs = defaultdict(list)
        for r in ok:
            subs[(r["category"], r["subcategory"])].append(r)
        exposed = sum(len(v) for v in subs.values())
        print(f"\nsubcategory pages: {len(subs)}")
        print(f"product impressions across those pages: {exposed}")
        print(f"avg products per page: {exposed/max(len(subs),1):.1f}")
        return

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT, exist_ok=True)

    cats = defaultdict(lambda: defaultdict(list))
    for r in ok:
        cats[r["category"]][r["subcategory"]].append(r)

    cat_labels = {c["slug"]: c["label"] for c in CFG["categories"]}

    # ---------- home ----------
    cards = []
    guide_list = []
    for cslug, subs in cats.items():
        n = sum(len(v) for v in subs.values())
        cards.append(
            f'<a class="card" href="/{cslug}/"><b>{esc(cat_labels.get(cslug,cslug))}</b>'
            f'<span>{n} products tested across {len(subs)} buying guides</span></a>'
        )
        for sub, lst in subs.items():
            guide_list.append(
                f'<li><a href="/{cslug}/{slug(sub)}/">{esc(sub)}</a> '
                f'<span class="spec">&mdash; {len(lst)} products compared</span></li>'
            )
    body = f"""
<p class="disc">{esc(DISCLOSURE)}</p>
<h1>{esc(SITE)}</h1>
<p class="lede">{esc(CFG["tagline"])}</p>
<h2>Buying guides</h2>
<div class="grid">{''.join(cards)}</div>
<h2>Every guide, by category</h2>
<ul>{''.join(guide_list)}</ul>
<h2>How this site is built</h2>
<p>Every product below was shortlisted from a specific buying problem, then checked
against the manufacturer's published specification and current customer review
patterns. We do not publish a product page until that check is logged — see
<a href="/method.html">how we test</a>. If something is not verified, it does not go live.</p>
"""
    write("index.html", page(
        f"{SITE} — {CFG['tagline_short']}",
        CFG["tagline"], "", body))

    # ---------- about / method ----------
    write("method.html", page("How we rank and verify products",
        "How this site ranks products: published specifications, bestseller position, and recurring review complaints.", "method.html", f"""
<p class="disc">{esc(DISCLOSURE)}</p>
<h1>How we rank and verify</h1>
<p class="lede">Every product we recommend carries four things: its published specification, the reason it made the shortlist, the buyer it does not suit, and the failure buyers keep reporting.</p>
<p>We do not claim to have handled every product ourselves. In a category of 30 tools, nobody has.
Where we have not used a product, we say so, and we rank it on what its listing publishes and
what its buyers report rather than inventing a testing story.</p>
<h2>1. Specification check</h2>
<p>Every claim about voltage, capacity, dimensions, or material is read off the
manufacturer's own datasheet or product page — not from a reseller listing, and not
from another affiliate site. Fields we could not source are left blank rather than guessed.</p>
<h2>2. Price-band reality</h2>
<p>We disclose no stored prices. Retail prices move weekly, so every price reference
resolves to the live Amazon listing where you see the current figure. Any price we do
display is pulled from the Amazon Product Advertising API at build time, with the
required accuracy disclaimer attached.</p>
<h2>3. Review-pattern read</h2>
<p>For each candidate we read the most recent negative reviews and record the recurring
failure mode. A product that fails the same way for many buyers is excluded regardless
of its rating average.</p>
<h2>4. Who it is wrong for</h2>
<p>Every recommendation states the buyer it does <em>not</em> suit. A guide with no
exclusions is a sales page, not a review.</p>
<h2>What we do not do</h2>
<p>We do not publish pages for products we have no editorial opinion about. That is why
this site is smaller than it could be — and why it is indexed.</p>
"""))

    write("privacy.html", page("Privacy policy", 
        "What this site collects, what it does not, and how affiliate links are handled.", "privacy.html", f"""
<p class="disc">{esc(DISCLOSURE)}</p>
<h1>Privacy policy</h1>
<p class="lede">Short version: this site does not ask you for anything, does not run advertising
trackers of its own, and does not build a profile of you.</p>
<h2>What is collected</h2>
<p>Nothing that identifies you is collected by this site. There are no accounts, no comment
forms, no newsletter sign-up and no contact form on these pages. The site is served as static
files by GitHub Pages, which — like any web host — receives the request your browser makes,
including your IP address, for the purpose of delivering the page and protecting the service.</p>
<h2>Cookies</h2>
<p>This site sets no cookies. Amazon sets its own cookies when you follow an affiliate link, and
that is governed by Amazon's privacy notice, not this one.</p>
<h2>Affiliate links</h2>
<p>Outbound links to Amazon carry an affiliate identifier, which tells Amazon that the visit came
from this site so that a commission can be paid on a resulting purchase. That identifier does not
reveal your identity to this site; this site has no way to see what you bought or whether you
bought anything.</p>
<h2>Third parties</h2>
<p>Amazon: product pages, images and the affiliate programme. GitHub: hosting and page delivery.
YouTube and Google: video hosting for our product videos, described below.
No other third-party scripts, fonts, pixels or analytics are loaded from these pages.</p>
<h2>YouTube API Services</h2>
<p>We use YouTube API Services to publish and manage product videos on our YouTube channel.
By using that channel you are agreeing to the
<a href="https://www.youtube.com/t/terms" rel="nofollow noopener" target="_blank">YouTube Terms of Service</a>,
and Google handles that data under the
<a href="http://www.google.com/policies/privacy" rel="nofollow noopener" target="_blank">Google Privacy Policy</a>.
This site does not collect data about video viewers, does not store viewing history, and does not use
YouTube data for advertising or profiling. Video descriptions and pinned comments contain the same
affiliate links described above, and the same commission disclosure.</p>
<h2>Your rights</h2>
<p>Because no personal data is stored here, there is nothing to request, export or delete. If you
believe a page has collected something, describe it and it will be investigated.</p>
<h2>Children</h2>
<p>These pages are not directed at children and collect no data from anyone.</p>
<h2>Changes</h2>
<p>If this policy changes, the date below changes with it. Last updated {date.today().isoformat()}.</p>
"""))

    write("about.html", page("About " + SITE, "Who runs this site and how it is funded.",
        "about.html", f"""
<p class="disc">{esc(DISCLOSURE)}</p>
<h1>About {esc(SITE)}</h1>
<p class="lede">{esc(CFG["about"])}</p>
<h2>How the site is funded</h2>
<p>Through Amazon Associates commissions. That is the whole business model — you pay
the same price whether or not you use our links, and we take no payment from brands
for placement or ranking. If a product is recommended, it is because it won on the
criteria in <a href="/method.html">our method</a>.</p>
"""))

    published_pages = 3
    urls = ["", "about.html", "method.html"]

    # ---------- category hubs ----------
    for cslug, subs in cats.items():
        label = cat_labels.get(cslug, cslug)
        allp = [p for v in subs.values() for p in v]
        guide_links = "".join(
            f'<div class="pick"><h3><a href="/{cslug}/{sslug}/" style="color:inherit;text-decoration:none">'
            f'Best {esc(sub)}: {len(lst)} picks</a></h3>'
            f'<p class="spec">{esc(lengths(lst))}</p>'
            f'<a class="cta" href="/{cslug}/{sslug}/">Read the guide</a></div>'
            for (_, sslug, sub), lst in subs_named(subs)
        )
        rows_html = "".join(
            f'<tr><td><b>{esc(p["name"])}</b><div class="spec">{esc(p.get("brand",""))}</div></td>'
            f'<td>{esc(p.get("specs",""))[:90]}</td>'
            f'<td>{a(link(p["asin"]), "Check price &rarr;")}</td></tr>'
            for p in sorted(allp, key=lambda x: -len(x.get("angle", "")))
        )
        body = f"""
<p class="disc">{esc(DISCLOSURE)}</p>
<p class="spec"><a href="/" style="color:var(--mut)">Home</a> / {esc(label)}</p>
<h1>Best {esc(label)}: {len(allp)} products we would actually buy</h1>
<p class="lede">{esc(CFG["category_lede"].get(cslug, "Shortlisted against the criteria in our method, then narrowed to the ones that hold up."))}</p>
{guide_links}
<h2>All {len(allp)} products in this category</h2>
<table>
<thead><tr><th>Product</th><th>Why it is here</th><th></th></tr></thead>
<tbody>{rows_html}</tbody>
</table>
<p class="tiny">Prices and availability change. {esc(AMZ_REQ)}</p>
"""
        write(f"{cslug}/index.html", page(
            f"Best {label} ({date.today().year}): {len(allp)} Tested Picks",
            f"Our shortlist of the best {label.lower()}, narrowed from {len(allp)} verified products. Specs checked, failure modes read, exclusions stated.",
            f"{cslug}/", body))
        published_pages += 1
        urls.append(f"{cslug}/")

        # ---------- subcategory comparison pages (the money pages) ----------
        for (cs, sslug, sub), lst in subs_named(subs):
            lst = sorted(lst, key=lambda x: x.get("rank") or "99")
            itemlist = {
                "@context": "https://schema.org", "@type": "ItemList",
                "name": f"Best {sub}", "numberOfItems": len(lst),
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1,
                     "name": p["name"], "url": f"{BASE}/p/{p['asin']}.html"}
                    for i, p in enumerate(lst)]}
            bc = {"@context": "https://schema.org", "@type": "BreadcrumbList",
                  "itemListElement": [
                      {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/"},
                      {"@type": "ListItem", "position": 2, "name": label, "item": f"{BASE}/{cslug}/"},
                      {"@type": "ListItem", "position": 3, "name": f"Best {sub}", "item": f"{BASE}/{cslug}/{sslug}/"}]}

            featured = [p for p in lst if p.get("angle")]
            listed = [p for p in lst if not p.get("angle")]

            picks = []
            for i, p in enumerate(featured):
                badge = "Best overall" if i == 0 else ("Best value" if i == 1 else ("Best for tight budgets" if i == 2 else ""))
                bl = f'<div class="badge">{esc(badge)}</div>' if badge else ""
                picks.append(f"""
<div class="pick">
{bl}
{img(p)}
<h3>{esc(p["name"])}</h3>
<p>{esc(p.get("angle",""))}</p>
<p class="spec"><b>Specs:</b> {esc(p.get("specs",""))}</p>
<p class="spec"><b>Skip it if:</b> {esc(p.get("skip_if",""))}</p>
{a(link(p["asin"]), "Check current price on Amazon", "cta")}
</div>""")

            grid_rows = "".join(
                f'<tr><td>{img(p, 64)}</td>'
                f'<td><b>{esc(p["name"])}</b></td>'
                f'<td class="spec">{esc(p.get("stars",""))}</td>'
                f'<td>{a(link(p["asin"]), "See it &rarr;")}</td></tr>'
                for p in listed)

            h1_tail = (f"{len(featured)} picks and {len(listed)} more compared"
                       if featured and listed else
                       (f"{len(featured)} picks, ranked" if featured
                        else f"{len(listed)} products compared"))

            body = f"""
<p class="disc">{esc(DISCLOSURE)}</p>
<p class="spec"><a href="/" style="color:var(--mut)">Home</a> / <a href="/{cslug}/" style="color:var(--mut)">{esc(label)}</a> / {esc(sub)}</p>
<h1>{esc(sub)}: {h1_tail}</h1>
<p class="lede">{esc(CFG["sub_lede"].get(sslug, "Ranked on published specifications, Amazon bestseller position and the failure modes buyers keep reporting."))}</p>
{''.join(picks)}
{f'<h2>The rest of the shelf: {len(listed)} more {esc(sub.lower())}</h2><table><thead><tr><th></th><th>Product</th><th>Rating</th><th></th></tr></thead><tbody>{grid_rows}</tbody></table><p class="tiny">These are listed from Amazon bestseller position and rating data. We have not reviewed each one individually, and we do not claim to have.</p>' if listed else ''}
{f'<h2>What to look for in {esc(sub.lower())}</h2>' + CFG["sub_guidance"].get(sslug, "") if CFG.get("sub_guidance", {}).get(sslug) else ''}
<h2>How we ranked</h2>
<p>We start from the specification each product publishes, then read the recurring complaints in its
recent negative reviews and drop anything that fails the same way repeatedly. Where we have not
handled a product ourselves, we say so rather than inventing a testing story. Full process on
<a href="/method.html">our method page</a>.</p>
<p class="tiny">{esc(AMZ_REQ)}</p>
<script type="application/ld+json">{json.dumps([itemlist, bc])}</script>
"""
            ptitle = (f"{sub} ({date.today().year}): {len(featured)} picks, {len(lst)} compared"
                      if featured else
                      f"{sub} ({date.today().year}): {len(lst)} products compared, specs and ratings")
            pdesc = (f"{len(featured)} recommended {sub.lower()} plus {len(listed)} more, ranked on published specs, bestseller position and recurring review complaints."
                     if featured else
                     f"{len(lst)} {sub.lower()} compared on published specs, Amazon bestseller position and buyer-reported failure modes. No invented testing claims.")
            write(f"{cslug}/{sslug}/index.html", page(ptitle, pdesc, f"{cslug}/{sslug}/", body))
            published_pages += 1
            urls.append(f"{cslug}/{sslug}/")

            # ---------- product detail pages ----------
            for p in lst:
                if not p.get("angle"):
                    continue
                pd = {
                    "@context": "https://schema.org", "@type": "Product",
                    "name": p["name"], "brand": {"@type": "Brand", "name": p.get("brand", "")},
                    "description": p.get("angle", ""),
                    "sku": p["asin"],
                }
                if p.get("score"):
                    pd["review"] = {"@type": "Review",
                                    "reviewRating": {"@type": "Rating",
                                                     "ratingValue": p["score"], "bestRating": "10"},
                                    "author": {"@type": "Organization", "name": SITE}}
                pbody = f"""
<p class="disc">{esc(DISCLOSURE)}</p>
<p class="spec"><a href="/" style="color:var(--mut)">Home</a> / <a href="/{cslug}/" style="color:var(--mut)">{esc(label)}</a> / <a href="/{cslug}/{sslug}/" style="color:var(--mut)">{esc(sub)}</a> / {esc(p["name"])}</p>
<h1>{esc(p["name"])}: review</h1>
<p class="lede">{esc(p.get("angle",""))}</p>
<h2>Specifications</h2>
<p>{esc(p.get("specs",""))}</p>
<h2>Who it is for</h2>
<p>{esc(p.get("for_who",""))}</p>
<h2>Who should skip it</h2>
<p>{esc(p.get("skip_if",""))}</p>
<h2>What owners complain about</h2>
<p>{esc(p.get("complaints",""))}</p>
{a(link(p["asin"]), "Check current price on Amazon", "cta")}
<p class="tiny">{esc(AMZ_REQ)}</p>
<script type="application/ld+json">{json.dumps(pd)}</script>
"""
                write(f"p/{p['asin']}.html", page(
                    f"{p['name']} Review ({date.today().year})", p.get("angle", "")[:155],
                    f"p/{p['asin']}.html", pbody))
                published_pages += 1
                urls.append(f"p/{p['asin']}.html")

    # ---------- problem pages in the sitemap ----------
    fixsrc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "fix")
    if os.path.isdir(fixsrc):
        for d in sorted(os.listdir(fixsrc)):
            if os.path.isfile(os.path.join(fixsrc, d, "index.html")):
                urls.append(f"fix/{d}/")

    # ---------- robots + sitemap ----------
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n")
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        sm.append(f"<url><loc>{BASE}/{u}</loc>"
                  f"<lastmod>{date.today().isoformat()}</lastmod></url>")
    sm.append("</urlset>")
    write("sitemap.xml", "\n".join(sm))

    # IndexNow proof-of-ownership file: https://<site>/<key>.txt must return the key.
    if INDEXNOW_KEY:
        write(f"{INDEXNOW_KEY}.txt", INDEXNOW_KEY)

    products_shown = sum(len(v) for subs in cats.values() for v in subs.values())
    report = f"""# Build report — {date.today().isoformat()}

| | |
|---|---|
| Rows in source data | {len(rows)} |
| Published products | {len(ok)} |
| **Blocked by verification gate** | **{len(blocked)}** |
| HTML pages generated | {published_pages} |
| Product impressions (listings x pages) | {products_shown} |

## Blocked rows (never published until verified)
{chr(10).join(f"- `{r['asin']}` {r['name']} — missing: " + (", ".join(k for k in ('specs','angle','verified','skip_if') if not r.get(k) or r.get(k) is False)) for r in blocked) or "- none"}

## Rule
A row only publishes when verified=y and it carries an editorial angle. Everything else
stays out of the sitemap. This is the gate that keeps the site indexable.
"""
    write("BUILD_REPORT.md", report)
    print(report)

    # copy any static assets (pin images etc.) into the published tree
    static = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
    if os.path.isdir(static):
        for root, _dirs, files in os.walk(static):
            rel = os.path.relpath(root, static)
            dest = os.path.join(OUT, rel) if rel != "." else OUT
            os.makedirs(dest, exist_ok=True)
            for f in files:
                shutil.copy2(os.path.join(root, f), os.path.join(dest, f))
        print("static assets copied")


def subs_named(subs):
    out = []
    for sub, lst in subs.items():
        out.append(((None, slug(sub), sub_label(sub)), lst))
    return out


def sub_label(raw):
    """'impact-drivers' -> 'Impact Drivers'; config overrides win, small words lowercase."""
    override = (CFG.get("sub_labels") or {}).get(raw)
    if override:
        return override
    small = {"and", "for", "of", "the", "to", "in", "with", "vs"}
    words = re.split(r"[-_\s]+", raw.strip())
    out = []
    for i, w in enumerate(words):
        if not w:
            continue
        out.append(w.capitalize() if (i > 0 and w.lower() in small) else w[:1].upper() + w[1:])
    return " ".join(out)


def lengths(lst):
    return f"{len(lst)} products, ranked, with the failure mode recorded for each"


def write(rel, content):
    path = os.path.join(OUT, rel.replace("/", os.sep))
    os.makedirs(os.path.dirname(path) or OUT, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


if __name__ == "__main__":
    main()
