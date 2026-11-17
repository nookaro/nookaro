"""'Share Nookaro' Story (Dutch + English): asks followers to share the account with friends.

python3 social/make_share_story.py out_dir   -> share-nl, share-en and share-nl-en (bilingual) .jpg/.mp4 (12 s video with the Reel track)
"""
import pathlib, subprocess, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "stories"))
from render_story import FONTS, ICON  # same fonts and logo as the deal Stories

TEXT = {
    "nl": dict(kicker="Help ons groeien", h="Ken jij iemand die van een goede deal houdt?",
               sub="Deel @nookaro.deals met een vriend of in je eigen Story. Zo mist niemand meer een deal.",
               steps=["Tik op <b>✈︎</b> rechtsonder", "Stuur naar een vriend of <b>Voeg toe aan je verhaal</b>", "Tag <b>@nookaro.deals</b>"],
               foot="Elke dag nieuwe deals · gratis", thanks="Bedankt! 💛"),
    "en": dict(kicker="Help us grow", h="Know someone who loves a good deal?",
               sub="Share @nookaro.deals with a friend or in your own Story, so nobody misses a deal again.",
               steps=["Tap <b>✈︎</b> at the bottom right", "Send to a friend or <b>Add to your story</b>", "Tag <b>@nookaro.deals</b>"],
               foot="New deals every day · free", thanks="Thank you! 💛"),
}

CSS = """
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;font-family:Nk,sans-serif;color:#fff;position:relative;
 background:radial-gradient(900px 700px at 80% 8%,rgba(255,255,255,.18),transparent 60%),linear-gradient(160deg,#ff6a4d,#e0352a 55%,#a3171c)}
.dots{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.10) 2.5px,transparent 3px);background-size:44px 44px}
.logo{position:absolute;top:150px;left:0;right:0;display:flex;justify-content:center;align-items:center;gap:20px;font-weight:800;font-size:58px}
.logo svg{width:84px;height:84px}
.logo svg rect{fill:#fff}.logo svg path{fill:#e0352a}
.wrap{position:absolute;left:80px;right:80px;top:330px;display:flex;flex-direction:column;gap:34px}
.k{align-self:flex-start;background:rgba(0,0,0,.22);font-weight:800;font-size:34px;padding:12px 28px;border-radius:999px;letter-spacing:1px;text-transform:uppercase}
h1{font-weight:900;font-size:104px;line-height:.98;letter-spacing:-3px}
.sub{font-weight:700;font-size:44px;line-height:1.25;opacity:.95}
.card{background:#fff;color:#131925;border-radius:44px;padding:40px 44px;display:flex;flex-direction:column;gap:26px;box-shadow:0 30px 70px rgba(0,0,0,.25);margin-top:10px}
.st{display:flex;align-items:center;gap:26px;font-size:42px;font-weight:700;line-height:1.15}
.st i{flex:none;width:72px;height:72px;border-radius:50%;background:#e0352a;color:#fff;font-style:normal;font-weight:900;font-size:40px;display:flex;align-items:center;justify-content:center}
.handle{align-self:center;margin-top:16px;background:#131925;color:#fff;font-weight:900;font-size:58px;padding:22px 48px;border-radius:999px}
.foot{position:absolute;bottom:230px;left:0;right:0;text-align:center;font-weight:800;font-size:38px;opacity:.95}
.ty{position:absolute;bottom:150px;left:0;right:0;text-align:center;font-weight:900;font-size:44px}
.arrow{position:absolute;right:70px;bottom:40px;font-size:90px;transform:rotate(20deg)}
"""


def html(t):
    steps = "".join(f'<div class="st"><i>{i}</i><span>{s}</span></div>' for i, s in enumerate(t["steps"], 1))
    return (f'<html><head><meta charset="utf-8"><style>{FONTS}{CSS}</style></head><body><div class="dots"></div>'
            f'<div class="logo">{ICON}Nookaro</div><div class="wrap"><div class="k">{t["kicker"]}</div><h1>{t["h"]}</h1>'
            f'<div class="sub">{t["sub"]}</div><div class="card">{steps}</div><div class="handle">@nookaro.deals</div></div>'
            f'<div class="foot">{t["foot"]}</div><div class="ty">{t["thanks"]}</div><div class="arrow">↘</div></body></html>')


BI_CSS = """
.wrap{top:300px;gap:26px}
h1{font-size:92px}
.en{font-weight:700;font-size:44px;line-height:1.15;opacity:.85;font-style:italic;margin-top:-12px}
.sub{font-size:38px}
.card{gap:22px;padding:34px 40px}
.st{font-size:36px;align-items:flex-start}
.st i{width:62px;height:62px;font-size:34px}
.st small{display:block;font-size:28px;font-weight:600;color:#6b7484;margin-top:4px}
.handle{font-size:54px;padding:20px 44px;margin-top:8px}
.foot{bottom:200px;font-size:34px}.ty{bottom:130px;font-size:40px}
"""


def html_bi():
    nl, en = TEXT["nl"], TEXT["en"]
    steps = "".join(f'<div class="st"><i>{i}</i><span>{a}<small>{b}</small></span></div>'
                    for i, (a, b) in enumerate(zip(nl["steps"], [x.replace("<b>", "").replace("</b>", "") for x in en["steps"]]), 1))
    return (f'<html><head><meta charset="utf-8"><style>{FONTS}{CSS}{BI_CSS}</style></head><body><div class="dots"></div>'
            f'<div class="logo">{ICON}Nookaro</div><div class="wrap"><div class="k">{nl["kicker"]} · {en["kicker"]}</div>'
            f'<h1>{nl["h"]}</h1><div class="en">{en["h"]}</div>'
            f'<div class="sub">Deel @nookaro.deals met een vriend of in je Story. · Share it with a friend or in your Story.</div>'
            f'<div class="card">{steps}</div><div class="handle">@nookaro.deals</div></div>'
            f'<div class="foot">Elke dag nieuwe deals · New deals every day</div><div class="ty">Bedankt! · Thank you! 💛</div>'
            f'<div class="arrow">↘</div></body></html>')


def main(out, only=None):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    track = ROOT / "social" / "audio" / "track.mp3"
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for lang, doc in [("nl", html(TEXT["nl"])), ("en", html(TEXT["en"])), ("nl-en", html_bi())]:
            if only and lang != only:
                continue
            pg.set_content(doc); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(300)
            img = out / f"share-{lang}.jpg"
            pg.screenshot(path=str(img), type="jpeg", quality=92)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", "12", "-i", str(img),
                            "-i", str(track), "-af", "atrim=0:12,afade=t=in:d=0.4,afade=t=out:st=10.8:d=1.2,aresample=48000",
                            "-vf", "scale=1188:2112,zoompan=z='min(1+on/360*0.05,1.05)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,format=yuv420p",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "128k", "-ac", "2",
                            "-shortest", "-movflags", "+faststart", str(img.with_suffix(".mp4"))], check=True)
        b.close()
    print("share stories ->", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "social/out/share")
