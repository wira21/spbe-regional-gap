"""Revision 11g: standard errors and 95% confidence intervals for Tables 3, 5 and 6.
Cluster-robust (CR1) by province, t-distribution with G-1 degrees of freedom, as in the p-values already reported.

Run: python analysis_rev11g.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv data_djpk/djpk_2021.csv
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
PANEL, S22, S23, DJPK = sys.argv[1:5]
src = (HERE / "analysis_rev11.py").read_text(encoding="utf8")
sys.argv = [sys.argv[0], PANEL, S22, S23]
exec(src.split('p("(1) Tables 5 and 6')[0])          # helpers (key, tp, Step, fit) and the main sample d
out.clear()

import numpy as np
import pandas as pd


def tq(dfree, q=0.975):
    lo, hi = 0.0, 50.0                                   # invert the t CDF by bisection using tp()
    for _ in range(200):
        m = (lo + hi) / 2
        if tp(m, dfree) / 2 > 1 - q:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def row(S_, b, se, i):
    t = b[i] / se[i]; c = tq(S_.G - 1)
    return f"{b[i]:+.3f}  SE {se[i]:.3f}  p {tp(t, S_.G - 1):.3f}  95% CI [{b[i] - c * se[i]:+.3f}, {b[i] + c * se[i]:+.3f}]"


def table(label, f, y, cols):
    S_, X, yy, b, se, r2 = fit(f, y, cols)
    p(f"{label}  n={len(f)}  clusters={S_.G}  R2={r2:.3f}  t crit {tq(S_.G - 1):.3f}")
    for i, c in enumerate(cols, 1):
        p(f"    {c:15s} {row(S_, b, se, i)}")


p("(1) Tables 5 and 6")
table("A: SPBE 2024", d, "spbe_2024", c24)
table("B: change", d, "change", ["spbe_2021"] + c21)
table("C: rank change", d, "rank_change", ["spbe_2021"] + c21)
table("B1: 2021 score only", d, "change", ["spbe_2021"])
table("B2: without 2021 score", d, "change", c21)
d["k"] = d.name.map(key)
fz = pd.read_csv(DJPK)
DJPK_NAMES = {"Kab. OKU Selatan": "Kab. Ogan Komering Ulu Sel.", "Kab. OKU Timur": "Kab. Ogan Komering Ulu Timur",
              "Kota Padang Sidempuan": "Kota Padangsidimpuan"}
fz = fz[~fz.name.str.startswith("Prov.")].assign(k=lambda x: x.name.replace(DJPK_NAMES).map(key))
fz = fz[~fz.k.duplicated(keep=False)]
df_ = d.merge(fz[["k", "rev", "pad", "tc"]], on="k", how="left")
df_["log_pad_pc"] = np.log(df_.pad / (df_.pop_2021_thousand * 1000)); df_["transfer_dep"] = 100 * df_.tc / df_.rev
okf = df_.rev.notna() & (df_.pad > 0)
table("B': B + fiscal capacity", df_[okf], "change", ["spbe_2021"] + c21 + ["log_pad_pc", "transfer_dep"])
p()

p("(2) Table 3: Java coefficient by step")
for path, col in ((S22, "spbe_2022"), (S23, "spbe_2023")):
    s = pd.read_csv(path)
    s = s[s.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", col]].drop_duplicates("k")
    d = d.merge(s, on="k", how="left")
ctrl = [c for c in c21 if c != "java"]


def iv(S_, y, endo, insts, exog):
    X = S_.X([endo] + exog); Z = S_.X(insts + exog); yy = S_.f[y].values.astype(float)
    Xh = Z @ np.linalg.lstsq(Z, X, rcond=None)[0]; n, k = X.shape
    A = np.linalg.inv(Xh.T @ Xh); b = A @ (Xh.T @ yy); e = yy - X @ b
    Sg = S_.Gm.T @ (Xh * e[:, None]); V = A @ (Sg.T @ Sg) @ A * (S_.G / (S_.G - 1) * (n - 1) / (n - k))
    return b, np.sqrt(np.diag(V))


for prev, cur, need, inst, lab in [("spbe_2021", "spbe_2022", ["spbe_2022"], None, "2021->2022"),
                                   ("spbe_2022", "spbe_2023", ["spbe_2022", "spbe_2023"], "spbe_2021", "2022->2023"),
                                   ("spbe_2023", "spbe_2024", ["spbe_2022", "spbe_2023"], "spbe_2022", "2023->2024"),
                                   ("spbe_2021", "spbe_2023", ["spbe_2023"], None, "2021->2023")]:
    s = d.dropna(subset=need).copy(); s["dy"] = s[cur] - s[prev]
    S_, X, yy, b, se, r2 = fit(s, "dy", [prev] + ctrl + ["java"]); j = len(ctrl) + 2
    p(f"  {lab}: n={len(s)} clusters={S_.G}")
    p(f"    with previous score     {row(S_, b, se, j)}")
    S2, X2, y2, b2, se2, _ = fit(s, "dy", ctrl + ["java"])
    p(f"    without previous score  {row(S2, b2, se2, len(ctrl) + 1)}")
    if inst:
        bi, si = iv(S_, cur, prev, [inst], ctrl + ["java"])
        p(f"    IV ({inst})        {row(S_, bi, si, j)}")
Path(__file__).with_name("results_rev11g.txt").write_text("\n".join(out) + "\n", encoding="utf8")
