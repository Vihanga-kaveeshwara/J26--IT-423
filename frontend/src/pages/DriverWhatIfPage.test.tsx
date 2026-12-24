/**
 * Tests for the experimental driver what-if page (v1.4.0 candidate): valid scenarios, invalid values, missing values,
 * defaulted statuses, XGBoost-only SHAP labelling and the unchanged v1.3.0 request path.
 */
import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { DriverWhatIfPage, availabilityLimit, shiftMonth } from './DriverWhatIfPage';
import * as svc from '../services/m1DemandService';

vi.mock('../services/m1DemandService', () => ({
  fetchDemandForecast: vi.fn(),
  fetchDriverForecast: vi.fn(),
  fetchExplanation: vi.fn(),
  fetchDemandModel: vi.fn(),
  fetchDemandMetrics: vi.fn(),
  DemandApiError: class extends Error {},
}));

const mk = (pt: number, inputs: any[] | null, id = 'pred_' + 'a'.repeat(32)) => ({
  success: true, model_version: '1.4.0', latest_actual_month: '2024-12', disclaimer: '', warnings: [], overrides_applied: [],
  predictions: [{
    target_month: '2025-07', forecast_origin_month: '2024-07', data_cutoff_used: '2024-12', horizon_months: 12,
    point_forecast_mn_kg: pt, uses_appended_data: false,
    interval_50: { lower_mn_kg: 1, upper_mn_kg: 2, width_mn_kg: 1, nominal_coverage_pct: 50 },
    interval_80: { lower_mn_kg: 1, upper_mn_kg: 2, width_mn_kg: 1, nominal_coverage_pct: 80 },
    component_forecasts: { seasonal_mean_3yr_mn_kg: 1, ets_mn_kg: 1, xgboost_mn_kg: pt }, prediction_id: id, driver_inputs: inputs,
  }],
});
const drv = (status: string, value: number | null = 0.1) => [
  { feature: 'fx_logchg_3m', driver: 'fx_usd_lkr', value, status, availability_limit_month: '2024-06', source_values: [{ month: '2024-06', value: 300, status }] },
];
const explainOk = {
  success: true, prediction_id: 'p', model_version: '1.4.0', point_forecast_mn_kg: 20,
  components: { xgboost: { scope: 's', base_value_mn_kg: 19, prediction_mn_kg: 20, feature_names: [], shap_values: [],
    group_shap: { scope: 'XGBoost component only', xgboost_group_shap_mn_kg: { target_history: 0.8, 'driver:fx_usd_lkr': 0.2 },
      xgboost_weight_in_ensemble: 1 / 3, ensemble_scaled_mn_kg: { target_history: 0.267, 'driver:fx_usd_lkr': 0.067 } } } },
};

const renderPage = () => render(<MemoryRouter><DriverWhatIfPage /></MemoryRouter>);
const set = (id: string, v: string) => fireEvent.change(screen.getByTestId(id), { target: { value: v } });

describe('DriverWhatIfPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (svc.fetchDemandForecast as any).mockResolvedValue(mk(20.5, null, 'pred_' + 'c'.repeat(32)));
    (svc.fetchExplanation as any).mockResolvedValue(explainOk);
  });

  it('helper maths: availability limits (origin = target-12, FX lag 1, ONI lag 2)', () => {
    expect(shiftMonth('2025-01', -1)).toBe('2024-12');
    expect(availabilityLimit('2025-07', 1)).toBe('2024-06');
    expect(availabilityLimit('2025-07', 2)).toBe('2024-05');
  });

  it('always shows the experimental / not-better / synthetic banner', () => {
    renderPage();
    const t = screen.getByTestId('banner-experimental').textContent!;
    expect(t).toMatch(/Experimental model 1\.4\.0/);
    expect(t).toMatch(/Production remains v1\.3\.0/);
    expect(t).toMatch(/did not outperform v1\.3\.0/);
    expect(t).toMatch(/synthetic/);
  });

  it('no scenario: only the baseline is requested, explicitly as 1.4.0 without driver_values; production v1.3.0 is requested via the legacy call', async () => {
    (svc.fetchDriverForecast as any).mockResolvedValue(mk(21, drv('historical')));
    renderPage();
    fireEvent.click(screen.getByTestId('btn-run'));
    await waitFor(() => expect(screen.getByTestId('result-forecast')).toBeTruthy());
    expect(svc.fetchDriverForecast).toHaveBeenCalledTimes(1);
    expect(svc.fetchDriverForecast).toHaveBeenCalledWith({ targetMonths: ['2025-07'], modelVersion: '1.4.0' });
    expect(svc.fetchDemandForecast).toHaveBeenCalledWith('2025-07', '2025-07'); // no model_version => served default
    expect(screen.getByTestId('row-production').textContent).toMatch(/Production v1\.3\.0/);
    expect(screen.queryByTestId('row-scenario')).toBeNull();
    expect(screen.getByTestId('status-fx_logchg_3m').textContent).toBe('Historical value');
  });

  it('valid FX+ONI scenario: forwards driver_values, shows scenario row, delta and user_scenario status', async () => {
    (svc.fetchDriverForecast as any).mockImplementation(async (p: any) =>
      p.driverValues ? mk(22, drv('user_scenario', 0.25)) : mk(21, drv('historical')));
    renderPage();
    set('input-fx-month', '2024-06'); set('input-fx-value', '450');
    set('input-oni-month', '2024-05'); set('input-oni-value', '1.2');
    fireEvent.click(screen.getByTestId('btn-run'));
    await waitFor(() => expect(screen.getByTestId('row-scenario')).toBeTruthy());
    expect(svc.fetchDriverForecast).toHaveBeenCalledWith({
      targetMonths: ['2025-07'], modelVersion: '1.4.0',
      driverValues: [{ driver: 'fx_usd_lkr', month: '2024-06', value: 450 }, { driver: 'oni_anomaly', month: '2024-05', value: 1.2 }],
    });
    expect(screen.getByTestId('delta-scenario').textContent).toMatch(/\+1\.000/);
    expect(screen.getByTestId('status-fx_logchg_3m').textContent).toBe('Your scenario value');
  });

  it('missing/unavailable driver: defaulted status and note are shown, nothing is invented', async () => {
    (svc.fetchDriverForecast as any).mockResolvedValue(mk(21, drv('unavailable_defaulted_to_training_median', 0.0)));
    renderPage();
    fireEvent.click(screen.getByTestId('btn-run'));
    await waitFor(() => expect(screen.getByTestId('result-driver-inputs')).toBeTruthy());
    expect(screen.getByTestId('status-fx_logchg_3m').textContent).toMatch(/Unavailable - training median used/);
    expect(screen.getByTestId('note-defaulted').textContent).toMatch(/No value was invented/);
  });

  it.each([
    ['half-filled pair', () => { set('input-fx-month', '2024-06'); }, /both a month and a value/],
    ['non-numeric value (number inputs sanitise it to empty)', () => { set('input-fx-month', '2024-06'); set('input-fx-value', 'abc'); }, /both a month and a value/],
    ['out-of-range FX', () => { set('input-fx-month', '2024-06'); set('input-fx-value', '5'); }, /between 20 and 2000/],
    ['out-of-range ONI', () => { set('input-oni-month', '2024-05'); set('input-oni-value', '9'); }, /between -4 and 4/],
    ['future month (after availability limit)', () => { set('input-fx-month', '2024-12'); set('input-fx-value', '300'); }, /not available at the forecast origin/],
  ])('invalid input (%s) is rejected client-side with no request', async (_n, fill, re) => {
    renderPage(); fill();
    fireEvent.click(screen.getByTestId('btn-run'));
    await waitFor(() => expect(screen.getByTestId('error-message').textContent).toMatch(re));
    expect(svc.fetchDriverForecast).not.toHaveBeenCalled();
  });

  it('server-side 422 is shown to the user and no stale result remains', async () => {
    (svc.fetchDriverForecast as any).mockRejectedValue(new Error('Driver value for 2024-12 would not be available at forecast origin'));
    renderPage();
    fireEvent.click(screen.getByTestId('btn-run'));
    await waitFor(() => expect(screen.getByTestId('error-message').textContent).toMatch(/would not be available/));
    expect(screen.queryByTestId('result-forecast')).toBeNull();
  });

  it('SHAP section: group-level rows and mandatory XGBoost-only / non-causal label; explanation requested for the shown prediction with version 1.4.0', async () => {
    (svc.fetchDriverForecast as any).mockResolvedValue(mk(21, drv('historical'), 'pred_' + 'b'.repeat(32)));
    renderPage();
    fireEvent.click(screen.getByTestId('btn-run'));
    await waitFor(() => expect(screen.getByTestId('shap-row-driver:fx_usd_lkr')).toBeTruthy());
    expect(svc.fetchExplanation).toHaveBeenCalledWith('pred_' + 'b'.repeat(32), '1.4.0');
    const label = screen.getByTestId('shap-scope-label').textContent!;
    expect(label).toMatch(/XGBoost component only/);
    expect(label).toMatch(/not the complete model/);
    expect(label).toMatch(/not causal/);
    expect(screen.getByTestId('shap-row-target_history').textContent).toMatch(/\+0\.800/);
  });

  it('explanation failure does not hide the forecast', async () => {
    (svc.fetchDriverForecast as any).mockResolvedValue(mk(21, drv('historical')));
    (svc.fetchExplanation as any).mockRejectedValue(new Error('explain down'));
    renderPage();
    fireEvent.click(screen.getByTestId('btn-run'));
    await waitFor(() => expect(screen.getByTestId('shap-error').textContent).toMatch(/explain down/));
    expect(screen.getByTestId('result-forecast')).toBeTruthy();
  });
});
