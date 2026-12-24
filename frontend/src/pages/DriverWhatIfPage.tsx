/**
 * EXPERIMENTAL driver what-if page (M1 v1.4.0 candidate: FX + ONI features).
 * frontend/src/pages/DriverWhatIfPage.tsx
 *
 * Reference M1->M3 integration: sends optional FX / ONI scenario values through the Express proxy to the M1 API, shows the
 * driver values the model actually used (incl. unavailable/defaulted statuses) and the XGBoost group-level SHAP.
 * The production forecast (v1.3.0) is shown for context and is never altered by this page.
 */

import React, { useMemo, useState } from 'react';
import { M1Navbar } from '../components/m1/M1Navbar';
import { fetchDemandForecast, fetchDriverForecast, fetchExplanation } from '../services/m1DemandService';
import { DriverFeatureInfo, DriverValueInput, ExplainResponseLite, MonthForecast } from '../types/demandForecast';

export const EXPERIMENTAL_VERSION = '1.4.0';
const FX_LAG = 1;
const ONI_LAG = 2;

export function shiftMonth(month: string, delta: number): string {
  const [y, m] = month.split('-').map(Number);
  const idx = y * 12 + (m - 1) + delta;
  return `${Math.floor(idx / 12)}-${String((idx % 12) + 1).padStart(2, '0')}`;
}

/** Latest driver month that is available at the forecast origin (target - 12) given the publication lag. */
export function availabilityLimit(targetMonth: string, lag: number): string {
  return shiftMonth(targetMonth, -12 - lag);
}

const STATUS_LABEL: Record<string, string> = {
  historical: 'Historical value',
  user_scenario: 'Your scenario value',
  unavailable_defaulted_to_training_median: 'Unavailable - training median used',
};

const GROUP_LABEL = (g: string) =>
  g === 'driver:fx_usd_lkr' ? 'FX (LKR/USD) features' : g === 'driver:oni_anomaly' ? 'ONI (ENSO) features'
    : g === 'target_history' ? 'Target history features' : g === 'calendar' ? 'Calendar features' : g;

const TARGET_OPTIONS = Array.from({ length: 12 }, (_, i) => `2025-${String(i + 1).padStart(2, '0')}`);

interface Result {
  baseline: MonthForecast;
  scenario: MonthForecast | null;
  production: MonthForecast | null;
  explained: ExplainResponseLite | null;
  explainError: string | null;
  warnings: string[];
  modelVersion: string;
}

export function DriverWhatIfPage() {
  const [target, setTarget] = useState('2025-07');
  const [fxMonth, setFxMonth] = useState('');
  const [fxValue, setFxValue] = useState('');
  const [oniMonth, setOniMonth] = useState('');
  const [oniValue, setOniValue] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);

  const fxLimit = useMemo(() => availabilityLimit(target, FX_LAG), [target]);
  const oniLimit = useMemo(() => availabilityLimit(target, ONI_LAG), [target]);

  function buildDriverValues(): { values: DriverValueInput[]; problem: string | null } {
    const values: DriverValueInput[] = [];
    const add = (driver: 'fx_usd_lkr' | 'oni_anomaly', m: string, v: string, limit: string, label: string, min: number, max: number) => {
      if (!m && !v) return null;
      if (!m || v === '') return `${label}: enter both a month and a value (or leave both empty).`;
      const num = Number(v);
      if (!Number.isFinite(num)) return `${label}: the value must be a number.`;
      if (num < min || num > max) return `${label}: the value must be between ${min} and ${max}.`;
      if (m > limit) return `${label}: ${m} is not available at the forecast origin (latest usable month is ${limit}). Future driver values are not accepted.`;
      values.push({ driver, month: m, value: num });
      return null;
    };
    const p1 = add('fx_usd_lkr', fxMonth, fxValue, fxLimit, 'FX', 20, 2000);
    if (p1) return { values: [], problem: p1 };
    const p2 = add('oni_anomaly', oniMonth, oniValue, oniLimit, 'ONI', -4, 4);
    if (p2) return { values: [], problem: p2 };
    return { values, problem: null };
  }

  async function run() {
    setError(null);
    setResult(null);
    const { values, problem } = buildDriverValues();
    if (problem) { setError(problem); return; }
    setLoading(true);
    try {
      // Sequential on purpose: each forecast refits the ETS component (~5 s) and the legacy production call has a 10 s proxy timeout.
      const base = await fetchDriverForecast({ targetMonths: [target], modelVersion: EXPERIMENTAL_VERSION });
      const scen = values.length ? await fetchDriverForecast({ targetMonths: [target], modelVersion: EXPERIMENTAL_VERSION, driverValues: values }) : null;
      const prod = await fetchDemandForecast(target, target).catch(() => null);
      const shown = (scen ?? base).predictions[0];
      let explained: ExplainResponseLite | null = null;
      let explainError: string | null = null;
      if (shown.prediction_id) {
        try { explained = await fetchExplanation(shown.prediction_id, EXPERIMENTAL_VERSION); }
        catch (e: any) { explainError = e?.message ?? 'Explanation unavailable.'; }
      }
      setResult({
        baseline: base.predictions[0], scenario: scen ? scen.predictions[0] : null, production: prod ? prod.predictions[0] : null,
        explained, explainError, warnings: [...base.warnings, ...(scen?.warnings ?? [])], modelVersion: base.model_version,
      });
    } catch (e: any) {
      setError(e?.message ?? 'Request failed.');
    } finally {
      setLoading(false);
    }
  }

  const shown = result ? (result.scenario ?? result.baseline) : null;
  const driverInputs: DriverFeatureInfo[] = shown?.driver_inputs ?? [];
  const group = result?.explained?.components.xgboost.group_shap;
  const maxAbs = group ? Math.max(1e-9, ...Object.values(group.xgboost_group_shap_mn_kg).map(Math.abs)) : 1;
  const f = (n: number | null | undefined, d = 2) => (n === null || n === undefined ? 'n/a' : n.toFixed(d));

  return (
    <div className="min-h-screen bg-forest-950 text-white">
      <M1Navbar />
      <main className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        <h1 className="text-2xl font-semibold">Driver what-if (experimental)</h1>

        <div data-testid="banner-experimental" role="note" className="rounded-lg border border-amber-400/40 bg-amber-500/10 p-4 text-sm text-amber-100">
          <strong>Experimental model {EXPERIMENTAL_VERSION}, not the production model.</strong> Production remains v1.3.0 and is
          unchanged. In the backtest this candidate did not outperform v1.3.0, and it was evaluated on a synthetic monthly target,
          so these numbers illustrate how the driver features work and are not real-market forecasts.
        </div>

        <section className="rounded-lg border border-white/10 p-4 space-y-4" data-testid="scenario-form">
          <label className="block text-sm">Target month
            <select data-testid="input-target" className="ml-2 bg-forest-900 border border-white/20 rounded px-2 py-1" value={target}
              onChange={(e) => { setTarget(e.target.value); setFxMonth(''); setOniMonth(''); }}>
              {TARGET_OPTIONS.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </label>
          <p className="text-xs text-white/60" data-testid="hint-limits">
            Forecast origin {shiftMonth(target, -12)}. Latest usable FX month: {fxLimit}. Latest usable ONI month: {oniLimit}. Leave a pair empty to use the stored history.
          </p>
          <div className="grid sm:grid-cols-2 gap-4">
            <fieldset className="space-y-2">
              <legend className="text-sm font-medium">FX scenario (LKR per USD, monthly average)</legend>
              <input data-testid="input-fx-month" type="month" max={fxLimit} value={fxMonth} onChange={(e) => setFxMonth(e.target.value)}
                aria-label="FX month" className="bg-forest-900 border border-white/20 rounded px-2 py-1 w-full" />
              <input data-testid="input-fx-value" type="number" step="any" placeholder="e.g. 450" value={fxValue}
                onChange={(e) => setFxValue(e.target.value)} aria-label="FX value" className="bg-forest-900 border border-white/20 rounded px-2 py-1 w-full" />
            </fieldset>
            <fieldset className="space-y-2">
              <legend className="text-sm font-medium">ONI scenario (deg C anomaly)</legend>
              <input data-testid="input-oni-month" type="month" max={oniLimit} value={oniMonth} onChange={(e) => setOniMonth(e.target.value)}
                aria-label="ONI month" className="bg-forest-900 border border-white/20 rounded px-2 py-1 w-full" />
              <input data-testid="input-oni-value" type="number" step="any" placeholder="e.g. 1.2" value={oniValue}
                onChange={(e) => setOniValue(e.target.value)} aria-label="ONI value" className="bg-forest-900 border border-white/20 rounded px-2 py-1 w-full" />
            </fieldset>
          </div>
          <button data-testid="btn-run" onClick={run} disabled={loading}
            className="px-4 py-2 rounded bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-sm font-medium">
            {loading ? 'Running...' : 'Run what-if'}
          </button>
        </section>

        {error && <div data-testid="error-message" role="alert" className="rounded-lg border border-red-400/40 bg-red-500/10 p-3 text-sm text-red-100">{error}</div>}

        {result && shown && (
          <>
            <section data-testid="result-forecast" className="rounded-lg border border-white/10 p-4 space-y-2">
              <h2 className="font-medium">Forecast for {shown.target_month} (origin {shown.forecast_origin_month}) - model {result.modelVersion} (experimental)</h2>
              <table className="text-sm w-full">
                <thead><tr className="text-left text-white/60"><th>Case</th><th>Ensemble (mn kg)</th><th>XGBoost component (mn kg)</th></tr></thead>
                <tbody>
                  {!result.production && (
                    <tr data-testid="row-production-unavailable"><td colSpan={3}>Production v1.3.0 comparison unavailable right now.</td></tr>
                  )}
                  {result.production && (
                    <tr data-testid="row-production"><td>Production v1.3.0 (unchanged)</td><td>{f(result.production.point_forecast_mn_kg)}</td><td>{f(result.production.component_forecasts.xgboost_mn_kg)}</td></tr>
                  )}
                  <tr data-testid="row-baseline"><td>Candidate {EXPERIMENTAL_VERSION}, stored drivers</td><td>{f(result.baseline.point_forecast_mn_kg)}</td><td>{f(result.baseline.component_forecasts.xgboost_mn_kg)}</td></tr>
                  {result.scenario && (
                    <tr data-testid="row-scenario"><td>Candidate {EXPERIMENTAL_VERSION}, your scenario</td><td>{f(result.scenario.point_forecast_mn_kg)}</td><td>{f(result.scenario.component_forecasts.xgboost_mn_kg)}</td></tr>
                  )}
                </tbody>
              </table>
              {result.scenario && (
                <p data-testid="delta-scenario" className="text-sm">
                  Scenario effect on the candidate ensemble: {(result.scenario.point_forecast_mn_kg - result.baseline.point_forecast_mn_kg >= 0 ? '+' : '')}
                  {f(result.scenario.point_forecast_mn_kg - result.baseline.point_forecast_mn_kg, 3)} mn kg (only the XGBoost third of the ensemble depends on the drivers).
                </p>
              )}
            </section>

            <section data-testid="result-driver-inputs" className="rounded-lg border border-white/10 p-4">
              <h2 className="font-medium mb-2">Driver values actually used by the model</h2>
              <table className="text-sm w-full">
                <thead><tr className="text-left text-white/60"><th>Feature</th><th>Value</th><th>Status</th><th>Source months</th><th>Latest usable month</th></tr></thead>
                <tbody>
                  {driverInputs.map((d) => (
                    <tr key={d.feature} data-testid={`driver-row-${d.feature}`} data-status={d.status}>
                      <td>{d.feature}</td>
                      <td>{d.value === null ? 'n/a' : d.value.toFixed(4)}</td>
                      <td><span data-testid={`status-${d.feature}`}>{STATUS_LABEL[d.status] ?? d.status}</span></td>
                      <td>{d.source_values.map((s) => `${s.month}: ${s.value === null ? 'missing' : s.value.toFixed(3)} (${STATUS_LABEL[s.status] ?? s.status})`).join('; ')}</td>
                      <td>{d.availability_limit_month}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {driverInputs.some((d) => d.status === 'unavailable_defaulted_to_training_median') && (
                <p data-testid="note-defaulted" className="text-xs text-amber-200 mt-2">Some driver values were unavailable at the forecast origin; the training median was used. No value was invented.</p>
              )}
            </section>

            <section data-testid="result-shap" className="rounded-lg border border-white/10 p-4 space-y-2">
              <h2 className="font-medium">XGBoost component explanation (group-level SHAP)</h2>
              <p data-testid="shap-scope-label" className="text-xs text-amber-100">
                This explains the XGBoost component only (one third of the ensemble), not the complete model. It shows associations the
                model learned from a synthetic target, not causal effects of FX or ENSO on real tea exports.
              </p>
              {result.explainError && <p data-testid="shap-error" className="text-sm text-red-200">{result.explainError}</p>}
              {group && (
                <table className="text-sm w-full">
                  <thead><tr className="text-left text-white/60"><th>Feature group</th><th>XGBoost SHAP (mn kg)</th><th>Scaled to ensemble (mn kg)</th><th /></tr></thead>
                  <tbody>
                    {Object.entries(group.xgboost_group_shap_mn_kg).map(([g, v]) => (
                      <tr key={g} data-testid={`shap-row-${g}`}>
                        <td>{GROUP_LABEL(g)}</td><td>{v >= 0 ? '+' : ''}{v.toFixed(3)}</td>
                        <td>{group.ensemble_scaled_mn_kg[g] >= 0 ? '+' : ''}{group.ensemble_scaled_mn_kg[g].toFixed(3)}</td>
                        <td className="w-1/3"><div className={`h-2 rounded ${v >= 0 ? 'bg-emerald-400' : 'bg-rose-400'}`} style={{ width: `${(Math.abs(v) / maxAbs) * 100}%` }} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              {result.explained && (
                <p className="text-xs text-white/60">Base value {f(result.explained.components.xgboost.base_value_mn_kg)} mn kg + sum of SHAP = XGBoost component forecast {f(result.explained.components.xgboost.prediction_mn_kg)} mn kg.</p>
              )}
            </section>

            {result.warnings.length > 0 && (
              <section data-testid="result-warnings" className="rounded-lg border border-white/10 p-4 text-xs space-y-1">
                {Array.from(new Set(result.warnings)).map((w) => <p key={w}>{w}</p>)}
              </section>
            )}
          </>
        )}
      </main>
    </div>
  );
}
