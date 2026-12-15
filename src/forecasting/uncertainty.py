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
    validation_residuals: np.ndarray | None = None,
    gamma: float = 0.45,
) -> float:
    """
    Estime l'échelle d'erreur de prévision à 1 pas STRICTEMENT pré-test en combinant :
      - Les résidus hors échantillon du backtesting rolling-origin
      - Les résidus multi-pas de la fenêtre de Validation (normalisés par `h ** gamma`)
      - Un garde-fou empirique (quantiles conformes / RMS) évitant l'effondrement des intervalles
        lorsqu'un modèle sur-ajuste un profil saisonnier synthétique.
    Ne consulte jamais le jeu de Test final.
    """
    scales: list[float] = []

    if backtest_residuals is not None and len(backtest_residuals) >= 6:
        bt = np.asarray(backtest_residuals, dtype=float)
        bt = bt[np.isfinite(bt)]
        if len(bt) >= 6:
            bt_rms = float(np.sqrt(np.mean(bt ** 2)))
            bt_mad = float(1.4826 * np.median(np.abs(bt)))
            scales.append(0.6 * bt_rms + 0.4 * bt_mad)

    if validation_residuals is not None and len(validation_residuals) >= 3:
        vr = np.asarray(validation_residuals, dtype=float)
        mask_v = np.isfinite(vr)
        if int(mask_v.sum()) >= 3:
            h_idx = np.arange(1, len(vr) + 1, dtype=float)[mask_v]
            # Normaliser l'erreur à l'horizon h vers l'échelle à 1 pas
            norm_vr = vr[mask_v] / (h_idx ** gamma)
            v_rms = float(np.sqrt(np.mean(norm_vr ** 2)))
            v_q80 = float(np.quantile(np.abs(norm_vr), 0.80) / Z_80)
            scales.append(0.55 * v_rms + 0.45 * v_q80)

    ins = np.asarray(in_sample_residuals, dtype=float)
    ins = ins[np.isfinite(ins)]
    if len(ins) > 12:
        ins = ins[min(6, len(ins) // 5) :]
    ins_scale = 0.0
    if len(ins) >= 3:
        std_val = float(np.std(ins, ddof=1))
        mad_val = float(1.4826 * np.median(np.abs(ins - np.median(ins))))
        ins_scale = float(0.5 * std_val + 0.5 * mad_val) if mad_val > 1e-12 else std_val

    if not scales:
        return ins_scale

    # Prendre le maximum pondéré (évite qu'un backtest artificiellement plat sur profil répété écrase l'erreur de validation)
    pretest_scale = float(max(np.mean(scales), 0.80 * np.max(scales)))
    if ins_scale > 0:
        return float(max(pretest_scale, 0.50 * ins_scale))
    return pretest_scale


def compute_interval_width_pct(
    point_forecast: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
) -> float | None:
    """Calcule la largeur relative moyenne de l'intervalle `(upper - lower) / |point_forecast|` en %."""
    pf = np.asarray(point_forecast, dtype=float)
    lo = np.asarray(lower, dtype=float)
    hi = np.asarray(upper, dtype=float)
    mask = np.isfinite(pf) & np.isfinite(lo) & np.isfinite(hi) & (np.abs(pf) > 1e-6)
    if int(mask.sum()) == 0:
        return None
    return round(float(np.mean((hi[mask] - lo[mask]) / np.abs(pf[mask])) * 100.0), 1)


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
