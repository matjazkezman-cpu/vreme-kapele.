"""Zasebne gradnje, pri katerih so avtomatska vrata pogosta: gradbena dovoljenja, začetki gradnje in uporabna dovoljenja (PIS)
ter predhodni okoljski postopki (gov.si), kjer je naveden investitor. Fizičnih oseb ne shranjuje."""
import datetime as D, html, json, os, re, sys, time, unicodedata, urllib.parse as P, urllib.request as U
OUT, PIS = "_site/narocila/zasebni.json", "https://pis.eprostor.gov.si/pis-ua-jv"
OKO = "https://www.gov.si/podrocja/okolje-in-prostor/okolje/okoljske-presoje/predhodni-postopek/"
NAZAJ, STRAN, PODROBNO, PREMOR = 365, 100, 150, 1.5
now = D.datetime.now(D.timezone.utc)
MEJA = (now - D.timedelta(days=NAZAJ)).strftime("%Y-%m-%d")
cl = lambda s: re.sub(r"\s+", " ", unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode()).strip().lower()

def beri(u, poskusi=3):
    for i in range(poskusi):
        try:
            r = U.urlopen(U.Request(u, headers={"User-Agent": "narocila-vrata (github.com/matjazkezman-cpu)", "Accept": "application/json,text/html"}), timeout=60)
            t = r.read().decode("utf-8", "replace"); time.sleep(PREMOR); return t
        except Exception as e:
            if i == poskusi - 1: raise
            time.sleep(10 * (i + 1))

ISKANO = ["trgovsk", "trgovin", "nakupoval", "lidl", "hofer", "spar", "mercator", "eurospin", "supernova", "hotel", "terme", "wellness", "poslovn", "pisarn", "banka",
          "avtosalon", "salon", "bencinsk", "klinik", "ambulant", "lekarn", "starejš", "oskrbovan", "restavracij", "skladišč", "logisti", "proizvodn", "industrijsk", "garažna hiša", "fitnes"]
# vrsta: (vzorec, 3 = avtomatska vrata so pri takih stavbah običajna, 2 = pogosta, 1 = možna, večinoma industrijska vrata)
VRSTE = [("trgovina", 3, r"trgovsk|trgovin|nakupoval|supermarket|hipermarket|\blidl|\bhofer|\bspar\b|interspar|mercator|eurospin|supernova|\btc\b|\bdm\b|outlet"),
         ("hotel", 3, r"hotel|\bterme\b|wellness|zdravilisc"),
         ("zdravje", 3, r"klinik|ambulant|lekarn|zdravstven|starejs|oskrbovan|starostnik"),
         ("poslovno", 2, r"poslovn|pisarn|\bbanka|\bbanke|avtosalon|avto ?salon|salon|bencinsk|restavracij|garazna hisa|fitnes"),
         ("industrija", 1, r"skladisc|logisti|proizvodn|industrijsk|\bhal[aeo]\b")]
VEN = re.compile(r"nezahtevn|enostaven|(?<!vec)(?<!poslovno )(?<!poslovno-)stanovanjsk\w* (?:his|stavb|objekt)|enostanovanjsk|kmetij|krm[aeo]\b|pridelk|\bsen[oa]\b|silos|hlev|drv|sekanc|gozdarsk|vinograd|zidanic|\blop[ae]\b|"
                 r"vodovod|kanalizac|cistiln|plinovod|elektro|kablovod|daljnovod|transformator|\btp\b|\bmost\b|\bcest[aei]\b|kolesarsk|plocnik|krozisc|oporn\w* zid|soncn\w* elektrarn|fotovolt|bazn\w* postaj|vrtin|"
                 r"odstranit|rusit|legaliz|masazn|veterinar|garaz\w* za|domnev\w* (?:o )?izdan|stopnisc|\blov\w* dom|cebeln|ograj|potok|sanacij\w* obal|kotlovnic|biomas|za zival|sotor|delavski dom|pumptrack|\w* v (?:tri |dva |vec )?(?:apartma|vecstanovanj|pisarn)|stanovanjsk\w* namembnost\w* pros")
JAVNO = re.compile(r"obcin|\bsol[aeo]\b|solsk|\bos\b|gimnazij|vrtec|vrtc|zdravstven\w* dom|\bzd\b|bolnis|\bukc\b|\bub\b|univerz|fakultet|gasil|knjiznic|dijask|ministrstv|policij|vojas|sodisc|javn|kulturn\w* dom|zapor|univerzitetn")
OSEBA = re.compile(r"\b(?:investitor\w*|lastnik\w*|vlagatelj\w*|za)\s*:?\s+[A-ZČŠŽ][a-zčšžćđ]+\s+[A-ZČŠŽ][a-zčšžćđ]+(?:ič|ić|ec|ar|ak|ik|nik|šek|man|er)\b")
FAZE = {2: "dovoljenje", 3: "zgrajeno", 6: "gradnja"}

def vrsta(t):
    t = cl(t)
    return next(((v, m) for v, m, r in VRSTE if re.search(r, t)), (None, 0))

def jedro(t):
    """Ime projekta brez uradnih besed: iz več aktov za isti projekt nastane ena kartica."""
    t = re.sub(r"\s+", " ", re.sub(r"\((?:staro )?[^)]*(?:UE\d+|ZGO)[^)]*\)", " ", t or "")).strip(" -–:.,\"")
    u = (r"^(?:U\s+-|UD\s*[-–:]|GD\s*[-–:]|(?:zahteva|vloga|izdaja|prijava)\s+(?:za\s+)?(?:izdajo?\s+|spremembo\s+|sprememb[eo]\s+)?(?:delnega\s+)?(?:UD|GD|(?:uporabn|gradben)\w*\s+dovoljenj\w*)?|"
         r"(?:začetka|začetek|pričetka|pričetek)\s+(?:gradnje|del)|(?:delno\s+)?(?:uporabn|gradben)\w*\s+dovoljenj\w*|(?:brez|s)\s+tehničn\w+\s+pregled\w*|(?:za\s+)?(?:projekt|objekt|gradnjo|novogradnjo)\s+(?=[\"»])|za\s)[\s\-–:.,]*")
    t = re.sub(r"\s*,?\s*(?:na (?:zemljišč\w*|parcel\w*)\s*(?:s|z)?\s*)?(?:na )?parc\. ?št\..*$", "", t) or t
    t = re.sub(r"\s*\.? ?\bGP ?\d+.*$|(?<=[a-zčšžA-ZČŠŽ])[Dd]ne \d.*$|\bDne \d+\. ?\d+\. ?\d{4}.*$|\s*-\s*domneva\b.*$", "", t, flags=0)
    u = u.replace("^(?:", r"^(?:(?:sprememb[aeo]|podaljšanje|dopolnitev)(?: in dopolnitev)? (?:gradbenega|uporabnega) dovoljenja(?: za)?|domneva\b|gradnj[ao] novega objekta|(?:G|O|NG|UE)\s+-\s|", 1)
    for _ in range(8):
        n = re.sub(u, "", t, flags=re.I).strip(" -–:.,\"")
        if n == t or len(n) < 8: break
        t = n
    t = re.sub(r"[\s\-–:.,]*(?:(?:uporabno|gradbeno) dovoljenje.*|- ?GP ?\d+.*)$", "", t, flags=re.I) or t
    if len(t) > 12 and sum(c.isupper() for c in t) > .7 * sum(c.isalpha() for c in t): t = t[0] + t[1:].lower()
    return (t[:1].upper() + t[1:])[:220]

SPLOSNO = set("poslovni poslovna poslovno poslovne poslovnega prostor prostora prostori prostorov objekt objekta stavba stavbe skladisce skladisca skladiscna skladiscni skladiscno proizvodni proizvodna proizvodno industrijski industrijska trgovski trgovska trgovsko hala hale dela del sprememba spremembo namembnosti prizidek prizidava rekonstrukcija novogradnja gradnja gradnjo dozidava stanovanjski stanovanjska stanovanjsko in z s za v k iz ter obstojecega wellness ambulanta hotel gostinski lokal".split())
def kraji(n, a):
    """Imena krajev, ki so v zbirki z malo, dobijo veliko začetnico."""
    for w in set(re.findall(r"[A-ZČŠŽ][a-zčšž]{3,}", f"{a.get('ue') or ''} {a.get('ko') or ''}")): n = re.sub(rf"\b{w.lower()}\b", w, n)
    return n

def kraj(ko, ue):
    ko = re.sub(r"(?<= )(V|Na|Ob|Pri|Pod|Vas|Mesto|Dol|Vrh|Polje|Gora|Selo|Goricah)(?= |$)", lambda m: m[0].lower() if m[0] not in ("Goricah", "Gora") else m[0], ko or "")
    return ko if cl(ko) == cl(ue) else ", ".join(x for x in (ko, ue) if x)

def datum(ms): return D.datetime.fromtimestamp(ms / 1000, D.timezone(D.timedelta(hours=1))).strftime("%Y-%m-%d") if ms else None

def dovoljenja(star):
    videni, napak = {}, 0
    for t in ISKANO:
        for s in range(8):
            try:
                j = json.loads(beri(f"{PIS}/ua/ajax_search_all.json?" + P.urlencode({"term": t, "limit": 1000, "orderBy": "id", "reverseSorting": "true", "offset": s * STRAN, "pageSize": STRAN, "advancedSearch": "false"})))
            except Exception as e:
                napak += 1; print(f"::warning::PIS {t}: {e!r}"); break
            L, novi = j.get("list") or [], 0
            for q in L:
                leto = re.search(r"/(20\d\d)(?:-|$)", q.get("stevilkaZadeve") or ""); d = datum(q.get("datumIzdaje") or q.get("datumPravnomocnosti"))
                svez = d >= MEJA if d else bool(leto and int(leto[1]) >= now.year)
                novi += svez
                if svez and q.get("vrstaUAId") in FAZE and q.get("naziv") and (q.get("isGreen") or not d): videni[q["id"]] = {**q, "d": d}
            if len(L) < STRAN / 2 or novi < 3: break
    if napak > len(ISKANO) / 3 or len(videni) < 20: raise ValueError(f"PIS: preveč napak ({napak}) ali premalo podatkov ({len(videni)})")
    izb = []
    for i, q in videni.items():
        n, (v, m) = q["naziv"], vrsta(q["naziv"])
        if not v or VEN.search(cl(n)) or JAVNO.search(cl(n)) or OSEBA.search(n): continue
        izb.append((i, q, v, m))
    print("PIS: svežih", len(videni), "izbranih", len(izb))
    izb.sort(key=lambda x: (-x[3], -x[0])); prej = {a["id"]: a for z in star.get("projekti", []) for a in z.get("akti", [])}; ostane, akti = PODROBNO, []
    for i, q, v, m in izb:
        a = {"id": i, "f": FAZE[q["vrstaUAId"]], "d": q["d"], "t": q["naziv"], "ue": re.sub(r"^UE ", "", q.get("upravniOrgan") or ""), "v": v, "m": m, "st": q.get("stevilkaZadeve")}
        a["ue"] = "" if re.match(r"Ministrstvo", a["ue"]) else a["ue"]
        s = prej.get(i)
        if s and s.get("p") and (s.get("d") or a["d"]): a.update(ko=s.get("ko"), p=1, d=a["d"] or s.get("d"))
        elif ostane > 0:
            ostane -= 1
            try:
                k = json.loads(beri(f"{PIS}/ua/parcele.json?id={i}")); a["ko"] = next((x["katastrskaObcina"].title() for x in k if x.get("katastrskaObcina")), None)
                if not a["d"]:
                    h = re.sub(r"<[^>]+>", " ", html.unescape(beri(f"{PIS}/upravni-akt.html?id={i}")))
                    g = re.search(r"Datum prijave začetka gradnje\s+(\d\d)\.(\d\d)\.(\d{4})", h) or re.search(r"Datum vloge\s+(\d\d)\.(\d\d)\.(\d{4})", h); a["d"] = f"{g[3]}-{g[2]}-{g[1]}" if g else None
                a["p"] = 1
            except Exception as e: print(f"::warning::akt {i}: {e!r}")
        akti.append(a)
    P2 = {}
    for a in akti:
        if a["d"] and a["d"] < MEJA: continue
        n = jedro(a["t"]); b = re.findall(r"[a-z0-9]+", cl(re.split(r"\s+-\s+prostor|, faza|\bfaza\b", n, flags=re.I)[0])); k = (a["ue"], " ".join(b[:6]) + (f" {a['st']}" if not set(b) - SPLOSNO else ""))
        z = P2.setdefault(k, {"naslov": kraji(n, a), "akti": []}); z["akti"].append(a)
    out = []
    for (ue, _), z in P2.items():
        A = sorted(z["akti"], key=lambda a: (a["d"] or "", a["id"]), reverse=True); f = [a["f"] for a in A]; z1 = A[0]; i = f"Z{min(a['id'] for a in A)}"
        out.append({"id": i, "jn": i, "skupina": "zasebno", "vir": "pis", "naslov": z["naslov"], "vrsta": z1["v"], "moznost": z1["m"],
                    "faza": "zgrajeno" if "zgrajeno" in f else "gradnja" if "gradnja" in f else "dovoljenje", "objava": z1["d"] or "", "kraj": kraj(z1.get("ko"), ue),
                    "akti": [{k: a.get(k) for k in ("id", "f", "d", "p", "ko", "st")} for a in A[:8]], "url": f"{PIS}/upravni-akt.html?id={z1['id']}"})
    return out

FIRMA = re.compile(r"d\. ?o\. ?o|d\. ?d\.|\bdd\b|\bdoo\b|d\. ?n\. ?o|k\. ?d\.|gmbh|\bag\b|s\. ?r\. ?l|z\. ?o\. ?o|zadrug|\bse\b", re.I)
def okolje():
    out, prazno = [], 0
    for s in range(0, 600, 10):
        h = beri(OKO + f"?start={s}"); V = re.findall(r"<tr>(.*?)</tr>", h[h.find("<tbody"):h.find("</tbody")], re.S)
        if not V: break
        for r in V:
            c = {k: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", v))).strip() for k, v in re.findall(r'data-key="([^"]+)">(.*?)</td>', r, re.S)}
            g = re.match(r"(\d+)\. ?(\d+)\. ?(\d{4})", c.get("Datum objave", "")); d = f"{g[3]}-{int(g[2]):02}-{int(g[1]):02}" if g else ""
            n, inv = c.get("Poseg", ""), c.get("Naziv", ""); v, m = vrsta(n)
            if not v and re.search(r"G\.II\.1\.1", c.get("Oznaka posega", "")) and re.search(r"poslov|stavb|objekt|center|kompleks|garaz|park", cl(n)): v, m = "poslovno", 2
            if d < (now - D.timedelta(days=2 * NAZAJ)).strftime("%Y-%m-%d") or not v or not FIRMA.search(inv) or JAVNO.search(cl(n + " " + inv)) or re.search(r"kanaliz|vodovod|cest[ae]\b|kamnolom|rib|farm|hlev|namakal|cistiln", cl(n)): continue
            f = re.search(r'href="(/assets/[^"]+\.pdf)"', r); u = re.search(r'href="(/podrocja/[^"]+)"', r)
            i = "O" + format(sum(ord(x) * 131 ** k for k, x in enumerate((n + inv)[:60])) % 16 ** 8, "x")
            out.append({"id": i, "jn": i, "skupina": "zasebno", "vir": "okolje", "naslov": n[:220], "vrsta": v, "moznost": m, "faza": "nacrt", "objava": d, "investitor": inv[:140], "naslovInv": c.get("Naslov", "")[:120], "kraj": "",
                        "pdf": "https://www.gov.si" + f[1] if f else None, "url": "https://www.gov.si" + u[1] if u else OKO})
        if f"start={s + 10}" not in h: break
    if len(out) < 5: raise ValueError(f"okoljski seznam: le {len(out)} projektov")
    print("Okolje:", len(out)); return out

def main():
    try: star = json.load(open(OUT, encoding="utf-8"))
    except Exception: star = {}
    vsi, viri = [], []
    for ime, vir, fn in (("Zbirka gradbenih dovoljenj", "pis", lambda: dovoljenja(star)), ("Okoljski postopki", "okolje", okolje)):
        try: L = fn(); viri.append([ime, 1])
        except Exception as e: print(f"::warning::{ime}: {e!r}"); L = [z for z in star.get("projekti", []) if z["vir"] == vir]; viri.append([ime, 0])
        vsi += L
    if not vsi: raise SystemExit("::error::Zasebni: ni podatkov")
    vsi.sort(key=lambda z: z["objava"], reverse=True); os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"cas": int(time.time()), "viri": viri, "projekti": vsi}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    from collections import Counter
    print("Zasebni:", len(vsi), Counter((z["vir"], z["faza"]) for z in vsi), Counter(z["vrsta"] for z in vsi))
    if "--izpis" in sys.argv:
        for z in vsi: print("Z", z["objava"], z["faza"][:5], z["vrsta"][:6], z["kraj"][:26], "|", z["naslov"][:105], "|", z.get("investitor", ""), len(z.get("akti", [])))
if __name__ == "__main__": main()
