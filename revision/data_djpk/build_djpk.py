"""Combine the DJPK SIKD downloads (djpk_2021_part*.psv) into djpk_2021.csv.

Source: Ministry of Finance, DJPK, Portal Data SIKD (https://djpk.kemenkeu.go.id/portal/data/apbd), APBD 2021,
period 12 (full-year realisation). Each part file has one row per regional government:
  key (province code _ pemda code) | province | name | rev_mn | pad_mn | tc_mn
where rev = Pendapatan Daerah, pad = Pendapatan Asli Daerah, tc = Pendapatan Transfer Pemerintah Pusat,
all realisation in Rp million. The portal was read through a browser because it refuses plain HTTP clients from
this network; the values were copied from its Excel-XML export without change apart from rounding to Rp million.
Run: python build_djpk.py
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = {}
for f in sorted(HERE.glob("djpk_2021_part*.psv")):
    for r in csv.DictReader(f.open(encoding="utf8"), delimiter="|"):
        rows[r["key"]] = r
with (HERE / "djpk_2021.csv").open("w", newline="", encoding="utf8") as fh:
    w = csv.writer(fh)
    w.writerow(["key", "province", "name", "rev", "pad", "tc"])
    for k in sorted(rows):
        r = rows[k]
        w.writerow([k, r["province"], r["name"]] + [int(r[c]) * 1_000_000 for c in ("rev_mn", "pad_mn", "tc_mn")])
print(len(rows), "regional governments written to djpk_2021.csv")
