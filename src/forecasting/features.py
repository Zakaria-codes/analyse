"""
Ingénierie de variables temporelles causales (zéro data leakage) — Mobility Insights.

Garantit que chaque variable construite pour un instant t utilise EXCLUSIVEMENT des observations
strictement antérieures (<= t - 1) ainsi que des variables calendaires connues à l'avance.
Les variables exogènes futures sont prévues causalement à partir du seul passé d'entraînement.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _causal_exog_forecast_1d(y_hist: np.ndarray, horizon: int) -> np.ndarray:
    """
    Projette causalement une série exogène sur `horizon` pas en utilisant un lissage exponentiel
    à tendance amortie (phi = 0.85) entraîné uniquement sur `y_hist`.
    """
    arr = np.asarray(y_hist, dtype=float)
    if len(arr) == 0:
        return np.zeros(horizon, dtype=float)
    if len(arr) < 4:
        return np.full(horizon, float(arr[-1]), dtype=float)

    alpha, beta, phi = 0.35, 0.15, 0.85
    level = float(arr[0])
    trend = float(arr[1] - arr[0])
    for val in arr[1:]:
        prev_level = level
        level = alpha * float(val) + (1.0 - alpha) * (prev_level + phi * trend)
        trend = beta * (level - prev_level) + (1.0 - beta) * phi * trend

    preds = np.empty(horizon, dtype=float)
    damp_sum = 0.0
    for h in range(1, horizon + 1):
        damp_sum += phi ** h
        preds[h - 1] = level + damp_sum * trend
    return preds


def forecast_exogenous_causally(
    exog_train_df: pd.DataFrame,
    future_dates: pd.DatetimeIndex,
) -> tuple[pd.DataFrame, dict[str, str]]:
    """
    Génère des valeurs futures causales pour chaque colonne exogène présente dans `exog_train_df`.
    Ne lit jamais aucune valeur future réelle (zéro fuite de données).
    """
    horizon = len(future_dates)
    if exog_train_df is None or exog_train_df.empty or horizon == 0:
        return pd.DataFrame({"date": future_dates}), {}

    exog_cols = [c for c in exog_train_df.columns if c != "date"]
    out = pd.DataFrame({"date": pd.to_datetime(future_dates)})
    assumptions: dict[str, str] = {}

    for col in exog_cols:
        hist = pd.to_numeric(exog_train_df[col], errors="coerce").dropna().to_numpy(dtype=float)
        if len(hist) == 0:
            continue
        out[col] = _causal_exog_forecast_1d(hist, horizon)
        assumptions[col] = (
            f"Projection exogène causale par lissage exponentiel à tendance amortie (φ = 0,85) "
            f"calibrée uniquement sur les {len(hist)} observations passées."
        )
    return out, assumptions


def build_single_step_feature_row(
    history_values: list[float] | np.ndarray,
    target_date: pd.Timestamp,
    start_date: pd.Timestamp,
    exog_row: dict[str, float] | None = None,
    frequency: str = "MS",
) -> dict[str, float]:
    """
    Construit le vecteur exact de caractéristiques causales pour prédire `target_date`
    à partir de `history_values` (qui se termine à t - 1).
    """
    hist = np.asarray(history_values, dtype=float)
    n = len(hist)
    last_val = float(hist[-1]) if n >= 1 else 0.0

    def _lag(k: int) -> float:
        return float(hist[-k]) if n >= k else last_val

    def _roll_mean(w: int) -> float:
        sub = hist[-min(w, n) :]
        return float(np.mean(sub)) if len(sub) > 0 else last_val

    def _roll_std(w: int) -> float:
        sub = hist[-min(w, n) :]
        return float(np.std(sub, ddof=1)) if len(sub) >= 2 else 0.0

    feats: dict[str, float] = {}
    if frequency == "MS":
        lags = (1, 2, 3, 6, 12)
        windows = (3, 6, 12)
        t_idx = float((target_date.year - start_date.year) * 12 + (target_date.month - start_date.month))
    else:
        lags = (1, 2, 3)
        windows = (3, 5)
        t_idx = float(target_date.year - start_date.year)

    for k in lags:
        feats[f"lag_{k}"] = _lag(k)
    for w in windows:
        feats[f"roll_mean_{w}"] = _roll_mean(w)
        feats[f"roll_std_{w}"] = _roll_std(w)

    # Indicateurs de croissance causaux (basés sur t-1 vs t-2 et t-1 vs t-13)
    lag1 = _lag(1)
    lag2 = _lag(2)
    feats["growth_1_lag1"] = (lag1 - lag2) / max(abs(lag2), 1e-6) if n >= 2 else 0.0
    if frequency == "MS":
        lag13 = _lag(13)
        feats["growth_yoy_lag1"] = (lag1 - lag13) / max(abs(lag13), 1e-6) if n >= 13 else 0.0
        # Encodage cyclique & variables calendaires
        m = float(target_date.month)
        feats["month_sin"] = float(np.sin(2.0 * np.pi * m / 12.0))
        feats["month_cos"] = float(np.cos(2.0 * np.pi * m / 12.0))
        feats["quarter"] = float((target_date.month - 1) // 3 + 1)
        feats["is_summer"] = 1.0 if target_date.month in (7, 8) else 0.0
        feats["is_year_end"] = 1.0 if target_date.month in (11, 12) else 0.0
        # Régime choc COVID-19 (historique uniquement : 0 dans le futur)
        feats["covid_regime"] = 1.0 if (pd.Timestamp("2020-03-01") <= target_date <= pd.Timestamp("2021-06-01")) else 0.0
    feats["trend_idx"] = t_idx

    if exog_row:
        for k, v in exog_row.items():
            if k != "date" and np.isfinite(v):
                feats[k] = float(v)

    return feats


def build_supervised_dataset(
    dates: pd.Series,
    values: pd.Series | np.ndarray,
    exog_df: pd.DataFrame | None = None,
    frequency: str = "MS",
    min_warmup: int | None = None,
) -> tuple[pd.DataFrame, np.ndarray, pd.DatetimeIndex]:
    """
    Transforme une série temporelle en matrice supervisée `(X_df, y, target_dates)`
    strictement causale (aucune fuite du futur : la ligne i prédit `values[i]` depuis `values[:i]`).
    """
    dt = pd.to_datetime(dates).reset_index(drop=True)
    y_arr = np.asarray(values, dtype=float)
    n = len(y_arr)
    warmup = min_warmup if min_warmup is not None else (12 if frequency == "MS" else 3)
    if n <= warmup + 2:
        return pd.DataFrame(), np.array([], dtype=float), pd.DatetimeIndex([])

    start_date = dt.iloc[0]
    exog_lookup: dict[pd.Timestamp, dict[str, float]] = {}
    if exog_df is not None and not exog_df.empty and "date" in exog_df.columns:
        ex_cols = [c for c in exog_df.columns if c != "date"]
        for row in exog_df.itertuples(index=False):
            d_key = pd.Timestamp(getattr(row, "date"))
            exog_lookup[d_key] = {c: float(getattr(row, c)) for c in ex_cols if pd.notna(getattr(row, c))}

    rows: list[dict[str, float]] = []
    targets: list[float] = []
    t_dates: list[pd.Timestamp] = []

    for i in range(warmup, n):
        d_i = pd.Timestamp(dt.iloc[i])
        feat_row = build_single_step_feature_row(
            history_values=y_arr[:i],
            target_date=d_i,
            start_date=start_date,
            exog_row=exog_lookup.get(d_i),
            frequency=frequency,
        )
        rows.append(feat_row)
        targets.append(float(y_arr[i]))
        t_dates.append(d_i)

    X_df = pd.DataFrame(rows).fillna(0.0)
    return X_df, np.asarray(targets, dtype=float), pd.DatetimeIndex(t_dates)
