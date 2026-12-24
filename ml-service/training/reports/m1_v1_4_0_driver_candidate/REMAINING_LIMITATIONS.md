# Remaining limitations (v1.4.0 candidate)

1. **Synthetic target.** The monthly target (and categories, rainfall, auction, ONI/FX 2000–2013 columns) is synthetic; only annual totals 2014–2024 and FX 2014–2024 are real. All metrics are pipeline results, not market evidence. Rebuilding on the verified real monthly Tea Board series (user's real CSV = Tea Board 132/132) needs a user decision.
2. **No demonstrated benefit.** FX, ONI and FX+ONI do not beat the control, the time-step control, their placebos or v1.3.0 (see BACKTEST_COMPARISON.md). The candidate passes only the non-inferiority gate. Effective sample size ≈ 75–150; small true effects are undetectable ("not demonstrated", not "absent").
3. **Three of five proposed drivers are excluded:** rainfall and auction (project columns synthetic/unharmonised; no validated independent series), buyer-country demand (no valid source; CT_kg_* are Sri Lankan exports and would be a target proxy). Safest alternative: keep them out until an independent source is validated; NASA POWER rainfall is staged as a future experimental arm.
4. **Vintage:** drivers are stored as current vintages (ONI is revised up to 2 months after release; lag 2 mitigates). Real-time first-release data were not archived.
5. **Driver history freeze:** the bundle holds driver values to 2026-11 (FX) / latest ONI retrieved 2026-12-24; refreshing needs a new versioned artifact. Target months > data end + 12 remain unforecastable.
6. **Missing driver at serving** → training median (flagged). A future stricter mode (reject instead of default) could be added if M3 prefers.
7. **Prediction store** is in-memory (restart loses explain-ability), unchanged from v1.3.0; what-if predictions are stored with their driver values.
8. **SHAP scope:** XGBoost component only; ensemble-level statements use the exact weight scaling, not ensemble SHAP.
9. **Express proxy** does not yet forward `model_version`/`driver_values`; FastAPI is the contract of record.
10. **Intervals** come from the candidate's own backtest errors (coverage ≈ 68% for the 80% interval overall, 61% test) – not recalibrated.
11. **Time/regime effect** (T_step control improves MAE by 0.04–0.07) is a property of the synthetic series; not exploited, not validated.
