"""Revision 11d: a direct test of H4. H4 is a claim about differences between steps (the Java advantage is larger in
2022->2023 and 2023->2024 than in 2021->2022), so we test the contrasts themselves rather than comparing which
step-by-step estimates are significant.

The three steps are stacked for the 335 regions scored in all four rounds. Every coefficient is step-specific (a
fully interacted model, so each step's estimates equal a separate regression), and the covariance is clustered by
province across steps, which allows for the same region and province appearing in every step.
(a) conditional: change on previous score + 2021 controls + Java, per step (Model D);
(b) unconditional: change on Java only, per step (the gap changes behind Model E).
Contrasts: step2 - step1, step3 - step1, and the mean of steps 2 and 3 minus step 1.
p-values: cluster-robust t (G-1 df) and randomisation inference that reassigns the Java label to every set of five
provinces (two-sided, on the contrast's t-statistic).

Run: python analysis_rev11d.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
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

bal = d.dropna(subset=["spbe_2021", "spbe_2022", "spbe_2023", "spbe_2024"]).reset_index(drop=True)
provs = np.unique(bal.province_2024.values); gi_r = np.searchsorted(provs, bal.province_2024.values); G = len(provs)
steps = [("spbe_2021", "spbe_2022"), ("spbe_2022", "spbe_2023"), ("spbe_2023", "spbe_2024")]
n = len(bal); S = len(steps)
gi = np.tile(gi_r, S)
Gm = np.zeros((n * S, G)); Gm[np.arange(n * S), gi] = 1
y = np.concatenate([(bal[c] - bal[pv]).values for pv, c in steps]).astype(float)


def design(java, conditional):
    blocks = []
    for s_, (pv, c) in enumerate(steps):
        cols = [np.ones(n)] + ([bal[pv].values] + [bal[x].values for x in ctrl] if conditional else []) + [java]
        blocks.append(np.column_stack(cols).astype(float))
    k = blocks[0].shape[1]
    X = np.zeros((n * S, k * S))
    for s_, B in enumerate(blocks):
        X[s_ * n:(s_ + 1) * n, s_ * k:(s_ + 1) * k] = B
    jidx = [s_ * k + k - 1 for s_ in range(S)]
    return X, jidx


def contrast_t(X, jidx, cvec):
    XtXi = np.linalg.inv(X.T @ X); b = XtXi @ X.T @ y; e = y - X @ b
    Sg = Gm.T @ (X * e[:, None]); m, kk = X.shape
    V = XtXi @ (Sg.T @ Sg) @ XtXi * (G / (G - 1) * (m - 1) / (m - kk))
    c = np.zeros(kk)
    for j, w in zip(jidx, cvec):
        c[j] = w
    est = c @ b; se = math.sqrt(c @ V @ c)
    return est, est / se, b[jidx]


contrasts = {"2022-23 minus 2021-22": [-1, 1, 0], "2023-24 minus 2021-22": [-1, 0, 1],
             "mean(2022-23, 2023-24) minus 2021-22": [-1, 0.5, 0.5]}
java0 = bal.java.values.astype(float)
nj = len(np.unique(gi_r[java0 == 1]))
p(f"Stacked panel: {n} regions x {S} steps; {G} province clusters, {nj} with Java regions")
for conditional, lab in ((True, "(a) conditional (previous score + 2021 controls)"), (False, "(b) unconditional (no controls)")):
    X0, jidx = design(java0, conditional)
    obs = {k: contrast_t(X0, jidx, v) for k, v in contrasts.items()}
    p(lab)
    p("  step-by-step Java coefficients: " + ", ".join(f"{b:+.3f}" for b in next(iter(obs.values()))[2]))
    ts = {k: [] for k in contrasts}
    for combo in combinations(range(G), nj):
        jv = np.isin(gi_r, combo).astype(float)
        X, _ = design(jv, conditional)
        if np.linalg.matrix_rank(X.T @ X) < X.shape[1]:
            continue
        XtXi = np.linalg.inv(X.T @ X); b = XtXi @ X.T @ y; e = y - X @ b
        Sg = Gm.T @ (X * e[:, None]); m, kk = X.shape
        V = XtXi @ (Sg.T @ Sg) @ XtXi * (G / (G - 1) * (m - 1) / (m - kk))
        for k, v in contrasts.items():
            c = np.zeros(kk)
            for j, w in zip(jidx, v):
                c[j] = w
            ts[k].append((c @ b) / math.sqrt(c @ V @ c))
    for k in contrasts:
        est, t, _ = obs[k]; arr = np.array(ts[k])
        p(f"  {k:38s} {est:+.3f}  p_t {tp(t, G - 1):.3f}  RI two-sided {np.mean(np.abs(arr) >= abs(t) - 1e-12):.3f}  "
          f"(sets {len(arr)})")
Path(__file__).with_name("results_rev11d.txt").write_text("\n".join(out) + "\n")
