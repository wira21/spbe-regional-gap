"""Revision step 4a: three-wave panel 2021-2022-2024 (2023 not yet available).

Questions
 1. When did the Java gap widen: 2021->2022 (old evidence guide) or 2022->2024
    (period that contains Pedoman 6/2023 and 3/2024)?
 2. Does the Java advantage in gains survive a measurement-error correction?
    2SLS: SPBE 2024 on SPBE 2022 (instrumented by SPBE 2021) + controls + Java.
    Valid if 2021 assessment error is unrelated to the 2022 and 2024 errors.

Sample: the paper's n=370 (analysis.py rules) restricted to regions with a verified
2022 score (data_2022/spbe_2022_clean.csv). Controls are 2021 values throughout.
Run: python analysis_rev3.py /path/to/spbe_regions_2021_2024.csv data_2022/spbe_2022_clean.csv
"""
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PANEL, S22 = sys.argv[1], sys.argv[2]
B, SEED = 4999, 20261201
out = []


def p(s=""):
    out.append(s)
    print(s)


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu")
    return re.sub(r"[^a-z]", "", s)


df = pd.read_csv(PANEL)
df["java"] = df.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
df["kota"] = (df.type == "Kota").astype(int)
df["log_pop"] = np.log(df.pop_2021_thousand)
kk = df[(df.type != "Provinsi") & df.spbe_2021.notna() & df.spbe_2024.notna() & (df.spbe_2021 > 1.0)]
ctrl = ["hdi_2021", "poverty_2021", "log_pop", "kota", "internet_2021"]
d = kk.dropna(subset=["spbe_2021", "change_2021_2024"] + ctrl).copy()

s22 = pd.read_csv(S22)
s22 = s22[s22.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", "spbe_2022", "lampiran"]]
d["k"] = d.name.map(key)
d = d.merge(s22, on="k", how="left")
bal = d[d.spbe_2022.notna()].copy().reset_index(drop=True)
bal["d21_22"] = bal.spbe_2022 - bal.spbe_2021
bal["d22_24"] = bal.spbe_2024 - bal.spbe_2022
bal["d21_24"] = bal.spbe_2024 - bal.spbe_2021

provs = np.unique(bal.province_2024.values)
gidx = np.searchsorted(provs, bal.province_2024.values)
Gm = np.zeros((len(bal), len(provs)))
Gm[np.arange(len(bal)), gidx] = 1.0
G = len(provs)


def betai(a, b, x):  # regularised incomplete beta, for Student-t p-values without scipy
    if x <= 0 or x >= 1:
        return float(x >= 1)
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    def cf(a, b, x):
        qab, qap, qam = a + b, a + 1, a - 1
        c, d_ = 1.0, 1 - qab * x / qap
        d_ = 1 / d_; h = d_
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


def tp(t, df_=G - 1):
    return betai(df_ / 2, 0.5, df_ / (df_ + t * t))


def crve(X, y, Xh=None):
    """OLS (Xh=None) or 2SLS (Xh = projected regressors). Same small-sample factor as analysis.py."""
    n, k = X.shape
    A = X if Xh is None else Xh
    AtAi = np.linalg.inv(A.T @ A)
    b = AtAi @ (A.T @ y)
    e = y - X @ b
    S = Gm.T @ (A * e[:, None])
    V = AtAi @ (S.T @ S) @ AtAi * (G / (G - 1) * (n - 1) / (n - k))
    return b, np.sqrt(np.diag(V)), e


WEBB = np.array([-math.sqrt(1.5), -1, -math.sqrt(.5), math.sqrt(.5), 1, math.sqrt(1.5)])


def wcr_p(X, y, j, rng):
    b, se, _ = crve(X, y)
    t0 = b[j] / se[j]
    Xr = np.delete(X, j, 1)
    br = np.linalg.lstsq(Xr, y, rcond=None)[0]
    fit, res = Xr @ br, y - Xr @ br
    hits = 0
    for _ in range(B):
        ys = fit + rng.choice(WEBB, size=G)[gidx] * res
        bb, ss, _ = crve(X, ys)
        hits += abs(bb[j] / ss[j]) >= abs(t0)
    return hits / B


def design(cols):
    return np.column_stack([np.ones(len(bal))] + [bal[c].values.astype(float) for c in cols])


def model(title, yname, cols, rng):
    X, y = design(cols), bal[yname].values.astype(float)
    b, se, e = crve(X, y)
    r2 = 1 - e @ e / ((y - y.mean()) @ (y - y.mean()))
    j = cols.index("java") + 1
    p(f"== {title}  (n={len(y)}, R2={r2:.3f})")
    for nm, bb, ss in zip(["const"] + cols, b, se):
        if nm in ("java", "spbe_2021", "spbe_2022"):
            p(f"  {nm:10s} {bb:7.3f}  se {ss:.3f}  t {bb/ss:6.2f}  p[t({G-1})] {tp(bb/ss):.3f}")
    p(f"  Java wild-cluster restricted bootstrap p = {wcr_p(X, y, j, rng):.3f}")
    p()


rng = np.random.default_rng(SEED)
p("Revision step 4a - three-wave panel 2021, 2022, 2024 (2023 not yet available)")
p(f"Paper sample n={len(d)}; with verified 2022 score n={len(bal)} "
  f"(Java {int(bal.java.sum())} of {int(d.java.sum())}); province clusters {G}")
p(f"All matched 2022 scores come from Lampiran I (pemantauan): {sorted(bal.lampiran.unique())}")
p()
p("Mean SPBE by wave, balanced three-wave sample")
p(f"  {'':14s}{'2021':>7s}{'2022':>7s}{'2024':>7s}")
for j, lab in ((1, "Java"), (0, "Outside Java")):
    m = bal[bal.java == j][["spbe_2021", "spbe_2022", "spbe_2024"]].mean()
    p(f"  {lab:14s}{m.iloc[0]:7.2f}{m.iloc[1]:7.2f}{m.iloc[2]:7.2f}")
g = bal.groupby("java")[["spbe_2021", "spbe_2022", "spbe_2024"]].mean()
gap = g.loc[1] - g.loc[0]
p(f"  {'Gap':14s}{gap.iloc[0]:7.2f}{gap.iloc[1]:7.2f}{gap.iloc[2]:7.2f}")
sd = bal[["spbe_2021", "spbe_2022", "spbe_2024"]].std()
mu = bal[["spbe_2021", "spbe_2022", "spbe_2024"]].mean()
p(f"  {'SD (all)':14s}{sd.iloc[0]:7.2f}{sd.iloc[1]:7.2f}{sd.iloc[2]:7.2f}")
p(f"  {'CV (all)':14s}{sd.iloc[0]/mu.iloc[0]:7.2f}{sd.iloc[1]/mu.iloc[1]:7.2f}{sd.iloc[2]/mu.iloc[2]:7.2f}")
r = bal[["spbe_2021", "spbe_2022", "spbe_2024"]].corr()
p(f"  correlations: 2021-2022 {r.iloc[0,1]:.2f}, 2022-2024 {r.iloc[1,2]:.2f}, 2021-2024 {r.iloc[0,2]:.2f}")
p()

base = ctrl + ["java"]
model("A. Change 2021-2024 on 2021 score + controls (paper's Model B, balanced sample)", "d21_24", ["spbe_2021"] + base, rng)
model("B. Change 2021-2024 without 2021 score", "d21_24", base, rng)
model("C. Change 2021-2022 on 2021 score + controls (old evidence guide)", "d21_22", ["spbe_2021"] + base, rng)
model("D. Change 2021-2022 without 2021 score", "d21_22", base, rng)
model("E. Change 2022-2024 on 2022 score + controls (spans Pedoman 6/2023 and 3/2024)", "d22_24", ["spbe_2022"] + base, rng)
model("F. Change 2022-2024 without 2022 score", "d22_24", base, rng)

# 2SLS: SPBE 2024 on SPBE 2022 instrumented by SPBE 2021
cols = ["spbe_2022"] + base
X = design(cols)
Z = design(["spbe_2021"] + base)
y = bal.spbe_2024.values.astype(float)
Xh = Z @ np.linalg.lstsq(Z, X, rcond=None)[0]
b, se, _ = crve(X, y, Xh)
fb, fse, _ = crve(Z, bal.spbe_2022.values.astype(float))
p("== G. 2SLS: SPBE 2024 on SPBE 2022 (instrument: SPBE 2021) + controls + Java")
p(f"  first stage: SPBE 2021 -> 2022 coef {fb[1]:.3f}, cluster-robust F = {(fb[1]/fse[1])**2:.1f}")
for nm, bb, ss in zip(["const"] + cols, b, se):
    if nm in ("spbe_2022", "java"):
        p(f"  {nm:10s} {bb:7.3f}  se {ss:.3f}  t {bb/ss:6.2f}  p[t({G-1})] {tp(bb/ss):.3f}")
ols_b, ols_se, _ = crve(X, y)
p(f"  (OLS for comparison: spbe_2022 {ols_b[1]:.3f}, java {ols_b[cols.index('java')+1]:.3f})")
p("  Read: SPBE 2024 = b*SPBE 2022 + ... ; the Java coefficient is the Java advantage in 2024")
p("  among regions with the same true 2022 level, after correcting for 2022 measurement error.")

Path(__file__).with_name("results_rev3.txt").write_text("\n".join(out) + "\n")
