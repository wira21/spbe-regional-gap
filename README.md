# Is Indonesia's Digital Government Gap Closing? SPBE Scores of Regencies and Cities, 2021–2024

A personal research project. I built a dataset of the official digital government (SPBE) scores of Indonesian regencies and cities for all four rounds from 2021 to 2024, matched it with public socio-economic data, and asked two questions: **did the regions that started behind catch up, and when did the gap between Java and the rest of Indonesia move?**

The SPBE index was replaced in 2026 by an evaluation of digital government performance (PermenPANRB 8/2026), so 2021–2024 is a completed record.

**[Open the interactive dashboard](https://wira21.github.io/spbe-regional-gap/)**: filter by province, island group and type, and hover any region for details. The dashboard shows the 2021 and 2024 rounds.

![Mean SPBE score by round, Java and outside Java](figures/fig5_waves.png)

## Key findings (revised December 2026)

1. **Almost everyone improved.** Among 373 regencies and cities scored in 2021 and 2024, 99% improved. The mean score rose from 2.20 to 3.23 (scale 1–5).
2. **Low starters caught up.** Regions that started low gained the most. Dispersion relative to the mean fell (coefficient of variation from 0.26 to 0.20), although absolute dispersion rose slightly (standard deviation from 0.57 to 0.65).
3. **The Java gap did not widen steadily.** Among the 335 regions scored in all four rounds, the gap between Java and the rest of Indonesia went from **0.62** (2021) to **0.45** (2022), **0.73** (2023) and **0.84** points (2024). It widened in the two rounds in which new guides on what counts as evidence took effect (Pedoman MenPANRB 6/2023 and 3/2024).
4. **The break came mostly from one province.**
   - East Java's regions went from 0.12 points behind comparable regions in 2021–2022 to **0.54 points ahead** in 2022–2023 (comparable = same previous score, human development, poverty, population, city status and provincial internet use).
   - Estimated province by province, East Java's jump in 2022–2023 (0.48 points) was more than three times that of any other province.
   - It does not depend on the 2022 monitoring round: over 2021–2023, East Java's regions gained 0.49 points more than comparable regions.
   - The other four Java provinces held a steady lead of about 0.13 points in every step, before and after the rule changes.
   - Between 2022 and 2023, 66% of East Java's regions gained at least 0.8 points, against 16% in the rest of Java and 15% outside Java.
5. **It was not a general advantage for strong administrations.** Cities, high-HDI regions and large regions outside Java did not pull ahead by anything near East Java's margin after the evidence rules changed, although smaller gains, like the other Java provinces', cannot be ruled out. Something specific to East Java changed in 2023, mainly at the regency and city level. Public records do not say what.
6. **How sure is this?**
   - The step-by-step Java estimates survive a measurement-error correction and a wild cluster bootstrap.
   - Randomisation inference over all sets of five provinces is weaker: two-sided p-values are 0.060 and 0.087 for the two steps (one-sided 0.02). Over 2021–2023 as a whole, p = 0.014.
   - The province decomposition was not planned in advance, so it is a lead to investigate, not a confirmed finding.

![Catch-up](figures/fig2_catch_up.png)

**Why it matters:** a national average, and even a Java-versus-the-rest average, can hide a shift driven by one province in one round. The evaluation that replaced SPBE should keep its evidence rules stable or publish what changed, and report regional and provincial results alongside the national index.

## Data

`data/spbe_regions_2021_2024.csv`: 523 regional governments (provinces, regencies, cities), one row each. All sources are public.

| Column | Meaning | Source |
|---|---|---|
| `spbe_2021`, `predikat_2021` | SPBE index and rating, 2021 evaluation | Keputusan Menteri PANRB No. 1503 Tahun 2021 |
| `spbe_2024`, `predikat_2024` | SPBE index and rating, 2024 evaluation | Keputusan Menteri PANRB No. 663 Tahun 2024 |
| `change_2021_2024` | `spbe_2024 - spbe_2021` | computed |
| `hdi_2021`, `hdi_2024` | Human Development Index (IPM) | BPS |
| `poverty_2021`, `poverty_2024` | Poverty rate (P0, %) | BPS |
| `poor_2021`, `pop_2021_thousand` | Number of poor people; population (thousands) | BPS |
| `internet_2021`, `internet_2024` | Share of population using the internet, **province level** | BPS |
| `innovation_2024` | Regional Innovation Index 2024 (0.00 = could not be assessed) | Keputusan Mendagri No. 400.10.11-4898 Tahun 2024 |

The 2022 and 2023 rounds are in [`revision/`](revision/):

| File | Contents | Source |
|---|---|---|
| `revision/data_2022/spbe_2022_clean.csv` | SPBE 2022, 483 regional governments | Keputusan Menteri PANRB No. 108 Tahun 2023. The decree is a scan, so it was transcribed from the page images and cross-checked against the OCR text. |
| `revision/data_2023/spbe_2023_clean.csv` | SPBE 2023, 524 regional governments | Keputusan Menteri PANRB No. 13 Tahun 2024. No official copy is online, so a re-distributed digital copy was used. |
| `revision/data_satudata/spbe_satudata_clean.csv` | Official unrounded scores, 2018–2025 (partial for 2023–2025) | Satu Data Aparatur Negara, KemenPAN-RB |

**Validation:** every round was checked against the ministry's open data where the two overlap. After rounding, the values agree with all 476 overlapping 2022 values, 287 of 289 overlapping 2023 values and all 165 overlapping 2024 values. The quality-assurance logs are in `revision/data_2022/QA_LOG_2022.md` and `revision/data_2023/QA_LOG_2023.md`.

## How to reproduce

```
pip install -r requirements.txt
python analysis.py              # original 2021–2024 results and figures 1–2
bash revision/run_all.sh        # all revision results and the four-round figure (about three minutes)
```

`run_all.sh` has been tested from a fresh copy of the repository. It regenerates every committed result without changes.

## Method

- **Sample:** regencies and cities scored in 2021 and 2024, with 2021 scores of exactly 1.00 dropped because they look like "not assessed". Nine of these ten regions were monitored in 2022 with ordinary scores, and including them does not change the results.
- **Main model:** regression of the 2021–2024 change on the 2021 score, HDI, poverty, log population, city dummy, Java dummy and internet use, with standard errors clustered by province (35 clusters).
- **Revision models:**
  - The same model step by step (2021–2022, 2022–2023, 2023–2024).
  - An instrumental-variable correction for measurement error in the previous score.
  - Wild cluster bootstrap and randomisation inference, because the Java dummy rests on only five provinces.
  - An East Java split, and placebo tests for high-capacity regions outside Java.

## Limitations

- **The evidence guide changed** in 2023 and 2024. The timing shows when and where the gap moved, not why.
- **The 2022 round was a monitoring round,** not a full evaluation. Fifteen Java regions, mostly strong performers, have no 2022 score.
- **102 regencies and cities have no 2021 score,** none of them in Java. They are poorer and smaller on average, so the sample leans towards stronger regions.
- **The 2023 values come from a re-distributed copy of the decree.** 235 rows could not be checked against an official source.
- **Internet use is only available at province level.**
- **These are associations, not causes.** The East Java finding is exploratory.

## Author

Wira Fattah Pasha, October 2026, revised December 2026. Views are my own. Feedback welcome via GitHub issues.
