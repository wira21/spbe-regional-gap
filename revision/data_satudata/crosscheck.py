"""1) De-duplicate the Satu Data values (keep the most precise value per year x agency code).
2) Cross-check against (a) the visual 2022 transcription and (b) the 2021/2024 decree values
   used in the paper; report agreement after rounding to two decimals.
3) Report 2023 and 2025 coverage of the paper's 370-region sample.
Run: python crosscheck.py /path/to/spbe_regions_2021_2024.csv ../data_2022/spbe_2022_clean.csv
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent
PANEL, S22 = sys.argv[1], sys.argv[2]


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.").replace("provinsi", "prov")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu")
    return re.sub(r"[^a-z]", "", s)


def ndec(x):
    s = repr(x)
    return len(s.split(".")[1]) if "." in s else 0


raw = list(csv.DictReader(open(HERE / "spbe_satudata_values.csv", encoding="utf8")))
best, wide = {}, []
for r in raw:
    if r["spbe_nilai"] in ("", "None"):
        continue
    v = float(r["spbe_nilai"])
    k = (int(r["tahun"]), r["kode"])
    if k in best and abs(best[k]["v"] - v) > 0.0051:
        wide.append((k, best[k]["v"], v))
    if k not in best or ndec(v) > ndec(best[k]["v"]):
        best[k] = {"tahun": k[0], "kode": k[1], "nama": r["nama"], "v": v, "predikat": r["spbe_predikat"]}
clean = sorted(best.values(), key=lambda r: (r["tahun"], r["nama"]))
with open(HERE / "spbe_satudata_clean.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=["tahun", "kode", "nama", "spbe_nilai", "spbe_predikat"])
    w.writeheader()
    for r in clean:
        w.writerow({"tahun": r["tahun"], "kode": r["kode"], "nama": r["nama"], "spbe_nilai": r["v"], "spbe_predikat": r["predikat"]})
print("clean rows", len(clean), "| per year", dict(Counter(r["tahun"] for r in clean)))
print("same code+year differing by more than rounding:", wide or "none")

sd = defaultdict(dict)  # year -> key(name) -> value
for r in clean:
    sd[r["tahun"]][key(r["nama"])] = r["v"]


def compare(label, ours, year):
    hit = miss = agree = 0
    diffs = []
    for k, v in ours.items():
        if k not in sd[year]:
            miss += 1
            continue
        hit += 1
        s = round(sd[year][k] + 1e-9, 2)
        if abs(s - v) < 0.0051:
            agree += 1
        else:
            diffs.append((k, v, sd[year][k]))
    print(f"{label}: matched {hit}, not in Satu Data {miss}, agree after rounding {agree} ({agree/max(hit,1):.1%})")
    for d in diffs[:15]:
        print("   differs:", d)
    return diffs


t22 = {key(r["name"]): float(r["spbe_2022"]) for r in csv.DictReader(open(S22, encoding="utf8"))}
compare("2022 visual transcription vs Satu Data", t22, 2022)

panel = list(csv.DictReader(open(PANEL, encoding="utf8")))
compare("2021 decree values (paper) vs Satu Data", {key(p["name"]): float(p["spbe_2021"]) for p in panel if p["spbe_2021"]}, 2021)
compare("2024 decree values (paper) vs Satu Data", {key(p["name"]): float(p["spbe_2024"]) for p in panel if p["spbe_2024"]}, 2024)

java = re.compile(r"Jawa|Banten|Yogyakarta|Jakarta")
samp = [p for p in panel if p["type"] != "Provinsi" and p["spbe_2021"] and p["spbe_2024"] and float(p["spbe_2021"]) > 1.0]
for y in (2023, 2025):
    have = [p for p in samp if key(p["name"]) in sd[y]]
    jv = [p for p in have if java.search(p["province_2024"])]
    print(f"{y}: {len(have)} of {len(samp)} sample regions have a value (Java {len(jv)} of "
          f"{sum(1 for p in samp if java.search(p['province_2024']))})")
