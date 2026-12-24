/**
 * M1 Tea Export Demand Forecast Routes
 * backend/src/routes/m1Demand.routes.ts
 *
 * Maps Express endpoints:
 * - GET /api/demand-forecast: Query forecast for date range (?from=YYYY-MM&to=YYYY-MM)
 * - GET /api/demand-forecast/model: Model metadata and configuration
 * - GET /api/demand-forecast/metrics: Backtest metrics and calibration details
 * - POST /api/demand-forecast/predict: Forecast with optional model_version and what-if driver_values (experimental)
 * - POST /api/demand-forecast/explain: Component-level explanation by prediction_id
 */

import { Router } from 'express';
import {
  getDemandForecast,
  getDemandModel,
  getDemandMetrics,
  getDemandExplanation,
  postDemandForecast,
} from '../controllers/m1Demand.controller';

const router = Router();

router.get('/', getDemandForecast);
router.get('/model', getDemandModel);
router.get('/metrics', getDemandMetrics);
router.post('/predict', postDemandForecast);
router.post('/explain', getDemandExplanation);

export default router;
