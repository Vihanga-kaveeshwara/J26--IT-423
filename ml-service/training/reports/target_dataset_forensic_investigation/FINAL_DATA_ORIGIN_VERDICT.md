# Final data-origin verdict

**Verdict: C/D – a mixture, but the forecasting TARGET is synthetic.** Annual totals 2014–2024 and FX 2014–2024 are real; the monthly target, product categories and most other columns are synthetic. Confidence: **very high (VERIFIED by exact value matches)** for the target and categories.

## Answers
1. **Does the project dataset contain synthetic data?** VERIFIED yes.
2. **Which columns/ranges?** VERIFIED: all `TB_*` monthly columns (`TB_Total_Exports`, `TB_Total_Exports_model_mn_kg`, Bulk, Packets, Bags, Instant, Green, Value) for 2000-01…2024-12; `FX_USD_LKR` 2000-01…2013-12 (`FX_origin=synthetic`); ONI/RAIN columns (identical to synthetic file). INFERRED (README + identical combined file; not individually compared): AUC, CT, COMP, CPI columns.
3. **Are 2012/2013 hard-coded synthetic anchors?** VERIFIED: generator `approx_mkg` has 2012: 318, 2013: 317; project cleaned annual sums 317,999,999 and 317,000,000; real Tea Board 2012/2013 were 306.2 / 311.1 mn kg.
4. **Do the 3 missing months match?** VERIFIED yes: 2003-12, 2017-01, 2022-11 blank in all TB columns in synthetic file, project raw and cleaned (identical missingness in 300/300 months). Real Tea Board data exist for 2017-01 and 2022-11.
5. **2014–2024 monthly values: real or synthetic?** VERIFIED synthetic: 0 of 130 comparable months equal the real CSV (mean abs gap 6.9%), 100% equal to the synthetic file (raw) and within 2 kg of its hidden true series. Only the annual sums match the real data (±3 kg). The real CSV's monthly values equal the official Tea Board table exactly (132/132).
6. **Was v1.3.0 trained on synthetic target values?** VERIFIED yes (same cleaned file, same hash for v1.0.0–v1.3.0).
7. **Can current M1 results be trusted?** For real-world claims: **no**. MAE/RMSE/coverage etc. measure fit to a generated series (README: effects are "by construction"; "results … are not evidence about the real tea market"). They remain valid only as pipeline/engineering results. The earlier "driver" experiments are likewise only about the synthetic world. UNKNOWN: how the models would perform on the real monthly series.
8. **Safest next step:** (a) do not present M1 metrics as real-market performance; label dataset synthetic wherever reported (the README demands this); (b) get your decision on whether to build a real-data dataset from the verified real sources (real monthly 2014–2024, 132 months, equal to the Tea Board; real CBSL FX 2014–2024), and what to do with the production default – I have not recommended replacement, per your instruction, and changed nothing. UNKNOWN until decided: which pre-2014 real data are wanted.

## Remaining uncertainties
- Exact generating run not reproduced (I did not re-run the generator); identity established by value equality, which is stronger than regeneration.
- Origin of AUC/CT/COMP/CPI columns inferred, not compared column by column.
- Whether other repo pieces (M2 refuse-tea CSVs are explicitly synthetic) are affected – out of scope.
- Real pre-2014 monthly data not located (Tea Board table goes back to 2011-08 only via the website tool I used earlier).

## Preservation statement
Read-only: no existing dataset, model, pointer, test or fixture was modified; no model trained. New files only in this folder (scripts, JSON, CSVs, four reports). The zip was extracted to the session scratchpad, outside the repo. Git working tree unchanged except untracked new folders.
