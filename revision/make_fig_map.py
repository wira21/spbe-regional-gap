"""Map of the change in SPBE score 2022->2023 by regency and city (sample regions scored in both rounds).
Run: python make_fig_map.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv \
         data_spatial/IDN_ADM2_simplified.geojson build/img/fig_map_2223.png
"""
import json
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PatchCollection
from matplotlib.patches import Patch, Polygon

PANEL, S22, S23, GEO, OUT = sys.argv[1:6]


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu").replace("pangkajene dan", "pangkajene")
    return re.sub(r"[^a-z]", "", s)


pan = pd.read_csv(PANEL)
d = pan[(pan.type != "Provinsi") & pan.spbe_2021.notna() & pan.spbe_2024.notna() & (pan.spbe_2021 > 1.0)]
d = d.dropna(subset=["hdi_2021", "poverty_2021", "pop_2021_thousand", "internet_2021"]).copy()
d["k"] = d.name.map(key)
for path, col in ((S22, "spbe_2022"), (S23, "spbe_2023")):
    s = pd.read_csv(path); s = s[s.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", col]].drop_duplicates("k")
    d = d.merge(s, on="k", how="left")
d["ch"] = (d.spbe_2023 - d.spbe_2022).round(2)
d["kota"] = (d.type == "Kota").astype(int)
d["ej"] = d.province_2024 == "Jawa Timur"

geo = json.loads(Path(GEO).read_text())
feats = {}
for f in geo["features"]:
    nm = {"Mahakam Hulu": "Mahakam Ulu"}.get(f["properties"].get("shapeName", ""), f["properties"].get("shapeName", ""))
    feats.setdefault(key(nm), []).append(f["geometry"])


def geom_for(row):
    k = re.sub(r"ulusel$", "uluselatan", row.k)
    if k in feats and len(feats[k]) == 1:
        return feats[k][0]
    alt = re.sub(r"^kab", "", k)
    if row.kota == 0 and alt in feats and len(feats[alt]) == 1:
        return feats[alt][0]
    return None


d["geom"] = d.apply(geom_for, axis=1)
print("matched", d.geom.notna().sum(), "of", len(d), "| with change", d.ch.notna().sum(),
      "| unmatched:", sorted(d.loc[d.geom.isna(), "name"]))

BINS = [-np.inf, 0.4, 0.8, 1.2, np.inf]
COLS = ["#cce3fd", "#84b9f3", "#338ced", "#0e3d7e"]
LABS = ["below 0.4", "0.4 to 0.8", "0.8 to 1.2", "1.2 or more"]
NA = "#bdbdbd"
d["bin"] = pd.cut(d.ch, BINS, labels=False, right=False)


def rings(g):
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [np.array(p[0]) for p in polys]


matched_keys = set()
for g in d.geom.dropna():
    matched_keys.add(id(g))
background = [g for gs in feats.values() for g in gs if id(g) not in matched_keys]


def draw(ax, extent, lw, ej_lw):
    bg = [Polygon(r, closed=True) for g in background for r in rings(g)]
    ax.add_collection(PatchCollection(bg, facecolor="white", edgecolor="#cfcfcf", linewidth=lw))
    for _, r in d[d.geom.notna()].iterrows():
        fc = NA if np.isnan(r.bin) else COLS[int(r.bin)]
        ps = [Polygon(x, closed=True) for x in rings(r.geom)]
        ax.add_collection(PatchCollection(ps, facecolor=fc, edgecolor="white", linewidth=lw, zorder=2))
    for _, r in d[d.geom.notna() & d.ej].iterrows():
        ps = [Polygon(x, closed=True) for x in rings(r.geom)]
        ax.add_collection(PatchCollection(ps, facecolor="none", edgecolor="#222222", linewidth=ej_lw, zorder=3))
    ax.set_xlim(extent[0], extent[1]); ax.set_ylim(extent[2], extent[3]); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_color("#bbbbbb"); sp.set_linewidth(0.6)


plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"], "font.size": 9})
W, H = 7.2, 4.35
fig = plt.figure(figsize=(W, H))
ext_a, ext_b = (105.0, 116.4, -8.95, -5.75), (94.8, 141.2, -11.2, 6.2)
ha = W * (ext_a[3] - ext_a[2]) / (ext_a[1] - ext_a[0])
ax1 = fig.add_axes([0.0, (H - 0.22 - ha) / H, 1.0, ha / H])
draw(ax1, ext_a, 0.3, 0.9)
ax1.set_title("(a) Java, regencies and cities (East Java outlined)", fontsize=9, loc="left", pad=3)
box = dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.8)
for x, y, t in [(105.95, -6.95, "Banten"), (107.45, -7.95, "West Java"), (109.85, -7.95, "Central Java"),
                (110.45, -8.55, "Yogyakarta"), (113.3, -8.75, "East Java")]:
    ax1.text(x, y, t, fontsize=8, color="#222222", ha="center", va="center", bbox=box, zorder=5)
wb = 4.5; hb = wb * (ext_b[3] - ext_b[2]) / (ext_b[1] - ext_b[0])
ax2 = fig.add_axes([0.0, 0.02, wb / W, hb / H])
draw(ax2, ext_b, 0.12, 0.35)
ax2.set_title("(b) Indonesia", fontsize=9, loc="left", pad=3)
handles = [Patch(facecolor=c, edgecolor="#999999", linewidth=0.4, label=l) for c, l in zip(COLS, LABS)]
handles += [Patch(facecolor=NA, edgecolor="#999999", linewidth=0.4, label="not scored in 2022 or 2023"),
            Patch(facecolor="white", edgecolor="#999999", linewidth=0.4, label="not in sample")]
fig.legend(handles=handles, title="Change in SPBE score,\n2022 to 2023 (points)", loc="lower right",
           bbox_to_anchor=(0.99, 0.03), frameon=False, fontsize=8, title_fontsize=8, alignment="left")
fig.savefig(OUT, dpi=300)
for g, m in (("East Java", d.ej), ("Other Java", d.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta") & ~d.ej),
             ("Outside Java", ~d.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta"))):
    c = d.loc[m, "ch"].dropna()
    print(f"{g}: n={len(c)} median {c.median():.2f}  share >=0.8 {np.mean(c >= 0.8):.0%}  share <0.4 {np.mean(c < 0.4):.0%}"
          f"  min {c.min():.2f} max {c.max():.2f}")
