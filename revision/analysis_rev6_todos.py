"""Close the remaining data TODOs in the paper.

1. Tables 1 and 2 (descriptives), so that every printed number has a producing script.
2. Model A2 with innovation index 0.00 treated as missing (0.00 = "Tidak Dapat Dinilai"
   in Kepmendagri 400.10.11-4898/2024, i.e. not assessed, not a score of zero).
3. Model B with the ten regions scored exactly 1.00 in 2021 included.
4. Limitation 6: impute 2021 scores for regencies/cities scored in 2024 but not in 2021,
   (a) predicted from the 2024 score and 2021 characteristics, (b) set to the minimum 1.00.
5. p-values with t(G-1) for every coefficient of Table 3.
Run: python analysis_rev6_todos.py PANEL.csv   -> results_rev6_todos.txt
"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

out = []


def p(s=""):
    out.append(s)
    print(s)


def tpv(t, d):
    x = d / (d + t * t); a, b = d / 2, 0.5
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


def clustered(f, ycol, cols):
    f = f.reset_index(drop=True)
    provs = np.unique(f.province_2024.values); gi = np.searchsorted(provs, f.province_2024.values)
    Gm = np.zeros((len(f), len(provs))); Gm[np.arange(len(f)), gi] = 1
    X = np.column_stack([np.ones(len(f))] + [f[c].values.astype(float) for c in cols]); y = f[ycol].values.astype(float)
    n, k = X.shape; G = len(provs)
    XtXi = np.linalg.inv(X.T @ X); b = XtXi @ X.T @ y; e = y - X @ b
    S = Gm.T @ (X * e[:, None]); V = XtXi @ (S.T @ S) @ XtXi * (G / (G - 1) * (n - 1) / (n - k))
    se = np.sqrt(np.diag(V)); r2 = 1 - e @ e / ((y - y.mean()) @ (y - y.mean()))
    return {c: (bb, s, bb / s, tpv(bb / s, G - 1)) for c, bb, s in zip(["const"] + cols, b, se)}, r2, n, G


df = pd.read_csv(sys.argv[1])
df["java"] = df.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
df["kota"] = (df.type == "Kota").astype(int)
df["log_pop"] = np.log(df.pop_2021_thousand)
kab = df[df.type != "Provinsi"].copy()
c21 = ["hdi_2021", "poverty_2021", "log_pop", "kota", "java", "internet_2021"]
c24 = ["hdi_2024", "poverty_2024", "log_pop", "kota", "java", "internet_2024"]
d = kab[kab.spbe_2021.notna() & kab.spbe_2024.notna() & (kab.spbe_2021 > 1.0)].dropna(subset=c21).copy()

# 1. descriptives
p(f"1. Table 1 (n={len(d)})")
desc = {"SPBE 2021": d.spbe_2021, "SPBE 2024": d.spbe_2024, "Change 2021-2024": d.change_2021_2024,
        "HDI 2021": d.hdi_2021, "Poverty 2021": d.poverty_2021, "Population 2021 (thousands)": d.pop_2021_thousand,
        "Internet 2021": d.internet_2021, "Internet 2024": d.internet_2024}
for k, v in desc.items():
    p(f"  {k:28s} mean {v.mean():8.2f}  sd {v.std():7.2f}  min {v.min():7.2f}  max {v.max():8.2f}")
inn = d.innovation_2024.dropna()
p(f"  {'Innovation 2024 (all)':28s} n {len(inn)}  mean {inn.mean():.2f}  sd {inn.std():.2f}  min {inn.min():.2f}  max {inn.max():.2f}")
inn2 = inn[inn > 0]
p(f"  {'Innovation 2024 (0 = missing)':28s} n {len(inn2)}  mean {inn2.mean():.2f}  sd {inn2.std():.2f}  min {inn2.min():.2f}  max {inn2.max():.2f}")
p(f"  share rated Good or better (>= 2.6): 2021 {(d.spbe_2021 >= 2.6).mean():.3f}, 2024 {(d.spbe_2024 >= 2.6).mean():.3f}")
p("Table 2")
for j, lab in ((1, "Java"), (0, "Outside")):
    s = d[d.java == j]
    p(f"  {lab:8s} n={len(s)}  mean21 {s.spbe_2021.mean():.2f}  mean24 {s.spbe_2024.mean():.2f}  change {s.change_2021_2024.mean():.2f}"
      f"  Good21 {(s.spbe_2021 >= 2.6).mean():.3f}  Good24 {(s.spbe_2024 >= 2.6).mean():.3f}")
p(f"  SD 2021 {d.spbe_2021.std():.2f}, 2024 {d.spbe_2024.std():.2f}; CV 2021 {d.spbe_2021.std()/d.spbe_2021.mean():.2f}, "
  f"2024 {d.spbe_2024.std()/d.spbe_2024.mean():.2f}")
p()

# 2. A2 with 0.00 innovation as missing
p("2. Model A2, innovation 0.00 treated as missing")
for lab, sub in (("as printed (0 kept)", d.dropna(subset=["innovation_2024"])),
                 ("0 = missing", d[d.innovation_2024 > 0])):
    c, r2, n, G = clustered(sub, "spbe_2024", c24 + ["innovation_2024"])
    p(f"  {lab:20s} n={n} R2={r2:.3f}  innovation {c['innovation_2024'][0]:.4f} (t {c['innovation_2024'][2]:.2f}, "
      f"p {c['innovation_2024'][3]:.4f})  Java {c['java'][0]:.3f} (t {c['java'][2]:.2f})")
p()

# 3. Model B with the 1.00 regions
p("3. Model B including regions scored exactly 1.00 in 2021")
d100 = kab[kab.spbe_2021.notna() & kab.spbe_2024.notna()].dropna(subset=c21).copy()
p(f"  regions with 2021 = 1.00 and full controls: {int((d100.spbe_2021 == 1.0).sum())}")
for lab, sub in (("excluded (paper)", d), ("included", d100)):
    c, r2, n, G = clustered(sub, "change_2021_2024", ["spbe_2021"] + c21)
    p(f"  {lab:18s} n={n} R2={r2:.3f}  SPBE 2021 {c['spbe_2021'][0]:.3f} (t {c['spbe_2021'][2]:.2f})  "
      f"Java {c['java'][0]:.3f} (t {c['java'][2]:.2f}, p {c['java'][3]:.4f})")
p()

# 4. Limitation 6 imputation
p("4. Limitation 6: regencies/cities scored in 2024")
all24 = kab[kab.spbe_2024.notna()].copy()
miss = all24.spbe_2021.isna()
g24 = all24.groupby("java").spbe_2024.mean()
p(f"  n scored in 2024: {len(all24)}; without a 2021 score: {int(miss.sum())} (Java {int(all24[miss].java.sum())}); "
  f"2024 gap {g24.loc[1]-g24.loc[0]:.3f}")
fitc = ["spbe_2024", "hdi_2021", "poverty_2021", "log_pop", "kota", "java"]
tr = all24[~miss].dropna(subset=fitc + ["spbe_2021"])
X = np.column_stack([np.ones(len(tr))] + [tr[c].values for c in fitc]); b = np.linalg.lstsq(X, tr.spbe_2021.values, rcond=None)[0]
te = all24[miss].copy()
ok = te[fitc].notna().all(axis=1)
te.loc[ok, "imp"] = np.column_stack([np.ones(ok.sum())] + [te.loc[ok, c].values for c in fitc]) @ b
p(f"  regions without 2021 score that have all predictors: {int(ok.sum())} of {len(te)}")
for lab, fill in (("(a) predicted", te["imp"]), ("(b) set to 1.00", pd.Series(1.0, index=te.index))):
    s21 = all24.spbe_2021.copy(); s21.loc[te.index] = fill
    s = all24.assign(s21=s21).dropna(subset=["s21"])
    g = s.groupby("java").s21.mean()
    p(f"  {lab:16s} n={len(s)}  2021 gap {g.loc[1]-g.loc[0]:.3f}")
p()

# 5. Table 3 p-values
p("5. Table 3 p-values, t(G-1)")
for lab, sub, ycol, cols in (("A: SPBE 2024", d, "spbe_2024", c24),
                             ("B: change", d, "change_2021_2024", ["spbe_2021"] + c21),
                             ("C: rank change", d.assign(rank_change=d.spbe_2024.rank(pct=True) - d.spbe_2021.rank(pct=True)),
                              "rank_change", ["spbe_2021"] + c21)):
    c, r2, n, G = clustered(sub, ycol, cols)
    p(f"  {lab:15s} " + ", ".join(f"{k} p={v[3]:.3f}" for k, v in c.items() if k != "const"))

Path(__file__).with_name("results_rev6_todos.txt").write_text("\n".join(out) + "\n")
