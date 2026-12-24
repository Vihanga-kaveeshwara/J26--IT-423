# M1 v1.4.0 diagnostic experiment v2 – DESIGN (written and frozen BEFORE any v2 run)

Question: does genuine FX / ONI information improve forecasts once the availability/missingness artefact of experiment v1 is removed?

## Data
- FX: Federal Reserve G.5 (FRED `EXSLUS` file, verified exactly against federalreserve.gov, see `dataset_candidates/m1_v1_4_0_g5_source_verification_v1/SOURCE_VERIFICATION.md`), whole history 2000-01→2026-11, single source, **no splice with project FX**. Features: `fx_logchg_3m = ln(FX[t-1]/FX[t-4])`, `fx_logchg_12m = ln(FX[t-1]/FX[t-13])`.
- ONI: NOAA CPC `oni.ascii.txt`, lag 2: `oni_latest = ONI[t-2]`, `oni_chg_3m = ONI[t-2]-ONI[t-5]`.
- Target/ETS/seasonal-mean/XGBoost hyper-parameters, ensemble and scoring set: identical to v1 experiment (103 origins, targets 2016-02..2024-12, origin ≥2015-02, direct h=12; no future target or driver value used: every driver value at origin t is dated ≤ t-1 (FX) / ≤ t-2 (ONI)).

## Training-row rule (removes missingness)
All arms (including the control) are trained only on rows with origin ≥ 2001-02 (first origin where every driver feature exists). Hence no driver column has a missing value in any training/scoring row and **no missingness indicator exists for driver columns**. Dropped rows (origins 2000-01..2001-01, ≈13 of 169–273) are counted and reported. The re-fit control `A_restricted` uses the same rows; the stored frozen v1.3.0 predictions (all rows) are reported as the frozen control and compared too.

## Arms
1. `FROZEN` v1.3.0 stored predictions (not re-run).  2. `A_restricted` target-history only, restricted rows.
3. `FX` (G.5 3m+12m).  4. `ONI`.  5. `FX_ONI`.
6. Time/availability controls (no driver information): `T_trend` (months since 2000-01 at origin, one column) and `T_step` (0/1 indicator origin ≥ 2015-02, the availability step of experiment v1).
7. Placebos – pre-specified circular temporal shifts of the raw driver series over its own span (temporal structure, autocorrelation and magnitude preserved; one seam), then features computed as for the real series:
   - FX placebos, shifts in months: −150, −110, −70, −30, +30, +70, +110, +150 (8)
   - ONI placebos: −100, −50, +50, +100 (4)
   - FX_ONI placebos: pairs (FX shift, ONI shift) = (−110,−50), (−30,+50), (+70,−100), (+150,+100) (4)
   Shifts are fixed here, not chosen from results; **all** are reported. (A shifted series may contain information dated after the origin; that is intentional: it carries no real-time link to the target and is a pure noise-with-structure benchmark.)

## Evaluation
MAE, RMSE, MAPE, bias, WAPE overall and by phase; paired per-origin differences vs A_restricted, vs FROZEN, vs T_trend / T_step, and vs the placebo distribution; 12-month moving-block bootstrap (10,000, seed 20261224) 95% CIs; Diebold–Mariano (HAC lag 11, HLN); ESS; wins/losses; interval coverage (existing causal method). Placebo benchmark: real-driver ΔMAE rank among placebos and empirical one-sided p = (1 + #placebos with ΔMAE ≤ real) / (1 + #placebos).

## Decision rule (fixed in advance)
Drivers are called *defensibly valuable* only if the real arm (i) beats A_restricted with a block-bootstrap 95% CI entirely < 0 in ensemble MAE, AND (ii) beats `T_trend`/`T_step` with CI < 0 or at least not worse and (iii) lies below all but at most 1 of its placebos in the same family (empirical p ≤ 0.2), AND (iv) non-inferiority to frozen v1.3.0 holds. Anything else = "improvement not demonstrated". 
