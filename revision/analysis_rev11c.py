"""Revision 11c: is East Java's 2022->2023 jump a winner's-curse artefact of picking the most extreme of 30 provinces?

For each step, every province with at least three sample regions gets its own effect: the coefficient on an
indicator for that province in the change model with the previous score and the 2021 controls (as in Table 4).
(1) Empirical-Bayes shrinkage: province effects are pulled towards the mean in proportion to their sampling noise,
    with the between-province variance estimated by the method of moments. Sampling SEs are heteroskedasticity-robust
    (HC1) at the region level.
(2) Selection-corrected test: East Java's effect against the spread of the other provinces' effects (t with
    k-2 degrees of freedom), then Sidak-corrected for having picked the largest of k provinces.
(3) Rank of East Java in each step, including 2023->2024, which played no part in singling it out.

Run: python analysis_rev11c.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
"""
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PANEL, S22, S23 = sys.argv[1:4]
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
ctrl = ["hdi_2021", "poverty_2021", "log_pop", "kota", "internet_2021"]
d = kab[kab.spbe_2021.notna() & kab.spbe_2024.notna() & (kab.spbe_2021 > 1.0)].dropna(subset=ctrl).copy()
d["k"] = d.name.map(key)
for path, col in ((S22, "spbe_2022"), (S23, "spbe_2023")):
    s = pd.read_csv(path)
    s = s[s.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", col]].drop_duplicates("k")
    d = d.merge(s, on="k", how="left")
d["ej"] = (d.province_2024 == "Jawa Timur").astype(int); d["oj"] = ((d.java == 1) & (d.ej == 0)).astype(int)


def own_effect(s, prev, prov):
    f = s.assign(pd_=(s.province_2024 == prov).astype(float)).reset_index(drop=True)
    X = np.column_stack([np.ones(len(f))] + [f[c].values.astype(float) for c in [prev] + ctrl + ["pd_"]])
    y = f.dy.values.astype(float); n, k = X.shape
    XtXi = np.linalg.inv(X.T @ X); b = XtXi @ X.T @ y; e = y - X @ b
    V = XtXi @ (X.T * e ** 2) @ X @ XtXi * n / (n - k)          # HC1
    return b[-1], math.sqrt(V[-1, -1])


def tcdf(t, df):
    x = df / (df + t * t)
    return 1 - 0.5 * betai(df / 2, 0.5, x) if t > 0 else 0.5 * betai(df / 2, 0.5, x)


steps = [("spbe_2021", "spbe_2022", ["spbe_2021", "spbe_2022"], "2021->2022"),
         ("spbe_2022", "spbe_2023", ["spbe_2022", "spbe_2023"], "2022->2023"),
         ("spbe_2023", "spbe_2024", ["spbe_2022", "spbe_2023", "spbe_2024"], "2023->2024"),
         ("spbe_2021", "spbe_2023", ["spbe_2021", "spbe_2023"], "2021->2023")]
for prev, cur, need, lab in steps:
    s = d.dropna(subset=need).copy(); s["dy"] = s[cur] - s[prev]
    provs = [pv for pv, g in s.groupby("province_2024") if len(g) >= 3]
    est = pd.DataFrame([(pv, *own_effect(s, prev, pv)) for pv in provs], columns=["prov", "b", "se"]).set_index("prov")
    k = len(est)
    mu = est.b.mean(); tau2 = max(0.0, est.b.var(ddof=1) - (est.se ** 2).mean())
    est["eb"] = mu + tau2 / (tau2 + est.se ** 2) * (est.b - mu)
    est = est.sort_values("b", ascending=False)
    ej = est.loc["Jawa Timur"]
    others = est.drop("Jawa Timur").b
    t = (ej.b - others.mean()) / (others.std(ddof=1) * math.sqrt(1 + 1 / len(others)))
    p1 = 1 - tcdf(t, len(others) - 1)
    pmax = 1 - (1 - p1) ** k
    rank_raw = list(est.index).index("Jawa Timur") + 1
    rank_eb = list(est.sort_values("eb", ascending=False).index).index("Jawa Timur") + 1
    nxt = est.drop("Jawa Timur").sort_values("eb", ascending=False).iloc[0]
    p(f"{lab}: n={len(s)}, provinces={k}, between-province SD tau={math.sqrt(tau2):.3f}")
    p(f"  East Java own effect {ej.b:+.3f} (HC1 SE {ej.se:.3f}, 95% CI [{ej.b - 1.96 * ej.se:+.2f}, {ej.b + 1.96 * ej.se:+.2f}]), "
      f"rank {rank_raw} of {k}; shrunken {ej.eb:+.3f} (rank {rank_eb}); next shrunken {est.drop('Jawa Timur').eb.max():+.3f} "
      f"({est.drop('Jawa Timur').eb.idxmax()})")
    p(f"  vs other provinces: mean {others.mean():+.3f}, SD {others.std(ddof=1):.3f}, t {t:.2f}, "
      f"one-sided p {p1:.4f}, Sidak-corrected for picking the largest of {k}: p {pmax:.4f}")
Path(__file__).with_name("results_rev11c.txt").write_text("\n".join(out) + "\n")
