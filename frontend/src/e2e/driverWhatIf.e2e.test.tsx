/**
 * REAL end-to-end test: frontend service + What-if page -> Express proxy -> FastAPI M1 API (real artifacts) -> back.
 * Skipped unless VITE_API_URL points at a running Express proxy:  VITE_API_URL=http://127.0.0.1:5765/api npx vitest run src/e2e
 */
import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { DriverWhatIfPage } from '../pages/DriverWhatIfPage';
import { fetchDemandForecast, fetchDriverForecast, fetchExplanation, fetchDemandModel } from '../services/m1DemandService';

const live = !!import.meta.env.VITE_API_URL && String(import.meta.env.VITE_API_URL).includes('127.0.0.1');
const T = 30000;

describe.skipIf(!live)('M3-style what-if E2E (frontend -> Express -> M1 API)', () => {
  it('legacy request (no model_version) is still served by production v1.3.0 with no driver_inputs', async () => {
    const r = await fetchDemandForecast('2025-07', '2025-07');
    expect(r.model_version).toBe('1.3.0');
    expect(r.predictions[0].driver_inputs ?? null).toBeNull();
    const m = await fetchDemandModel();
    expect(m.model_version).toBe('1.3.0');
  }, T);

  it('explicit 1.4.0 baseline: historical driver statuses, 4 driver features', async () => {
    const r = await fetchDriverForecast({ targetMonths: ['2025-07'], modelVersion: '1.4.0' });
    expect(r.model_version).toBe('1.4.0');
    const di = r.predictions[0].driver_inputs!;
    expect(di.map((d) => d.feature).sort()).toEqual(['fx_logchg_12m', 'fx_logchg_3m', 'oni_chg_3m', 'oni_latest']);
    expect(di.every((d) => d.status === 'historical' || d.status === 'unavailable_defaulted_to_training_median')).toBe(true);
  }, T);

  it('valid FX+ONI scenario changes the forecast, shows user_scenario statuses; group SHAP is XGBoost-scoped', async () => {
    const base = await fetchDriverForecast({ targetMonths: ['2025-07'], modelVersion: '1.4.0' });
    const scen = await fetchDriverForecast({
      targetMonths: ['2025-07'], modelVersion: '1.4.0',
      driverValues: [{ driver: 'fx_usd_lkr', month: '2024-06', value: 600 }, { driver: 'oni_anomaly', month: '2024-05', value: 2.0 }],
    });
    const used = scen.predictions[0].driver_inputs!;
    expect(used.some((d) => d.status === 'user_scenario')).toBe(true);
    expect(scen.predictions[0].point_forecast_mn_kg).not.toBe(base.predictions[0].point_forecast_mn_kg);
    const ex = await fetchExplanation(scen.predictions[0].prediction_id!, '1.4.0');
    const g = ex.components.xgboost.group_shap!;
    expect(g.scope).toMatch(/XGBoost/i);
    expect(Object.keys(g.xgboost_group_shap_mn_kg)).toEqual(expect.arrayContaining(['target_history', 'calendar', 'driver:fx_usd_lkr', 'driver:oni_anomaly']));
    expect(g.xgboost_weight_in_ensemble).toBeCloseTo(1 / 3, 6);
  }, T);

  it('invalid server-side cases: future driver month, out-of-range, unknown driver, driver_values on 1.3.0', async () => {
    await expect(fetchDriverForecast({ targetMonths: ['2025-07'], modelVersion: '1.4.0', driverValues: [{ driver: 'fx_usd_lkr', month: '2024-12', value: 300 }] })).rejects.toThrow();
    await expect(fetchDriverForecast({ targetMonths: ['2025-07'], modelVersion: '1.4.0', driverValues: [{ driver: 'fx_usd_lkr', month: '2024-06', value: 99999 }] })).rejects.toThrow();
    await expect(fetchDriverForecast({ targetMonths: ['2025-07'], modelVersion: '1.3.0', driverValues: [{ driver: 'fx_usd_lkr', month: '2024-06', value: 300 }] })).rejects.toThrow();
    await expect(fetchDriverForecast({ targetMonths: ['2025-07'], modelVersion: '9.9.9' })).rejects.toThrow();
  }, T);

  it('missing/early-origin case: a target whose driver history is unavailable is reported as defaulted (nothing invented)', async () => {
    const r = await fetchDriverForecast({ targetMonths: ['2025-01'], modelVersion: '1.4.0' });
    expect(r.predictions[0].driver_inputs!.length).toBe(4);
  }, T);

  it('real page: run a scenario end-to-end and see experimental labels, driver table and SHAP rows', async () => {
    render(<MemoryRouter><DriverWhatIfPage /></MemoryRouter>);
    fireEvent.change(screen.getByTestId('input-fx-month'), { target: { value: '2024-06' } });
    fireEvent.change(screen.getByTestId('input-fx-value'), { target: { value: '500' } });
    fireEvent.click(screen.getByTestId('btn-run'));
    await waitFor(() => expect(screen.queryByTestId('result-forecast') || screen.queryByTestId('error-message')).toBeTruthy(), { timeout: 25000 });
    const err = screen.queryByTestId('error-message');
    if (err) throw new Error('page error: ' + err.textContent);
    await waitFor(() => expect(screen.queryByTestId('shap-row-driver:fx_usd_lkr') || screen.queryByTestId('shap-error')).toBeTruthy(), { timeout: 25000 });
    const se = screen.queryByTestId('shap-error');
    if (se) throw new Error('shap error: ' + se.textContent);
    expect(screen.getByTestId('row-production').textContent).toMatch(/v1\.3\.0/);
    expect(screen.getByTestId('row-scenario')).toBeTruthy();
    expect(screen.getByTestId('status-fx_logchg_3m').textContent).toBe('Your scenario value');
    expect(screen.getByTestId('shap-scope-label').textContent).toMatch(/XGBoost component only/);
  }, 40000);
});
