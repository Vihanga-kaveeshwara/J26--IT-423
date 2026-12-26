# Validation methodology review of the 54-row / 22-month experiment

The original methodology is **not changed**; this reviews it. Numbers: `csv/loss_differential_inference.csv`, `csv/naive_baseline_error_by_year.csv`, `csv/d03_results.json`, `scripts/d03_structural_validation.py`.

## 1. Verdict by item
| Question | Judgement | Basis |
|---|---|---|
| No leakage? | **Defensible** | Corruption tests, buyer-release poison tests, scaler checks all passed (`../LEAKAGE_VALIDATION_REPORT.md`). Chronological expanding window, no shuffling/tuning. |
| 3-month target publication lag | **Defensible, conservative, thinly evidenced** | Evidence: 26 Tea Board PDF folder dates (2021-08…2023-10): 21/26 (81 %) ≤2 months, 23/26 (88 %) ≤3, 24/26 ≤4, max 6. These are upload dates of PDFs, not table-publication dates, and say nothing about 2024–26. A 6-month fixed-lag sensitivity was run (and labelled). The cost of conservatism is information: with lag 2 the model would see y(t−14) rather than y(t−15) (anomaly ACF at 15 ≈ −0.04, so the loss is small). |
| Feature availability (FX 1, ONI 2, rain 1, price 1; buyer as-of rule) | **Plausible, partly unverified** | Documented in `FEATURE_AVAILABILITY_REPORT.md`; poison tests prove the *code* respects them, not that the publication dates are right. Vintage issues remain: ONI and CHIRPS can be revised after first release; Comtrade values are latest revisions (all 54 buyer rows flagged revised). |
| Test period representative? | **No (limited)** | See §2. |
| 20–39 training rows for 16–18 features | **Insufficient for the driver models** | n/p 1.1–2.4; effective df 7–10; VIF up to 458 at n=20 (`MODEL_DIAGNOSIS.md`). Adequate only for the ~6-parameter target-history model. |
| Four chronological folds | **Too few to support fold-level inference; fine as descriptive grouping** | Sizes 6/6/6/4 months; folds are consecutive slices of one dependent series; per-fold MAE changes F4→F5 were −18 %, −39 %, +11 %, +32 %. |
| Autocorrelation and the significance tests | **Previous p-values are optimistic** | See §3. |

## 2. Is the 22-month test window representative?
* Seasonal-naive MAE by year (`csv/naive_baseline_error_by_year.csv`): 2016 3.48 · 2017 2.59 · 2018 2.29 · 2019 1.15 · 2020 2.26 · 2021 1.29 · 2022 2.58 · 2023 3.36 · 2024 2.31 · **2025 1.26 · 2026 (Jan–Oct) 1.33**. The 2016–2024 median is 2.31 (range 1.15–3.48): 2025–26 are among the *easiest* years for the seasonal baseline.
* The window sits entirely inside the stable post-2022 level (annual means 19.2–19.8). It contains **no level change** and no genuine regime transition; it cannot assess how models handle one. Each calendar month appears twice (Nov, Dec once); seasonal conclusions rest on 1–2 observations.
* The comparison is therefore informative about "a stable low-level regime", not about robustness.

## 3. Autocorrelation and significance
Loss differentials (`csv/loss_differential_inference.csv`; 22 months):
| Comparison (abs-error loss) | mean diff (Mn kg) | ACF1 | Bartlett n_eff | naive t p | DM–HAC (Bartlett lag 2 / lag 5) p | block-bootstrap 95 % CI (blocks 3 / 6) |
|---|---:|---:|---:|---:|---|---|
| F4 − F5 (+ = buyer demand helps) | +0.376 | 0.61 | **5.4** | 0.018 | 0.087 / 0.146 | [−0.00, 0.79] / [−0.02, 0.90] |
| F5 − target-history (+ = target-history better) | +0.866 | 0.10 | 18.0 | 0.008 | 0.015 / 0.012 | [0.26, 1.50] / [0.27, 1.52] |
| F4 − target-history | +1.242 | 0.30 | 11.9 | 0.001 | 0.006 / 0.019 | [0.50, 2.01] / [0.39, 2.20] |
| F5 − seasonal naive (+ = naive better) | +0.647 | 0.45 | 8.2 | 0.034 | 0.096 / 0.147 | [−0.13, 1.24] / [−0.17, 1.37] |
| XGB4 − XGB5 | −0.172 | −0.08 | 22 | 0.17 | 0.11 / 0.13 | [−0.27, 0.05] / [−0.22, 0.08] |
Squared-error loss: F4−F5 mean +2.32, DM–HAC p = 0.029 (lag 2) / 0.054 (lag 5), bootstrap CI [0.44, 4.13] / [0.36, 4.58] — the buyer-demand improvement is more visible in squared error because it is driven by the largest 2025 errors.
* The F4−F5 differential is strongly autocorrelated (ACF1 0.61, ACF2 0.47): the 22 months carry about **5 effective observations** for that comparison. The earlier unadjusted Wilcoxon p=0.023 / naive t-test overstate the evidence; HAC and block bootstrap give p≈0.09–0.15 (absolute loss) and a CI touching zero.
* Minimum detectable difference at this n_eff (≈2.8·SD/√n_eff) is ≈0.83 Mn kg — more than twice the observed +0.38. The experiment **could not have detected** a gain of this size reliably.
* By contrast, "driver models worse than target-history" is robust to every inference variant (p≤0.02, CI excludes 0), and "5-driver worse than seasonal naive" is *not* established (p 0.10–0.15, CI includes 0).
* Technical caveat: for h=12 direct forecasts the textbook HAC lag is h−1=11, impossible with n=22; lags 2 and 5 are the largest sensible choices and still under-correct if dependence is longer.
* Forecast errors are autocorrelated for the driver models (ACF1 0.49 / 0.32, lag-3 0.49 / 0.20) and not for the naive and target-history models (0.07 / 0.04): systematic bias (level offset), not noise.

## 4. Other design observations
1. **Row selection:** requiring Buyer Demand shrinks the sample to 54 rows and removes 2014–2021 for *all* compared models, including the four-driver and target-history models, which could use 118–139 rows. The matched-sample design is fair for the buyer-demand question but handicaps the baselines relative to production-style training.
2. **Single protocol:** one pre-specified α and feature set was used, which prevents selection leakage but leaves the fixed-α sensitivity unresolved (F4→F5 −2 % at α=1, −12 % at α=30, −16 % at α=10).
3. **Derived targets:** three months (2025-03…05) use derived values; excluding the 8 test months they affect did not change conclusions.
4. **Horizon:** only h=12; the lag analysis suggests the driver signal may sit at shorter horizons.
5. **Comparability with v1.3.0:** the production backtest uses 152 origins from long history; this experiment is not comparable and says nothing about v1.3.0.

## 5. What a better validation would look like (to design, not run)
* Report error by year and regime; add a naive-relative metric (MASE/skill vs seasonal naive).
* Use all admissible test origins for the models that allow it (long history) and keep a matched-sample comparison for the buyer-demand question only.
* Block-bootstrap / HAC inference by default; state n_eff beside every p-value.
* Prospective accumulation: each new month adds one test point; Buyer Demand data with release timestamps should be snapshotted going forward.
