# M1 v1.4.0 – Candidate feature specification v2 (FX + ONI only) — PROPOSAL, nothing trained

Supersedes `m1_v1_4_0_feature_specification_PROPOSAL.md` for scope (that file remains unchanged). Rainfall (NASA POWER), auction prices and buyer demand are **out of scope** for v1.4.0; POWER rainfall is a separate future experimental arm.

## 1. Data sources and provenance
| Driver | Source | Window | Role | Lag rule |
|---|---|---|---|---|
| FX LKR/USD – project real | `FX_origin == real_cbsl` (132 months) | 2014-01→2024-12 | **Primary training FX** | value for month m usable at origin t iff m ≤ t−1 |
| FX LKR/USD – Fed G.5 (`EXSLUS`, via FRED) | independent | 2000-01→2026 | **Separately labelled** historical FX 2000–2013 (and cross-check 2014+). Column `fx_source = fed_g5`; project values `fx_source = project_real_cbsl`. Never merged silently; any combined view must carry `fx_source`. | same |
| ONI | NOAA CPC `oni.ascii.txt` (ERSSTv6; hash + retrieval 2026-12-24 recorded in MANIFEST) | 2000→2026 | primary | centred month m usable iff m ≤ t−2 |
Synthetic project FX 2000–2013 is **not used**. Old project ONI column is **not used** (matches neither v5 nor v6).

### G.5 methodology (verified from Federal Reserve G.5 release descriptions via search; I did not fetch the primary page myself)
G.5 reports monthly **averages of daily noon buying rates** in New York (cable transfers, certified by FRBNY). So it is a monthly *average* — comparable in construction to a CBSL monthly average. Residual uncertainty: (a) noon NY rate vs CBSL's own daily rate definition; (b) in 2014–2024 the two agree (corr 0.99994, mean diff +0.13%, sd 0.35%, max 1.43%) but 2000–2013 cannot be cross-checked against the CBSL series; (c) Sri Lanka's regime (managed peg/float changes) could differ in 2000–2013 — features use log-changes, so level offsets matter little but regime breaks do; (d) FRED is a mirror, not the Fed's primary page.

## 2. Features (origin t; all computed only from values available at t)
- `fx_logchg_3m = ln(FX[t−1]/FX[t−4])`, `fx_logchg_12m = ln(FX[t−1]/FX[t−13])`
- `oni_latest = ONI[t−2]`, `oni_chg_3m = ONI[t−2] − ONI[t−5]`
Training with project-real FX needs FX from 2013-01 for the 12-month change; **if 2013 comes from G.5 the first usable origin mixes sources** — therefore Arm B/C primary evaluation uses origins ≥ 2015-02 (all FX inputs from `project_real_cbsl`), and a sensitivity run may use G.5 for earlier origins, reported separately.
Spec ids: `origin_features/3` (existing v1.3.0 features + 4 drivers) and `driver_spec/1`. v1.3.0 `origin_features/2` untouched.

## 3. Arms (ablation, same folds, same horizon h=12, origin T−12)
A: v1.3.0 features only (re-fit control). B: A + FX. C: A + ONI. D: A + FX + ONI. Ensemble = same equal-weight mean; drivers enter XGBoost only (seasonal mean and ETS unchanged).
Group-SHAP reports driver contribution to the XGBoost component and to the ensemble (weighted by 1/3).

## 4. Forecast-time driver values
Historical backtest: observed lagged values. Production: latest published values obeying lags. For a target > 12 months ahead no driver future is needed (direct forecast, origin T−12 ⇒ drivers known at origin). Scenario/what-if values would need fresh approval and are not part of v1.4.0.

## 5. Target policy (Option 1)
Training/backtest target: existing project series 2014–2024 untouched. Tea Board "Total Exports (Without RTD)" 2025-01→2026-10 is a **separate evaluation dataset** (19 usable months; Mar–May 2025 blank). Every report must state: *project and Tea Board monthly series are not equivalent (mean abs monthly gap ≈1.5 mn kg; annual totals equal; cause unresolved — see `target_mismatch_investigation.md`)*. Do not pool them.

## 6. Promotion gate (strengthened)
Candidate may be called valuable only if BOTH:
1. **Non-inferior** vs v1.3.0 under the existing gate (overall ensemble MAE ≤ +0.05, 2023–24 MAE ≤ +0.10, RMSE ≤ +0.10, coverage ≤5 pp lower), AND
2. **Measurable improvement**: paired comparison on identical forecast months — paired differences in absolute error, block bootstrap (12-month blocks) 95% CI for mean MAE difference must lie entirely below 0 (also report Diebold–Mariano with HAC variance as a secondary check, and per-fold wins). Improvement must also exceed the target-noise floor (≈1.5 mn kg monthly gap): report effect relative to it.
If either fails: keep v1.3.0 as production; v1.4.0 reported as a research result only. Promotion still requires explicit user approval.

## 7. Power limitation
FX-real window 2014–2024 gives ≈ 120 usable origins, ≈ 11 independent years; with block CI the test is low-powered. A null result will be reported as "improvement not demonstrated", not "drivers useless".
