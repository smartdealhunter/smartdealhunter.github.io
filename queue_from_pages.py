"""Generate Blogger + Bluesky queue rows for every subcategory page (no duplicates)."""
import csv, os, collections, datetime as dt

BASE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(BASE, "data", "products.csv")
QUEUE = os.path.join(BASE, "pins", "queue.csv")
START = dt.date(2026, 12, 5)
CFG = __import__("json").load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
LABELS = CFG.get("sub_labels", {})
CAT = {c["slug"]: c["label"] for c in CFG["categories"]}


def label(sub):
    return LABELS.get(sub) or " ".join(w.capitalize() for w in sub.split("-"))


def main(blogger_per_day=3, bluesky_per_day=2, bluesky_cap=20):
    rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
    q = list(csv.DictReader(open(QUEUE, encoding="utf-8")))
    FIELDS = list(q[0].keys())
    queued_links = {r["link"] for r in q}

    subs = collections.defaultdict(list)
    for r in rows:
        if r.get("verified", "").lower() not in ("y", "yes", "true", "1"):
            continue
        subs[(r["category"], r["subcategory"])].append(r)

    added_b = added_s = 0
    day_b = max(int(r["day"]) for r in q if r["channel"] == "blogger") + 1 if any(
        r["channel"] == "blogger" for r in q) else 3
    day_s = max(int(r["day"]) for r in q if r["channel"] == "bluesky") + 1 if any(
        r["channel"] == "bluesky" for r in q) else 3
    slot_b = slot_s = 0

    for (cat, sub), items in sorted(subs.items(), key=lambda x: -len(x[1])):
        if len(items) < 8:
            continue
        lab = label(sub)
        url = f"https://smartdealhunter.github.io/{cat}/{sub}/"
        if url in queued_links:
            continue
        items = sorted(items, key=lambda x: int(x.get("rank") or 99))
        top = [i["name"][:64] for i in items[:3]]
        stars = [i["stars"] for i in items if i.get("stars")]

        summary = (f"{len(items)} {lab.lower()} compared on the specifications each one publishes, "
                   f"Amazon bestseller position and the complaints buyers repeat. "
                   f"Top of the list: {'; '.join(top)}. "
                   f"Median rating across the shelf: {sorted(stars)[len(stars)//2] if stars else 'n/a'} of 5. "
                   f"Where we have not handled a product ourselves we say so rather than inventing a testing story.")

        # Blogger: rich summary post (canonical link back to the money page)
        q.append({"day": str(day_b), "time_utc": f"{9 + slot_b * 5:02d}:00", "channel": "blogger",
                  "image": "", "title": f"Best {lab} 2026: {len(items)} compared",
                  "description": summary, "link": url, "board": "", "status": "queued"})
        added_b += 1
        slot_b += 1
        if slot_b >= blogger_per_day:
            slot_b = 0
            day_b += 1

        if added_s < bluesky_cap:
            q.append({"day": str(day_s), "time_utc": f"{13 + slot_s * 5:02d}:00", "channel": "bluesky",
                      "image": "", "title": f"Best {lab} 2026: {len(items)} compared",
                      "description": summary[:180], "link": url, "board": "", "status": "queued"})
            added_s += 1
            slot_s += 1
            if slot_s >= bluesky_per_day:
                slot_s = 0
                day_s += 1

        queued_links.add(url)

    with open(QUEUE, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(q)
    print(f"added {added_b} blogger rows (days {3}-{day_b - 1}), {added_s} bluesky rows")
    print(f"queue total: {len(q)}")


if __name__ == "__main__":
    main()
