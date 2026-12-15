"""Build the Nookaro static site.

python3 build.py prod    -> dist/      clean URLs for Cloudflare Pages (nl/, nl/deal/1/)
python3 build.py preview -> preview/   explicit index.html links, root page as fragment (artifact preview)
"""
import html, json, os, re, shutil, sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "prod"
OUT = "dist" if MODE == "prod" else "preview"
SITE = "https://nookaro.com"
import datetime as _dt
_DATA = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "deals.json"), encoding="utf-8"))
_D = _dt.date.fromisoformat(_DATA["date"])
_WD = {"nl": "maandag dinsdag woensdag donderdag vrijdag zaterdag zondag", "fr": "lundi mardi mercredi jeudi vendredi samedi dimanche",
       "de": "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag", "en": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday"}
_MO = {"nl": "januari februari maart april mei juni juli augustus september oktober november december",
       "fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
       "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember",
       "en": "January February March April May June July August September October November December"}
def _fmt(lang):
    wd, mo = _WD[lang].split()[_D.weekday()], _MO[lang].split()[_D.month - 1]
    return {"nl": f"{wd} {_D.day} {mo}", "fr": f"{wd} {_D.day} {mo}", "de": f"{wd}, {_D.day}. {mo}", "en": f"{wd} {_D.day} {mo}"}[lang]
DATE = {l: _fmt(l) for l in ["nl", "fr", "de", "en"]}
DATE_SHORT = _D.strftime("%d-%m-%Y")
CHECKED = _DATA["checked"]
FONTS = '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,800&family=Figtree:wght@400;600;700;800&display=swap">'

# ---------- locales: path base, language, country ----------
LOCALES = [
    {"base": "nl",    "lang": "nl",    "hl": "nl-NL", "label": "NL",    "country": "nl"},
    {"base": "be",    "lang": "nl",    "hl": "nl-BE", "label": "BE",    "country": "be"},
    {"base": "be/fr", "lang": "fr",    "hl": "fr-BE", "label": "BE·FR", "country": "be"},
    {"base": "fr",    "lang": "fr",    "hl": "fr-FR", "label": "FR",    "country": "fr"},
    {"base": "de",    "lang": "de",    "hl": "de-DE", "label": "DE",    "country": "de"},
    {"base": "nl/en", "lang": "en",    "hl": "en-NL", "label": "EN",    "country": "nl"},
    {"base": "be/en", "lang": "en",    "hl": "en-BE", "label": "EN",    "country": "be"},
    {"base": "fr/en", "lang": "en",    "hl": "en-FR", "label": "EN",    "country": "fr"},
    {"base": "de/en", "lang": "en",    "hl": "en-DE", "label": "EN",    "country": "de"},
]
LANG_LABEL = {"nl": "NL", "fr": "FR", "de": "DE", "en": "EN"}
# 2026-12-14: France and Germany have no partner stores yet -> keep those pages out of Google (noindex, no hreflang, not in sitemap)
INDEXED = {"nl", "be", "be/fr", "nl/en", "be/en"}


def indexed_base(here):
    parts = [x for x in here.split("/") if x]
    if not parts or parts[0] not in ("nl", "be", "fr", "de"):
        return True
    two = "/".join(parts[:2])
    return (two in INDEXED) or (parts[0] in INDEXED and (len(parts) < 2 or parts[1] not in ("en", "fr")))
COUNTRY_DEFAULT = {"nl": "nl", "be": "be", "fr": "fr", "de": "de"}
STORES = {  # key -> (name, colour token)
    "bol": ("bol", "--bol"), "amazon_nl": ("Amazon.nl", "--amazon"), "coolblue": ("Coolblue", "--coolblue"),
    "amazon_be": ("Amazon.com.be", "--amazon"), "coolblue_be": ("Coolblue", "--coolblue"),
    "amazon_fr": ("Amazon.fr", "--amazon"), "fnac": ("Fnac", "--other"), "cdiscount": ("Cdiscount", "--other"),
    "amazon_de": ("Amazon.de", "--amazon"), "mediamarkt": ("MediaMarkt", "--other"), "otto": ("Otto", "--other"),
}
COUNTRY_STORES = {
    "nl": ["bol", "amazon_nl", "coolblue"], "be": ["bol", "amazon_be", "coolblue_be"],
    "fr": ["amazon_fr", "fnac", "cdiscount"], "de": ["amazon_de", "mediamarkt", "otto"],
}
COUNTRY_NAME = {
    "nl": {"nl": "Nederland", "fr": "Pays-Bas", "de": "Niederlande", "en": "Netherlands"},
    "be": {"nl": "België", "fr": "Belgique", "de": "Belgien", "en": "Belgium"},
    "fr": {"nl": "Frankrijk", "fr": "France", "de": "Frankreich", "en": "France"},
    "de": {"nl": "Duitsland", "fr": "Allemagne", "de": "Deutschland", "en": "Germany"},
}

# ---------- deals: produced daily by pick_deals.py from partner feeds ----------
DEALS = _DATA["deals"]
def deals_for(L):
    return [d for d in DEALS if d["country"] == L["country"]]

CATS = ["all", "tech", "kitchen", "home", "care", "baby", "sport"]
CAT_NAME = {
    "nl": {"all": "Alle deals", "tech": "Tech", "kitchen": "Keuken", "home": "Wonen", "care": "Verzorging", "baby": "Baby & kind", "sport": "Sport"},
    "fr": {"all": "Tous les bons plans", "tech": "High-tech", "kitchen": "Cuisine", "home": "Maison", "care": "Beauté & soins", "baby": "Bébé", "sport": "Sport"},
    "en": {"all": "All deals", "tech": "Tech", "kitchen": "Kitchen", "home": "Home", "care": "Personal care", "baby": "Baby & kids", "sport": "Sport"},
    "de": {"all": "Alle Deals", "tech": "Technik", "kitchen": "Küche", "home": "Wohnen", "care": "Pflege", "baby": "Baby & Kind", "sport": "Sport"},
}
ICONS = {
    "tech": '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true"><rect x="8" y="6" width="32" height="24" rx="3"/><path d="M4 38h40M18 30v8M30 30v8"/></svg>',
    "kitchen": '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true"><path d="M10 18h28v16a8 8 0 0 1-8 8H18a8 8 0 0 1-8-8z"/><path d="M38 22h4a3 3 0 0 1 0 6h-4M16 12c0-3 3-3 3-6M24 12c0-3 3-3 3-6"/></svg>',
    "care": '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true"><rect x="16" y="16" width="16" height="28" rx="4"/><path d="M20 16V8h8v8M28 8h6"/></svg>',
    "home": '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true"><path d="M6 22 24 8l18 14"/><path d="M10 20v20h28V20M20 40V28h8v12"/></svg>',
    "baby": '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true"><circle cx="24" cy="20" r="12"/><path d="M20 25c2 2 6 2 8 0M14 40l4-8M34 40l-4-8"/></svg>',
    "sport": '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true"><path d="M6 32c6 0 10-4 14-4s6 4 12 4h10v6H6z"/><path d="M14 28l6-14 8 4"/></svg>',
}

# ---------- search ----------
SEARCH = {
 "nl": ("Zoek een deal, merk of product", "Geen deals gevonden voor “{q}”. Probeer een ander woord of bekijk alle deals.", "Zoeken"),
 "en": ("Search a deal, brand or product", "No deals found for “{q}”. Try another word or browse all deals.", "Search"),
 "fr": ("Cherchez un bon plan, une marque ou un produit", "Aucun bon plan trouvé pour « {q} ». Essayez un autre mot.", "Rechercher"),
 "de": ("Deal, Marke oder Produkt suchen", "Keine Deals für „{q}“ gefunden. Versuche ein anderes Wort.", "Suchen"),
}
def search_text(d):
    words = [d["name"], d.get("brand", ""), d["store"]] + [CAT_NAME[l][d["cat"]] for l in CAT_NAME]
    return esc(" ".join(str(w) for w in words if isinstance(w, str) and w).lower())


# ---------- UI strings ----------
T = {
 "en": {
  "title": "Today's deals", "meta": "The best checked deals and sales in {c}, every day: deals of the day, second-chance products and discounts at Coolblue and more.",
  "deals_n": "{n} deals", "sample": "<b>Example deals.</b> Real deals and prices appear here once our partner stores have approved us.",
  "expired": "Can't find a deal from our Story? The offer has ended and was removed.",
  "deal": "Deal {n}", "at": "at {s}", "checked": "Price checked at {t}", "checked_full": "Checked: {d}, {t}",
  "low30": "lowest price of the last 30 days", "compare": "Compare stores", "cheapest": "Cheapest", "view": "View deal",
  "alert_p": "Not cheap enough yet? Get a message when the price drops further.", "alert": "Follow price 🔔", "alert_on": "Following this price ✓",
  "why": "Why this deal", "why1": "Discount checked against the price history", "why2": "Average rating of 4 stars or more", "why3": "Prices from several stores side by side",
  "join_h": "Never miss a deal", "join_p": "Follow our WhatsApp channel: the 5 best deals every day, no spam.", "join_b": "WhatsApp channel (coming soon)",
  "back": "← All deals", "ad": "<b>Advertising</b> · contains affiliate links",
  "foot": "Nookaro earns a small commission when you buy through our links, at no extra cost to you. As an Amazon Associate we earn from qualifying purchases. Prices were checked at the time shown and may change.",
  "info": "About Nookaro", "nav_deals": "Deals", "home": "Nookaro home", "none": "No deals for this country yet. We are connecting partner stores; check back soon or follow us on Instagram.", "tk_note": "<b>Second chance</b> = a returned or unpacked product, checked by Coolblue. The discount is against Coolblue's current new price. For sales and deals of the day the discount is against Coolblue's regular (was) price. Prices checked on {d} at {t}.", "was_lbl": "New price", "cond_undamaged": "Second chance · undamaged", "cond_like_new": "Second chance · like new", "cond_new": "Sale", "cond_dag": "Deal of the day", "was_lbl_new": "Regular price", "view_at": "View at {s}", "save": "You save {v}",
 },
 "nl": {
  "title": "Deals van vandaag", "meta": "Elke dag de beste gecontroleerde deals en aanbiedingen in {c}: dagdeals, tweedekans en kortingen bij Coolblue, Expert, HEMA en meer.",
  "deals_n": "{n} deals", "sample": "<b>Voorbeelddeals.</b> Echte deals en prijzen verschijnen hier zodra onze winkelpartners zijn goedgekeurd.",
  "expired": "Zie je een deal uit onze Story niet meer? Dan is de actie afgelopen en is hij verwijderd.",
  "deal": "Deal {n}", "at": "bij {s}", "checked": "Prijs gecontroleerd om {t}", "checked_full": "Gecontroleerd: {d}, {t}",
  "low30": "laagste prijs van de afgelopen 30 dagen", "compare": "Vergelijk winkels", "cheapest": "Goedkoopst", "view": "Bekijk deal",
  "alert_p": "Nog niet goedkoop genoeg? Krijg een bericht als de prijs verder zakt.", "alert": "Volg prijs 🔔", "alert_on": "Je volgt deze prijs ✓",
  "why": "Waarom deze deal", "why1": "Korting gecontroleerd tegen de prijsgeschiedenis", "why2": "Gemiddelde beoordeling 4 sterren of hoger", "why3": "Prijzen van meerdere winkels naast elkaar",
  "join_h": "Mis geen enkele deal", "join_p": "Volg ons WhatsApp-kanaal: elke dag de 5 beste deals, geen spam.", "join_b": "WhatsApp-kanaal (binnenkort)",
  "back": "← Alle deals", "ad": "<b>Advertentie</b> · bevat affiliate-links",
  "foot": "Nookaro verdient een kleine commissie als je via onze links koopt. Jij betaalt niets extra. Als Amazon-partner verdienen wij aan kwalificerende aankopen. Prijzen zijn gecontroleerd op het genoemde tijdstip en kunnen daarna wijzigen.",
  "info": "Over Nookaro", "nav_deals": "Deals", "home": "Nookaro home", "none": "Nog geen deals voor dit land. We zijn winkelpartners aan het aansluiten; kijk binnenkort weer of volg ons op Instagram.", "tk_note": "<b>Tweedekans</b> = een teruggestuurd of uitgepakt product, gecontroleerd door Coolblue. De korting is t.o.v. de huidige nieuwprijs bij Coolblue. Bij aanbiedingen en dagdeals is de korting t.o.v. de van-prijs bij Coolblue. Prijzen gecontroleerd op {d} om {t}.", "was_lbl": "Nieuwprijs", "cond_undamaged": "Tweedekans · onbeschadigd", "cond_like_new": "Tweedekans · als nieuw", "cond_new": "Aanbieding", "cond_dag": "Dagdeal", "was_lbl_new": "Van-prijs", "view_at": "Bekijk bij {s}", "save": "Je bespaart {v}",
 },
 "fr": {
  "title": "Les bons plans du jour", "meta": "Chaque jour les meilleurs bons plans vérifiés en {c}.",
  "deals_n": "{n} bons plans", "sample": "<b>Exemples.</b> Les vrais bons plans et prix apparaîtront ici dès que nos boutiques partenaires nous auront validés.",
  "expired": "Un bon plan de notre Story a disparu ? L'offre est terminée et elle a été retirée.",
  "deal": "Bon plan {n}", "at": "chez {s}", "checked": "Prix vérifié à {t}", "checked_full": "Vérifié : {d}, {t}",
  "low30": "prix le plus bas des 30 derniers jours", "compare": "Comparer les boutiques", "cheapest": "Le moins cher", "view": "Voir l'offre",
  "alert_p": "Pas encore assez bas ? Recevez un message si le prix baisse encore.", "alert": "Suivre le prix 🔔", "alert_on": "Prix suivi ✓",
  "why": "Pourquoi ce bon plan", "why1": "Réduction vérifiée sur l'historique des prix", "why2": "Note moyenne de 4 étoiles ou plus", "why3": "Prix de plusieurs boutiques côte à côte",
  "join_h": "Ne ratez aucun bon plan", "join_p": "Suivez notre chaîne WhatsApp : chaque jour les 5 meilleurs bons plans, sans spam.", "join_b": "Chaîne WhatsApp (bientôt)",
  "back": "← Tous les bons plans", "ad": "<b>Publicité</b> · contient des liens affiliés",
  "foot": "Nookaro touche une petite commission si vous achetez via nos liens, sans surcoût pour vous. En tant que partenaire Amazon, nous percevons une rémunération sur les achats remplissant les conditions requises. Les prix sont vérifiés à l'heure indiquée et peuvent changer ensuite.",
  "info": "À propos de Nookaro", "nav_deals": "Bons plans", "home": "Accueil Nookaro", "none": "Pas encore de bons plans pour ce pays. Nous ajoutons des boutiques partenaires ; revenez bientôt ou suivez-nous sur Instagram.", "tk_note": "<b>Seconde chance</b> = produit retourné ou déballé, contrôlé par Coolblue. La réduction est calculée sur le prix neuf actuel chez Coolblue. Pour les promos et offres du jour, la réduction est calculée sur le prix habituel chez Coolblue. Prix vérifiés le {d} à {t}.", "was_lbl": "Prix neuf", "cond_undamaged": "Seconde chance · intact", "cond_like_new": "Seconde chance · comme neuf", "cond_new": "Promo", "cond_dag": "Offre du jour", "was_lbl_new": "Prix habituel", "view_at": "Voir chez {s}", "save": "Vous économisez {v}",
 },
 "de": {
  "title": "Deals des Tages", "meta": "Jeden Tag die besten geprüften Angebote in {c}.",
  "deals_n": "{n} Deals", "sample": "<b>Beispiel-Deals.</b> Echte Angebote und Preise erscheinen hier, sobald unsere Partnershops uns freigegeben haben.",
  "expired": "Ein Deal aus unserer Story fehlt? Dann ist die Aktion vorbei und wurde entfernt.",
  "deal": "Deal {n}", "at": "bei {s}", "checked": "Preis geprüft um {t}", "checked_full": "Geprüft: {d}, {t}",
  "low30": "niedrigster Preis der letzten 30 Tage", "compare": "Shops vergleichen", "cheapest": "Am günstigsten", "view": "Zum Deal",
  "alert_p": "Noch nicht günstig genug? Wir melden uns, wenn der Preis weiter fällt.", "alert": "Preis beobachten 🔔", "alert_on": "Preis wird beobachtet ✓",
  "why": "Warum dieser Deal", "why1": "Rabatt anhand der Preishistorie geprüft", "why2": "Durchschnittlich 4 Sterne oder mehr", "why3": "Preise mehrerer Shops im Vergleich",
  "join_h": "Keinen Deal verpassen", "join_p": "Folge unserem WhatsApp-Kanal: täglich die 5 besten Deals, kein Spam.", "join_b": "WhatsApp-Kanal (bald)",
  "back": "← Alle Deals", "ad": "<b>Werbung</b> · enthält Affiliate-Links",
  "foot": "Nookaro erhält eine kleine Provision, wenn du über unsere Links kaufst. Für dich entstehen keine Mehrkosten. Als Amazon-Partner verdienen wir an qualifizierten Verkäufen. Preise wurden zum angegebenen Zeitpunkt geprüft und können sich danach ändern.",
  "info": "Über Nookaro", "nav_deals": "Deals", "home": "Nookaro Startseite", "none": "Noch keine Deals für dieses Land. Wir binden gerade Partnershops an; schau bald wieder vorbei oder folge uns auf Instagram.", "tk_note": "<b>Zweite Chance</b> = zurückgeschickter oder ausgepackter Artikel, von Coolblue geprüft. Der Rabatt bezieht sich auf den aktuellen Neupreis bei Coolblue. Bei Angeboten und Tagesdeals bezieht sich der Rabatt auf den Normalpreis bei Coolblue. Preise geprüft am {d} um {t}.", "was_lbl": "Neupreis", "cond_undamaged": "Zweite Chance · unbeschädigt", "cond_like_new": "Zweite Chance · wie neu", "cond_new": "Angebot", "cond_dag": "Tagesdeal", "was_lbl_new": "Normalpreis", "view_at": "Bei {s} ansehen", "save": "Du sparst {v}",
 },
}
INFO = {
 "en": [("What Nookaro is", "Nookaro collects the best daily deals from large online shops in {c}. We post them on Instagram and list them here with current prices."),
        ("How we pick deals", "Every day we pick deals from our partner stores' own product data. A discount is always shown against a reference price from the store itself, such as the current new price for second-chance products. We are building our own price history so we can also check discounts over 30 days. Expired deals are removed."),
        ("Affiliate links", "Store links are affiliate links. If you buy through one, Nookaro earns a small commission from the store, and you pay the same price. As an Amazon Associate we earn from qualifying purchases. On Instagram every deal is marked #ad."),
        ("Privacy", "This site sets no Nookaro tracking cookies and collects no personal data. We count visits anonymously with Cloudflare Web Analytics (no cookies, no visitor profiles). Stores you click through to may set cookies to credit the sale to Nookaro; their privacy policies apply. Price alerts are stored only in your own browser. If you email us, we use your address only to reply."),
        ("Contact", "deals@nookaro.com")],
 "nl": [("Wat is Nookaro", "Nookaro verzamelt elke dag de beste deals van grote webwinkels in {c}. We posten ze op Instagram en zetten ze met actuele prijzen op deze site."),
        ("Hoe we deals kiezen", "Elke dag kiezen we deals uit de productgegevens van onze winkelpartners. Een korting tonen we altijd ten opzichte van een referentieprijs van de winkel zelf, zoals de huidige nieuwprijs bij Tweedekans-producten. We bouwen een eigen prijsgeschiedenis op, zodat we kortingen ook over 30 dagen kunnen controleren. Afgelopen deals verwijderen we."),
        ("Affiliate-links", "Links naar winkels zijn affiliate-links. Koop je via zo'n link, dan krijgt Nookaro een kleine commissie van de winkel. Jij betaalt hetzelfde. Als Amazon-partner verdienen wij aan kwalificerende aankopen. Op Instagram staat bij elke deal #adv."),
        ("Privacy", "Deze site gebruikt geen trackingcookies van Nookaro zelf en verzamelt geen persoonsgegevens. We tellen bezoeken anoniem met Cloudflare Web Analytics (zonder cookies, zonder bezoekersprofielen). Als je op een winkellink klikt, kan die winkel cookies plaatsen om je aankoop aan Nookaro toe te kennen; daarvoor geldt het privacybeleid van die winkel. Prijsmeldingen worden alleen in je eigen browser bewaard. Mail je ons, dan gebruiken we je adres alleen om te antwoorden."),
        ("Contact", "deals@nookaro.com")],
 "fr": [("Qu'est-ce que Nookaro", "Nookaro rassemble chaque jour les meilleurs bons plans des grandes boutiques en ligne en {c}. Nous les publions sur Instagram et sur ce site, avec des prix à jour."),
        ("Comment nous choisissons", "Chaque jour, nous sélectionnons les bons plans à partir des données produits de nos boutiques partenaires. Une réduction est toujours affichée par rapport à un prix de référence de la boutique elle-même, comme le prix neuf actuel pour les produits seconde chance. Nous constituons notre propre historique de prix pour vérifier aussi les réductions sur 30 jours. Les offres terminées sont retirées."),
        ("Liens affiliés", "Les liens vers les boutiques sont des liens affiliés. Si vous achetez via un tel lien, Nookaro reçoit une petite commission de la boutique, sans surcoût pour vous. En tant que partenaire Amazon, nous percevons une rémunération sur les achats remplissant les conditions requises. Sur Instagram, chaque bon plan porte la mention #pub."),
        ("Confidentialité", "Ce site n'utilise pas de cookies de suivi propres à Nookaro et ne collecte pas de données personnelles. Nous comptons les visites de façon anonyme avec Cloudflare Web Analytics (sans cookies, sans profil de visiteur). En cliquant sur un lien, la boutique peut déposer des cookies pour attribuer votre achat à Nookaro ; sa propre politique de confidentialité s'applique. Les alertes de prix restent dans votre navigateur. Si vous nous écrivez, nous utilisons votre adresse uniquement pour répondre."),
        ("Contact", "deals@nookaro.com")],
 "de": [("Was ist Nookaro", "Nookaro sammelt jeden Tag die besten Angebote großer Onlineshops in {c}. Wir posten sie auf Instagram und auf dieser Seite mit aktuellen Preisen."),
        ("So wählen wir Deals aus", "Jeden Tag wählen wir Deals aus den Produktdaten unserer Partnershops. Ein Rabatt bezieht sich immer auf einen Referenzpreis des Shops selbst, etwa den aktuellen Neupreis bei Zweite-Chance-Produkten. Wir bauen eine eigene Preishistorie auf, um Rabatte auch über 30 Tage zu prüfen. Abgelaufene Deals entfernen wir."),
        ("Affiliate-Links", "Links zu Shops sind Affiliate-Links. Kaufst du darüber, erhält Nookaro eine kleine Provision vom Shop. Für dich ändert sich der Preis nicht. Als Amazon-Partner verdienen wir an qualifizierten Verkäufen. Auf Instagram ist jeder Deal mit #Werbung gekennzeichnet."),
        ("Datenschutz", "Diese Seite setzt keine eigenen Tracking-Cookies und erhebt keine personenbezogenen Daten. Besuche zählen wir anonym mit Cloudflare Web Analytics (ohne Cookies, ohne Besucherprofile). Klickst du auf einen Shop-Link, kann der Shop Cookies setzen, um den Kauf Nookaro zuzuordnen; dafür gilt dessen Datenschutzerklärung. Preisalarme werden nur in deinem Browser gespeichert. Schreibst du uns, nutzen wir deine Adresse nur für die Antwort."),
        ("Kontakt", "deals@nookaro.com")],
}
ADDR = "Koornmarktpoort 25 C, 8253 TE Dronten"
COMPANY = {
 "en": ("Company details", "Nookaro is a trade name of {ez}, a sole proprietorship (eenmanszaak) registered in the Netherlands.<br>Address: " + ADDR + ", the Netherlands<br>KvK number: 99622335<br>Email: deals@nookaro.com"),
 "nl": ("Bedrijfsgegevens", "Nookaro is een handelsnaam van {ez} (eenmanszaak).<br>Adres: " + ADDR + "<br>KvK-nummer: 99622335<br>E-mail: deals@nookaro.com"),
 "fr": ("Mentions légales", "Nookaro est un nom commercial de {ez}, entreprise individuelle (eenmanszaak) enregistrée aux Pays-Bas.<br>Adresse : " + ADDR + ", Pays-Bas<br>Numéro KvK : 99622335<br>E-mail : deals@nookaro.com"),
 "de": ("Impressum", "Nookaro ist ein Handelsname von {ez}, Einzelunternehmen (eenmanszaak), eingetragen in den Niederlanden.<br>Anschrift: " + ADDR + ", Niederlande<br>KvK-Nummer: 99622335<br>E-Mail: deals@nookaro.com"),
}
EZ = "SERVEXA"


def money(v, lang):
    s = f"{v:,.2f}"
    if lang == "en":
        return "€" + s
    s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"€ {s}" if lang == "nl" else f"{s} €"


def now_price(d):
    return d["price"]


def esc(s):
    return html.escape(s, quote=True)


# ---------- paths ----------
def page_path(base, *parts):
    """Output file path for a page directory."""
    return os.path.join(OUT, base, *parts, "index.html") if base else os.path.join(OUT, "index.html")


def link(from_dir, to_dir):
    """Relative link between two page dirs ('' = root)."""
    depth = len([p for p in from_dir.split("/") if p])
    up = "../" * depth
    target = (to_dir.strip("/") + "/") if to_dir else ""
    if MODE == "preview":
        return up + target + "index.html"
    return (up + target) or "./"


def asset(from_dir, name):
    depth = len([p for p in from_dir.split("/") if p])
    return "../" * depth + "assets/" + name


def hreflang(sub):
    out = [f'<link rel="alternate" hreflang="{L["hl"]}" href="{SITE}/{L["base"]}/{sub}">' for L in LOCALES if L["base"] in INDEXED]
    out.append(f'<link rel="alternate" hreflang="x-default" href="{SITE}/{sub if False else ""}">')
    return "".join(out)


def head(title, desc, here, lang, canonical, alt="", fragment=False, robots=None, jsonld=None):
    if robots is None:
        # Deal and Story pages live only a few days: keep them out of Google but let it follow their links.
        parts = [x for x in here.split("/") if x]
        short_lived = any(x in ("deal", "s", "d") for x in parts) or (len(parts) >= 2 and parts[-2] == "a")
        robots = "noindex,follow" if (short_lived or not indexed_base(here)) else ""
    tags = ((f'<meta name="robots" content="{robots}">' if robots else "") +
            "".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>' for j in (jsonld or [])) +
            f'<title>{esc(title)}</title>'
            '<meta name="claude:viewport-fit-sides" content="cover">'
            f'<meta name="description" content="{esc(desc)}">'
            f'<link rel="canonical" href="{canonical}">{alt}{FONTS}'
            f'<link rel="stylesheet" href="{asset(here, "style.css")}">'
            f'<link rel="icon" href="{asset(here, "icon.svg")}" type="image/svg+xml"><link rel="icon" href="{asset(here, "favicon-32.png")}" sizes="32x32">'
            f'<link rel="apple-touch-icon" href="{asset(here, "apple-touch-icon.png")}"><meta name="theme-color" content="#ffffff">')
    if fragment:
        return tags
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<meta name="85ee10525fab0db" content="d24239f3f267e4ee4bb152e8f68f2321" />' + tags +
            # Cloudflare Web Analytics (cookieless visitor counts), enabled 2026-12-14
            '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{"token": "241b74bb46284340a87e6e09022560ed"}\'></script>'
            '</head><body>')


def tail(fragment=False):
    return "" if fragment else "</body></html>"


def header(here, L, sub=""):
    def tgt(o):
        return o["base"] + ("/" + sub if sub else "")
    countries = []
    for c in ["nl", "be", "fr", "de"]:
        # keep the visitor's language when the country has it, else the country default
        o = next((x for x in LOCALES if x["country"] == c and L and x["lang"] == L["lang"]), None) or next(x for x in LOCALES if x["base"] == COUNTRY_DEFAULT[c])
        cur = ' aria-current="page"' if L and L["country"] == c else ""
        countries.append(f'<a href="{link(here, tgt(o))}" hreflang="{o["hl"]}"{cur}>{c.upper()}</a>')
    langs = ""
    if L:
        items = []
        for o in [x for x in LOCALES if x["country"] == L["country"]]:
            cur = ' aria-current="page"' if o["base"] == L["base"] else ""
            items.append(f'<a href="{link(here, tgt(o))}" hreflang="{o["hl"]}"{cur}>{LANG_LABEL[o["lang"]]}</a>')
        langs = f'<nav class="langs lang2" aria-label="Language">{"".join(items)}</nav>'
    home = link(here, L["base"]) if L else link(here, "")
    ad = T[L["lang"]]["ad"] if L else "<b>Advertising</b> · contains affiliate links"
    return (f'<header class="bar"><div class="wrap"><a class="logo" href="{home}"><svg class="mark" viewBox="0 0 100 100" aria-hidden="true"><rect width="100" height="100" rx="22" fill="var(--brand)"/><path d="M40 0h20v40h15.5a2.2 2.2 0 0 1 1.7 3.6L51.7 73.4a2.2 2.2 0 0 1-3.4 0L22.8 43.6a2.2 2.2 0 0 1 1.7-3.6H40z" fill="#fff"/></svg><span>Nookaro</span></a>'
            f'<span class="sp"></span><a class="ig" href="https://www.instagram.com/nookaro.deals/" rel="noopener">Instagram</a><nav class="langs" aria-label="Country">{"".join(countries)}</nav>{langs}</div></header>'
            f'<div class="ad">{ad}</div>')


def footer(here, L):
    t = T[L["lang"]] if L else None
    text = t["foot"] if t else "Nookaro earns a small commission when you buy through our links, at no extra cost to you. As an Amazon Associate we earn from qualifying purchases."
    info_lbl = t["info"] if t else "About Nookaro"
    info = link(here, (L["base"] + "/info") if L else "about")
    return (f'<footer><div class="wrap"><p>{text}</p><p>© 2026 Nookaro · deals@nookaro.com</p>'
            f'<nav><a href="{info}">{info_lbl}</a><a href="https://www.instagram.com/nookaro.deals/" rel="noopener">Instagram</a></nav></div></footer>')




def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


# ---------- page builders ----------
def thumb(here, d, cls="thumb"):
    if d.get("image"):
        inner = f'<img src="{asset(here, "deals/" + d["image"])}" alt="{esc(d["name"])}" loading="lazy">'
    else:
        inner = ICONS[d["cat"]]
    num = f'<span class="num">{d["id"]}</span>' if cls == "thumb" else ""
    return f'<div class="{cls}{" photo" if d.get("image") else ""}">{num}{inner}</div>'


PER_STORY = 6
STORY_LBL = {"nl": "Story {k}", "en": "Story {k}", "fr": "Story {k}", "de": "Story {k}"}
STORY_H = {"nl": "Story {k}: deals {a}-{b}", "en": "Story {k}: deals {a}-{b}", "fr": "Story {k} : bons plans {a}-{b}", "de": "Story {k}: Deals {a}-{b}"}


STORIES_PER_DAY = int(os.environ.get("STORIES_PER_DAY") or 0) or None   # None = no limit (every full group of 6)


def story_groups(L):
    # Story k always holds deals with numbers 6k-5..6k; a deal that ended during the day simply drops out of its group.
    n = _DATA.get("story_count", 10**6)
    groups = {}
    for d in deals_for(L):
        k = (d["id"] - 1) // PER_STORY + 1
        if k <= n:
            groups.setdefault(k, []).append(d)
    return sorted(groups.items())[:STORIES_PER_DAY]   # [(Story number, deals)]; NL and BE Stories share one numbering


def story_nav(here, L, cur=0):
    lang, base = L["lang"], L["base"]
    gs = story_groups(L)
    if not gs:
        return ""
    if cur == 0:   # main page: no Story chips, the full list is enough
        return ""
    # Story pages (opened from an Instagram Story link) only get a way back to all deals
    items = [f'<a href="{link(here, base)}">← {CAT_NAME[lang]["all"]}</a>', f'<a aria-current=page>{STORY_LBL[lang].format(k=cur)}</a>']
    return f'<nav class="stories" aria-label="Stories"><div class="wrap">{"".join(items)}</div></nav>'


def build_story(L, k, group):
    lang, t, base = L["lang"], T[L["lang"]], L["base"]
    here = f"{base}/s/{k}"
    cname = COUNTRY_NAME[L["country"]][lang]
    h = STORY_H[lang].format(k=k, a=(k - 1) * PER_STORY + 1, b=k * PER_STORY)
    cards = []
    for i, d in enumerate(group):
        name, col = STORES[d["store"]]
        cards.append(
            f'<a class="deal" style="--s:var({col});--i:{i}" href="{esc(d["story_link"])}" rel="sponsored nofollow noopener" target="_blank">'
            f'{thumb(here, d)}<div class="meta"><span class="store">{t["cond_" + d["condition"]]} · {t["at"].format(s=name)}</span>'
            f'<h2>{esc(d["name"])}</h2><div class="row"><span class="was">{money(d["was"], lang)}</span>'
            f'<span class="now">{money(now_price(d), lang)}</span><span class="off">-{d["off"]}%</span></div>'
            f'<span class="go">{t["view_at"].format(s=name)} →</span></div></a>')
    body = (header(here, L) + story_nav(here, L, k) +
            f'<main class="wrap"><div class="head"><h1>{h}</h1><p class="date">{cname} · {DATE[lang]}</p></div>'
            + (f'<p class="notice">{t["expired"]}</p>' if len(group) < PER_STORY else "") +
            f'<div class="list" id="list">{"".join(cards)}</div>'
            f'<p class="notice">{t["tk_note"].format(d=DATE_SHORT, t=CHECKED)}</p>{join(t)}</main>' + footer(here, L))
    write(page_path(base, "s", str(k)), head(f"{h} · Nookaro {cname}", t["meta"].format(c=cname), here, L["hl"], f"{SITE}/{here}/") + body + tail())


AMZ_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "amazon.json")
AMZ = json.load(open(AMZ_PATH, encoding="utf-8")) if os.path.exists(AMZ_PATH) else None
AMZ_ICON = {"tech": "🎧", "kitchen": "☕", "home": "🏠", "care": "✨", "baby": "🧸", "sport": "🏃", "travel": "🧳", "car": "🚗"}
AMZ_NOTE = "Prijzen en kortingen zie je op Amazon.nl; die tonen wij hier niet. Als Amazon-partner verdienen wij aan kwalificerende aankopen."


def store_key(st):
    return "amazon" if st.startswith("amazon") else st.replace("_be", "")


STORE_LABEL = {"coolblue": "Coolblue", "amazon": "Amazon", "bol": "bol", "joybuy": "Joybuy", "mediamarkt": "MediaMarkt"}


def amz_card(here, d, i):
    # No product photo or price: Amazon only allows those through its API.
    return (f'<a class="deal amz" data-store="amazon" data-cat="{d["cat"]}" data-q="{esc((d["name"] + " " + d["brand"] + " amazon").lower())}" style="--s:var(--amazon);--i:{i}" '
            f'href="{esc(d["link"])}" rel="sponsored nofollow noopener" target="_blank">'
            f'<div class="thumb"><span class="emo">{AMZ_ICON.get(d["cat"], "🛒")}</span><span class="num">A{d["no"]}</span></div>'
            f'<div class="meta"><span class="store">Deal bij Amazon.nl</span><h2>{esc(d["name"])}</h2>'
            f'<p class="hook">{esc(d.get("hook", ""))}</p>'
            f'<span class="go">Bekijk prijs &amp; korting op Amazon.nl →</span></div></a>')


DC_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "daisycon.json")
DC = json.load(open(DC_PATH, encoding="utf-8")) if os.path.exists(DC_PATH) else {"deals": []}
DC_DEALS = [d for d in DC["deals"] if d.get("image") and os.path.exists(os.path.join("data", "img", d["image"]))]


def dc_key(shop):
    return "dc-" + re.sub(r"[^a-z0-9]+", "-", shop.lower()).strip("-")


def dc_card(here, d, i):
    """Daisycon shop deal: photo, prices and the shop's own old price; links straight to the shop (affiliate link)."""
    img = f'<img src="{asset(here, "deals/" + d["image"])}" alt="{esc(d["name"])}" loading="lazy">'
    return (f'<a class="deal" data-store="{dc_key(d["shop"])}" data-cat="{d["cat"]}" data-q="{esc((d["name"] + " " + d["shop"]).lower())}" '
            f'style="--s:var(--daisycon);--i:{i}" href="{esc(d["link"])}" rel="sponsored nofollow noopener" target="_blank">'
            f'<div class="thumb photo"><span class="num">D{d["id"]}</span>{img}</div><div class="meta">'
            f'<span class="store">Aanbieding · bij {esc(d["shop"])}</span><h2>{esc(d["name"])}</h2>'
            f'<div class="row"><span class="was">{money(d["was"], "nl")}</span><span class="now">{money(d["price"], "nl")}</span>'
            f'<span class="off">-{d["off"]}%</span></div><span class="small">Korting t.o.v. de van-prijs bij {esc(d["shop"])}</span></div></a>')


def build_daisycon(L):
    """Story pages for the Daisycon shop Stories: nookaro.com/nl/d/<k>/."""
    if not DC_DEALS or L["lang"] != "nl" or L["country"] != "nl":
        return
    base = L["base"]
    for k in sorted({d["story"] for d in DC_DEALS if d.get("story")}):
        its = [d for d in DC_DEALS if d.get("story") == k]
        here, h = f"{base}/d/{k}", f"{its[0]['shop']} deals"
        back = f'<nav class="stories" aria-label="Stories"><div class="wrap"><a href="{link(here, base)}">← Alle deals</a></div></nav>'
        body = (header(here, L) + back + f'<main class="wrap"><div class="head"><h1>{esc(h)}</h1><p class="date">Nederland · {DATE["nl"]}</p></div>'
                f'<p class="notice">Prijzen uit de productfeed van {esc(its[0]["shop"])}; de actuele prijs zie je in de winkel.</p>'
                f'<div class="list">{"".join(dc_card(here, d, i) for i, d in enumerate(its))}</div></main>' + footer(here, L))
        write(page_path(base, "d", str(k)), head(f"{h} · Nookaro Nederland", f"Deals bij {its[0]['shop']}.", here, L["hl"], f"{SITE}/{here}/") + body + tail())


def build_amazon(L):
    if not AMZ or L["lang"] != "nl" or L["country"] != "nl":
        return
    base, items = L["base"], AMZ["items"]
    st = [it for it in items if it.get("story", True)]
    groups = [st[i:i + PER_STORY] for i in range(0, len(st), PER_STORY)]
    pages = [("a", AMZ.get("title") or "Amazon deals", items)] + [(f"a/{k}", f"Amazon deals · Story {k}", g) for k, g in enumerate(groups, 1)]
    for sub, h, its in pages:
        here = f"{base}/{sub}"
        back = f'<nav class="stories" aria-label="Stories"><div class="wrap"><a href="{link(here, base)}">← Alle deals</a></div></nav>'
        body = (header(here, L) + back + f'<main class="wrap"><div class="head"><h1>{h}</h1><p class="date">Nederland · {DATE["nl"]}</p></div>'
                f'<p class="notice">{AMZ_NOTE}</p><div class="list">{"".join(amz_card(here, d, i) for i, d in enumerate(its))}</div></main>' + footer(here, L))
        write(page_path(base, *sub.split("/")), head(f"{h} · Nookaro Nederland", "Handgekozen deals bij Amazon.nl.", here, L["hl"], f"{SITE}/{here}/") + body + tail())


def build_country(L):
    lang, t, here = L["lang"], T[L["lang"]], L["base"]
    cname = COUNTRY_NAME[L["country"]][lang]
    title = f'{t["title"]} · Nookaro {cname}'
    desc = t["meta"].format(c=cname)
    deals = deals_for(L)
    used = sorted({d["store"] for d in deals})
    legend = "".join(f'<span><i class="dot" style="background:var({STORES[s][1]})"></i>{STORES[s][0]}</span>' for s in used)
    present = ["all"] + [c for c in CATS[1:] if any(d["cat"] == c for d in deals)]
    cats = "".join(f'<button type="button" data-cat="{c}" aria-pressed="{str(c == "all").lower()}">{CAT_NAME[lang][c]}</button>' for c in present)
    cards = []
    for i, d in enumerate(deals):
        name, col = STORES[d["store"]]
        cards.append(
            f'<a class="deal" data-store="{store_key(d["store"])}" data-cat="{d["cat"]}" data-q="{search_text(d)}" style="--s:var({col});--i:{i}" href="{link(here, here + "/deal/" + str(d["id"]))}">'
            f'{thumb(here, d)}<div class="meta">'
            f'<span class="store">{t["cond_" + d["condition"]]} · {t["at"].format(s=name)}</span>'
            f'<h2>{esc(d["name"])}</h2><div class="row"><span class="was">{money(d["was"], lang)}</span>'
            f'<span class="now">{money(now_price(d), lang)}</span><span class="off">-{d["off"]}%</span></div>'
            f'<span class="small">{t["checked"].format(t=CHECKED)}</span></div></a>')
    dcs = DC_DEALS if (L["country"] == "nl" and lang == "nl") else []
    cards += [dc_card(here, d, len(cards) + i) for i, d in enumerate(dcs)]
    for shop in sorted({d["shop"] for d in dcs}):
        STORE_LABEL[dc_key(shop)] = shop
    if dcs:
        legend += '<span><i class="dot" style="background:var(--daisycon)"></i>Meer winkels</span>'
    amz = AMZ["items"] if (AMZ and L["country"] == "nl" and lang == "nl") else []
    cards += [amz_card(here, d, len(cards) + i) for i, d in enumerate(amz)]
    if amz:
        legend += '<span><i class="dot" style="background:var(--amazon)"></i>Amazon.nl</span>'
    stores = [k for k in ["coolblue", "amazon", "bol", "joybuy", "mediamarkt"] if any(store_key(d["store"]) == k for d in deals) or (k == "amazon" and amz)]
    stores += sorted({dc_key(d["shop"]) for d in dcs})
    present = ["all"] + [c for c in CATS[1:] if any(d["cat"] == c for d in deals) or any(d["cat"] == c for d in amz) or any(d["cat"] == c for d in dcs)]
    cats = "".join(f'<button type="button" data-cat="{c}" aria-pressed="{str(c == "all").lower()}">{"Alle categorieën" if c == "all" and lang == "nl" else CAT_NAME[lang][c]}</button>' for c in present)
    # 2026-12-15 redesign (direction C): shops as Instagram-style story circles
    def bubble(k, label, pressed):
        short = "N" if k == "all" else "".join(w[0] for w in re.split(r"[\s-]+", label) if w)[:2].upper() if " " in label or "-" in label else label[:2].upper()
        return (f'<button type="button" class="bubble" data-store="{k}" aria-pressed="{pressed}">'
                f'<span class="ring" aria-hidden="true"><span class="bub">{esc(short)}</span></span><span class="lbl">{esc(label)}</span></button>')
    shops = bubble("all", CAT_NAME[lang]["all"], "true") + "".join(bubble(k, STORE_LABEL[k], "false") for k in stores)
    if deals or amz or dcs:
        top = (f'<form class="search" role="search" onsubmit="return false"><label class="sr" for="q">{SEARCH[lang][2]}</label>'
               f'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>'
               f'<input id="q" type="search" name="q" placeholder="{SEARCH[lang][0]}" autocomplete="off" enterkeyhint="search"></form>'
               f'<div class="legend">{legend}</div><p class="notice">{t["tk_note"].format(d=DATE_SHORT, t=CHECKED)}</p>'
               f'<p class="small" style="margin:0 0 12px">{t["expired"]}</p>'
               f'<p class="notice" id="empty" hidden></p><div class="list" id="list">{"".join(cards)}</div>')
        catnav = (f'<nav class="shops" aria-label="Winkels"><div class="wrap">{shops}</div></nav>'
                  f'<nav class="cats" aria-label="{CAT_NAME[lang]["all"]}"><div class="wrap">{cats}</div></nav>')
    else:
        top, catnav = f'<p class="notice">{t["none"]}</p>', ""
    body = (header(here, L) + story_nav(here, L) + catnav +
            f'<main class="wrap"><div class="head"><h1>{t["title"]}</h1><p class="date">{cname} · {DATE[lang]} · <span id="count">{t["deals_n"].format(n=len(deals) + len(amz) + len(dcs))}</span></p></div>'
            f'{top}{landing_links(here, L, landing_pages(L)) if lang == "nl" else ""}{join(t)}</main>' + footer(here, L))
    script = ('<script>(function(){var bs=document.querySelectorAll(".cats button[data-cat]"),ss=document.querySelectorAll(".shops button[data-store]"),cs=document.querySelectorAll(".deal"),c=document.getElementById("count"),'
              'q=document.getElementById("q"),e=document.getElementById("empty"),f=' + json.dumps(t["deals_n"]) + ',nf=' + json.dumps(SEARCH[lang][1]) + ',k="all",st="all";'
              'function norm(x){return (x||"").toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g,"")}'
              'function run(){var w=q?norm(q.value).split(/\\s+/).filter(Boolean):[],n=0;cs.forEach(function(d){var t=norm(d.dataset.q);'
              'var s=(k==="all"||d.dataset.cat===k)&&(st==="all"||d.dataset.store===st)&&w.every(function(x){return t.indexOf(x)>-1});d.hidden=!s;if(s)n++});'
              'if(c)c.textContent=f.replace("{n}",n);if(e){e.hidden=n>0||!w.length;e.textContent=nf.replace("{q}",q.value.trim())}}'
              'bs.forEach(function(b){b.addEventListener("click",function(){k=b.dataset.cat;bs.forEach(function(x){x.setAttribute("aria-pressed",x===b)});run()})});'
              'ss.forEach(function(b){b.addEventListener("click",function(){st=b.dataset.store;ss.forEach(function(x){x.setAttribute("aria-pressed",x===b)});run()})});'
              'var u=new URLSearchParams(location.search),sp=u.get("store");if(sp){ss.forEach(function(x){if(x.dataset.store===sp){st=sp;ss.forEach(function(y){y.setAttribute("aria-pressed",y===x)})}})}'
              'if(q){var p=u.get("q");if(p){q.value=p}q.addEventListener("input",run)}run()})();</script>')
    write(page_path(here), head(title, desc, here, L["hl"], f"{SITE}/{here}/", hreflang("")) + body + script + tail())


def join(t):
    return (f'<section class="join"><h2>{t["join_h"]}</h2><p>{t["join_p"]}</p>'
            f'<div><span class="btn" aria-disabled="true">{t["join_b"]}</span></div></section>')


def build_deal(L, d):
    wl = T[L["lang"]]["was_lbl" if d.get("kind", "tk") == "tk" else "was_lbl_new"]
    lang, t, base = L["lang"], T[L["lang"]], L["base"]
    here = f"{base}/deal/{d['id']}"
    cname = COUNTRY_NAME[L["country"]][lang]
    sname, col = STORES[d["store"]]
    save = t["save"].format(v=money(d["was"] - d["price"], lang))
    body = (header(here, L, f"deal/{d['id']}") + f'<main class="wrap"><a class="back" href="{link(here, base)}">{t["back"]}</a>'
            f'<article class="detail" style="--s:var({col})"><span class="store">{t["cond_" + d["condition"]]} · {CAT_NAME[lang][d["cat"]]}</span>'
            f'<h1>{esc(d["name"])}</h1><p class="small" style="margin:0">{t["checked_full"].format(d=DATE_SHORT, t=CHECKED)} · {t["ad"]}</p>'
            f'{thumb(here, d, "hero")}<div class="row"><span class="was" title="{wl}">{money(d["was"], lang)}</span>'
            f'<span class="now">{money(now_price(d), lang)}</span><span class="off">-{d["off"]}%</span><span class="small">{wl}: {money(d["was"], lang)} · {save}</span></div>'
            f'<div class="stores"><a class="st best" href="{esc(d["link"])}" rel="sponsored nofollow noopener" target="_blank">'
            f'<span class="nm"><i class="dot" style="background:var({col})"></i>{sname}</span>'
            f'<span class="pr">{money(now_price(d), lang)}</span><span class="go">{t["view_at"].format(s=sname)}</span></a></div>'
            f'<p class="notice" style="margin:0">{t["tk_note"].format(d=DATE_SHORT, t=CHECKED)}</p></article>'
            f'{join(t)}</main>' + footer(here, L))
    title = f'{d["name"]} -{d["off"]}% · Nookaro {cname}'
    write(page_path(base, "deal", str(d["id"])), head(title, t["meta"].format(c=cname), here, L["hl"], f"{SITE}/{here}/", hreflang(f"deal/{d['id']}/")) + body + tail())


def build_info(L):
    lang, t, base = L["lang"], T[L["lang"]], L["base"]
    here = f"{base}/info"
    cname = COUNTRY_NAME[L["country"]][lang]
    secs = "".join(f"<h2>{h}</h2><p>{p.format(c=cname)}</p>" if h not in ("Contact", "Kontakt") else
                   f'<h2>{h}</h2><p><a href="mailto:{p}">{p}</a></p>' for h, p in INFO[lang])
    ch, cp = COMPANY[lang]
    secs += f"<h2>{ch}</h2><p>{cp.format(ez=EZ)}</p>"
    body = (header(here, L, "info") + f'<main class="wrap"><a class="back" href="{link(here, base)}">{t["back"]}</a>'
            f'<article class="prose"><h1 style="margin-bottom:8px">{t["info"]}</h1>{secs}</article></main>' + footer(here, L))
    write(page_path(base, "info"), head(f'{t["info"]} · Nookaro', t["meta"].format(c=cname), here, L["hl"], f"{SITE}/{here}/", hreflang("info/")) + body + tail())


def build_root():
    here = ""
    frag = MODE == "preview"
    cards = []
    for L in LOCALES:
        lang = L["lang"]
        c = COUNTRY_NAME[L["country"]]
        if L["lang"] == "en":
            continue
        sub = {"nl": "Nederlands · Coolblue, Expert, HEMA, Amazon.nl & meer", "be": "Nederlands · Coolblue",
               "be/fr": "Français · Coolblue", "fr": "Français · bientôt",
               "de": "Deutsch · demnächst"}[L["base"]]
        nm = c["en"] + (" (Dutch)" if L["base"] == "be" else " (French)" if L["base"] == "be/fr" else "")
        en = next(x for x in LOCALES if x["country"] == L["country"] and x["lang"] == "en")
        cards.append(f'<div class="country" data-hl="{L["hl"]}"><a href="{link(here, L["base"])}"><b>{nm}</b><span>{sub}</span></a>'
                     f'<a class="en" href="{link(here, en["base"])}" hreflang="{en["hl"]}">In English →</a></div>')
    body = (header(here, None) + '<main class="wrap"><section class="hero-root"><div class="hero-text"><h1>Today\'s best deals, straight from the store.</h1>'
            '<p>Nookaro picks real deals from big online shops every day and links you straight to the store. Pick your country to see today\'s deals.</p></div>'
            '<div class="stage" aria-hidden="true"><div class="cube"><div class="face front"><svg class="big" viewBox="0 0 100 100" aria-hidden="true"><rect width="100" height="100" rx="22" fill="var(--brand)"/><path d="M40 0h20v40h15.5a2.2 2.2 0 0 1 1.7 3.6L51.7 73.4a2.2 2.2 0 0 1-3.4 0L22.8 43.6a2.2 2.2 0 0 1 1.7-3.6H40z" fill="#fff"/></svg></div><div class="face side"></div><div class="face bottom"></div></div>'
            '<div class="tag t1"><s>€89,99</s> <b>€44,99</b></div><div class="tag t2">-50%</div><div class="tag t3"><b>-38%</b> Coolblue</div><div class="shadow"></div></div></section>'
            f'<div class="countries">{"".join(cards)}</div>'
            '<div class="steps"><div><b>Real store prices</b><p>Prices and discounts come straight from the store\'s own product data.</p></div>'
            '<div><b>One tap to the store</b><p>Every deal links straight to the product page at the store.</p></div>'
            '<div><b>Daily on Instagram</b><p>The best deals in our Instagram Stories, full list here.</p></div></div></main>' + footer(here, None))
    script = ('<script>(function(){var l=(navigator.language||"").toLowerCase(),m=l.indexOf("nl-be")===0?"nl-BE":l.indexOf("fr-be")===0?"fr-BE":'
              'l.indexOf("nl")===0?"nl-NL":l.indexOf("fr")===0?"fr-FR":l.indexOf("de")===0?"de-DE":"";if(!m)return;'
              'var a=document.querySelector(\'.country[data-hl="\'+m+\'"]\');if(a)a.classList.add("suggest")})();</script>')
    alt = "".join(f'<link rel="alternate" hreflang="{L["hl"]}" href="{SITE}/{L["base"]}/">' for L in LOCALES if L["base"] in INDEXED) + f'<link rel="alternate" hreflang="x-default" href="{SITE}/">'
    desc = "Nookaro: every day the best checked deals and sales in the Netherlands and Belgium, from Coolblue, Expert, HEMA, Amazon.nl and more."
    site_ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "Nookaro", "url": f"{SITE}/"},
               {"@context": "https://schema.org", "@type": "Organization", "name": "Nookaro", "url": f"{SITE}/", "logo": f"{SITE}/assets/apple-touch-icon.png",
                "email": "deals@nookaro.com", "sameAs": ["https://www.instagram.com/nookaro.deals/"]}]
    write(page_path(""), head("Nookaro · daily deals Netherlands & Belgium", desc, here, "en", f"{SITE}/", alt, fragment=frag, jsonld=site_ld) + body + script + tail(frag))
    # English about page
    here = "about"
    body = (header(here, None) + f'<main class="wrap"><a class="back" href="{link(here, "")}">← Nookaro</a><article class="prose"><h1>About Nookaro</h1>'
            '<h2>What Nookaro is</h2><p>Nookaro collects the best daily deals from large online shops in the Netherlands, Belgium, France and Germany, posts them on Instagram and lists them here with current prices.</p>'
            '<h2>How we pick deals</h2><p>Every day we pick deals from our partner stores\' own product data. A discount is always shown against a reference price from the store itself. We are building our own price history so we can also check discounts over 30 days. Expired deals are removed.</p>'
            '<h2>Affiliate links</h2><p>Store links are affiliate links. If you buy through one, Nookaro earns a small commission from the store at no extra cost to you. As an Amazon Associate we earn from qualifying purchases.</p>'
            '<h2>Privacy</h2><p>This site sets no Nookaro tracking cookies and collects no personal data. We count visits anonymously with Cloudflare Web Analytics (no cookies, no visitor profiles). Stores you click through to may set cookies to credit the sale to Nookaro; their privacy policies apply. Price alerts are stored only in your own browser.</p>'
            f'<h2>Company</h2><p>{COMPANY["en"][1].format(ez=EZ)}</p>'
            '<h2>Contact</h2><p><a href="mailto:deals@nookaro.com">deals@nookaro.com</a></p></article></main>' + footer(here, None))
    write(page_path("about"), head("About Nookaro", desc, here, "en", f"{SITE}/about/") + body + tail())


def build_404():
    nl = next(L for L in LOCALES if L["base"] == "nl")
    topics = "".join(f'<a href="/nl/{slug}/">{esc(h1)}</a>' for slug, h1, _, _ in landing_pages(nl))
    body = (header("", None) + '<main class="wrap"><section class="hero-root"><h1>Deze deal is afgelopen.</h1><p>Deals zijn snel weg. Bekijk de deals van vandaag of kies een categorie. '
            '<span lang="en">This deal has ended; pick your country for today\'s list.</span></p></section>'
            f'<nav class="topics" aria-label="Aanbiedingen"><h2>Aanbiedingen van vandaag</h2><div><a href="/nl/">Alle deals Nederland</a><a href="/be/">Alle deals België</a>{topics}</div></nav>'
            '<div class="countries">' + "".join(f'<a class="country" href="/{L["base"]}/"><b>{L["label"]}</b><span>{COUNTRY_NAME[L["country"]]["en"]}</span></a>' for L in LOCALES if L["lang"] != "en")
            + '</div></main>')
    import re
    page = head("Deal afgelopen · Nookaro", "Deze deal is afgelopen.", "", "nl", f"{SITE}/", robots="noindex") + body + tail()
    page = re.sub(r'href="(?!https?:|/|#|mailto:)([^"]*)"', lambda m: 'href="/' + (m.group(1) if m.group(1) != "./" else "") + '"', page)
    write(os.path.join(OUT, "404.html"), page)



# ---------- evergreen landing pages for Google (2026-12-14) ----------
# Fixed addresses (/nl/televisie-aanbiedingen/, /nl/expert-aanbiedingen/ ...) that are refilled every day with
# today's deals, so they can build up a ranking in Google while individual deal pages come and go.
TOPICS = [  # slug, h1, intro, regex on the product name
    ("televisie-aanbiedingen", "Televisie aanbiedingen",
     "De beste tv-deals van vandaag: OLED, QLED en MiniLED televisies met echte korting, plus tweedekans-tv's die door de winkel zijn gecontroleerd.",
     r"\btv\b|televisie|\boled\b|qled|miniled|smart tv"),
    ("robotstofzuiger-aanbiedingen", "Robotstofzuiger aanbiedingen",
     "Robotstofzuigers en dweilrobots in de aanbieding. We tonen alleen deals met een duidelijke korting ten opzichte van de prijs bij de winkel zelf.",
     r"robotstofzuiger|robot ?vacuum|robot stofzuiger|dweilrobot|stofzuigerrobot"),
    ("stofzuiger-aanbiedingen", "Stofzuiger aanbiedingen",
     "Steelstofzuigers, sledestofzuigers en kruimeldieven met korting, elke dag bijgewerkt.",
     r"(?<!robot)(?<!robot )stofzuiger(?!robot)|steelstofzuiger|kruimeldief"),
    ("koptelefoon-aanbiedingen", "Koptelefoon aanbiedingen",
     "Koptelefoons, oordopjes en headsets met korting: noise cancelling, draadloos en sport.",
     r"koptelefoon|hoofdtelefoon|oordopjes|earbuds|headphones?|airpods|in-ear|over-ear|headset"),
    ("speaker-aanbiedingen", "Speaker en soundbar aanbiedingen",
     "Bluetooth speakers, wifi speakers en soundbars in de aanbieding, van Sonos en JBL tot Teufel.",
     r"speaker|soundbar|luidspreker|subwoofer|cinebar|boombox"),
    ("laptop-aanbiedingen", "Laptop aanbiedingen",
     "Laptops, MacBooks en Chromebooks met korting, inclusief tweedekans-laptops met garantie.",
     r"laptop|notebook|macbook|chromebook"),
    ("smartphone-aanbiedingen", "Smartphone aanbiedingen",
     "Smartphones zonder abonnement met korting: iPhone, Samsung Galaxy, Google Pixel en meer.",
     r"smartphone|iphone|galaxy [asz]\d|galaxy z|pixel \d|\bmobiele telefoon"),
    ("tablet-aanbiedingen", "Tablet aanbiedingen",
     "iPads, Samsung tablets en e-readers in de aanbieding.",
     r"\btablet|\bipad|galaxy tab|e-reader|kindle|kobo"),
    ("witgoed-aanbiedingen", "Witgoed aanbiedingen",
     "Wasmachines, drogers, vaatwassers en koelkasten met korting. Tweedekans-witgoed is vaak flink goedkoper.",
     r"wasmachine|wasdroger|warmtepompdroger|(?<!haar)droger|vaatwasser|koelkast|vriezer|koel-vries|was-droog"),
    ("koffiemachine-aanbiedingen", "Koffiemachine aanbiedingen",
     "Espressomachines, volautomaten en koffiepadmachines in de aanbieding.",
     r"koffie|espresso|senseo|nespresso|dolce gusto|volautomaat|cappuccino"),
    ("airfryer-aanbiedingen", "Airfryer aanbiedingen",
     "Airfryers en heteluchtfriteuses met korting, van compact tot XXL.",
     r"airfryer|heteluchtfriteuse|air fryer"),
    ("keukenapparaten-aanbiedingen", "Keukenapparaten aanbiedingen",
     "Ovens, magnetrons, blenders, keukenmachines en meer keukenapparaten met korting.",
     r"\boven|magnetron|blender|keukenmachine|staafmixer|waterkoker|kookplaat|inductie|afzuigkap|foodprocessor"),
    ("smartwatch-aanbiedingen", "Smartwatch aanbiedingen",
     "Smartwatches en sporthorloges in de aanbieding: Apple Watch, Garmin, Samsung en meer.",
     r"smartwatch|apple watch|galaxy watch|garmin|sporthorloge|fitness ?tracker"),
    ("gaming-aanbiedingen", "Gaming aanbiedingen",
     "Consoles, controllers, gaming headsets en gaming stoelen met korting.",
     r"playstation|\bps5\b|xbox|nintendo|switch 2|gaming|controller"),
    ("camera-drone-aanbiedingen", "Camera en drone aanbiedingen",
     "Camera's, actioncams en drones in de aanbieding.",
     r"camera|drone|\bdji\b|gopro|quadcopter|systeemcamera|spiegelreflex"),
    ("kleding-aanbiedingen", "Kleding aanbiedingen",
     "Jassen, truien, vesten en sportkleding met korting bij HEMA, Donnay en meer.",
     r"jas\b|jassen|trui\b|truien|vest\b|broek|jurk|jumpsuit|sportkleding|shirt|sokken|pyjama|blouse"),
]
SHOP_PAGES = [  # slug, shop name, intro, filter(kind, deal)
    ("coolblue-aanbiedingen", "Coolblue aanbiedingen",
     "De beste Coolblue aanbiedingen en dagdeals van vandaag, met de korting ten opzichte van de van-prijs bij Coolblue.",
     lambda k, d: k == "cb" and d.get("kind") in ("new", "dag")),
    ("coolblue-tweedekans", "Coolblue Tweedekans",
     "Tweedekans-producten van Coolblue: teruggestuurde of uitgepakte producten, gecontroleerd door Coolblue en met garantie. De korting is ten opzichte van de nieuwprijs.",
     lambda k, d: k == "cb" and d.get("kind") == "tk"),
    ("expert-aanbiedingen", "Expert aanbiedingen",
     "Folderaanbiedingen en dagdeals van Expert: tv's, witgoed, audio en meer met korting.",
     lambda k, d: k == "dc" and d["shop"] == "Expert"),
    ("hema-aanbiedingen", "HEMA aanbiedingen",
     "HEMA aanbiedingen van vandaag: kleding, wonen en meer met minstens 20% korting.",
     lambda k, d: k == "dc" and d["shop"] == "HEMA"),
    ("teufel-aanbiedingen", "Teufel aanbiedingen",
     "Teufel speakers, soundbars en koptelefoons in de aanbieding.",
     lambda k, d: k == "dc" and d["shop"] == "Teufel"),
    ("donnay-aanbiedingen", "Donnay aanbiedingen",
     "Donnay sportkleding en schoenen met korting.",
     lambda k, d: k == "dc" and d["shop"] == "Donnay"),
    ("mijn-hummeltje-aanbiedingen", "Mijn Hummeltje aanbiedingen",
     "Babyspullen en kinderartikelen van Mijn Hummeltje in de aanbieding.",
     lambda k, d: k == "dc" and d["shop"] == "Mijn Hummeltje"),
    ("drone-aanbiedingen", "Drone aanbiedingen bij Quadcopter-shop",
     "Drones en accessoires van Quadcopter-shop met korting.",
     lambda k, d: k == "dc" and d["shop"] == "Quadcopter-shop"),
]
LANDING_CAP = 60
ACCESSORY = re.compile(r"standaard|beugel|kabel|afstandsbediening|hoes|case\b|oplaadetui|screenprotector|houder|adapter|filter|accessoire|schraper", re.I)


def cb_card(here, L, d, i):
    """Coolblue deal on a landing page: links straight to the store."""
    t, lang = T[L["lang"]], L["lang"]
    name, col = STORES[d["store"]]
    return (f'<a class="deal" style="--s:var({col});--i:{i}" href="{esc(d["link"])}" rel="sponsored nofollow noopener" target="_blank">'
            f'{thumb(here, d)}<div class="meta"><span class="store">{t["cond_" + d["condition"]]} · {t["at"].format(s=name)}</span>'
            f'<h2>{esc(d["name"])}</h2><div class="row"><span class="was">{money(d["was"], lang)}</span>'
            f'<span class="now">{money(now_price(d), lang)}</span><span class="off">-{d["off"]}%</span></div>'
            f'<span class="go">{t["view_at"].format(s=name)} →</span></div></a>')


def landing_pool(L):
    """[(kind, deal)] for a country: Coolblue deals, plus the other NL shops on the Dutch site."""
    pool = [("cb", d) for d in deals_for(L)]
    if L["country"] == "nl":
        pool += [("dc", d) for d in DC_DEALS]
    return pool


def landing_pages(L):
    """[(slug, h1, intro, items)] for the Dutch-language sites; every page is built even on a day without deals."""
    if L["lang"] != "nl":
        return []
    pool = landing_pool(L)
    pages = []
    for slug, h1, intro, rx in TOPICS:
        r = re.compile(rx, re.I)
        pages.append((slug, h1, intro, [x for x in pool if r.search(x[1]["name"]) and not ACCESSORY.search(x[1]["name"])]))
    for slug, h1, intro, f in SHOP_PAGES:
        if L["country"] == "be" and slug != "coolblue-aanbiedingen":
            continue
        pages.append((slug, h1, intro, [x for x in pool if f(*x)]))
    for c in CATS[1:]:
        cn = CAT_NAME["nl"][c]
        pages.append((f"{slugify_nl(cn)}-aanbiedingen", f"{cn} aanbiedingen",
                      f"Alle deals in de categorie {cn.lower()} van vandaag op één plek.", [x for x in pool if x[1]["cat"] == c]))
    return pages


def slugify_nl(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("&", "en")).strip("-")


def landing_links(here, L, pages, cur=""):
    items = [f'<a href="{link(here, L["base"] + "/" + slug)}">{esc(h1)}</a>' for slug, h1, _, its in pages if slug != cur]
    return f'<nav class="topics" aria-label="Meer aanbiedingen"><h2>Meer aanbiedingen</h2><div>{"".join(items)}</div></nav>'


def build_landing(L):
    pages = landing_pages(L)
    cname = COUNTRY_NAME[L["country"]]["nl"]
    for slug, h1, intro, items in pages:
        here = f'{L["base"]}/{slug}'
        items = sorted(items, key=lambda x: -x[1]["off"])[:LANDING_CAP]
        cards = [re.sub(r'<span class="num">[^<]*</span>', "", cb_card(here, L, d, i) if k == "cb" else dc_card(here, d, i))
                 for i, (k, d) in enumerate(items)]   # no Story numbers on these pages
        if cards:
            lst = f'<div class="list">{"".join(cards)}</div>'
        else:
            lst = (f'<p class="notice">Vandaag hebben we hier geen deals die door onze controle komen. Bekijk '
                   f'<a href="{link(here, L["base"])}">alle deals van vandaag</a> of kom morgen terug.</p>')
        best = max((d["off"] for _, d in items), default=0)
        faq = (f'<section class="prose faq"><h2>Hoe kiest Nookaro deze {esc(h1.lower())}?</h2>'
               f'<p>Elke dag halen we de actuele prijzen uit de productgegevens van onze partnerwinkels. We tonen alleen producten met minstens 20% korting '
               f'(of een tweedekans-product met duidelijke korting op de nieuwprijs), op voorraad en met een echte foto. Verlopen deals verdwijnen automatisch.</p>'
               f'<h2>Klopt de prijs nog?</h2><p>Prijzen zijn gecontroleerd op {DATE["nl"]}. Winkels passen prijzen soms tijdens de dag aan; de prijs in de winkel geldt.</p>'
               f'<h2>Verdient Nookaro hieraan?</h2><p>Ja, als je via onze link koopt krijgen wij een kleine commissie van de winkel. Jij betaalt niets extra.</p></section>')
        crumbs = f'<a class="back" href="{link(here, L["base"])}">← Alle deals in {cname}</a>'
        body = (header(here, L) + f'<main class="wrap">{crumbs}<div class="head"><h1>{esc(h1)}</h1>'
                f'<p class="date">{cname} · {DATE["nl"]} · {len(items)} deals{f" · tot -{best}%" if best else ""}</p></div>'
                f'<p class="lead">{esc(intro)}</p>{lst}{landing_links(here, L, pages, slug)}{faq}</main>' + footer(here, L))
        offers = [{"@type": "ListItem", "position": i + 1, "item": {
            "@type": "Product", "name": d["name"],
            **({"image": f'{SITE}/assets/deals/{d["image"]}'} if d.get("image") else {}),
            **({"brand": {"@type": "Brand", "name": d["brand"]}} if d.get("brand") else {}),
            "offers": {"@type": "Offer", "price": f'{d["price"]:.2f}', "priceCurrency": "EUR", "url": d["link"],
                       "availability": "https://schema.org/InStock",
                       "itemCondition": "https://schema.org/UsedCondition" if d.get("kind") == "tk" else "https://schema.org/NewCondition"}}}
            for i, (k, d) in enumerate(items[:20])]
        ld = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": f"Deals {cname}", "item": f'{SITE}/{L["base"]}/'},
                  {"@type": "ListItem", "position": 2, "name": h1, "item": f"{SITE}/{here}/"}]}]
        if offers:
            ld.append({"@context": "https://schema.org", "@type": "ItemList", "name": h1, "itemListElement": offers})
        title = f"{h1} van vandaag{f' tot -{best}%' if best else ''} · Nookaro {cname}"
        desc = f"{intro} Elke dag bijgewerkt: {DATE['nl']}."
        # A page without deals today stays online (its address never changes) but is kept out of Google until it has deals again.
        write(page_path(L["base"], slug), head(title, desc, here, L["hl"], f"{SITE}/{here}/", jsonld=ld,
                                                robots=None if items else "noindex,follow") + body + tail())
    return [slug for slug, _, _, items in pages if items]


LANDING = {}

if __name__ == "__main__":
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(os.path.join(OUT, "assets"))
    for f in ["style.css", "icon.svg", "favicon-32.png", "apple-touch-icon.png"]:
        shutil.copy(os.path.join("src", f), os.path.join(OUT, "assets", f))
    os.makedirs(os.path.join(OUT, "assets", "deals"))
    for d in DEALS:
        if d.get("image"):
            shutil.copy(os.path.join("data", "img", d["image"]), os.path.join(OUT, "assets", "deals", d["image"]))
    for d in DC_DEALS:
        shutil.copy(os.path.join("data", "img", d["image"]), os.path.join(OUT, "assets", "deals", d["image"]))
    for L in LOCALES:
        build_country(L)
        build_info(L)
        for d in deals_for(L):
            build_deal(L, d)
        for k, g in story_groups(L):
            build_story(L, k, g)
        build_amazon(L)
        build_daisycon(L)
        LANDING[L["base"]] = build_landing(L)
    build_root()
    if MODE == "prod":
        build_404()
        write(os.path.join(OUT, "robots.txt"), "User-agent: *\nAllow: /\nDisallow: /stories/\nSitemap: https://nookaro.com/sitemap.xml\n")
        # Only pages that keep their address (deal and Story pages come and go and are noindex).
        urls = ["/", "/about/"] + [f"/{L['base']}/{s}" for L in LOCALES if L["base"] in INDEXED
                                   for s in ["", "info/"] + [f"{x}/" for x in LANDING.get(L["base"], [])]]
        today = _D.isoformat()
        write(os.path.join(OUT, "sitemap.xml"), '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
              + "".join(f"<url><loc>{SITE}{u}</loc>{'' if u.endswith('info/') or u == '/about/' else f'<lastmod>{today}</lastmod>'}</url>" for u in urls) + "</urlset>")
    n = sum(len(f) for _, _, f in os.walk(OUT))
    print(OUT, "files:", n)
