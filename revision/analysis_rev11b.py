"""Revision 11b: (1) sensitivity of the measurement-error correction for the round-by-round Java estimates;
(2) a two-way fixed-effects (region and year) model with Java-by-year interactions on the balanced four-round panel.

(1) Levels form of Model D: score_t = a + rho * score_{t-1} + controls + Java (the Java coefficient equals that of the
    change model). (a) OLS; (b) IV with score_{t-2} (the paper's estimate); (c) for 2023->2024, IV with score_{t-3}
    (2021) instead, and with both lags; (d) errors-in-variables correction for assumed reliabilities of score_{t-1}
    (0.95, 0.90, 0.80), with province-cluster bootstrap 95% intervals.
(2) With region and year effects and no time-varying controls, the Java x year coefficients equal the change in the
    Java gap relative to the base year; they are estimated as long differences y_it - y_i,base on Java, with
    province-clustered t, wild cluster restricted bootstrap and randomisation-inference p-values.

Run: python analysis_rev11b.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
"""
import math
import re
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

PANEL, S22, S23 = sys.argv[1:4]
B, SEED, BOOT = 9999, 20261204, 999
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
rng = np.random.default_rng(SEED)


def iv(S_, cur, endo, insts, exog):
    """2SLS of cur on [endo] + exog, instruments insts + exog; returns coefficients and clustered SEs."""
    X = S_.X([endo] + exog); Z = S_.X(insts + exog)
    Xh = Z @ np.linalg.lstsq(Z, X, rcond=None)[0]
    return S_.crve(X, S_.f[cur].values.astype(float), Xh) if False else _iv_crve(S_, X, Xh, S_.f[cur].values.astype(float))


def _iv_crve(S_, X, Xh, y):
    n, k = X.shape
    A = np.linalg.inv(Xh.T @ Xh); b = A @ (Xh.T @ y); e = y - X @ b
    Sg = S_.Gm.T @ (Xh * e[:, None]); V = A @ (Sg.T @ Sg) @ A * (S_.G / (S_.G - 1) * (n - 1) / (n - k))
    return b, np.sqrt(np.diag(V))


def eiv(f, cur, prev, exog, lam):
    """OLS with the moment matrix corrected for classical error in prev, given its reliability lam."""
    X = np.column_stack([np.ones(len(f))] + [f[c].values.astype(float) for c in [prev] + exog]); y = f[cur].values.astype(float)
    M = X.T @ X; M[1, 1] -= len(f) * (1 - lam) * f[prev].var(ddof=1)
    return np.linalg.solve(M, X.T @ y)


p("(1) Measurement-error sensitivity, round-by-round Java coefficient (levels form; equals the change-model coefficient)")
exog = ctrl + ["java"]; jx = 1 + 1 + len(ctrl)          # position of java in [const, prev] + ctrl + [java]
for prev, cur, lags, need, lab in [("spbe_2022", "spbe_2023", [["spbe_2021"]], ["spbe_2021", "spbe_2022", "spbe_2023"], "2022->2023"),
                                   ("spbe_2023", "spbe_2024", [["spbe_2022"], ["spbe_2021"], ["spbe_2021", "spbe_2022"]],
                                    ["spbe_2021", "spbe_2022", "spbe_2023", "spbe_2024"], "2023->2024")]:
    base_need = ["spbe_2022", "spbe_2023"] if lab == "2022->2023" else ["spbe_2022", "spbe_2023", "spbe_2024"]
    s = d.dropna(subset=base_need).copy(); S_ = Step(s)
    b, se, _ = S_.crve(S_.X([prev] + exog), S_.f[cur].values.astype(float))
    b0, _, _ = S_.crve(S_.X(ctrl + ["java"]), (S_.f[cur] - S_.f[prev]).values.astype(float))
    p(f"  {lab}: n={len(s)}  OLS Java {b[jx]:.3f} (p {tp(b[jx] / se[jx], S_.G - 1):.3f}, rho {b[1]:.3f});  "
      f"change model without previous score: Java {b0[-1]:.3f}")
    for ins in lags:
        sv = s.dropna(subset=ins); Sv = Step(sv)
        bi, si = iv(Sv, cur, prev, ins, exog)
        Z = Sv.X(ins + exog); fb, fse, _ = Sv.crve(Z, Sv.f[prev].values.astype(float))
        F = np.mean([(fb[1 + i] / fse[1 + i]) ** 2 for i in range(len(ins))]) if len(ins) == 1 else float("nan")
        p(f"      IV, instrument {'+'.join(ins):22s} n={len(sv)}  Java {bi[jx]:.3f} (p {tp(bi[jx] / si[jx], Sv.G - 1):.3f})  "
          f"rho {bi[1]:.3f}" + (f"  first-stage F {F:.0f}" if not math.isnan(F) else ""))
    provs = s.province_2024.unique()
    for lam in (0.95, 0.90, 0.80):
        be = eiv(s, cur, prev, exog, lam)[jx]
        boots = []
        for _ in range(BOOT):
            pick = rng.choice(provs, size=len(provs), replace=True)
            sb = pd.concat([s[s.province_2024 == pv] for pv in pick])
            if sb.java.nunique() < 2:
                continue
            boots.append(eiv(sb, cur, prev, exog, lam)[jx])
        lo, hi = np.percentile(boots, [2.5, 97.5])
        p(f"      reliability {lam:.2f}: Java {be:.3f}  95% cluster-bootstrap interval [{lo:.3f}, {hi:.3f}]")
p()

p("(2) Two-way fixed effects (region and year), Java x year, balanced four-round panel")
bal = d.dropna(subset=["spbe_2021", "spbe_2022", "spbe_2023", "spbe_2024"]).copy()
p(f"  n = {len(bal)} regions x 4 rounds = {4 * len(bal)} observations; Java regions {int(bal.java.sum())}")
g = {y: bal.loc[bal.java == 1, f"spbe_{y}"].mean() - bal.loc[bal.java == 0, f"spbe_{y}"].mean() for y in (2021, 2022, 2023, 2024)}
p("  raw gap by round: " + ", ".join(f"{y} {v:.3f}" for y, v in g.items()))
for base in (2021, 2022):
    p(f"  base year {base}:")
    for y in [t for t in (2021, 2022, 2023, 2024) if t != base]:
        s = bal.copy(); s["dy"] = s[f"spbe_{y}"] - s[f"spbe_{base}"]
        S_ = Step(s); X = S_.X(["java"]); yy = S_.f.dy.values.astype(float)
        b, se, _ = S_.crve(X, yy)
        b2, _, _ = S_.crve(S_.X(["ej", "oj"]), yy)
        p(f"    Java x {y}: {b[1]:+.3f}  p_t {tp(b[1] / se[1], S_.G - 1):.3f}  p_wcr {S_.wcr(X, yy, 1, rng):.3f}  "
          f"RI {S_.ri(X, yy, 1):.3f}   | East Java x {y} {b2[1]:+.3f}, other Java x {y} {b2[2]:+.3f}")
Path(__file__).with_name("results_rev11b.txt").write_text("\n".join(out) + "\n")
