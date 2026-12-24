"""Paired forecast-comparison statistics: moving-block bootstrap, HAC Diebold-Mariano (HLN-corrected), effective sample size."""
from __future__ import annotations

import numpy as np

BLOCK = 12
N_BOOT = 10000


def block_indices(n: int, rng: np.random.Generator, block: int = BLOCK, n_boot: int = N_BOOT) -> np.ndarray:
    nblk = int(np.ceil(n / block))
    starts = rng.integers(0, n - block + 1, size=(n_boot, nblk))
    return (starts[:, :, None] + np.arange(block)).reshape(n_boot, -1)[:, :n]


def hac_dm(d: np.ndarray, lag: int = 11, h: int = 12) -> tuple[float, float]:
    from scipy import stats
    n = len(d); dc = d - d.mean(); g0 = float(dc @ dc) / n
    v = g0 + 2 * sum((1 - k / (lag + 1)) * float(dc[k:] @ dc[:-k]) / n for k in range(1, lag + 1))
    v = max(v, 1e-12)
    dm = d.mean() / np.sqrt(v / n)
    hln = dm * np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    return float(dm), float(2 * (1 - stats.t.cdf(abs(hln), n - 1)))


def effective_sample_size(d: np.ndarray, lag: int = 11) -> float:
    dc = d - d.mean(); n = len(d); g0 = float(dc @ dc) / n
    if g0 == 0: return float(n)
    rho = [float(dc[k:] @ dc[:-k]) / n / g0 for k in range(1, lag + 1)]
    return float(max(1.0, n / max(1.0, 1 + 2 * sum((1 - k / (lag + 1)) * r for k, r in enumerate(rho, 1)))))


def paired_compare(actual: np.ndarray, pred_base: np.ndarray, pred_new: np.ndarray, seed: int = 20261224) -> dict:
    """Negative differences = new is better. 95% moving-block bootstrap intervals for MAE and RMSE differences."""
    rng = np.random.default_rng(seed)
    ea, eb = pred_base - actual, pred_new - actual; n = len(actual); idx = block_indices(n, rng)
    out = {"n": int(n), "ess_mae_diff": effective_sample_size(np.abs(eb) - np.abs(ea))}
    for nm, fn in (("mae", lambda e: np.abs(e).mean(1)), ("rmse", lambda e: np.sqrt((e ** 2).mean(1)))):
        obs = float((fn(eb[None]) - fn(ea[None]))[0]); bs = fn(eb[idx]) - fn(ea[idx])
        lo, hi = np.percentile(bs, [2.5, 97.5])
        out[f"{nm}_diff"] = obs; out[f"{nm}_ci95"] = [float(lo), float(hi)]
    dm, p = hac_dm(np.abs(eb) - np.abs(ea))
    out["dm_stat"], out["dm_p_hln"] = dm, p
    out["wins_new"] = int((np.abs(eb) < np.abs(ea)).sum()); out["wins_base"] = int((np.abs(eb) > np.abs(ea)).sum())
    return out
