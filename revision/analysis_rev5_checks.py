"""Referee checks on revision 4.

1. Reproduce numbers printed in the paper that no script produced:
   Model C (rank change) and Model A2 with province-clustered SEs; the 2024 Java gap
   over all regencies/cities scored in 2024 (Limitation 6).
2. Falsification of H4 and its mechanism:
   a. Step-level randomisation inference: move the Java label to every set of five
      provinces; is the 2022->2023 Java coefficient unusual for that step?
   b. Capacity placebo: if the 2023 jump reflects documentation capacity, high-capacity
      regions OUTSIDE Java (top-tercile HDI, cities, top-tercile population, top-tercile
      2021 score) should also gain more in 2022->2023 and not in 2021->2022.
   c. Leave-one-Java-province-out for each step.
Run: python analysis_rev5_checks.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
Writes results_rev5_checks.txt
"""
import math
import re
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

PANEL, S22, S23 = sys.argv[1:4]
out = []


def p(s=""):
    out.append(s)
    print(s, flush=True)


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu")
    return re.sub(r"[^a-z]", "", s)


def tpv(t, d):
    x = d / (d + t * t)
    a, b = d / 2, 0.5
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    def cf(a, b, x):
        qab, qap, qam = a + b, a + 1, a - 1
        c, d_ = 1.0, 1 / (1 - qab * x / qap); h = d_
        for m in range(1, 300):
            m2 = 2 * m
            aa = m * (b - m) * x / ((qam + m2) * (a + m2)); d_ = 1 / (1 + aa * d_); c = 1 + aa / c; h *= d_ * c
            aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2)); d_ = 1 / (1 + aa * d_); c = 1 + aa / c
            de = d_ * c; h *= de
            if abs(de - 1) < 1e-14:
                break
        return h
    return math.exp(lbt) * cf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - math.exp(lbt) * cf(b, a, 1 - x) / b


def crve(frame, ycol, cols, Xover=None):
    f = frame.reset_index(drop=True)
    provs = np.unique(f.province_2024.values)
    gi = np.searchsorted(provs, f.province_2024.values)
    Gm = np.zeros((len(f), len(provs))); Gm[np.arange(len(f)), gi] = 1
    X = np.column_stack([np.ones(len(f))] + [f[c].values.astype(float) for c in cols]) if Xover is None else Xover
    y = f[ycol].values.astype(float)
    n, k = X.shape; G = len(provs)
    XtXi = np.linalg.inv(X.T @ X); b = XtXi @ X.T @ y; e = y - X @ b
    S = Gm.T @ (X * e[:, None])
    V = XtXi @ (S.T @ S) @ XtXi * (G / (G - 1) * (n - 1) / (n - k))
    r2 = 1 - e @ e / ((y - y.mean()) @ (y - y.mean()))
    return dict(zip(["const"] + cols, zip(b, np.sqrt(np.diag(V))))), r2, G, gi, X, y, Gm


df = pd.read_csv(PANEL)
df["java"] = df.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
df["kota"] = (df.type == "Kota").astype(int)
df["log_pop"] = np.log(df.pop_2021_thousand)
kk = df[(df.type != "Provinsi") & df.spbe_2021.notna() & df.spbe_2024.notna() & (df.spbe_2021 > 1.0)]
ctrl = ["hdi_2021", "poverty_2021", "log_pop", "kota", "internet_2021"]
d = kk.dropna(subset=["spbe_2021"] + ctrl).copy()

# ---------- 1. reproduce unreproduced numbers ----------
p("1. Numbers in the paper with no producing script")
d["rank_change"] = d.spbe_2024.rank(pct=True) - d.spbe_2021.rank(pct=True)
c, r2, G, *_ = crve(d, "rank_change", ["spbe_2021"] + ctrl[:4] + ["java", "internet_2021"])
p(f"  Model C, clustered (n={len(d)}, R2={r2:.3f}); paper prints t: spbe_2021 -16.63, HDI 3.13, poverty -1.61, "
  f"log pop 2.76, city -0.69, Java 4.14, internet 2.55")
p("   " + ", ".join(f"{k} {v[0]:.3f} [t {v[0]/v[1]:.2f}]" for k, v in c.items() if k != "const"))
d["rank21"] = d.spbe_2021.rank(pct=True)
c, r2, *_ = crve(d, "rank_change", ["rank21"] + ctrl[:4] + ["java", "internet_2021"])
p(f"  Model C with the 2021 RANK as starting control (R2={r2:.3f}): Java {c['java'][0]:.3f} [t {c['java'][0]/c['java'][1]:.2f}]")
dd = d.dropna(subset=["innovation_2024"])
cols = ["hdi_2024", "poverty_2024", "log_pop", "kota", "java", "internet_2024", "innovation_2024"]
c, r2, *_ = crve(dd, "spbe_2024", cols)
p(f"  Model A2, clustered (n={len(dd)}, R2={r2:.3f}); paper prints innovation 0.008 t=4.93 'clustered', Java 0.543")
p(f"   innovation {c['innovation_2024'][0]:.4f} [t {c['innovation_2024'][0]/c['innovation_2024'][1]:.2f}], "
  f"Java {c['java'][0]:.3f} [t {c['java'][0]/c['java'][1]:.2f}]")
all24 = df[(df.type != "Provinsi") & df.spbe_2024.notna()]
g = all24.groupby("java").spbe_2024.mean()
p(f"  Java gap 2024 over all {len(all24)} regencies/cities scored in 2024: {g.loc[1]-g.loc[0]:.3f} (paper: 1.02)")
p()

# ---------- panel ----------
d["k"] = d.name.map(key)
for path, col in ((S22, "spbe_2022"), (S23, "spbe_2023")):
    s = pd.read_csv(path)
    s = s[s.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", col]].drop_duplicates("k")
    d = d.merge(s, on="k", how="left")
steps = [("spbe_2021", "spbe_2022", "2021->2022"), ("spbe_2022", "spbe_2023", "2022->2023"),
         ("spbe_2023", "spbe_2024", "2023->2024")]

# ---------- 2a. step-level randomisation inference ----------
p("2a. Randomisation inference by step: Java label moved to every set of 5 of the provinces")
for prev, cur, lab in steps:
    s = d.dropna(subset=[prev, cur]).copy(); s["dy"] = s[cur] - s[prev]
    cols = [prev] + ctrl + ["java"]
    c, _, G, gi, X, y, Gm = crve(s, "dy", cols)
    j = len(cols)
    t_obs = c["java"][0] / c["java"][1]
    n, k = X.shape; adj = G / (G - 1) * (n - 1) / (n - k)
    jprov = np.unique(gi[X[:, j] == 1])
    ts, bs = [], []
    for combo in combinations(range(G), len(jprov)):
        X[:, j] = np.isin(gi, combo)
        XtX = X.T @ X
        if abs(np.linalg.det(XtX)) < 1e-9:
            continue
        XtXi = np.linalg.inv(XtX); b = XtXi @ X.T @ y; e = y - X @ b
        S = Gm.T @ (X * e[:, None]); V = XtXi @ (S.T @ S) @ XtXi * adj
        ts.append(b[j] / math.sqrt(V[j, j])); bs.append(b[j])
    ts, bs = np.abs(np.array(ts)), np.array(bs)
    p(f"  {lab}: Java coef {c['java'][0]:.3f}, t {t_obs:.2f}; RI p (|t|) = {np.mean(ts >= abs(t_obs) - 1e-12):.4f}; "
      f"share of 5-province sets with coef >= Java's = {np.mean(bs >= c['java'][0] - 1e-12):.4f} (of {len(ts)})")
p()

# ---------- 2b. capacity placebo outside Java ----------
p("2b. Capacity placebo: high-capacity regions OUTSIDE Java, coefficient by step")
nj = d.java == 0
tert = lambda col: (d[col] >= d.loc[nj, col].quantile(2 / 3)) & nj
groups = {"top-tercile HDI outside Java": tert("hdi_2021"),
          "cities outside Java": (d.kota == 1) & nj,
          "top-tercile population outside Java": tert("log_pop"),
          "top-tercile 2021 SPBE outside Java": tert("spbe_2021")}
for gname, mask in groups.items():
    d["hc"] = mask.astype(int)
    row = []
    for prev, cur, lab in steps:
        s = d.dropna(subset=[prev, cur]).copy(); s["dy"] = s[cur] - s[prev]
        c, _, G, *_ = crve(s, "dy", [prev] + ctrl + ["java", "hc"])
        b, se = c["hc"]
        row.append(f"{lab} {b:+.3f} (p {tpv(b/se, G-1):.2f})")
    p(f"  {gname:38s} n={int(mask.sum()):3d}: " + "; ".join(row))
p("  (Java coefficient in the same models stays as in Table 6; controls include the previous score.)")
p()

# ---------- 2c. leave one Java province out ----------
p("2c. Leave one Java province out, Java coefficient by step (with previous score)")
jprovs = sorted(d.loc[d.java == 1, "province_2024"].unique())
for prev, cur, lab in steps:
    vals = []
    for jp in jprovs:
        s = d[(d.province_2024 != jp)].dropna(subset=[prev, cur]).copy(); s["dy"] = s[cur] - s[prev]
        c, _, G, *_ = crve(s, "dy", [prev] + ctrl + ["java"])
        vals.append((jp, c["java"][0], c["java"][0] / c["java"][1]))
    p(f"  {lab}: " + "; ".join(f"drop {jp} {b:.3f} (t {t:.2f})" for jp, b, t in vals))

Path(__file__).with_name("results_rev5_checks.txt").write_text("\n".join(out) + "\n")

# ---------- 2d. one-sided RI (H4 is directional) and East Java vs rest of Java ----------
p()
p("2d. One-sided randomisation inference (signed t >= observed) and East Java split, by step")
for prev, cur, lab in steps:
    s = d.dropna(subset=[prev, cur]).copy(); s["dy"] = s[cur] - s[prev]
    cols = [prev] + ctrl + ["java"]
    c, _, G, gi, X, y, Gm = crve(s, "dy", cols)
    j = len(cols); t_obs = c["java"][0] / c["java"][1]
    n, k = X.shape; adj = G / (G - 1) * (n - 1) / (n - k)
    jprov = np.unique(gi[X[:, j] == 1]); ts = []
    for combo in combinations(range(G), len(jprov)):
        X[:, j] = np.isin(gi, combo); XtX = X.T @ X
        if abs(np.linalg.det(XtX)) < 1e-9:
            continue
        XtXi = np.linalg.inv(XtX); b = XtXi @ X.T @ y; e = y - X @ b
        S = Gm.T @ (X * e[:, None]); V = XtXi @ (S.T @ S) @ XtXi * adj
        ts.append(b[j] / math.sqrt(V[j, j]))
    s["jatim"] = (s.province_2024 == "Jawa Timur").astype(int)
    s["java_other"] = ((s.java == 1) & (s.jatim == 0)).astype(int)
    c2, _, G2, *_ = crve(s, "dy", [prev] + ctrl + ["jatim", "java_other"])
    p(f"  {lab}: one-sided RI p = {np.mean(np.array(ts) >= t_obs - 1e-12):.4f} | East Java {c2['jatim'][0]:+.3f} "
      f"(t {c2['jatim'][0]/c2['jatim'][1]:.2f}), other Java {c2['java_other'][0]:+.3f} "
      f"(t {c2['java_other'][0]/c2['java_other'][1]:.2f})")
Path(__file__).with_name("results_rev5_checks.txt").write_text("\n".join(out) + "\n")

# ---------- 2e. how widely was the 2022->2023 gain spread? (raw changes, regions with both scores) ----------
p()
p("2e. Spread of raw 2022->2023 gains, regencies/cities in the decrees")
s22 = pd.read_csv(S22); s22 = s22[s22.type != "Provinsi"][["name", "province_2022", "spbe_2022"]]
s23 = pd.read_csv(S23); s23 = s23[s23.type != "Provinsi"][["name", "spbe_2023"]]
m = s22.merge(s23, on="name")
m["chg"] = m.spbe_2023 - m.spbe_2022
m["grp"] = np.where(m.province_2022 == "Jawa Timur", "East Java",
                    np.where(m.province_2022.str.contains("Jawa|Banten|Yogyakarta"), "Other Java", "Outside Java"))
for gname, g in m.groupby("grp"):
    p(f"  {gname:13s} n={len(g):3d}  median {g.chg.median():.2f}  mean {g.chg.mean():.2f}  share >= 0.8: {(g.chg >= 0.8).mean():.2f}")
ej = s23.merge(pd.read_csv(S23)[["name", "province_heading", "type"]], on="name")
ej = ej[(ej.province_heading == "Jawa Timur") & (ej.type != "Provinsi")]
p(f"  East Java mean 2023 over all {len(ej)} regencies/cities: {ej.spbe_2023.mean():.2f} "
  f"(Kepala Diskominfo Jatim, Jatim Times 9 March 2024: 3.53)")
Path(__file__).with_name("results_rev5_checks.txt").write_text("\n".join(out) + "\n")
