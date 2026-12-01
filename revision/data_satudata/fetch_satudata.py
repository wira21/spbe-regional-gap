"""Fetch SPBE index values (spbe_nilai) and stable agency codes (kode) from the official
Satu Data Aparatur Negara portal (KemenPAN-RB). The portal's CSV export omits the values,
so this reads the same page data the website itself loads (SvelteKit __data.json).

Output: spbe_satudata_values.csv  (tahun, kode, nama, spbe_nilai, spbe_predikat; de-duplicated)
Run: python fetch_satudata.py
"""
import csv
import json
import subprocess
import time
from pathlib import Path

BASE = "https://satudata.menpan.go.id/datasets/spbe/__data.json?tahun={y}&page={p}&x-sveltekit-invalidated=111"
HERE = Path(__file__).parent
UA = {"User-Agent": "Mozilla/5.0 (research data client)"}


def get(url):
    # curl uses the system certificate store (python.org builds may lack one)
    txt = subprocess.run(["curl", "-sS", "--max-time", "60", "-A", UA["User-Agent"], url],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(txt.splitlines()[0])


def decode(node):
    """Resolve SvelteKit 'devalue' index references for the dataset node."""
    data = node["data"]

    def val(i):
        v = data[i]
        if isinstance(v, dict):
            return {k: val(j) for k, j in v.items()}
        if isinstance(v, list):
            return [val(j) for j in v]
        return v
    root = data[0]
    return {k: val(root[k]) for k in ("tableData", "totalPages", "currentTahun")}


rows, log = [], []
for y in range(2018, 2026):
    page, total_pages = 1, None
    while total_pages is None or page <= total_pages:
        doc = get(BASE.format(y=y, p=page))
        node = next(n for n in doc["nodes"] if n and n.get("type") == "data" and "tableData" in str(n["data"][0]))
        d = decode(node)
        total_pages = d["totalPages"]
        for r in d["tableData"]["rows"]:
            rows.append({"tahun": int(r["tahun"]), "kode": r["kode"], "nama": r["nama"],
                         "spbe_nilai": float(r["spbe_nilai"]) if r["spbe_nilai"] not in (None, "") else None,
                         "spbe_predikat": r["spbe_predikat"]})
        page += 1
        time.sleep(0.3)
    log.append((y, total_pages, d["tableData"]["total"]))
    print(y, "pages", total_pages, "rows reported", d["tableData"]["total"], flush=True)

# exact duplicates (same year, code, value) are listing artefacts; keep one
seen, uniq, conflicts = set(), [], []
by_key = {}
for r in rows:
    k = (r["tahun"], r["kode"])
    if k in by_key and by_key[k]["spbe_nilai"] != r["spbe_nilai"]:
        conflicts.append((k, by_key[k]["spbe_nilai"], r["spbe_nilai"]))
    if (k, r["spbe_nilai"]) in seen:
        continue
    seen.add((k, r["spbe_nilai"]))
    by_key.setdefault(k, r)
    uniq.append(r)

with open(HERE / "spbe_satudata_values.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=["tahun", "kode", "nama", "spbe_nilai", "spbe_predikat"])
    w.writeheader()
    w.writerows(uniq)
print("rows fetched", len(rows), "after removing exact duplicates", len(uniq))
print("same code+year with different values:", len(conflicts), conflicts[:10])
