"""Shop deals from Daisycon and TradeTracker (since 2026-11-30): fetch the product feeds of our approved campaigns, keep real discounts, write data/daisycon.json.

Feeds need no key: https://daisycon.io/datafeed/?media_id=<our media>&program_id=<campaign>&standard_id=<feed standard>...
Only products with an old price (price_old > price), a working photo and stock go in. Joseph 2026-11-25:
Daisycon Stories go out between 13:00 and 14:00 Dutch time (workflow daisycon.yml), with flag and music like Coolblue.

python3 pipeline/daisycon.py            -> data/daisycon.json + data/img/dc-*.jpg
"""
import concurrent.futures as cf, datetime as dt, json, math, os, pathlib, re, sys, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pick_deals import category, slugify  # same categories and slugs as the Coolblue deals

MEDIA_ID = 447809   # Daisycon media "Nookaro"
# (program_id, feed standard_id, shop name, default category). Found 2026-11-25 by probing daisycon.io.
# Left out: HLN Shop 15148 (mostly Belgian trips, theatre, events and restaurant vouchers mixed with products),
# Gereedschapspecialist 13231 and Dealrunner 13293 (no old price in feed), refurbed 20160 (200k products,
# feed too big for now), Eufy 18489 (international feed, locale still to find).
PROGRAMS = [
    (15574, 6, "Teufel", "tech"),
    (18088, 6, "Quadcopter-shop", "tech"),
    (9711, 6, "Remarkt", "tech"),
    (14372, 7, "Donnay", "sport"),
    (19568, 1, "Gabiona", "home"),
    (19165, 8, "DoubleDry", "home"),
    (16616, 1, "Mijn Hummeltje", "baby"),
]
# TradeTracker (affiliate site Nookaro 520179), approved 2026-11-30: (feed id, shop name, default category).
# Feed URLs need no key; Claude's workspace can't reach pf.tradetracker.net, GitHub can.
TT_FEEDS = [
    (254842, "Expert", "tech"),    # Folder aanbieding (weekly folder deals)
    (894529, "Expert", "tech"),    # Dagaanbieding
    (254727, "Expert", "tech"),    # Algemeen (all products; only real discounts pass)
    (1096447, "HEMA", "home"),     # Aanbiedingen
]
TT_URL = ("https://pf.tradetracker.net/?aid=520179&encoding=utf-8&type=json&fid={}"
          "&filter_html=1&filter_stock=1&categoryType=2&additionalType=2")
FASHION = r"(kleding|\bdames|\bheren|jas\b|jassen|trui|vest\b|broek|jurk|jumpsuit|blouse|shirt|sokken|ondergoed|pyjama|lingerie|schoenen)"
NOT_PRODUCTS = (r"(verblijf|overnacht|hotel|arrangement|stedentrip|citytrip|\d+\s*(dagen|nachten)|daags|daagse|thermae|wellness|"
                r"sauna|vakantie|\breis|ticket|toegang|workshop|cadeaukaart|giftcard|bon\b)")   # trips, stays, tickets
NO_STORY = {"Gabiona"}   # niche shop (gabion garden baskets): site only, no Stories
MIN_PCT, MIN_SAVE, MIN_PRICE = 20, 15, 15     # real discount, at least €15 saved, no tiny items
PER_SHOP_SITE = 100                          # best deals per shop on the site (Stories come from these)
PER_STORY = 6
DC_STORIES = int(os.environ.get("DC_STORIES") or 6)   # Joseph 2026-11-25: at least 6 Daisycon Stories a day
DC_STORIES_MAX = 8
REPEAT_AFTER_DAYS = 7
MIN_GAP_DAYS = 2   # top-up: a deal may come back after 2 days when there are not enough fresh deals
TODAY = dt.datetime.now(ZoneInfo("Europe/Amsterdam")).date().isoformat()
HIST = ROOT / "data" / "dc_story_history.json"
IMG = ROOT / "data" / "img"


def num(x):
    try:
        return float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None


def feed(pid, std):
    url = (f"https://daisycon.io/datafeed/?program_id={pid}&media_id={MEDIA_ID}&standard_id={std}&language_code=nl"
           f"&locale_id=1&type=JSON&encoding=utf8")
    req = urllib.request.Request(url, headers={"User-Agent": "nookaro-daily/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.loads(r.read())
    progs = data["datafeed"]["programs"]
    return [p["product_info"] for p in progs[0]["products"]] if progs else []


def tt_feed(fid):
    req = urllib.request.Request(TT_URL.format(fid), headers={"User-Agent": "nookaro-daily/1.0"})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = json.loads(r.read())
    out = []
    for p in data.get("products") or []:
        pr = p.get("properties") or {}
        first = lambda k: (pr.get(k) or [None])[0]
        out.append(dict(title=p.get("name"), price=(p.get("price") or {}).get("amount"), price_old=first("fromPrice"),
                        in_stock=str(first("stock") or "1") not in ("0",), link=p.get("URL"), brand=first("brand"),
                        category_path=first("categoryPath"), description_short=p.get("description"),
                        images=[{"location": u} for u in (p.get("images") or [])]))
    return out


def sources():
    """(network, program id, shop, default category, loader) for every feed; one shop may have several feeds."""
    for pid, std, shop, cat0 in PROGRAMS:
        yield "daisycon", pid, shop, cat0, (lambda pid=pid, std=std: feed(pid, std))
    for fid, shop, cat0 in TT_FEEDS:
        yield "tradetracker", fid, shop, cat0, (lambda fid=fid: tt_feed(fid))


def with_ref(link, ref, network):
    """Add our sub-id so we see which Story sold. TradeTracker: tt=<campaign>_<material>_<site>_<ref> or r=<ref>."""
    if network == "tradetracker":
        if re.search(r"[?&]tt=\d+_\d+_\d+_", link):
            return re.sub(r"([?&]tt=\d+_\d+_\d+_)[^&]*", lambda m: m.group(1) + ref, link)
        if re.search(r"[?&]r=", link):
            return re.sub(r"([?&]r=)[^&]*", lambda m: m.group(1) + ref, link, count=1)
        return link
    return link + ("&" if "?" in link else "?") + f"ws={ref}"


def image_url(info):
    imgs = info.get("images") or []
    for size in ("large", "medium", "small", None):
        for im in imgs:
            loc = im.get("location") or ""
            if (size is None or im.get("size") == size) and re.search(r"\.(jpe?g|png|webp)(\?|$)", loc, re.I):
                return loc
    return None


def fetch_image(slug, url):
    """Download once; keep only real images (Remarkt's feed sometimes points to the product page instead)."""
    f = IMG / f"{slug}.jpg"
    if f.exists() and f.stat().st_size > 2000:
        return f.name
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 nookaro"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
    except Exception:
        return None
    if len(body) < 2000 or not (body[:3] == b"\xff\xd8\xff" or body[:8] == b"\x89PNG\r\n\x1a\n" or body[8:12] == b"WEBP"):
        return None
    IMG.mkdir(parents=True, exist_ok=True)
    f.write_bytes(body)
    return f.name


def candidates():
    out, seen_by_shop = [], {}
    for network, pid, shop, cat0, load in sources():
        try:
            items = load()
        except Exception as e:   # one shop failing never stops the others
            print(f"daisycon: {shop} ({network} {pid}) feed failed: {e}")
            continue
        seen, n = seen_by_shop.setdefault(shop, set()), 0
        for i in items:
            price, was = num(i.get("price")), num(i.get("price_old"))
            if not price or not was or was <= price or price < MIN_PRICE:
                continue
            pct, save = (1 - price / was) * 100, was - price
            if pct < MIN_PCT or save < MIN_SAVE or pct > 90:
                continue
            if str(i.get("in_stock")).lower() in ("false", "0", "no"):
                continue
            img = image_url(i)
            title = (i.get("title") or "").strip()
            if not img or not title or not i.get("link") or re.search(NOT_PRODUCTS, f"{title} {(i.get('description_short') or i.get('description') or '')[:400]}", re.I):
                continue
            title = re.sub(r"^[\"'“”]+|[\"'“”]+", "", title).strip()
            key = re.sub(r"\s*[-–|]\s*(maat|size|kleur|color)\b.*$|\s+\b(XS|S|M|L|XL|XXL|\d{2,3})$", "", title, flags=re.I).lower()
            key = re.sub(r"\([^)]*\)", "", key)   # "(beige)"
            key = re.sub(r"\b(licht|donker|midden|mint|gebroken|off)? ?(zwart|wit|white|black|grijs|grey|gray|blauw|blue|rood|red|groen|green|"
                         r"beige|bruin|brown|antraciet|anthracite|roze|pink|ecru|geel|yellow|paars|oranje|zilver|silver|goud|gold)\b", "", key)
            model = re.findall(r"\b(?!\d+x\d+)(?=[a-z0-9-]*\d)(?=[a-z0-9-]*[a-z])[a-z0-9-]{5,}\b", key)   # model code, e.g. qe55s83h
            key = model[0] if model else re.sub(r"\s+", " ", key).strip()
            if key in seen:   # one size/colour per model
                continue
            seen.add(key)
            brand = (i.get("brand") or "").strip()
            if shop.split()[0].lower() in brand.lower():   # "Gabiona Deutschland" is the shop, not a brand
                brand = ""
            name = title if not brand or title.lower().startswith(brand.lower()) else f"{brand} {title}"
            name = re.sub(r"\b(\w+)\s+\1\b", r"\1", name, flags=re.I)   # "Donnay Donnay ..."
            cat = category(name, i.get("category_path") or i.get("category") or "")
            if re.search(FASHION, f"{name} {i.get('category_path') or ''}", re.I):
                cat = "sport"   # "Sport & mode"
            if cat == "tech" and cat0 != "tech":
                cat = cat0
            out.append(dict(shop=shop, network=network, program_id=pid, slug="dc-" + slugify(f"{shop} {name}")[:80], name=name[:120], brand=brand,
                            price=round(price, 2), was=round(was, 2), off=int(round(pct)), save=save, cat=cat,
                            image_url=img, link=i["link"], score=pct * math.sqrt(min(save, 400))))
            n += 1
        print(f"daisycon: {shop} ({network} {pid}): {len(items)} products, {n} real deals")
    return out


def main():
    cands = candidates()
    by_shop = {}
    for d in sorted(cands, key=lambda d: -d["score"]):
        by_shop.setdefault(d["shop"], []).append(d)
    site = [d for shop in by_shop.values() for d in shop[:PER_SHOP_SITE]]
    with cf.ThreadPoolExecutor(12) as ex:
        for d, f in zip(site, ex.map(lambda d: fetch_image(d["slug"], d["image_url"]), site)):
            d["image"] = f
    site = [d for d in site if d["image"]]
    # Stories: one shop per Story, 6 deals; best shops first, shops take turns so the day is varied.
    # 2026-11-30: with few Daisycon shops the fresh deals ran out after 3 days (0 Stories on 29-30 Nov), so:
    # first deals not shown in the last REPEAT_AFTER_DAYS days; if that gives fewer than DC_STORIES Stories,
    # top up with deals shown longest ago (at least MIN_GAP_DAYS ago).
    hist = json.loads(HIST.read_text()) if HIST.exists() else {}
    today = dt.date.fromisoformat(TODAY)
    cutoff = (today - dt.timedelta(days=REPEAT_AFTER_DAYS)).isoformat()
    gap = (today - dt.timedelta(days=MIN_GAP_DAYS)).isoformat()
    shown = lambda d: hist.get(d["slug"]) if hist.get(d["slug"]) != TODAY else None
    shops = [(shop, [d for d in ds if d.get("image")]) for shop, ds in
             sorted(by_shop.items(), key=lambda kv: -sum(d["score"] for d in kv[1][:PER_STORY])) if shop not in NO_STORY]

    def plan(ok, order_key):
        queues = []
        for shop, ds in shops:
            f = sorted([d for d in ds if ok(d)], key=order_key)
            chunks = [c for c in (f[i:i + PER_STORY] for i in range(0, len(f), PER_STORY)) if len(c) >= 3]
            if chunks:
                queues.append(chunks)
        out = []
        while queues and len(out) < DC_STORIES:
            for q in list(queues):
                if q and len(out) < DC_STORIES:
                    out.append(q.pop(0))
            queues = [q for q in queues if q]
        return out

    groups = plan(lambda d: not shown(d) or shown(d) < cutoff, lambda d: -d["score"])
    if len(groups) < DC_STORIES:
        used = {d["slug"] for g in groups for d in g}
        extra = plan(lambda d: d["slug"] not in used and shown(d) and cutoff <= shown(d) <= gap,
                     lambda d: (shown(d), -d["score"]))   # longest ago first
        extra = extra[:DC_STORIES - len(groups)]
        groups += extra
        print(f"daisycon: topped up with {len(extra)} Stories of deals shown at least {MIN_GAP_DAYS} days ago")
    groups = groups[:max(DC_STORIES, len(groups))][:DC_STORIES_MAX]
    order = [d for g in groups for d in g]
    rest = [d for d in site if d not in order]
    deals = []
    for n, d in enumerate(order + rest, 1):
        story = next((k for k, g in enumerate(groups, 1) if d in g), None)
        d.update(id=n, story=story, country="nl", store="daisycon",
                 story_link=with_ref(d["link"], f"ig-dc{story}", d["network"]) if story else None)
        d.pop("score", None); d.pop("save", None)
        deals.append(d)
    for d in order:
        hist[d["slug"]] = TODAY
    HIST.write_text(json.dumps(hist, indent=0, sort_keys=True))
    (ROOT / "data" / "daisycon.json").write_text(json.dumps(
        {"date": TODAY, "story_count": len(groups), "deals": deals}, indent=1, ensure_ascii=False))
    print(f"daisycon: {len(deals)} deals on the site from {len(by_shop)} shops; {len(groups)} Stories: "
          + ", ".join(f"{g[0]['shop']} ({len(g)})" for g in groups))


if __name__ == "__main__":
    main()
