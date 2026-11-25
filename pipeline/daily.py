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
STORY_SECONDS = int(os.environ.get("STORY_SECONDS", "12"))
TRACK = ROOT / "social" / "audio" / "track.mp3"   # same licensed track as the Reel   # photo Stories show only ~5 s; video Stories stay this long
SITE_ONLY = os.environ.get("SITE_ONLY") == "1"
PRUNE = os.environ.get("PRUNE") == "1"   # intra-day check: remove ended deals, keep numbers   # rebuild site/Stories from data/deals.json, keep deal numbers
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
    df = df[df.data_feed_id.isin([95895, 95830, 95932, 95941, 95840])].copy()   # Coolblue NL + BE feeds with an old price
    an = df.data_feed_id == 95830
    df.loc[an, "base_price"] = pd.to_numeric(df.loc[an, "custom_5"], errors="coerce")   # NL Aanbiedingen: old price is custom_5
    today = df[["merchant_product_id", "condition", "search_price", "base_price", "data_feed_id"]].copy()
    today.insert(0, "date", TODAY)
    if hist.exists():
        old = pd.read_csv(hist)
        old = old[(old.date != TODAY) & (pd.to_datetime(old.date) >= pd.Timestamp(TODAY) - pd.Timedelta(days=KEEP_DAYS))]
        today = pd.concat([old, today], ignore_index=True)
    today.to_csv(hist, index=False, compression="gzip")
    print(f"history: {today.date.nunique()} days, {len(today)} rows")


def story_video(f):
    """Still image -> 12 s video with a slow zoom and the Reel track, so the Story stays on screen longer."""
    sh("ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", str(STORY_SECONDS), "-i", str(f),
       *(["-i", str(TRACK)] if TRACK.exists() else ["-f", "lavfi", "-t", str(STORY_SECONDS), "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]),
       "-af", f"atrim=0:{STORY_SECONDS},afade=t=in:d=0.4,afade=t=out:st={STORY_SECONDS - 1.2}:d=1.2,aresample=48000",
       "-vf", f"scale=1188:2112,zoompan=z='min(1+on/{STORY_SECONDS * 30}*0.05,1.05)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,format=yuv420p",
       "-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-crf", "23", "-g", "60",
       "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-shortest", "-movflags", "+faststart", str(f.with_suffix(".mp4")))


def render_amazon_stories():
    """Amazon deals picked by hand (data/amazon.json): text cards, no photos or prices (Amazon API rules)."""
    src = ROOT / "data" / "amazon.json"
    if not src.exists():
        return
    sys.path.insert(0, str(ROOT / "stories"))
    import render_story
    amz = json.loads(src.read_text())
    items = [it for it in amz["items"] if it.get("story", True)]   # repeats stay site-only
    groups = [items[i:i + PER_STORY] for i in range(0, len(items), PER_STORY)]
    out = ROOT / "dist" / "stories" / TODAY
    files = render_story.render_amazon(groups, out, title=amz.get("title") or "Nu in de aanbieding")
    for f in files:
        story_video(f)
    manifest = [{"no": k, "file": f.name, "video": f.with_suffix(".mp4").name, "link": f"https://nookaro.com/nl/a/{k}/",
                 "name": f"amazon A{g[0]['no']}-A{g[-1]['no']}"} for k, (g, f) in enumerate(zip(groups, files), 1)]
    (out / "amazon.json").write_text(json.dumps({"date": TODAY, "stories": manifest}, indent=1, ensure_ascii=False))
    print(f"amazon stories: {len(files)}")


def fetch_dc_images():
    """Daisycon photos are not in git: fetch them before every site build so the shop deals stay on the site."""
    src = ROOT / "data" / "daisycon.json"
    if not src.exists():
        return
    sys.path.insert(0, str(ROOT))
    import concurrent.futures as cf
    from pipeline.daisycon import fetch_image
    deals = [d for d in json.loads(src.read_text())["deals"] if d.get("image")]
    with cf.ThreadPoolExecutor(12) as ex:
        ok = sum(1 for r in ex.map(lambda d: fetch_image(d["slug"], d["image_url"]), deals) if r)
    print(f"daisycon images: {ok}/{len(deals)}")


def render_daisycon_stories():
    """Daisycon shop Stories (data/daisycon.json, one shop per Story): rendered on every run so each deploy keeps
    them online; published by workflow daisycon.yml between 13:00 and 14:00 Dutch time."""
    src = ROOT / "data" / "daisycon.json"
    if not src.exists():
        return
    data = json.loads(src.read_text())
    if data.get("date") != TODAY or not data.get("story_count"):
        return
    sys.path.insert(0, str(ROOT / "stories"))
    sys.path.insert(0, str(ROOT))
    import render_story
    from pipeline.daisycon import fetch_image
    groups = {}
    for d in data["deals"]:
        if d.get("story"):
            if not d.get("image") or not (ROOT / "data" / "img" / d["image"]).exists():
                d["image"] = fetch_image(d["slug"], d["image_url"])
            if d.get("image"):
                groups.setdefault(d["story"], []).append(dict(d, deal_no=f'D{d["id"]}', old_price=d["was"], kind="new", store="daisycon",
                                                              store_label=d["shop"], image=str(ROOT / "data" / "img" / d["image"])))
    nums = sorted(groups)
    gs = [groups[k] for k in nums]
    out = ROOT / "dist" / "stories" / TODAY
    files = render_story.render_grids(gs, out, nums=nums, prefix="dc", path="d",
                                      notes=[f"Korting t.o.v. de van-prijs bij {g[0]['store_label']}" for g in gs])
    for f in files:
        story_video(f)
    manifest = [{"no": k, "file": f.name, "video": f.with_suffix(".mp4").name, "link": f"https://nookaro.com/nl/d/{n}/",
                 "name": f"{g[0]['store_label']} deals {g[0]['id']}-{g[-1]['id']}"} for k, (n, g, f) in enumerate(zip(nums, gs, files), 1)]
    (out / "daisycon.json").write_text(json.dumps({"date": TODAY, "stories": manifest}, indent=1, ensure_ascii=False))
    print(f"daisycon stories: {len(files)}")


def render_stories():
    sys.path.insert(0, str(ROOT / "stories"))
    import render_story
    deals = json.loads((ROOT / "stories" / f"deals-{TODAY}.json").read_text())
    n = json.loads((ROOT / "data" / "deals.json").read_text()).get("story_count", 10**6)
    # Story k = deal numbers 6k-5..6k; a deal that ended during the day drops out, the others keep their place
    by_story = {}
    for i, d in enumerate(deals, 1):
        d["deal_no"] = d.get("id", i)
        k = (d["deal_no"] - 1) // PER_STORY + 1
        if k <= n:
            by_story.setdefault(k, []).append(d)
    nums = [k for k in sorted(by_story) if by_story[k]][:STORIES_PER_DAY]
    groups = [by_story[k] for k in nums]
    out = ROOT / "dist" / "stories" / TODAY
    files = render_story.render_grids(groups, out, nums=nums)
    for f in files:
        story_video(f)
    manifest = [{"no": k, "file": f.name, "video": f.with_suffix(".mp4").name, "country": g[0].get("country", "nl"),
                 "link": f"https://nookaro.com/{g[0].get('country', 'nl')}/s/{n}/",
                 "name": f"{g[0].get('country', 'nl').upper()} deals {g[0]['deal_no']}-{g[-1]['deal_no']}", "deals": [d["name"] for d in g]}
                for k, (n, g, f) in enumerate(zip(nums, groups, files), 1)]
    (out / "stories.json").write_text(json.dumps({"date": TODAY, "stories": manifest}, indent=1, ensure_ascii=False))
    write_kit(manifest)
    print(f"stories: {len(files)} -> {out}")


def render_share_story():
    """Daily 'share Nookaro' Story (bilingual), published after the deal Stories."""
    sys.path.insert(0, str(ROOT / "social"))
    import make_share_story
    make_share_story.main(ROOT / "dist" / "stories" / TODAY, only="nl-en")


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
                 f'<a class="b" href="/stories/{TODAY}/{m["video"]}" download="nookaro-{TODAY}-story-{m["no"]}.mp4">Video indir (12 sn)</a>'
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
<ol><li>Videoyu indir (12 saniye ekranda kalır; görsel sadece ~5 saniye).</li><li>business.facebook.com → Create story → görseli yükle.</li><li>Edit → More stickers → Link: linki ve sticker yazısını yapıştır, sticker'ı alttaki beyaz adres kutusunun üstüne sürükle.</li><li>Apply → Share.</li></ol>
{rows}</main><script>document.querySelectorAll("button[data-c]").forEach(b=>b.addEventListener("click",()=>{{const t=b.dataset.c;
(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>{{b.textContent="Kopyalandı ✓";setTimeout(()=>b.textContent="Kopyala",1500)}},()=>{{const r=document.createRange();r.selectNodeContents(b.previousElementSibling);const s=getSelection();s.removeAllRanges();s.addRange(r)}})}}))</script></body></html>"""
    (ROOT / "dist" / "stories" / "index.html").write_text(html, encoding="utf-8")


def main():
    global TODAY
    if PRUNE:
        feed, _ = download_feed()
        TODAY = json.loads((ROOT / "data" / "deals.json").read_text())["date"]
        sh(sys.executable, "pick_deals.py", str(feed.relative_to(ROOT)), "--prune")
        fetch_dc_images()
        sh(sys.executable, "build.py", "prod")
        render_stories()
        render_amazon_stories()
        render_daisycon_stories()
        render_share_story()
        render_reel()
        return
    if SITE_ONLY:
        TODAY = json.loads((ROOT / "data" / "deals.json").read_text())["date"]
        sh(sys.executable, "pick_deals.py", "--from-json")
        fetch_dc_images()
        sh(sys.executable, "build.py", "prod")
        render_stories()
        render_amazon_stories()
        render_daisycon_stories()
        render_share_story()
        render_reel()
        return
    feed, df = download_feed()
    update_history(df)
    sh(sys.executable, "pick_deals.py", str(feed.relative_to(ROOT)))
    fetch_dc_images()
    sh(sys.executable, "build.py", "prod")
    render_stories()
    render_amazon_stories()
    render_daisycon_stories()
    render_share_story()
    render_reel()
    # raw feeds are large; keep only today's locally (history keeps the prices)
    for f in (ROOT / "data" / "coolblue").glob("*.csv.gz"):
        if f.name != feed.name:
            f.unlink()


if __name__ == "__main__":
    main()
