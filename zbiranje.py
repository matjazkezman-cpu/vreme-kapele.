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

def krsko():
    t = open(OUT + "meritve.html", encoding="utf-8").read()
    for table in re.findall(r"<table.*?</table>", t, re.S | re.I):
        rows = [[html.unescape(re.sub(r"<[^>]+>", " ", c)).strip() for c in
                 re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S | re.I)]
                for r in re.findall(r"<tr.*?</tr>", table, re.S | re.I)]
        for r in rows:
            if r and r[0] == "Krško":
                m = re.search(r"(\d+)\.(\d+)\.(\d{4})\s+(\d+):(\d+)\s*(CES?T)", " ".join(rows[0]))
                d, mo, y, h, mi = map(int, m.groups()[:5])
                t = D.datetime(y, mo, d, h, mi, tzinfo=D.timezone(D.timedelta(hours=2 if m[6] == "CEST" else 1)))
                if mi:
                    raise ValueError("ni polna ura")
                return ["krsko", key(t), str(float(r[2]))]
    raise ValueError("Krško ni v tabeli")

def krapina():
    x = X.parse("dhmz_meritve.xml").getroot()
    d = D.datetime.strptime(x.findtext(".//Datum").strip(), "%d.%m.%Y").replace(hour=int(x.findtext(".//Termin")), tzinfo=TZ)
    for g in x.iter("Grad"):
        if g.findtext("GradIme").strip() == "Krapina":
            return ["krapina", key(d), str(float(g.findtext(".//Temp")))]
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

H1, H2 = ["postaja", "cas_utc", "temperatura"], ["vir", "dni_vnaprej", "cas_utc", "temperatura"]
hist = {(r[0], r[1]): r for r in read("zgodovina.csv", H1) if r[1] >= old}
for r in (poskusi("Meritev Krško", krsko), poskusi("Meritev Krapina", krapina)):
    if r:
        hist[r[0], r[1]] = r
write("zgodovina.csv", H1, [hist[k] for k in sorted(hist)])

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
