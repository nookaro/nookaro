"""Daily Nookaro run: feed -> price history -> deals -> site -> Story images.

Env:
  AWIN_FEED_URL   Awin Create-a-Feed download URL for the Coolblue feeds (secret)
Output:
  data/deals.json, data/history/coolblue.csv.gz, dist/ (site), dist/stories/<date>/ (JPEG Stories + manifest)
"""
import datetime as dt, gzip, io, json, os, pathlib, shutil, subprocess, sys, urllib.request
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=1))).date().isoformat()  # Amsterdam winter time is fine for a date
STORIES_PER_DAY = int(os.environ.get("STORIES_PER_DAY", "6"))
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
    deals = json.loads((ROOT / "stories" / f"deals-{TODAY}.json").read_text())[:STORIES_PER_DAY]
    for i, d in enumerate(deals, 1):
        d["deal_no"] = i
        d["slug"] = f"{i:02d}"
    out = ROOT / "dist" / "stories" / TODAY
    files = render_story.render(deals, out, final=True, fmt="jpeg")
    manifest = [{"no": d["deal_no"], "file": f.name, "name": d["name"], "price": d["price"], "was": d["old_price"],
                 "link": d["link"]} for d, f in zip(deals, files)]
    (out / "stories.json").write_text(json.dumps({"date": TODAY, "stories": manifest}, indent=1, ensure_ascii=False))
    print(f"stories: {len(files)} -> {out}")


def main():
    feed, df = download_feed()
    update_history(df)
    sh(sys.executable, "pick_deals.py", str(feed.relative_to(ROOT)))
    sh(sys.executable, "build.py", "prod")
    render_stories()
    # raw feeds are large; keep only today's locally (history keeps the prices)
    for f in (ROOT / "data" / "coolblue").glob("*.csv.gz"):
        if f.name != feed.name:
            f.unlink()


if __name__ == "__main__":
    main()
