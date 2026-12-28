"""Zbere javna naročila za avtomatska vrata in visoke gradnje v Sloveniji.
Vir: Javne informacije Slovenije – portal javnih naročil (CC BY 4.0, podatki.gov.si/dataset/api-pjn) in strani naročnikov.
Omejitve portala: največ 1000 neuspešnih in 10.000 uspešnih zahtev v 30 minutah, branje največ dvakrat na dan."""
import datetime as D, html, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
import popisi
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
OUT, TZ = "_site/narocila/", ZoneInfo("Europe/Ljubljana")
API = "https://www.enarocanje.si/api/"
ZACETEK = 1302057                    # zadnja znana objava ob izdelavi (24. 12. 2026)
NAPAK, URE, NAZAJ = 850, 11, 184     # varna meja neuspešnih zahtev na branje, ure med branji, dni v preteklost
STRANI = [("Splošna bolnišnica Celje", "https://www.sb-celje.si/o-bolnišnici/javne-objave-in-javna-naročila/evidenčna-naročila/")]
now = lambda: D.datetime.now(TZ).replace(tzinfo=None)

# ---------- Razvrščanje ----------
def cisto(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c)))
VR = r"\bvrat(?:a|i|ih|om|ami|mi)?\b"
VRSTA = r"(?:avtomat\w*|samodejn\w*|drsn\w*|vrtljiv\w*|karusel\w*|teleskopsk\w*|hermetic\w*|hitrotekoc\w*|hitr\w+ rol\w*|sekcijsk\w*|dvizn\w*|garazn\w*|industrijsk\w*|rolo|nihajn\w*|pozarn\w*|protipozarn\w*|evakuacijsk\w*)"
AVTO = re.compile(r"(?:avtomatsk\w*|samodejn\w*|drsn\w*|vrtljiv\w*|karusel\w*|teleskopsk\w*|hermetic\w*)(?: [\w,\-/]+){0,4} " + VR[2:] + r"|" + VR + r"(?: [\w,\-/]+){0,3} (?:avtomatsk\w*|na senzor\w*|s pogonom)|pogon\w* (?:\w+ ){0,4}" + VR[2:] + r"|avtomatik\w* (?:za )?(?:\w+ )?" + VR[2:])
B = r"(?:[ ,;:()/\-]+[\w,.\-/]+){0,5}[ ,;:()/\-]+"
POSEBNA = re.compile(VRSTA + r"(?: [\w,\-/]+){0,4} " + VR[2:])
# »vrat« je tudi del telesa: sama beseda šteje le ob gradbenem ali vzdrževalnem pomenu
SPLOSNA = re.compile(r"\bvrata\b|\bvrati\b|\bvratih\b|\b(?:vhodn\w*|notranj\w*|lesen\w*|kovinsk\w*|steklen\w*|balkonsk\w*|zunanj\w*|servisiranj\w*|vzdrzevanj\w*|popravil\w*|montaz\w*|vgradnj\w*|dobav\w*|menjav\w*|zamenjav\w*|nabav\w*|oken(?: in)?)(?: [\w,\-/]+){0,4} vrat\b")
TELO = re.compile(r"opornic\w* za vrat\b|vratn\w+ (?:opornic|hrbtenic|kirurg)|hladilnik\w*|omar\w*|\bvrat(?:a|u)? in glav|glav\w* in vrat")
ZAPORN = re.compile(r"zapornic\w*|rolet\w*|ramp\w* (?:za|na) (?:vhod|parkir)")
VZDRZ = re.compile(r"vzdrzev\w*|servis\w*|popravil\w*|pregled\w*")
GRAD = re.compile(r"gradnj\w*|novogradnj\w*|prizid\w*|dozid\w*|nadzid\w*|prenov\w*|rekonstrukcij\w*|adaptacij\w*|obnov\w*|sanacij\w*|\bgoi\b|izgradnj\w*|preureditev|ureditev prostorov|energetsk\w+ sanacij|investicijsk\w+ vzdrzev\w*")
VISOK = [("Bolnišnica ali zdravstvo", r"bolnisnic\w*|zdravstven\w* (?:dom|postaj)\w*|klinik\w*|klinicn\w* cent\w*|urgentn\w*|ambulant\w*|operacijsk\w*|lekarn\w*"),
         ("Dom za starejše", r"dom\w* (?:za )?(?:starejs\w*|starostnik\w*|upokojenc\w*)|dom\w* starejsih|\bdso\b|socialno ?varstven\w*|varstven\w*[ -]delovn\w*"),
         ("Trgovina ali promet", r"trgovsk\w*|nakupovaln\w*|letalisc\w*|zelezniska postaj\w*|avtobusn\w+ postaj\w*|potnisk\w+ (?:terminal|cent)\w*")]
SREDNJE = [("Šola ali vrtec", r"\bsol\w*|osnovn\w+ sol\w*|\bos\b|vrt(?:ec|ca|cu|cev|ci|cih)\b|fakultet\w*|gimnazij\w*|dijask\w+ dom\w*|studentsk\w+ dom\w*|univerz\w*"),
           ("Javna stavba", r"upravn\w+ (?:stavb|zgradb|enot|center|prostor)\w*|poslovn\w+ (?:stavb|objekt|prostor)\w*|obcinsk\w+ stavb\w*|knjiznic\w*|muzej\w*|galerij\w*|kulturn\w+ (?:dom|cent)\w*|sportn\w+ (?:dvoran|objekt|cent)\w*|telovadnic\w*|hotel\w*|sodisc\w*|policijsk\w+ postaj\w*|gasilsk\w+ (?:dom|cent)\w*|medgeneracijsk\w*|vecnamensk\w+ (?:dom|objekt|dvoran)\w*|zapor\w*|vojasnic\w*")]
NIZKA = re.compile(r"\bcest\w*|kanalizacij\w*|vodovod\w*|\bmost(?:u|ov|a|ovi)?\b|plocnik\w*|kolesarsk\w*|krozisc\w*|cistiln\w+ naprav\w*|brezin\w*|plaz(?:u|ov)?\b|daljnovod\w*|kablovod\w*|vodotok\w*|javn\w+ pot\w*|obrocn\w+|plinovod\w*|igrisc\w*|razsvetljav\w*")

def razvrsti(naslov, opis, cpv, vrsta, narocnik=""):
    """Vrne (skupina, stopnja 1-3, razlogi) ali None. vrsta: 1 storitve, 2 blago, 3 gradnje."""
    n, t = cisto(naslov), cisto(naslov + " . " + opis)
    r, v = [], TELO.sub(" ", t)
    cv = any(re.match(r"442212|4422121|44221[23]|4542113|45421100|42961\d{2}", c) for c in cpv)
    if AVTO.search(v):
        r.append("V objavi so avtomatska ali drsna vrata"); s = 3
    elif POSEBNA.search(v):
        r.append("V objavi so posebna vrata (požarna, dvižna, industrijska)"); s = 3
    elif SPLOSNA.search(v) and not re.search(r"hladilnik|omar", n):
        r.append("V objavi so vrata"); s = 2
    elif re.search(r"stavbn\w+ pohistv\w*", v):
        r.append("Stavbno pohištvo, vrata so lahko del naročila"); s = 1
    elif cv:
        r.append("Uradna oznaka naročila je za vrata"); s = 2
    elif ZAPORN.search(v) and VZDRZ.search(v):
        r.append("Zapornice, sorodno delo"); s = 1
    else:
        s = 0
    if s and (s > 1 or not (vrsta == 3 and GRAD.search(t))):
        if VZDRZ.search(t): r.append("Vzdrževanje ali servis")
        # velika gradnja, kjer so vrata omenjena v opisu, ostane med gradnjami z najvišjo stopnjo
        if vrsta == 3 and any(c.startswith("4521") for c in cpv) and not SPLOSNA.search(TELO.sub(" ", n)) and not POSEBNA.search(n):
            return "gradnje", 3, r
        return "vrata", s, r
    stavba = any(re.match(r"4521[0-5]", c) for c in cpv)
    if vrsta == 3 or stavba:
        for st, sez in ((3, VISOK), (2, SREDNJE)):
            for ime, vz in sez:
                if re.search(vz, t + " . " + cisto(narocnik)) and (stavba or GRAD.search(t)):
                    if NIZKA.search(n) and not stavba: return None
                    return "gradnje", st, [ime] + (["Uradna oznaka: gradnja stavb"] if stavba else [])
        if stavba and not NIZKA.search(n):
            return "gradnje", 1, ["Uradna oznaka: gradnja stavb"]
    if any(re.match(r"507[0-9]{2}", c) for c in cpv) and re.search(r"stavb|objekt|prostor|zgradb", t) and vrsta == 1:
        return "vrata", 1, ["Vzdrževanje stavb, vrata so lahko del naročila"]
    return None

# ---------- Portal ----------
st = {"napak": 0, "ok": 0}
def odpri(u, cas=20, meja=8_000_000):
    u = urllib.parse.quote(u, safe=":/?&=%,()|×")
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "vreme-kapele narocila (GitHub Actions)", "Accept": "*/*"}), timeout=cas) as r:
        b = r.read(meja + 1)
    if len(b) > meja: raise ValueError("prevelika datoteka")
    return b
neznano, NEUSP, TEMPO, ZADNJA = {}, [], [1.0], [0.0]      # sekunde med zahtevami na portal; ob zavrnitvi upočasnimo
def pocakaj():
    d = ZADNJA[0] + TEMPO[0] - time.time()
    if d > 0: time.sleep(d)
    ZADNJA[0] = time.time()
def obrazec(i, znova=1):
    """Objava, 'osnutek' (preverimo pozneje), 'ni' (ne obstaja) ali None ob napaki omrežja."""
    koda = 200
    try:
        pocakaj()
        try: b = odpri(API + f"obrazec/objava/obrazecGet?id={i}"); st["ok"] += 1
        except urllib.error.HTTPError as e:
            st["napak"] += 1; NEUSP.append(time.time()); koda = e.code; g = e.headers.get("retry-after") or ""; st["cakaj"] = min(300, int(g) + 1) if g.isdigit() else 60; b = e.read(100000)
        j = json.loads(b)
        if j.get("id"): return j
        s = " ".join(x.get("message") or "" for x in j.get("ruleViolations") or [])
        if "spremenjeni" in s: return "ni"
        if "pravic" not in s: neznano[f"{koda} {s[:80]}"] = neznano.get(f"{koda} {s[:80]}", 0) + 1
        return "osnutek"
    except Exception as e:
        k = f"{koda} {type(e).__name__} {str(e)[:60]}"; neznano[k] = neznano.get(k, 0) + 1
        if koda == 429: st["zavrnitev"] = st.get("zavrnitev", 0) + 1; TEMPO[0] = min(6, TEMPO[0] * 1.5); time.sleep(st.get("cakaj", 60))
        if st.get("zavrnitev", 0) >= 6: st["stop"] = 1; return None
        if znova: time.sleep(1.5); return obrazec(i, 0)
        return None

def sifrant():
    m = {}
    def hodi(L):
        for x in L:
            m[x["id"]] = (x["label"][:8], x["label"][11:]); hodi(x.get("children") or [])
    hodi(json.loads(odpri(API + "sifObrazec/sifCpvGetList?aktivnost=true", 60)))
    return m

def zapis(j, C):
    sk = j.get("obrazecSklop") or []
    ids = [j.get("idSifCpv")] + [x.get("idSifCpv") for x in sk] + [y.get("idSifCpv") or y.get("id") for y in (j.get("obrazecCpv") or []) + [c for x in sk for c in x.get("obrazecSklopCpv") or []]]
    cpv = [C[i][0] for i in dict.fromkeys(ids) if i in C]
    opis = " . ".join(dict.fromkeys(x for x in [j.get("kratekOpis")] + [y.get(k) for y in sk for k in ("naslov", "opis")] if x))
    vr = j.get("idSifNarociloVrsta"); nar = (j.get("narocnik") or [{}])[0]; z = razvrsti(j.get("naslov") or "", opis, cpv, vr, nar.get("naziv") or "")
    # druge gradnje: pokažemo jih le, če popis del vsebuje avtomatska ali drsna vrata
    if not z and vr == 3 and not NIZKA.search(cisto(j.get("naslov") or "")): z = ("gradnje", 0, ["Vrata so najdena v popisu del"])
    if not z: return None
    od = j.get("obrazecOddaja") or []
    # kateri sklopi so za nas
    sklopi = [y["naslov"] for y in sk if len(sk) > 1 and y.get("naslov") and (razvrsti(y["naslov"], y.get("opis") or "", [], vr) or ("",))[0] == "vrata"][:6]
    traj = next((y for y in sk if y.get("obdobjeTrajanje")), {})
    pog = next((p.get("datumSklenitev") for p in j.get("obrazecPogodba") or [] if p.get("datumSklenitev")), None)
    q = {"id": j["id"], "jn": (j.get("objavaIdent") or "").split("-")[0], "naslov": j.get("naslov"), "opis": re.sub(r"\s+", " ", opis)[:600],
         "narocnik": nar.get("naziv") or "", "mesto": nar.get("mesto") or "", "objava": (j.get("objavaDejanskaDatum") or "")[:16],
         "rok": (j.get("datumDoPonudba") or j.get("datumDoPrijavaSodelovanja") or "")[:16], "vprasanja": (j.get("datumDoVprasanja") or "")[:16],
         "ogled": (j.get("odpiranjePonudbInfo") or "")[:500] if re.search(r"ogled", j.get("odpiranjePonudbInfo") or "", re.I) else "",
         "vrednost": j.get("vrednostOcenjenaBrezDDV"), "vrsta": {1: "storitve", 2: "blago", 3: "gradnje"}.get(vr, ""), "cpv": [f"{C[i][0]} {C[i][1]}" for i in dict.fromkeys(ids) if i in C][:4],
         "dok": j.get("razpisnaDokumentacijaURL") or "", "eoddaja": j.get("elektronskaPredlozitevURL") or "", "obrazec": j.get("sifObrazecNaziv") or "",
         "skupina": z[0], "stopnja": z[1], "razlogi": z[2], "sklopi": sklopi,
         "traja": f"{traj['obdobjeTrajanje']} {'mes.' if traj.get('idSifObdobjeTrajanje') == 2 else 'dni' if traj.get('idSifObdobjeTrajanje') == 1 else ''}".strip() if traj else ""}
    k = j.get("sifObrazecKoda") or ""
    if od:
        izb = [s.get("naziv") for o in od for s in o.get("obrazecOddajaSubjekt") or [] if s.get("naziv")]
        q.update(faza="oddano", izvajalci=list(dict.fromkeys(izb))[:5], oddano=j.get("vrednostSkupna") or sum(o.get("vrednostIzbrana") or 0 for o in od) or None, ponudb=max([o.get("steviloPonudbe") or 0 for o in od] or [0]), pogodba=(pog or "")[:10])
    elif q["rok"]: q["faza"] = "razpis"
    elif re.match(r"ODL|POG|DOD", k) or j.get("obrazecSprememba"): return None
    else: q["faza"] = "napoved"
    if not q["stopnja"] and q["faza"] == "napoved": return None
    return q

# ---------- Popisi del ----------
def prejsnje(i, n=8):
    """Objave istega postopka od te nazaj (popravki, razpis). None pomeni, da portal ni odgovoril."""
    for _ in range(n):
        j = obrazec(i)
        if j is None: yield None; return
        if not isinstance(j, dict): return
        yield j; i = j.get("idObrazecPrej") or j.get("idObrazecPrejPopravek")
        if not i: return

def najdi_dok(q):
    """Objava o oddaji nima dokumentacije: po verigi prejšnjih objav pride do razpisa. Vrne True, ko je iskanje končano."""
    pot = []
    for j in prejsnje(q["id"]):
        if j is None: return False
        pot.append(f'{j["id"]} {j.get("sifObrazecKoda")}')
        if j.get("razpisnaDokumentacijaURL"): q["dok"] = j["razpisnaDokumentacijaURL"]; q["razpisId"] = j["id"]; return True
    print("    veriga:", pot, flush=True)
    return True

def preglej_vse(q):
    """Zadnja objava ima pogosto le popravljene datoteke: če v njih ni popisa, pregleda še dokumentacijo prejšnjih objav."""
    p = preglej(q); q.pop("dokPopis", None)
    if p["stanje"] == "najdeno" or not isinstance(q["id"], int): return p
    vid = {q["dok"]}; t = time.time()
    for j in prejsnje(q.get("razpisId") or q["id"]):
        d = (j or {}).get("razpisnaDokumentacijaURL")
        if not d or d in vid or time.time() - t > 400: continue
        vid.add(d); r = preglej({**q, "dok": d}); print("    prejšnja objava:", j["id"], r["stanje"], r.get("vrstic"), r.get("vsote"), r.get("omembe"), flush=True)
        if p.get("vrstic", 0) < 10 and r.get("vrstic", 0) >= 10: q["dokPopis"] = d; p = {**r, "neprebrane": list(dict.fromkeys(r["neprebrane"] + p.get("neprebrane", [])))[:12]}
        elif p["stanje"] in ("zunaj", "napaka"): p = r
        elif r["stanje"] == "najdeno":           # popis avtomatskih vrat ne imenuje, omenja pa jih dokumentacija prejšnje objave
            p["stanje"] = "najdeno"; p["omembe"] = (r.get("omembe") or [z["t"] for z in r["postavke"] if z["v"] == "avto"])[:4]; q["dokPopis"] = d
        if p["stanje"] == "najdeno": break
    return p

def preglej(q):
    """Poišče avtomatska vrata v razpisni dokumentaciji, če je ta na portalu javnih naročil."""
    if not q["dok"].startswith(API + "datoteka/get"): return {"stanje": "zunaj"}
    try:
        import base64
        i = urllib.parse.parse_qs(urllib.parse.urlparse(q["dok"]).query)["id"][0]
        ime = base64.urlsafe_b64decode(i + "=" * (-len(i) % 4)).decode("utf-8", "ignore").split(";", 1)[-1]
        pocakaj(); b = odpri(q["dok"], 240, 700_000_000)
    except Exception as e:
        return {"stanje": "napaka", "zakaj": str(e)[:80]}
    try:
        p = popisi.preberi(ime, b)
        # popisa ni na portalu: razpis pogosto napoti na stran naročnika
        if p["vrstic"] < 10:
            for u in p["povezave"]:
                try:
                    if re.search(r"\.(?:zip|xlsx?|xlsm|rar|7z)$", u, re.I): L = [u]
                    else: L = popisi.na_strani(odpri(u + ("&" if "?" in u else "?") + f"t={int(time.time())}", 40, 10_000_000).decode("utf-8", "ignore"), u, q["naslov"], q["narocnik"])
                    if not L: print("    stran naročnika brez ustreznih datotek:", u, flush=True)
                    for h in L:
                        if p["vrstic"] >= 10: break
                        r = popisi.preberi(urllib.parse.unquote(h.split("/")[-1]), odpri(h, 180, 500_000_000))
                        print("    stran naročnika:", h, r["stanje"], r["vrstic"], flush=True)
                        if r["vrstic"] >= 10: p = {**r, "neprebrane": list(dict.fromkeys(r["neprebrane"] + p["neprebrane"]))[:12], "povezave": p["povezave"], "datotek": r["datotek"] + p["datotek"], "naslov": h}
                except Exception as e: print("    stran naročnika:", u, type(e).__name__, str(e)[:80], flush=True)
        return p
    except Exception as e: return {"stanje": "napaka", "zakaj": f"{type(e).__name__} {e}"[:80]}

# ---------- Strani naročnikov ----------
MES = {m: i + 1 for i, m in enumerate("jan feb mar apr maj jun jul avg sep okt nov dec".split())}
def rok_iz(s, objava):
    s = cisto(s); i = re.search(r"\brok|oddaj|\bdo \d", s)
    if not i: return ""
    m = re.search(r"(\d{1,2})\. ?(\d{1,2})\.? ?(20\d\d)?", s[i.start():]) ; m2 = re.search(r"(\d{1,2})\. ?([a-z]{3})[a-z]* ?(20\d\d)?", s[i.start():])
    try:
        if m2 and m2[2] in MES and (not m or m2.start() <= m.start()): d, me, l = int(m2[1]), MES[m2[2]], m2[3]
        elif m: d, me, l = int(m[1]), int(m[2]), m[3]
        else: return ""
        r = D.date(int(l) if l else objava.year, me, d)
        if not l and r < objava - D.timedelta(days=30): r = r.replace(year=r.year + 1)
    except ValueError: return ""
    u = re.search(r"do (\d{1,2})(?:[:.](\d\d))?\.? ?(?:ure?|$)", s[i.start():])
    return f"{r}T{int(u[1]) if u else 23:02}:{(u[2] or '00') if u else '59'}"
def strani():
    out, stanje = [], []
    for ime, u in STRANI:
        try:
            t = odpri(u, 60, 20_000_000).decode("utf-8", "ignore"); k = 0
            b = re.search(r"<base[^>]+href=[\"']([^\"']+)", t); b = urllib.parse.urljoin(u, b[1]) if b else u
            for m in re.finditer(r"(\d{1,2})\. ?(\d{1,2})\. ?(20\d\d)(?:(?!</a>|\d{1,2}\. ?\d{1,2}\. ?20\d\d).){0,400}?<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", t, re.S):
                k += 1; naslov = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m[5]))).strip()
                try: d = D.date(int(m[3]), int(m[2]), int(m[1]))
                except ValueError: continue
                if (now().date() - d).days > 365: continue
                z = razvrsti(naslov, "", [], 0)
                if z and z[0] == "vrata":
                    out.append({"id": "s" + str(abs(hash_(ime + naslov))), "jn": "Evidenčno naročilo", "naslov": naslov, "opis": "", "narocnik": ime, "mesto": "", "objava": str(d), "rok": rok_iz(naslov, d), "vrednost": None,
                                "vrsta": "", "cpv": [], "dok": "", "eoddaja": "", "obrazec": "Majhno naročilo na strani naročnika", "url": urllib.parse.urljoin(b, html.unescape(m[4])), "faza": "razpis", "skupina": "vrata", "stopnja": z[1], "razlogi": z[2], "sklopi": [], "traja": "", "vprasanja": "", "ogled": ""})
            if not k: raise ValueError("na strani ni prepoznanih objav")
            stanje.append([ime, True, k])
        except Exception as e:
            print(f"::warning::Naročila, {ime}: {e}"); stanje.append([ime, False, 0])
    return out, stanje
def hash_(s):
    import hashlib
    return int(hashlib.sha1(s.encode()).hexdigest()[:12], 16)

# ---------- Glavno ----------
def beri(ime, prazno):
    try:
        with open(ime, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return prazno
def pisi(ime, x):
    with open(OUT + ime, "w", encoding="utf-8") as f: json.dump(x, f, ensure_ascii=False, separators=(",", ":"))

def main():
    S = beri(OUT + "stanje.json", {}); dolgo = "--dolgo" in sys.argv and not S.get("konec"); CAS, USPEHOV, DOK, KON = (14400, 20000, 5000, 400) if dolgo else (2400, 4000, 1500, 45); P = beri(OUT + "podatki.json", {"narocila": []})
    if S.get("cas") and S.get("do") and time.time() - S["cas"] < URE * 3600 and "--zdaj" not in sys.argv:
        print("Naročila: naslednje branje še ni na vrsti"); return
    t0 = time.time(); C = sifrant(); st["ok"] += 1
    vrh, dno = S.get("vrh", ZACETEK), S.get("dno", ZACETEK + 1); osn = {int(k): v for k, v in S.get("osnutki", {}).items()}
    if S.get("razred") != 2: S.pop("konec", None); dno = vrh + 1      # enkrat znova prebere že prebrane objave, da zajame še druge gradnje
    N = {str(q["id"]): q for q in P["narocila"] + S.get("ostale", [])}; samo = "--popisi" in sys.argv; danes = str(now().date()); nastal = danes; novih = 0
    def obdelaj(i, j):
        nonlocal novih
        if j in ("osnutek", None): osn.setdefault(i, nastal if j else danes); return
        if isinstance(j, dict):
            osn.pop(i, None); novih += 1; q = zapis(j, C)
            if q: N[str(i)] = q
        elif j == "ni": osn.pop(i, None)
    gre = lambda m=NAPAK: st["napak"] < m and st["ok"] < USPEHOV and time.time() - t0 < CAS and not st.get("stop") and not samo
    with ThreadPoolExecutor(1) as ex:
        def skupaj(ids):
            r = list(zip(ids, ex.map(obrazec, ids)))
            for i, j in r: obdelaj(i, j)
            return r
        ima = lambda r: [k for k, j in r if j == "osnutek" or isinstance(j, dict)]
        # 1. nove objave: naprej do 60 zaporednih praznih številk, nato še na začetku naslednjih tisočic (številke znajo preskočiti)
        i, prazno, ok = vrh + 1, 0, True
        while gre(400) and ok:
            r = skupaj(range(i, i + 20)); ok = sum(j is None for _, j in r) < 7   # ob izpadu mreže naprej naslednjič
            if not ok: break
            if ima(r): vrh, prazno = max(ima(r)), 0
            else: prazno += 20
            i += 20
            if prazno >= 60:
                for z in sorted({(vrh // 1000 + k) * 1000 for k in (1, 2)} | {(vrh // 10000 + 1) * 10000}):
                    r = skupaj(range(z - 1, z + 14))
                    if ima(r): vrh, i, prazno = max(ima(r)), max(ima(r)) + 1, 0; break
                else: break
        # 2. osnutki, ki so medtem morda objavljeni: novejši najprej, brišejo se po 45 dneh
        osn = {k: v for k, v in osn.items() if (now().date() - D.date.fromisoformat(v)).days < 45}
        star = lambda k: (now().date() - D.date.fromisoformat(osn[k])).days
        naslednjic = lambda k: S.get("preverjeno", {}).get(str(k), 0) + (0 if star(k) <= 3 else 36 if star(k) <= 10 else 144) * 3600
        cakajo = sorted((k for k in osn if naslednjic(k) <= time.time()), key=lambda k: -k); prev = {k: v for k, v in S.get("preverjeno", {}).items() if int(k) in osn}
        for a in range(0, len(cakajo), 20):
            if not gre(NAPAK - 200): break
            for k, _ in skupaj(cakajo[a:a + 20]): prev[str(k)] = int(time.time())
        # 3. starejše objave, dokler ne pridemo 100 dni nazaj; prazen pas preskočimo z razpolavljanjem
        prazno = 0
        def dovoljeno():                       # na portalu je dovoljenih 1000 neuspešnih zahtev v 30 minutah
            while sum(x > time.time() - 1860 for x in NEUSP) >= NAPAK - 100 and time.time() - t0 < CAS: time.sleep(20)
            return gre(NAPAK if not dolgo else 10**6)
        while dovoljeno() and not S.get("konec"):
            nastal = S.get("do") or danes      # osnutek iz starejših objav je star toliko kot objave ob njem
            r = skupaj(range(dno - 40, dno))
            if sum(j is None for _, j in r) > 13: break
            dno -= 40; prazno = 0 if ima(r) else prazno + 40
            dat = [j["objavaDejanskaDatum"][:10] for _, j in r if isinstance(j, dict) and j.get("objavaDejanskaDatum")]
            if dat: S["do"] = min(dat + ([S["do"]] if S.get("do") else []))
            if dat and (now().date() - D.date.fromisoformat(max(dat))).days > NAZAJ: S["konec"] = 1
            if prazno >= 40:
                lo, hi = (dno - 1) // 10000 * 10000, dno
                if ima(skupaj(range(lo, lo + 15))):
                    while hi - lo > 30 and gre():
                        m = (lo + hi) // 2
                        if ima(skupaj(range(m, m + 10))): lo = m
                        else: hi = m
                    dno = min(dno, hi + 10)
                elif gre(): dno = lo
                prazno = 0
    ev, ss = strani() if not samo else ([], P.get("viri", [])[1:])
    for q in ev: N[q["id"]] = q
    # isti postopek ima lahko popravke: velja zadnja objava iste faze; oddaja zapre razpis
    po = {}
    for q in sorted(N.values(), key=lambda q: q["objava"]):
        k = (q["jn"] if q["jn"].startswith("JN") else q["id"], q["faza"]); s = po.get(k)
        if s and "popis" in s: q.setdefault("popis", {**s["popis"], "znova": 1}); q["dok"] = q["dok"] or s["dok"]      # popravek razpisa ima lahko nov popis
        po[k] = q
    # oddaja prevzame popis svojega razpisa; druge gradnje ostanejo le, če so v popisu najdena vrata
    for (k, f), q in list(po.items()):
        if f != "oddano": continue
        r = po.get((k, "razpis"), {})
        if "popis" not in q and r.get("popis"): q["popis"], q["dok"] = r["popis"], r["dok"]; q.update({k: r[k] for k in ("dokPopis",) if k in r})
        if not q["stopnja"] and q.get("popis", {}).get("v") and q["popis"]["stanje"] not in ("najdeno", "drsna", "napaka"): del po[(k, f)]
    zaprti = {k[0] for k in po if k[1] == "oddano"}
    meja = str(now().date() - D.timedelta(days=400)); L = [q for (k, f), q in po.items() if q["objava"][:10] >= meja and not (f != "oddano" and k in zaprti) and not (f == "napoved" and (k, "razpis") in po)]
    # popisi del za odprte gradnje; bolj verjetne najprej
    zdaj = now().isoformat(); n = 0; V = 11
    odprt = lambda q: q["faza"] == "razpis" and q["rok"] > zdaj; kon = 0
    vrsta_ = [q for q in sorted(L, key=lambda q: (-q["stopnja"], q["rok"])) if odprt(q)] + [q for q in sorted(L, key=lambda q: (q["stopnja"] > 0, q["objava"]), reverse=True) if not odprt(q) and (q["stopnja"] or q["faza"] == "oddano") and q["faza"] != "napoved" and isinstance(q["id"], int)]
    for q in vrsta_:
        if not odprt(q):               # končana naročila: najnovejša najprej, z omejitvijo na branje
            if q.get("popis", {}).get("v") == V and not q["popis"].get("znova") and q["popis"]["stanje"] != "napaka": continue
            if kon >= KON or time.time() - t0 > CAS + DOK or st.get("stop"): continue
            if not q["dok"] and q.get("iskano") != 2:
                kon += 1; q["iskano"] = 2 * najdi_dok(q)
                if not q["dok"]: print("Popis", q["jn"], q["naslov"][:50], "| dokumentacije ni v prejšnjih objavah", flush=True)
        if not q["dok"] or time.time() - t0 > CAS + DOK or n >= KON + 80 or st.get("stop"): continue
        p = q.get("popis", {}); star = p.get("v") != V or p.get("znova")
        if star or ((p.get("stanje") == "napaka" or p.get("stanje") == "brez" and p.get("povezave")) and p.get("poskusov", 0) < 4):
            n += 1; prej, p = p, {**preglej_vse(q), "poskusov": (0 if star else p.get("poskusov", 0)) + 1, "v": V}
            # popravek je lahko brez popisa ali pa stran naročnika takrat ne odgovori: že prebranega popisa ne izgubimo
            if prej.get("vrstic", 0) >= 10 and p.get("vrstic", 0) < 10:
                zn = prej.get("ponovno", 0) + 1; p = {**prej, "ponovno": zn, "v": V}
                if zn >= 4: p.pop("znova", None); p.pop("ponovno")
                else: p["znova"] = 1
            q["popis"] = p
            print("Popis", q["jn"], q["naslov"][:50], "|", p["stanje"], p.get("vsote", ""), "vrstic", p.get("vrstic"), "datotek", p.get("datotek"), p.get("zakaj", ""), p.get("popisi"), "| neprebrane", p.get("neprebrane", [])[:4], "| povezave", p.get("povezave"), "|", [z["t"][:90] for z in p.get("postavke", [])[:2]] or p.get("omembe", [])[:2], flush=True)
            for z in [z for i, z in enumerate(p.get("postavke", [])) if i < 14 or (z["k"] or 0) > 15]: print("      ", z["v"], z["s"], z["k"], z["e"], "|", z["t"][:130], flush=True)
    ostale = [q for q in L if not q["stopnja"] and q.get("popis", {}).get("stanje") not in ("najdeno", "drsna") and (odprt(q) or q["faza"] == "oddano" and not q.get("popis") and q.get("iskano") != 2)]
    L = [q for q in L if q["stopnja"] or q.get("popis", {}).get("stanje") in ("najdeno", "drsna")]
    L.sort(key=lambda q: q["objava"], reverse=True)
    for q in L:                                # končanih je veliko: na telefon gre le bistveno
        if not odprt(q) and q["faza"] != "napoved":
            q["opis"] = q["opis"][:260]; p = q.get("popis", {})
            if len(p.get("postavke", [])) > 12: p["postavke"] = p["postavke"][:12]
    pisi("podatki.json", {"cas": P.get("cas") if samo else int(time.time()), "od": S.get("do", ""), "polno": bool(S.get("konec")), "viri": [["Portal javnih naročil", not st.get("stop"), novih]] + ss, "narocila": L})
    pisi("stanje.json", {**{k: v for k, v in S.items() if k in ("do", "konec")}, "razred": S.get("razred") if samo else 2, "ostale": ostale, "cas": S.get("cas") if samo else int(time.time()), "vrh": vrh, "dno": dno, "osnutki": osn, "preverjeno": prev})
    if neznano: print("::warning::Naročila, nepričakovani odgovori:", dict(sorted(neznano.items(), key=lambda q: -q[1])[:6]))
    print(f"Naročila: prebranih {novih}, zahtev {st['ok']}, neuspešnih {st['napak']}, zavrnitev {st.get('zavrnitev', 0)}, primernih {len(L)}, drugih gradenj {len(ostale)}, popisov {n}, vrh {vrh}, dno {dno}, do {S.get('do')}, {int(time.time() - t0)} s")

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); main()
