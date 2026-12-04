# Project spec — Amazon affiliate site, 100% free stack

## 0. The constraint that decides everything

**PA-API 5 is retired.** Amazon replaced it with the **Creators API**, and its access rule is:

> "Be enrolled in the Amazon Associates program" **and** "Have at least **10 qualifying sales
> within the past 30 days** to access the PA API through the Creators API"
> — affiliate-program.amazon.com/creatorsapi/docs

Consequences, stated plainly:

| | Before 2026 | Now (Creators API) |
|---|---|---|
| Unlock requirement | 3 sales in 180 days | **10 sales in a rolling 30-day window** |
| Product data | bulk API import | API only after unlock; manual/SiteStripe before |
| Realistic bulk import | yes | **no, until 10 sales** |

So "unlimited offers, fully automatic, from day one" is closed by Amazon's own terms, not by
effort. The month-one objective is therefore not $200 — it is **10 qualifying sales in 30 days**,
because that single number is what unlocks unlimited product data. Everything below serves that.

## 1. The project, in one page

A two-track operation on one free stack:

- **Track A — the asset.** A static affiliate site, 60 page targets in month 1, ranking from
  month 4. Compounding, survives account bans, owned by you.
- **Track B — the unlock.** Free distribution channels that can produce the first 10 sales in
  weeks, which unlocks the Creators API so Track A can scale without manual data entry.

Track A without Track B = a site that earns $0 for four months.
Track B without Track A = sales that stop the moment you stop posting.
Both together = the API unlock, then compounding.

## 2. Architecture

```
data/
  products.csv     verified products (the only rows that reach the site)
  candidates.csv   harvested ASINs awaiting verification  (41 queued)
  plan.csv         60 page targets with intent and product needs
build.py           static generator: 13 pages today, unlimited ceiling
verify.py          compliance gate: blocks deploy on any violation
out/               the generated site (never edited by hand)
.github/workflows/deploy.yml   build -> verify -> deploy on every push
```

**URL structure**

```
/                                     home, both niches
/tools/                               category hub, table of every verified tool
/tools/impact-drivers/                money page: ranked comparison
/tools/impact-drivers/milwaukee-vs-makita/   head-to-head
/p/B0BZSWTVCV.html                    product review
/method.html  /about.html             E-E-A-T pages
/sitemap.xml  /robots.txt
```

**Page mix (60 targets, already in `data/plan.csv`)**

| Type | Count | Function |
|---|---|---|
| Roundup ("best X") | 30 | the money pages, 8–15 products each |
| Comparison ("X vs Y") | 12 | high-intent, low competition |
| Guide ("how to choose") | 12 | earns links, feeds internal anchor text |
| Brand overview | 6 | captures brand queries |

30 roundups × 10 products = **300 products in front of buyers** from 60 pages.

## 3. Hosting and domain — free, exactly

1. Create repo named `<your-github-username>.github.io` — the name is required, because the
   site uses root-absolute links and a project repo would break them.
2. Push the folder. Do not push `out/`.
3. Settings → Pages → Source: **GitHub Actions**.
4. `base_url` = `https://<your-username>.github.io`.

Result: HTTPS, global CDN, free forever, no bandwidth bill, unlimited build minutes on a public
repo. A custom domain is the only optional cost (~$15/yr) and is **not** required to rank.

## 4. Where the products get posted

| Channel | Cost | Month-1 visits | Notes |
|---|---|---|---|
| The site (Google) | $0 | ~20 | the asset; ranks month 4+ |
| **Bing / DuckDuckGo** | $0 | ~40 | indexes in days; do this first |
| **Pinterest** | $0 | ~150 | best free channel for pet + home + tools |
| TikTok / Shorts | $0 | 0–500 | variable, needs faces or hands-on footage |
| Quora / Reddit answers | $0 | ~30 | high ban risk if link-dropped; answer-only |
| Email/PDF/fb groups | — | — | **prohibited** by the Operating Agreement |

Google is month 4. Bing and Pinterest are week 2. That asymmetry is why "sales fast" means
Bing + Pinterest, not SEO.

## 5. Month-1 target and the arithmetic

Goal: **10 qualifying sales**, not $200.

To hit 10 sales at 5% click-to-order you need ~200 Amazon clicks, which at a 35% site
click-through is ~570 visits/month. That is achievable with Pinterest + Bing on 30 pages.
It is not achievable from Google alone in month 1.

| Month | Pages | Visits | Earnings | API status |
|---|---|---|---|---|
| 1 | 30–40 | ~570 | $5–20 | locked |
| 2 | 60–70 | ~1,200 | $20–60 | **unlocked if 10 sales** |
| 3 | 90–100 | ~2,500 | $60–200 | unlocked → bulk data |
| 6 | 150–200 | ~8,000 | $300–900 | scaling |

## 6. Steps

| # | Step | Who | Duration |
|---|---|---|---|
| 1 | Tag into `config.json`, `base_url` set, gate run | me | 20 min |
| 2 | Harvest 40 candidates, extract specs from product pages | me | 2 h |
| 3 | Write editorial layer for 12 products | me | 3 h |
| 4 | Create repo, push, Pages on | you | 10 min |
| 5 | Search Console + Bing Webmaster, submit sitemap | you | 20 min |
| 6 | 10 more pages/week, Pinterest account seeded | me | 1 h/day |
| 7 | Build → verify → deploy on every push | automatic | — |

## 7. What I need

```
1. Associate tag      ->  xxxxx-20
2. GitHub username    ->  for the repo name
3. Sales so far       ->  0 / 1 / 2 / ... (10 unlocks the API)
4. Product direction  ->  20-40 ASINs, or "you pick"
```

## 8. What this project will not do

Bulk-publish thousands of auto-generated product pages, scrape Amazon images, or store prices.
Not for taste: the first two are named violations that terminate the Associates account and get
the domain deindexed, and the third breaks the Operating Agreement. The gate in `verify.py`
enforces all three mechanically, so a violation cannot ship even by accident.
