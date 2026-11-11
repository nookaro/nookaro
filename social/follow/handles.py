import csv, json
H = {"bol":"bol","MediaMarkt Nederland":"mediamarktnl","Wehkamp":"wehkamp","HEMA":"hema","Blokker":"blokker","Kruidvat":"kruidvat","Etos":"etos",
"IKEA Nederland":"ikeanederland","Albert Heijn":"albertheijn","Jumbo":"jumbosupermarkten","Picnic":"picnic","Zalando NL":"zalando","Rituals":"rituals",
"Philips Nederland":"philips","Logitech":"logitech","Bose":"bose","Sonos":"sonos","Bang & Olufsen":"bangolufsen","DJI":"djiglobal","GoPro":"gopro",
"Garmin Nederland":"garmin","PlayStation NL":"playstation","Xbox NL":"xbox","Fairphone":"fairphone","Dyson Nederland":"dyson","Smeg":"smeg",
"Le Creuset":"lecreuset","Brabantia":"brabantia","Nespresso Nederland":"nespresso","Auping":"auping","Braun":"braun","Nivea":"nivea","Dove":"dove",
"L'Oréal Paris":"lorealparis","Garnier":"garnier","Adidas":"adidas","Nike":"nike","Puma":"puma","Asics":"asics","New Balance":"newbalance","Lego":"lego",
"Playmobil":"playmobil","Mattel":"mattel","Hasbro":"hasbro","Bugaboo":"bugaboo","RTL Nieuws":"rtlnieuws","vtwonen":"vtwonen","Consumentenbond":"consumentenbond",
"Groupon NL":"groupon","Delhaize":"delhaize","Vinted NL":"vinted","Marktplaats":"marktplaats","Primark NL":"primark","H&M Nederland":"hm","Snipes NL":"snipes",
"Hunkemöller":"hunkemoller","Fonq":"fonq","Swappie NL":"swappie","Sage Appliances":"sageappliances","Miele Nederland":"miele","Ghd":"ghdhair",
"Maxi-Cosi":"maxicosi","Pampers":"pampers","Fitbit":"fitbit","Ring":"ring","Philips Hue":"philipshue","Roborock":"roborock","Ecovacs":"ecovacs",
"Dreame":"dreametech","Eufy":"eufy","Canon Nederland":"canon","Nikon Nederland":"nikon","Jura":"jura","Krups":"krups","De'Longhi":"delonghi",
"KitchenAid":"kitchenaid","Tefal Nederland":"tefal","Rowenta":"rowenta","Moulinex":"moulinex","Electrolux":"electrolux","Vileda":"vileda","WMF":"wmf",
"Shark":"sharkhome","Tempur":"tempur","Myprotein NL":"myprotein","Remington":"remington","BaByliss":"babyliss","Oral-B":"oralb","Kiko Milano":"kikomilano"}
def link(name,row):
    h=H.get(name)
    if h: return f'=HYPERLINK("https://www.instagram.com/{h}/","@{h}")'
    return f'=HYPERLINK("https://google.com/search?q="&SUBSTITUTE(SUBSTITUTE(C{row},"&","%26")," ","+")&"+instagram","zoek →")'
r=list(csv.reader(open('follow-list.csv',encoding='utf-8')))[1:]
r[136][1]="Coolblue Tweedekans"  # replaced 2dehands NL
d1=[[link(x[1],i+2)] for i,x in enumerate(r[:150])]
rest=[[False,int(x[0]),x[1],link(x[1],i+152),x[2],x[3]] for i,x in enumerate(r[150:])]
json.dump(d1,open('d1.json','w'),ensure_ascii=False); json.dump(rest,open('rest.json','w'),ensure_ascii=False)
print(sum(1 for x in r if x[1] in H),"known handles")
