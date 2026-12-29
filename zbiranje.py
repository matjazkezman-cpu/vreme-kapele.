"""Shrani meritve ter napovedi ARSO in DHMZ za preverjanje točnosti."""
import csv, datetime as D, html, json, re
import xml.etree.ElementTree as X
from zoneinfo import ZoneInfo
OUT, TZ, UTC = "_site/arso/", ZoneInfo("Europe/Ljubljana"), D.timezone.utc
now = D.datetime.now(UTC)
key = lambda t: t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M")
old = key(now - D.timedelta(days=60))
KRAJ, KONTROLA = "ZAPREŠIĆ", "KRAPINA"   # najbližji kraj; kraj z napovedjo in meritvijo

def read(name, head):
    try:
        with open("staro/" + name, encoding="utf-8") as f:
            rows = list(csv.reader(f))
        return rows[1:] if rows and rows[0] == head else []
    except FileNotFoundError:
        return []

def write(name, head, rows):
    with open(OUT + name, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(head); w.writerows(rows)

def arso_postaje():
    t = open(OUT + "meritve.html", encoding="utf-8").read()
    out = []
    for table in re.findall(r"<table.*?</table>", t, re.S | re.I):
        rows = [[html.unescape(re.sub(r"<[^>]+>", " ", c)).strip() for c in
                 re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S | re.I)]
                for r in re.findall(r"<tr.*?</tr>", table, re.S | re.I)]
        for r in rows:
            kod = {"Letališče Cerklje ob Krki": "cerklje", "Rogaška Slatina": "rogaska"}.get(r[0]) if r else None
            if not kod or r[2] == "":
                continue
            m = re.search(r"(\d+)\.(\d+)\.(\d{4})\s+(\d+):(\d+)\s*(CES?T)", " ".join(rows[0]))
            d, mo, y, h, mi = map(int, m.groups()[:5])
            cas = D.datetime(y, mo, d, h, mi, tzinfo=D.timezone(D.timedelta(hours=2 if m[6] == "CEST" else 1)))
            odmik = min(mi, 60 - mi)
            if odmik > 20:        # velja za najbližjo polno uro, največ 20 minut stran
                continue
            out.append([kod, key((cas + D.timedelta(minutes=30)).replace(minute=0)), str(float(r[2])), str(odmik)])
    return out

def cerklje48():
    """Polne ure zadnjih 48 ur v Cerkljah: zapolnijo meritve, ki jih je zamudila redka osvežitev."""
    t, out = open("cerklje.html", encoding="utf-8").read(), []
    for r in re.findall(r"<tr.*?</tr>", t, re.S | re.I):
        c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S | re.I)]
        i = next((i for i, x in enumerate(c) if re.search(r"\d+\.\d+\.\d{4}\s+\d+:00\s*CES?T", x)), None)
        if i is None:
            continue
        m = re.search(r"(\d+)\.(\d+)\.(\d{4})\s+(\d+):00\s*(CES?T)", c[i])
        v = [float(q[0]) for q in (re.match(r"-?\d+(?:\.\d+)?", x) for x in c[i + 1:]) if q]     # temperatura, vlaga, veter ...
        if len(v) < 2 or not -35 < v[0] < 45 or not 5 <= v[1] <= 100:
            continue
        d, mo, y, h = map(int, m.groups()[:4])
        out.append(["cerklje", key(D.datetime(y, mo, d, h, tzinfo=D.timezone(D.timedelta(hours=2 if m[5] == "CEST" else 1)))), str(v[0]), "0"])
    # Če se tabela spremeni, se številke ne ujemajo več s sprotnimi meritvami: takrat je ne uporabi
    raz = sorted(abs(float(r[2]) - float(hist[r[0], r[1]][2])) for r in out if (r[0], r[1]) in hist)
    if not out or raz and raz[len(raz) // 2] > 1.5:
        raise ValueError(f"tabela 48 ur ni uporabna ({len(out)} vrstic)")
    print("Cerklje 48 ur:", len(out), "polnih ur, zadnja", out[0][1:3], "razlika", raz[len(raz) // 2] if raz else "-")
    return out

def dez():
    x = X.parse("dhmz_oborina.xml").getroot()
    d = D.datetime.strptime(x.findtext(".//datum").strip().rstrip("."), "%d.%m.%Y").replace(hour=6, tzinfo=UTC)
    for g in x.iter("grad"):
        if g.findtext("ime").strip() == "Krapina":
            return [key(d), str(float(g.findtext("kolicina")))]
    # DHMZ našteje samo postaje z dežjem. Suho velja od 10h UTC naprej, če postaja sicer poroča.
    if x.findtext(".//termin").strip() != "7" or now < d + D.timedelta(hours=4):
        raise ValueError("Krapine še ni v podatkih")
    if krapina()[1] < key(d):
        raise ValueError("postaja Krapina ne poroča")
    return [key(d), "0.0"]

def krapina():
    x = X.parse("dhmz_meritve.xml").getroot()
    d = D.datetime.strptime(x.findtext(".//Datum").strip(), "%d.%m.%Y").replace(hour=int(x.findtext(".//Termin")), tzinfo=TZ)
    for g in x.iter("Grad"):
        if g.findtext("GradIme").strip() == "Krapina":
            return ["krapina", key(d), str(float(g.findtext(".//Temp"))), "0"]
    raise ValueError("Krapine ni v podatkih")

def dhmz(x, ime):
    for g in x.iter("grad"):
        if g.get("ime") == ime:
            return [(D.datetime.strptime(q.get("datum").rstrip("."), "%d.%m.%Y").replace(hour=int(q.get("sat")), tzinfo=TZ),
                     float(q.findtext("t_2m")), float(q.findtext("oborina") or 0)) for q in g.iter("dan")]
    raise ValueError(ime + " ni v napovedi")

def poskusi(kaj, fn):
    try:
        return fn()
    except Exception as e:
        print(f"::warning::{kaj}: {e}")

H1, H2 = ["postaja", "cas_utc", "temperatura", "odmik_min"], ["vir", "dni_vnaprej", "cas_utc", "temperatura"]
hist = {(r[0], r[1]): r for r in read("zgodovina.csv", H1) if r[1] >= old}
for r in (poskusi("Meritve ARSO", arso_postaje) or []) + (poskusi("Cerklje 48 ur", cerklje48) or []) + [poskusi("Meritev Krapina", krapina)]:
    if r and ((r[0], r[1]) not in hist or int(r[3]) <= int(hist[r[0], r[1]][3])):
        hist[r[0], r[1]] = r
write("zgodovina.csv", H1, [hist[k] for k in sorted(hist)])

H3 = ["cas_utc", "mm_24h"]
mokro = {r[0]: r for r in read("padavine.csv", H3) if r[0] >= old}
r = poskusi("Dež Krapina", dez)
if r and (float(r[1]) > 0 or r[0] not in mokro):   # 0 nikoli ne prepiše izmerjenega dežja
    mokro[r[0]] = r
write("padavine.csv", H3, [mokro[k] for k in sorted(mokro)])

fc = {tuple(r[:3]): r for r in read("napovedi.csv", H2) if r[2] >= old}
def dodaj(vir, t, v):
    if t.astimezone(UTC).hour % 3:
        return
    for lead in (1, 3, 5):
        if D.timedelta(0) <= t - now - D.timedelta(days=lead) < D.timedelta(hours=3):
            k = (vir, str(lead), key(t)); fc.setdefault(k, [*k, str(v)])

def arso():
    j = json.load(open("krsko.json", encoding="utf-8"))
    for day in j["forecast3h"]["features"][0]["properties"]["days"]:
        for q in day["timeline"]:
            if q["t"] != "":
                dodaj("arso", D.datetime.fromisoformat(q["valid"]), q["t"])

def hrvaska():
    x = X.parse("dhmz.xml").getroot()
    for t, v, _ in dhmz(x, KONTROLA):
        dodaj("dhmz", t, v)
    ure = [[t.strftime("%Y-%m-%dT%H:%M"), v, p] for t, v, p in dhmz(x, KRAJ)]
    json.dump({"kraj": KRAJ, "izdano": x.findtext("izmjena"), "ure": ure}, open(OUT + "dhmz.json", "w", encoding="utf-8"), ensure_ascii=False)

poskusi("Napoved ARSO", arso); poskusi("Napoved DHMZ", hrvaska)
write("napovedi.csv", H2, [fc[k] for k in sorted(fc)])
print(len(hist), "meritev,", len(fc), "napovedi")
