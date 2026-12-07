"""Revision 11e: capacity measured more directly.
(1) Model B with 2021 fiscal capacity (log own-source revenue per capita, central-transfer share of revenue) as a
    comparison column for Table 5: every coefficient with its cluster-robust p-value (t, G-1 df).
(2) A fourth placebo for Table 4: regions outside Java in the top tercile of own-source revenue per capita, as a
    fiscal measure of administrative capacity; coefficient and 95% CI in each step (same spec as the other placebos).

Run: python analysis_rev11e.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv data_djpk/djpk_2021.csv
"""
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PANEL, S22, S23, DJPK = sys.argv[1:5]
out = []


def p(s=""):
    out.append(s); print(s, flush=True)


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu").replace("pangkajene dan", "pangkajene").replace("pangkajene dan", "pangkajene")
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

fz = pd.read_csv(DJPK)
DJPK_NAMES = {"Kab. OKU Selatan": "Kab. Ogan Komering Ulu Sel.", "Kab. OKU Timur": "Kab. Ogan Komering Ulu Timur",
              "Kota Padang Sidempuan": "Kota Padangsidimpuan"}
fz = fz[~fz.name.str.startswith("Prov.")].assign(k=lambda x: x.name.replace(DJPK_NAMES).map(key))
fz = fz[~fz.k.duplicated(keep=False)]
d = d.merge(fz[["k", "rev", "pad", "tc"]], on="k", how="left")
d["log_pad_pc"] = np.log(d.pad / (d.pop_2021_thousand * 1000))
d["transfer_dep"] = 100 * d.tc / d.rev
fis = ["log_pad_pc", "transfer_dep"]
okf = d.rev.notna() & (d.pad > 0)
p(f"fiscal data for {int(okf.sum())} of {len(d)} regions")


def tcrit(df_):
    lo, hi = 1.5, 3.5
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if tp(mid, df_) > 0.05 else (lo, mid)
    return (lo + hi) / 2


p("(1) Model B (change 2021-2024) with fiscal capacity")
s = d[okf].copy(); s["dy"] = s.spbe_2024 - s.spbe_2021
cols = ["spbe_2021", "hdi_2021", "poverty_2021", "log_pop", "kota", "java", "internet_2021"] + fis
S_ = Step(s); X = S_.X(cols); y = S_.f.dy.values.astype(float)
b, se, e = S_.crve(X, y)
r2 = 1 - e @ e / ((y - y.mean()) @ (y - y.mean()))
p(f"  n={len(s)}  R2={r2:.3f}  clusters={S_.G}")
for i, c in enumerate(cols, 1):
    p(f"    {c:15s} {b[i]:+.4f}  p {tp(b[i] / se[i], S_.G - 1):.3f}")

p()
p("(2) Placebo: top-tercile own-source revenue per capita outside Java")
nj = (d.java == 0) & okf
cut = d.loc[nj, "log_pad_pc"].quantile(2 / 3)
d["pl_pad"] = (nj & (d.log_pad_pc >= cut)).astype(int)
p(f"  placebo regions: {int(d.pl_pad.sum())} (regions without fiscal data count as 0)")
for prev, cur, need, lab in [("spbe_2021", "spbe_2022", ["spbe_2021", "spbe_2022"], "2021->2022"),
                             ("spbe_2022", "spbe_2023", ["spbe_2022", "spbe_2023"], "2022->2023"),
                             ("spbe_2023", "spbe_2024", ["spbe_2022", "spbe_2023", "spbe_2024"], "2023->2024"),
                             ("spbe_2021", "spbe_2023", ["spbe_2021", "spbe_2023"], "2021->2023")]:
    s = d.dropna(subset=need).copy(); s["dy"] = s[cur] - s[prev]
    S_ = Step(s); bb, ss, _ = S_.crve(S_.X([prev] + ctrl + ["java", "pl_pad"]), S_.f.dy.values.astype(float))
    tc = tcrit(S_.G - 1)
    p(f"  {lab}: n={len(s)}  placebo {bb[-1]:+.3f}  p {tp(bb[-1] / ss[-1], S_.G - 1):.2f}  "
      f"95% CI [{bb[-1] - tc * ss[-1]:+.2f}, {bb[-1] + tc * ss[-1]:+.2f}]")
Path(__file__).with_name("results_rev11e.txt").write_text("\n".join(out) + "\n")
