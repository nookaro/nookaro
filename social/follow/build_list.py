import csv
NL = {
"Webwinkel / winkelketen": ["Coolblue","bol","MediaMarkt Nederland","Amazon.nl","Wehkamp","HEMA","Action","Blokker","Xenos","Kruidvat","Etos","Trekpleister","Zeeman","Wibra","Big Bazar","Flying Tiger Copenhagen NL","Dille & Kamille","Søstrene Grene NL","IKEA Nederland","Kwantum","Leen Bakker","Jysk NL","Fonq","Home24 NL","Otto NL","Lidl Nederland","Aldi Nederland","Albert Heijn","Jumbo","Plus supermarkt","Dirk van den Broek","Vomar","Hoogvliet","DekaMarkt","Picnic","Ochama","Megekko","Alternate NL","Azerty","Belsimpel","Mobiel.nl","Expert","EP Electronic Partner","Bax-shop","Proshop NL","Joybuy","Refurbished.nl","Swappie NL","Forza Refurbished","reBuy NL","Dutch-Plaza","DGM Outlet","Tweakers Pricewatch","Prenatal","Babypark","Baby-Dump","Intertoys","Bart Smit","Toychamp","Lobbes","Decathlon NL","Intersport NL","Perry Sport","Bever","Aktiesport","Plutosport","Sportshop.com","Zalando NL","About You NL","Omoda","Sacha","Van Haren","Nelson Schoenen","Scapino","Primark NL","H&M Nederland","C&A Nederland","WE Fashion","Hunkemöller","JD Sports NL","Snipes NL","Douglas NL","ICI Paris XL NL","Rituals","Lookfantastic NL","Holland & Barrett NL","De Tuinen","Vitaminstore","Medpets","Zooplus NL","Pets Place","Jumper","Discus","Gamma","Karwei","Praxis","Hornbach NL","Hubo NL","Intratuin","Tuinmeubelshop","DeubaXXL NL","OfficeCity","Sanitair Online","ROBBshop","Kieskeurig","Beslist.nl","Vergelijk.nl","Marktplaats","Vinted NL","2dehands"],
"Merk: elektronica & tech": ["Philips Nederland","Samsung Nederland","LG Nederland","Sony Nederland","TCL Nederland","Hisense Nederland","Xiaomi Nederland","Lenovo Nederland","HP Nederland","ASUS Nederland","Acer Nederland","Dell Nederland","Logitech","JBL Nederland","Bose","Sonos","Bang & Olufsen","Bowers & Wilkins","Garmin Nederland","Fitbit","Canon Nederland","Nikon Nederland","DJI","GoPro","TP-Link Nederland","Eufy","Ring","Google Nederland","Philips Hue","Anker / Soundcore","EcoFlow NL","Roborock","Ecovacs","Dreame","Nintendo Nederland","PlayStation NL","Xbox NL","Fairphone","Tweakers","Bright","Androidworld","iCulture","WANT"],
"Merk: huishouden & keuken": ["Ninja Kitchen NL","Tefal Nederland","Rowenta","Moulinex","Krups","De'Longhi","Kenwood","KitchenAid","Smeg","Princess","Inventum","Bosch Home Nederland","Siemens Home","Miele Nederland","AEG Nederland","Electrolux","Dyson Nederland","Shark","Vileda","Brabantia","BK Cookware","WMF","Le Creuset","Nespresso Nederland","Senseo","Douwe Egberts","Jura","Sage Appliances","Coway","Pro Breeze","Venta","Tempur","Auping","Emma Matras","Swiss Sense"],
"Merk: verzorging, sport & kids": ["Oral-B","Braun","Philips Personal Care","Remington","BaByliss","Ghd","Nivea","Dove","L'Oréal Paris","Garnier","Kiko Milano","HairLust","Myprotein NL","Body & Fit","XXL Nutrition","Adidas","Nike","Puma","Asics","New Balance","Lego","Playmobil","Mattel","Hasbro","Maxi-Cosi","Joolz","Bugaboo","Pampers","Nutrilon"],
"Deals, besparen & consumentenmedia": ["Pepper.com NL","Kortingscode.nl","Actiepagina","Aanbiedingen.nl (folders)","Reclamefolder.nl","Bonusbaas","Nibud","Consumentenbond","Radar (AVROTROS)","Kassa (BNNVARA)","Geld.nl","Wijzer in geldzaken","Bespaarbazen","Black Friday Nederland","Groupon NL","Social Deal","Zoom.nl","Hardware.info","Kieskeurig","NU.nl","AD.nl","RTL Nieuws","Metro Nederland","Telegraaf","LINDA.","Libelle","Margriet","Ouders van Nu","Wonen Landelijke Stijl","vtwonen"],
}
BE = {
"België: winkels & merken": ["Coolblue België","MediaMarkt België","Vanden Borre","Krëfel","Fnac België","Bol.com België","Amazon België","Colruyt","Delhaize","Carrefour België","Aldi België","Lidl België","Albert Heijn België","Kruidvat België","ICI Paris XL België","Di","Brico","Hubo België","Gamma België","Dreamland","Maxi Toys","Standaard Boekhandel","Club","JBC","Torfs","AS Adventure","Decathlon België","Intersport België","Action België","Zeeman België","HEMA België","Ikea België","Casa","Euroshop","Wibra België","Proxis","2dehands.be","Pepper België","Test Aankoop","Het Nieuwsblad","HLN","Het Laatste Nieuws Shopping","Dag Allemaal","Flair","Libelle België","Feeling","Story","Vlaamse Bespaarders","Kortingscode.be","Promobutler","Folders.be","Spaargids","Myshopi","Shoppa","Vente-Exclusive"],
}
rows=[]
for d,lands in ((NL,"NL"),(BE,"BE")):
    for cat,names in d.items():
        for n in dict.fromkeys(names):
            rows.append([n,cat,lands])
seen=set(); out=[]
for r in rows:
    if r[0] in seen: continue
    seen.add(r[0]); out.append(r)
nl=[r for r in out if r[2]=="NL"]; be=[r for r in out if r[2]=="BE"]
# interleave ~4 NL : 1 BE, 30 per day
mix=[];i=j=0
while i<len(nl) or j<len(be):
    for _ in range(4):
        if i<len(nl): mix.append(nl[i]); i+=1
    if j<len(be): mix.append(be[j]); j+=1
with open("follow-list.csv","w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["Dag","Naam (zoek in Instagram)","Categorie","Land","Gevolgd"])
    for k,r in enumerate(mix): w.writerow([k//30+1,r[0],r[1],r[2],"FALSE"])
print(len(mix),len(nl),len(be),round(len(nl)/len(mix)*100),"% NL", "days",(len(mix)-1)//30+1)
