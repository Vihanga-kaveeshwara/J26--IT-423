/**
 * M1 Tea Export Demand Forecasting Service Client
 * backend/src/services/m1DemandService.ts
 *
 * Typed client communicating with the FastAPI M1 ML Service.
 * Endpoints handled:
 * - POST /api/ml/predict-demand
 * - POST /api/ml/explain-demand
 * - GET  /api/ml/model
 * - GET  /api/ml/metrics
 */

import axios, { AxiosError } from 'axios';
import { config } from '../config/env';

// ----------------------------------------------------------------------------
// Typed Interfaces (Mirroring Pydantic ML Schemas)
// ----------------------------------------------------------------------------

export interface MonthlyActualInput {
  date: string; // YYYY-MM
  total_mn_kg: number;
  unit?: string;
}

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
  /** Driver-aware model versions only (e.g. 1.4.0): feature -> group (target_history | calendar | driver:<name>). */
  feature_groups?: Record<string, string>;
  feature_lags?: Record<string, unknown>;
  /** States that SHAP explains the XGBoost component only, not the full ensemble. */
  explanation_scope?: string;
}

/** Actual driver input behind one driver feature (driver-aware versions only). */
export interface DriverFeatureInfo {
  feature: string;
  driver: string;
  value: number | null;
  /** historical | user_scenario | unavailable_defaulted_to_training_median */
  status: string;
  availability_limit_month: string;
  source_values: { month: string; value: number | null; status: string }[];
}

/** Optional what-if driver value (accepted by POST /api/ml/predict-demand for driver-aware versions). */
export interface DriverValueInput {
  driver: 'fx_usd_lkr' | 'oni_anomaly';
  month: string; // YYYY-MM, must be <= forecast origin - publication lag
  value: number;
}

export interface MonthForecast {
  target_month: string; // YYYY-MM
  forecast_origin_month: string; // T - 12
  data_cutoff_used: string;
  horizon_months: number;
  point_forecast_mn_kg: number;
  uses_appended_data: boolean;
  interval_50: IntervalInfo;
  interval_80: IntervalInfo;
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
}

export interface ExplainDemandRequest {
  prediction_id: string;
  model_version?: string;
  model_artifact_sha256?: string;
}

export interface WeightedComponentContribution {
  component: 'seasonal_mean_3yr' | 'ets' | 'xgboost';
  forecast_mn_kg: number;
  weight: number;
  contribution_mn_kg: number;
}

/** Component-level explanation. Scopes are deliberately separate - see each `scope` field. */
export interface ExplainDemandResponse {
  success: boolean;
  prediction_id: string;
  model_version: string;
  model_artifact_sha256: string;
  dataset_cutoff: string;
  target_month: string;
  forecast_origin_month: string;
  point_forecast_mn_kg: number;
  ensemble_weights: Record<string, number>;
  /** Exact split of the ensemble forecast by component. NOT feature-level SHAP. */
  weighted_component_contributions: {
    scope: string;
    components: WeightedComponentContribution[];
    sum_contributions_mn_kg: number;
    ensemble_forecast_mn_kg: number;
    abs_difference_vs_ensemble_forecast: number;
    note: string;
  };
  components: {
    /** TreeSHAP over the 13 transformed inputs; explains the XGBoost component ONLY. */
    xgboost: {
      method: string;
      scope: string;
      base_value_mn_kg: number;
      prediction_mn_kg: number;
      feature_names: string[];
      feature_values: number[];
      shap_values: number[];
      raw_feature_names: string[];
      raw_feature_values: (number | null)[];
      preprocessing_version: string;
      additivity: Record<string, any>;
      /** Driver-aware versions only. */
      feature_groups?: Record<string, string>;
      feature_lags?: Record<string, unknown>;
      driver_inputs?: DriverFeatureInfo[] | null;
      /** TreeSHAP summed by feature group. Explains the XGBoost component only, not the full ensemble. */
      group_shap?: {
        scope: string;
        xgboost_group_shap_mn_kg: Record<string, number>;
        xgboost_weight_in_ensemble: number;
        ensemble_scaled_mn_kg: Record<string, number>;
      };
    };
    seasonal_mean_3yr: Record<string, any>;
    ets: Record<string, any>;
  };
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
  /** Name of the version-specific backtest directory the figures were derived from. */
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

// ----------------------------------------------------------------------------
// Service Error Handling
// ----------------------------------------------------------------------------

export class M1ServiceError extends Error {
  public statusCode: number;
  public detail?: any;

  constructor(statusCode: number, message: string, detail?: any) {
    super(message);
    this.name = 'M1ServiceError';
    this.statusCode = statusCode;
    this.detail = detail;
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

const DEFAULT_TIMEOUT_MS = 10000;

function handleAxiosError(error: any, endpoint: string): never {
  if (axios.isAxiosError(error)) {
    const axiosErr = error as AxiosError<any>;
    if (axiosErr.response) {
      const status = axiosErr.response.status;
      const data = axiosErr.response.data;
      const detail = data?.detail || data?.message || data;

      if (status === 422 || status === 400 || status === 404 || status === 409) {
        const errorMsg = typeof detail === 'string' ? detail : JSON.stringify(detail);
        throw new M1ServiceError(status, errorMsg, detail);
      }

      if (status === 503) {
        throw new M1ServiceError(
          503,
          typeof detail === 'string' ? detail : 'ML demand forecasting service is unavailable or model file missing',
          detail
        );
      }

      throw new M1ServiceError(
        status,
        `ML service returned error ${status} on ${endpoint}: ${typeof detail === 'string' ? detail : JSON.stringify(detail)}`,
        detail
      );
    }

    if (
      axiosErr.code === 'ECONNREFUSED' ||
      axiosErr.code === 'ENOTFOUND' ||
      axiosErr.code === 'ECONNABORTED' ||
      axiosErr.code === 'ETIMEDOUT' ||
      !axiosErr.response
    ) {
      throw new M1ServiceError(
        503,
        `ML demand forecasting service is unavailable at ${config.mlServiceUrl} (${axiosErr.code || axiosErr.message})`
      );
    }
  }

  if (error instanceof M1ServiceError) {
    throw error;
  }

  throw new M1ServiceError(503, `ML service request failed: ${error?.message || String(error)}`);
}

// ----------------------------------------------------------------------------
// Client Methods
// ----------------------------------------------------------------------------

export interface PredictDemandOptions {
  /** Explicit model version (e.g. "1.4.0" experimental candidate). Omitted => the ML service's served default. */
  modelVersion?: string;
  /** Optional what-if driver values; only accepted by driver-aware versions (otherwise the ML service answers 422). */
  driverValues?: DriverValueInput[];
}

export async function predictDemand(
  targetMonths: string[],
  recentMonthlyTotals?: MonthlyActualInput[],
  overrideExisting: boolean = false,
  options: PredictDemandOptions = {}
): Promise<PredictDemandResponse> {
  // Backward compatible: the three original keys are always sent; the new keys are added only when explicitly requested,
  // so a request without them is byte-for-byte what v1.3.0 clients have always produced.
  const payload: Record<string, unknown> = {
    target_months: targetMonths,
    recent_monthly_totals: recentMonthlyTotals ?? null,
    override_existing: overrideExisting,
  };
  if (options.modelVersion) payload.model_version = options.modelVersion;
  if (options.driverValues && options.driverValues.length > 0) payload.driver_values = options.driverValues;

  try {
    const response = await axios.post<PredictDemandResponse>(
      `${config.mlServiceUrl}/api/ml/predict-demand`,
      payload,
      // Legacy requests keep the original timeout; explicit-version / what-if requests get the longer explain timeout
      // because several can be in flight at once and each refits the ETS component (~5 s).
      { timeout: options.modelVersion || options.driverValues?.length ? EXPLAIN_TIMEOUT_MS : DEFAULT_TIMEOUT_MS }
    );
    return response.data;
  } catch (error) {
    return handleAxiosError(error, '/api/ml/predict-demand');
  }
}

const EXPLAIN_TIMEOUT_MS = 30000;

export async function explainDemand(request: ExplainDemandRequest): Promise<ExplainDemandResponse> {
  try {
    const response = await axios.post<ExplainDemandResponse>(
      `${config.mlServiceUrl}/api/ml/explain-demand`,
      request,
      { timeout: EXPLAIN_TIMEOUT_MS }
    );
    return response.data;
  } catch (error) {
    return handleAxiosError(error, '/api/ml/explain-demand');
  }
}

export async function getModelInfo(modelVersion?: string): Promise<ModelInfoResponse> {
  try {
    const response = await axios.get<ModelInfoResponse>(
      `${config.mlServiceUrl}/api/ml/model`,
      { timeout: 5000, ...(modelVersion ? { params: { model_version: modelVersion } } : {}) }
    );
    return response.data;
  } catch (error) {
    return handleAxiosError(error, '/api/ml/model');
  }
}

export async function getMetrics(modelVersion?: string): Promise<MetricsResponse> {
  try {
    const response = await axios.get<MetricsResponse>(
      `${config.mlServiceUrl}/api/ml/metrics`,
      { timeout: 5000, ...(modelVersion ? { params: { model_version: modelVersion } } : {}) }
    );
    return response.data;
  } catch (error) {
    return handleAxiosError(error, '/api/ml/metrics');
  }
}
