"""Učenje neviht: shrani možnost nevihte za jutri in jo primerja s tem, ali so opazovalci slišali grom.
Možnost je izračunana enako kot v aplikacijah (NV.share v index.html)."""
import csv, datetime as D, html, json, math, os, re, sys, urllib.request
import xml.etree.ElementTree as X
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
OUT, TZ, UTC = "_site/arso/", ZoneInfo("Europe/Ljubljana"), D.timezone.utc
KRAJI = {"kapele": (45.9313, 15.6786), "pula": (44.896, 13.932), "reka": (45.217, 14.570), "zadar": (44.108, 15.347),
         "split": (43.539, 16.298), "dubrovnik": (42.563, 18.270)}
KROG, UR, POPOLDNE = 30, 10, 5     # km do postaje z opazovalcem; dan brez groma šteje, če je opazovanih vsaj toliko ur, od tega toliko med 12. in 21. uro
def steje(ure):
    """Slišan grom je dokaz sam zase; da neviht ni bilo, vemo šele, ko je opazovanega dovolj dneva."""
    return bool(ure) and (max(ure.values()) == 1 or len(ure) >= UR and sum(12 <= int(h) <= 21 for h in ure) >= POPOLDNE)
GROM = re.compile(r"grmlj|nevrijeme", re.I)
now = D.datetime.now(UTC)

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

def poskusi(kaj, fn, *a):
    try:
        return fn(*a)
    except Exception as e:
        print(f"::warning::{kaj}: {e}")

km = lambda a, b: math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(a[0]))) * 111.2

def opazovalci():
    """Postaje DHMZ z opazovalcem (autom=0): [kraj, dan, ura, grmi]."""
    x = X.parse("dhmz_meritve.xml").getroot()
    d = D.datetime.strptime(x.findtext(".//Datum").strip(), "%d.%m.%Y")
    out, ura = [], int(x.findtext(".//Termin"))
    t = (d.replace(tzinfo=TZ) + D.timedelta(hours=ura))
    if abs(now - t) > D.timedelta(hours=3):
        raise ValueError("stara opazovanja")
    for g in x.iter("Grad"):
        v = (g.findtext(".//Vrijeme") or "").strip()
        if g.get("autom") != "0" or v in ("", "-"):
            continue
        p = float(g.findtext("Lat")), float(g.findtext("Lon"))
        out += [[k, t.strftime("%Y-%m-%d"), f"{t.hour:02}", int(bool(GROM.search(v)))] for k, c in KRAJI.items() if km(c, p) <= KROG]
    return out

def cerklje():
    """Letališče Cerklje, zadnjih 48 ur: samo potrjene nevihte, praznina ne pomeni, da neviht ni bilo."""
    t, out = open("cerklje.html", encoding="utf-8").read(), []
    for r in re.findall(r"<tr.*?</tr>", t, re.S | re.I):
        m = re.search(r"(\d+)\.(\d+)\.(\d{4})\s+(\d+):(\d+)\s*CES?T", html.unescape(re.sub(r"<[^>]+>", " ", r)))
        if m and re.search(r"/[A-Za-z_-]*TS[A-Za-z_-]*\.(?:png|gif|svg)", r):
            d, mo, y, h = map(int, m.groups()[:4])
            out.append(["kapele", f"{y}-{mo:02}-{d:02}", f"{h:02}", 1])
    return out

def ring(c):
    return [c] + [(c[0] + 22 / 111.2 * math.cos(math.radians(a)), c[1] + 22 / (111.2 * math.cos(math.radians(c[0]))) * math.sin(math.radians(a))) for a in range(0, 360, 60)]

def clani(j):
    L = [q["hourly"] for q in (j if isinstance(j, list) else [j])]
    T, out = L[0]["time"], []
    for s in [k[12:] for k in L[0] if re.fullmatch(r"weather_code(_member\d+)?", k)]:
        m = ""
        for i in range(len(T)):
            z = "-"
            for h in L:
                g = lambda n, i: h.get(n + s, [None] * len(T))[i]
                w, r = g("weather_code", i), g("precipitation", i)
                e = max([v for v in (g("cape", i), g("cape", i - 1) if i else None) if v is not None], default=-1)
                if w is None and r is None:
                    continue
                if (w or 0) >= 95 or e >= 400 and (r or 0) >= 1:
                    z = "2"; break
                z = "1" if (r or 0) >= .5 or z == "1" else "0"
            m += z
        out.append(m)
    return T, out

def delez(E, a, b):
    v = []
    for T, M in E:
        I = [i for i, t in enumerate(T) if a <= t < b]
        if len(I) < round((b - a) / 3600):
            continue
        g = [m for m in M if all(m[i] != "-" for i in I)]
        if len(g) >= 5:
            v.append(sum(any(m[i] == "2" for i in I) for m in g) / len(g))
    return sum(v) / len(v) if v else None

def napoved(k, dan):
    c = KRAJI[k]; P = ring(c); E = []
    u = ("https://ensemble-api.open-meteo.com/v1/ensemble?hourly=cape,precipitation,weather_code&forecast_hours=49&timezone=GMT&timeformat=unixtime"
         f"&latitude={','.join(f'{p[0]:.3f}' for p in P)}&longitude={','.join(f'{p[1]:.3f}' for p in P)}&models=")
    for m in (["icon_d2"] if c[0] > 43.4 and c[1] < 17.6 else []) + ["icon_eu"]:
        try:
            with urllib.request.urlopen(u + m, timeout=15) as r:
                E.append(clani(json.load(r)))
        except Exception as e:
            print(f"::warning::Nevihte {k} {m}: {e}")
    a, b = (D.datetime.combine(dan + D.timedelta(i), D.time(), TZ).timestamp() for i in (0, 1))
    p = delez(E, a, b)
    return p if p is None else [k, str(dan), f"{p:.3f}", now.strftime("%Y-%m-%dT%H:%M")]

H1, H2, H3 = ["kraj", "dan", "ura", "grmi"], ["kraj", "dan", "moznost", "izdano_utc"], ["kraj", "dan", "moznost", "grmelo", "ur"]

def main():
    danes = now.astimezone(TZ).date(); meja = str(danes - D.timedelta(days=5))
    ob = {tuple(r[:3]): int(r[3]) for r in read("nevihte-opazovanja.csv", H1) if r[1] >= meja}
    for r in (poskusi("Opazovalci DHMZ", opazovalci) or []) + (poskusi("Pojavi Cerklje", cerklje) or []):
        if r[1] >= meja:
            ob[tuple(r[:3])] = max(ob.get(tuple(r[:3]), 0), r[3])
    fc = {tuple(r[:2]): r for r in read("nevihte-napoved.csv", H2) if r[1] >= meja}
    jutri = danes + D.timedelta(days=1)
    if now.astimezone(TZ).hour >= 15:      # vedno ista starost napovedi: popoldne za naslednji dan
        manjka = [k for k in KRAJI if (k, str(jutri)) not in fc]
        with ThreadPoolExecutor(6) as ex:
            for r in ex.map(lambda k: poskusi("Nevihte " + k, napoved, k, jutri), manjka):
                if r:
                    fc[r[0], r[1]] = r
    par = {tuple(r[:2]): r for r in read("nevihte.csv", H3)}
    for (k, dan), r in fc.items():         # dan šteje šele, ko je mimo in je grmelo ali je dovolj ur opazovanih
        ure = {h: g for (a, b, h), g in ob.items() if a == k and b == dan}
        if dan < str(danes) and steje(ure):
            par[k, dan] = [k, dan, r[2], max(ure.values()), len(ure)]
    write("nevihte-opazovanja.csv", H1, [[*k, ob[k]] for k in sorted(ob)])
    write("nevihte-napoved.csv", H2, [fc[k] for k in sorted(fc)])
    write("nevihte.csv", H3, [par[k] for k in sorted(par, key=lambda q: (q[1], q[0]))])
    print(len(ob), "ur opazovanj,", len(fc), "napovedi neviht,", len(par), "primerjanih dni")

if __name__ == "__main__":
    main()
