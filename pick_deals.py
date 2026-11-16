"""Pick today's deals from the Coolblue Awin feed.

python3 pick_deals.py data/coolblue/<date>.csv.gz   (all qualifying deals, strongest first)
python3 pick_deals.py --from-json                  (keep today's deals and numbers; restore images)
-> data/deals.json         (site deals)
-> data/img/<slug>.jpg     (product photos, from Coolblue's image CDN)
-> stories/deals-<date>.json (same order; every full group of 6 becomes a Story, or the first STORIES_PER_DAY)
"""
from zoneinfo import ZoneInfo
import argparse, datetime as dt, json, os, pathlib, re, subprocess
import pandas as pd

ROOT = pathlib.Path(__file__).parent
EXCLUDE = re.compile(r"cover|hoes|toner|sleeve|screenprotector|kabel|adapter|muurbeugel|beugel|cartridge", re.I)
CAT_RULES = [
    ("kitchen", r"koffie|espresso|keuken|airfryer|friteuse|blender|pannen|kookplaat|oven|magnetron|waterkoker|keukenmachine|KM \d|nespresso|sage|kenwood|kitchenaid|de.longhi|jura|etna|krups|tefal|ninja"),
    ("home", r"stofzuig|deebot|robot|wasmachine|droger|wasdroger|WQ\d|vaatwasser|koelkast|luchtreiniger|ventilator|verwarming|lamp|hue|deurbel|ip-camera|beveiligingscamera|roborock|ecovacs|venta|aquatrio|dyson|bissell|luchtbevochtiger"),
    ("care", r"tandenborstel|scheer|haar|föhn|epilator|weegschaal|oral-b|philips one"),
    ("sport", r"fiets|sport|fitness|hardloop|step|e-step"),
    ("baby", r"baby"),
]
COND = {"Undamaged": "undamaged", "Like new": "like_new"}


def category(name, mcat):
    s = f"{name} {mcat}"
    for cat, rx in CAT_RULES:
        if re.search(rx, s, re.I):
            return cat
    return "tech"


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48]


# Popularity proxy until we have real signals (our own clicks/sales per product, sell-out speed from price history):
# mainstream brands and product types people search for most.
POP_BRANDS = {"apple", "samsung", "sony", "philips", "dyson", "lg", "bose", "jbl", "garmin", "dji", "nintendo", "microsoft",
              "lenovo", "hp", "asus", "google", "oral-b", "braun", "de'longhi", "nespresso", "ninja", "roborock", "ecovacs",
              "bosch", "aeg", "miele", "sennheiser", "sonos", "logitech", "canon", "nikon", "xiaomi", "kitchenaid", "philips hue"}
POP_TYPES = re.compile(r"iphone|ipad|macbook|airpods|galaxy|playstation|ps5|xbox|switch|oled|qled|televisie|\btv\b|laptop|koptelefoon|"
                       r"oordopjes|smartwatch|airfryer|robotstofzuiger|stofzuiger|espresso|koffiemachine|wasmachine|wasdroger|soundbar", re.I)
STRONG_PCT, STRONG_SAVE = 25, 60   # always first
MIN_PCT, MIN_PRICE = 20, 80        # normal deals
POP_MIN_PCT, POP_MIN_PRICE = 10, 50  # popular products may have a smaller discount
STORY_LIMIT = int(os.environ.get("STORIES_PER_DAY") or 0)   # 0 = no limit
STORY_HISTORY = ROOT / "data" / "story_history.json"        # deals already shown in a Story: slug -> {date, price}
MIN_STORIES = int(os.environ.get("MIN_STORIES", "10"))
REPEAT_AFTER_DAYS = 7
REPEAT_DROP = 0.95   # a deal may return to Stories only if its price fell at least 5% below the price we showed


def select(df):
    t = df[(df.data_feed_id == 95895) & df.condition.isin(COND) & (df.in_stock == 1) & df.base_price.notna()].copy()
    t = t[~t.product_name.str.contains(EXCLUDE) & ~t.merchant_category.fillna("").str.contains(EXCLUDE)]
    t["pct"] = (1 - t.search_price / t.base_price) * 100
    t["save"] = t.base_price - t.search_price
    t = t.sort_values("search_price").drop_duplicates("merchant_product_id")   # best unit per product
    pop = t.brand_name.fillna("").str.lower().isin(POP_BRANDS) | t.product_name.str.contains(POP_TYPES)
    strong = (t.pct >= STRONG_PCT) & (t.save >= STRONG_SAVE) & (t.base_price >= MIN_PRICE)
    normal = (t.pct >= MIN_PCT) & (t.base_price >= MIN_PRICE)
    popular = pop & (t.pct >= POP_MIN_PCT) & (t.base_price >= POP_MIN_PRICE)
    t = t[strong | normal | popular].copy()
    # tier 0 = strong deals, 1 = popular products, 2 = other good deals; within a tier rank by % and euros saved
    t["tier"] = 2
    t.loc[pop.reindex(t.index) & ~strong.reindex(t.index), "tier"] = 1
    t.loc[strong.reindex(t.index), "tier"] = 0
    t["score"] = t.pct * (t.save.clip(upper=600) ** 0.5)
    t["key"] = t.product_name.str.replace(r"\s*\bMaat\s+\S+", "", regex=True).str.lower()   # one ring/shoe size per model
    t = t.sort_values(["tier", "score"], ascending=[True, False]).drop_duplicates("key")
    return t


def fetch_image(slug, url):
    imgdir = ROOT / "data" / "img"; imgdir.mkdir(parents=True, exist_ok=True)
    img = imgdir / f"{slug}.jpg"
    if url and not img.exists():
        subprocess.run(["curl", "-sSL", "--max-time", "30", "-o", str(img), url], check=False)
    return f"{slug}.jpg" if img.exists() and img.stat().st_size > 1000 else None


def write_outputs(date, deals, checked, story_count):
    out = {"date": date, "checked": checked, "story_count": story_count, "deals": deals}
    (ROOT / "data" / "deals.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    imgdir = ROOT / "data" / "img"
    badge = {"undamaged": "Tweedekans · onbeschadigd", "like_new": "Tweedekans · als nieuw"}
    stories = [dict(store="coolblue", slug=f"coolblue-{d['slug']}", brand=d["brand"], name=d["name"], price=d["price"],
                    old_price=d["was"], old_label="Nieuwprijs", badge=badge[d["condition"]],
                    image=str(imgdir / d["image"]) if d["image"] else None, link=d["story_link"])
               for d in deals]
    (ROOT / "stories").mkdir(exist_ok=True)
    (ROOT / "stories" / f"deals-{date}.json").write_text(json.dumps(stories, indent=1, ensure_ascii=False))
    tiers = {k: sum(1 for d in deals if d.get("tier") == k) for k in (0, 1, 2)}
    print(f"{len(deals)} deals for {date} (strong {tiers[0]}, popular {tiers[1]}, other {tiers[2]}); {story_count} Stories with new deals")


PRUNE_MIN_PCT = 10   # below this a Tweedekans "deal" is no longer worth showing


def prune(feed):
    """Intra-day refresh: a deal stays only while the same product is still in Tweedekans, in stock and discounted.
    Prices are updated in place; deal numbers and Story groups never shift (removed numbers just disappear)."""
    data = json.loads((ROOT / "data" / "deals.json").read_text())
    for d in data["deals"]:   # images for every deal of the day (Story images are re-rendered from the morning list)
        d["image"] = fetch_image(d["slug"], d.get("image_url"))
    df = pd.read_csv(feed, low_memory=False)
    t = df[(df.data_feed_id == 95895) & df.condition.isin(COND) & (df.in_stock == 1) & df.base_price.notna()].copy()
    t["slug"] = t.product_name.map(slugify)
    best = t.sort_values("search_price").drop_duplicates("slug").set_index("slug")
    keep, gone, changed = [], [], 0
    for d in data["deals"]:
        if d.get("store") != "coolblue" or d["slug"] not in best.index:
            gone.append(d); continue
        r = best.loc[d["slug"]]
        off = int(round((1 - r.search_price / r.base_price) * 100))
        if off < PRUNE_MIN_PCT:
            gone.append(d); continue
        if float(r.search_price) != d["price"] or float(r.base_price) != d["was"]:
            changed += 1
            d.update(price=float(r.search_price), was=float(r.base_price), off=off)
        keep.append(d)
    data["deals"] = keep
    data["checked"] = dt.datetime.now(ZoneInfo("Europe/Amsterdam")).strftime("%H:%M")
    (ROOT / "data" / "deals.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    print(f"prune: {len(keep)} deals still live, {len(gone)} ended and removed, {changed} prices updated")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("feed", nargs="?")
    ap.add_argument("--from-json", action="store_true", help="re-use data/deals.json (same deals and numbers), only restore images")
    ap.add_argument("--prune", action="store_true", help="check today's deals against a fresh feed: drop ended deals, update prices; numbers stay")
    a = ap.parse_args()
    if a.prune:
        prune(a.feed)
        return
    if a.from_json:
        data = json.loads((ROOT / "data" / "deals.json").read_text())
        for d in data["deals"]:
            d["image"] = fetch_image(d["slug"], d.get("image_url"))
        write_outputs(data["date"], data["deals"], data["checked"], data.get("story_count", len(data["deals"]) // 6))
        return
    date = re.search(r"(\d{4}-\d{2}-\d{2})", a.feed).group(1)
    t = select(pd.read_csv(a.feed, low_memory=False))
    t["slug"] = t.product_name.map(slugify)
    t = t.drop_duplicates("slug")
    # Never repeat a deal in Stories: only products not shown before (same-day reruns keep today's picks),
    # unless the price dropped clearly. Already-shown deals stay on the site, after the Story deals.
    hist = json.loads(STORY_HISTORY.read_text()) if STORY_HISTORY.exists() else {}
    def fresh(r):
        h = hist.get(r.slug)
        return h is None or h["date"] == date or r.search_price <= h["price"] * REPEAT_DROP
    t["fresh"] = t.apply(fresh, axis=1)
    f = t[t.fresh]
    # Story slots: per Story of 6, the 4 strongest deals first, then 2 popular products (smaller discount is OK).
    strong_l = list(f[f.tier == 0].index); pop_l = list(f[f.tier == 1].index); rest_l = list(f[f.tier == 2].index)
    order = []
    for _ in range(STORY_LIMIT or len(f) // 6):
        grp = [strong_l.pop(0) for _ in range(4) if strong_l]
        grp += [pop_l.pop(0) for _ in range(2) if pop_l]
        while len(grp) < 6 and (strong_l or pop_l or rest_l):   # fill up when a tier runs out
            grp.append((strong_l or pop_l or rest_l).pop(0))
        if len(grp) < 6:
            break
        order += grp
    # Joseph 2026-11-16: at least MIN_STORIES Stories a day. If new deals don't fill them, top up with the strongest
    # deals that are still live and were last shown in a Story at least REPEAT_AFTER_DAYS ago.
    if len(order) // 6 < MIN_STORIES:
        cutoff = (dt.date.fromisoformat(date) - dt.timedelta(days=REPEAT_AFTER_DAYS)).isoformat()
        old_ok = [i for i in t.index if i not in set(order) and not t.at[i, "fresh"] and hist[t.at[i, "slug"]]["date"] <= cutoff]
        need = MIN_STORIES * 6 - len(order)
        top = old_ok[:need - need % 6] if len(old_ok) >= need else old_ok[:len(old_ok) - len(old_ok) % 6]
        order += top
        if top:
            print(f"top-up: {len(top) // 6} Stories with deals last shown {REPEAT_AFTER_DAYS}+ days ago")
    story_count = len(order) // 6
    # Then everything else, newest first (date it first appeared in our Stories; new today = today), strongest first within a day.
    # Deal numbers follow this order: Story k = deals 6k-5 .. 6k, and the site lists deals new -> old.
    seen_on = {i: (date if t.at[i, "fresh"] or i in set(order) else hist[t.at[i, "slug"]]["date"]) for i in t.index}
    rest = [i for i in t.index if i not in set(order)]
    rest.sort(key=lambda i: seen_on[i], reverse=True)   # stable: keeps tier/score order within a day
    order += rest
    t = t.loc[order]
    deals = []
    for _, r in t.iterrows():
        slug = r.slug
        url = r.merchant_image_url.replace("2048x2048", "800x800") if isinstance(r.merchant_image_url, str) else None
        deals.append({
            "id": len(deals) + 1, "slug": slug, "store": "coolblue", "country": "nl",
            "cat": category(r.product_name, str(r.merchant_category)),
            "name": r.product_name, "brand": r.brand_name, "tier": int(r.tier),
            "price": float(r.search_price), "was": float(r.base_price), "off": int(round(r.pct)),
            "condition": COND[r.condition], "image": fetch_image(slug, url), "image_url": url,
            "link": f"{r.aw_deep_link}&clickref=web", "story_link": f"{r.aw_deep_link}&clickref=ig-story",
        })
    for d in deals[:story_count * 6]:
        hist[d["slug"]] = {"date": date, "price": d["price"]}
    STORY_HISTORY.write_text(json.dumps(hist, indent=0, sort_keys=True))
    write_outputs(date, deals, dt.datetime.now(ZoneInfo("Europe/Amsterdam")).strftime("%H:%M"), story_count)


if __name__ == "__main__":
    main()
