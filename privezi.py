"""Boje, sidrišča, marine, pristanišča in gorivo ob Jadranu iz OpenStreetMap (ODbL), z odprtostjo vsakega sidrišča po 16 smereh.
Bere enkrat na teden. Javni strežniki Overpass so deljeni: ena poizvedba naenkrat, s premori, ob zavrnitvi brez ponavljanja na istem strežniku."""
import json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request
import numpy as np

OUT = "_site/jadran/podatki/privezi.json"
STREZNIKI = ["https://overpass-api.de/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
OKVIR = "39.9,12.1,45.85,19.7"
# obalo beremo po pasovih, da posamezna poizvedba ni prevelika
PASOVI = ["39.9,12.1,42.2,19.7", "42.2,12.1,43.1,19.7", "43.1,12.1,43.7,17.8", "43.7,12.1,44.3,16.5", "44.3,12.1,45.0,16.0", "45.0,12.1,45.85,15.0"]
UA = "vreme-kapele/1.0 (+https://github.com/matjazkezman-cpu/vreme-kapele.)"
MESTA = f"""[out:json][timeout:170][bbox:{OKVIR}];(
nwr["seamark:type"~"^(mooring|anchorage|anchor_berth)$"];
nwr["seamark:type"="buoy_special_purpose"]["seamark:buoy_special_purpose:category"~"mooring"];
nwr["mooring"="buoy"];nwr["mooring"="anchorage"];
nwr["leisure"="marina"];nwr["seamark:type"="harbour"];nwr["harbour"="yes"]["name"];
nwr["waterway"="fuel"];nwr["amenity"="fuel"]["boat"="yes"];);out center tags;"""
IMENA = f'[out:json][timeout:120][bbox:{OKVIR}];(nwr["natural"="bay"]["name"];);out center tags;'
zavrnili = set()

def overpass(q):
    for s in STREZNIKI:
        if s in zavrnili: continue
        try:
            r = urllib.request.Request(s, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": UA})
            j = json.loads(urllib.request.urlopen(r, timeout=240).read())
            if j.get("remark", "").startswith("runtime error"): raise ValueError(j["remark"][:120])
            time.sleep(8); return j["elements"]
        except urllib.error.HTTPError as e: print("  ", s, e.code, flush=True); zavrnili.add(s)      # 429 in 504: strežnika ne nadlegujemo
        except Exception as e: print("  ", s, type(e).__name__, str(e)[:120], flush=True); zavrnili.add(s)
        time.sleep(15)
    raise SystemExit("::warning::Privezi: strežniki OpenStreetMap ne odgovarjajo, ostanejo zadnji podatki")

nm = lambda a, b: math.hypot((a[0] - b[0]) * 60, (a[1] - b[1]) * 60 * math.cos(math.radians(a[0])))
lega = lambda e: [e["lat"], e["lon"]] if "lat" in e else [e["center"]["lat"], e["center"]["lon"]] if "center" in e else None

def vrsta(t):
    """b = boja za privez, s = sidrišče, m = marina, p = pristanišče, g = gorivo, None = ni za jahte."""
    s, k = t.get("seamark:type", ""), t.get("seamark:mooring:category", "")
    if t.get("waterway") == "fuel" or t.get("amenity") == "fuel": return "g"
    if t.get("leisure") == "marina" or "marina" in t.get("seamark:harbour:category", ""): return "m"
    if s == "mooring": return "b" if not k or "buoy" in k else None       # stebri, verige in stene niso boje
    if s == "buoy_special_purpose" or t.get("mooring") == "buoy": return "b"
    if s in ("anchorage", "anchor_berth") or t.get("mooring") == "anchorage":
        c = t.get("seamark:anchorage:category", "")
        return None if re.search(r"deep_water|tanker|explosives|quarantine|sea_?plane|nuclear", c) else "b" if "small_craft_mooring" in c else "s"
    if re.search(r"tanker|container|ro-?ro|naval|shipyard|timber|bulk", t.get("seamark:harbour:category", "")): return None
    return "p"

def lastnosti(t):
    """Le podatki, ki so v viru res vpisani."""
    g = lambda *k: next((str(t[x]).strip()[:90] for x in k if t.get(x)), "")
    o = {"gl": g("depth", "seamark:anchorage:depth", "seamark:depth"), "dno": g("seamark:seabed_area:surface", "seabed", "surface:underwater"), "vhf": g("vhf", "vhf_channel", "seamark:harbour:channel", "seamark:communication_channel", "communication:vhf"),
         "tel": g("phone", "contact:phone"), "splet": g("website", "contact:website", "url"), "mest": g("capacity", "seamark:harbour:berths"), "dolz": g("maxlength", "seamark:mooring:maximum_length", "maxlength:boat"),
         "cena": "da" if t.get("fee") == "yes" else "ne" if t.get("fee") == "no" else "", "vodi": g("operator"), "ure": g("opening_hours")}
    if o["splet"] and not re.match(r"https?://[^\s\"'<>]+$", o["splet"]): o["splet"] = "https://" + o["splet"] if re.match(r"[\w.-]+\.[a-z]{2,}(/[^\s\"'<>]*)?$", o["splet"]) else ""
    if t.get("access") in ("private", "no") or t.get("mooring") == "private": o["zas"] = 1
    return {k: v for k, v in o.items() if v}

def odprtost(mesta, seg):
    """Za vsako mesto po 16 smereh: kako daleč je v tej smeri prvo kopno. 0 <0,25; 1 <0,5; 2 <1; 3 <2; 4 <4; 5 <7; 6 več NM."""
    ME = np.array([.25, .5, 1, 2, 4, 7]); A, B = seg[:, 0], seg[:, 1]
    # odseki po celicah 0,1 stopinje
    C = {}
    for i, (y, x) in enumerate(np.floor((A + B) / 2 * 10).astype(int)): C.setdefault((y, x), []).append(i)
    C = {k: np.array(v) for k, v in C.items()}
    for m in mesta:
        la, lo = m["c"]; y, x = math.floor(la * 10), math.floor(lo * 10)
        I = [C[k] for k in ((y + j, x + i) for j in range(-2, 3) for i in range(-2, 3)) if k in C]
        if not I: continue
        I = np.concatenate(I); f = np.array([60.0, 60 * math.cos(math.radians(la))]); P = (A[I] - m["c"]) * f; Q = (B[I] - m["c"]) * f
        E = Q - P; v = ""
        for k in range(16):
            u = np.array([math.cos(k * math.pi / 8), math.sin(k * math.pi / 8)])          # (sever, vzhod)
            d = u[0] * E[:, 1] - u[1] * E[:, 0]; ok = np.abs(d) > 1e-12; dd = np.where(ok, d, 1)
            r = (P[:, 0] * E[:, 1] - P[:, 1] * E[:, 0]) / dd; s = (P[:, 0] * u[1] - P[:, 1] * u[0]) / dd
            z = r[ok & (r > 0) & (s >= 0) & (s <= 1)]
            v += str(int(np.searchsorted(ME, z.min(), "right")) if len(z) else 6)
        m["f"] = v

# Črta po hrbtu Italije: kar je zahodno od nje, je Tirensko morje. Skadrsko jezero prav tako ni Jadran.
HRBET = ([39.9, 41.0, 42.0, 42.9, 43.6, 44.3, 46.0], [16.9, 15.5, 14.2, 13.4, 12.9, 11.9, 11.9])
def jadran(c):
    la, lo = c
    return lo > np.interp(la, *HRBET) and not (la > 42.04 and lo > 19.2) and not (la > 42.2 and lo > 19.0)
# Označena sidrišča pred velikimi pristanišči (FA1, 3BC Zone) so za tovorne ladje.
LADJE = re.compile(r"(?=.*\d)[A-Z0-9]{1,4}( zone)?|.*\bzone", re.I)

def sestavi(el, zalivi):
    M = []
    for e in el:
        t, c = e.get("tags", {}), lega(e); v = c and jadran(c) and vrsta(t)
        if v == "s" and LADJE.fullmatch((t.get("name") or t.get("seamark:name") or "").strip()): continue
        if v: M.append({"v": v, "n": (t.get("name:sl") or t.get("name") or t.get("seamark:name") or "").strip()[:70], "c": [round(c[0], 5), round(c[1], 5)], **lastnosti(t)})
    # posamezne boje v istem zalivu postanejo eno polje
    out, boje = [m for m in M if m["v"] != "b"], sorted((m for m in M if m["v"] == "b"), key=lambda m: m["c"])
    pol = []
    for b in boje:
        p = next((p for p in reversed(pol) if any(nm(q["c"], b["c"]) < .12 for q in p)), None)
        zdr = [q for q in pol if q is not p and any(nm(r["c"], b["c"]) < .12 for r in q)] if p else []
        for q in zdr: p.extend(q); pol.remove(q)
        p.append(b) if p is not None else pol.append([b])
    for p in pol:
        s = {"v": "b", "n": next((q["n"] for q in p if q["n"] and not re.fullmatch(r"[\w./ -]{0,4}\d+", q["n"])), ""), "c": [round(sum(q["c"][i] for q in p) / len(p), 5) for i in (0, 1)], "k": len(p)}
        for q in p:
            for k, w in q.items():
                if k not in s and k != "zas": s[k] = w
        if all(q.get("zas") for q in p): s["zas"] = 1
        # polje, ki je vrisano kot območje, šteje toliko mest, kot jih je vpisanih
        out.append(s)
    # ista marina je pogosto vpisana dvakrat
    cist = []
    for m in sorted(out, key=lambda m: (not m["n"], -len(m))):
        if any(q["v"] == m["v"] and nm(q["c"], m["c"]) < (.3 if m["v"] in "mp" else .05) for q in cist): continue
        if m["v"] == "p" and any(q["v"] == "m" and nm(q["c"], m["c"]) < .15 for q in cist): continue
        cist.append(m)
    Z = [(e["tags"]["name"], lega(e)) for e in zalivi if lega(e)]
    for m in cist:
        if not m["n"] and Z:
            z = min(Z, key=lambda z: nm(z[1], m["c"])); d = nm(z[1], m["c"])
            if d < .6: m["z"] = z[0][:70]      # ime zaliva v bližini, ne ime mesta
    return cist

def main():
    try: star = json.load(open(OUT))
    except Exception: star = {}
    if "--zdaj" not in sys.argv and time.time() - star.get("cas", 0) < 6 * 86400: print("Privezi so sveži"); return
    el = overpass(MESTA); print("Mesta:", len(el), flush=True)
    zal = overpass(IMENA); print("Zalivi:", len(zal), flush=True)
    M = sestavi(el, zal); S = []
    for p in PASOVI:
        L = overpass(f'[out:json][timeout:200];way["natural"="coastline"]({p});out geom;'); print("Obala", p, len(L), flush=True)
        for w in L:
            g = np.array([[q["lat"], q["lon"]] for q in w.get("geometry", []) if q])
            if len(g) > 1: S.append(np.stack([g[:-1], g[1:]], 1))
    S = np.concatenate(S); odprtost([m for m in M if m["v"] in "bs"], S)
    st = {v: sum(m["v"] == v for m in M) for v in "bsmpg"}; print("Privezi:", len(M), st, "odsekov obale", len(S), "bojev skupaj", sum(m.get("k", 0) for m in M))
    if len(M) < 200 or len(M) < .5 * len(star.get("mesta", [])): raise SystemExit("::error::Privezi: premalo podatkov, ostanejo zadnji")
    M.sort(key=lambda m: m["c"]); os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"cas": int(time.time()), "mesta": M}, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
if __name__ == "__main__": main()
