"""Revision step 1: add a bivariate catch-up model and a change model without the
2021 score to Table 3. Same sample, variables and clustered SEs as the public
analysis.py (spbe-public). Run:
    python analysis_rev1.py /path/to/spbe-public/data/spbe_regions_2021_2024.csv
Writes results_rev1.txt next to this script."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

DATA = sys.argv[1]
df = pd.read_csv(DATA)
df["java"] = df.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
df["kota"] = (df.type == "Kota").astype(int)
df["log_pop"] = np.log(df.pop_2021_thousand)

# Identical sample rule to analysis.py
kk = df[(df.type != "Provinsi") & df.spbe_2021.notna() & df.spbe_2024.notna() & (df.spbe_2021 > 1.0)]
controls = ["hdi_2021", "poverty_2021", "log_pop", "kota", "java", "internet_2021"]
d = kk.dropna(subset=["spbe_2021"] + controls + ["change_2021_2024"]).copy()
G = d.province_2024.values

out = []


def p(s=""):
    out.append(s)
    print(s)


def ols(y, X, groups):
    """OLS with province-clustered SEs, same small-sample adjustment as analysis.py."""
    X1 = np.column_stack([np.ones(len(X)), X.values])
    n, k = X1.shape
    b = np.linalg.lstsq(X1, y, rcond=None)[0]
    e = y - X1 @ b
    XtXi = np.linalg.inv(X1.T @ X1)
    meat = np.zeros((k, k))
    for g in np.unique(groups):
        s = X1[groups == g].T @ e[groups == g]
        meat += np.outer(s, s)
    ng = len(np.unique(groups))
    adj = ng / (ng - 1) * (n - 1) / (n - k)
    se = np.sqrt(np.diag(XtXi @ meat @ XtXi * adj))
    r2 = 1 - e @ e / ((y - y.mean()) @ (y - y.mean()))
    return dict(zip(["const"] + list(X.columns), zip(b, se))), r2, n, ng


def show(title, res):
    coefs, r2, n, ng = res
    p(f"== {title}  n={n}  clusters={ng}  R2={r2:.3f}")
    for nm, (bb, s) in coefs.items():
        p(f"  {nm:15s} {bb:8.3f}  se {s:6.3f}  t {bb / s:6.2f}")
    p()


y = d.change_2021_2024.values
models = {
    "B (as published): change on 2021 score + controls": ols(y, d[["spbe_2021"] + controls], G),
    "B1 bivariate: change on 2021 score only": ols(y, d[["spbe_2021"]], G),
    "B2 no baseline: change on controls, without 2021 score": ols(y, d[controls], G),
    "B3 Java only: change on Java dummy": ols(y, d[["java"]], G),
}

p("Revision step 1 - catch-up and Java gap without conditioning on the 2021 score")
p(f"Sample: n = {len(d)} regencies/cities (same as Table 3); Java = {int(d.java.sum())}; "
  f"province clusters (2024 boundaries) = {d.province_2024.nunique()}; "
  f"provinces with Java regions = {d.loc[d.java == 1, 'province_2024'].nunique()}")
gm = d.groupby("java")[["spbe_2021", "spbe_2024", "change_2021_2024"]].mean()
p(f"Mean change (n={len(d)}): Java {gm.loc[1, 'change_2021_2024']:.3f}, outside {gm.loc[0, 'change_2021_2024']:.3f}, "
  f"diff {gm.loc[1, 'change_2021_2024'] - gm.loc[0, 'change_2021_2024']:.3f}")
p(f"Raw Java gap (n={len(d)}): 2021 {gm.loc[1, 'spbe_2021'] - gm.loc[0, 'spbe_2021']:.3f}, "
  f"2024 {gm.loc[1, 'spbe_2024'] - gm.loc[0, 'spbe_2024']:.3f}")
p()
for title, res in models.items():
    show(title, res)

Path(__file__).with_name("results_rev1.txt").write_text("\n".join(out) + "\n")
