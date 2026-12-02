"""Revision 10: three robustness checks asked for by the critique of revision 9.

(A) East Java on validated 2023 scores only: the steps that use the 2023 round are re-estimated on regions whose
    2023 score is confirmed by the ministry's open data (Satu Data Aparatur Negara).
(B) Fiscal capacity: 2021 realised own-source revenue (PAD) per capita and dependence on central transfers
    (central transfers / total revenue), from the DJPK SIKD portal, added to Model B and to the round-by-round
    models.
(C) Spatial dependence: Moran's I of the residuals of Model B and of the 2022->2023 model, with k-nearest-neighbour
    weights built from regency and city centroids (geoBoundaries IDN ADM2, source BPS), permutation p-values.

Run: python analysis_rev10_checks.py PANEL.csv data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv \
         data_djpk/djpk_2021.csv data_spatial/IDN_ADM2_simplified.geojson
"""
import json
import warnings
import math
import re
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

PANEL, S22, S23, DJPK, GEO = sys.argv[1:6]
warnings.filterwarnings('ignore', 'invalid value encountered in sqrt')
B, SEED, K_NN, PERM = 4999, 20261202, 5, 9999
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


# ---------------- data ----------------
df = pd.read_csv(PANEL)
df["java"] = df.province_2024.str.contains("Jawa|Banten|Yogyakarta|Jakarta").astype(int)
df["kota"] = (df.type == "Kota").astype(int)
df["log_pop"] = np.log(df.pop_2021_thousand)
kk = df[(df.type != "Provinsi") & df.spbe_2021.notna() & df.spbe_2024.notna() & (df.spbe_2021 > 1.0)]
ctrl = ["hdi_2021", "poverty_2021", "log_pop", "kota", "internet_2021"]
d = kk.dropna(subset=["spbe_2021"] + ctrl).copy()
d["k"] = d.name.map(key)
s22 = pd.read_csv(S22); s23 = pd.read_csv(S23)
d = d.merge(s22[s22.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", "spbe_2022"]].drop_duplicates("k"),
            on="k", how="left")
d = d.merge(s23[s23.type != "Provinsi"].assign(k=lambda x: x.name.map(key))[["k", "spbe_2023", "satudata_2023"]]
            .drop_duplicates("k"), on="k", how="left")
d["val23"] = d.satudata_2023.notna()
d["ej"] = (d.province_2024 == "Jawa Timur").astype(int); d["oj"] = ((d.java == 1) & (d.ej == 0)).astype(int)
p(f"Base sample: {len(d)} regencies and cities")

HAVE_DJPK = DJPK != '-'
if HAVE_DJPK:
    # fiscal capacity (DJPK, 2021 realisation)
    fz = pd.read_csv(DJPK)
    DJPK_NAMES = {"Kab. OKU Selatan": "Kab. Ogan Komering Ulu Sel.", "Kab. OKU Timur": "Kab. Ogan Komering Ulu Timur",
              "Kota Padang Sidempuan": "Kota Padangsidimpuan"}      # DJPK spellings -> panel spellings
    fz = fz[~fz.name.str.startswith("Prov.")].assign(k=lambda x: x.name.replace(DJPK_NAMES).map(key))
    dup = fz.k.duplicated(keep=False)
    if dup.any():
        p(f"  DJPK duplicate name keys dropped: {sorted(fz.loc[dup, 'name'])}")
    fz = fz[~dup]
    d = d.merge(fz[["k", "rev", "pad", "tc"]], on="k", how="left")
    d["log_pad_pc"] = np.log(d.pad / (d.pop_2021_thousand * 1000))
    d["transfer_dep"] = 100 * d.tc / d.rev
    fis = ["log_pad_pc", "transfer_dep"]
    p(f"DJPK 2021 realisation matched for {d.rev.notna().sum()} of {len(d)}; unmatched: "
      f"{sorted(d.loc[d.rev.isna(), 'name'].str.replace('Pemerintah ', ''))}")
    okf = d.rev.notna() & (d.pad > 0) & (d.rev > 0)
    p(f"  PAD per capita (Rp thousand), median Java {np.exp(d.loc[okf & (d.java == 1), 'log_pad_pc']).median() / 1e3:.0f}, "
      f"outside Java {np.exp(d.loc[okf & (d.java == 0), 'log_pad_pc']).median() / 1e3:.0f}; transfer dependence (%), "
      f"median Java {d.loc[okf & (d.java == 1), 'transfer_dep'].median():.1f}, outside {d.loc[okf & (d.java == 0), 'transfer_dep'].median():.1f}")
    p(f"  correlation with Java: log PAD pc {np.corrcoef(d.loc[okf, 'java'], d.loc[okf, 'log_pad_pc'])[0, 1]:.2f}, "
      f"transfer dependence {np.corrcoef(d.loc[okf, 'java'], d.loc[okf, 'transfer_dep'])[0, 1]:.2f}")
    p()
else:
    okf = pd.Series(False, index=d.index); fis = []

rng = np.random.default_rng(SEED)
steps = [("spbe_2021", "spbe_2022", ["spbe_2021", "spbe_2022"], "2021->2022"),
         ("spbe_2022", "spbe_2023", ["spbe_2022", "spbe_2023"], "2022->2023"),
         ("spbe_2023", "spbe_2024", ["spbe_2022", "spbe_2023", "spbe_2024"], "2023->2024"),
         ("spbe_2021", "spbe_2023", ["spbe_2021", "spbe_2023"], "2021->2023")]


def java_block(s, prev, extra, label, ri=True, wcr=True):
    S_ = Step(s); y = S_.f.dy.values.astype(float)
    cols = prev + ctrl + extra + ["java"]
    X = S_.X(cols); j = len(cols)
    b, se, _ = S_.crve(X, y)
    res = f"  {label:34s} n={len(s)}  Java {b[j]:.3f}  p_t {tp(b[j] / se[j], S_.G - 1):.3f}"
    if wcr:
        res += f"  p_wcr {S_.wcr(X, y, j, rng):.3f}"
    if ri:
        res += f"  RI {S_.ri(X, y, j):.3f}"
    b2, se2, _ = S_.crve(S_.X(prev + ctrl + extra + ["ej", "oj"]), y)
    res += f"  | East Java {b2[-2]:+.3f}  other Java {b2[-1]:+.3f}"
    if extra:
        res += "  | " + "  ".join(f"{c} {b[1 + cols.index(c)]:+.4f} (p {tp(b[1 + cols.index(c)] / se[1 + cols.index(c)], S_.G - 1):.3f})"
                                    for c in extra)
    p(res)


def ej_rank(s, prev):
    effs = []
    for pv, g in s.groupby("province_2024"):
        if len(g) < 3:
            continue
        t = s.assign(pd_=(s.province_2024 == pv).astype(int)); S_ = Step(t)
        b, _, _ = S_.crve(S_.X(prev + ctrl + ["pd_"]), S_.f.dy.values.astype(float)); effs.append((b[-1], pv))
    effs.sort(reverse=True)
    r = [i for i, e in enumerate(effs) if e[1] == "Jawa Timur"][0] + 1
    nxt = [e for e in effs if e[1] != "Jawa Timur"][0]
    return f"East Java own effect {effs[r - 1][0]:+.2f}, rank {r} of {len(effs)}; next {nxt[1]} {nxt[0]:+.2f}"


# ---------------- (A) validated 2023 rows ----------------
p("(A) Steps using the 2023 round, restricted to regions whose 2023 score is confirmed by open data")
p(f"  validated 2023 scores in the base sample: {int(d.val23.sum())} of {int(d.spbe_2023.notna().sum())}; "
  f"East Java {int(d.loc[d.ej == 1, 'val23'].sum())} of {int(d.loc[d.ej == 1, 'spbe_2023'].notna().sum())}")
for prev, cur, need, lab in steps[1:]:
    s = d.dropna(subset=need).copy(); s["dy"] = s[cur] - s[prev]
    sv = s[s.val23].copy()
    java_block(sv, [prev], [], f"{lab} validated only")
    p(f"      {ej_rank(sv, [prev])}")
p()

if HAVE_DJPK:
    # ---------------- (B) fiscal capacity ----------------
    p("(B) Adding 2021 fiscal capacity (log PAD per capita, central-transfer dependence %)")
    dB = d[okf].copy(); dB["dy"] = dB.spbe_2024 - dB.spbe_2021
    java_block(dB, ["spbe_2021"], [], "Model B, fiscal sample, no fiscal")
    java_block(dB, ["spbe_2021"], fis, "Model B + fiscal")
    java_block(dB, [], fis, "Model B2 (no 2021 score) + fiscal", ri=False, wcr=False)
    for prev, cur, need, lab in steps:
        s = d[okf].dropna(subset=need).copy(); s["dy"] = s[cur] - s[prev]
        java_block(s, [prev], [], f"{lab}, fiscal sample, no fiscal", wcr=False)
        java_block(s, [prev], fis, f"{lab} + fiscal", wcr=False)
        p(f"      with fiscal controls: {ej_rank(s, [prev] + fis)}")
    p()

# ---------------- (C) spatial dependence ----------------
geo = json.loads(Path(GEO).read_text())


def centroid(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    A = cx = cy = 0.0
    for poly in polys:
        ring = np.array(poly[0]); x, y = ring[:, 0], ring[:, 1]
        cr = x[:-1] * y[1:] - x[1:] * y[:-1]; a = cr.sum() / 2
        if abs(a) < 1e-12:
            continue
        A += a; cx += ((x[:-1] + x[1:]) * cr).sum() / 6; cy += ((y[:-1] + y[1:]) * cr).sum() / 6
    return cx / A, cy / A


cent = {}
for f_ in geo["features"]:
    nm = f_["properties"].get("shapeName", "")
    nm = {"Mahakam Hulu": "Mahakam Ulu"}.get(nm, nm)        # 2020 boundary name of Kab. Mahakam Ulu
    cent.setdefault(key(nm), []).append(centroid(f_["geometry"]))
p("(C) Spatial dependence of residuals (Moran's I, k = %d nearest neighbours, row-standardised, %d permutations)"
  % (K_NN, PERM))
ambig = sorted(k for k, v in cent.items() if len(v) > 1)


def geokey(row):
    k = re.sub(r"ulusel$", "uluselatan", row.k)      # "Ogan Komering Ulu Sel." in the panel
    if k in cent and len(cent[k]) == 1:
        return cent[k][0]
    alt = re.sub(r"^kab", "", k)          # boundary file may omit "Kabupaten"
    if row.kota == 0 and alt in cent and len(cent[alt]) == 1:
        return cent[alt][0]
    return None


d["xy"] = d.apply(geokey, axis=1)
p(f"  centroids matched for {d.xy.notna().sum()} of {len(d)}; unmatched: "
  f"{sorted(d.loc[d.xy.isna(), 'name'].str.replace('Pemerintah ', ''))}")


def moran(e, xy, prov=None):
    lat = np.radians([c[1] for c in xy]); lon = np.radians([c[0] for c in xy])
    dlat = lat[:, None] - lat[None]; dlon = lon[:, None] - lon[None]
    h = np.sin(dlat / 2) ** 2 + np.cos(lat[:, None]) * np.cos(lat[None]) * np.sin(dlon / 2) ** 2
    D = 2 * 6371 * np.arcsin(np.sqrt(h)); np.fill_diagonal(D, np.inf)
    W = np.zeros_like(D); nn = np.argsort(D, axis=1)[:, :K_NN]
    if prov is not None:                     # neighbours in other provinces only
        prov = np.asarray(prov, dtype=object); same = prov[:, None] == prov[None]; D = np.where(same, np.inf, D)
        nn = np.argsort(D, axis=1)[:, :K_NN]
    W[np.repeat(np.arange(len(e)), K_NN), nn.ravel()] = 1 / K_NN
    z = e - e.mean()
    I = (z @ W @ z) / (z @ z)
    r = np.random.default_rng(SEED)
    sims = np.array([(zp @ W @ zp) / (zp @ zp) for zp in (r.permutation(z) for _ in range(PERM))])
    return I, (1 + np.sum(sims >= I)) / (PERM + 1), np.median(D[np.arange(len(e)), nn[:, -1]])


def spatial(s, cols, label, cross=False):
    s = s[s.xy.notna()].copy(); S_ = Step(s)
    _, _, e = S_.crve(S_.X(cols), S_.f.dy.values.astype(float))
    I, pv, dk = moran(e, list(S_.f.xy), S_.f.province_2024.values if cross else None)
    p(f"  {label:44s} n={len(s)}  Moran's I {I:+.3f}  p {pv:.4f}  (median distance to 5th neighbour {dk:.0f} km)")
    return I


dC = d.copy(); dC["dy"] = dC.spbe_2024 - dC.spbe_2021
spatial(dC, ["spbe_2021"] + ctrl + ["java"], "Model B residuals")
if HAVE_DJPK:
    spatial(dC[okf], ["spbe_2021"] + ctrl + fis + ["java"], "Model B + fiscal residuals")
spatial(dC, ["spbe_2021"] + ctrl, "Model B without Java indicator")
spatial(dC, ["spbe_2021"] + ctrl + ["ej", "oj"], "Model B residuals, East Java split")
spatial(dC, ["spbe_2021"] + ctrl + ["java"], "Model B residuals, other-province neighbours", cross=True)
dF = dC.copy()
for pv in sorted(dF.province_2024.unique())[1:]:
    dF[f"fe_{pv}"] = (dF.province_2024 == pv).astype(int)
spatial(dF, ["spbe_2021"] + ctrl + [c for c in dF.columns if c.startswith("fe_")], "Model B residuals, province effects")
for prev, cur, need, lab in steps[1:3]:
    s = d.dropna(subset=need).copy(); s["dy"] = s[cur] - s[prev]
    spatial(s, [prev] + ctrl + ["java"], f"{lab} residuals")
    spatial(s, [prev] + ctrl + ["ej", "oj"], f"{lab} residuals, East Java split")
    spatial(s, [prev] + ctrl + ["java"], f"{lab} residuals, other-province neighbours", cross=True)
    # province fixed effects absorb provincial co-movement: is there dependence left within provinces?
    s2 = s.copy()
    for pv in sorted(s2.province_2024.unique())[1:]:
        s2[f"fe_{pv}"] = (s2.province_2024 == pv).astype(int)
    spatial(s2, [prev] + ctrl + [c for c in s2.columns if c.startswith("fe_")], f"{lab} residuals, province effects")
Path(__file__).with_name("results_rev10_checks.txt").write_text("\n".join(out) + "\n")
