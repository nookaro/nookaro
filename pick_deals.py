"""Pick today's deals from the Coolblue Awin feeds (Awin Create-a-Feed, one CSV with several feeds).

NL: Tweedekans (95895, was = base_price), Aanbiedingen (95830, was = custom_5, rating custom_3, reviews custom_4),
    3 dagaanbiedingen (95932, was = base_price).  BE: Aanbiedingen (95941) and Dagaanbieding (95840, custom_3 == Available).
BE Tweedekans (117570) has no old price and Tuinmeubelshop (98302) has none at all, so both are skipped.

python3 pick_deals.py data/coolblue/<date>.csv.gz   (all qualifying deals, strongest first)
python3 pick_deals.py --from-json                  (keep today's deals and numbers; restore images)
-> data/deals.json         (site deals)
-> data/img/<slug>.jpg     (product photos, from Coolblue's image CDN)
-> stories/deals-<date>.json (same order; every full group of 6 becomes a Story, or the first STORIES_PER_DAY)
"""
from zoneinfo import ZoneInfo
import argparse, concurrent.futures as cf, datetime as dt, json, math, os, pathlib, re, subprocess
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
# Stories per country per day (fresh deals only; the feeds have 1000+ deals, far more than anyone swipes through).
STORY_MAX = {"nl": int(os.environ.get("STORIES_NL") or 10), "be": int(os.environ.get("STORIES_BE") or 3)}   # Joseph 2026-11-17: 10 NL + 3 BE
POP_REVIEWS, POP_RATING = 100, 8.5   # real popularity from Coolblue: many reviews and a high score
STORY_HISTORY = ROOT / "data" / "story_history.json"        # deals already shown in a Story: slug -> {date, price}
MIN_STORIES = int(os.environ.get("MIN_STORIES", "10"))
REPEAT_AFTER_DAYS = 7
REPEAT_DROP = 0.95   # a deal may return to Stories only if its price fell at least 5% below the price we showed


def candidates(df):
    """All Coolblue deals from the combined feed in one shape: country, kind, condition, was (old price), reviews, rating."""
    num = lambda c: pd.to_numeric(c, errors="coerce")
    an = df[df.data_feed_id == 95830]
    pop = pd.DataFrame({"product_name": an.product_name, "rev": num(an.custom_4), "rat": num(an.custom_3)}).drop_duplicates("product_name").set_index("product_name")
    parts = []
    def add(fid, country, kind, was, cond, extra=None):
        g = df[df.data_feed_id == fid]
        if extra is not None:
            g = g[extra(g)]
        g = g.copy()
        g["was"], g["country"], g["kind"] = num(was(g)), country, kind
        g["cond"] = g.condition.map(COND) if cond is None else cond
        parts.append(g)
    add(95895, "nl", "tk", lambda g: g.base_price, None, lambda g: g.condition.isin(COND))
    add(95830, "nl", "new", lambda g: g.custom_5, "new")
    add(95932, "nl", "dag", lambda g: g.base_price, "dag")
    add(95941, "be", "new", lambda g: g.base_price, "new")
    add(95840, "be", "dag", lambda g: g.base_price, "dag", lambda g: g.custom_3.astype(str).str.lower() == "available")
    t = pd.concat(parts, ignore_index=True)
    t = t[(t.in_stock == 1) & t.was.notna() & (t.was > t.search_price)]
    t = t[~t.product_name.str.contains(EXCLUDE) & ~t.merchant_category.fillna("").str.contains(EXCLUDE)].copy()
    t["rev"] = t.product_name.map(pop.rev); t["rat"] = t.product_name.map(pop.rat)
    t["slug"] = t.product_name.map(slugify)
    t.loc[t.country == "be", "slug"] = "be-" + t.slug
    t["pct"] = (1 - t.search_price / t.was) * 100
    t["save"] = t.was - t.search_price
    return t


def select(df):
    t = candidates(df)
    t = t.sort_values("search_price").drop_duplicates(["country", "merchant_product_id"])   # best unit per product
    proxy = t.brand_name.fillna("").str.lower().isin(POP_BRANDS) | t.product_name.str.contains(POP_TYPES)
    real = (t.rev >= POP_REVIEWS) & (t.rat >= POP_RATING)
    pop = real | (t.rev.isna() & proxy)   # products without Coolblue reviews in the feed fall back to the brand list
    strong = (t.pct >= STRONG_PCT) & (t.save >= STRONG_SAVE) & (t.was >= MIN_PRICE)
    normal = (t.pct >= MIN_PCT) & (t.was >= MIN_PRICE)
    popular = pop & (t.pct >= POP_MIN_PCT) & (t.was >= POP_MIN_PRICE)
    dag = (t.kind == "dag") & (t.pct >= POP_MIN_PCT)   # Coolblue's own deal of the day
    keep = strong | normal | popular | dag
    t, pop, strong = t[keep].copy(), pop[keep], strong[keep]
    # tier 0 = strong deals, 1 = popular products, 2 = other good deals; within a tier rank by %, euros saved and reviews
    t["tier"] = 2
    t.loc[pop & ~strong, "tier"] = 1
    t.loc[strong, "tier"] = 0
    t["score"] = t.pct * (t.save.clip(upper=600) ** 0.5) * (1 + (t.rev.fillna(0) + 1).map(math.log10) / 3)
    t["key"] = t.country + ":" + t.product_name.str.replace(r"\s*\bMaat\s+\S+", "", regex=True).str.lower()   # one size per model
    t = t.sort_values(["tier", "score"], ascending=[True, False]).drop_duplicates("key").drop_duplicates("slug")
    return t


def fetch_image(slug, url):
    imgdir = ROOT / "data" / "img"; imgdir.mkdir(parents=True, exist_ok=True)
    img = imgdir / f"{slug}.jpg"
    for u in ([url, url.replace("image.coolblue.be", "image.coolblue.nl")] if url else []):   # same photo on both CDNs
        if img.exists() and img.stat().st_size > 1000:
            break
        subprocess.run(["curl", "-sSL", "--max-time", "30", "-o", str(img), u], check=False, stderr=subprocess.DEVNULL)
    return f"{slug}.jpg" if img.exists() and img.stat().st_size > 1000 else None


KIND_BADGE = {"undamaged": "Tweedekans · onbeschadigd", "like_new": "Tweedekans · als nieuw", "new": "Aanbieding", "dag": "Dagdeal"}


def fetch_images(deals):
    """Download missing product photos in parallel (1000+ deals since the Aanbiedingen feeds were added)."""
    with cf.ThreadPoolExecutor(16) as ex:
        for d, img in zip(deals, ex.map(lambda d: fetch_image(d["slug"], d.get("image_url")), deals)):
            d["image"] = img


def write_outputs(date, deals, checked, story_count):
    out = {"date": date, "checked": checked, "story_count": story_count, "deals": deals}
    (ROOT / "data" / "deals.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    imgdir = ROOT / "data" / "img"
    stories = [dict(id=d["id"], store="coolblue", country=d.get("country", "nl"), kind=d.get("kind", "tk"),
                    slug=f"coolblue-{d['slug']}", brand=d["brand"], name=d["name"], price=d["price"],
                    old_price=d["was"], old_label="Nieuwprijs" if d.get("kind", "tk") == "tk" else "Van", badge=KIND_BADGE[d["condition"]],
                    image=str(imgdir / d["image"]) if d["image"] else None, link=d["story_link"])
               for d in deals if d["id"] <= story_count * 6]
    (ROOT / "stories").mkdir(exist_ok=True)
    (ROOT / "stories" / f"deals-{date}.json").write_text(json.dumps(stories, indent=1, ensure_ascii=False))
    tiers = {k: sum(1 for d in deals if d.get("tier") == k) for k in (0, 1, 2)}
    by_c = {c: sum(1 for d in deals if d.get("country", "nl") == c) for c in ("nl", "be")}
    print(f"{len(deals)} deals for {date} (NL {by_c['nl']}, BE {by_c['be']}; strong {tiers[0]}, popular {tiers[1]}, other {tiers[2]}); {story_count} Stories")


PRUNE_MIN_PCT = 10   # below this a Tweedekans "deal" is no longer worth showing


def prune(feed):
    """Intra-day refresh: a deal stays only while the same product is still in one of the feeds, in stock and discounted.
    Prices are updated in place; deal numbers and Story groups never shift (removed numbers just disappear)."""
    data = json.loads((ROOT / "data" / "deals.json").read_text())
    fetch_images(data["deals"])   # images for every deal of the day (Story images are re-rendered from the morning list)
    t = candidates(pd.read_csv(feed, low_memory=False))
    best = t.sort_values("search_price").drop_duplicates("slug").set_index("slug")
    keep, gone, changed = [], [], 0
    for d in data["deals"]:
        if d.get("store") != "coolblue" or d["slug"] not in best.index:
            gone.append(d); continue
        r = best.loc[d["slug"]]
        off = int(round(r.pct))
        if off < PRUNE_MIN_PCT:
            gone.append(d); continue
        if float(r.search_price) != d["price"] or float(r.was) != d["was"]:
            changed += 1
            d.update(price=float(r.search_price), was=float(r.was), off=off)
        keep.append(d)
    write_outputs(data["date"], keep, dt.datetime.now(ZoneInfo("Europe/Amsterdam")).strftime("%H:%M"),
                  data.get("story_count", len(keep) // 6))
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
        fetch_images(data["deals"])
        write_outputs(data["date"], data["deals"], data["checked"], data.get("story_count", len(data["deals"]) // 6))
        return
    date = re.search(r"(\d{4}-\d{2}-\d{2})", a.feed).group(1)
    t = select(pd.read_csv(a.feed, low_memory=False))
    # Never repeat a deal in Stories: only products not shown before (same-day reruns keep today's picks),
    # unless the price dropped clearly. Already-shown deals stay on the site, after the Story deals.
    hist = json.loads(STORY_HISTORY.read_text()) if STORY_HISTORY.exists() else {}
    def fresh(r):
        h = hist.get(r.slug)
        return h is None or h["date"] == date or r.search_price <= h["price"] * REPEAT_DROP
    t["fresh"] = t.apply(fresh, axis=1)
    order = []
    for country in ("nl", "be"):   # all NL Stories first, then the Belgian ones (each Story is one country: flag on top)
        c = t[t.country == country]
        f = c[c.fresh]
        # Story 1 of a country opens with Coolblue's deals of the day; then per Story 4 strongest + 2 popular products.
        dag_l = list(f[(f.kind == "dag")].index)[:6] if country == "nl" else []
        f = f.drop(dag_l)
        strong_l = list(f[f.tier == 0].index); pop_l = list(f[f.tier == 1].index); rest_l = list(f[f.tier == 2].index)
        mine = []
        for _ in range(STORY_MAX[country]):
            grp = dag_l[:]; dag_l = []
            grp += [strong_l.pop(0) for _ in range(max(0, 4 - len(grp))) if strong_l]
            grp += [pop_l.pop(0) for _ in range(2) if pop_l and len(grp) < 6]
            while len(grp) < 6 and (strong_l or pop_l or rest_l):   # fill up when a tier runs out
                grp.append((strong_l or pop_l or rest_l).pop(0))
            if len(grp) < 6:
                break
            mine += grp
        # Joseph 2026-11-16: at least MIN_STORIES Stories a day (NL). If new deals don't fill them, top up with the
        # strongest deals that are still live and were last shown in a Story at least REPEAT_AFTER_DAYS ago.
        if country == "nl" and len(mine) // 6 < MIN_STORIES:
            cutoff = (dt.date.fromisoformat(date) - dt.timedelta(days=REPEAT_AFTER_DAYS)).isoformat()
            old_ok = [i for i in c.index if i not in set(mine) and not t.at[i, "fresh"] and hist[t.at[i, "slug"]]["date"] <= cutoff]
            need = MIN_STORIES * 6 - len(mine)
            top = old_ok[:need - need % 6] if len(old_ok) >= need else old_ok[:len(old_ok) - len(old_ok) % 6]
            mine += top
            if top:
                print(f"top-up: {len(top) // 6} Stories with deals last shown {REPEAT_AFTER_DAYS}+ days ago")
        order += mine
    story_count = len(order) // 6
    # Then everything else, newest first (date it first appeared in our Stories; new today = today), strongest first within a day.
    # Deal numbers follow this order: Story k = deals 6k-5 .. 6k, and the site lists deals new -> old.
    in_story = set(order)
    seen_on = {i: (date if t.at[i, "fresh"] or i in in_story else hist[t.at[i, "slug"]]["date"]) for i in t.index}
    rest = [i for i in t.index if i not in in_story]
    rest.sort(key=lambda i: seen_on[i], reverse=True)   # stable: keeps tier/score order within a day
    t = t.loc[order + rest]
    deals = []
    for _, r in t.iterrows():
        url = r.merchant_image_url.replace("2048x2048", "800x800") if isinstance(r.merchant_image_url, str) else None
        deals.append({
            "id": len(deals) + 1, "slug": r.slug, "store": "coolblue", "country": r.country, "kind": r.kind,
            "cat": category(r.product_name, str(r.merchant_category)),
            "name": r.product_name, "brand": r.brand_name if isinstance(r.brand_name, str) else "", "tier": int(r.tier),
            "price": float(r.search_price), "was": float(r.was), "off": int(round(r.pct)),
            "reviews": None if pd.isna(r.rev) else int(r.rev), "rating": None if pd.isna(r.rat) else float(r.rat),
            "condition": r.cond, "image": None, "image_url": url,
            "link": f"{r.aw_deep_link}&clickref=web", "story_link": f"{r.aw_deep_link}&clickref=ig-story",
        })
    for d in deals[:story_count * 6]:   # Awin clickref per Story (ig-s1, ig-s2, ...) shows which Story numbers bring clicks and sales
        d["story_link"] = d["story_link"].replace("clickref=ig-story", f"clickref=ig-s{(d['id'] - 1) // 6 + 1}")
    fetch_images(deals)
    for d in deals[:story_count * 6]:
        hist[d["slug"]] = {"date": date, "price": d["price"]}
    STORY_HISTORY.write_text(json.dumps(hist, indent=0, sort_keys=True))
    write_outputs(date, deals, dt.datetime.now(ZoneInfo("Europe/Amsterdam")).strftime("%H:%M"), story_count)


if __name__ == "__main__":
    main()
