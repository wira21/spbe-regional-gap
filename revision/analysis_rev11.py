"""Revision 11: (1) p-values for every coefficient in Tables 5 and 6; (2) the Java and East Java results without the
province-level internet variable, which varies only between provinces, like the Java indicator.

Run: python analysis_rev11.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
"""
import math
import re
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

PANEL, S22, S23 = sys.argv[1:4]
B, SEED = 9999, 20261203
out = []


def p(s=""):
    out.append(s); print(s, flush=True)


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu").replace("pangkajene dan", "pangkajene")
    return re.sub(r"[^a-z]", "", s)


def betai(a, b, x):
    if x <= 0 or x >= 1:
        return float(x >= 1)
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


def tp(t, d):
    return betai(d / 2, 0.5, d / (d + t * t))


WEBB = np.array([-math.sqrt(1.5), -1, -math.sqrt(.5), math.sqrt(.5), 1, math.sqrt(1.5)])


class Step:
    def __init__(self, f):
        self.f = f.reset_index(drop=True)
        provs = np.unique(self.f.province_2024.values)
        self.gi = np.searchsorted(provs, self.f.province_2024.values); self.G = len(provs)
        self.Gm = np.zeros((len(self.f), self.G)); self.Gm[np.arange(len(self.f)), self.gi] = 1

    def X(self, cols):
        return np.column_stack([np.ones(len(self.f))] + [self.f[c].values.astype(float) for c in cols])

    def crve(self, X, y):
        n, k = X.shape
        XtXi = np.linalg.inv(X.T @ X); b = XtXi @ (X.T @ y); e = y - X @ b
        S = self.Gm.T @ (X * e[:, None])
        V = XtXi @ (S.T @ S) @ XtXi * (self.G / (self.G - 1) * (n - 1) / (n - k))
        return b, np.sqrt(np.diag(V)), e

    def wcr(self, X, y, j, rng):
        b, se, _ = self.crve(X, y); t0 = b[j] / se[j]
        Xr = np.delete(X, j, 1); br = np.linalg.lstsq(Xr, y, rcond=None)[0]; fit, res = Xr @ br, y - Xr @ br
        hits = 0
        for _ in range(B):
            ys = fit + rng.choice(WEBB, size=self.G)[self.gi] * res
            bb, ss, _ = self.crve(X, ys); hits += abs(bb[j] / ss[j]) >= abs(t0)
        return hits / B

    def ri(self, X, y, j):
        b, se, _ = self.crve(X, y); t0 = b[j] / se[j]
        X = X.copy(); n, k = X.shape; adj = self.G / (self.G - 1) * (n - 1) / (n - k)
        nprov = len(np.unique(self.gi[X[:, j] == 1])); ts = []
        for combo in combinations(range(self.G), nprov):
            X[:, j] = np.isin(self.gi, combo); XtX = X.T @ X
            if abs(np.linalg.det(XtX)) < 1e-9:
                continue
            XtXi = np.linalg.inv(XtX); bb = XtXi @ X.T @ y; e = y - X @ bb
            S = self.Gm.T @ (X * e[:, None]); V = XtXi @ (S.T @ S) @ XtXi * adj
            ts.append(bb[j] / math.sqrt(V[j, j]))
        return float(np.mean(np.abs(np.array(ts)) >= abs(t0) - 1e-12))



df = pd.read_csv(PANEL)
df["java"] = df.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
df["kota"] = (df.type == "Kota").astype(int)
df["log_pop"] = np.log(df.pop_2021_thousand)
kab = df[df.type != "Provinsi"].copy()
c21 = ["hdi_2021", "poverty_2021", "log_pop", "kota", "java", "internet_2021"]
c24 = ["hdi_2024", "poverty_2024", "log_pop", "kota", "java", "internet_2024"]
d = kab[kab.spbe_2021.notna() & kab.spbe_2024.notna() & (kab.spbe_2021 > 1.0)].dropna(subset=c21).copy()
d["change"] = d.spbe_2024 - d.spbe_2021
d["rank_change"] = d.spbe_2024.rank(pct=True) - d.spbe_2021.rank(pct=True)
p(f"n = {len(d)}")


def fit(f, y, cols):
    S_ = Step(f); X = S_.X(cols); yy = S_.f[y].values.astype(float)
    b, se, e = S_.crve(X, yy)
    r2 = 1 - e @ e / ((yy - yy.mean()) @ (yy - yy.mean()))
    return S_, X, yy, b, se, r2


def table(label, f, y, cols):
    S_, X, yy, b, se, r2 = fit(f, y, cols)
    p(f"{label}  n={len(f)}  R2={r2:.3f}")
    for i, c in enumerate(cols, 1):
        p(f"    {c:15s} {b[i]:+.3f}  t {b[i] / se[i]:+.2f}  p {tp(b[i] / se[i], S_.G - 1):.3f}")


p("(1) Tables 5 and 6 with p-values, t(G-1)")
table("A: SPBE 2024", d, "spbe_2024", c24)
table("B: change", d, "change", ["spbe_2021"] + c21)
table("C: rank change", d, "rank_change", ["spbe_2021"] + c21)
table("B1: 2021 score only", d, "change", ["spbe_2021"])
table("B2: without 2021 score", d, "change", c21)
table("Java only", d, "change", ["java"])
p()

rng = np.random.default_rng(SEED)


def java_inf(label, f, y, cols):
    S_, X, yy, b, se, r2 = fit(f, y, cols); j = cols.index("java") + 1
    p(f"  {label:36s} n={len(f)}  Java {b[j]:.3f}  p_t {tp(b[j] / se[j], S_.G - 1):.3f}  "
      f"p_wcr {S_.wcr(X, yy, j, rng):.3f}  RI {S_.ri(X, yy, j):.3f}")
    cols2 = [c for c in cols if c != "java"] + ["ej", "oj"]
    b2 = fit(f.assign(ej=(f.province_2024 == "Jawa Timur").astype(int),
                      oj=((f.java == 1) & (f.province_2024 != "Jawa Timur")).astype(int)), y, cols2)[3]
    p(f"      East Java {b2[-2]:+.3f}  other Java {b2[-1]:+.3f}")


p("(2) Without the province-level internet variable")
noi21 = [c for c in c21 if c != "internet_2021"]; noi24 = [c for c in c24 if c != "internet_2024"]
java_inf("A, with internet", d, "spbe_2024", c24)
java_inf("A, without internet", d, "spbe_2024", noi24)
java_inf("B, with internet", d, "change", ["spbe_2021"] + c21)
java_inf("B, without internet", d, "change", ["spbe_2021"] + noi21)
d["k"] = d.name.map(key)
for path, col in ((S22, "spbe_2022"), (S23, "spbe_2023")):
    s = pd.read_csv(path)
    s = s[s.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", col]].drop_duplicates("k")
    d = d.merge(s, on="k", how="left")
for prev, cur, need, lab in [("spbe_2022", "spbe_2023", ["spbe_2022", "spbe_2023"], "2022->2023"),
                             ("spbe_2023", "spbe_2024", ["spbe_2022", "spbe_2023", "spbe_2024"], "2023->2024"),
                             ("spbe_2021", "spbe_2023", ["spbe_2021", "spbe_2023"], "2021->2023")]:
    s = d.dropna(subset=need).copy(); s["dy"] = s[cur] - s[prev]
    java_inf(f"{lab}, with internet", s, "dy", [prev] + c21)
    java_inf(f"{lab}, without internet", s, "dy", [prev] + noi21)
p()
p("(3) Unconditional beta (change 2021-2024 on 2021 score, no controls) on samples like Bagaskoro et al. (2026)")
full = pd.read_csv(PANEL)
full["java"] = full.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
full["k"] = full.name.map(key)
for path, col in ((S22, "spbe_2022"), (S23, "spbe_2023")):
    s_ = pd.read_csv(path); s_ = s_.assign(k=s_.name.map(key))[["k", col]].drop_duplicates("k")
    full = full.merge(s_, on="k", how="left")
full["change"] = full.spbe_2024 - full.spbe_2021
all4 = full.dropna(subset=["spbe_2021", "spbe_2022", "spbe_2023", "spbe_2024"])
for lab, f in (("main sample (B1)", d),
               ("regencies/cities in all four rounds, incl. 2021 = 1.00", all4[all4.type != "Provinsi"]),
               ("regencies, cities and provinces in all four rounds", all4)):
    S_, X, yy, b, se, r2 = fit(f, "change", ["spbe_2021"])
    j = f.java == 1
    p(f"  {lab:56s} n={len(f)}  beta {b[1]:+.3f}  p_t {tp(b[1] / se[1], S_.G - 1):.4f}  "
      f"gain Java {f.change[j].mean():.2f} / other {f.change[~j].mean():.2f}")
p()
p("(4) Sigma convergence: absolute and relative dispersion, main sample")


def gini(x):
    x = np.sort(np.asarray(x, float)); n = len(x)
    return float((2 * np.arange(1, n + 1) - n - 1) @ x / (n * x.sum()))


for y in ("spbe_2021", "spbe_2024"):
    x = d[y].values.astype(float); sd = x.std(ddof=1)
    p(f"  {y}: SD {sd:.3f}  IQR {np.subtract(*np.percentile(x, [75, 25])):.3f}  "
      f"P90-P10 {np.subtract(*np.percentile(x, [90, 10])):.3f}  CV {sd / x.mean():.3f}  "
      f"attainment above 1: CV {sd / (x.mean() - 1):.3f} Gini {gini(x - 1):.3f}  "
      f"shortfall from 5: CV {sd / (5 - x.mean()):.3f} Gini {gini(5 - x):.3f}")
p()
p("(5) Population measure: poor people / poverty rate recovers BPS's population; collinearity with poverty")
p(f"  identity pop = poor / P0 holds for all {len(d)}: {bool(np.allclose(d.pop_2021_thousand, d.poor_2021 / d.poverty_2021 * 100, rtol=1e-6))}")
p(f"  correlation(log population, poverty rate) = {np.corrcoef(d.log_pop, d.poverty_2021)[0, 1]:.3f}")
vx = d[["hdi_2021", "poverty_2021", "log_pop", "kota", "java", "internet_2021"]].astype(float)
for c in ("poverty_2021", "log_pop"):
    o = vx.drop(columns=c); A = np.column_stack([np.ones(len(o)), o.values])
    r = vx[c].values - A @ np.linalg.lstsq(A, vx[c].values, rcond=None)[0]
    p(f"  VIF {c}: {1 / (r @ r / ((vx[c] - vx[c].mean()) ** 2).sum()):.2f}")
rel = 0.005 / d.poverty_2021 + 0.005 / d.poor_2021
p(f"  rounding error in derived population (P0 and poor people published to 2 decimals): max {rel.max():.2%}, median {rel.median():.2%}")
Path(__file__).with_name("results_rev11.txt").write_text("\n".join(out) + "\n")
