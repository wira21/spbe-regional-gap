# SPBE scores from Satu Data Aparatur Negara (KemenPAN-RB)

**Source:** https://satudata.menpan.go.id/datasets/spbe. Official dataset of the Deputi Bidang Transformasi Digital Pemerintah, KemenPAN-RB. Updated February 2026. Downloaded 1 December 2026.

| File | What it is |
|---|---|
| `spbe_YYYY_satudata.csv` | The portal's own CSV export for each year 2018–2025. It contains **name, predikat and year only**, with no index value and no code. |
| `fetch_satudata.py` → `spbe_satudata_values.csv` | Index values (`spbe_nilai`) and stable agency codes (`kode`), read from the same page data the website loads, because the CSV omits them. |
| `crosscheck.py` → `spbe_satudata_clean.csv` | One row per year × agency code. The most precise value is kept; the portal lists many rows twice, once rounded and once unrounded. |

## Coverage of regencies and cities (unique)
| Year | Rows in portal | Paper sample (373) covered |
|---|---|---|
| 2021 | 391 kab/kota | complete |
| 2022 | 452 kab/kota | complete |
| 2023 | partial | 212 of 373 (Java 84 of 113) |
| 2024 | partial | 165 of 373 |
| 2025 | partial (261 agencies in total) | 163 of 373 (Java 44 of 113) |

## Validation
After rounding to two decimals, the portal values agree with:
- the visual transcription of the 2022 decree (`../data_2022`): **476 of 476**;
- the 2021 decree values used in the paper: 408 of 411 (the other three differ only in rounding a half, e.g. 3.225 → 3.22);
- the 2024 decree values used in the paper: 165 of 165.

## Selection into the 2023 subset
Within the paper's sample, regions that have a 2023 value scored higher in 2021 than those that do not:
- Java: 2.73 vs 2.51.
- Outside Java: 2.07 vs 1.93.

Results using 2023 come from a non-random subsample and must be reported as such. The full 2023 decree (KepmenPANRB 13/2024) is still needed for complete coverage.
