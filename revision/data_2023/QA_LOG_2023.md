# SPBE 2023 regional scores: provenance and QA log

**Decree:** Keputusan Menteri PANRB Nomor 13 Tahun 2024 tentang Hasil Evaluasi Sistem Pemerintahan Berbasis Elektronik pada Instansi Pusat dan Pemerintah Daerah Tahun 2023. The decree is cited in KemenPAN-RB's release of 17 January 2024, which reports 621 agencies and a national index of 2.79.

## Provenance: read before citing
- **No official copy is available online any more.** The menpan.go.id download pages return 404 after the site redesign, the site search finds nothing, and JDIH KemenPAN-RB does not list SPBE result decrees.
- **The file used here** (`../raw_2023/Kepmenpan 13 tahun 2024.pdf`, 24 pages, SHA-256 `212772ed199113001029aec5fcab04fca538405179b73eadbbed67c2d6825f11`) was downloaded by the author on 1 December 2026 from a Google Drive copy linked by komunitasbelajar.id. **Every page carries a third-party URL stamp** (ainamulyana.xyz). It is therefore a re-distributed copy, not the ministry's original file.
- **It is a digital PDF, not a scan.** The tables have a native text layer, so there is no OCR step and no OCR error risk.

## Validation against the official source
- **Official values:** Satu Data Aparatur Negara (KemenPAN-RB), `../data_satudata/spbe_satudata_clean.csv`.
- **Agreement after rounding to two decimals:** 287 of 289 overlapping rows.
- **The two differences are province rows outside the sample:** Provinsi Papua Selatan (decree 1.00, Satu Data 1.973) and Provinsi Papua Pegunungan (decree 1.25, Satu Data 1.00). They look like a mix-up between the two new provinces on one side. Not resolved.
- **235 rows are not in Satu Data**, whose 2023 coverage is partial. For these rows, this copy is the only source.

## Internal checks
- **Size:** 524 rows (394 regencies, 93 cities, 37 provinces) in 37 province tables.
- **Row numbering** is continuous in every table.
- **Every index matches its printed predikat** under PermenPANRB 59/2020 thresholds.
- **Parser fix:** one heading ("Kepulauan Bangka Belitung") wraps onto two lines; the parser handles it.

## Coverage of the paper's sample
- **2023 score present:** 366 of the 370 regencies and cities, including all 113 in Java.
- **All four waves (2021, 2022, 2023, 2024):** 335.

## Recommendation
For publication, obtain the official file (PDF or Excel) from the Asdep responsible for SPBE evaluation at KemenPAN-RB and re-run `extract_2023.py` on it. Until then, the data section should state that 2023 scores come from a re-distributed copy, validated against the official Satu Data values where they overlap.

## Files
| File | What it is |
|---|---|
| `extract_2023.py` | Parser and checks. Needs pypdfium2. |
| `spbe_2023_clean.csv` | **Use this.** Includes `satudata_2023` for overlapping rows. |
