"""One-off: print the structure of our TradeTracker feeds (run on GitHub; Claude's workspace can't reach pf.tradetracker.net)."""
import json, urllib.request, collections
FEEDS = {"expert-dag": 894529, "expert-folder": 254842, "expert-alg": 254727, "hema-aanb": 1096447,
         "1dag-dag": None, "1dag-alg": None}
URL = "https://pf.tradetracker.net/?aid=520179&encoding=utf-8&type=json&fid={}&filter_html=1&filter_stock=1&categoryType=2&additionalType=2"
for name, fid in FEEDS.items():
    if not fid:
        continue
    try:
        with urllib.request.urlopen(urllib.request.Request(URL.format(fid), headers={"User-Agent": "nookaro/1.0"}), timeout=300) as r:
            raw = r.read()
        data = json.loads(raw)
    except Exception as e:
        print(name, "ERROR", e); continue
    items = data if isinstance(data, list) else data.get("products") or data.get("items") or data
    print(f"\n=== {name} fid={fid} bytes={len(raw)} top={type(data).__name__} keys={list(data)[:10] if isinstance(data, dict) else ''} n={len(items) if hasattr(items,'__len__') else '?'}")
    if isinstance(items, list) and items:
        print(json.dumps(items[0], ensure_ascii=False)[:2500])
        keys = collections.Counter(k for it in items[:500] for k in (it.get("properties") or {}))
        print("properties keys:", keys.most_common(40))
        if len(items) > 1:
            print(json.dumps(items[len(items)//2], ensure_ascii=False)[:1500])
