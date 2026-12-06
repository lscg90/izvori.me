"""Traži vijesti o vodi preko Google News RSS-a i upisuje ih u vijesti.json."""
import json, re, datetime as dt, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

# True: jasna vijest "voda je ispravna" sama boji mapu zeleno. False: čeka potvrdu.
AUTO_ISPRAVNA = True
# Linkovi vijesti o ispravnosti koje si ručno provjerio.
POTVRDJENO = []
SAJTOVI = ("cdm.me", "vijesti.me", "rtcg.me", "antenam.net", "portalanalitika.me", "rtnk.me",
           "radiorozaje.me", "tvpljevlja.me", "rtvbudva.me", "standard.co.me", "borba.me",
           "adria.tv", "dan.co.me", "mondo.me", "gradski.me", "volimdanilovgrad.me", "cetinjskilist.com")
UPITI = ["voda za piće Crna Gora", "voda prokuvati Crna Gora", "zamućena voda vodovod",
         "voda sa Mareze", "voda nije za piće", "voda ispravna za piće vodovod"]
OPSTINE = {
 "Tuzi": r"Tuz(?:i|ima)", "Zeta": r"Golubov\w*", "Gusinje": r"Gusinj\w*", "Petnjica": r"Petnjic\w*",
 "Podgorica": r"Podgoric\w*|Marez\w*", "Danilovgrad": r"Danilovgrad\w*", "Nikšić": r"Nikši[ćc]\w*",
 "Bar": r"Bar(?:u|a)?", "Budva": r"Budv\w*|Petrov(?:cu|ac)", "Kotor": r"Kotor\w*", "Tivat": r"Tiv(?:at|tu|ta)",
 "Ulcinj": r"Ulcinj\w*", "Herceg Novi": r"Herceg[ -]?[Nn]ov\w*", "Cetinje": r"Cetinj\w*",
 "Kolašin": r"Kolašin\w*", "Rožaje": r"Rožaj\w*", "Bijelo Polje": r"Bijel\w+ Polj\w*",
 "Berane": r"Beran\w*", "Pljevlja": r"Pljevlj\w*", "Plav": r"Plav(?:u|a)?", "Mojkovac": r"Mojkov\w*",
 "Andrijevica": r"Andrijevi\w*", "Plužine": r"Plužin\w*", "Šavnik": r"Šavni\w*", "Žabljak": r"Žabljak\w*"}

# Naslov o ispravnosti sa ovim riječima nije dovoljno jasan za zelenu boju
NEJASNO = r"\b(nije|nisu|nijesu|još|uskoro|očekuj\w*|čeka\w*|biće|bit će|kada|kad|dok|osim|dio|dijel\w*|djelimičn\w*|naselj\w*|sel[ou]|možda|navodno|tvrdi\w*)\b"

def ocijeni(naslov):
    t = naslov.lower()
    if not re.search(r"\bvod[aeiu]\b|vodom|vodovod", t): return None
    if "?" in t or "demant" in t: return None
    if re.search(r"ni (nakon |poslije )?prokuva|ni prokuvan", t): return "no"
    if "prokuva" in t: return "boil"
    if re.search(r"nije (za piće|ispravn|bezbj)|neispravn|ne (piti|koristiti|preporučuje)", t): return "no"
    if "zamuć" in t or "mutnoć" in t: return "info"
    if re.search(r"ispravn|bezbjedn", t): return "mozda" if re.search(NEJASNO, t) else "ok"
    return None

def obradi(xml):
    for it in ET.fromstring(xml).iter("item"):
        src = it.find("source")
        if src is None: continue
        host = urllib.parse.urlparse(src.get("url", "")).netloc.removeprefix("www.")
        if host not in SAJTOVI: continue
        naslov = it.findtext("title", "").rsplit(" - ", 1)[0]
        s = ocijeni(naslov)
        if not s: continue
        url = it.findtext("link", "")
        if s == "ok" and not AUTO_ISPRAVNA and url not in POTVRDJENO: s = "mozda"
        datum = parsedate_to_datetime(it.findtext("pubDate")).date().isoformat()
        for ime, uzorak in OPSTINE.items():
            if re.search(rf"\b(?:{uzorak})\b", naslov):
                yield {"opstina": ime, "d": datum, "s": s, "t": naslov, "src": src.text, "url": url}

def main():
    try:
        stare = {(x["opstina"], x["url"]): x for x in json.load(open("vijesti.json", encoding="utf-8"))["stavke"]}
    except FileNotFoundError:
        stare = {}
    uspjelo = 0
    for upit in UPITI:
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": upit + " when:14d", "hl": "sr-Latn", "gl": "ME", "ceid": "ME:sr-Latn"})
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 izvori.me"})
            for x in obradi(urllib.request.urlopen(req, timeout=30).read()):
                stare[(x["opstina"], x["url"])] = x
            uspjelo += 1
        except Exception as e:
            print("Greška:", upit, e)
    if not uspjelo: raise SystemExit("Nijedan upit nije uspio; vijesti.json nije mijenjan.")
    for x in stare.values():
        # ranije sačuvane "na čekanju" stavke ponovo se ocjenjuju
        if x["s"] == "mozda" and (x["url"] in POTVRDJENO or (AUTO_ISPRAVNA and ocijeni(x["t"]) == "ok")):
            x["s"] = "ok"
    json.dump({"provjereno": dt.datetime.now(dt.timezone.utc).isoformat(),
               "stavke": sorted(stare.values(), key=lambda x: x["d"], reverse=True)},
              open("vijesti.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Ukupno stavki:", len(stare))

if __name__ == "__main__":
    main()
