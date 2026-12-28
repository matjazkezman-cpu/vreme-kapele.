"""Prebere razpisno dokumentacijo in iz popisov del izpiše postavke z vrati, s številko in količino."""
import html, io, os, re, shutil, subprocess, tempfile, time, unicodedata, zipfile

def cisto(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c)))
VR = r"\bvrat(?:a|i|ih|om|ami|mi)?\b"
B = r"(?:[ ,;:()/\-]+[\w,.\-/]+){0,5}[ ,;:()/\-]+"
RES = re.compile(r"(?:\bavtomatsk\w*|\bsamodejn\w*|\bkarusel\w*|\bvrtljiv\w*|\bhermeticn\w*)" + B + VR + "|" + VR + B + r"(?:avtomatsk\w* (?:odpir|drsn|vrat|pogon)\w*|samodejn\w* odpir\w*|elektricn\w* pogon\w*|motorn\w* pogon\w*|senzor\w*|radar\w*)|avtomatik\w* za (?:\w+ )?vrat\w*|en ?16005")
POGON = re.compile(r"elektromotorn\w*|avtomatsk\w* (?:odpir|pogon|drsn|krilna|dvokriln|enokriln)\w*|(?:motorn|elektricn)\w* pogon\w*|16005|avtomatik\w* (?:za|vrat)")
DRSNA = re.compile(r"\bdrsn\w*" + B + VR + "|" + VR + B + r"drsn\w*")
POZAR = re.compile(r"pozarn\w*|protipozarn\w*|\bei ?2? ?-?[36912]\d?0\b")
INDU = re.compile(r"\b(?:dvizn|garazn|sekcijsk|industrijsk|hitrotekoc|rolo)\w*")
NISO = re.compile(r"odklopnik|varovalk|zapir|garniral|elektro ?omaric|razdeliln")          # avtomatika, ki ni pogon vrat
PROC = re.compile(r"^.{0,25}\b(?:demont|premont|prestav|priklop|odsran|ods?tranit|odstran|rusen|rusit|slikanj|plesk|oplesk|cisc|cistil|izrez|preboj|vzidav|zazid|pozid|obdelav\w* spalet|spalet|izravnav|zascit)")
OB = re.compile(r"\b(?:stevil\w*|zasteklit\w*|oznak\w*|vodil\w*|kontrol\w* pristop\w*|sistem\w*|za|v|ob|okoli|okrog|pri|nad|pod|med|skozi|do|od|iz|brez|na)(?: [\w,/\-]+){0,3} vrat(?:a|i|ih|om|ami|mi)?\b")      # vrata le kot kraj ali namen
DRUGO = re.compile(r"hladiln\w*|omar\w*|\bjask\w*|\bjaska|revizijsk\w*|dvigal\w*|\bkamin\w*|\bpec\w*\b|tus ?kabin\w*|pomivaln\w*|hidrant\w*|sten\w* kabin\w*|kabin\w* wc|sanitarn\w* (?:kabin|sten)\w*")
ENOTA = re.compile(r"^(kos|kosov|kom|kpl|kompl|komplet|kompletov|par|set|m2|m²|m1|m3|m³|m|tm|kg|pavsal|pav|ur|ure|h|%|ocena)\.?$")
KOSI = re.compile(r"^(?:ko|kp|set|par)")
KODA = re.compile(r"^(?:[A-Z]{0,3}[./ ]?\d{1,4}(?:[./]\d{1,4}){0,5}[.)]?|[A-Z]\)|[a-z]\)|[IVX]{1,5}\.|[A-Z]{1,3}\d{0,2}[./]\d+(?:[./]\d+)*\.?)$")
KON = ("zip", "xlsx", "xlsm", "xls", "ods", "docx", "doc", "pdf", "rar", "7z")
konc = lambda f: f.lower().rsplit(".", 1)[-1]
kratko = lambda f: f.replace("\\", "/").split("/")[-1][:90]

# ---------- Odpiranje datotek ----------
def tabele(ime, b):
    e = konc(ime)
    if e == "xls" and b[:4] == b"\xd0\xcf\x11\xe0":
        import xlrd
        w = xlrd.open_workbook(file_contents=b, logfile=io.StringIO())
        for s in w.sheets(): yield s.name, [[c.value for c in s.row(i)] for i in range(min(s.nrows, 20000))]
    elif e == "ods":
        with tempfile.TemporaryDirectory() as m:
            open(m + "/a.ods", "wb").write(b)
            subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", m, m + "/a.ods"], capture_output=True, timeout=90)
            yield from tabele("a.xlsx", open(m + "/a.xlsx", "rb").read())
    else:
        import openpyxl
        try: w = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True)
        except ValueError:                            # okvarjena imena območij: popis je berljiv brez njih
            o = io.BytesIO(); a = zipfile.ZipFile(io.BytesIO(b))
            with zipfile.ZipFile(o, "w") as z:
                for i in a.infolist():
                    x = a.read(i)
                    if i.filename == "xl/workbook.xml": x = re.sub(rb"<definedNames>.*?</definedNames>", b"", x, flags=re.S)
                    z.writestr(i.filename, x)
            w = openpyxl.load_workbook(o, read_only=True, data_only=True)
        for s in w.worksheets:
            if not hasattr(s, "iter_rows"): continue
            s.reset_dimensions()                      # nekateri popisi imajo napačno zapisano velikost lista
            yield s.title, [list(r) for _, r in zip(range(20000), s.iter_rows(max_col=30, values_only=True))]

def datoteke(ime, b, R, globina=0):
    """Vrača (ime, vsebina) za vse prave datoteke, tudi iz arhivov v arhivih."""
    e = konc(ime)
    if e == "zip" and globina < 4:
        z = zipfile.ZipFile(io.BytesIO(b)); L = []
        for i in z.infolist():
            if i.is_dir(): continue
            f = i.filename
            if not i.flag_bits & 0x800:
                try: f = f.encode("cp437").decode("cp852")
                except UnicodeError: pass
            L.append((f, i))
        L.sort(key=lambda q: (konc(q[0]) not in ("xlsx", "xls", "xlsm", "zip", "rar", "7z"), not re.search(r"popis|predracun|specifik", cisto(q[0])), q[1].file_size))
        for n, (f, i) in enumerate(L):
            if konc(f) not in KON: continue
            if i.file_size > (500_000_000 if konc(f) in ("zip", "rar", "7z") else 80_000_000) or n > 250 or time.time() > R["konec"]: R["neprebrane"].append(kratko(f)); continue
            try: d = z.read(i)
            except Exception as x: print("   ", kratko(f), type(x).__name__, str(x)[:70]); R["neprebrane"].append(kratko(f)); continue
            yield from datoteke(f, d, R, globina + 1)
    elif e in ("rar", "7z"):
        if not shutil.which("7z"): R["neprebrane"].append(kratko(ime)); return
        with tempfile.TemporaryDirectory() as m:
            open(m + "/a." + e, "wb").write(b)
            subprocess.run(["7z", "x", "-y", "-o" + m + "/v", m + "/a." + e], capture_output=True, timeout=180)
            P = [os.path.join(k, x) for k, _, d in os.walk(m + "/v") for x in d]
            if not P: R["neprebrane"].append(kratko(ime))
            for p in P[:250]:
                if konc(p) in KON and not os.path.islink(p) and os.path.getsize(p) < 80_000_000:
                    yield from datoteke(os.path.basename(p), open(p, "rb").read(), R, globina + 1)
    elif e in KON: yield ime, b

def besedilo(ime, b):
    e = konc(ime)
    if e == "docx":
        z = zipfile.ZipFile(io.BytesIO(b)); t = ""
        for f in z.namelist():
            if re.search(r"word/(?:document|_rels/document\.xml)\.?\w*$|word/document\.xml", f):
                x = z.read(f).decode("utf-8", "ignore")
                t += "\n".join(re.findall(r'Target="(https?://[^"]+)"', x)) + "\n" if "_rels" in f else html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</w:(?:p|tc)>", "\n", x)))
        return t
    if e == "doc":
        return "\n".join("\n".join(re.findall(r"[\w ,.;:()/%+\-čšžČŠŽćđ?=&]{9,}", t)) for t in (b.decode("latin-1"), b.decode("utf-16-le", "ignore")))
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(b); f.flush()
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, timeout=60).stdout.decode("utf-8", "ignore")

# ---------- Postavke ----------
def stevilo(c):
    if isinstance(c, bool): return None
    if isinstance(c, (int, float)): return float(c)
    s = str(c or "").strip()
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?|\d+\.\d+", s):
        return float(s.replace(".", "").replace(",", ".") if "," in s or re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s) else s)
def koda(c):
    s = str(int(c)) if isinstance(c, float) and c == int(c) else str(c).strip()
    return s if len(s) < 14 and KODA.match(s) else ""

DODATEK = re.compile(r"zapor|prejemnik|samozapir|zapiral|\bgumb|kljuk|terminal|kljucavnic|magnet|stikal|odbojnik|sinhron|cilind|letv|\bprag|resetk|nalepk|tesnil|zatic|nasadil")

def postavke(vrste):
    """Popis -> [(številka, besedilo, enota, količina, poglavje, dodatek)]. Opis je lahko v več vrsticah nad ali pod količino.
    glava = besedilo oštevilčene postavke; sveze = kar je napisano od zadnje količine naprej."""
    out, glava, sveze, gst, poglavje, zad, oddana = [], [], [], "", "", None, False
    for v in vrste:
        C = [(i, c) for i, c in enumerate(v) if c not in (None, "") and str(c).strip()]
        if not C: continue
        en = ko = None; ei = -1
        for n, (i, c) in enumerate(C):
            s = cisto(str(c)).strip(); m = ENOTA.match(s) if isinstance(c, str) else None; m2 = re.fullmatch(r"(kos|kom|kpl)\.? ?(\d+(?:[.,]\d+)?)", s)
            if m2: en, ko, ei = m2[1], float(m2[2].replace(",", ".")), i; break
            if m:
                en, ei = m[1], i; ko = next((x for x in (stevilo(d) for _, d in C[n + 1:n + 2]) if x is not None), None)
                if ko is None and n and C[n - 1][0] > 0: ko = stevilo(C[n - 1][1])
                break
        st = next((koda(c) for i, c in C[:2] if koda(c) and i != ei), "") if len(C) > 1 or koda(C[0][1]) else ""
        t = " ".join(str(c).strip() for i, c in C if isinstance(c, str) and i != ei and not koda(c) and len(str(c).strip()) > 1 and (ei < 0 or i < ei or len(str(c)) > 25))
        t = re.sub(r"\s+", " ", t)
        if en is None:
            if not t: continue
            if st:
                if glava and len(" ".join(glava)) < 90: poglavje = " ".join(glava)
                glava, sveze, gst, zad, oddana = [t], [t], st, None, False
            elif zad is not None: out[zad][1] += " " + t                      # opis se nadaljuje pod količino
            else:
                if len(t) < 90 and t.upper() == t: poglavje = t
                sveze.append(t)
                if not oddana: glava.append(t)                               # po prvi količini je novo besedilo opis naslednje podpostavke
            glava, sveze = glava[-60:], sveze[-60:]
        else:
            if st: glava, sveze, gst = ([t] if t else []), [], st; sv = t; cel = t
            else: sv = " ".join(sveze + ([t] if t else [])).strip(); cel = sv if not oddana else (" ".join(glava) + " " + sv).strip()
            moje = sv if oddana and not st and (len(sv) >= 150 or len(sv) >= 40 and re.search(VR, cisto(sv))) else cel
            out.append([gst, moje, en, ko, poglavje, bool(oddana and not st and DODATEK.search(cisto(sv)[:45]) and not re.search(VR, cisto(sv)[:60]))])
            zad = len(out) - 1 if st else None; sveze = []; oddana = True
    return [tuple(q) for q in out if q[1]]

def vrsta(t, poglavje=""):
    """avto, drsna, pozarna, industrijska, navadna ali None, če postavka niso vrata."""
    c = cisto(t); c = re.sub(r"opomba:?[^.]{0,200}\.", " ", c); m = re.search(VR, c)      # opomba poglavja ni del postavke
    if not m and not re.search(r"avtomatsk\w* drsn\w*", c): return None
    if re.search(r"^.{0,25}\b(?:shema )?(?:rocaj|kljuk|drzal)", c): return None
    if PROC.search(c) or DRUGO.search(c[:m.start() + 60 if m else 200]): return None
    senc = r"(?:sencil|zaluzi|rolet|screen|krpan|okn[oa]\b)"
    p = re.sub(senc + r"\w*.{0,200}?pogon\w*|pogon\w*.{0,60}" + senc + r"\w*", " ", NISO.sub(" ", c)); p = "" if re.search(r"balkonsk\w* vrat", c) else p; r = RES.search(c)
    if (r and not NISO.search(r[0])) or POGON.search(p) or re.search(r"avtomatsk\w*(?: \w+){0,2} vrat", cisto(poglavje)): return "avto"
    if re.search(r"\b(?:rusenje|odstranitev|demontaza)\W*$", c) or re.search(r"izdelav\w* (?:\w+ ){0,2}(?:odprtin|preboj)", c[:80]) or re.search(r"vodnik|\bkabel|kabl", c[:m.start()]): return None
    c = re.sub(r"drsn\w* (?:nasadil|tecaj|vodil|okovj)\w*(?: za drsn\w* vrata)?", " ", c); m = re.search(VR, OB.sub(lambda q: "_" * len(q[0]), c))
    if not m: return None
    if m.start() > 220: return None                   # vrata so omenjena le mimogrede
    drs = DRSNA.search(c)
    if not drs and (m.start() > 130 or re.search(r"vkljucno z vrati|sirinskih enot|razdelil|\bokno\b.{0,60}vrata$", c)): return None
    return "drsna" if drs else "industrijska" if INDU.search(c[:m.end() + 40]) else "pozarna" if POZAR.search(c) else "navadna"

def izrez(t, n=230):
    t = re.sub(r"\s+", " ", t); m = re.search(r"(?i)\bvrat|avtomatsk", t); z = max(0, (m.start() if m else 0) - 90)
    return ("…" if z else "") + t[z:z + n].strip() + ("…" if len(t) > z + n else "")

def na_strani(stran, u, naslov, narocnik):
    """Povezave do popisov in projekta na strani naročnika, ki po imenu sodijo k temu naročilu."""
    import urllib.parse as U
    SPL = r"^(?:gradn|izgra|obnov|preno|uredi|izved|javno|naroc|splos|invest|vzdrz|projek|dela|del|prost|stavb|rekon|adapt|opis|popis|dokum)"
    koren = lambda t: {w[:5] for w in re.findall(r"[a-z]{4,}", cisto(t)) if not re.match(SPL, w)}
    K = koren(naslov) - koren(narocnik); out = []
    for m in re.finditer(r"<a[^>]+href=[\"']([^\"']+?\.(?:zip|xlsx|xlsm|xls|rar|7z))[\"'][^>]*>(.*?)</a>", stran, re.S | re.I):
        h = U.urljoin(u, html.unescape(m[1])); t = re.sub(r"<[^>]+>", " ", m[2]) + " " + re.sub(r"[_\-.]", " ", U.unquote(h.split("/")[-1]))
        if h.startswith("https://") and K & koren(t) and h not in [q[1] for q in out]: out.append((not re.search("popis", cisto(t)), h))
    return [h for _, h in sorted(out, key=lambda q: q[0])][:4]

def preberi(ime, b, cas=300):
    R = {"konec": time.time() + cas, "neprebrane": []}; P, om, vid, pov, prebrane, n, vrstic = [], {}, set(), {}, [], 0, 0
    def dodaj(f, listi):
        """Doda postavke z vrati. Datoteko, ki je kopija že prebrane, preskoči, da se količine ne podvojijo."""
        nonlocal vrstic
        nove, vse, k = [], [], 0
        for list_, V in listi:
            for st, t, en, ko, pog, dod in postavke(V):
                k += 1; vse.append((cisto(t)[:300], ko, en)); x = vrsta(t, pog); x = None if dod and x != "avto" else x
                if x and (x == "avto" or en not in ("m", "m1", "tm", "h", "ur", "ure", "%")):
                    ko = ko or None
                    nove.append({"v": x, "s": st, "t": izrez(t), "k": int(ko) if ko is not None and ko == int(ko) else ko, "e": en, "f": kratko(f), "l": str(list_)[:40]})
                    if x == "avto" and POZAR.search(cisto(t)): nove[-1]["ei"] = 1
        if vse and sum(q in vid for q in vse) >= .8 * len(vse): return k
        vid.update(vse); P.extend(nove); vrstic += k; prebrane.append([kratko(f), k]); return k
    for f, d in datoteke(ime, b, R):
        if time.time() > R["konec"]: R["neprebrane"].append(kratko(f)); continue
        try:
            if konc(f) in ("xlsx", "xlsm", "xls", "ods"):
                dodaj(f, tabele(f, d)); n += 1
            else:
                t = besedilo(f, d)
                if len(t.strip()) < 40: R["neprebrane"].append(kratko(f)); continue
                n += 1
                if konc(f) == "pdf" and vrstic < 10:          # popis je samo v PDF: stolpce ločijo presledki
                    V = [re.split(r"\s{2,}", v.strip()) for v in t.split("\n")]
                    if sum(1 for v in V if any(ENOTA.match(cisto(c)) for c in v) and any(stevilo(c) is not None for c in v[1:])) >= 5: dodaj(f, [("", V)])
                for v in t.split("\n"):
                    v = re.sub(r"\s+", " ", v).strip(); c = cisto(v)
                    if len(v) > 8:
                        m = RES.search(c); a = m and not NISO.search(m[0]) and not DRUGO.search(c) and not re.search(r"onemogoc|ustaviti klimat", c); m = m if a else DRSNA.search(c)
                        if m and len(om) < 300: z = max(0, m.start() - 60); om.setdefault(("…" if z else "") + v[z:m.end() + 90].strip(), "avto" if a else "drsna")
                    if re.search(r"projekt\w*|popis\w*|dokumentacij\w*|prenes|dostopn", c) or "://" in v and len(v) < 200:
                        for u in re.findall(r"https?://[^\s<>\"')\]]+", v):
                            u = u.rstrip(".,;")
                            if re.match(r"https?://[\w.\-]+\.[a-z]{2,}(?:[/:?]|$)", u) and not re.search(r"[\-–]$|freepik|ccadb|s-procurement|enarocanje\.si|ejn\.gov|gov\.si|dkom\.si|uradni-list|pisrs|eur-lex|europa\.eu|ajpes|w3\.org|openxml|microsoft|sicas|halcom|nlb|postarca|si-trust|acord|portalerevizija|fidic|eponudbe|jazmp|evropskasredstva|kpk-rs|racunsko|google|youtube|facebook", u): pov.setdefault(u[:300], 1)
        except Exception as e:
            R["neprebrane"].append(kratko(f)); print("   ", kratko(f), type(e).__name__, str(e)[:70])
    om = dict(sorted(om.items(), key=lambda q: -len(set(re.findall(r"drsn|kriln|record|geze|dorma|tormax|16005|senzor|radar|pogon|dobav|vhod", cisto(q[0]))))))      # najzgovornejše omembe najprej
    red = ("avto", "drsna", "industrijska", "pozarna", "navadna"); P.sort(key=lambda p: red.index(p["v"]))
    vs = {r: sum(p["k"] or 0 for p in P if p["v"] == r and KOSI.match(p["e"])) for r in red if any(p["v"] == r for p in P)}
    av, dr = [t for t, x in om.items() if x == "avto"], [t for t, x in om.items() if x == "drsna"]
    s = "najdeno" if "avto" in vs or av else "drsna" if "drsna" in vs or dr else "druga" if P else "ni" if vrstic > 10 else "brez" if n else "neberljivo"
    return {"stanje": s, "postavke": P[:80], "vseh": len(P), "vsote": vs, "omembe": (av or dr)[:4] if not ({"avto", "drsna"} & set(vs)) else av[:3], "vrstic": vrstic, "datotek": n,
            "popisi": [p for p in prebrane if p[1] > 3][:8], "neprebrane": list(dict.fromkeys(R["neprebrane"]))[:12], "povezave": list(pov)[:3]}
