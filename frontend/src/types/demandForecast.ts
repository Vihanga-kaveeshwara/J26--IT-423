/**
 * M1 Tea Export Demand Forecasting Type Definitions
 * frontend/src/types/demandForecast.ts
 */

export interface IntervalInfo {
  lower_mn_kg: number;
  upper_mn_kg: number;
  width_mn_kg: number;
  nominal_coverage_pct: number;
}

export interface ComponentForecasts {
  seasonal_mean_3yr_mn_kg: number;
  ets_mn_kg: number;
  xgboost_mn_kg: number;
}

export interface XGBoostInputs {
  feature_names: string[];
  raw_feature_values: (number | null)[];
  transformed_feature_names: string[];
  transformed_feature_values: number[];
  preprocessing_version: string;
  /** Driver-aware versions only (e.g. experimental 1.4.0). */
  feature_groups?: Record<string, string>;
  feature_lags?: Record<string, unknown>;
  explanation_scope?: string;
}

export type DriverStatus = 'historical' | 'user_scenario' | 'unavailable_defaulted_to_training_median';

/** Actual driver input behind one driver feature, with its availability status. */
export interface DriverFeatureInfo {
  feature: string;
  driver: string;
  value: number | null;
  status: DriverStatus | string;
  availability_limit_month: string;
  source_values: { month: string; value: number | null; status: string }[];
}

export type DriverName = 'fx_usd_lkr' | 'oni_anomaly';

/** Optional what-if driver value; month must be <= forecast origin - publication lag (FX 1, ONI 2). */
export interface DriverValueInput {
  driver: DriverName;
  month: string;
  value: number;
}

export interface GroupShap {
  scope: string;
  xgboost_group_shap_mn_kg: Record<string, number>;
  xgboost_weight_in_ensemble: number;
  ensemble_scaled_mn_kg: Record<string, number>;
}

/** Subset of POST /demand-forecast/explain used by the experimental what-if page. */
export interface ExplainResponseLite {
  success: boolean;
  prediction_id: string;
  model_version: string;
  point_forecast_mn_kg: number;
  components: {
    xgboost: {
      scope: string;
      base_value_mn_kg: number;
      prediction_mn_kg: number;
      feature_names: string[];
      shap_values: number[];
      feature_groups?: Record<string, string>;
      driver_inputs?: DriverFeatureInfo[] | null;
      group_shap?: GroupShap;
    };
  };
}

export interface MonthForecast {
  target_month: string; // YYYY-MM
  forecast_origin_month: string;
  data_cutoff_used: string;
  horizon_months: number;
  point_forecast_mn_kg: number;
  uses_appended_data: boolean;
  interval_50: IntervalInfo;
  interval_80: IntervalInfo;
  interval_90?: IntervalInfo;
  component_forecasts: ComponentForecasts;
  // Additive optional fields (M3 integration)
  ensemble_weights?: Record<string, number>;
  xgboost_inputs?: XGBoostInputs;
  prediction_id?: string;
  /** Same-month terms actually averaged by the seasonal-mean component (fewer than 3 => a warning is also returned). */
  seasonal_mean_terms_used?: { month: string; value_mn_kg: number }[];
  seasonal_mean_terms_missing?: string[];
  /** Present only for driver-aware model versions. */
  driver_inputs?: DriverFeatureInfo[] | null;
}

export interface OverrideInfo {
  date: string;
  old_val_mn_kg: number;
  new_val_mn_kg: number;
}

export interface ForecastMeta {
  from: string;
  to: string;
  requested_months_count: number;
  generated_at_utc: string;
}

export interface PredictDemandResponse {
  success: boolean;
  model_version: string;
  latest_actual_month: string;
  disclaimer: string;
  warnings: string[];
  overrides_applied: OverrideInfo[];
  predictions: MonthForecast[];
  dataset_cutoff?: string;
  model_artifact_sha256?: string;
  meta?: ForecastMeta;
}

export interface ModelInfoResponse {
  success: boolean;
  model_name: string;
  model_version: string;
  model_architecture: string;
  training_date_utc: string;
  data_cutoff_date: string;
  cleaned_data_sha256: string;
  features: string[];
  hyperparameters: Record<string, any>;
  protocol: string;
  status: string;
}

export interface AsymmetryOffsetPair {
  lower_offset_mn_kg: number;
  upper_offset_mn_kg: number;
}

export interface MetricsResponse {
  success: boolean;
  model_version: string;
  backtest_source?: string;
  backtest_metrics: {
    evaluation_protocol: string;
    n_origins: number;
    mae: number;
    rmse: number;
    mape_pct: number;
    bias_mn_kg: number;
  };
  interval_calibration: Record<string, any>;
  observed_backtest_coverage: {
    n_origins: number;
    n_test_origins: number;
    nominal_80_overall_pct: number;
    nominal_80_test_phase_pct: number;
    nominal_90_overall_pct: number;
    nominal_90_test_phase_pct: number;
    nominal_50_overall_pct: number;
    nominal_50_test_phase_pct: number;
  };
  bias_and_asymmetry: {
    n_pooled_origins: number;
    n_test_origins: number;
    n_fixed_offset_errors: number;
    pooled_bias_mn_kg: number;
    test_phase_2023_2024_bias_mn_kg: number;
    share_actuals_below_point_forecast_pooled_pct: number;
    share_actuals_below_point_forecast_test_phase_pct: number;
    interval_symmetry: string;
    sign_convention: string;
    asymmetry_offsets: {
      nominal_50: AsymmetryOffsetPair;
      nominal_80: AsymmetryOffsetPair;
      nominal_90: AsymmetryOffsetPair;
    };
    protocol_note: string;
  };
  known_limitations: string[];
}
