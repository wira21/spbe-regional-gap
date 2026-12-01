"""Checks behind the critique of revision 7.
(a) Province-by-province effects in each step: is East Java's 2022->2023 jump an outlier among
    all provinces, or are single-province swings of that size common?
(b) East Java over 2021->2023, skipping the 2022 monitoring round.
(c) 95% confidence intervals for the capacity placebos (what can they rule out?).
Run: python analysis_rev7_critique_checks.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PANEL, S22, S23 = sys.argv[1:4]
out = []


def p(s=""):
    out.append(s); print(s)


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu")
    return re.sub(r"[^a-z]", "", s)


def fit(f, ycol, cols, cluster=True):
    f = f.reset_index(drop=True)
    X = np.column_stack([np.ones(len(f))] + [f[c].values.astype(float) for c in cols]); y = f[ycol].values.astype(float)
    n, k = X.shape; XtXi = np.linalg.inv(X.T @ X); b = XtXi @ X.T @ y; e = y - X @ b
    provs = np.unique(f.province_2024.values); gi = np.searchsorted(provs, f.province_2024.values)
    Gm = np.zeros((n, len(provs))); Gm[np.arange(n), gi] = 1; G = len(provs)
    S = Gm.T @ (X * e[:, None]); V = XtXi @ (S.T @ S) @ XtXi * (G / (G - 1) * (n - 1) / (n - k))
    return dict(zip(["const"] + cols, zip(b, np.sqrt(np.diag(V))))), G


df = pd.read_csv(PANEL)
df["java"] = df.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
df["kota"] = (df.type == "Kota").astype(int)
df["log_pop"] = np.log(df.pop_2021_thousand)
kk = df[(df.type != "Provinsi") & df.spbe_2021.notna() & df.spbe_2024.notna() & (df.spbe_2021 > 1.0)]
ctrl = ["hdi_2021", "poverty_2021", "log_pop", "kota", "internet_2021"]
d = kk.dropna(subset=["spbe_2021"] + ctrl).copy()
d["k"] = d.name.map(key)
for path, col in ((S22, "spbe_2022"), (S23, "spbe_2023")):
    s = pd.read_csv(path)
    s = s[s.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", col]].drop_duplicates("k")
    d = d.merge(s, on="k", how="left")

steps = [("spbe_2021", "spbe_2022", "2021->2022"), ("spbe_2022", "spbe_2023", "2022->2023"),
         ("spbe_2023", "spbe_2024", "2023->2024"), ("spbe_2021", "spbe_2023", "2021->2023 (skips 2022)")]

p("(a) Each province's own effect (one province dummy at a time, change on previous score + 2021 controls)")
for prev, cur, lab in steps[:3]:
    s = d.dropna(subset=[prev, cur]).copy(); s["dy"] = s[cur] - s[prev]
    effs = []
    for pv, g in s.groupby("province_2024"):
        if len(g) < 3:
            continue
        s["pd"] = (s.province_2024 == pv).astype(int)
        c, _ = fit(s, "dy", [prev] + ctrl + ["pd"])
        effs.append((c["pd"][0], pv, len(g)))
    effs.sort(reverse=True)
    rank = [i for i, e in enumerate(effs) if e[1] == "Jawa Timur"][0] + 1
    p(f"  {lab}: {len(effs)} provinces with >= 3 regions; East Java rank {rank}; "
      f"provinces with effect >= +0.30: {sum(e[0] >= 0.30 for e in effs)}, <= -0.30: {sum(e[0] <= -0.30 for e in effs)}")
    p("    top 5: " + "; ".join(f"{pv} {b:+.2f} (n={n})" for b, pv, n in effs[:5]))
    p("    bottom 3: " + "; ".join(f"{pv} {b:+.2f} (n={n})" for b, pv, n in effs[-3:]))
p()

p("(b) East Java vs other Java over each step, including 2021->2023 without the 2022 round")
for prev, cur, lab in steps:
    s = d.dropna(subset=[prev, cur]).copy(); s["dy"] = s[cur] - s[prev]
    s["ej"] = (s.province_2024 == "Jawa Timur").astype(int)
    s["oj"] = ((s.java == 1) & (s.ej == 0)).astype(int)
    c, _ = fit(s, "dy", [prev] + ctrl + ["ej", "oj"])
    p(f"  {lab:24s} n={len(s)}  East Java {c['ej'][0]:+.3f}  other Java {c['oj'][0]:+.3f}")
p()

p("(c) Capacity placebos: 95% CI (t, df = clusters - 1)")
from math import isfinite
TCRIT = {33: 2.035, 34: 2.032}
nj = d.java == 0
tert = lambda col: (d[col] >= d.loc[nj, col].quantile(2 / 3)) & nj
groups = {"top-tercile HDI": tert("hdi_2021"), "cities": (d.kota == 1) & nj, "top-tercile population": tert("log_pop")}
for gname, mask in groups.items():
    d["hc"] = mask.astype(int)
    row = []
    for prev, cur, lab in steps[1:3]:
        s = d.dropna(subset=[prev, cur]).copy(); s["dy"] = s[cur] - s[prev]
        c, G = fit(s, "dy", [prev] + ctrl + ["java", "hc"])
        b, se = c["hc"]; t = TCRIT.get(G - 1, 2.03)
        row.append(f"{lab} {b:+.3f} [{b - t*se:+.2f}, {b + t*se:+.2f}]")
    p(f"  {gname:24s} " + "; ".join(row))

Path(__file__).with_name("results_rev7_critique_checks.txt").write_text("\n".join(out) + "\n")
