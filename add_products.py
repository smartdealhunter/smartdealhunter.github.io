"""Append harvested bestseller products to data/products.csv (listed-tier rows)."""
import csv, json, os, re

BASE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(BASE, "data", "products.csv")
HARVEST = os.path.join(BASE, "data", "bs2", "harvest.json")

NODES = {
    "17659095011": ("kitchen", "air-fryers"),
    "289914":      ("kitchen", "blenders"),
    "7740213011":  ("kitchen", "coffee-makers"),
    "289920":      ("kitchen", "food-processors"),
    "678540011":   ("kitchen", "rice-cookers"),
    "3117954011":  ("kitchen", "pressure-cookers"),
    "289933":      ("kitchen", "toaster-ovens"),
    "289940":      ("kitchen", "slow-cookers"),
    "510106":      ("home", "vacuums"),
    "1063252":     ("home", "bedding"),
    "3610841":     ("home", "storage"),
    "2975326011":  ("pet", "dog-beds"),
    "10981291":    ("auto", "car-accessories"),
    "1077068":     ("auto", "car-electronics"),
    # --- batch 2: kitchen ---
    "289917":      ("kitchen", "bread-machines"),
    "289919":      ("kitchen", "indoor-grills"),
    "289926":      ("kitchen", "juicers"),
    "289935":      ("kitchen", "microwave-ovens"),
    "289942":      ("kitchen", "waffle-irons"),
    "678541011":   ("kitchen", "steamers"),
    "3117951011":  ("kitchen", "hot-pots"),
    "23944791011": ("kitchen", "electric-utensils"),
    "13838451":    ("kitchen", "countertop-burners"),
    "678542011":   ("kitchen", "compact-refrigerators"),
    "7956268011":  ("kitchen", "soda-makers"),
    "289924":      ("kitchen", "ice-cream-makers"),
    "289941":      ("kitchen", "specialty-appliances"),
    # --- batch 2: home ---
    "3206324011":  ("home", "heating-cooling"),
    "1063278":     ("home", "home-decor"),
    "3736081":     ("home", "wall-decor"),
    "510240":      ("home", "irons-steamers"),
    "1063236":     ("home", "bath"),
    "1063306":     ("home", "furniture"),
    # --- batch 2: pet ---
    "2975400011":  ("pet", "dog-crates"),
    "2975351011":  ("pet", "pet-feeding"),
    "2975420011":  ("pet", "pet-training"),
    "17440052011": ("pet", "pet-cameras"),
    "2975362011":  ("pet", "pet-grooming"),
}

FIELDS = ["asin", "name", "category", "subcategory", "brand", "specs", "angle",
          "for_who", "skip_if", "complaints", "rank", "verified", "image_url",
          "source_url", "stars"]


def brand_of(name):
    m = re.match(r"^([A-Za-z][A-Za-z&'.-]*(?:\s+[A-Za-z&'.-]+)?)", name)
    return m.group(1).strip() if m else ""


def main():
    rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
    have = {r["asin"] for r in rows}
    harvest = json.load(open(HARVEST, encoding="utf-8"))
    added = 0
    for node, items in harvest.items():
        if node not in NODES:
            print(f"skip unmapped node {node}")
            continue
        cat, sub = NODES[node]
        for it in items:
            if it["asin"] in have:
                continue
            have.add(it["asin"])
            rows.append({
                "asin": it["asin"], "name": it["name"], "category": cat,
                "subcategory": sub, "brand": brand_of(it["name"]), "specs": "",
                "angle": "", "for_who": "", "skip_if": "", "complaints": "",
                "rank": it["rank"], "verified": "y",
                "image_url": it["image_url"],
                "source_url": f"https://www.amazon.com/dp/{it['asin']}",
                "stars": it["stars"],
            })
            added += 1
    with open(CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    print(f"added {added} rows — total {len(rows)}")


if __name__ == "__main__":
    main()
