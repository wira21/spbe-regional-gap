"""Cross-check the visual transcription of KepmenPANRB 108/2023 (SPBE 2022 results)
against the PDF's own OCR text layer (two independent readings = double entry).

Inputs : transcribed_2022.csv (this folder), the OCR text eval2022.txt
Outputs: reconcile_2022.csv with one status per row:
  agree        - OCR line found and its number equals the transcription
  disagree     - OCR number differs (re-checked on the page image; see qa_log)
  ocr_missing  - no usable OCR number for this row
Run: python reconcile_2022.py /path/to/work/eval2022.txt
"""
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
ocr_lines = Path(sys.argv[1]).read_text(encoding="utf8").splitlines()


def norm(s):
    s = s.lower().replace("kabupaten", "kab.").replace("pemerintah", "")
    return re.sub(r"[^a-z]", "", s)


def category(x):  # PermenPANRB 59/2020 thresholds
    return ("Kurang" if x < 1.8 else "Cukup" if x < 2.6 else "Baik" if x < 3.5
            else "Sangat Baik" if x < 4.2 else "Memuaskan")


# index OCR lines by normalised name prefix (text before the first digit)
ocr = []
for ln in ocr_lines:
    m = re.search(r"Pemerintah[^\d|]*", ln)
    if not m:
        continue
    name = norm(m.group(0))
    nums = re.findall(r"(?<![\d])(\d)[,.](\d{1,2})(?![\d])", ln[m.end():])
    ocr.append((name, [float(a + "." + b.ljust(2, "0")) for a, b in nums]))

rows = list(csv.DictReader(open(HERE / "transcribed_2022.csv", encoding="utf8")))
out, used = [], set()
for r in rows:
    key = norm(r["name"])
    idx = float(r["index"])
    cands = [i for i, (n, _) in enumerate(ocr) if n.strip() == key and i not in used]
    if not cands:  # fall back to containment (OCR names sometimes carry watermark junk)
        cands = [i for i, (n, _) in enumerate(ocr) if (key in n or n in key) and len(n) > 3 and i not in used]
    status, ocr_val = "ocr_missing", ""
    if cands:
        i = cands[0]
        used.add(i)
        nums = ocr[i][1]
        if nums:
            ocr_val = nums[0]
            status = "agree" if abs(nums[0] - idx) < 1e-9 else "disagree"
    out.append({**r, "ocr_index": ocr_val, "status": status,
                "predikat_consistent": category(idx) == r["predikat"]})

# numbering continuity per (lampiran, province table)
gaps = []
seen = {}
for r in rows:
    k = (r["lampiran"], r["province_heading"])
    seen.setdefault(k, []).append(int(r["no"]))
for k, nos in seen.items():
    if nos != list(range(nos[0], nos[0] + len(nos))) or nos[0] != 1:
        gaps.append((k, nos))

with open(HERE / "reconcile_2022.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)

from collections import Counter
print("rows:", len(out), Counter(o["status"] for o in out))
print("by lampiran:", Counter((o["lampiran"], o["status"]) for o in out))
print("numbering gaps:", gaps or "none")
print("predikat inconsistent in transcription:")
for o in out:
    if not o["predikat_consistent"]:
        print("  p", o["page"], o["name"], o["index"], o["predikat"])
print("disagreements:")
for o in out:
    if o["status"] == "disagree":
        print(f"  p{o['page']:>2} {o['name']:45s} visual {o['index']}  ocr {o['ocr_index']}")
