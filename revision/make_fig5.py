"""Figure 5: mean SPBE by wave, Java vs outside Java, balanced four-wave sample.
Run: python make_fig5.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv build/img/fig5_waves.png
Needs pandas, numpy, matplotlib.
"""
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PANEL, S22, S23, OUT = sys.argv[1:5]


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu")
    return re.sub(r"[^a-z]", "", s)


df = pd.read_csv(PANEL)
df["java"] = df.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
df["log_pop"] = np.log(df.pop_2021_thousand)
kk = df[(df.type != "Provinsi") & df.spbe_2021.notna() & df.spbe_2024.notna() & (df.spbe_2021 > 1.0)]
d = kk.dropna(subset=["hdi_2021", "poverty_2021", "log_pop", "internet_2021"]).copy()
d["k"] = d.name.map(key)
for path, col in ((S22, "spbe_2022"), (S23, "spbe_2023")):
    s = pd.read_csv(path)
    s = s[s.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", col]].drop_duplicates("k")
    d = d.merge(s, on="k", how="left")
waves = ["spbe_2021", "spbe_2022", "spbe_2023", "spbe_2024"]
bal = d[d[waves].notna().all(axis=1)]
g = bal.groupby("java")[waves].mean()
years = [2021, 2022, 2023, 2024]

plt.rcParams.update({"font.family": "serif", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(figsize=(6.4, 3.9), dpi=300)
for j, c, lab in ((1, "#1f4e79", "Java"), (0, "#c55a11", "Outside Java")):
    ax.plot(years, g.loc[j].values, "o-", color=c, lw=2, ms=6, label=f"{lab} (n = {int((bal.java == j).sum())})")
    for x, y in zip(years, g.loc[j].values):
        ax.annotate(f"{y:.2f}", (x, y), textcoords="offset points", xytext=(0, 7 if j else -14), ha="center", fontsize=8.5)
for x, lab in ((2022.5, "Pedoman 6/2023"), (2023.5, "Pedoman 3/2024")):
    ax.axvline(x, color="grey", ls="--", lw=0.8)
    ax.text(x + 0.03, 1.8, lab, rotation=90, fontsize=7.5, color="grey", va="bottom")
gap = (g.loc[1] - g.loc[0]).values
ax.set_xticks(years)
ax.set_xticklabels([f"{y}\ngap {v:.2f}" for y, v in zip(years, gap)])
ax.set_ylabel("Mean SPBE index (1–5)")
ax.set_ylim(1.75, 4.1)
ax.legend(frameon=False, loc="upper left")
fig.tight_layout()
fig.savefig(OUT)
print("saved", OUT, "n =", len(bal), "gap", np.round(gap, 2))
