"""Generate the "Wat is Nookaro?" voice-over with Google Cloud Text-to-Speech.

Env: GOOGLE_TTS_KEY (API key restricted to the Text-to-Speech API).
Writes social/voiceover/out/<lang>-<voice>.mp3 for up to 3 voices per language
(best voice family first: Chirp3-HD, Studio, Neural2, Wavenet), plus voices.txt.
"""
import base64, json, os, pathlib, urllib.request

KEY = os.environ["GOOGLE_TTS_KEY"]
API = "https://texttospeech.googleapis.com/v1"
OUT = pathlib.Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)

TEXT = {
    "nl-NL": ("Altijd te veel betalen? Of net te laat voor een goede deal? "
              "Dit is Nookaro. Elke dag zoeken wij de beste deals bij bol, Amazon, Coolblue en nog veel meer winkels in Nederland en België. "
              "Je ziet ze in onze Stories, met een nummer, de echte prijs en hoeveel je bespaart. "
              "Tik op de link, kies je deal, en je bestelt gewoon bij de winkel zelf. "
              "Je betaalt precies hetzelfde. Wij krijgen een klein bedankje van de winkel, en zo blijft Nookaro gratis. "
              "Volg nookaro punt deals, en mis nooit meer een deal."),
    "en-GB": ("Always paying too much? Or just too late for a good deal? "
              "This is Nookaro. Every day we find the best deals from bol, Amazon, Coolblue and many more stores in the Netherlands and Belgium. "
              "You'll see them in our Stories, each with a number, the real price and how much you save. "
              "Tap the link, pick your deal, and you order directly from the store. "
              "You pay exactly the same. The store gives us a small thank-you, and that keeps Nookaro free. "
              "Follow nookaro dot deals, and never miss a deal again."),
}
FAMILY_ORDER = ["Chirp3-HD", "Studio", "Neural2", "Wavenet"]


def call(path, body=None):
    req = urllib.request.Request(f"{API}/{path}?key={KEY}", data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Google TTS error {e.code}: {e.read().decode(errors='replace')[:500]}")


def pick(lang, n=3):
    voices = call(f"voices").get("voices", [])
    voices = [v for v in voices if lang in v.get("languageCodes", [])]
    ranked = []
    for fam in FAMILY_ORDER:
        ranked += sorted([v for v in voices if fam in v["name"] and v not in ranked], key=lambda v: v["name"])
    # mix genders among the first picks
    out, seen = [], set()
    for v in ranked:
        g = v.get("ssmlGender")
        if g not in seen or len(seen) >= 2:
            out.append(v); seen.add(g)
        if len(out) == n:
            break
    return out


def main():
    lines = []
    for lang, text in TEXT.items():
        for v in pick(lang):
            cfg = {"audioEncoding": "MP3", "sampleRateHertz": 48000}
            if "Chirp3" not in v["name"]:
                cfg["speakingRate"] = 1.03
            res = call("text:synthesize", {"input": {"text": text}, "voice": {"languageCode": lang, "name": v["name"]}, "audioConfig": cfg})
            f = OUT / f"{lang}-{v['name']}.mp3"
            f.write_bytes(base64.b64decode(res["audioContent"]))
            lines.append(f"{f.name}\t{v.get('ssmlGender')}")
            print("wrote", f.name, v.get("ssmlGender"))
    (OUT / "voices.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
