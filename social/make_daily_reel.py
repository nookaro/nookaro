"""Daily deals Reel: intro, top 6 deals, outro -> 1080x1920 MP4 (H.264 + AAC) and cover JPG.

python3 social/make_daily_reel.py data/deals.json out_dir
Audio: social/audio/track.mp3 (or .m4a/.wav) is mixed in when present (royalty-free track,
e.g. from Meta Sound Collection); otherwise a silent AAC track is added.
"""
import base64, datetime as dt, html, json, pathlib, subprocess, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
FONTS = ROOT / "stories" / "fonts"
IMG = ROOT / "data" / "img"
N_DEALS = 6   # Joseph 2026-11-17: one Reel per country (NL -> reel.mp4, BE -> reel-be.mp4), each with its flag
SEC_INTRO, SEC_DIV, SEC_DEAL, SEC_OUTRO, FADE = 2.0, 1.3, 1.9, 2.4, 0.35
FLAG = {
    "nl": '<svg viewBox="0 0 9 6"><rect width="9" height="6" fill="#21468B"/><rect width="9" height="4" fill="#fff"/><rect width="9" height="2" fill="#AE1C28"/></svg>',
    "be": '<svg viewBox="0 0 9 6"><rect width="3" height="6" fill="#000"/><rect x="3" width="3" height="6" fill="#FDDA24"/><rect x="6" width="3" height="6" fill="#EF3340"/></svg>',
}
COUNTRY = {"nl": "Nederland", "be": "België"}

def b64(p): return base64.b64encode(pathlib.Path(p).read_bytes()).decode()
FONT_CSS = "".join(f"@font-face{{font-family:Nk;src:url(data:font/otf;base64,{b64(FONTS / f'InterDisplay-{n}.otf')});font-weight:{w}}}"
                   for w, n in [(600, "SemiBold"), (700, "Bold"), (800, "ExtraBold"), (900, "Black")])
ICON = ('<svg viewBox="0 0 100 100"><rect width="100" height="100" rx="22" fill="#FF5543"/><path d="M40 0h20v40h15.5a2.2 2.2 0 0 1 1.7 3.6L51.7 73.4a2.2 2.2 0 0 1-3.4 0L22.8 43.6a2.2 2.2 0 0 1 1.7-3.6H40z" fill="#fff"/></svg>')
MONTHS = "januari februari maart april mei juni juli augustus september oktober november december".split()
DAYS = "maandag dinsdag woensdag donderdag vrijdag zaterdag zondag".split()

def euro(v):
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s[:-3] + ",-" if s.endswith(",00") else s

CSS = FONT_CSS + """
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;font-family:Nk,sans-serif;color:#fff;position:relative;
 background:radial-gradient(1100px 900px at 85% 5%,rgba(255,255,255,.16),transparent 60%),linear-gradient(165deg,#0a6fd1,#06327a)}
.dots{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.09) 2.5px,transparent 3px);background-size:44px 44px}
.logo{position:absolute;top:200px;left:0;right:0;display:flex;justify-content:center;align-items:center;gap:20px;font-weight:800;font-size:60px}
.logo svg{width:84px;height:84px}
.center{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:0 90px;gap:34px}
.big{font-weight:900;font-size:128px;line-height:.95;letter-spacing:-4px}
.mid{font-weight:800;font-size:52px;opacity:.9}
.pill{background:#ff5543;font-weight:900;font-size:50px;padding:18px 44px;border-radius:999px}
.white{background:#fff;color:#06327a;font-weight:900;font-size:56px;padding:20px 48px;border-radius:999px}
.adv{position:absolute;bottom:200px;left:0;right:0;text-align:center}
.adv span{background:rgba(0,0,0,.4);font-weight:700;font-size:30px;padding:10px 24px;border-radius:999px}
.card{position:absolute;top:330px;left:70px;right:70px;height:1230px;background:#fff;color:#131925;border-radius:52px;overflow:hidden;box-shadow:0 40px 80px rgba(0,0,0,.3)}
.ph{height:700px;display:flex;align-items:center;justify-content:center;padding:60px 90px 20px}
.ph img{max-width:100%;max-height:100%;object-fit:contain}
.no{position:absolute;left:40px;top:40px;width:120px;height:120px;border-radius:50%;background:#131925;color:#fff;font-size:68px;font-weight:900;display:flex;align-items:center;justify-content:center}
.pct{position:absolute;right:36px;top:40px;background:#ff5543;color:#fff;font-size:72px;font-weight:900;padding:14px 26px;border-radius:24px;transform:rotate(4deg)}
.tag{position:absolute;left:64px;top:640px;background:#eff2f8;color:#131925;font-size:30px;font-weight:800;padding:12px 22px;border-radius:14px;text-transform:uppercase;letter-spacing:1px}
.info{padding:10px 64px 0}
.brand{font-size:36px;font-weight:700;color:#6b7484;text-transform:uppercase;letter-spacing:3px}
.name{font-size:66px;font-weight:800;line-height:1.05;letter-spacing:-1.5px;margin-top:10px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.pr{display:flex;align-items:baseline;gap:30px;margin-top:30px}
.now{font-size:150px;font-weight:900;letter-spacing:-6px;line-height:.85}
.was{font-size:56px;font-weight:700;color:#8a93a3;text-decoration:line-through;text-decoration-color:#ff5543;text-decoration-thickness:6px}
.store{position:absolute;top:1610px;left:0;right:0;text-align:center;font-size:44px;font-weight:800}
.store b{background:#fff;color:#0a5fb4;padding:10px 28px;border-radius:999px;margin-left:12px}
.bigflag{width:330px;height:220px;border-radius:28px;overflow:hidden;box-shadow:0 0 0 8px #fff,0 30px 60px rgba(0,0,0,.35)}
.bigflag svg,.cf svg{display:block;width:100%;height:100%}
.cf{position:absolute;top:212px;right:80px;width:90px;height:60px;border-radius:10px;overflow:hidden;box-shadow:0 0 0 4px #fff}
.cname{position:absolute;top:212px;left:80px;font-weight:900;font-size:44px;line-height:60px}
"""

def wrap(body):
    return f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="dots"></div>{body}</body></html>'

def scenes(cc, deals, date):
    """One country's Reel: intro with its flag, its deals, outro with its site."""
    d = dt.date.fromisoformat(date)
    out = [wrap(f'<div class="logo">{ICON}Nookaro</div><div class="center"><div class="bigflag">{FLAG[cc]}</div>'
                f'<div class="mid">{COUNTRY[cc]} · {DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}</div>'
                f'<div class="big">Deals van vandaag</div><div class="pill">Tot -{max(x["off"] for x in deals)}% korting</div></div>'
                f'<div class="adv"><span>#adv · affiliate links</span></div>')]
    for x in deals:
        img = f'<img src="data:image/jpeg;base64,{b64(IMG / x["image"])}">' if x.get("image") and (IMG / x["image"]).exists() else ""
        tag = {"undamaged": "Tweedekans · onbeschadigd", "like_new": "Tweedekans · als nieuw", "dag": "Dagdeal"}.get(x.get("condition"), "")
        out.append(wrap(f'<div class="cname">{COUNTRY[cc]}</div><div class="cf">{FLAG[cc]}</div><div class="card"><div class="ph">{img}</div><div class="no">{x["id"]}</div>'
                        f'<div class="pct">-{x["off"]}%</div>{f"<div class=tag>{tag}</div>" if tag else ""}'
                        f'<div class="info"><div class="brand">{html.escape(x["brand"] or "")}</div><div class="name">{html.escape(x["name"])}</div>'
                        f'<div class="pr"><div class="now">€{euro(x["price"])}</div><div class="was">€{euro(x["was"])}</div></div></div></div>'
                        f'<div class="store">bij<b>Coolblue{".be" if cc == "be" else ""}</b></div><div class="adv"><span>#adv · affiliate link</span></div>'))
    out.append(wrap(f'<div class="logo">{ICON}Nookaro</div><div class="center"><div class="bigflag">{FLAG[cc]}</div><div class="big">Alle deals: link in bio</div>'
                    f'<div class="white">nookaro.com/{cc}</div><div class="mid">Elke dag nieuwe deals 🔔<br>Volg @nookaro.deals</div></div>'
                    f'<div class="adv"><span>#adv · affiliate links</span></div>'))
    return out

def find_audio():
    for ext in ("mp3", "m4a", "aac", "wav"):
        p = ROOT / "social" / "audio" / f"track.{ext}"
        if p.exists():
            return p
    return None

def make_one(cc, deals, date, out, sfx):
    frames = []
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for i, h in enumerate(scenes(cc, deals, date)):
            pg.set_content(h); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(120)
            f = out / f"frame{sfx}-{i:02d}.png"; pg.screenshot(path=str(f)); frames.append(f)
        b.close()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(frames[1]), "-q:v", "3", str(out / f"cover{sfx}.jpg")], check=True)
    durs = [SEC_INTRO] + [SEC_DEAL] * len(deals) + [SEC_OUTRO]
    args = ["ffmpeg", "-y", "-loglevel", "error"]
    for f, d in zip(frames, durs):
        args += ["-loop", "1", "-framerate", "30", "-t", f"{d + FADE:.2f}", "-i", str(f)]
    total = sum(durs) + FADE
    audio = find_audio()
    if audio:
        args += ["-i", str(audio)]
    else:
        args += ["-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    parts = [f"[{i}:v]scale=1080:1920,setsar=1,format=yuv420p[v{i}]" for i in range(len(frames))]
    chain, last, off = [], "v0", durs[0]
    for i in range(1, len(frames)):
        chain.append(f"[{last}][v{i}]xfade=transition=slideleft:duration={FADE}:offset={off:.2f}[x{i}]")
        last, off = f"x{i}", off + durs[i]
    a = len(frames)
    aud = f"[{a}:a]atrim=0:{total:.2f},asetpts=PTS-STARTPTS,afade=t=out:st={total - 1.2:.2f}:d=1.2,aresample=48000[aout]"
    args += ["-filter_complex", ";".join(parts + chain + [aud]), "-map", f"[{last}]", "-map", "[aout]",
             "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", "30", "-g", "60",
             "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-shortest", "-movflags", "+faststart", str(out / f"reel{sfx}.mp4")]
    subprocess.run(args, check=True)
    for f in frames:
        f.unlink()
    flag = "🇳🇱" if cc == "nl" else "🇧🇪"
    caption = (f"{flag} Deals van vandaag in {COUNTRY[cc]} 🔥 Tot -{max(x['off'] for x in deals)}% korting bij Coolblue{'.be' if cc == 'be' else ''}\n\n"
               + "\n".join(f"{x['id']}. {x['name']}: €{euro(x['price'])} (was €{euro(x['was'])})" for x in deals)
               + f"\n\nAlle deals en links: link in bio 👉 nookaro.com/{cc}\n"
               + ("Tweedekans = teruggestuurd of uitgepakt product, gecontroleerd door Coolblue. " if any(x.get("kind", "tk") == "tk" for x in deals) else "")
               + "Korting t.o.v. de nieuwprijs of van-prijs bij Coolblue. Prijzen kunnen wijzigen.\n\n"
               f"🇬🇧 Today's best deals in {'the Netherlands' if cc == 'nl' else 'Belgium'}. All links in our bio.\n\n"
               f"#adv #deals #korting #aanbieding #dealsvandaag #coolblue #besparen #{'nederland' if cc == 'nl' else 'belgie'}")
    (out / f"caption{sfx}.txt").write_text(caption, encoding="utf-8")
    print(f"reel {cc}: {out / f'reel{sfx}.mp4'} ({total:.1f}s, audio={'track' if audio else 'silent'})")


def main(deals_json, out_dir):
    data = json.loads(pathlib.Path(deals_json).read_text())
    out = pathlib.Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    for cc, sfx in (("nl", ""), ("be", "-be")):
        deals = [d for d in data["deals"] if d.get("country", "nl") == cc][:N_DEALS]
        if deals:
            make_one(cc, deals, data["date"], out, sfx)



if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
