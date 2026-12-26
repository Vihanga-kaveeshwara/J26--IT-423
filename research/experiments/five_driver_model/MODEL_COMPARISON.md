# Model Comparison (h=12, identical 22 test months; paired tests on absolute error)

| Comparison (a → b) | MAE a → b | Change | b better in months | HAC p (L2/L5) | Reading |
|---|---|---|---|---|---|
| A direct → B residual (five-driver) | 1.90 → 1.28 | −32% | 13/22 | .102/.081 | suggestive |
| C four-driver direct → A five-driver direct (same rows) | 2.26 → 1.90 | −15.9% | 16/22 | .046/.047 | modest evidence, n_eff≈13; block-CI [0.07,0.71] excludes 0 |
| C four-driver resid → B five-driver resid (same rows) | 1.50 → 1.28 | −14.8% | 12/22 | .222/.253 | not significant |
| C four-driver resid long → B five-driver resid | 1.03 → 1.28 | **+24% worse** | | .038/.004 | four-driver w/ long history is better |
| D target-history long → A five-driver direct | 0.98 → 1.90 | **+93% worse** | | .008/.006 | significant |
| D target-history long → B five-driver resid | 0.98 → 1.28 | **+30% worse** | | .079/.014 | |
| D target-history restricted rows → B | 1.07 → 1.28 | +19% worse | | .26/.15 | n.s. |
| E naive → A five-driver direct | 1.29 → 1.90 | +47% worse | | .077/.073 | |
| E naive → B five-driver resid | 1.29 → 1.28 | −1% | | .96 | indistinguishable |
| E naive → D target-history long | 1.29 → 0.98 | −24% | | .079/.050 | |
| α=10 → nested α, direct | 1.94 → 1.90 | −2% | | n.s. | |

## Reading
1. **Five-driver vs four-driver (A, B vs C):** five drivers beat four on identical rows (−16% direct, −15% residual). Direct has weak statistical support; residual does not. The difference is attributable to adding Buyer Demand but is a single 22-month sample.
2. **Five-driver vs target-history:** the target-history-only Ridge is clearly better (0.985 vs 1.281 best five-driver). Drivers do not improve on target history at h=12 in this data.
3. **Baseline+residual vs direct:** B beats A by 32% (suggestive, p≈.08–.10). Across families, residualisation helps consistently (four-driver −33% to −40%, significant), mainly because it protects against the level/regime over-forecast of direct models (A bias +1.47 vs B −0.83).
4. **Naive:** B ≈ naive; A is worse than naive.
5. Elastic Net and XGBoost did not beat Ridge; their use is not justified at n ≈ 20–40 training rows.
