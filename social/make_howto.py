"""'How it works' Reel (MP4 1080x1920) + carousel (1080x1350 PNGs) from the real site and Story."""
import base64, pathlib, subprocess, json
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "social" / "out"; OUT.mkdir(parents=True, exist_ok=True)
SCR = OUT / "screens"; SCR.mkdir(exist_ok=True)
FONTS = ROOT / "stories" / "fonts"
DIST = ROOT / "dist"
STORY = sorted(d for d in (DIST / "stories").iterdir() if d.is_dir())[-1] / "story-01.jpg"

def b64(p): return base64.b64encode(pathlib.Path(p).read_bytes()).decode()
FONT_CSS = "".join(f"@font-face{{font-family:Nk;src:url(data:font/otf;base64,{b64(FONTS/f'InterDisplay-{n}.otf')});font-weight:{w}}}"
                   for w, n in [(600, "SemiBold"), (700, "Bold"), (800, "ExtraBold"), (900, "Black")])
ICON = '<svg viewBox="0 0 100 100"><rect width="100" height="100" rx="22" fill="#FF5543"/><path d="M40 0h20v40h15.5a2.2 2.2 0 0 1 1.7 3.6L51.7 73.4a2.2 2.2 0 0 1-3.4 0L22.8 43.6a2.2 2.2 0 0 1 1.7-3.6H40z" fill="#fff"/></svg>'

# ---------- 1. phone screens (390x844 css px, @2x) with tap targets ----------
def capture_screens():
    taps = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg.route("**/fonts.googleapis.com/**", lambda r: r.abort())
        pg.route("**/fonts.gstatic.com/**", lambda r: r.abort())
        # site list
        pg.goto((DIST / "nl" / "s" / "1" / "index.html").as_uri()); pg.wait_for_timeout(400)
        pg.add_style_tag(content=".deal,.deal *{animation:none!important;opacity:1!important;transform:none!important}")
        bb = pg.locator(".deal").first.bounding_box(); taps["site"] = (bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2, bb)
        pg.screenshot(path=str(SCR / "site.png"))
        # deal page
        pg.goto((DIST / "nl" / "deal" / "1" / "index.html").as_uri()); pg.wait_for_timeout(400)
        btn = pg.locator("a.st.best")
        btn.scroll_into_view_if_needed(); pg.evaluate("window.scrollBy(0, 120)"); pg.wait_for_timeout(200)
        bb = btn.bounding_box(); taps["deal"] = (bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2, bb)
        pg.screenshot(path=str(SCR / "deal.png"))
        b.close()
    return taps

# ---------- 2. scene templates ----------
CSS = FONT_CSS + """
*{box-sizing:border-box;margin:0}
body{width:var(--W);height:var(--H);overflow:hidden;font-family:Nk,sans-serif;color:#fff;
 background:radial-gradient(900px 700px at 80% 0%,#ff7a6b33,transparent 60%),linear-gradient(170deg,#1a2233,#0d121c)}
.head{position:absolute;left:0;right:0;top:var(--top);text-align:center;padding:0 70px}
.step{display:inline-block;background:#ff5543;color:#fff;font-weight:900;font-size:var(--sf);padding:8px 26px;border-radius:999px;letter-spacing:1px}
.t{font-weight:900;font-size:var(--tf);line-height:1.05;letter-spacing:-1.5px;margin-top:22px;text-wrap:balance}
.s{font-weight:600;font-size:var(--subf);opacity:.8;margin-top:14px}
.phone{position:absolute;left:50%;transform:translateX(-50%);top:var(--pt);width:var(--pw);aspect-ratio:390/844;border-radius:calc(var(--pw)*.12);
 background:#05070b;padding:calc(var(--pw)*.035);box-shadow:0 40px 90px #0009,0 0 0 3px #2b3446}
.scr{position:relative;width:100%;height:100%;border-radius:calc(var(--pw)*.09);overflow:hidden;background:#fff}
.scr img.full{width:100%;height:100%;object-fit:cover;display:block}
.tap{position:absolute;width:calc(var(--pw)*.16);aspect-ratio:1;border-radius:50%;transform:translate(-50%,-50%);
 background:#ff554355;border:5px solid #ff5543;box-shadow:0 0 0 14px #ff554322}
.ring{position:absolute;border:5px solid #ff5543;border-radius:16px;box-shadow:0 0 0 9999px #0006}
.foot{position:absolute;left:0;right:0;bottom:var(--fb);text-align:center;font-weight:700;font-size:var(--ff);opacity:.75}
.logo{display:inline-flex;align-items:center;gap:14px;font-weight:800;font-size:var(--ff)}
.logo svg{width:1.4em;height:1.4em}
/* mock instagram-style profile (generic) */
.prof{padding:28% 7% 0;color:#111;font-family:Nk,sans-serif}
.prof .row{display:flex;align-items:center;gap:6%}
.prof .av{width:26%;aspect-ratio:1;border-radius:50%;background:#fff;box-shadow:0 0 0 4px #ff5543}
.prof .av svg{width:100%;height:100%}
.prof .nm{font-weight:800;font-size:calc(var(--pw)*.055)}
.prof .bio{margin-top:6%;font-weight:600;font-size:calc(var(--pw)*.038);line-height:1.35;color:#222}
.prof .lnk{margin-top:4%;display:inline-block;font-weight:800;font-size:calc(var(--pw)*.045);color:#0b57d0;padding:2% 3%;border-radius:10px}
.prof .grid{margin-top:9%;display:grid;grid-template-columns:repeat(3,1fr);gap:2px}
.prof .grid i{aspect-ratio:1;background:linear-gradient(135deg,#e9edf3,#d7dde6)}
/* store landing */
.store{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5%;padding:10%;color:#111;text-align:center;
 background:linear-gradient(180deg,#eaf3ff,#fff)}
.store .chip{font-weight:900;font-size:calc(var(--pw)*.07);color:#fff;padding:3% 7%;border-radius:999px}
.store .ok{font-weight:800;font-size:calc(var(--pw)*.068)}
.store .sm{font-weight:600;font-size:calc(var(--pw)*.047);color:#4a5568;line-height:1.4}
.store .row{display:flex;gap:4%;flex-wrap:wrap;justify-content:center}
.store .row span{font-weight:800;font-size:calc(var(--pw)*.05);padding:2% 5%;border-radius:999px;background:#fff;box-shadow:0 2px 8px #0002}
.end{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:40px;text-align:center;padding:0 80px}
.end svg{width:220px;height:220px}
.end .big{font-weight:900;font-size:var(--tf);line-height:1.05;letter-spacing:-1.5px}
.end .h{font-weight:800;font-size:var(--subf);background:#ff5543;padding:14px 34px;border-radius:999px}
.end .adv{font-weight:600;font-size:calc(var(--subf)*.7);opacity:.7}
"""

def screen_html(kind, taps, pw):
    k = pw / 390  # css px of phone screen width per site css px (approx, ignoring bezel padding)
    inner = pw * (1 - 0.07)
    s = inner / 390
    if kind == "storytap":
        return (f'<img class="full" style="object-fit:contain;background:#06327a" src="data:image/jpeg;base64,{b64(STORY)}">'
                f'<div class="tap" style="left:50%;top:80.9%"></div>')
    if kind == "story":
        return f'<img class="full" style="object-fit:contain;background:#06327a" src="data:image/jpeg;base64,{b64(STORY)}">'
    if kind == "profile":
        return (f'<div class="prof"><div class="row"><div class="av">{ICON}</div><div><div class="nm">nookaro.deals</div>'
                f'<div style="font-weight:600;color:#555;font-size:calc(var(--pw)*.036)">Nookaro · Deals &amp; Korting NL / BE</div></div></div>'
                f'<div class="bio">Elke dag de beste deals van bol, Amazon &amp; Coolblue 🔥<br>#adv</div>'
                f'<div class="lnk" id="lnk" style="position:relative">🔗 nookaro.com/nl<div class="tap" style="left:50%;top:50%"></div></div><div class="grid">' + "<i></i>" * 9 + '</div></div>')
    if kind in ("site", "deal"):
        x, y, bb = taps[kind]
        ring = (f'<div class="ring" style="left:{bb["x"]*s-6}px;top:{bb["y"]*s-6}px;width:{bb["width"]*s+12}px;height:{bb["height"]*s+12}px"></div>')
        return (f'<img class="full" src="data:image/png;base64,{b64(SCR / (kind + ".png"))}">{ring}'
                f'<div class="tap" style="left:{x*s}px;top:{y*s}px"></div>')
    if kind == "store":
        return ('<div class="store"><div class="chip" style="background:#0a6fd1">Coolblue</div>'
                '<div class="ok">✓ Je bent direct bij de winkel</div>'
                '<div class="sm">Je bestelt gewoon bij de winkel zelf. Je betaalt hetzelfde; Nookaro krijgt een kleine commissie.</div>'
                '<div class="row"><span style="color:#0a6fd1">Coolblue</span><span style="color:#e47911">Amazon.nl</span><span style="color:#0000a4">bol</span></div></div>')

SCENES = [
    ("story", "1", "Bekijk de deals in onze Story", "Elke dag nieuwe deals, elk met een nummer"),
    ("storytap", "2", "Tik op de link in de Story", "Geen sticker? Gebruik de link in onze bio"),
    ("site", "3", "Kies je deal", "Dezelfde nummers als in de Story"),
    ("store", "4", "Bestel bij de winkel zelf", "Zelfde prijs, geen extra kosten"),
    ("end", "", "Mis geen enkele deal", "Volg @nookaro.deals"),
]

def page(scene, taps, W, H):
    kind, n, t, sub = scene
    v = (dict(W=1080, H=1920, top="250px", sf="34px", tf="78px", subf="38px", pt="570px", pw="490px", fb="215px", ff="34px") if H == 1920 else
         dict(W=1080, H=1350, top="70px", sf="30px", tf="64px", subf="32px", pt="300px", pw="415px", fb="45px", ff="30px"))
    root = ";".join(f"--{k}:{val}" for k, val in v.items())
    if kind == "end":
        body = (f'<div class="end">{ICON}<div class="big">{t}</div><div class="h">{sub}</div>'
                f'<div class="adv">Elke dag nieuwe deals · nookaro.com · #adv</div></div>')
    else:
        pw = float(v["pw"][:-2])
        body = (f'<div class="head"><span class="step">STAP {n}</span><div class="t">{t}</div><div class="s">{sub}</div></div>'
                f'<div class="phone"><div class="scr">{screen_html(kind, taps, pw)}</div></div>'
                f'<div class="foot"><span class="logo">{ICON}Nookaro</span> · #adv</div>')
    return f'<html><head><meta charset="utf-8"><style>:root{{{root}}}{CSS}</style></head><body>{body}</body></html>'

def render_all(taps):
    reel, car = [], []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for W, H, lst, tag in [(1080, 1920, reel, "reel"), (1080, 1350, car, "carousel")]:
            pg = b.new_page(viewport={"width": W, "height": H})
            for i, sc in enumerate(SCENES, 1):
                pg.set_content(page(sc, taps, W, H)); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(150)
                f = OUT / f"{tag}-{i}.png"; pg.screenshot(path=str(f)); lst.append(f)
            pg.close()
        b.close()
    return reel, car

def make_video(frames, out, per=2.6, fade=0.4):
    args = ["ffmpeg", "-y", "-loglevel", "error"]
    for f in frames:
        args += ["-loop", "1", "-framerate", "30", "-t", str(per), "-i", str(f)]
    # gentle zoom on each still, then crossfade chain
    parts = []
    for i in range(len(frames)):
        parts.append(f"[{i}:v]scale=1188:2112,zoompan=z='1+0.05*on/{int(per*30)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,setsar=1,format=yuv420p[v{i}]")
    chain, last, off = [], "v0", per - fade
    for i in range(1, len(frames)):
        chain.append(f"[{last}][v{i}]xfade=transition=fade:duration={fade}:offset={off:.2f}[x{i}]")
        last, off = f"x{i}", off + per - fade
    args += ["-filter_complex", ";".join(parts + chain), "-map", f"[{last}]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-r", "30", "-movflags", "+faststart", str(out)]
    subprocess.run(args, check=True)

if __name__ == "__main__":
    taps = capture_screens()
    reel, car = render_all(taps)
    make_video(reel, OUT / "nookaro-zo-werkt-het.mp4")
    print("ok", len(reel), len(car))
