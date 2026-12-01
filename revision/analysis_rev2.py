"""Revision step 2: inference for the Java coefficient when only five provinces are "treated".

For Models A (level 2024), B (change with 2021 score) and B2 (change without 2021 score):
  1. Cluster-robust t-test with t(G-1) reference distribution (G = 35 province clusters).
  2. Wild cluster restricted bootstrap (WCR), Webb six-point weights, H0: beta_java = 0.
  3. Wild cluster unrestricted bootstrap (WCU), for comparison.
     With few treated clusters WCR tends to under-reject and WCU to over-reject
     (MacKinnon & Webb), so the truth usually lies between them.
  4. Randomisation inference: the "Java" label is moved to every possible set of five
     provinces (C(35,5) = 324,632 sets); p = share of sets with |t| at least as large.
  5. Leave-one-Java-province-out estimates.

Same sample, variables and CRVE formula as spbe-public/analysis.py. Needs pandas, numpy.
Run: python analysis_rev2.py /path/to/spbe_regions_2021_2024.csv   -> results_rev2.txt
"""
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

DATA = sys.argv[1]
B = 9999
SEED = 20261130

df = pd.read_csv(DATA)
df["java"] = df.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
df["kota"] = (df.type == "Kota").astype(int)
df["log_pop"] = np.log(df.pop_2021_thousand)
kk = df[(df.type != "Provinsi") & df.spbe_2021.notna() & df.spbe_2024.notna() & (df.spbe_2021 > 1.0)]
c21 = ["hdi_2021", "poverty_2021", "log_pop", "kota", "java", "internet_2021"]
d = kk.dropna(subset=["spbe_2021"] + c21 + ["change_2021_2024"]).copy().reset_index(drop=True)

MODELS = {
    "A  level 2024": ("spbe_2024", ["hdi_2024", "poverty_2024", "log_pop", "kota", "java", "internet_2024"]),
    "B  change, with 2021 score": ("change_2021_2024", ["spbe_2021"] + c21),
    "B2 change, without 2021 score": ("change_2021_2024", c21),
}

prov = d.province_2024.values
provs = np.unique(prov)
gidx = np.searchsorted(provs, prov)                 # cluster index per row
Gmat = np.zeros((len(d), len(provs)))
Gmat[np.arange(len(d)), gidx] = 1.0                 # n x G indicator
G = len(provs)
java_provs = sorted(d.loc[d.java == 1, "province_2024"].unique())

out = []


def p(s=""):
    out.append(s)
    print(s)


# ---------- Student t two-sided p-value without scipy ----------
def _betacf(a, b, x, itmax=300, eps=1e-14):
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, dd = 1.0, 1.0 - qab * x / qap
    dd = 1.0 / (dd if abs(dd) > 1e-300 else 1e-300)
    h = dd
    for m in range(1, itmax + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        dd = 1.0 + aa * dd; dd = 1.0 / (dd if abs(dd) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(1.0 + aa / c) > 1e-300 else 1e-300
        h *= dd * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        dd = 1.0 + aa * dd; dd = 1.0 / (dd if abs(dd) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(1.0 + aa / c) > 1e-300 else 1e-300
        delta = dd * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def betai(a, b, x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lbt) * _betacf(b, a, 1 - x) / b


def t_pvalue(t, df_):
    return betai(df_ / 2.0, 0.5, df_ / (df_ + t * t))


# ---------- OLS with CRVE (vectorised over clusters) ----------
def design(cols, frame):
    return np.column_stack([np.ones(len(frame)), frame[cols].values.astype(float)])


def crve_t(X, y, j, XtXi=None, Gm=Gmat):
    """Return (beta_j, se_j, t_j) for column j; CRVE with analysis.py's small-sample factor."""
    n, k = X.shape
    if XtXi is None:
        XtXi = np.linalg.inv(X.T @ X)
    b = XtXi @ (X.T @ y)
    e = y - X @ b
    S = Gm.T @ (X * e[:, None])                    # G x k cluster scores
    ng = Gm.shape[1]
    adj = ng / (ng - 1) * (n - 1) / (n - k)
    V = XtXi @ (S.T @ S) @ XtXi * adj
    se = math.sqrt(V[j, j])
    return b[j], se, b[j] / se


WEBB = np.array([-math.sqrt(1.5), -1.0, -math.sqrt(0.5), math.sqrt(0.5), 1.0, math.sqrt(1.5)])


def wild_bootstrap(X, y, j, restricted, rng):
    n, k = X.shape
    XtXi = np.linalg.inv(X.T @ X)
    b_hat, _, t_hat = crve_t(X, y, j, XtXi)
    if restricted:                                  # impose beta_j = 0
        Xr = np.delete(X, j, axis=1)
        br = np.linalg.lstsq(Xr, y, rcond=None)[0]
        fit, res, centre = Xr @ br, y - Xr @ br, 0.0
    else:
        bu = XtXi @ (X.T @ y)
        fit, res, centre = X @ bu, y - X @ bu, b_hat
    ts = np.empty(B)
    for i in range(B):
        w = rng.choice(WEBB, size=G)[gidx]
        ystar = fit + w * res
        bj, se, _ = crve_t(X, ystar, j, XtXi)
        ts[i] = (bj - centre) / se
    return float((np.abs(ts) >= abs(t_hat)).mean())


def randomisation_inference(cols, yname):
    """Move the Java label to every set of 5 provinces; compare |t|."""
    X = design(cols, d)
    y = d[yname].values.astype(float)
    j = cols.index("java") + 1
    _, _, t_obs = crve_t(X, y, j)
    tabs = []
    for combo in combinations(range(G), len(java_provs)):
        fake = np.isin(gidx, combo).astype(float)
        X[:, j] = fake
        XtX = X.T @ X
        if abs(np.linalg.det(XtX)) < 1e-10:
            continue
        tabs.append(abs(crve_t(X, y, j, np.linalg.inv(XtX))[2]))
    tabs = np.array(tabs)
    return float((tabs >= abs(t_obs) - 1e-12).mean()), len(tabs), int((tabs >= abs(t_obs) - 1e-12).sum())


rng = np.random.default_rng(SEED)
p("Revision step 2 - inference for the Java coefficient")
p(f"n = {len(d)}; province clusters = {G}; Java provinces = {len(java_provs)}: {', '.join(java_provs)}")
p(f"Wild bootstrap: Webb weights, B = {B}, seed = {SEED}. Randomisation: all sets of {len(java_provs)} of {G} provinces.")
p()
for name, (yname, cols) in MODELS.items():
    X = design(cols, d)
    y = d[yname].values.astype(float)
    j = cols.index("java") + 1
    b, se, t = crve_t(X, y, j)
    p(f"== Model {name}")
    p(f"  Java coef {b:.3f}  CRVE se {se:.3f}  t {t:.2f}  p[t({G - 1})] {t_pvalue(t, G - 1):.4f}")
    p(f"  Wild cluster bootstrap p:  restricted (WCR) {wild_bootstrap(X, y, j, True, rng):.4f}   "
      f"unrestricted (WCU) {wild_bootstrap(X, y, j, False, rng):.4f}")
    ri_p, n_sets, n_ext = randomisation_inference(cols, yname)
    p(f"  Randomisation inference p: {ri_p:.4f}  ({n_ext} of {n_sets} province sets with |t| >= observed)")
    for jp in java_provs:
        keep = d.province_2024 != jp
        dd_ = d[keep]
        gi = np.searchsorted(np.unique(dd_.province_2024.values), dd_.province_2024.values)
        Gm = np.zeros((len(dd_), gi.max() + 1)); Gm[np.arange(len(dd_)), gi] = 1.0
        bb, ss, tt = crve_t(design(cols, dd_), dd_[yname].values.astype(float), j, Gm=Gm)
        p(f"  drop {jp:15s} n={len(dd_):3d}  Java {bb:6.3f}  t {tt:5.2f}")
    p()

Path(__file__).with_name("results_rev2.txt").write_text("\n".join(out) + "\n")
