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
    # --- batch 3: lawn & garden ---
    "553760":      ("yard", "grills-outdoor-cooking"),
    "551242":      ("yard", "mowers-outdoor-power"),
    "3610851":     ("yard", "gardening"),
    "553788":      ("yard", "outdoor-decor"),
    "1272941011":  ("yard", "pools-hot-tubs"),
    "552808":      ("yard", "generators"),
    "3043471":     ("yard", "snow-removal"),
    # --- batch 3: appliances (high ticket) ---
    "3741271":     ("appliances", "dishwashers"),
    "18116194011": ("appliances", "laundry-appliances"),
    "17921061011": ("appliances", "refrigerators"),
    "18116197011": ("appliances", "ranges-ovens"),
    # --- batch 3: baby ---
    "166835011":   ("baby", "car-seats"),
    "166842011":   ("baby", "strollers"),
    "695338011":   ("baby", "nursery"),
    "166777011":   ("baby", "baby-feeding"),
    # --- batch 3: sporting goods ---
    "3407731":     ("fitness", "exercise-fitness"),
    "706813011":   ("fitness", "hunting-fishing"),
    "10971181011": ("fitness", "sports-gear"),
    # --- batch 3: more pet ---
    "2975333011":  ("pet", "pet-carriers"),
    "2975346011":  ("pet", "pet-gates"),
    "2975377011":  ("pet", "pet-health"),
    "2975434011":  ("pet", "dog-treats"),
    "2975339011":  ("pet", "collars-harnesses"),
    "2975413011":  ("pet", "pet-toys"),
    # --- batch 3: remaining kitchen/home ---
    "13838481":    ("kitchen", "electric-skillets"),
    "3741521":     ("kitchen", "wine-cellars"),
    "2686378011":  ("kitchen", "kegerators"),
    "3206325011":  ("home", "kids-home"),
    # --- batch 4: beauty (Pinterest's top vertical) ---
    "11057241":    ("beauty", "hair-care"),
    "11058281":    ("beauty", "makeup"),
    "11060451":    ("beauty", "skin-care"),
    "11056591":    ("beauty", "fragrance"),
    "17242866011": ("beauty", "foot-hand-nail"),
    "3777891":     ("beauty", "personal-care"),
    "3778591":     ("beauty", "shave-hair-removal"),
    "15144566011": ("beauty", "salon-spa"),
    # --- batch 4: home improvement ---
    "495224":      ("diy", "lighting-ceiling-fans"),
    "511228":      ("diy", "hardware"),
    "228899":      ("diy", "paint-supplies"),
    "3754161":     ("diy", "kitchen-bath-fixtures"),
    "13400631":    ("diy", "storage-organization"),
    "3180231":     ("diy", "safety-security"),
    "495266":      ("diy", "electrical"),
    "553244":      ("diy", "measuring-layout"),
    # --- batch 4: toys ---
    "166220011":   ("toys", "games"),
    "166092011":   ("toys", "building-toys"),
    "166359011":   ("toys", "puzzles"),
    "166057011":   ("toys", "arts-crafts"),
    "166269011":   ("toys", "learning-education"),
    "166118011":   ("toys", "dolls"),
    "6925830011":  ("toys", "rc-vehicles"),
    "166164011":   ("toys", "kids-electronics"),
    # --- batch 4: office ---
    "1069242":     ("office", "office-supplies"),
    "1069102":     ("office", "office-furniture"),
    "172574":      ("office", "office-electronics"),
    "12899801":    ("office", "education-crafts"),
    # --- batch 5: appliances / baby ---
    "18116205011": ("appliances", "garbage-disposals"),
    "166863011":   ("baby", "baby-safety"),
    "17726796011": ("baby", "travel-gear"),
    "166764011":   ("baby", "diapering"),
    "166887011":   ("baby", "potty-training"),
    "239225011":   ("baby", "activity-entertainment"),
    "166804011":   ("baby", "for-moms"),
    "239226011":   ("baby", "baby-gifts"),
    # --- batch 5: home improvement ---
    "551240":      ("diy", "building-supplies"),
    "13749581":    ("diy", "plumbing"),
    "120225786011": ("diy", "air-tools"),
    "328182011":   ("diy", "power-hand-tools"),
    "13397451":    ("diy", "home-improvement-appliances"),
    "553844":      ("yard", "pest-control"),
    # --- batch 5: beauty / office ---
    "11062741":    ("beauty", "beauty-tools"),
    "120225719011": ("beauty", "beauty-gift-sets"),
    "1068972":     ("office", "envelopes-mailers"),
    "1068956":     ("office", "office-lighting"),
    "1069254":     ("office", "presentation-boards"),
    # --- batch 5: toys / yard / fitness ---
    "166027011":   ("toys", "novelty-toys"),
    "1266203011":  ("toys", "party-supplies"),
    "19431275011": ("toys", "collectible-toys"),
    "196601011":   ("toys", "baby-toddler-toys"),
    "13638732011": ("yard", "outdoor-heating"),
    "706814011":   ("fitness", "outdoor-recreation"),
    "3422351":     ("fitness", "sports-medicine"),
    "3394801":     ("fitness", "sports-accessories"),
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
