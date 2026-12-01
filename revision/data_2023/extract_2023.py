"""Extract regional SPBE 2023 scores from KepmenPANRB 13/2024 (digital PDF, text layer)
and check them three ways: row numbering, index-vs-predikat consistency, and agreement
with the official Satu Data values (../data_satudata/spbe_satudata_clean.csv).

Run: python extract_2023.py "../raw_2023/Kepmenpan 13 tahun 2024.pdf" ../data_satudata/spbe_satudata_clean.csv
Outputs: spbe_2023_clean.csv, printed QA summary
Needs: pypdfium2
"""
import csv
import re
import sys
from collections import Counter
from pathlib import Path

import pypdfium2 as pdfium

HERE = Path(__file__).parent
PDF, SATU = sys.argv[1], sys.argv[2]
PRED = r"(Sangat Baik|Memuaskan|Baik|Cukup|Kurang)"
ROW = re.compile(rf"^(\d+)\s+(Pemerintah.+?)\s+(\d),(\d\d)\s+{PRED}$")
HEAD = re.compile(r"Hasil Evaluasi SPBE Pemerintah Daerah di (.+)$")


def category(x):
    return ("Kurang" if x < 1.8 else "Cukup" if x < 2.6 else "Baik" if x < 3.5
            else "Sangat Baik" if x < 4.2 else "Memuaskan")


def key(n):
    s = n.lower().replace("pemerintah", "").replace("kabupaten", "kab.").replace("provinsi", "prov")
    s = s.replace("kep.", "kepulauan").replace("kota mobagu", "kotamobagu")
    return re.sub(r"[^a-z]", "", s)


def by_seen_rows(rows, prov):
    return any(r["province_heading"] == prov for r in rows)


pdf = pdfium.PdfDocument(PDF)
rows, prov, buf, unparsed = [], None, "", []
for pi in range(len(pdf)):
    lines = [l.strip() for l in pdf[pi].get_textpage().get_text_range().splitlines()]
    for ln in lines:
        if not ln or ln.startswith("https://") or re.fullmatch(r"-\d+-", ln) or ln.startswith("No Nama Instansi"):
            continue
        m = HEAD.search(ln)
        if m:
            prov, buf = m.group(1).strip(), ""
            continue
        if prov is None:
            continue
        buf = (buf + " " + ln).strip() if buf else ln
        # a province heading that wrapped onto the next line ("... Kepulauan Bangka" / "Belitung")
        wrap = re.match(r"^([A-Za-z ]+?)\s+(\d+\s+Pemerintah.*)$", buf)
        if wrap and not by_seen_rows(rows, prov):
            prov, buf = f"{prov} {wrap.group(1).strip()}", wrap.group(2)
        r = ROW.match(re.sub(r"\s+", " ", buf))
        if r:
            no, name, a, b, pred = r.groups()
            rows.append({"page": pi + 1, "province_heading": prov, "no": int(no),
                         "name": re.sub(r"\s+", " ", name).strip(), "spbe_2023": float(f"{a}.{b}"),
                         "predikat_2023": pred})
            buf = ""
        elif re.search(PRED + r"$", buf) or len(buf) > 200:
            unparsed.append((pi + 1, buf))
            buf = ""

for r in rows:
    nm = r["name"]
    r["type"] = ("Provinsi" if ("Provinsi" in nm or nm in ("Pemerintah Aceh", "Pemerintah D.I. Yogyakarta",
                                                          "Pemerintah Daerah Istimewa Yogyakarta"))
                 else "Kota" if " Kota " in f" {nm} " else "Kabupaten")
    r["predikat_consistent"] = category(r["spbe_2023"]) == r["predikat_2023"]

# numbering continuity per province table
gaps = []
by = {}
for r in rows:
    by.setdefault(r["province_heading"], []).append(r["no"])
for p, nos in by.items():
    if nos != list(range(1, len(nos) + 1)):
        gaps.append((p, nos))

# official cross-check
sd = {key(r["nama"]): float(r["spbe_nilai"]) for r in csv.DictReader(open(SATU, encoding="utf8")) if r["tahun"] == "2023"}
agree = disagree = absent = 0
diffs = []
for r in rows:
    k = key(r["name"])
    if k not in sd:
        r["satudata_2023"] = ""
        absent += 1
        continue
    r["satudata_2023"] = sd[k]
    if abs(round(sd[k] + 1e-9, 2) - r["spbe_2023"]) < 0.0051:
        agree += 1
    else:
        disagree += 1
        diffs.append((r["name"], r["spbe_2023"], sd[k]))

with open(HERE / "spbe_2023_clean.csv", "w", newline="", encoding="utf8") as f:
    cols = ["page", "province_heading", "no", "name", "type", "spbe_2023", "predikat_2023",
            "predikat_consistent", "satudata_2023"]
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)

print("rows:", len(rows), Counter(r["type"] for r in rows), "| provinces:", len(by))
print("unparsed fragments:", unparsed or "none")
print("numbering gaps:", gaps or "none")
print("predikat inconsistent:", [(r["name"], r["spbe_2023"], r["predikat_2023"]) for r in rows if not r["predikat_consistent"]] or "none")
print(f"Satu Data: agree {agree}, disagree {disagree}, not in Satu Data {absent}")
for d in diffs[:20]:
    print("  differs:", d)
