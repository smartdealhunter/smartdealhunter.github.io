# The 100% free stack — exact steps

Nothing here costs money. No domain, no hosting, no tools.

## What is actually free

| Piece | Service | Cost | Limits |
|---|---|---|---|
| Hosting + SSL | GitHub Pages | $0 | 100 GB/mo soft, 1 GB repo |
| Builds | GitHub Actions | $0 | unlimited for public repos |
| Domain | `<yourname>.github.io` | $0 | must be the **root** repo name so internal links work |
| Content generation | this agent | $0 | you already have it |
| Amazon images | SiteStripe / PA-API | $0 | Amazon-hosted URLs only |
| Analytics | Cloudflare Web Analytics | $0 | no cookie banner needed |
| Indexing | Search Console + Bing Webmaster | $0 | |

A custom `.com` is the *only* thing you would ever pay for (~$15/yr) and the site ranks
fine without one. Add it later; `*.github.io` is a legitimate host.

## Setup (about 10 minutes, one time)

1. **Create the repo** named exactly `<your-github-username>.github.io`.
   This matters: internal links are root-absolute (`/tools/`), so the site must be served
   from a root path, not `/repo-name/`. A project repo would break every link.
2. **Push this folder** to it — `build.py`, `verify.py`, `config.json`, `data/`,
   `.github/`. Do not push `out/`; Actions regenerates it.
3. **Settings → Pages → Source: GitHub Actions.** Nothing else.
4. **Edit `config.json`**: set `base_url` to `https://<yourname>.github.io` and
   `associate_tag` to your real tag (e.g. `yourname-20`).
5. **Push.** The workflow runs: gate report → build → verify → deploy.
   If `verify.py` fails, the deploy stops. That is the point.
6. **Search Console** → add the `github.io` property → submit
   `https://<yourname>.github.io/sitemap.xml`.
7. **Bing Webmaster Tools** → same sitemap. Bing indexes new sites in days, not months,
   and often carries the first trickle of traffic.

## What runs automatically afterwards

Every push to `main`:

```
python build.py --stats   # how many rows the gate blocked
python build.py           # regenerate out/
python verify.py          # compliance + technical gate, exit 1 = no deploy
        ↓
GitHub Pages deploy
```

So "full automation" is real: you add rows to `data/products.csv`, push, and the site,
sitemap, schema and compliance check all happen without you. The one manual step is the
editorial writing (angle / who it's for / skip it if / complaints), which is the reason
a page ranks at all.

## What this stack cannot do for free

- **Product Advertising API** — requires 3 qualifying sales first. Not a payment issue,
  a program-state issue. Earnings unlock it; nothing else does.
- **Bulk image fetching without SiteStripe** — images must be Amazon-hosted URLs. Copied
  or re-hosted images are a licence violation, and `verify.py` blocks them at build time.
- **Unlimited pages** — nothing blocks the page count technically. Google blocks the
  *outcome*: at volume it classifies the domain as scaled content and the domain stops
  ranking. The free stack builds any number of pages; only the ones with editorial
  value rank.

## Useful commands

```bash
python3 build.py --stats     # gate report: publishable vs blocked
python3 build.py             # rebuild out/
python3 verify.py            # compliance gate, exit 1 on violation
```
