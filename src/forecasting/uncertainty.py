"""
Quantification de l'incertitude prédictive et sensibilité aux données reconstruites.

Calcule :
  - Intervalles de prévision à 80 % et 95 % calibrés sur résidus hors échantillon / en échantillon
    avec élargissement dépendant de l'horizon h
  - Couverture empirique des intervalles de prévision (PICP 80 % et PICP 95 %)
  - Analyse de sensibilité aux modes de fiabilité (Officiel seul vs Mixte vs Complet).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.forecasting.data_preparation import prepare_forecast_series
from src.forecasting.models import fit_and_forecast

Z_80 = 1.28155
Z_95 = 1.95996


def estimate_residual_scale(
    in_sample_residuals: np.ndarray,
    backtest_residuals: np.ndarray | None = None,
) -> float:
    """
    Estime l'échelle d'erreur de prévision à 1 pas en privilégiant les résidus hors échantillon
    du backtesting lorsqu'ils sont disponibles, avec garde-fou robuste (MAD) contre les chocs isolés.
    """
    src = (
        np.asarray(backtest_residuals, dtype=float)
        if (backtest_residuals is not None and len(backtest_residuals) >= 6)
        else np.asarray(in_sample_residuals, dtype=float)
    )
    src = src[np.isfinite(src)]
    if len(src) < 3:
        return 0.0

    # Éliminer les tout premiers points d'initialisation éventuels
    if len(src) > 12 and backtest_residuals is None:
        src = src[min(6, len(src) // 5) :]

    std_val = float(np.std(src, ddof=1))
    mad_val = float(1.4826 * np.median(np.abs(src - np.median(src))))
    # Combiner std et MAD pour éviter qu'un choc COVID unique fasse exploser l'intervalle ou qu'une zone plate le réduise à 0
    if mad_val > 1e-12:
        return float(0.5 * std_val + 0.5 * mad_val)
    return std_val


def compute_prediction_intervals(
    point_forecast: np.ndarray,
    sigma_1: float,
    model_key: str = "arima",
    allow_non_negative: bool = True,
) -> dict[str, np.ndarray]:
    """
    Calcule les bornes inférieures et supérieures à 80 % et 95 % avec croissance d'incertitude
    proportionnelle à l'horizon h (`h ** gamma`).
    """
    preds = np.asarray(point_forecast, dtype=float)
    h_idx = np.arange(1, len(preds) + 1, dtype=float)

    # Exposant d'élargissement d'incertitude adapté à la famille de modèle
    if model_key in ("naive", "seasonal_naive"):
        gamma = 0.50  # marche aléatoire : écart-type ~ sqrt(h)
    elif model_key in ("exponential_smoothing", "holt_winters", "arima", "sarima", "sarimax"):
        gamma = 0.45
    else:
        gamma = 0.42

    sigmas_h = sigma_1 * (h_idx ** gamma)
    lo_80 = preds - Z_80 * sigmas_h
    hi_80 = preds + Z_80 * sigmas_h
    lo_95 = preds - Z_95 * sigmas_h
    hi_95 = preds + Z_95 * sigmas_h

    if allow_non_negative:
        lo_80 = np.maximum(0.0, lo_80)
        lo_95 = np.maximum(0.0, lo_95)

    return {
        "lower_80": lo_80,
        "upper_80": hi_80,
        "lower_95": lo_95,
        "upper_95": hi_95,
        "sigma_h": sigmas_h,
    }


def compute_interval_coverage(
    y_true: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
) -> float | None:
    """Calcule la couverture empirique (PICP, %) des intervalles de prévision sur la période test."""
    yt = np.asarray(y_true, dtype=float)
    lo = np.asarray(lower, dtype=float)
    hi = np.asarray(upper, dtype=float)
    mask = np.isfinite(yt) & np.isfinite(lo) & np.isfinite(hi)
    if int(mask.sum()) == 0:
        return None
    covered = (yt[mask] >= lo[mask]) & (yt[mask] <= hi[mask])
    return round(float(np.mean(covered) * 100.0), 1)


def compute_forecast_reliability_sensitivity(
    df: pd.DataFrame,
    indicator_key: str,
    segment: str | None,
    zone: str | None,
    model_key: str,
    horizon: int,
    frequency: str = "MS",
    hyperparams: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, str]:
    """
    Mesure la sensibilité des prévisions à l'exclusion des données reconstruites/estimées
    en comparant les 3 modes de fiabilité :
      1. Officielles uniquement
      2. Officielles + Mixtes
      3. Toutes observations (incluant interpolées & estimées)
    """
    modes = [
        ("official_only", "1. Officielles uniquement"),
        ("official_and_mixed", "2. Officielles + Mixtes"),
        ("all_observations", "3. Toutes observations"),
    ]
    rows: list[dict[str, Any]] = []
    forecasts_by_mode: dict[str, np.ndarray] = {}

    for m_code, m_label in modes:
        prep = prepare_forecast_series(
            df,
            indicator_key=indicator_key,
            segment=segment,
            zone=zone,
            frequency=frequency,
            reliability_mode=m_code,
        )
        if not prep.is_eligible or prep.n_observed < 12:
            rows.append(
                {
                    "Mode de fiabilité": m_label,
                    "Obs. continues (n)": prep.n_observed,
                    "Part officielle (%)": prep.reliability.get("official_pct", 0.0),
                    "Modèle utilisé": "Non éligible (effectif insuffisant)",
                    "Prévision moyenne": np.nan,
                    "Fin d'horizon": np.nan,
                    "Écart vs Complet (%)": np.nan,
                }
            )
            continue

        eff_model = model_key if model_key in prep.eligible_models else "exponential_smoothing"
        res = fit_and_forecast(
            eff_model,
            prep.series_df["date"],
            prep.series_df["value"].to_numpy(dtype=float),
            horizon=horizon,
            frequency=frequency,
            exog_df=prep.exog_df,
            hyperparams=hyperparams if eff_model == model_key else None,
        )
        forecasts_by_mode[m_code] = res.point_forecast
        rows.append(
            {
                "Mode de fiabilité": m_label,
                "Obs. continues (n)": prep.n_observed,
                "Part officielle (%)": prep.reliability.get("official_pct", 0.0),
                "Modèle utilisé": res.model_label,
                "Prévision moyenne": round(float(np.mean(res.point_forecast)), 2),
                "Fin d'horizon": round(float(res.point_forecast[-1]), 2),
                "Écart vs Complet (%)": 0.0,
            }
        )

    out_df = pd.DataFrame(rows)
    if "all_observations" in forecasts_by_mode:
        ref_mean = float(np.mean(forecasts_by_mode["all_observations"]))
        for idx, m_code in enumerate(["official_only", "official_and_mixed", "all_observations"]):
            if m_code in forecasts_by_mode and abs(ref_mean) > 1e-12:
                m_mean = float(np.mean(forecasts_by_mode[m_code]))
                out_df.loc[idx, "Écart vs Complet (%)"] = round((m_mean - ref_mean) / abs(ref_mean) * 100.0, 2)

    if "official_only" not in forecasts_by_mode:
        summary = (
            "Série non prévisible en mode « Officielles uniquement » (effectif continu insuffisant) : "
            "les prévisions dépendent donc directement des données mixtes, interpolées ou estimées. "
            "Les intervalles de prévision ne quantifient pas l'erreur de reconstruction."
        )
    else:
        shift = float(out_df.loc[0, "Écart vs Complet (%)"])
        if abs(shift) >= 10.0:
            summary = (
                f"Forte sensibilité détectée : la prévision moyenne varie de {shift:+.1f} % "
                "lorsqu'on exclut les observations reconstruites/estimées."
            )
        else:
            summary = (
                f"Stabilité satisfaisante entre le périmètre officiel seul et complet "
                f"(écart moyen de {shift:+.1f} % sur l'horizon de {horizon} pas)."
            )

    return out_df, summary
