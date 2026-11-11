"""Pick today's deals from the Coolblue Awin feed.

python3 pick_deals.py data/coolblue/2026-11-11.csv.gz [--n 24] [--stories 6]
-> data/deals.json         (site deals)
-> data/img/<slug>.jpg     (product photos, from Coolblue's image CDN)
-> stories/deals-<date>.json (top N for Instagram Stories)
"""
from zoneinfo import ZoneInfo
import argparse, datetime as dt, json, pathlib, re, subprocess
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("feed")
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--stories", type=int, default=6)
    a = ap.parse_args()
    date = re.search(r"(\d{4}-\d{2}-\d{2})", a.feed).group(1)
    df = pd.read_csv(a.feed, low_memory=False)
    t = df[(df.data_feed_id == 95895) & df.condition.isin(COND) & (df.in_stock == 1) & df.base_price.notna()].copy()
    t = t[~t.product_name.str.contains(EXCLUDE) & ~t.merchant_category.fillna("").str.contains(EXCLUDE)]
    t["pct"] = (1 - t.search_price / t.base_price) * 100
    t["save"] = t.base_price - t.search_price
    t = t[(t.pct >= 20) & (t.base_price >= 80)]
    # best unit per product, ranked by a mix of % and euros saved
    t = t.sort_values("search_price").drop_duplicates("merchant_product_id")
    t["score"] = t.pct * (t.save.clip(upper=600) ** 0.5)
    t = t.sort_values("score", ascending=False).head(a.n)

    imgdir = ROOT / "data" / "img"; imgdir.mkdir(parents=True, exist_ok=True)
    deals = []
    for i, (_, r) in enumerate(t.iterrows(), 1):
        slug = slugify(r.product_name)
        img = imgdir / f"{slug}.jpg"
        if not img.exists():
            subprocess.run(["curl", "-sSL", "--max-time", "30", "-o", str(img),
                            r.merchant_image_url.replace("2048x2048", "800x800")], check=False)
        deals.append({
            "id": i, "slug": slug, "store": "coolblue", "country": "nl",
            "cat": category(r.product_name, str(r.merchant_category)),
            "name": r.product_name, "brand": r.brand_name,
            "price": float(r.search_price), "was": float(r.base_price), "off": int(round(r.pct)),
            "condition": COND[r.condition], "image": f"{slug}.jpg" if img.exists() and img.stat().st_size > 1000 else None,
            "link": f"{r.aw_deep_link}&clickref=web", "story_link": f"{r.aw_deep_link}&clickref=ig-story",
        })
    out = {"date": date, "checked": dt.datetime.now(ZoneInfo("Europe/Amsterdam")).strftime("%H:%M"), "deals": deals}
    (ROOT / "data" / "deals.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))

    badge = {"undamaged": "Tweedekans · onbeschadigd", "like_new": "Tweedekans · als nieuw"}
    stories = [dict(store="coolblue", slug=f"coolblue-{d['slug']}", brand=d["brand"], name=d["name"], price=d["price"],
                    old_price=d["was"], old_label="Nieuwprijs", badge=badge[d["condition"]],
                    image=str(imgdir / d["image"]) if d["image"] else None, link=d["story_link"])
               for d in deals[:a.stories]]
    (ROOT / "stories" / f"deals-{date}.json").write_text(json.dumps(stories, indent=1, ensure_ascii=False))
    print(f"{len(deals)} site deals, {len(stories)} story deals for {date}")


if __name__ == "__main__":
    main()
