"""Revision step 4b: four-wave panel 2021-2022-2023-2024.

Waves and evidence rules
  2021, 2022 : PermenPANRB 59/2020 with the earlier evidence guide (2022 = monitoring round)
  2023       : first round under Pedoman MenPANRB 6/2023
  2024       : first round under Pedoman MenPANRB 3/2024
Question: in which year-to-year step does the Java advantage appear?

For each step t-1 -> t (n = regions with both scores):
  OLS  : change on score(t-1) + 2021 controls + Java      (conditional)
  OLS  : change on 2021 controls + Java                   (unconditional on start)
  2SLS : score(t) on score(t-1) instrumented by score(t-2) + controls + Java
         (measurement-error correction; needs t-2, so from 2022->2023 on)
Java p-values: cluster-robust t(G-1) and wild cluster restricted bootstrap (Webb, B=4999).

Run: python analysis_rev4.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
"""
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PANEL, S22, S23 = sys.argv[1:4]
B, SEED = 4999, 20261201
out = []


def p(s=""):
    out.append(s)
    print(s)


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu")
    return re.sub(r"[^a-z]", "", s)


def betai(a, b, x):
    if x <= 0 or x >= 1:
        return float(x >= 1)
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)

    def cf(a, b, x):
        qab, qap, qam = a + b, a + 1, a - 1
        c, d_ = 1.0, 1 / (1 - qab * x / qap)
        h = d_
        for m in range(1, 300):
            m2 = 2 * m
            aa = m * (b - m) * x / ((qam + m2) * (a + m2))
            d_ = 1 / (1 + aa * d_); c = 1 + aa / c; h *= d_ * c
            aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
            d_ = 1 / (1 + aa * d_); c = 1 + aa / c; de = d_ * c; h *= de
            if abs(de - 1) < 1e-14:
                break
        return h
    return math.exp(lbt) * cf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - math.exp(lbt) * cf(b, a, 1 - x) / b


WEBB = np.array([-math.sqrt(1.5), -1, -math.sqrt(.5), math.sqrt(.5), 1, math.sqrt(1.5)])


class Fit:
    """OLS/2SLS with province-clustered SEs (same small-sample factor as analysis.py)."""

    def __init__(self, frame):
        self.f = frame.reset_index(drop=True)
        provs = np.unique(self.f.province_2024.values)
        self.gidx = np.searchsorted(provs, self.f.province_2024.values)
        self.G = len(provs)
        self.Gm = np.zeros((len(self.f), self.G))
        self.Gm[np.arange(len(self.f)), self.gidx] = 1.0

    def X(self, cols):
        return np.column_stack([np.ones(len(self.f))] + [self.f[c].values.astype(float) for c in cols])

    def crve(self, X, y, Xh=None):
        n, k = X.shape
        A = X if Xh is None else Xh
        AtAi = np.linalg.inv(A.T @ A)
        b = AtAi @ (A.T @ y)
        e = y - X @ b
        S = self.Gm.T @ (A * e[:, None])
        V = AtAi @ (S.T @ S) @ AtAi * (self.G / (self.G - 1) * (n - 1) / (n - k))
        return b, np.sqrt(np.diag(V))

    def tp(self, t):
        d = self.G - 1
        return betai(d / 2, 0.5, d / (d + t * t))

    def wcr(self, X, y, j, rng):
        b, se = self.crve(X, y)
        t0 = b[j] / se[j]
        Xr = np.delete(X, j, 1)
        br = np.linalg.lstsq(Xr, y, rcond=None)[0]
        fit, res = Xr @ br, y - Xr @ br
        hits = 0
        for _ in range(B):
            ys = fit + rng.choice(WEBB, size=self.G)[self.gidx] * res
            bb, ss = self.crve(X, ys)
            hits += abs(bb[j] / ss[j]) >= abs(t0)
        return hits / B


df = pd.read_csv(PANEL)
df["java"] = df.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
df["kota"] = (df.type == "Kota").astype(int)
df["log_pop"] = np.log(df.pop_2021_thousand)
kk = df[(df.type != "Provinsi") & df.spbe_2021.notna() & df.spbe_2024.notna() & (df.spbe_2021 > 1.0)]
ctrl = ["hdi_2021", "poverty_2021", "log_pop", "kota", "internet_2021"]
d = kk.dropna(subset=["spbe_2021"] + ctrl).copy()
d["k"] = d.name.map(key)
for path, col, ycol in ((S22, "spbe_2022", "spbe_2022"), (S23, "spbe_2023", "spbe_2023")):
    s = pd.read_csv(path)
    s = s[s.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", ycol]].drop_duplicates("k")
    d = d.merge(s, on="k", how="left")
waves = ["spbe_2021", "spbe_2022", "spbe_2023", "spbe_2024"]
rng = np.random.default_rng(SEED)
base = ctrl + ["java"]

p("Revision step 4b - four-wave panel 2021, 2022, 2023, 2024")
p(f"Paper sample n={len(d)} (Java {int(d.java.sum())}); with 2022: {d.spbe_2022.notna().sum()}; "
  f"with 2023: {d.spbe_2023.notna().sum()} (Java {int(d.loc[d.spbe_2023.notna(), 'java'].sum())}); "
  f"all four waves: {d[waves].notna().all(axis=1).sum()}")
p()
bal = d[d[waves].notna().all(axis=1)]
p(f"Mean SPBE by wave, balanced four-wave sample (n={len(bal)}, Java {int(bal.java.sum())})")
p(f"  {'':14s}" + "".join(f"{w[-4:]:>7s}" for w in waves))
g = bal.groupby("java")[waves].mean()
for j, lab in ((1, "Java"), (0, "Outside Java")):
    p(f"  {lab:14s}" + "".join(f"{v:7.2f}" for v in g.loc[j]))
p(f"  {'Gap':14s}" + "".join(f"{v:7.2f}" for v in g.loc[1] - g.loc[0]))
sd, mu = bal[waves].std(), bal[waves].mean()
p(f"  {'SD (all)':14s}" + "".join(f"{v:7.2f}" for v in sd))
p(f"  {'CV (all)':14s}" + "".join(f"{v:7.2f}" for v in sd / mu))
p()
p("Gap by wave, using every region with that wave (unbalanced)")
for w in waves:
    s = d[d[w].notna()]
    gg = s.groupby("java")[w].mean()
    p(f"  {w[-4:]}: n={len(s):3d} (Java {int(s.java.sum()):3d})  Java {gg.loc[1]:.2f}  outside {gg.loc[0]:.2f}  gap {gg.loc[1]-gg.loc[0]:.2f}")
p()

steps = [("spbe_2021", "spbe_2022", None, "2021->2022 (old guide; 2022 = monitoring)"),
         ("spbe_2022", "spbe_2023", "spbe_2021", "2022->2023 (Pedoman 6/2023 takes effect)"),
         ("spbe_2023", "spbe_2024", "spbe_2022", "2023->2024 (Pedoman 3/2024 takes effect)"),
         ("spbe_2021", "spbe_2023", None, "2021->2023 (for comparison with the full-coverage 2023 decree)")]
p("Java coefficient by step (controls: 2021 HDI, poverty, log population, city, provincial internet)")
p(f"  {'step':58s}{'n':>5s}{'cond.':>8s}{'p_t':>7s}{'p_wcr':>7s}{'uncond.':>9s}{'p_t':>7s}{'p_wcr':>7s}{'IV':>8s}{'p_t':>7s}")
for prev, cur, lag2, lab in steps:
    need = [prev, cur] + ([lag2] if lag2 else [])
    s = d.dropna(subset=need).copy()
    s["dy"] = s[cur] - s[prev]
    F = Fit(s)
    y = F.f["dy"].values.astype(float)
    Xc = F.X([prev] + base); jc = len(base) + 1
    bc, sec = F.crve(Xc, y)
    Xu = F.X(base); ju = len(base)
    bu, seu = F.crve(Xu, y)
    row = (f"  {lab:58s}{len(s):5d}{bc[jc]:8.3f}{F.tp(bc[jc]/sec[jc]):7.3f}{F.wcr(Xc, y, jc, rng):7.3f}"
           f"{bu[ju]:9.3f}{F.tp(bu[ju]/seu[ju]):7.3f}{F.wcr(Xu, y, ju, rng):7.3f}")
    if lag2:
        X = F.X([prev] + base)
        Z = F.X([lag2] + base)
        Xh = Z @ np.linalg.lstsq(Z, X, rcond=None)[0]
        b, se = F.crve(X, F.f[cur].values.astype(float), Xh)
        fb, fse = F.crve(Z, F.f[prev].values.astype(float))
        row += f"{b[jc]:8.3f}{F.tp(b[jc]/se[jc]):7.3f}   (first-stage F {(fb[1]/fse[1])**2:.0f})"
    p(row)
p()
p("cond. = change on lagged score + controls + Java; uncond. = change on controls + Java;")
p("IV = score(t) on score(t-1) instrumented by score(t-2) + controls + Java (Java coef = advantage in")
p("score(t) at the same true score(t-1)); p_t = cluster-robust t(G-1); p_wcr = wild cluster restricted bootstrap.")

Path(__file__).with_name("results_rev4.txt").write_text("\n".join(out) + "\n")
