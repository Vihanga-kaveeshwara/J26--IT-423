# Limitations and recommendations

## Limitations (experimental / data)
1. **Sample size:** 54 rows, 22 test months, 20-39 training rows per refit for 16-18 features. Estimates have wide uncertainty (block-bootstrap CI for the main difference includes zero).
2. **Single short test window** (2025-01..2026-10) after a level shift from the 2021-2022 training years; early test errors are dominated by this shift, not by the drivers.
3. **Iraq and Iran are absent** (no monthly Comtrade data). They accounted for roughly 30-38 % of Sri Lanka's mirror exports to the seven candidate markets in 2023-2025, while B1 (Turkiye + Azerbaijan) accounts for 22-30 %. The Buyer Demand feature therefore represents a minority of Sri Lankan demand; a null or unstable result does not show that buyer demand is unimportant. Turkiye also reports only 30-55 % of Sri Lanka's own export figures (unexplained).
4. **Comtrade revisions:** all 54 rows depend on re-released values (Turkiye 88 % of observations revised after first release). Feature values at the true origin were different by an unknown amount; the as-of rule fixes *when* data were available, not *what* they were.
5. **Release timestamps** are Comtrade ingestion times; national publication may have been earlier.
6. **Derived target values** (2025-03..05) are test targets in 3 months and appear as lagged inputs for 2026-06..10; excluding the affected months does not change the conclusions (Ridge F5 vs F4 -21 %; XGB +9.6 %).
7. **Target publication lag of 3 months** is an assumption (Tea Board uploads: median 2, max 6 months).
8. **Statistical:** unadjusted p-values, autocorrelated errors, several variants examined. The Wilcoxon p = 0.023 is not confirmatory.
9. The experiment does not reproduce v1.3.0's protocol (152 origins, 2012-2024); it is not a challenge to production.

## Assumptions
Target lag 3 months; FX 1, ONI 2, rain 1, price 1; buyer availability = Comtrade first release, staleness <= 9 months; Ridge alpha 10; training rows restricted to the common 54.

## Recommendations
- **Do not** claim that Buyer Demand improves M1 forecasts and **do not** promote anything on this evidence. Production stays on v1.3.0.
- The four verified drivers + buyer features did worse than target history alone on this sample; before adding more features, test the baseline family (RIDGE_BASE, seasonal naive) against v1.3.0's long-history approach on the same recent months.
- To get a decisive answer: (i) obtain monthly Iraq and Iran imports (national customs or a commercial source) and first-published vintages; (ii) extend rows by relaxing the 9-month staleness cap or using the full 128-month Turkiye series from 2016 as a long-history single-market feature (clearly labelled), which would allow more training rows and more test origins; (iii) re-run this exact protocol with a pre-registered primary comparison; (iv) use at least 3 years of test months.
- Treat the XGBoost and lag-6 results as exploratory context only.
