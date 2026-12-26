# Improvement proposals (hypotheses to test — none validated)

No improvement is claimed. Every proposal needs a pre-registered, leakage-checked experiment with the same chronological protocol (training rows only with month ≤ t−15; all fitting, scaling, selection and tuning inside the training window; the 2025-01…2026-10 window not used for any choice). Baselines to beat in every experiment: seasonal naive and the **target-history Ridge** (not only the four-driver model).

Priority order reflects how directly the existing evidence points at each proposal.

## P1 — Separate "sample size" from "driver signal" (highest priority)
* **Why it might help / what it answers:** the driver models were fitted on 20–39 rows although 118–139 admissible rows exist for target-history and four-driver features.
* **Evidence:** n/p 1.1–2.4; effective df 7–10; VIF up to 458 at n=20 but ≤2.2 on the 154-row history.
* **Risks:** 2014–2019 data come from a different level/driver regime; buyer demand cannot be extended back; improved four-driver scores would not transfer to the five-driver question.
* **Test:** same 22 test months and folds; compare (a) target-history, four-driver and naive trained on expanding long history, (b) the same models restricted to the 54 rows (control, already done). Report difference by year.

## P2 — Reduce the feature set (pre-specified menu, not feature hunting)
* **Why:** rank 14/16 and 16/18; two dead columns (`y_roll3_mean` is an exact linear combination, `y_seas_n_terms` constant); rain pair r=0.61.
* **Evidence:** no driver feature has |r| > 0.14 with the 154-row anomaly; none explains target-history residuals.
* **Risks:** garden of forking paths — selecting a "good" subset on the test window is leakage by another name; excluding drivers for being weak may remove real effects.
* **Test:** fix 4–6 configurations in advance (target-history; + one driver at a time; + price-change only), run all, report all, use a multiplicity allowance. If selection is wanted, do it inside the training window with an inner chronological split.

## P3 — Model the deviation from a strong baseline, with strong shrinkage
* **Why:** drivers carry little level information; modelling `y − baseline` (seasonal-mean or target-history forecast) removes the training-mean offset that caused 75 % of the 2025 bias.
* **Evidence:** level offset +1.35; target-history residuals uncorrelated with drivers (so the expected gain is small).
* **Risks:** leakage if baseline residuals are computed in-sample or with information from after the origin; the baseline's own errors are autocorrelated.
* **Test:** residuals only from origins whose targets were published before the current origin (rolling inner forecasts), heavy penalty (or group-lasso per driver), compare to baseline-only.

## P4 — Explicit level/regime handling
* **Why:** exports fell ~4 Mn kg in 2022 and have been flat since; the training mean lags the level.
* **Evidence:** sup-F 143 with block-bootstrap p≤0.003; annual means; level offset decays as window absorbs 2022–24.
* **Risks:** dropping or down-weighting 2021 "because it hurts" is unacceptable post hoc; short windows raise variance; a level term can absorb real driver effects.
* **Test:** pre-specify options (last-12-month level feature `y_roll12` from published months; fixed windows of 24/36 rows; exponential weights; local-level model), evaluate all on the same folds, select by inner time-series CV only, then one outer evaluation. Compare error in the first 12 months after a window change vs later.

## P5 — Lag structure and driver horizon
* **Why:** associations appear at short lags (price 1, ONI-change 6, FX 8) but vanish at 13–14.
* **Evidence:** cross-correlation table; price year-on-year-change r=+0.32 (p≈.001) at the h=12 lag.
* **Risks:** data-mined lags (10 % of 250 cells significant vs 5 % expected, uncorrected); drivers must be forecast 12 months ahead, adding error.
* **Test:** (a) pre-register slow components (6/12-month means, year-on-year changes of price and FX, seasonal rainfall anomaly); (b) shorter horizons (h=1–6) where driver signal appears; (c) two-stage driver forecasting only if the drivers' own forecasts beat persistence. All lags chosen inside the training window.

## P6 — Regularisation and scaling appropriate to n≈20–40
* **Why:** α=10 gives 7–10 effective parameters; the buyer effect swings from −2 % to −16 % with α; a 20-row scaler turns ONI +1.3 into z≈3.
* **Risks:** inner CV on 20 rows is unstable; clipping z hides real regime shifts; shrinking drivers harder may just reproduce the target-history model.
* **Test:** nested chronological CV over a pre-specified α grid (inside each training window), robust (median/MAD) or long-history fixed scaling, optional |z| cap ±3 estimated on training data; compare with fixed-α baseline.

## P7 — Simpler interpretable benchmarks
* **Why:** target-history Ridge (1.07) beat seasonal naive (1.29) and every driver model; simple structures may suffice and are explainable.
* **Candidates:** seasonal naive with level adjustment, ETS/Theta/SARIMA-type models, seasonal-mean × recent ratio, target-history Ridge with fewer lags.
* **Risks:** results are specific to this calm window (naive MAE 2025–26 ≈1.3 vs 2.3 median history).
* **Test:** identical folds, error by year, skill vs seasonal naive.

## P8 — Better temporal validation
* More origins (all admissible months for long-history models), error by year/regime, MASE vs seasonal naive, HAC/block-bootstrap inference with n_eff stated, fold-free reporting (22 months are one dependent block), a locked final holdout that no choice touches, prospective evaluation as 2026-11 onward data arrive.

## P9 — Improve Buyer Demand coverage and vintage control
* **Why:** B1 covers ≈9 % of exports; Iraq/Iran absent; same-month 12-month-change correlation with total exports ≈0; Türkiye reports 30–55 % of Sri Lanka's own figures.
* **Directions:** locate monthly Iraq/Iran import data or destination-level export records (national customs, Trade Map/ITC, Tea Board export-by-destination — availability and release dates *not yet verified*); extend baskets; store dated Comtrade snapshots from now on to obtain true first-release vintages; consider an importer-side total-tea-import index alongside the direct-from-Sri-Lanka series.
* **Risks:** definitional drift, longer lags, revised vs first-release mismatch, small samples again.
* **Test:** rebuild features with release timestamps, rerun the same poison/leakage tests, evaluate against the target-history Ridge at the matched sample size.

## What not to do
Do not drop 2021–22 or the 2020–21 low months to improve metrics; do not pick α, lags or subsets on the 2025–26 window; do not read the single-window F4→F5 gain as validated; do not change v1.3.0 on this evidence.
