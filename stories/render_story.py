"""Render 1080x1920 Nookaro Instagram Story images from deal data.

Usage: python3 render_story.py deals.json out_dir
Each deal: {store, name, brand, price, old_price, old_label, badge, image (optional local path), slug}
Store styles: coolblue, amazon, bol, other.
"""
import json, sys, base64, pathlib, html
from playwright.sync_api import sync_playwright

ICON = '<svg viewBox="0 0 100 100"><rect width="100" height="100" rx="22" fill="#FF5543"/><path d="M40 0h20v40h15.5a2.2 2.2 0 0 1 1.7 3.6L51.7 73.4a2.2 2.2 0 0 1-3.4 0L22.8 43.6a2.2 2.2 0 0 1 1.7-3.6H40z" fill="#fff"/></svg>'

STORES = {
    "coolblue": {"label": "Coolblue", "bg1": "#0a6fd1", "bg2": "#06327a", "chip": "#ffffff", "chipInk": "#0a5fb4", "accent": "#ff6a00"},
    "amazon":   {"label": "Amazon.nl", "bg1": "#232f3e", "bg2": "#0f141b", "chip": "#ff9900", "chipInk": "#131921", "accent": "#ff9900"},
    "bol":      {"label": "bol", "bg1": "#1d2bd6", "bg2": "#0b0f7a", "chip": "#ffffff", "chipInk": "#0000a4", "accent": "#ffd600"},
    "daisycon": {"label": "Deal", "bg1": "#12a37a", "bg2": "#06513c", "chip": "#ffffff", "chipInk": "#0b6e52", "accent": "#ff6a00"},   # Daisycon shops; chip = shop name
    "other":    {"label": "Deal", "bg1": "#ff5543", "bg2": "#b8261a", "chip": "#ffffff", "chipInk": "#c2301f", "accent": "#131925", "pct": "#131925"},
}

def euro(v):
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s[:-3] + ",-" if s.endswith(",00") else s

FONT_DIR = pathlib.Path(__file__).parent / "fonts"
def _fonts():
    out = ""
    for w, n in [(600, "SemiBold"), (700, "Bold"), (800, "ExtraBold"), (900, "Black")]:
        f = FONT_DIR / f"InterDisplay-{n}.otf"
        if f.exists():
            out += f"@font-face{{font-family:'Nk';src:url(data:font/otf;base64,{base64.b64encode(f.read_bytes()).decode()});font-weight:{w}}}"
    return out
FONTS = _fonts()

CSS = """
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;font-family:'Nk','Inter Display','Inter',sans-serif;color:#131925;overflow:hidden;
 background:radial-gradient(1200px 900px at 85% 8%, rgba(255,255,255,.16), transparent 60%),linear-gradient(165deg,var(--bg1),var(--bg2));position:relative}
.dots{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.09) 2.5px,transparent 3px);background-size:44px 44px;mask-image:linear-gradient(180deg,#000 0%,transparent 45%,transparent 80%,#000 100%)}
.top{position:absolute;top:210px;left:80px;right:80px;display:flex;align-items:center;justify-content:space-between}
.logo{display:flex;align-items:center;gap:18px;color:#fff;font-weight:800;font-size:54px;letter-spacing:-1px}
.logo svg{width:72px;height:72px;filter:drop-shadow(0 6px 14px rgba(0,0,0,.25))}
.chip{background:var(--chip);color:var(--chipInk);font-weight:800;font-size:36px;padding:14px 30px;border-radius:999px;letter-spacing:.5px}
.card{position:absolute;top:340px;left:70px;right:70px;height:1130px;background:#fff;border-radius:48px;box-shadow:0 40px 80px rgba(0,0,0,.28);overflow:hidden}
.img{height:640px;background:#f4f6f9;display:flex;align-items:center;justify-content:center;position:relative}
.img.photo{background:#fff}
.img img{max-width:82%;max-height:86%;object-fit:contain}
.ph{color:#a3acba;font-size:34px;font-weight:600;letter-spacing:2px;text-transform:uppercase;text-align:center;line-height:1.4}
.ph b{display:block;font-size:110px;line-height:1;margin-bottom:12px;color:#d5dbe3}
.pct{position:absolute;top:34px;right:34px;width:220px;height:220px;border-radius:50%;background:var(--pctbg,#ff5543);color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;transform:rotate(-8deg);box-shadow:0 14px 30px rgba(255,85,67,.4)}
.pct span{font-size:26px;font-weight:700;letter-spacing:1px}
.pct strong{font-size:66px;font-weight:900;line-height:1;letter-spacing:-2px;margin-top:4px}
.badge{position:absolute;left:34px;top:34px;background:#131925;color:#fff;font-size:28px;font-weight:800;letter-spacing:1.5px;padding:12px 22px;border-radius:14px;text-transform:uppercase}
.info{padding:44px 56px 0}
.brand{font-size:32px;font-weight:700;color:#6b7484;text-transform:uppercase;letter-spacing:3px}
.name{font-size:58px;font-weight:800;line-height:1.08;letter-spacing:-1.2px;margin-top:10px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.prices{display:flex;align-items:flex-end;gap:28px;margin-top:34px}
.now{font-size:150px;font-weight:900;letter-spacing:-6px;line-height:.85;color:#131925}
.now small{font-size:80px;letter-spacing:-2px;margin-right:6px}
.was{padding-bottom:12px}
.was .lab{font-size:28px;color:#6b7484;font-weight:600}
.was .old{font-size:52px;font-weight:700;color:#8a93a3;text-decoration:line-through;text-decoration-thickness:5px;text-decoration-color:#ff5543}
.save{display:inline-block;margin-top:28px;background:#e8f6ee;color:#1a7f45;font-weight:800;font-size:34px;padding:12px 24px;border-radius:14px}
.cta{position:absolute;top:1490px;left:0;right:0;text-align:center;color:#fff;font-size:44px;font-weight:800;letter-spacing:-.5px}
.cta .arrow{display:block;font-size:56px;line-height:1;margin-bottom:6px;color:var(--accent)}
.slot{position:absolute;top:1615px;left:50%;transform:translateX(-50%);width:520px;height:110px;border:4px dashed rgba(255,255,255,.45);border-radius:28px;color:rgba(255,255,255,.7);font-size:28px;font-weight:700;display:flex;align-items:center;justify-content:center;letter-spacing:1px}
.slot.final{border-color:transparent;color:transparent}
.bio{position:absolute;top:1505px;left:0;right:0;text-align:center;color:#fff}
.bio .no{display:inline-block;background:#fff;color:var(--bg2);font-size:46px;font-weight:900;padding:10px 30px;border-radius:18px;letter-spacing:-.5px}
.bio .t{font-size:46px;font-weight:800;margin-top:22px;letter-spacing:-.5px}
.bio .u{font-size:34px;font-weight:700;opacity:.85;margin-top:6px}
.adv{position:absolute;top:1760px;left:0;right:0;text-align:center}
.adv span{background:rgba(0,0,0,.42);color:#fff;font-size:28px;font-weight:700;padding:10px 22px;border-radius:999px;letter-spacing:.5px}
"""

def page(d, final=False):
    s = STORES[d.get("store", "other")]
    pct = round((1 - d["price"] / d["old_price"]) * 100) if d.get("old_price") else None
    img = ""
    if d.get("image") and pathlib.Path(d["image"]).exists():
        b = base64.b64encode(pathlib.Path(d["image"]).read_bytes()).decode()
        img = f'<img src="data:image/{pathlib.Path(d["image"]).suffix[1:]};base64,{b}">'
    else:
        img = '<div class="ph"><b>&#9634;</b>productfoto</div>'
    whole, _, cents = euro(d["price"]).partition(",")
    badge = f'<div class="badge">{html.escape(d["badge"])}</div>' if d.get("badge") else ""
    pcthtml = f'<div class="pct"><span>KORTING</span><strong>-{pct}%</strong></div>' if pct else ""
    was = ""
    if d.get("old_price"):
        was = f'<div class="was"><div class="lab">{html.escape(d.get("old_label","Was"))}</div><div class="old">€{euro(d["old_price"])}</div></div>'
    save = f'<div class="save">Je bespaart €{euro(d["old_price"]-d["price"])}</div>' if d.get("old_price") else ""
    if d.get("deal_no"):
        cta = (f'<div class="bio"><span class="no">DEAL {d["deal_no"]}</span><div class="t">Link in bio &#8593;</div>'
               f'<div class="u">nookaro.com/nl &middot; deal {d["deal_no"]}</div></div>')
    else:
        cta = (f'<div class="cta"><span class="arrow">&#8595;</span>Tik op de link</div>'
               f'<div class="slot{" final" if final else ""}">LINK-STICKER HIER</div>')
    return f"""<html><head><meta charset="utf-8"><style>{FONTS}:root{{--bg1:{s['bg1']};--bg2:{s['bg2']};--chip:{s['chip']};--chipInk:{s['chipInk']};--accent:{s['accent']};--pctbg:{s.get('pct','#ff5543')}}}{CSS}</style></head>
<body><div class="dots"></div>
<div class="top"><div class="logo">{ICON}Nookaro</div><div class="chip">{s['label']}</div></div>
<div class="card"><div class="img{' photo' if '<img' in img else ''}">{img}{badge}{pcthtml}</div>
<div class="info"><div class="brand">{html.escape(d.get('brand',''))}</div><div class="name">{html.escape(d['name'])}</div>
<div class="prices"><div class="now"><small>€</small>{whole}{(',' + cents) if cents and cents!='-' else ',-'}</div>{was}</div>{save}</div></div>
{cta}
<div class="adv"><span>#adv · affiliate link · nookaro.com</span></div>
</body></html>"""

FLAG = {  # drawn as SVG: emoji flags don't render in headless Chromium
    "nl": '<svg viewBox="0 0 9 6"><rect width="9" height="6" fill="#21468B"/><rect width="9" height="4" fill="#fff"/><rect width="9" height="2" fill="#AE1C28"/></svg>',
    "be": '<svg viewBox="0 0 9 6"><rect width="3" height="6" fill="#000"/><rect x="3" width="3" height="6" fill="#FDDA24"/><rect x="6" width="3" height="6" fill="#EF3340"/></svg>',
}
COUNTRY = {"nl": "Nederland", "be": "België"}
TAG = {"tk": "2e kans", "dag": "Dagdeal"}

GRID_CSS = """
.gh .fl{display:inline-block;width:72px;height:48px;margin-right:18px;vertical-align:-2px;border-radius:9px;overflow:hidden;box-shadow:0 0 0 3px #fff,0 8px 18px rgba(0,0,0,.25)}
.gh .fl svg{display:block;width:100%;height:100%}
.gc .tg{position:absolute;left:96px;top:24px;background:#131925;color:#fff;font-size:22px;font-weight:800;padding:6px 14px;border-radius:999px}
.gc .tg.dag{background:#ff6a00}
.gh{position:absolute;top:330px;left:0;right:0;text-align:center;color:#fff}
.gh b{font-size:60px;font-weight:900;letter-spacing:-1.5px}
.gh span{display:inline-block;margin-left:18px;font-size:30px;font-weight:800;background:rgba(255,255,255,.18);padding:8px 20px;border-radius:999px;vertical-align:8px}
.grid{position:absolute;top:440px;left:60px;right:60px;display:grid;grid-template-columns:1fr 1fr;gap:22px}
.gc{background:#fff;border-radius:32px;height:338px;position:relative;overflow:hidden;box-shadow:0 18px 40px rgba(0,0,0,.25);display:flex;flex-direction:column}
.gc .ph{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;padding:14px 60px 0}
.gc .ph img{max-width:100%;max-height:100%;object-fit:contain}
.gc .no{position:absolute;left:14px;top:14px;min-width:64px;height:64px;padding:0 10px;border-radius:999px;background:#131925;color:#fff;font-size:36px;font-weight:900;display:flex;align-items:center;justify-content:center}
.gc .pc{position:absolute;right:12px;top:14px;background:var(--pctbg,#ff5543);color:#fff;font-size:32px;font-weight:900;padding:8px 14px;border-radius:14px;transform:rotate(4deg)}
.gc .tx{padding:8px 20px 16px}
.gc .nm{font-size:27px;font-weight:800;line-height:1.12;letter-spacing:-.4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.gc .pr{display:flex;align-items:baseline;gap:12px;margin-top:4px}
.gc .pr b{font-size:46px;font-weight:900;letter-spacing:-1.5px}
.gc .pr s{font-size:26px;font-weight:700;color:#8a93a3;text-decoration-color:#ff5543;text-decoration-thickness:3px}
.gnote{position:absolute;top:1535px;left:0;right:0;text-align:center;color:#fff;font-size:26px;font-weight:700;opacity:.85}
.gcta{position:absolute;top:1585px;left:0;right:0;text-align:center;color:#fff;font-size:42px;font-weight:900}
.gcta i{font-style:normal;color:var(--accent)}
.gurl{position:absolute;top:1648px;left:50%;transform:translateX(-50%);background:#fff;color:var(--bg2);font-size:36px;font-weight:900;padding:14px 34px;border-radius:999px;white-space:nowrap}
"""

def page_grid(deals, story_no, total, url, note=""):
    s = STORES[deals[0].get("store", "other")]
    cc = deals[0].get("country", "nl")
    cards = ""
    for d in deals:
        pct = round((1 - d["price"] / d["old_price"]) * 100)
        img = ""
        if d.get("image") and pathlib.Path(d["image"]).exists():
            img = f'<img src="data:image/jpeg;base64,{base64.b64encode(pathlib.Path(d["image"]).read_bytes()).decode()}">'
        k = d.get("kind", "tk")
        tag = f'<div class="tg{" dag" if k == "dag" else ""}">{TAG[k]}</div>' if k in TAG else ""
        cards += (f'<div class="gc"><div class="ph">{img}</div><div class="no">{d["deal_no"]}</div>{tag}<div class="pc">-{pct}%</div>'
                  f'<div class="tx"><div class="nm">{html.escape(d["name"])}</div>'
                  f'<div class="pr"><b>€{euro(d["price"])}</b><s>€{euro(d["old_price"])}</s></div></div></div>')
    return f"""<html><head><meta charset="utf-8"><style>{FONTS}:root{{--bg1:{s['bg1']};--bg2:{s['bg2']};--chip:{s['chip']};--chipInk:{s['chipInk']};--accent:{s['accent']};--pctbg:{s.get('pct','#ff5543')}}}{CSS}{GRID_CSS}</style></head>
<body><div class="dots"></div>
<div class="top"><div class="logo">{ICON}Nookaro</div><div class="chip">{html.escape(deals[0].get("store_label") or s['label'])}{"" if cc == "nl" or deals[0].get("store_label") else ".be"}</div></div>
<div class="gh"><i class="fl">{FLAG[cc]}</i><b>Deals van vandaag</b><span>{COUNTRY[cc]} · {story_no}/{total}</span></div>
<div class="grid">{cards}</div>
<div class="gnote">{html.escape(note)}</div>
<div class="gcta"><i>&#8595;</i> Tik op de link <i>&#8595;</i></div>
<div class="gurl">{html.escape(url)}</div>
<div class="adv"><span>#adv · affiliate links</span></div>
</body></html>"""

def grid_note(g):
    kinds = {d.get("kind", "tk") for d in g}
    if kinds == {"tk"}:
        return "Tweedekans · onbeschadigd of als nieuw · korting t.o.v. nieuwprijs"
    return ("2e kans = Tweedekans (als nieuw) · " if "tk" in kinds else "") + "korting t.o.v. de van-prijs bij Coolblue"


def render_grids(groups, out, site="nookaro.com", note="", fmt="jpeg", nums=None, prefix="story", path="s", notes=None):
    """groups: lists of deals; nums: the Story number of each group (site URL nookaro.com/<country>/<path>/<n>).
    prefix names the files (story-01.jpg, dc-01.jpg); notes gives one note line per group."""
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); files = []
    nums = nums or list(range(1, len(groups) + 1))
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for k, (n, g) in enumerate(zip(nums, groups), 1):
            cc = g[0].get("country", "nl")
            nt = (notes[k - 1] if notes else None) or note or grid_note(g)
            pg.set_content(page_grid(g, k, len(groups), f"{site}/{cc}/{path}/{n}", nt)); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(150)
            f = out / f"{prefix}-{k:02d}.{'jpg' if fmt == 'jpeg' else 'png'}"
            pg.screenshot(path=str(f), type=fmt, **({"quality": 90} if fmt == "jpeg" else {})); files.append(f)
        b.close()
    return files

def render(deals, out, final=False, fmt="png"):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1080, "height": 1920})
        files = []
        for d in deals:
            pg.set_content(page(d, final)); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(150)
            ext = "jpg" if fmt == "jpeg" else "png"
            f = out / f"story-{d.get('slug', d['store'])}.{ext}"
            pg.screenshot(path=str(f), type=fmt, **({"quality": 90} if fmt == "jpeg" else {})); files.append(f)
        b.close()
    return files

if __name__ == "__main__":
    render(json.load(open(sys.argv[1])), sys.argv[2], final="--final" in sys.argv)


# ---------- Amazon (no product photos or prices: Amazon only allows those via its API) ----------
CAT_ICON = {"tech": "🎧", "kitchen": "☕", "home": "🏠", "care": "✨", "baby": "🧸", "sport": "🏃", "travel": "🧳", "car": "🚗"}
CAT_LBL = {"tech": "Tech", "kitchen": "Keuken", "home": "Wonen", "care": "Verzorging", "baby": "Baby &amp; speelgoed", "sport": "Sport &amp; mode", "travel": "Reizen", "car": "Auto"}
AMZ_CSS = """
.ac{background:#fff;border-radius:32px;height:338px;position:relative;overflow:hidden;box-shadow:0 18px 40px rgba(0,0,0,.25);display:flex;flex-direction:column;padding:96px 24px 20px}
.ac .no{position:absolute;left:14px;top:14px;min-width:64px;height:64px;padding:0 14px;border-radius:999px;background:#131925;color:#fff;font-size:32px;font-weight:900;display:flex;align-items:center;justify-content:center}
.ac .ic{position:absolute;right:20px;top:14px;font-size:58px;line-height:1}
.ac .ct{font-size:22px;font-weight:800;text-transform:uppercase;letter-spacing:2px;color:#8a93a3}
.ac .nm{font-size:27px;font-weight:800;line-height:1.12;letter-spacing:-.3px;margin-top:4px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;color:#131925}
.ac .hk{font-size:24px;font-weight:700;line-height:1.15;margin-top:6px;color:#4a5363;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.ac .go{margin-top:auto;font-size:24px;font-weight:900;color:#c45500}
.more{grid-column:1/-1;min-height:420px;color:#fff;border-radius:32px;border:4px dashed rgba(255,255,255,.35);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;text-align:center;padding:40px}
.more b{font-size:64px;font-weight:900;letter-spacing:-1.5px}
.more span{font-size:34px;font-weight:700;opacity:.85}
.more i{font-style:normal;background:#ff9900;color:#131925;font-weight:900;font-size:44px;padding:16px 36px;border-radius:999px}
"""

def page_amazon(items, story_no, total, url, title="Nu in de aanbieding"):
    s = STORES["amazon"]
    cards = "".join(
        f'<div class="ac"><div class="no">A{d["no"]}</div><div class="ic">{CAT_ICON.get(d["cat"], "🛒")}</div>'
        f'<div class="ct">{CAT_LBL.get(d["cat"], "Deal")}</div><div class="nm">{html.escape(d["name"])}</div>'
        f'<div class="hk">{html.escape(d.get("hook", ""))}</div>'
        f'<div class="go">Bekijk de deal &#8594;</div></div>' for d in items)
    if len(items) < 6:   # last Story with fewer deals: fill the space with a pointer to all deals
        cards += ('<div class="more"><b>Nog meer deals?</b><span>Alle Amazon- en Coolblue-deals van vandaag</span>'
                  '<i>nookaro.com/nl</i></div>')
    return f"""<html><head><meta charset="utf-8"><style>{FONTS}:root{{--bg1:{s['bg1']};--bg2:{s['bg2']};--chip:{s['chip']};--chipInk:{s['chipInk']};--accent:{s['accent']}}}{CSS}{GRID_CSS}{AMZ_CSS}</style></head>
<body><div class="dots"></div>
<div class="top"><div class="logo">{ICON}Nookaro</div><div class="chip">{s['label']}</div></div>
<div class="gh"><i class="fl">{FLAG["nl"]}</i><b>{html.escape(title)}</b><span>{COUNTRY["nl"]} · {story_no}/{total}</span></div>
<div class="grid">{cards}</div>
<div class="gnote">Tijdelijke deals op Amazon.nl · prijs en korting zie je na het tikken</div>
<div class="gcta"><i>&#8595;</i> Tik op de link <i>&#8595;</i></div>
<div class="gurl">{html.escape(url)}</div>
<div class="adv"><span>#adv · Als Amazon-partner verdienen wij aan kwalificerende aankopen</span></div>
</body></html>"""

def render_amazon(groups, out, site="nookaro.com/nl", title="Nu in de aanbieding"):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); files = []
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for k, g in enumerate(groups, 1):
            pg.set_content(page_amazon(g, k, len(groups), f"{site}/a/{k}", title)); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(300)
            f = out / f"amazon-{k:02d}.jpg"
            pg.screenshot(path=str(f), type="jpeg", quality=90); files.append(f)
        b.close()
    return files
