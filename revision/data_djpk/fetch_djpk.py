"""Download December (full-year) APBD realisation for every regional government from the DJPK SIKD portal.

Source: https://djpk.kemenkeu.go.id/portal/data/apbd (Ministry of Finance, Directorate General of Fiscal Balance).
Uses curl (this Python build lacks CA certificates). Run: python fetch_djpk.py 2021
Writes raw_<year>/<prov>_<pemda>.xml (the portal's Excel-XML export) and pemda_<year>.json (code -> name).
"""
import json, subprocess, sys, time
from pathlib import Path

YEAR = sys.argv[1] if len(sys.argv) > 1 else "2021"
HERE = Path(__file__).resolve().parent
RAW = HERE / f"raw_{YEAR}"; RAW.mkdir(exist_ok=True)
BASE = "https://djpk.kemenkeu.go.id/portal"


def get(url):
    for _ in range(4):
        r = subprocess.run(["curl", "-s", "--max-time", "60", url], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout:
            return r.stdout
        time.sleep(3)
    raise RuntimeError(url)


provs = json.loads(get(f"{BASE}/provinsi/{YEAR}"))
names = {}
for p, pname in provs.items():
    if p == "--":
        continue
    pemdas = json.loads(get(f"{BASE}/pemda/{p}/{YEAR}"))
    for k, nm in pemdas.items():
        if k == "--":
            continue
        names[f"{p}_{k}"] = {"province": pname, "name": nm}
        out = RAW / f"{p}_{k}.xml"
        if not out.exists():
            out.write_text(get(f"{BASE}/csv_apbd?type=apbd&periode=12&tahun={YEAR}&provinsi={p}&pemda={k}"))
            time.sleep(0.3)
(HERE / f"pemda_{YEAR}.json").write_text(json.dumps(names, ensure_ascii=False, indent=1))
print(len(names), "regional governments")
