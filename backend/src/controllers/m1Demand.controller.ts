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
} from '../services/m1DemandService';

const MONTH_REGEX = /^\d{4}-(0[1-9]|1[0-2])$/;
const PREDICTION_ID_REGEX = /^pred_[0-9a-f]{32}$/;
const MODEL_VERSION_REGEX = /^\d+\.\d+\.\d+$/;
const SHA256_REGEX = /^[0-9a-f]{64}$/;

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

    // 5. Call ML service
    const mlResponse = await predictDemand(targetMonths);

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
export async function getDemandModel(_req: Request, res: Response): Promise<void> {
  try {
    const modelInfo = await getModelInfo();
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
export async function getDemandMetrics(_req: Request, res: Response): Promise<void> {
  try {
    const metrics = await getMetrics();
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
