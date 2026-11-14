"""Daily Nookaro run: feed -> price history -> deals -> site -> Story images.

Env:
  AWIN_FEED_URL   Awin Create-a-Feed download URL for the Coolblue feeds (secret)
Output:
  data/deals.json, data/history/coolblue.csv.gz, dist/ (site), dist/stories/<date>/ (JPEG Stories + manifest)
"""
import datetime as dt, gzip, io, json, os, pathlib, shutil, subprocess, sys, urllib.request
import pandas as pd
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
TODAY = dt.datetime.now(ZoneInfo("Europe/Amsterdam")).date().isoformat()
STORIES_PER_DAY = int(os.environ.get("STORIES_PER_DAY") or 0) or None   # None = no limit (every full group of 6)
SITE_ONLY = os.environ.get("SITE_ONLY") == "1"   # rebuild site/Stories from data/deals.json, keep deal numbers
PER_STORY = 6
KEEP_DAYS = 120


def sh(*cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def download_feed():
    url = os.environ["AWIN_FEED_URL"]
    out = ROOT / "data" / "coolblue" / f"{TODAY}.csv.gz"
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "nookaro-daily/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        raw = r.read()
    df = pd.read_csv(io.BytesIO(raw), compression="gzip", low_memory=False)
    if len(df) < 500 or "search_price" not in df.columns:
        sys.exit(f"Feed looks wrong ({len(df)} rows); stopping without publishing.")
    out.write_bytes(raw)
    print(f"feed: {len(df)} rows")
    return out, df


def update_history(df):
    """Compact daily price history: one row per product, condition and day."""
    hist = ROOT / "data" / "history" / "coolblue.csv.gz"
    hist.parent.mkdir(parents=True, exist_ok=True)
    today = df[["merchant_product_id", "condition", "search_price", "base_price", "data_feed_id"]].copy()
    today.insert(0, "date", TODAY)
    if hist.exists():
        old = pd.read_csv(hist)
        old = old[(old.date != TODAY) & (pd.to_datetime(old.date) >= pd.Timestamp(TODAY) - pd.Timedelta(days=KEEP_DAYS))]
        today = pd.concat([old, today], ignore_index=True)
    today.to_csv(hist, index=False, compression="gzip")
    print(f"history: {today.date.nunique()} days, {len(today)} rows")


def render_stories():
    sys.path.insert(0, str(ROOT / "stories"))
    import render_story
    deals = json.loads((ROOT / "stories" / f"deals-{TODAY}.json").read_text())
    deals = deals[:json.loads((ROOT / "data" / "deals.json").read_text()).get("story_count", 10**6) * PER_STORY]
    for i, d in enumerate(deals, 1):
        d["deal_no"] = i
    groups = [deals[i:i + PER_STORY] for i in range(0, len(deals), PER_STORY)]
    groups = [g for g in groups if len(g) == PER_STORY][:STORIES_PER_DAY]
    out = ROOT / "dist" / "stories" / TODAY
    files = render_story.render_grids(groups, out, note="Tweedekans · onbeschadigd of als nieuw · korting t.o.v. nieuwprijs")
    manifest = [{"no": k, "file": f.name, "link": f"https://nookaro.com/nl/s/{k}/",
                 "name": f"deals {g[0]['deal_no']}-{g[-1]['deal_no']}", "deals": [d["name"] for d in g]}
                for k, (g, f) in enumerate(zip(groups, files), 1)]
    (out / "stories.json").write_text(json.dumps({"date": TODAY, "stories": manifest}, indent=1, ensure_ascii=False))
    write_kit(manifest)
    print(f"stories: {len(files)} -> {out}")


def render_reel():
    out = ROOT / "dist" / "reels" / TODAY
    sh(sys.executable, "social/make_daily_reel.py", "data/deals.json", str(out.relative_to(ROOT)))


def write_kit(manifest):
    """Private helper page: today's Story images with the link and sticker text to paste in Meta Business Suite."""
    rows = ""
    for m in manifest:
        a, b = m["name"].replace("deals ", "").split("-")
        rows += (f'<section><img src="/stories/{TODAY}/{m["file"]}" alt="Story {m["no"]}"><div><h2>Story {m["no"]}</h2>'
                 f'<a class="b" href="/stories/{TODAY}/{m["file"]}" download="nookaro-{TODAY}-story-{m["no"]}.jpg">Görseli indir</a>'
                 f'<label>Link</label><div class="c"><code>{m["link"]}</code><button data-c="{m["link"]}">Kopyala</button></div>'
                 f'<label>Sticker yazısı</label><div class="c"><code>Bekijk deals {a}-{b}</code><button data-c="Bekijk deals {a}-{b}">Kopyala</button></div></div></section>')
    html = f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>Nookaro Story kit</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;margin:0;padding:20px 16px 60px;background:#f5f7fb;color:#131925}}main{{max-width:760px;margin:0 auto}}
h1{{font-size:24px;margin:0 0 4px}}p{{margin:0 0 18px;color:#5b6475}}section{{display:flex;gap:18px;background:#fff;border:1px solid #e4e8f0;border-radius:14px;padding:16px;margin-bottom:14px;flex-wrap:wrap}}
img{{width:150px;border-radius:10px;flex:none}}section>div{{flex:1;min-width:240px}}h2{{margin:0 0 10px;font-size:18px}}label{{display:block;font-weight:700;font-size:12px;color:#5b6475;margin-top:12px;text-transform:uppercase;letter-spacing:.04em}}
.c{{display:flex;gap:8px;align-items:center;flex-wrap:wrap}}code{{background:#eff2f8;padding:6px 10px;border-radius:8px;word-break:break-all}}
button,.b{{font:700 13px system-ui;border:0;border-radius:999px;padding:8px 14px;background:#131925;color:#fff;cursor:pointer;text-decoration:none;display:inline-block}}.b{{background:#ff5543}}
ol{{margin:0 0 18px;padding-left:20px}}</style></head><body><main>
<h1>Story kit · {TODAY}</h1><p>Bugünün {len(manifest)} Story'si. Sıra önemli: en güçlü deal'ler ilk Story'lerde. İstediğin kadarını paylaş, en baştan başla. Link sticker'lı paylaşmak için:</p>
<ol><li>Görseli indir.</li><li>business.facebook.com → Create story → görseli yükle.</li><li>Edit → More stickers → Link: linki ve sticker yazısını yapıştır, sticker'ı alttaki beyaz adres kutusunun üstüne sürükle.</li><li>Apply → Share.</li></ol>
{rows}</main><script>document.querySelectorAll("button[data-c]").forEach(b=>b.addEventListener("click",()=>{{const t=b.dataset.c;
(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>{{b.textContent="Kopyalandı ✓";setTimeout(()=>b.textContent="Kopyala",1500)}},()=>{{const r=document.createRange();r.selectNodeContents(b.previousElementSibling);const s=getSelection();s.removeAllRanges();s.addRange(r)}})}}))</script></body></html>"""
    (ROOT / "dist" / "stories" / "index.html").write_text(html, encoding="utf-8")


def main():
    global TODAY
    if SITE_ONLY:
        TODAY = json.loads((ROOT / "data" / "deals.json").read_text())["date"]
        sh(sys.executable, "pick_deals.py", "--from-json")
        sh(sys.executable, "build.py", "prod")
        render_stories()
        render_reel()
        return
    feed, df = download_feed()
    update_history(df)
    sh(sys.executable, "pick_deals.py", str(feed.relative_to(ROOT)))
    sh(sys.executable, "build.py", "prod")
    render_stories()
    render_reel()
    # raw feeds are large; keep only today's locally (history keeps the prices)
    for f in (ROOT / "data" / "coolblue").glob("*.csv.gz"):
        if f.name != feed.name:
            f.unlink()


if __name__ == "__main__":
    main()
