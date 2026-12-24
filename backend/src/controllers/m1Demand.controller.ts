/**
 * M1 Demand Forecasting Controller
 * backend/src/controllers/m1Demand.controller.ts
 *
 * Handles HTTP requests for M1 Tea Export Demand Forecasting:
 * - GET /api/demand-forecast: Generate forecasts for a month range (from, to) up to 12 months
 * - GET /api/demand-forecast/model: Model metadata and training configuration
 * - GET /api/demand-forecast/metrics: Backtest validation and calibration metrics
 * - POST /api/demand-forecast/explain: Component-level explanation of a stored prediction
 */

import { Request, Response } from 'express';
import {
  predictDemand,
  getModelInfo,
  getMetrics,
  explainDemand,
  M1ServiceError,
  DriverValueInput,
} from '../services/m1DemandService';

const MONTH_REGEX = /^\d{4}-(0[1-9]|1[0-2])$/;
const PREDICTION_ID_REGEX = /^pred_[0-9a-f]{32}$/;
const MODEL_VERSION_REGEX = /^\d+\.\d+\.\d+$/;
const SHA256_REGEX = /^[0-9a-f]{64}$/;
const DRIVER_NAMES = ['fx_usd_lkr', 'oni_anomaly'] as const;
const MAX_DRIVER_VALUES = 24;

/** Returns an error message, or null when the optional model_version is absent/valid. */
function checkModelVersion(value: unknown): string | null {
  if (value === undefined || value === null || value === '') return null;
  if (typeof value !== 'string' || !MODEL_VERSION_REGEX.test(value)) {
    return 'Invalid "model_version". Expected MAJOR.MINOR.PATCH (e.g. 1.4.0).';
  }
  return null;
}

/** Shape validation of optional what-if driver values (the ML service validates availability/lag/range authoritatively). */
function parseDriverValues(raw: unknown): { value?: DriverValueInput[]; error?: string } {
  if (raw === undefined || raw === null) return {};
  if (!Array.isArray(raw)) return { error: '"driver_values" must be an array.' };
  if (raw.length > MAX_DRIVER_VALUES) return { error: `"driver_values" accepts at most ${MAX_DRIVER_VALUES} entries.` };
  const out: DriverValueInput[] = [];
  for (const [i, item] of raw.entries()) {
    const it = (item ?? {}) as Record<string, unknown>;
    if (!DRIVER_NAMES.includes(it.driver as any)) {
      return { error: `driver_values[${i}].driver must be one of ${DRIVER_NAMES.join(', ')}.` };
    }
    if (typeof it.month !== 'string' || !MONTH_REGEX.test(it.month)) {
      return { error: `driver_values[${i}].month must be YYYY-MM.` };
    }
    if (typeof it.value !== 'number' || !Number.isFinite(it.value)) {
      return { error: `driver_values[${i}].value must be a finite number.` };
    }
    out.push({ driver: it.driver as DriverValueInput['driver'], month: it.month, value: it.value });
  }
  return { value: out };
}

/**
 * Generate a list of YYYY-MM string months inclusive from start to end.
 */
export function generateMonthList(from: string, to: string): string[] {
  const [fromY, fromM] = from.split('-').map(Number);
  const [toY, toM] = to.split('-').map(Number);

  const months: string[] = [];
  let y = fromY;
  let m = fromM;

  while (y < toY || (y === toY && m <= toM)) {
    const mm = m < 10 ? `0${m}` : `${m}`;
    months.push(`${y}-${mm}`);
    m++;
    if (m > 12) {
      m = 1;
      y++;
    }
  }

  return months;
}

/**
 * GET /api/demand-forecast
 * Query parameters:
 *   - from: YYYY-MM (e.g. "2025-01")
 *   - to: YYYY-MM (e.g. "2025-03")
 *
 * Defaults to 2025-01 through 2025-03 if not specified.
 * Validates format, chronological order, and enforces max 12 months.
 */
export async function getDemandForecast(req: Request, res: Response): Promise<void> {
  try {
    const fromQuery = req.query.from as string | undefined;
    const toQuery = req.query.to as string | undefined;

    // Default to next quarter if omitted
    const from = fromQuery ? fromQuery.trim() : '2025-01';
    const to = toQuery ? toQuery.trim() : '2025-03';

    // 1. Validate format
    if (!MONTH_REGEX.test(from)) {
      res.status(400).json({
        success: false,
        error: `Invalid "from" month format "${from}". Expected YYYY-MM (e.g. 2025-01)`,
      });
      return;
    }

    if (!MONTH_REGEX.test(to)) {
      res.status(400).json({
        success: false,
        error: `Invalid "to" month format "${to}". Expected YYYY-MM (e.g. 2025-12)`,
      });
      return;
    }

    // 2. Validate chronological order
    if (from > to) {
      res.status(400).json({
        success: false,
        error: `"from" month (${from}) cannot be after "to" month (${to})`,
      });
      return;
    }

    // 3. Generate consecutive target months
    const targetMonths = generateMonthList(from, to);

    // 4. Validate max 12 months
    if (targetMonths.length > 12) {
      res.status(400).json({
        success: false,
        error: `Requested range spans ${targetMonths.length} months. Maximum 12 months allowed per forecast request.`,
      });
      return;
    }

    // 4b. Optional explicit model version (experimental testing); omitted => served default (unchanged behaviour)
    const mvRaw = req.query.model_version;
    const mvErr = checkModelVersion(mvRaw);
    if (mvErr) {
      res.status(400).json({ success: false, error: mvErr });
      return;
    }

    // 5. Call ML service
    const mlResponse = mvRaw
      ? await predictDemand(targetMonths, undefined, false, { modelVersion: String(mvRaw) })
      : await predictDemand(targetMonths);

    // 6. Return ML service response unchanged plus a small meta block
    res.json({
      ...mlResponse,
      meta: {
        from,
        to,
        requested_months_count: targetMonths.length,
        generated_at_utc: new Date().toISOString(),
      },
    });
  } catch (error: any) {
    if (error instanceof M1ServiceError) {
      res.status(error.statusCode).json({
        success: false,
        error: error.message,
        detail: error.detail,
      });
      return;
    }
    res.status(500).json({
      success: false,
      error: error?.message || 'Internal server error while fetching demand forecast',
    });
  }
}

/**
 * GET /api/demand-forecast/model
 * Fetches model info, training metadata, and architecture details.
 */
export async function getDemandModel(req: Request, res: Response): Promise<void> {
  try {
    const mvErr = checkModelVersion(req.query.model_version);
    if (mvErr) {
      res.status(400).json({ success: false, error: mvErr });
      return;
    }
    const modelInfo = await getModelInfo(req.query.model_version ? String(req.query.model_version) : undefined);
    res.json(modelInfo);
  } catch (error: any) {
    if (error instanceof M1ServiceError) {
      res.status(error.statusCode).json({
        success: false,
        error: error.message,
        detail: error.detail,
      });
      return;
    }
    res.status(500).json({
      success: false,
      error: error?.message || 'Internal server error while fetching model info',
    });
  }
}

/**
 * GET /api/demand-forecast/metrics
 * Fetches backtest validation metrics, interval calibrations, and bias observations.
 */
export async function getDemandMetrics(req: Request, res: Response): Promise<void> {
  try {
    const mvErr = checkModelVersion(req.query.model_version);
    if (mvErr) {
      res.status(400).json({ success: false, error: mvErr });
      return;
    }
    const metrics = await getMetrics(req.query.model_version ? String(req.query.model_version) : undefined);
    res.json(metrics);
  } catch (error: any) {
    if (error instanceof M1ServiceError) {
      res.status(error.statusCode).json({
        success: false,
        error: error.message,
        detail: error.detail,
      });
      return;
    }
    res.status(500).json({
      success: false,
      error: error?.message || 'Internal server error while fetching metrics',
    });
  }
}

/**
 * POST /api/demand-forecast/explain
 * Body: { prediction_id: "pred_<32 hex>", model_version?: "x.y.z", model_artifact_sha256?: "<64 hex>" }
 *
 * Proxies to the ML service component-level explanation. The prediction_id comes from a prior forecast
 * response. Records live in the ML service's in-memory store (lost on restart): 404 means "re-run the forecast".
 * 409 means the model version/artifact does not match the one that produced the prediction.
 */
export async function getDemandExplanation(req: Request, res: Response): Promise<void> {
  try {
    const body = (req.body ?? {}) as Record<string, unknown>;
    const predictionId = typeof body.prediction_id === 'string' ? body.prediction_id.trim() : '';

    if (!PREDICTION_ID_REGEX.test(predictionId)) {
      res.status(400).json({
        success: false,
        error: `Invalid "prediction_id". Expected "pred_" followed by 32 lowercase hex characters.`,
      });
      return;
    }

    const payload: { prediction_id: string; model_version?: string; model_artifact_sha256?: string } = {
      prediction_id: predictionId,
    };

    if (body.model_version !== undefined && body.model_version !== null) {
      if (typeof body.model_version !== 'string' || !MODEL_VERSION_REGEX.test(body.model_version)) {
        res.status(400).json({ success: false, error: 'Invalid "model_version". Expected MAJOR.MINOR.PATCH (e.g. 1.0.0).' });
        return;
      }
      payload.model_version = body.model_version;
    }

    if (body.model_artifact_sha256 !== undefined && body.model_artifact_sha256 !== null) {
      if (typeof body.model_artifact_sha256 !== 'string' || !SHA256_REGEX.test(body.model_artifact_sha256)) {
        res.status(400).json({ success: false, error: 'Invalid "model_artifact_sha256". Expected 64 lowercase hex characters.' });
        return;
      }
      payload.model_artifact_sha256 = body.model_artifact_sha256;
    }

    const explanation = await explainDemand(payload);
    res.json(explanation);
  } catch (error: any) {
    if (error instanceof M1ServiceError) {
      res.status(error.statusCode).json({
        success: false,
        error: error.message,
        detail: error.detail,
      });
      return;
    }
    res.status(500).json({
      success: false,
      error: error?.message || 'Internal server error while explaining demand forecast',
    });
  }
}

/**
 * POST /api/demand-forecast/predict   (experimental what-if entry point; the GET endpoint is unchanged)
 * Body: { from?: "YYYY-MM", to?: "YYYY-MM"  |  target_months?: ["YYYY-MM", ...],
 *         model_version?: "x.y.z", driver_values?: [{ driver, month, value }] }
 *
 * Forwards model_version and driver_values to the ML service unchanged. Without them the request is identical to the
 * GET forecast (served default, currently 1.3.0). driver_values are only accepted by driver-aware versions (e.g. 1.4.0,
 * an EXPERIMENTAL candidate that did not outperform 1.3.0); the ML service answers 422 for future-dated or invalid values
 * and for versions that do not use drivers, and that answer is passed through.
 */
export async function postDemandForecast(req: Request, res: Response): Promise<void> {
  try {
    const body = (req.body ?? {}) as Record<string, unknown>;
    let targetMonths: string[];
    if (Array.isArray(body.target_months)) {
      targetMonths = body.target_months as string[];
      if (targetMonths.length === 0 || !targetMonths.every((m) => typeof m === 'string' && MONTH_REGEX.test(m))) {
        res.status(400).json({ success: false, error: '"target_months" must be a non-empty array of YYYY-MM strings.' });
        return;
      }
      for (let i = 0; i + 1 < targetMonths.length; i++) {
        if (targetMonths[i] >= targetMonths[i + 1]) {
          res.status(400).json({ success: false, error: '"target_months" must be strictly increasing with no duplicates.' });
          return;
        }
      }
    } else {
      const from = typeof body.from === 'string' ? body.from.trim() : '2025-01';
      const to = typeof body.to === 'string' ? body.to.trim() : '2025-03';
      if (!MONTH_REGEX.test(from) || !MONTH_REGEX.test(to)) {
        res.status(400).json({ success: false, error: 'Invalid "from"/"to" month format. Expected YYYY-MM.' });
        return;
      }
      if (from > to) {
        res.status(400).json({ success: false, error: `"from" month (${from}) cannot be after "to" month (${to})` });
        return;
      }
      targetMonths = generateMonthList(from, to);
    }
    if (targetMonths.length > 12) {
      res.status(400).json({ success: false, error: `Requested range spans ${targetMonths.length} months. Maximum 12 months allowed per forecast request.` });
      return;
    }
    const mvErr = checkModelVersion(body.model_version);
    if (mvErr) {
      res.status(400).json({ success: false, error: mvErr });
      return;
    }
    const dv = parseDriverValues(body.driver_values);
    if (dv.error) {
      res.status(400).json({ success: false, error: dv.error });
      return;
    }
    const mlResponse = await predictDemand(targetMonths, undefined, false, {
      modelVersion: typeof body.model_version === 'string' && body.model_version ? body.model_version : undefined,
      driverValues: dv.value,
    });
    res.json({
      ...mlResponse,
      meta: {
        requested_months_count: targetMonths.length,
        model_version_requested: typeof body.model_version === 'string' && body.model_version ? body.model_version : null,
        driver_values_forwarded: dv.value?.length ?? 0,
        generated_at_utc: new Date().toISOString(),
      },
    });
  } catch (error: any) {
    if (error instanceof M1ServiceError) {
      res.status(error.statusCode).json({ success: false, error: error.message, detail: error.detail });
      return;
    }
    res.status(500).json({ success: false, error: error?.message || 'Internal server error while fetching demand forecast' });
  }
}
