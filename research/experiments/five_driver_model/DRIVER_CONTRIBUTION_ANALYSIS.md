# Driver Contribution Analysis (h=12, nested-tuned Ridge; association, not causation)

## Share of mean |standardised contribution| (coefficient × z at test rows, 22 origins)
| Driver | A direct (incl. target-history) | B residual (drivers only) |
|---|---|---|
| Target-history (BASE) | 30.4% | – (baseline stage) |
| ONI | 26.7% | 29.1% |
| **Buyer Demand** | 21.8% | **35.9%** (mean |contrib| 0.365 Mn kg) |
| Rainfall | 10.7% | 15.4% |
| USD/LKR | 6.5% | 12.6% |
| Tea price | 3.9% | 7.0% |

Chart: `feature_importance.png` (left panel). The shares describe how much each group moves the fitted prediction, not whether that movement improves accuracy.

## Leave-one-driver-out (change in MAE when the driver is removed; + = driver helps)
| Model | Buyer | ONI | Price | FX | Rain |
|---|---|---|---|---|---|
| A direct Ridge | **+0.360 (+19.0%, helps 16/22, HAC p .046/.047)** | −0.066 | +0.018 (p .033/.008) | −0.063 | −0.040 |
| B residual Ridge | +0.223 (+17.4%, 12/22, p .22/.25) | +0.147 (+11.5%, p .13/.10) | +0.075 | +0.051 | +0.013 |

## Conclusions
- **Did Buyer Demand help?** Yes, measurably in-sample-of-this-experiment: removing it worsens MAE ~17–19% in both models. Statistically it is supported only for the direct model (borderline, n_eff≈13); for the residual model the effect is not significant. This is an association: Buyer features also partly correct the level/regime over-forecast of the direct model. Even with Buyer, five-driver models do not beat target-history.
- ONI is second-largest in model terms; it helps the residual model (+11.5%, n.s.) but, in the direct model, removing ONI/FX/rain slightly *improves* MAE (the direct model overfits extra features at n≈20–39).
- Price: negligible contribution, unstable sign. FX and rainfall: small/inconsistent.
- Coefficient signs are stable across origins for ONI (oni_chg_3m negative), buyer level (positive), buyer change (negative); price change sign unstable.
- At h=6 (exploratory) ONI (+29%, p≈.006) and Buyer (+16%, n.s.) are most useful for the α=10 model; for nested A, FX (+0.255, p .033) and ONI (+0.189, p .014). These are multiple comparisons on a small window and not a basis for conclusions.
- No causal claim is made; effects of ONI/FX/price on exports are not identified by this design.
Data: `driver_contribution_summary.csv`, `lodo_results.csv`, `coefficient_stability.csv`, `final_model_coefficients.csv`.
