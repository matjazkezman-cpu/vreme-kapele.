"""Pripravi uradna opozorila in pomorsko napoved DHMZ za aplikacijo Jadran."""
import json, os, shutil, time
import xml.etree.ElementTree as X
OUT = "_site/jadran/podatki/"
try:
    cas = json.load(open(OUT + "cas.json", encoding="utf-8"))
except (OSError, ValueError):
    cas = {}
for f, koren in {"cap0.xml": "alert", "cap1.xml": "alert", "cap2.xml": "alert", "pomorci.xml": "Prognoza_pomorci"}.items():
    try:
        if not X.parse("j-" + f).getroot().tag.endswith(koren):
            raise ValueError("napacna vsebina")
        shutil.move("j-" + f, OUT + f)
        cas[f] = int(time.time())
    except (OSError, X.ParseError, ValueError) as e:   # ostane zadnja datoteka s svojim casom
        print(f"::warning::Jadran {f}: {e}")
cas = {f: t for f, t in cas.items() if os.path.exists(OUT + f)}
json.dump(cas, open(OUT + "cas.json", "w", encoding="utf-8"))
print(cas)
