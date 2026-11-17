"""Read-only check of an Awin feed URL (env FEED_URL): which feeds and columns are filled. Prints no URL or key."""
import io, os, urllib.request
import pandas as pd

raw = urllib.request.urlopen(os.environ["FEED_URL"], timeout=300).read()
df = pd.read_csv(io.BytesIO(raw), compression="gzip", low_memory=False)
print(f"rows: {len(df)}  columns: {len(df.columns)}")
print("columns:", ", ".join(df.columns))
names = {95830: "Coolblue NL Aanbiedingen", 95895: "Coolblue NL Tweedekans", 95932: "Coolblue NL 3 dagaanbiedingen",
         95941: "Coolblue BE Aanbiedingen", 95840: "Coolblue BE Dagaanbieding", 117570: "Coolblue BE Tweedekans",
         98302: "Tuinmeubelshop NL"}
watch = ["brand_name", "condition", "in_stock", "base_price", "product_price_old", "rrp_price", "saving", "savings_percent",
         "promotional_text", "valid_to", "large_image"] + [f"custom_{i}" for i in range(1, 10)]
for fid, g in df.groupby("data_feed_id"):
    print(f"\n== {fid} {names.get(int(fid), '?')}: {len(g)} products")
    for c in watch:
        if c in g.columns:
            n = g[c].notna().sum()
            if n:
                ex = "; ".join(str(v)[:40] for v in g[c].dropna().head(2))
                print(f"   {c:18} {n:6}  e.g. {ex}")
    if "search_price" in g and "product_price_old" in g:
        old = pd.to_numeric(g["product_price_old"], errors="coerce"); new = pd.to_numeric(g["search_price"], errors="coerce")
        print(f"   with old price > price: {int((old > new).sum())}")
