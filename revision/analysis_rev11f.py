"""Revision 11f: the 2025 scores on Satu Data Aparatur Negara.
Coverage of the 370-region sample, selection into the covered subset, and whether East Java's lead after 2023
persists in 2025 among the regions that have a 2025 score (descriptive only).

Run: python analysis_rev11f.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv \
         data_satudata/spbe_satudata_clean.csv
"""
import re
import sys
from pathlib import Path

import pandas as pd

PANEL, S22, S23, SD = sys.argv[1:5]
out = []


def p(s=""):
    out.append(str(s)); print(s, flush=True)


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.").replace("provinsi", "prov")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu").replace("pangkajene dan", "pangkajene")
    return re.sub(r"[^a-z]", "", s)


pan = pd.read_csv(PANEL)
d = pan[(pan.type != "Provinsi") & pan.spbe_2021.notna() & pan.spbe_2024.notna() & (pan.spbe_2021 > 1.0)].copy()
ctrl = ["hdi_2021", "poverty_2021", "pop_2021_thousand", "internet_2021"]
d = d.dropna(subset=ctrl)
d["k"] = d.name.map(key)
s22 = pd.read_csv(S22); s22 = s22[s22.type != "Provinsi"] if "type" in s22 else s22
s23 = pd.read_csv(S23); s23 = s23[s23.type != "Provinsi"]
d["spbe_2022"] = d.k.map(dict(zip(s22.name.map(key), s22.spbe_2022)))
d["spbe_2023"] = d.k.map(dict(zip(s23.name.map(key), s23.spbe_2023)))
sd = pd.read_csv(SD)
sd25 = sd[sd.tahun == 2025]
d["spbe_2025"] = d.k.map(dict(zip(sd25.nama.map(key), sd25.spbe_nilai)))
java = d.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta")
d["grp"] = "Outside Java"
d.loc[java, "grp"] = "Other Java"
d.loc[d.province_2024 == "Jawa Timur", "grp"] = "East Java"

p(f"Sample: {len(d)} regions; Satu Data 2025 rows in total: {len(sd25)}")
has = d.spbe_2025.notna()
p(f"With a 2025 score: {has.sum()} of {len(d)} ({has.mean():.0%}); provinces with any: "
  f"{d[has].province_2024.nunique()} of {d.province_2024.nunique()}")
for g in ["East Java", "Other Java", "Outside Java"]:
    m = d.grp == g
    p(f"  {g:13s} {has[m].sum():3d} of {m.sum():3d}")
p("\nSelection: mean score, regions with vs without a 2025 score")
for y in [2021, 2023, 2024]:
    c = f"spbe_{y}"
    for g in ["East Java", "Other Java", "Outside Java"]:
        m = d.grp == g
        p(f"  {y} {g:13s} with {d.loc[m & has, c].mean():.2f}  without {d.loc[m & ~has, c].mean():.2f}")

p("\nSame regions scored in 2022, 2023, 2024 and 2025: mean score and gap to regions outside Java")
b = d[d[["spbe_2022", "spbe_2023", "spbe_2024", "spbe_2025"]].notna().all(axis=1)]
p(f"  n = {len(b)} ({', '.join(f'{g} {(b.grp == g).sum()}' for g in ['East Java', 'Other Java', 'Outside Java'])})")
for y in [2021, 2022, 2023, 2024, 2025]:
    mm = b.groupby("grp")[f"spbe_{y}"].mean()
    p(f"  {y}: EJ {mm['East Java']:.2f}  other Java {mm['Other Java']:.2f}  outside {mm['Outside Java']:.2f}  "
      f"| gap EJ {mm['East Java'] - mm['Outside Java']:+.2f}  other Java {mm['Other Java'] - mm['Outside Java']:+.2f}")
ch = b.spbe_2025 - b.spbe_2024
p("  change 2024->2025: " + ", ".join(f"{g} {ch[b.grp == g].mean():+.2f} (median {ch[b.grp == g].median():+.2f})"
                                       for g in ["East Java", "Other Java", "Outside Java"]))
p("  East Java regions: " + "; ".join(f"{r['name'].replace('Pemerintah ', '')} {r.spbe_2022:.2f}/{r.spbe_2023:.2f}/"
                                     f"{r.spbe_2024:.2f}/{r.spbe_2025:.2f}" for _, r in b[b.grp == 'East Java'].iterrows()))
r = d[(d.grp == "East Java")]
p(f"  East Java 2022->2023 gain, regions with vs without a 2025 score: "
  f"{(r.spbe_2023 - r.spbe_2022)[has].mean():.2f} vs {(r.spbe_2023 - r.spbe_2022)[~has].mean():.2f}")
Path(__file__).with_name("results_rev11f.txt").write_text("\n".join(out) + "\n", encoding="utf8")
