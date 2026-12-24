/**
 * Express proxy tests for model_version / driver_values forwarding (experimental v1.4.0 what-if path).
 * Uses a mock ML service that records the exact request it receives. Run: npx ts-node src/scripts/testM1DriverProxy.ts
 */
import http from 'http';
import axios from 'axios';
import { createApp } from '../app';
import { config } from '../config/env';

type Seen = { method: string; url: string; body: any };
const seen: Seen[] = [];
let mlMode: 'ok' | 'reject' = 'ok';

const prediction = {
  target_month: '2025-07', forecast_origin_month: '2024-07', data_cutoff_used: '2024-12', horizon_months: 12,
  point_forecast_mn_kg: 21.0, uses_appended_data: false,
  interval_50: { lower_mn_kg: 19, upper_mn_kg: 23, width_mn_kg: 4, nominal_coverage_pct: 50 },
  interval_80: { lower_mn_kg: 17, upper_mn_kg: 25, width_mn_kg: 8, nominal_coverage_pct: 80 },
  component_forecasts: { seasonal_mean_3yr_mn_kg: 21, ets_mn_kg: 21, xgboost_mn_kg: 21 },
  driver_inputs: [{ feature: 'fx_logchg_3m', driver: 'fx_usd_lkr', value: 0.1, status: 'user_scenario', availability_limit_month: '2024-06', source_values: [] }],
};

async function main() {
  const ml = http.createServer((req, res) => {
    let raw = '';
    req.on('data', (c) => (raw += c));
    req.on('end', () => {
      seen.push({ method: req.method ?? '', url: req.url ?? '', body: raw ? JSON.parse(raw) : null });
      const send = (code: number, obj: unknown) => { res.writeHead(code, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); };
      if (req.url === '/api/ml/predict-demand') {
        if (mlMode === 'reject') return send(422, { detail: 'Driver \'fx_usd_lkr\' value for 2024-12 would not be available at forecast origin' });
        return send(200, { success: true, model_version: JSON.parse(raw).model_version ?? '1.3.0', latest_actual_month: '2024-12', disclaimer: 'x', warnings: [], overrides_applied: [], predictions: [prediction] });
      }
      if (req.url === '/api/ml/explain-demand') return send(200, { success: true, components: { xgboost: { group_shap: { scope: 'XGBoost component only (not the full ensemble)', xgboost_group_shap_mn_kg: { 'driver:fx_usd_lkr': 0.2 } } } } });
      if ((req.url ?? '').startsWith('/api/ml/model') || (req.url ?? '').startsWith('/api/ml/metrics')) return send(200, { success: true, model_version: '1.3.0' });
      send(404, { error: 'nf' });
    });
  });
  await new Promise<void>((r) => ml.listen(0, '127.0.0.1', () => r()));
  (config as any).mlServiceUrl = `http://127.0.0.1:${(ml.address() as any).port}`;
  const server = http.createServer(createApp());
  await new Promise<void>((r) => server.listen(0, '127.0.0.1', () => r()));
  const base = `http://127.0.0.1:${(server.address() as any).port}/api/demand-forecast`;

  let n = 0;
  const check = async (name: string, fn: () => Promise<void>) => { n++; try { await fn(); console.log(`[PASS] ${n}: ${name}`); } catch (e: any) { console.error(`[FAIL] ${n}: ${name}\n  ${e.message}`); process.exitCode = 1; } };
  const eq = (a: unknown, b: unknown, m = '') => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${m} expected ${JSON.stringify(b)} got ${JSON.stringify(a)}`); };
  const status = async (p: Promise<any>) => { try { const r = await p; return r.status; } catch (e: any) { return e.response?.status; } };
  const last = () => seen[seen.length - 1];

  await check('GET forecast without model_version: ML payload unchanged (exactly the 3 legacy keys)', async () => {
    seen.length = 0; await axios.get(`${base}?from=2025-07&to=2025-07`);
    eq(Object.keys(last().body).sort(), ['override_existing', 'recent_monthly_totals', 'target_months']);
  });
  await check('GET forecast with ?model_version=1.4.0 forwards only model_version (no driver_values)', async () => {
    seen.length = 0; const r = await axios.get(`${base}?from=2025-07&to=2025-07&model_version=1.4.0`);
    eq(last().body.model_version, '1.4.0'); eq('driver_values' in last().body, false); eq(r.data.model_version, '1.4.0');
  });
  await check('POST /predict without model_version/driver_values equals the legacy payload', async () => {
    seen.length = 0; await axios.post(`${base}/predict`, { from: '2025-07', to: '2025-07' });
    eq(Object.keys(last().body).sort(), ['override_existing', 'recent_monthly_totals', 'target_months']);
  });
  await check('POST /predict forwards model_version and driver_values exactly', async () => {
    seen.length = 0;
    const dv = [{ driver: 'fx_usd_lkr', month: '2024-06', value: 450 }, { driver: 'oni_anomaly', month: '2024-05', value: 1.2 }];
    const r = await axios.post(`${base}/predict`, { target_months: ['2025-07'], model_version: '1.4.0', driver_values: dv });
    eq(last().body.driver_values, dv); eq(last().body.model_version, '1.4.0'); eq(last().body.target_months, ['2025-07']);
    eq(r.data.meta.driver_values_forwarded, 2); eq(r.data.predictions[0].driver_inputs[0].status, 'user_scenario');
  });
  await check('POST /predict rejects malformed input with 400 and never calls the ML service', async () => {
    seen.length = 0;
    const bad: any[] = [
      { target_months: ['2025-07'], driver_values: [{ driver: 'rainfall', month: '2024-06', value: 5 }] },
      { target_months: ['2025-07'], driver_values: [{ driver: 'fx_usd_lkr', month: '2024/06', value: 5 }] },
      { target_months: ['2025-07'], driver_values: [{ driver: 'fx_usd_lkr', month: '2024-06', value: 'abc' }] },
      { target_months: ['2025-07'], driver_values: [{ driver: 'fx_usd_lkr', month: '2024-06', value: null }] },
      { target_months: ['2025-07'], driver_values: 'x' },
      { target_months: ['2025-07'], driver_values: Array.from({ length: 25 }, () => ({ driver: 'fx_usd_lkr', month: '2024-06', value: 1 })) },
      { target_months: ['2025-07'], model_version: 'latest' },
      { target_months: ['2025-07', '2025-07'] },
      { target_months: [] },
      { from: '2025-09', to: '2025-07' },
    ];
    for (const b of bad) eq(await status(axios.post(`${base}/predict`, b)), 400, JSON.stringify(b).slice(0, 80));
    eq(seen.length, 0, 'ML calls');
  });
  await check('ML 422 (future/invalid driver value, or non-driver model) is passed through with its detail', async () => {
    mlMode = 'reject';
    try { await axios.post(`${base}/predict`, { target_months: ['2025-07'], model_version: '1.4.0', driver_values: [{ driver: 'fx_usd_lkr', month: '2024-12', value: 300 }] }); throw new Error('expected 422'); }
    catch (e: any) { eq(e.response?.status, 422); if (!String(e.response.data.error).includes('would not be available')) throw new Error('detail lost'); }
    finally { mlMode = 'ok'; }
  });
  await check('GET /model and /metrics: default URL unchanged; ?model_version forwarded; bad version → 400', async () => {
    seen.length = 0; await axios.get(`${base}/model`); eq(last().url, '/api/ml/model');
    await axios.get(`${base}/metrics`); eq(last().url, '/api/ml/metrics');
    await axios.get(`${base}/model?model_version=1.4.0`); eq(last().url, '/api/ml/model?model_version=1.4.0');
    await axios.get(`${base}/metrics?model_version=1.4.0`); eq(last().url, '/api/ml/metrics?model_version=1.4.0');
    eq(await status(axios.get(`${base}/model?model_version=abc`)), 400);
  });
  await check('POST /explain passes group_shap (XGBoost-only scope) through unchanged', async () => {
    const r = await axios.post(`${base}/explain`, { prediction_id: 'pred_' + 'a'.repeat(32) });
    eq(r.data.components.xgboost.group_shap.scope, 'XGBoost component only (not the full ensemble)');
  });
  console.log(`\n${n} proxy checks run; exit code ${process.exitCode ?? 0}`);
  server.close(); ml.close();
}
main();
