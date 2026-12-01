"""Revision 8: the round-by-round tables on one consistent sample per step.

Steps and samples (same in every row):
  2021->2022 : regions with 2021 and 2022 scores
  2022->2023 : regions with 2022 and 2023 scores
  2023->2024 : regions with 2022, 2023 and 2024 scores (2022 is needed for the IV)
  2021->2023 : regions with 2021 and 2023 scores (skips the 2022 monitoring round)
For each step: Java with and without the previous score (cluster t, wild cluster restricted bootstrap,
randomisation inference two- and one-sided), IV, leave-one-Java-province-out range, East Java vs other
Java, East Java's rank among all provinces' own effects, capacity placebos with 95% CIs.
Also: East Java provincial government's own score 2022 and 2023.
Run: python analysis_rev8_tables.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
"""
import math
import re
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

PANEL, S22, S23 = sys.argv[1:4]
B, SEED = 4999, 20261201
out = []


def p(s=""):
    out.append(s); print(s, flush=True)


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


def tcrit(d):  # two-sided 5% critical value by bisection on tp
    lo, hi = 1.5, 3.5
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if tp(mid, d) > 0.05 else (lo, mid)
    return (lo + hi) / 2


WEBB = np.array([-math.sqrt(1.5), -1, -math.sqrt(.5), math.sqrt(.5), 1, math.sqrt(1.5)])


class Step:
    def __init__(self, f):
        self.f = f.reset_index(drop=True)
        provs = np.unique(self.f.province_2024.values)
        self.gi = np.searchsorted(provs, self.f.province_2024.values); self.G = len(provs)
        self.Gm = np.zeros((len(self.f), self.G)); self.Gm[np.arange(len(self.f)), self.gi] = 1

    def X(self, cols):
        return np.column_stack([np.ones(len(self.f))] + [self.f[c].values.astype(float) for c in cols])

    def crve(self, X, y, Xh=None):
        n, k = X.shape; A = X if Xh is None else Xh
        AtAi = np.linalg.inv(A.T @ A); b = AtAi @ (A.T @ y); e = y - X @ b
        S = self.Gm.T @ (A * e[:, None])
        V = AtAi @ (S.T @ S) @ AtAi * (self.G / (self.G - 1) * (n - 1) / (n - k))
        return b, np.sqrt(np.diag(V))

    def wcr(self, X, y, j, rng):
        b, se = self.crve(X, y); t0 = b[j] / se[j]
        Xr = np.delete(X, j, 1); br = np.linalg.lstsq(Xr, y, rcond=None)[0]; fit, res = Xr @ br, y - Xr @ br
        hits = 0
        for _ in range(B):
            ys = fit + rng.choice(WEBB, size=self.G)[self.gi] * res
            bb, ss = self.crve(X, ys); hits += abs(bb[j] / ss[j]) >= abs(t0)
        return hits / B

    def ri(self, X, y, j):
        b, se = self.crve(X, y); t0 = b[j] / se[j]
        X = X.copy(); n, k = X.shape; adj = self.G / (self.G - 1) * (n - 1) / (n - k)
        nprov = len(np.unique(self.gi[X[:, j] == 1])); ts = []
        for combo in combinations(range(self.G), nprov):
            X[:, j] = np.isin(self.gi, combo); XtX = X.T @ X
            if abs(np.linalg.det(XtX)) < 1e-9:
                continue
            XtXi = np.linalg.inv(XtX); bb = XtXi @ X.T @ y; e = y - X @ bb
            S = self.Gm.T @ (X * e[:, None]); V = XtXi @ (S.T @ S) @ XtXi * adj
            ts.append(bb[j] / math.sqrt(V[j, j]))
        ts = np.array(ts)
        return np.mean(np.abs(ts) >= abs(t0) - 1e-12), np.mean(ts >= t0 - 1e-12), len(ts)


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
nj = d.java == 0
tert = lambda col: (d[col] >= d.loc[nj, col].quantile(2 / 3)) & nj
d["pl_hdi"] = tert("hdi_2021").astype(int); d["pl_city"] = ((d.kota == 1) & nj).astype(int)
d["pl_pop"] = tert("log_pop").astype(int)
d["ej"] = (d.province_2024 == "Jawa Timur").astype(int); d["oj"] = ((d.java == 1) & (d.ej == 0)).astype(int)

steps = [("spbe_2021", "spbe_2022", None, ["spbe_2021", "spbe_2022"], "2021->2022"),
         ("spbe_2022", "spbe_2023", "spbe_2021", ["spbe_2022", "spbe_2023"], "2022->2023"),
         ("spbe_2023", "spbe_2024", "spbe_2022", ["spbe_2022", "spbe_2023", "spbe_2024"], "2023->2024"),
         ("spbe_2021", "spbe_2023", None, ["spbe_2021", "spbe_2023"], "2021->2023")]
rng = np.random.default_rng(SEED)
base = ctrl + ["java"]
for prev, cur, lag2, need, lab in steps:
    s = d.dropna(subset=need).copy(); s["dy"] = s[cur] - s[prev]
    S_ = Step(s); y = S_.f.dy.values.astype(float)
    Xc = S_.X([prev] + base); jc = len(base) + 1
    bc, sec = S_.crve(Xc, y)
    Xu = S_.X(base); ju = len(base)
    bu, seu = S_.crve(Xu, y)
    ri2, ri1, nsets = S_.ri(Xc, y, jc)
    p(f"== {lab}: n={len(s)}, clusters={S_.G}, Java regions={int(s.java.sum())}")
    p(f"  Java with previous score    {bc[jc]:.3f}  p_t {tp(bc[jc]/sec[jc], S_.G-1):.3f}  p_wcr {S_.wcr(Xc, y, jc, rng):.3f}"
      f"  RI two-sided {ri2:.3f}  one-sided {ri1:.3f}  (sets {nsets})")
    p(f"  Java without previous score {bu[ju]:.3f}  p_t {tp(bu[ju]/seu[ju], S_.G-1):.3f}  p_wcr {S_.wcr(Xu, y, ju, rng):.3f}")
    if lag2:
        Z = S_.X([lag2] + base); Xh = Z @ np.linalg.lstsq(Z, Xc, rcond=None)[0]
        b, se = S_.crve(Xc, S_.f[cur].values.astype(float), Xh)
        fb, fse = S_.crve(Z, S_.f[prev].values.astype(float))
        p(f"  IV Java {b[jc]:.3f}  p_t {tp(b[jc]/se[jc], S_.G-1):.3f}  first-stage F {(fb[1]/fse[1])**2:.0f}")
    loo = []
    for jp in sorted(s.loc[s.java == 1, "province_2024"].unique()):
        t = Step(s[s.province_2024 != jp]); bb, _ = t.crve(t.X([prev] + base), t.f.dy.values.astype(float))
        loo.append(bb[jc])
    p(f"  leave-one-Java-province-out range {min(loo):.3f} to {max(loo):.3f}")
    b2, _ = S_.crve(S_.X([prev] + ctrl + ["ej", "oj"]), y)
    p(f"  East Java {b2[-2]:+.3f}  other Java {b2[-1]:+.3f}")
    effs = []
    for pv, g in s.groupby("province_2024"):
        if len(g) < 3:
            continue
        s["pd"] = (s.province_2024 == pv).astype(int); t = Step(s)
        bb, _ = t.crve(t.X([prev] + ctrl + ["pd"]), t.f.dy.values.astype(float)); effs.append((bb[-1], pv))
    effs.sort(reverse=True)
    ej_rank = [i for i, e in enumerate(effs) if e[1] == "Jawa Timur"][0] + 1
    p(f"  province effects: East Java rank {ej_rank} of {len(effs)} ({effs[ej_rank-1][0]:+.2f}); "
      f"next highest {[e for e in effs if e[1] != 'Jawa Timur'][0][1]} {[e for e in effs if e[1] != 'Jawa Timur'][0][0]:+.2f}")
    tc = tcrit(S_.G - 1)
    for pl, nm in (("pl_hdi", "top-tercile HDI"), ("pl_city", "cities"), ("pl_pop", "top-tercile population")):
        bb, ss = S_.crve(S_.X([prev] + base + [pl]), y)
        p(f"  placebo {nm:24s} {bb[-1]:+.3f}  p {tp(bb[-1]/ss[-1], S_.G-1):.2f}  95% CI [{bb[-1]-tc*ss[-1]:+.2f}, {bb[-1]+tc*ss[-1]:+.2f}]")
    p()

s23 = pd.read_csv(S23); s22 = pd.read_csv(S22)
pj22 = s22[(s22.type == "Provinsi") & (s22.province_2022 == "Jawa Timur")].spbe_2022.iloc[0]
pj23 = s23[(s23.type == "Provinsi") & (s23.province_heading == "Jawa Timur")].spbe_2023.iloc[0]
kj22 = s22[(s22.type != "Provinsi") & (s22.province_2022 == "Jawa Timur")].spbe_2022.mean()
kj23 = s23[(s23.type != "Provinsi") & (s23.province_heading == "Jawa Timur")].spbe_2023.mean()
p(f"East Java provincial government: 2022 {pj22:.2f} -> 2023 {pj23:.2f} (+{pj23-pj22:.2f}); "
  f"its regencies/cities: {kj22:.2f} -> {kj23:.2f} (+{kj23-kj22:.2f})")
Path(__file__).with_name("results_rev8_tables.txt").write_text("\n".join(out) + "\n")
