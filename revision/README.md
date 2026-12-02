# Revision (December 2026): four SPBE rounds, 2021–2024

This folder holds everything behind the revised working paper *Catching Up, but Not Across the Java Line: When and Where the Java Gap Widened in Indonesia's Digital Government Index, 2021–2024*. It adds the 2022 and 2023 rounds to the original 2021–2024 data in `../data/`.

## Reproduce

```
pip install -r ../requirements.txt
bash revision/run_all.sh
```

The script runs in about six minutes. It regenerates every `results_*.txt` file, the clean 2022 file and Figure 4. The bootstrap and randomisation results use fixed seeds, so `git status` should show no changes afterwards.

## What is here

| Path | Contents |
|---|---|
| `data_2022/` | SPBE 2022 scores (KepmenPANRB 108/2023). The decree is a scan whose OCR text misreads digits, so every row was transcribed from the page images (`transcribed_2022.csv`) and cross-checked against the OCR text (`eval2022_ocr.txt`, `reconcile_2022.py`). Result: `spbe_2022_clean.csv`. Method and findings: `QA_LOG_2022.md`. |
| `data_2023/` | SPBE 2023 scores (KepmenPANRB 13/2024), parsed from a digital copy with `extract_2023.py` (needs `pypdfium2` and the PDF, which is not included). No official copy of this decree is available online; the copy used is a re-distributed one. See `QA_LOG_2023.md`. |
| `data_satudata/` | Official unrounded scores from Satu Data Aparatur Negara (KemenPAN-RB), used to validate every round where the two overlap. It agrees with all 476 overlapping 2022 values and 287 of 289 overlapping 2023 values; 235 of the 2023 rows have no open-data counterpart. |
| `analysis_rev1.py` | Change models with and without the 2021 score (Table 6). |
| `analysis_rev2.py` | Inference for the Java coefficient with five Java provinces: wild cluster bootstrap, randomisation inference, leave-one-province-out (Table A1). |
| `analysis_rev3.py` | Three rounds (2021, 2022, 2024). |
| `analysis_rev4.py` | Four rounds: Java coefficient step by step, with an IV correction for measurement error. Earlier samples; Table 3 now comes from `analysis_rev8_tables.py`. |
| `analysis_rev5_checks.py` | Referee checks: randomisation inference by step, East Java split, capacity placebos (earlier samples; Table 4 now comes from `analysis_rev8_tables.py`), and Models C and A2 with clustered errors. |
| `analysis_rev6_todos.py` | Tables 1–2, Model A2 with "could not be assessed" as missing, Model B with the 2021 scores of 1.00, the imputation in Limitation 7, and p-values for Table 5. |
| `analysis_rev7_critique_checks.py` | Checks behind the critique of revision 7: each province's own effect in every step, East Java over 2021–2023 (skipping the 2022 monitoring round), and confidence intervals for the capacity placebos. |
| `analysis_rev8_tables.py` | Tables 3 and 4: every row of a step on the same sample, with randomisation inference, IV, leave-one-Java-province-out, the East Java split, East Java's rank among provinces, placebo confidence intervals and the 2021–2023 column. Also East Java's provincial score in 2022 and 2023. |
| `analysis_rev10_checks.py` | Section 4.4: fiscal capacity (2021 own-source revenue per capita, central-transfer dependence), the 2023 steps on open-data-confirmed scores only, and Moran's I of residuals (5 nearest neighbours, within- and across-province). |
| `data_djpk/` | 2021 realised revenue by regional government from the DJPK SIKD portal (see its README; 26 Papua and Papua Barat regencies have no 2021 data there). |
| `data_spatial/` | Regency and city boundaries from geoBoundaries (BPS-based, CC BY 3.0 IGO), used for centroids only. |
| `make_fig5.py` | Figure 4 (`../figures/fig5_waves.png`; the file name predates the renumbering). |

## Not included

- The decree PDFs. They are public documents: KepmenPANRB 1503/2021, 108/2023, 13/2024 and 663/2024.
- The paper itself.
