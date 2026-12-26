# Five-driver feature configuration (no model trained)

Target `TEA_EXPORT_QTY_KG` (column `target_y_mn_kg`). Drivers: **USD_LKR, ONI, RAINFALL_MM, Tea auction price (World Bank Colombo USD), Buyer Demand.** ONI only (no RONI). Machine-readable: `processed/five_driver_feature_configurations.csv` (in that file `buyer_B_*` stands for `buyer_B1_*` or `buyer_B2_*`).

| Config | Features |
|---|---|
| Baseline | y_m15, y_m16, y_m17, y_roll3_mean, y_seas_mean, y_seas_n_terms, cal_sin, cal_cos |
| F4ref (four drivers) | Baseline + fx_logchg_3m, fx_logchg_12m + oni_latest, oni_chg_3m + rain_latest, rain_3m_mean + price_usd_latest, price_usd_logchg_3m |
| F5_direct | F4ref + buyer dir_log3, dir_logchg3 (imports from Sri Lanka) |
| F5 | F5_direct + buyer tot_log3, tot_logchg3 (total market imports) |

Row filters: `complete_F4ref` (152 of 154 rows) and `complete_F5` (F4ref plus buyer features available at the origin). **Compare F4ref and F5 only on `complete_F5` rows** (same rows for both) so the buyer features, not a different sample, drive any difference.

## Datasets (`buyer_demand/processed/`)
| File | Content | Rows with `complete_F5` |
|---|---|---:|
| `m1_five_driver_dataset_B1.csv` | all 154 candidate rows + B1 buyer features, as-of release rule (**primary**) | 54 (2021-05..2026-10, 12 gaps) |
| `m1_five_driver_common_B1.csv` | the 54 rows only | 54 |
| `m1_five_driver_dataset_B1_fixedlag6.csv` / `common_B1_fixedlag6.csv` | sensitivity: fixed 6-month lag | 69 (2020-12..2026-10) |
| `m1_five_driver_dataset_B2.csv` / `common_B2.csv` | Turkiye+Russia+China, as-of rule | 3 |
| `m1_five_driver_dataset_B2_fixedlag6.csv` / `common_B2_fixedlag6.csv` | B2 with assumed 6-month lag (retrospective only; index ends 2021-12) | 70 (2017-12..2023-09) |
The four-driver candidate (`../processed/m1_real_data_training_candidate.csv`) is unchanged; its columns are reproduced identically in these files. The "full-period four-driver reference" is that candidate (152 complete F4ref rows).

Why B2 as-of has 3 rows: China and Russia data reached Comtrade 10-42 months after the reference month, so for most origins the needed months had not yet been released. This is a statement about Comtrade availability; the national agencies may have published earlier (not verified).
