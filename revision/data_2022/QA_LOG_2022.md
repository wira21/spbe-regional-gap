# SPBE 2022 regional scores: transcription and QA log

**Source:** Keputusan Menteri PANRB Nomor 108 Tahun 2023 tentang Hasil Pemantauan dan Evaluasi SPBE pada Instansi Pusat dan Pemerintah Daerah Tahun 2022, signed 31 January 2023. Local file: `spbe-research-data/raw/KEPMEN 108 TH 2023.pdf` (25 pages, scanned with an OCR text layer).

**Output:** `spbe_2022_clean.csv`, 483 rows (31 provinces, 365 regencies, 87 cities).

## Structure of the decree
- **Lampiran I, "Hasil Pemantauan"** (pp. 7–19, printed pp. 4–16): 384 regional governments that were *monitored* in 2022.
- **Lampiran II, "Hasil Evaluasi"** (pp. 20–25, printed pp. 17–22): 99 regencies and cities that were *evaluated*. None of them has a 2021 score, so they appear to be regions evaluated in full for the first time in 2022.
- All 2022 scores for regions in the paper's 2021–2024 sample come from Lampiran I. Within the sample, the 2022 procedure is therefore uniform.

## Method
1. **Visual transcription.** Every row was read from page images rendered at about 160 dpi (`transcribed_2022.csv`).
2. **Independent second reading from the PDF's OCR text layer** (`reconcile_2022.py`):
   - 380 rows agree exactly.
   - 23 rows disagree. All of them are OCR errors: 7 read as 1, 6 read as 0, digits truncated, and one impossible value ("8,6"). In 17 of these, the printed predikat contradicts the OCR value and matches the visual value.
   - 80 rows have no usable OCR number.
3. **Zoomed re-reading at 4x** of all 86 rows not settled by steps 1–2: the 80 without OCR, 6 disagreements not settled by predikat, and 1 predikat inconsistency. All 86 confirmed the first reading, with **0 corrections**.
4. **Row numbering** is continuous in every table, so no row was skipped.

The `verification` column in `spbe_2022_clean.csv` records which route confirmed each row:
- `double_entry_agree`: 380 rows
- `ocr_wrong_predikat_confirms_visual`: 17 rows
- `zoom_reverified`: 86 rows

**Limit:** the second reading in step 3 was done by the same reader as step 1. Steps 1 and 2 are fully independent of each other.

## Findings that matter for the paper
- **The existing parsed file (`work/spbe_long_raw.csv`) is unreliable for 2022 and should not be used.** OCR misreads reach up to one point. For example, Kota Banda Aceh is 3.15 on the page and 2.19 in the OCR; Pemerintah Aceh is 2.76 and 2.16.
- **Document inconsistency:** Pemerintah Provinsi Sulawesi Tenggara is printed as 1,74 "Cukup", although 1.74 falls in "Kurang" under PermenPANRB 59/2020. It was kept as printed and flagged in the `note` column. It is a province row, so it is outside the sample.
- **Nine regions with a 2021 score of exactly 1.00 were monitored in 2022 with real scores** (Subulussalam, Sibolga, Merangin, Tanggamus, Baubau, Dompu, Flores Timur, Rote Ndao, Sumba Tengah). This supports treating 1.00 in 2021 as "not properly assessed".
- **Coverage of the paper's sample (373 regencies and cities scored in 2021 and 2024, with 2021 > 1.00):**
  - Java: 98 of 113 have a 2022 score.
  - Outside Java: 243 of 260.
- **The missing Java regions are not random.** The 15 Java regions without a 2022 score had a mean 2021 score of 3.02, against 2.62 for the 98 with one. They include Bantul, Banyuwangi, Kota Yogyakarta, Klaten and Kulon Progo. Outside Java, the two groups are similar (2.05 vs 1.99). Panel results using 2022 should therefore be checked on the balanced subsample, and the selection reported.
- **Three 2022 regions are absent from the 2021–2024 panel file** (Kab. Labuhanbatu, Kab. Nagekeo, Kab. Manokwari Selatan). Check whether they are missing from the 2021/2024 parses.

## Files
| File | What it is |
|---|---|
| `transcribed_2022.csv` | Raw visual transcription (page, lampiran, province heading, no, name, index, predikat) |
| `reconcile_2022.py` / `reconcile_2022.csv` | OCR cross-check and per-row status |
| `finalize_2022.py` | Builds the clean file and the coverage check |
| `spbe_2022_clean.csv` | **Use this.** Verified 2022 scores with verification route and notes |
| `coverage_2022.csv` | Paper sample (373) with its 2022 score where available |
