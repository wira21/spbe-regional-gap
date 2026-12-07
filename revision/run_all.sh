#!/usr/bin/env bash
# Reproduce every revision result from a clean copy of this repository.
# Usage (from the repository root):  bash revision/run_all.sh
# Needs Python 3 with pandas, numpy, matplotlib (see requirements.txt). Takes about twelve minutes.
set -euo pipefail
cd "$(dirname "$0")"
PANEL=../data/spbe_regions_2021_2024.csv
PY=${PYTHON:-python3}

echo "== 2022 scores: cross-check the visual transcription against the OCR text, build the clean file"
(cd data_2022 && "$PY" reconcile_2022.py eval2022_ocr.txt && "$PY" finalize_2022.py ../$PANEL)

echo "== Satu Data cross-check (uses the downloaded values; fetch_satudata.py re-downloads them)"
(cd data_satudata && "$PY" crosscheck.py ../$PANEL ../data_2022/spbe_2022_clean.csv)

echo "== Analyses"
"$PY" analysis_rev1.py "$PANEL"
"$PY" analysis_rev2.py "$PANEL"
"$PY" analysis_rev3.py "$PANEL" data_2022/spbe_2022_clean.csv
"$PY" analysis_rev4.py "$PANEL" data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
"$PY" analysis_rev5_checks.py "$PANEL" data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
"$PY" analysis_rev6_todos.py "$PANEL"
"$PY" analysis_rev7_critique_checks.py "$PANEL" data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
"$PY" analysis_rev8_tables.py "$PANEL" data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv
(cd data_djpk && "$PY" build_djpk.py)
"$PY" analysis_rev10_checks.py "$PANEL" data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv data_djpk/djpk_2021.csv data_spatial/IDN_ADM2_simplified.geojson
"$PY" make_fig5.py "$PANEL" data_2022/spbe_2022_clean.csv data_2023/spbe_2023_clean.csv ../figures/fig5_waves.png

echo "== Revision 11: p-values and confidence intervals, measurement error, East Java selection, H4 test, capacity, 2025"
S22=data_2022/spbe_2022_clean.csv
S23=data_2023/spbe_2023_clean.csv
"$PY" analysis_rev11.py "$PANEL" "$S22" "$S23"
"$PY" analysis_rev11b.py "$PANEL" "$S22" "$S23"
"$PY" analysis_rev11c.py "$PANEL" "$S22" "$S23"
"$PY" analysis_rev11d.py "$PANEL" "$S22" "$S23"
"$PY" analysis_rev11e.py "$PANEL" "$S22" "$S23" data_djpk/djpk_2021.csv
"$PY" analysis_rev11f.py "$PANEL" "$S22" "$S23" data_satudata/spbe_satudata_clean.csv
"$PY" analysis_rev11g.py "$PANEL" "$S22" "$S23" data_djpk/djpk_2021.csv
"$PY" make_fig_map.py "$PANEL" "$S22" "$S23" data_spatial/IDN_ADM2_simplified.geojson ../figures/fig_map_2223.png

echo "== Done. Compare the regenerated results_*.txt and CSV files with the committed versions: git status"
