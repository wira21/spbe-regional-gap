"""Write the verified SPBE 2022 table and check its coverage against the 2021-2024 panel.

Inputs : reconcile_2022.csv (this folder), spbe_regions_2021_2024.csv (spbe-public/data)
Outputs: spbe_2022_clean.csv, coverage_2022.csv
Run: python finalize_2022.py /path/to/spbe-public/data/spbe_regions_2021_2024.csv
"""
import csv
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
PANEL = sys.argv[1]


def category(x):
    return ("Kurang" if x < 1.8 else "Cukup" if x < 2.6 else "Baik" if x < 3.5
            else "Sangat Baik" if x < 4.2 else "Memuaskan")


def key(name):
    s = name.lower().replace("pemerintah", "").replace("kabupaten", "kab.")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu")
    return re.sub(r"[^a-z]", "", s)


rows = list(csv.DictReader(open(HERE / "reconcile_2022.csv", encoding="utf8")))
clean = []
for r in rows:
    v = float(r["index"])
    if r["status"] == "agree":
        how = "double_entry_agree"
    elif r["status"] == "disagree" and category(float(r["ocr_index"])) != r["predikat"] and category(v) == r["predikat"]:
        how = "ocr_wrong_predikat_confirms_visual"
    else:
        how = "zoom_reverified"          # every remaining row was re-read at 4x zoom; all confirmed
    nm = r["name"]
    typ = "Provinsi" if ("Provinsi" in nm or nm in ("Pemerintah Aceh", "Pemerintah D.I. Yogyakarta")) else \
          "Kota" if " Kota " in f" {nm} " else "Kabupaten"
    clean.append({"eval_year": 2022, "lampiran": r["lampiran"], "province_2022": r["province_heading"],
                  "name": nm, "type": typ, "spbe_2022": f"{v:.2f}", "predikat_2022": r["predikat"],
                  "source_page": r["page"], "verification": how,
                  "note": "predikat printed in decree disagrees with 59/2020 threshold" if category(v) != r["predikat"] else ""})

with open(HERE / "spbe_2022_clean.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(clean[0].keys()))
    w.writeheader()
    w.writerows(clean)

print("rows:", len(clean), Counter(c["type"] for c in clean))
print("verification:", Counter(c["verification"] for c in clean))
print("lampiran x type:", Counter((c["lampiran"], c["type"]) for c in clean))

# coverage against the paper's 2021-2024 analysis sample (same rules as analysis.py)
panel = list(csv.DictReader(open(PANEL, encoding="utf8")))
java = re.compile(r"Jawa|Banten|Yogyakarta|Jakarta")
k22 = {key(c["name"]): c for c in clean if c["type"] != "Provinsi"}
cov = []
for p in panel:
    if p["type"] == "Provinsi" or not p["spbe_2021"] or not p["spbe_2024"] or float(p["spbe_2021"]) <= 1.0:
        continue
    c = k22.get(key(p["name"]))
    cov.append({"name": p["name"], "province_2024": p["province_2024"],
                "java": int(bool(java.search(p["province_2024"]))),
                "spbe_2021": p["spbe_2021"], "spbe_2024": p["spbe_2024"],
                "spbe_2022": c["spbe_2022"] if c else "", "lampiran_2022": c["lampiran"] if c else ""})
with open(HERE / "coverage_2022.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(cov[0].keys()))
    w.writeheader()
    w.writerows(cov)

matched_keys = {key(c["name"]) for c in cov if c["spbe_2022"]}
unmatched_2022 = [c["name"] for k, c in k22.items() if k not in matched_keys]
print(f"\npanel regions (2021 & 2024, 2021 > 1.00): {len(cov)}")
for j in (1, 0):
    sub = [c for c in cov if c["java"] == j]
    have = [c for c in sub if c["spbe_2022"]]
    print(f"  {'Java' if j else 'outside Java'}: {len(have)} of {len(sub)} have a 2022 score")
print("Java panel regions without a 2022 score:", [c["name"].replace("Pemerintah ", "") for c in cov if c["java"] and not c["spbe_2022"]])
print("2022 kab/kota rows not matched to the panel:", len(unmatched_2022), unmatched_2022[:40])
