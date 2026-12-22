"""
Validation chronologique Train / Validation / Test intact et backtesting à origine glissante.

Garantit :
  - Zéro split aléatoire (respect absolu de l'ordre chronologique)
  - Tuning d'hyperparamètres exclusivement sur la fenêtre de Validation
  - Jeu de Test final strictement préservé jusqu'à l'évaluation finale
  - Backtesting rolling-origin (fenêtre expansive multi-origines)
  - Projections annuelles jusqu'en 2030 lorsque statistiquement justifiées.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.forecasting.data_preparation import PreparedForecastSeries
from src.forecasting.evaluation import (
    compute_exact_aggregate_ratio,
    compute_forecast_metrics,
    select_best_model,
)
from src.forecasting.models import MODEL_LABELS_FR, fit_and_forecast
from src.forecasting.uncertainty import (
    compute_interval_coverage,
    compute_interval_width_pct,
    compute_prediction_intervals,
    estimate_residual_scale,
)

# Horizons officiels évalués indépendamment (jamais substitués silencieusement par 12 mois)
MONTHLY_HORIZONS: tuple[int, ...] = (3, 6, 12, 24, 60)
ANNUAL_HORIZONS: tuple[int, ...] = (1, 2, 3, 5)

# Fenêtres historiques disjointes de référence IPC (reproductibilité d'audit)
IPC_REFERENCE_CUTOFFS_12M: tuple[str, ...] = (
    "2023-08-01",
    "2024-08-01",
    "2025-08-01",
    "2026-08-01",
)

# Seuils scientifiques documentés de la grille dynamique de qualification
QUALIFICATION_THRESHOLDS: dict[str, Any] = {
    "min_test_obs_ms": 6,
    "min_test_obs_ys": 3,
    "min_windows_ms_short": 3,      # H <= 12 mois : au moins 3 origines disjointes
    "min_windows_ms_long": 2,       # H in (24, 60) mois : au moins 2 origines
    "min_windows_ys": 2,            # Fréquence annuelle : au moins 2 origines
    "max_reconstructed_pct": 50.0,  # >= 50 % reconstruit -> Scénario rétrospectif conditionnel
    "max_reporting_lag_months": 18, # > 18 mois de retard -> origine décalée
    "robust_max_ratio_naive": 0.95, # Gain >= 5 % vs Naïf pour « résultats robustes »
    "reserve_max_ratio_naive": 1.00,# Doit battre strictement le Naïf (ratio < 1,00)
    "max_multi_period_ratio": 1.05, # Au-delà de 1,05 multi-origines -> instabilité bloquante
    "min_picp95_admissible": 75.0,  # Couverture empirique IC 95 % minimale
    "min_picp95_robust": 85.0,      # Couverture empirique IC 95 % sans réserve
    "max_ratio_std_robust": 0.25,   # Écart-type inter-fenêtres du ratio vs Naïf
    "max_bt_std_mase_robust": 0.35, # Écart-type inter-plis du MASE backtest
}


def chronological_train_val_test_split(n: int, frequency: str = "MS") -> tuple[int, int]:
    """
    Retourne `(train_end, val_end)` définissant 3 blocs strictement chronologiques non vides (MI-049) :
      - Train : `[0 : train_end]` (taille >= 2)
      - Validation : `[train_end : val_end]` (taille >= 1)
      - Test final intact : `[val_end : n]` (taille >= 1)
    """
    if n < 4:
        raise ValueError(f"Série trop courte pour un split Train/Validation/Test (n={n} < 4).")
    if frequency == "YS":
        test_len = max(1, min(3, n // 4))
        val_len = max(1, min(3, n // 4))
        val_end = min(n - 1, max(3, n - test_len))
        train_end = max(2, val_end - val_len)
        if train_end >= val_end:
            train_end = val_end - 1
        return int(train_end), int(val_end)

    if n >= 60:
        test_len = 12
        val_len = 12
    elif n >= 36:
        test_len = 6
        val_len = 6
    else:
        test_len = max(2, n // 5)
        val_len = max(2, n // 5)

    val_end = min(n - 1, max(4, n - test_len))
    train_end = max(2, val_end - val_len)
    if train_end >= val_end:
        train_end = val_end - 1
    return int(train_end), int(val_end)


def tune_model_on_validation(
    model_key: str,
    dates_tr: pd.Series,
    y_tr: np.ndarray,
    dates_val: pd.Series,
    y_val: np.ndarray,
    exog_df: pd.DataFrame | None,
    frequency: str = "MS",
    allow_non_negative: bool = True,
) -> tuple[dict[str, Any], dict[str, float | None], np.ndarray]:
    """
    Optimise les hyperparamètres d'un modèle EXCLUSIVEMENT sur le jeu de Validation.
    Ne consulte jamais le jeu de Test final.
    """
    grids: dict[str, list[dict[str, Any]]] = {
        "moving_average": [{"window": 3}, {"window": 6}, {"window": 12}],
        "arima": [{"order": (1, 1, 0)}, {"order": (2, 1, 0)}, {"order": (1, 1, 1)}, {"order": (1, 0, 1)}],
        "sarima": [{"use_seasonal_diff": True}, {"use_seasonal_diff": False}],
        "random_forest": [{"max_depth": 3, "n_estimators": 30}, {"max_depth": 5, "n_estimators": 35}],
        "xgboost": [{"learning_rate": 0.05, "max_depth": 2, "n_estimators": 40}, {"learning_rate": 0.08, "max_depth": 3, "n_estimators": 45}],
    }
    candidates = grids.get(model_key, [{}])
    horizon_val = len(y_val)
    season = 12 if frequency == "MS" else 1

    best_hp: dict[str, Any] = candidates[0]
    best_metrics: dict[str, float | None] = {}
    best_pred = np.zeros(horizon_val, dtype=float)
    best_loss = float("inf")

    for hp in candidates:
        res = fit_and_forecast(
            model_key,
            dates_tr,
            y_tr,
            horizon=horizon_val,
            frequency=frequency,
            exog_df=exog_df,
            hyperparams=hp,
            allow_non_negative=allow_non_negative,
        )
        met = compute_forecast_metrics(y_val, res.point_forecast, y_tr, season=season)
        loss = met["mae"] if met["mae"] is not None else float("inf")
        if loss < best_loss:
            best_loss = loss
            best_hp = res.hyperparams
            best_metrics = met
            best_pred = res.point_forecast

    return best_hp, best_metrics, best_pred


def run_rolling_origin_backtest(
    model_key: str,
    dates: pd.Series,
    y: np.ndarray,
    exog_df: pd.DataFrame | None,
    frequency: str = "MS",
    n_splits: int = 4,
    horizon: int = 6,
    hyperparams: dict[str, Any] | None = None,
    allow_non_negative: bool = True,
    align_to_year_end: bool = False,
    nest_tuning: bool = False,
) -> dict[str, Any]:
    """
    Exécute un backtesting à origine glissante (expanding window / TimeSeriesSplit)
    afin de mesurer la stabilité hors échantillon multi-origines et calibrer les résidus.
    - Lorsque `align_to_year_end=True`, aligne les coupures sur des fins d'année civile (décembre).
    - AUD-035 : lorsque `nest_tuning=True` et `hyperparams is None`, chaque pli calibre ses
      hyperparamètres STRICTEMENT sur son propre préfixe passé `y[:orig]` (zéro fuite des plis
      ultérieurs ou de la fenêtre Validation globale vers un pli antérieur).
    """
    n = len(y)
    season = 12 if frequency == "MS" else 1
    min_train = max(12 if frequency == "MS" else 4, n // 2)
    h_eff = max(2, min(horizon, max(2, (n - min_train) // max(1, n_splits))))

    if n - min_train < h_eff:
        return {
            "folds_df": pd.DataFrame(),
            "predictions_df": pd.DataFrame(),
            "mean_mase": None,
            "std_mase": None,
            "mean_mae": None,
            "residuals": np.array([], dtype=float),
            "residual_horizons": np.array([], dtype=float),
            "n_folds": 0,
            "year_end_aligned": False,
        }

    # Calculer jusqu'à `n_splits` origines régulièrement espacées (ou alignées sur décembre si demandé)
    max_origin = n - h_eff
    year_end_used = False
    if align_to_year_end and frequency == "MS":
        dt_series = pd.to_datetime(dates)
        dec_origins = [
            i for i in range(min_train, max_origin + 1)
            if dt_series.iloc[i - 1].month == 12
        ]
        if len(dec_origins) >= 2:
            pick = np.unique(np.linspace(0, len(dec_origins) - 1, num=min(n_splits, len(dec_origins)), dtype=int))
            origins = np.array([dec_origins[p] for p in pick], dtype=int)
            year_end_used = True
        else:
            origins = np.unique(np.linspace(min_train, max_origin, num=min(n_splits, max(1, max_origin - min_train + 1)), dtype=int))
    else:
        origins = np.unique(np.linspace(min_train, max_origin, num=min(n_splits, max(1, max_origin - min_train + 1)), dtype=int))

    fold_rows: list[dict[str, Any]] = []
    pred_frames: list[pd.DataFrame] = []
    all_resids: list[np.ndarray] = []
    all_resid_horizons: list[np.ndarray] = []

    for fold_idx, orig in enumerate(origins, start=1):
        d_tr = dates.iloc[:orig]
        y_tr = y[:orig]
        d_te = dates.iloc[orig : orig + h_eff]
        y_te = y[orig : orig + h_eff]

        # AUD-035 : découper les exogènes strictement jusqu'à la fin du préfixe du pli
        exog_fold = (
            exog_df[exog_df["date"] <= pd.Timestamp(d_tr.iloc[-1])].reset_index(drop=True)
            if (exog_df is not None and not exog_df.empty and "date" in exog_df.columns)
            else exog_df
        )

        # AUD-035 : si `nest_tuning=True` et aucun hyperparamètre pré-enregistré n'est imposé,
        # optimiser les hyperparamètres UNIQUEMENT sur un sous-split interne du préfixe `y_tr`
        fold_hp = hyperparams
        if fold_hp is None and nest_tuning:
            min_inner = 16 if frequency == "MS" else 7
            if len(y_tr) >= min_inner:
                inner_val_len = max(2, min(4 if frequency == "MS" else 2, len(y_tr) // 5))
                inner_cut = len(y_tr) - inner_val_len
                fold_hp, _, _ = tune_model_on_validation(
                    model_key,
                    d_tr.iloc[:inner_cut],
                    y_tr[:inner_cut],
                    d_tr.iloc[inner_cut:],
                    y_tr[inner_cut:],
                    exog_fold,
                    frequency=frequency,
                    allow_non_negative=allow_non_negative,
                )
            else:
                fold_hp = {}

        res = fit_and_forecast(
            model_key,
            d_tr,
            y_tr,
            horizon=len(y_te),
            frequency=frequency,
            exog_df=exog_fold,
            hyperparams=fold_hp,
            allow_non_negative=allow_non_negative,
        )
        met = compute_forecast_metrics(y_te, res.point_forecast, y_tr, season=season)
        all_resids.append(y_te - res.point_forecast)
        all_resid_horizons.append(np.arange(1, len(y_te) + 1, dtype=float))

        fold_rows.append(
            {
                "Fold": f"Origine {fold_idx}",
                "Fin Train": pd.Timestamp(d_tr.iloc[-1]).strftime("%Y-%m"),
                "Fenêtre Test": f"{pd.Timestamp(d_te.iloc[0]).strftime('%Y-%m')} → {pd.Timestamp(d_te.iloc[-1]).strftime('%Y-%m')}",
                "MAE": met["mae"],
                "RMSE": met["rmse"],
                "sMAPE (%)": met["smape"],
                "MASE": met["mase"],
            }
        )
        pred_frames.append(
            pd.DataFrame(
                {
                    "fold": f"Origine {fold_idx}",
                    "date": pd.to_datetime(d_te).to_numpy(),
                    "actual": y_te,
                    "predicted": res.point_forecast,
                }
            )
        )

    folds_df = pd.DataFrame(fold_rows)
    preds_df = pd.concat(pred_frames, ignore_index=True) if pred_frames else pd.DataFrame()
    resids_all = np.concatenate(all_resids) if all_resids else np.array([], dtype=float)
    horizons_all = np.concatenate(all_resid_horizons) if all_resid_horizons else np.array([], dtype=float)
    mase_vals = folds_df["MASE"].dropna()
    mae_vals = folds_df["MAE"].dropna()

    return {
        "folds_df": folds_df,
        "predictions_df": preds_df,
        "mean_mase": round(float(mase_vals.mean()), 3) if not mase_vals.empty else None,
        "std_mase": round(float(mase_vals.std(ddof=1)), 3) if len(mase_vals) >= 2 else 0.0,
        "mean_mae": round(float(mae_vals.mean()), 3) if not mae_vals.empty else None,
        "residuals": resids_all,
        "residual_horizons": horizons_all,
        "n_folds": int(len(folds_df)),
        "year_end_aligned": year_end_used,
    }


def build_annual_2030_projection(
    prepared: PreparedForecastSeries,
    best_model_key: str,
    best_hp: dict[str, Any],
    sigma_1: float,
    allow_non_negative: bool = True,
) -> pd.DataFrame:
    """
    Construit une projection annuelle jusqu'en 2030 lorsque statistiquement justifiée,
    en respectant strictement la nature Stock (`last`) vs Flux (`sum`) vs Taux/Indice (`mean`).
    """
    if not prepared.projection_2030_justified or prepared.series_df.empty:
        return pd.DataFrame()

    hist_df = prepared.series_df.copy()
    last_dt = pd.Timestamp(hist_df["date"].max())
    target_end = pd.Timestamp("2030-12-01")
    if prepared.frequency == "MS":
        months_to_2030 = (target_end.year - last_dt.year) * 12 + (target_end.month - last_dt.month)
        if months_to_2030 <= 0:
            return pd.DataFrame()
        res = fit_and_forecast(
            best_model_key,
            hist_df["date"],
            hist_df["value"].to_numpy(dtype=float),
            horizon=months_to_2030,
            frequency="MS",
            exog_df=prepared.exog_df,
            hyperparams=best_hp,
            allow_non_negative=allow_non_negative,
        )
        pis = compute_prediction_intervals(res.point_forecast, sigma_1, model_key=best_model_key, allow_non_negative=allow_non_negative)
        fut_dates = pd.DatetimeIndex([last_dt + pd.DateOffset(months=h + 1) for h in range(months_to_2030)])
        fut_df = pd.DataFrame(
            {
                "date": fut_dates,
                "value": res.point_forecast,
                "lower_80": pis["lower_80"],
                "upper_80": pis["upper_80"],
                "lower_95": pis["lower_95"],
                "upper_95": pis["upper_95"],
                "type": "Projection",
            }
        )
    else:
        years_to_2030 = 2030 - last_dt.year
        if years_to_2030 <= 0:
            return pd.DataFrame()
        res = fit_and_forecast(
            best_model_key,
            hist_df["date"],
            hist_df["value"].to_numpy(dtype=float),
            horizon=years_to_2030,
            frequency="YS",
            exog_df=prepared.exog_df,
            hyperparams=best_hp,
            allow_non_negative=allow_non_negative,
        )
        pis = compute_prediction_intervals(res.point_forecast, sigma_1, model_key=best_model_key, allow_non_negative=allow_non_negative)
        fut_dates = pd.DatetimeIndex([last_dt + pd.DateOffset(years=h + 1) for h in range(years_to_2030)])
        fut_df = pd.DataFrame(
            {
                "date": fut_dates,
                "value": res.point_forecast,
                "lower_80": pis["lower_80"],
                "upper_80": pis["upper_80"],
                "lower_95": pis["lower_95"],
                "upper_95": pis["upper_95"],
                "type": "Projection",
            }
        )

    hist_part = hist_df[["date", "value"]].copy()
    hist_part["lower_80"] = hist_part["value"]
    hist_part["upper_80"] = hist_part["value"]
    hist_part["lower_95"] = hist_part["value"]
    hist_part["upper_95"] = hist_part["value"]
    hist_part["type"] = "Historique"

    combined = pd.concat([hist_part, fut_df], ignore_index=True)
    combined["Annee"] = combined["date"].dt.year

    # Agrégation annuelle stricte selon la nature : flux additif vs débit journalier (MI-003) vs stock (MI-004)
    from src.indicator_registry import get_indicator_spec

    spec = get_indicator_spec(prepared.indicator_key)
    is_daily_rate = spec.stock_or_flow == "flux" and spec.valid_aggregation == "mean"
    is_additive_flow = spec.stock_or_flow == "flux" and spec.valid_aggregation == "sum"
    is_stock = spec.stock_or_flow == "stock" or spec.valid_aggregation == "last"

    def _agg_series_col(g_df: pd.DataFrame, col: str) -> float:
        g_sorted = g_df.sort_values("date")
        vals = pd.to_numeric(g_sorted[col], errors="coerce")
        if is_stock:
            valid_vals = vals.dropna()
            return float(valid_vals.iloc[-1]) if not valid_vals.empty else float("nan")
        if is_daily_rate:
            days = pd.to_datetime(g_sorted["date"]).dt.days_in_month.astype(float)
            mask = vals.notna() & days.notna() & (days > 0)
            if not mask.any():
                return float("nan")
            return float(np.sum(vals[mask] * days[mask]) / np.sum(days[mask]))
        if is_additive_flow:
            return float(vals.sum())
        return float(vals.mean())

    # MI-052 : simulations jointes corrélées (AR(1) rho=0.7 sur résidus mensuels) pour bornes annuelles
    # lorsque des mois projetés sont agrégés en cumul ou moyenne pondérée annuelle
    rng_annual = np.random.default_rng(2025)
    n_sim = 500
    fut_mask_all = combined["type"] == "Projection"
    sim_paths = None
    if prepared.frequency == "MS" and fut_mask_all.any() and (is_additive_flow or is_daily_rate):
        n_fut = int(fut_mask_all.sum())
        fut_slice = combined.loc[fut_mask_all].sort_values("date")
        # Reconstituer les demi-largeurs 95% marginales par horizon
        half_95 = np.maximum(
            0.0,
            (fut_slice["upper_95"].to_numpy(dtype=float) - fut_slice["lower_95"].to_numpy(dtype=float)) / 2.0,
        )
        sd_h = half_95 / 1.959963984540054
        rho = 0.70
        z = np.zeros((n_sim, n_fut), dtype=float)
        eps = rng_annual.standard_normal((n_sim, n_fut))
        for t in range(n_fut):
            z[:, t] = eps[:, t] if t == 0 else (rho * z[:, t - 1] + np.sqrt(1.0 - rho ** 2) * eps[:, t])
        pt = fut_slice["value"].to_numpy(dtype=float)
        sim_fut = pt[None, :] + z * sd_h[None, :]
        if allow_non_negative:
            sim_fut = np.maximum(0.0, sim_fut)
        sim_paths = pd.DataFrame(sim_fut.T, index=fut_slice.index)

    rows = []
    for yr, g in combined.sort_values("date").groupby("Annee", sort=True):
        # Ne pas afficher une année historique incomplète en flux additif si < 12 mois
        if prepared.frequency == "MS" and is_additive_flow and len(g) < 12:
            continue
        is_proj = "Projection" in g["type"].values
        val = _agg_series_col(g, "value")
        if is_proj and sim_paths is not None and (g["type"] == "Projection").any():
            days_g = pd.to_datetime(g["date"]).dt.days_in_month.to_numpy(dtype=float)
            ann_sims = np.zeros(n_sim, dtype=float)
            for idx_row, row_g in g.iterrows():
                w_row = float(pd.Timestamp(row_g["date"]).days_in_month) if is_daily_rate else 1.0
                if row_g["type"] == "Projection" and idx_row in sim_paths.index:
                    ann_sims += sim_paths.loc[idx_row].to_numpy(dtype=float) * w_row
                else:
                    ann_sims += float(row_g["value"]) * w_row
            if is_daily_rate and float(np.sum(days_g)) > 0:
                ann_sims = ann_sims / float(np.sum(days_g))
            lo80 = float(np.quantile(ann_sims, 0.10))
            hi80 = float(np.quantile(ann_sims, 0.90))
            lo95 = float(np.quantile(ann_sims, 0.025))
            hi95 = float(np.quantile(ann_sims, 0.975))
            interval_basis = "Simulation jointe corrélée (heuristique, ρ=0,70)"
        elif is_proj:
            lo80 = _agg_series_col(g, "lower_80")
            hi80 = _agg_series_col(g, "upper_80")
            lo95 = _agg_series_col(g, "lower_95")
            hi95 = _agg_series_col(g, "upper_95")
            interval_basis = "Fin de période / moyenne (heuristique)"
        else:
            lo80 = hi80 = lo95 = hi95 = val
            interval_basis = "Historique (sans intervalle prédictif)"

        rows.append(
            {
                "Année": int(yr),
                "Statut": "Projection (conditionnelle)" if is_proj else "Historique",
                "Valeur annuelle": round(val, 2),
                "IC 80 % bas": round(lo80, 2),
                "IC 80 % haut": round(hi80, 2),
                "IC 95 % bas": round(lo95, 2),
                "IC 95 % haut": round(hi95, 2),
                "Base intervalles": interval_basis,
            }
        )
    return pd.DataFrame(rows)


def run_full_forecasting_pipeline(
    prepared: PreparedForecastSeries,
    horizon: int = 12,
    selected_models: list[str] | None = None,
    allow_non_negative: bool = True,
) -> dict[str, Any]:
    """
    Exécute le pipeline complet :
      1. Split chronologique Train / Validation / Test intact
      2. Tuning sur Validation pour chaque modèle éligible
      3. Backtesting rolling-origin sur Train + Validation
      4. Évaluation finale sur le jeu de Test intact (MAE, RMSE, MAPE, sMAPE, MASE, R², PICP 80/95)
      5. Sélection automatique du meilleur modèle sur Validation + stabilité
      6. Ré-entraînement sur tout l'historique et génération des prévisions futures + IC 80/95 % + 2030.
    """
    if not prepared.is_eligible:
        return {"success": False, "message": prepared.ineligibility_reason}

    sdf = prepared.series_df.sort_values("date").reset_index(drop=True)
    dates = sdf["date"]
    y = sdf["value"].to_numpy(dtype=float)
    n = len(y)
    season = 12 if prepared.frequency == "MS" else 1

    models_to_run = [m for m in (selected_models or prepared.eligible_models) if m in prepared.eligible_models]
    if not models_to_run:
        models_to_run = ["naive"]

    train_end, val_end = chronological_train_val_test_split(n, frequency=prepared.frequency)
    d_tr, y_tr = dates.iloc[:train_end], y[:train_end]
    d_val, y_val = dates.iloc[train_end:val_end], y[train_end:val_end]
    d_tv, y_tv = dates.iloc[:val_end], y[:val_end]
    d_te, y_te = dates.iloc[val_end:], y[val_end:]

    reconstructed_pct = float(
        prepared.seasonality_audit.get(
            "reconstructed_pct",
            max(0.0, 100.0 - float(prepared.reliability.get("official_pct", 0.0))),
        )
    )
    align_year_end = bool(prepared.frequency == "MS" and reconstructed_pct >= 50.0)

    comp_rows: list[dict[str, Any]] = []
    model_artifacts: dict[str, dict[str, Any]] = {}

    for m_key in models_to_run:
        # 1. Tuning sur Validation uniquement
        best_hp, val_met, val_pred = tune_model_on_validation(
            m_key, d_tr, y_tr, d_val, y_val, prepared.exog_df, frequency=prepared.frequency, allow_non_negative=allow_non_negative
        )
        val_residuals = y_val - val_pred

        # 2. Backtesting rolling-origin strictement imbriqué sur Train + Validation (AUD-035 :
        #    chaque pli optimise ses hyperparamètres sur son propre préfixe, sans hériter de `best_hp` choisi sur Validation ultérieure)
        bt = run_rolling_origin_backtest(
            m_key,
            d_tv,
            y_tv,
            prepared.exog_df,
            frequency=prepared.frequency,
            n_splits=4,
            horizon=min(6, max(2, len(y_val))),
            hyperparams=None,
            allow_non_negative=allow_non_negative,
            align_to_year_end=align_year_end,
            nest_tuning=True,
        )

        # MI-043 & AUD-035 : Couverture pré-test sur la fenêtre Validation calibrée STRICTEMENT sur Train uniquement
        # (backtest imbriqué sur Train seul, zéro fuite de y_val ni dans les résidus ni dans les hyperparamètres)
        tr_fit = fit_and_forecast(
            m_key,
            d_tr,
            y_tr,
            horizon=len(y_val),
            frequency=prepared.frequency,
            exog_df=prepared.exog_df,
            hyperparams=best_hp,
            allow_non_negative=allow_non_negative,
        )
        bt_train_only = run_rolling_origin_backtest(
            m_key,
            d_tr,
            y_tr,
            prepared.exog_df,
            frequency=prepared.frequency,
            n_splits=3,
            horizon=min(4, max(1, len(y_val))),
            hyperparams=None,
            allow_non_negative=allow_non_negative,
            align_to_year_end=align_year_end,
            nest_tuning=True,
        )
        sigma_val_check = estimate_residual_scale(tr_fit.residuals_in_sample, bt_train_only["residuals"])
        val_pis_check = compute_prediction_intervals(val_pred, sigma_val_check, model_key=m_key, allow_non_negative=allow_non_negative)
        val_picp_80 = compute_interval_coverage(y_val, val_pis_check["lower_80"], val_pis_check["upper_80"])

        # 3. Évaluation finale sur le jeu Test intact (entraîné sur Train + Validation)
        #    Calibration d'incertitude conforme / heuristique STRICTEMENT pré-test
        #    (figée face à toute perturbation de y_te — AUD-040)
        te_res = fit_and_forecast(
            m_key,
            d_tv,
            y_tv,
            horizon=len(y_te),
            frequency=prepared.frequency,
            exog_df=prepared.exog_df,
            hyperparams=best_hp,
            allow_non_negative=allow_non_negative,
        )
        cal_resids_pretest = (
            np.concatenate([bt["residuals"], val_residuals])
            if len(bt["residuals"]) > 0
            else val_residuals.copy()
        )
        cal_horizons_pretest = (
            np.concatenate([bt["residual_horizons"], np.arange(1, len(val_residuals) + 1, dtype=float)])
            if len(bt["residual_horizons"]) > 0
            else np.arange(1, len(val_residuals) + 1, dtype=float)
        )
        sigma_pretest = estimate_residual_scale(te_res.residuals_in_sample, bt["residuals"], validation_residuals=val_residuals)
        te_pis = compute_prediction_intervals(
            te_res.point_forecast,
            sigma_pretest,
            model_key=m_key,
            allow_non_negative=allow_non_negative,
            calibration_residuals=cal_resids_pretest,
            calibration_horizons=cal_horizons_pretest,
            reconstructed_pct=reconstructed_pct,
        )
        te_met = compute_forecast_metrics(
            y_te,
            te_res.point_forecast,
            y_tv,
            season=season,
            lower_80=te_pis["lower_80"],
            upper_80=te_pis["upper_80"],
            lower_95=te_pis["lower_95"],
            upper_95=te_pis["upper_95"],
        )
        te_width_80 = compute_interval_width_pct(te_res.point_forecast, te_pis["lower_80"], te_pis["upper_80"])
        te_width_95 = compute_interval_width_pct(te_res.point_forecast, te_pis["lower_95"], te_pis["upper_95"])

        # 4. Ré-entraînement complet de production sur 100 % de l'historique (incluant la fenêtre de test)
        #    AUD-040 : distinguer explicitement `sigma_pretest` (figée pré-test) de `sigma_fut` (ré-ajustement production)
        full_res = fit_and_forecast(
            m_key,
            dates,
            y,
            horizon=horizon,
            frequency=prepared.frequency,
            exog_df=prepared.exog_df,
            hyperparams=best_hp,
            allow_non_negative=allow_non_negative,
        )
        sigma_fut = estimate_residual_scale(full_res.residuals_in_sample, bt["residuals"], validation_residuals=val_residuals)
        fut_pis = compute_prediction_intervals(
            full_res.point_forecast,
            sigma_fut,
            model_key=m_key,
            allow_non_negative=allow_non_negative,
            calibration_residuals=cal_resids_pretest,
            calibration_horizons=cal_horizons_pretest,
            reconstructed_pct=reconstructed_pct,
        )
        iv_meta = dict(te_pis.get("interval_meta", {}))
        iv_meta.update(
            {
                "empirical_picp_80": te_met.get("picp_80"),
                "empirical_picp_95": te_met.get("picp_95"),
                "evaluation_sample_size": int(len(y_te)),
                "mean_width_80": te_met.get("mean_width_80"),
                "mean_width_95": te_met.get("mean_width_95"),
                "rel_width_80_pct": te_width_80,
                "rel_width_95_pct": te_width_95,
                "calibration_basis": te_pis.get("calibration_basis", ""),
            }
        )

        last_dt = pd.Timestamp(dates.iloc[-1])
        offset = pd.DateOffset(months=1) if prepared.frequency == "MS" else pd.DateOffset(years=1)
        fut_dates = pd.DatetimeIndex([last_dt + offset * (h + 1) for h in range(horizon)])

        future_df = pd.DataFrame(
            {
                "date": fut_dates,
                "forecast": full_res.point_forecast,
                "lower_80": fut_pis["lower_80"],
                "upper_80": fut_pis["upper_80"],
                "lower_95": fut_pis["lower_95"],
                "upper_95": fut_pis["upper_95"],
            }
        )
        val_df = pd.DataFrame(
            {
                "date": pd.to_datetime(d_val).to_numpy(),
                "actual": y_val,
                "predicted": val_pred,
            }
        )
        test_df = pd.DataFrame(
            {
                "date": pd.to_datetime(d_te).to_numpy(),
                "actual": y_te,
                "predicted": te_res.point_forecast,
                "lower_80": te_pis["lower_80"],
                "upper_80": te_pis["upper_80"],
                "lower_95": te_pis["lower_95"],
                "upper_95": te_pis["upper_95"],
                "residual": y_te - te_res.point_forecast,
            }
        )

        model_artifacts[m_key] = {
            "model_key": m_key,
            "model_label": MODEL_LABELS_FR.get(m_key, m_key),
            "hyperparams": best_hp,
            "val_metrics": val_met,
            "test_metrics": te_met,
            "backtest": bt,
            "val_df": val_df,
            "test_df": test_df,
            "future_df": future_df,
            "sigma_pretest": sigma_pretest,
            "sigma_fut": sigma_fut,
            "sigma_fut_basis": f"Ré-ajustement production sur 100 % de l'historique jusqu'à {pd.Timestamp(dates.iloc[-1]).strftime('%Y-%m')} + résidus backtest/validation",
            "interval_meta": iv_meta,
            "exog_assumptions": full_res.exog_assumptions,
            "backend": full_res.backend,
        }

        comp_rows.append(
            {
                "model_key": m_key,
                "Modèle": MODEL_LABELS_FR.get(m_key, m_key),
                "Val MAE": val_met["mae"],
                "Val sMAPE (%)": val_met["smape"],
                "Val MASE": val_met["mase"],
                "Val Couv. IC 80 %": val_picp_80,
                "Backtest MASE": bt["mean_mase"],
                "Backtest std MASE": bt["std_mase"],
                "Test MAE": te_met["mae"],
                "Test RMSE": te_met["rmse"],
                "Test Biais": te_met.get("bias"),
                "Test MAPE (%)": te_met["mape"],
                "Test sMAPE (%)": te_met["smape"],
                "Test MASE": te_met["mase"],
                "Test R² (compl.)": te_met["r2"],
                "Couv. IC 80 %": te_met["picp_80"],
                "Couv. IC 95 %": te_met["picp_95"],
                "Larg. IC 80 % (%)": te_width_80,
                "Larg. IC 95 % (%)": te_width_95,
                "Base intervalles": te_pis.get("calibration_basis", ""),
            }
        )

    comparison_df = pd.DataFrame(comp_rows)

    # MI-050 & Phase 5 : calculer les ratios directs MAE sur les MÊMES dates de Test à partir des
    # erreurs absolues NON ARRONDIES (`|y_te - y_pred|`), jamais depuis des MAE déjà arrondis.
    if "naive" in model_artifacts:
        naive_te_abs = np.abs(model_artifacts["naive"]["test_df"]["residual"].to_numpy(dtype=float))
    else:
        nv_fit = fit_and_forecast("naive", d_tv, y_tv, horizon=len(y_te), frequency=prepared.frequency, allow_non_negative=allow_non_negative)
        naive_te_abs = np.abs(y_te - nv_fit.point_forecast)

    snaive_te_abs = None
    if prepared.frequency == "MS":
        if "seasonal_naive" in model_artifacts:
            snaive_te_abs = np.abs(model_artifacts["seasonal_naive"]["test_df"]["residual"].to_numpy(dtype=float))
        elif len(y_tv) >= 12:
            sn_fit = fit_and_forecast("seasonal_naive", d_tv, y_tv, horizon=len(y_te), frequency=prepared.frequency, allow_non_negative=allow_non_negative)
            snaive_te_abs = np.abs(y_te - sn_fit.point_forecast)

    ratios_naive_exact: list[float] = []
    ratios_snaive_exact: list[float] = []
    for m_key in comparison_df["model_key"]:
        m_abs = np.abs(model_artifacts[m_key]["test_df"]["residual"].to_numpy(dtype=float))
        rn = compute_exact_aggregate_ratio(m_abs, naive_te_abs)
        rsn = compute_exact_aggregate_ratio(m_abs, snaive_te_abs) if snaive_te_abs is not None else None
        model_artifacts[m_key]["test_metrics"]["ratio_vs_naive_raw"] = rn
        model_artifacts[m_key]["test_metrics"]["ratio_vs_snaive_raw"] = rsn
        ratios_naive_exact.append(round(rn, 3) if rn is not None else np.nan)
        ratios_snaive_exact.append(round(rsn, 3) if rsn is not None else np.nan)

    comparison_df["Ratio MAE vs Naïf (Test)"] = ratios_naive_exact
    comparison_df["Ratio MAE vs Naïf Sais. (Test)"] = ratios_snaive_exact

    best_key, rationale_fr = select_best_model(comparison_df, reconstructed_pct=reconstructed_pct)
    best_art = model_artifacts[best_key]

    # AUD-034 : détecter si validation et test partagent la même enveloppe annuelle sur série reconstruite
    val_years = set(pd.to_datetime(d_val).dt.year.tolist())
    test_years = set(pd.to_datetime(d_te).dt.year.tolist())
    shared_envelope = bool(reconstructed_pct >= 50.0 and prepared.frequency == "MS" and bool(val_years & test_years))

    # MI-044 & AUD-034 : générer un texte vintage_audit strictement fidèle aux dates et au statut réels
    bt_aligned = bool(best_art["backtest"].get("year_end_aligned", False))
    bt_fallback = bool(best_art["backtest"].get("fallback_short_history", False))
    if reconstructed_pct < 5.0:
        eval_regime = "Évaluation sur relevés mensuels étiquetés officiels (sans désagrégation annuelle détectée)"
        alignment_label = "Non requis (relevés mensuels directs)"
    elif bt_aligned and not bt_fallback:
        eval_regime = (
            "Scénario rétrospectif conditionnel (historique majoritairement reconstruit/désagrégé ; "
            "coupures backtesting alignées sur fins d'année civile pour limiter la fuite intra-annuelle — "
            "non assimilable à une validation temps réel sans millésimes as-of)"
        )
        alignment_label = "Oui (coupures backtesting alignées sur décembre)"
    else:
        eval_regime = (
            "Scénario rétrospectif conditionnel sur historique court ou reconstruit/estimé "
            "(coupures de backtesting non alignées sur fin d'année en raison de la longueur disponible ; "
            "résultats indicatifs uniquement, non assimilables à une validation temps réel)"
        )
        alignment_label = "Non (repli historique court / série non alignée fin d'année)"
    if shared_envelope:
        eval_regime += (
            f" · Attention (AUD-034) : Validation et Test partagent l'année civile {sorted(val_years & test_years)} "
            "sous une même enveloppe annuelle reconstruite."
        )

    vintage_audit = {
        "reconstructed_pct": reconstructed_pct,
        "year_end_aligned_backtest": bt_aligned,
        "fallback_short_history": bt_fallback,
        "is_retrospective_scenario": bool(reconstructed_pct >= 50.0),
        "validation_test_same_annual_envelope": shared_envelope,
        "alignment_label_fr": alignment_label,
        "evaluation_regime": eval_regime,
    }

    # Phase 6 : grille dynamique de qualification sur 6 statuts explicites, calculée pour CHAQUE modèle
    # (et jamais figée dans le catalogue ou transférée de 12 mois à 24/60 mois ou 2030).
    qualification_by_model: dict[str, dict[str, Any]] = {}
    for m_k, m_art in model_artifacts.items():
        qualification_by_model[m_k] = evaluate_model_qualification(
            prepared=prepared,
            model_key=m_k,
            model_artifact=m_art,
            comparison_df=comparison_df,
            horizon=horizon,
            n_test=len(y_te),
            reconstructed_pct=reconstructed_pct,
        )
    qualification = qualification_by_model[best_key]

    # Projection annuelle 2030 si justifiée
    proj_2030_df = build_annual_2030_projection(
        prepared,
        best_model_key=best_key,
        best_hp=best_art["hyperparams"],
        sigma_1=best_art["sigma_fut"],
        allow_non_negative=allow_non_negative,
    )

    split_meta = {
        "train_start": pd.Timestamp(d_tr.iloc[0]).strftime("%Y-%m"),
        "train_end": pd.Timestamp(d_tr.iloc[-1]).strftime("%Y-%m"),
        "n_train": int(len(d_tr)),
        "val_start": pd.Timestamp(d_val.iloc[0]).strftime("%Y-%m"),
        "val_end": pd.Timestamp(d_val.iloc[-1]).strftime("%Y-%m"),
        "n_val": int(len(d_val)),
        "test_start": pd.Timestamp(d_te.iloc[0]).strftime("%Y-%m"),
        "test_end": pd.Timestamp(d_te.iloc[-1]).strftime("%Y-%m"),
        "n_test": int(len(d_te)),
    }

    return {
        "success": True,
        "prepared": prepared,
        "horizon": horizon,
        "split_meta": split_meta,
        "comparison_df": comparison_df,
        "best_model_key": best_key,
        "best_model_label": best_art["model_label"],
        "selection_rationale_fr": rationale_fr,
        "models": model_artifacts,
        "projection_2030_df": proj_2030_df,
        "vintage_audit": vintage_audit,
        "qualification": qualification,
        "qualification_by_model": qualification_by_model,
    }


QUALIFICATION_STATUSES: tuple[str, ...] = (
    "Prévision évaluée avec résultats robustes",
    "Prévision évaluée avec réserves",
    "Scénario exploratoire",
    "Scénario rétrospectif conditionnel",
    "Données insuffisantes",
    "Prévision non admissible",
)


def evaluate_model_qualification(
    prepared: PreparedForecastSeries,
    model_key: str,
    model_artifact: dict[str, Any],
    comparison_df: pd.DataFrame,
    horizon: int,
    n_test: int,
    reconstructed_pct: float,
    multi_period_agg_ratio: float | None = None,
    multi_period_windows: int = 0,
    horizon_eval: dict[str, Any] | None = None,
    evaluation_role: str = "fixed_model",
) -> dict[str, Any]:
    """
    Évalue dynamiquement la qualification scientifique d'un couple
    `(série, modèle affiché, fréquence, horizon, fiabilité, date d'origine)` selon les 6 statuts :
      1. Prévision évaluée avec résultats robustes
      2. Prévision évaluée avec réserves
      3. Scénario exploratoire
      4. Scénario rétrospectif conditionnel
      5. Données insuffisantes
      6. Prévision non admissible

    Règles strictes (Phase 6) :
      - Aucune qualification codée en dur ni transférée d'un horizon ou d'un modèle vers un autre ;
      - Lorsque `horizon_eval` est fourni, utilise EXCLUSIVEMENT les métriques multi-origines propres
        au couple `(model_key, horizon)` (ou à la procédure automatique si `evaluation_role == 'auto_selection'`).
    """
    th = QUALIFICATION_THRESHOLDS
    if not prepared.is_eligible or horizon <= 0:
        return {
            "is_operationally_qualified": False,
            "operational_status": "Prévision non admissible",
            "model_key": model_key,
            "horizon": int(horizon),
            "horizon_evaluated": 0,
            "frequency": prepared.frequency,
            "evaluation_basis": "Série ou horizon non admissible",
            "n_windows_evaluated": 0,
            "n_eval_points": 0,
            "ratio_mae_vs_naive_test": None,
            "ratio_mae_vs_seasonal_naive_test": None,
            "multi_period_agg_ratio": None,
            "test_sample_size": int(n_test),
            "thresholds_used": dict(th),
            "unmet_criteria": [prepared.ineligibility_reason or "série ou horizon non admissible"],
            "reserves": [],
        }

    cmp_row = comparison_df[comparison_df["model_key"] == model_key] if not comparison_df.empty else pd.DataFrame()
    t_met = model_artifact.get("test_metrics", {})
    ratio_naive = t_met.get("ratio_vs_naive_raw")
    if ratio_naive is None and not cmp_row.empty and "Ratio MAE vs Naïf (Test)" in cmp_row.columns and pd.notna(cmp_row["Ratio MAE vs Naïf (Test)"].iloc[0]):
        ratio_naive = float(cmp_row["Ratio MAE vs Naïf (Test)"].iloc[0])
    ratio_snaive = t_met.get("ratio_vs_snaive_raw")
    if ratio_snaive is None and not cmp_row.empty and "Ratio MAE vs Naïf Sais. (Test)" in cmp_row.columns and pd.notna(cmp_row["Ratio MAE vs Naïf Sais. (Test)"].iloc[0]):
        ratio_snaive = float(cmp_row["Ratio MAE vs Naïf Sais. (Test)"].iloc[0])

    picp95 = t_met.get("picp_95")
    bt_std = (
        float(cmp_row["Backtest std MASE"].iloc[0])
        if (not cmp_row.empty and "Backtest std MASE" in cmp_row.columns and pd.notna(cmp_row["Backtest std MASE"].iloc[0]))
        else None
    )

    min_test_req = int(th["min_test_obs_ms"] if prepared.frequency == "MS" else th["min_test_obs_ys"])
    if prepared.frequency == "MS":
        min_win_req = int(th["min_windows_ms_short"] if horizon <= 12 else th["min_windows_ms_long"])
    else:
        min_win_req = int(th["min_windows_ys"])

    # Extraction des métriques propres à (modèle, horizon) si l'évaluation rolling-origin multi-horizon est fournie
    h_evaluated = int(min(horizon, n_test))
    n_win_eval = int(multi_period_windows)
    n_eval_pts = int(n_test)
    mp_ratio = multi_period_agg_ratio
    mp_snaive_ratio: float | None = None
    mp_picp95: float | None = None
    mp_ratio_std: float | None = None
    mp_beats_naive: int | None = None
    eval_basis = "Holdout dernière fenêtre uniquement"

    if horizon_eval is not None:
        h_evaluated = int(horizon_eval.get("horizon_evaluated", 0))
        n_win_eval = int(horizon_eval.get("n_windows", 0))
        m_stats = (
            horizon_eval.get("auto_selection_summary")
            if evaluation_role == "auto_selection"
            else horizon_eval.get("per_model_metrics", {}).get(model_key)
        )
        if m_stats and n_win_eval > 0:
            mp_ratio = m_stats.get("agg_ratio_naive")
            mp_snaive_ratio = m_stats.get("agg_ratio_snaive")
            mp_picp95 = m_stats.get("picp_95")
            mp_ratio_std = m_stats.get("ratio_std")
            mp_beats_naive = m_stats.get("n_beats_naive")
            n_eval_pts = int(m_stats.get("n_eval_points", 0))
            role_txt = "Procédure de sélection automatique" if evaluation_role == "auto_selection" else f"Modèle fixe ({MODEL_LABELS_FR.get(model_key, model_key)})"
            eval_basis = f"{role_txt} — Rolling-origin horizon {h_evaluated} ({n_win_eval} fenêtre(s), {n_eval_pts} pts)"
        else:
            eval_basis = f"Horizon {horizon} non évaluable sur l'historique disponible (0 fenêtre complète)"

    unmet_criteria: list[str] = []
    reserves: list[str] = []

    horizon_unassessed = bool(horizon_eval is not None and (h_evaluated < horizon or n_win_eval == 0))
    if n_test < min_test_req:
        unmet_criteria.append(f"fenêtre de test trop courte (n = {n_test} < {min_test_req})")
    if horizon_unassessed:
        unmet_criteria.append(
            f"horizon demandé ({horizon}) non évaluable sur l'historique disponible "
            f"(0 fenêtre complète de longueur {horizon} avec entraînement suffisant)"
        )
    elif horizon_eval is None and horizon > n_test:
        unmet_criteria.append(f"horizon demandé ({horizon}) supérieur à la fenêtre de test évaluée ({n_test})")
    elif horizon_eval is not None and 0 < n_win_eval < min_win_req:
        unmet_criteria.append(
            f"nombre de fenêtres multi-origines insuffisant à horizon {horizon} ({n_win_eval} < {min_win_req} requises)"
        )

    if reconstructed_pct >= float(th["max_reconstructed_pct"]):
        unmet_criteria.append(f"historique majoritairement reconstruit ({reconstructed_pct:.1f} % ≥ {th['max_reconstructed_pct']:.0f} %)")
    if prepared.is_stale_origin:
        unmet_criteria.append(
            f"origine décalée de {prepared.reporting_lag_months} mois ({prepared.observed_through}, seuil {th['max_reporting_lag_months']} mois)"
        )

    # Critère de performance contre la persistance naïve (horizon propre prioritaire, sinon holdout)
    eff_ratio_naive = mp_ratio if (horizon_eval is not None and mp_ratio is not None) else ratio_naive
    if eff_ratio_naive is None or eff_ratio_naive >= float(th["reserve_max_ratio_naive"]):
        lbl_scope = f"à horizon {horizon} ({n_win_eval} fenêtres)" if (horizon_eval is not None and mp_ratio is not None) else "sur Test"
        unmet_criteria.append(
            f"ne bat pas la persistance naïve {lbl_scope} (ratio = {eff_ratio_naive:.3f} ≥ 1,000)"
            if eff_ratio_naive is not None
            else "ratio MAE vs Naïf non calculable (dénominateur nul ou absent)"
        )

    eff_ratio_snaive = mp_snaive_ratio if (horizon_eval is not None and mp_snaive_ratio is not None) else ratio_snaive
    if prepared.frequency == "MS" and eff_ratio_snaive is not None and eff_ratio_snaive >= float(th["reserve_max_ratio_naive"]):
        lbl_scope = f"à horizon {horizon}" if (horizon_eval is not None and mp_snaive_ratio is not None) else "sur Test"
        unmet_criteria.append(f"ne bat pas le Naïf saisonnier {lbl_scope} (ratio = {eff_ratio_snaive:.3f} ≥ 1,000)")

    # Couverture empirique IC 95 % (propre à l'horizon si disponible, sinon holdout)
    eff_picp95 = mp_picp95 if (horizon_eval is not None and mp_picp95 is not None) else picp95
    eff_n_cov = n_eval_pts if (horizon_eval is not None and mp_picp95 is not None) else n_test
    if eff_picp95 is None or eff_picp95 < float(th["min_picp95_admissible"]):
        unmet_criteria.append(
            f"couverture empirique IC 95 % insuffisante ({eff_picp95:.1f} % < {th['min_picp95_admissible']:.0f} % sur n = {eff_n_cov})"
            if eff_picp95 is not None
            else "couverture IC 95 % indisponible"
        )

    # Garde-fou multi-périodes explicite (y compris quand appelé via le paramètre legacy `multi_period_agg_ratio`)
    if multi_period_agg_ratio is not None and multi_period_agg_ratio >= float(th["max_multi_period_ratio"]):
        unmet_criteria.append(
            f"instabilité multi-périodes ({multi_period_windows} fenêtres disjointes : ratio MAE agrégé = {multi_period_agg_ratio:.3f} ≥ {th['max_multi_period_ratio']:.2f})"
        )

    # Réserves documentées lorsque les seuils minimaux sont franchis
    if eff_ratio_naive is not None and float(th["robust_max_ratio_naive"]) < eff_ratio_naive < float(th["reserve_max_ratio_naive"]):
        gain_pct = (1.0 - eff_ratio_naive) * 100.0
        reserves.append(f"gain marginal face au Naïf ({gain_pct:.2f} %, ratio = {eff_ratio_naive:.3f} > {th['robust_max_ratio_naive']:.2f})")
    if eff_picp95 is not None and float(th["min_picp95_admissible"]) <= eff_picp95 < float(th["min_picp95_robust"]):
        reserves.append(f"couverture empirique IC 95 % limitée ({eff_picp95:.1f} % sur n = {eff_n_cov}, seuil robuste {th['min_picp95_robust']:.0f} %)")
    if mp_ratio is not None and float(th["robust_max_ratio_naive"]) < mp_ratio < float(th["max_multi_period_ratio"]):
        reserves.append(
            f"avantage multi-origines modeste ({n_win_eval} fenêtres : ratio agrégé = {mp_ratio:.3f})"
        )
    if mp_ratio is None and horizon_eval is None:
        reserves.append("évaluation fondée sur la seule dernière fenêtre holdout (hors multi-origines)")
    if mp_ratio_std is not None and mp_ratio_std > float(th["max_ratio_std_robust"]):
        reserves.append(f"dispersion inter-fenêtres élevée (écart-type ratio = {mp_ratio_std:.3f} > {th['max_ratio_std_robust']:.2f})")
    elif bt_std is not None and bt_std > float(th["max_bt_std_mase_robust"]):
        reserves.append(f"variabilité entre plis de backtesting élevée (std MASE = {bt_std:.2f})")
    if mp_beats_naive is not None and n_win_eval >= 2 and mp_beats_naive < (n_win_eval / 2.0):
        reserves.append(f"victoires minoritaires face au Naïf ({mp_beats_naive}/{n_win_eval} fenêtres)")
    if not prepared.structural_breaks.empty:
        reserves.append(f"{len(prepared.structural_breaks)} rupture(s) structurelle(s) détectée(s) sur l'historique")
    if horizon_eval is not None and float(horizon_eval.get("overlap_pct", 0.0)) > 0.0:
        reserves.append(f"fenêtres partiellement chevauchantes ({horizon_eval['overlap_pct']:.1f} %)")

    # Attribution hiérarchique du statut exact parmi les 6 statuts
    if n_test < min_test_req or (horizon_unassessed and reconstructed_pct < float(th["max_reconstructed_pct"]) and not prepared.is_stale_origin):
        status = "Données insuffisantes"
        is_qualified = False
    elif reconstructed_pct >= float(th["max_reconstructed_pct"]) or prepared.is_stale_origin:
        status = "Scénario rétrospectif conditionnel"
        is_qualified = False
    elif len(unmet_criteria) > 0:
        status = "Scénario exploratoire"
        is_qualified = False
    elif len(reserves) > 0:
        status = "Prévision évaluée avec réserves"
        is_qualified = True
    else:
        status = "Prévision évaluée avec résultats robustes"
        is_qualified = True

    return {
        "is_operationally_qualified": is_qualified,
        "operational_status": status,
        "model_key": model_key,
        "horizon": int(horizon),
        "horizon_evaluated": int(h_evaluated),
        "frequency": prepared.frequency,
        "evaluation_basis": eval_basis,
        "n_windows_evaluated": int(n_win_eval),
        "n_eval_points": int(n_eval_pts),
        "ratio_mae_vs_naive_test": round(float(ratio_naive), 3) if ratio_naive is not None else None,
        "ratio_mae_vs_seasonal_naive_test": round(float(ratio_snaive), 3) if ratio_snaive is not None else None,
        "multi_period_agg_ratio": round(float(mp_ratio), 3) if mp_ratio is not None else None,
        "multi_period_agg_ratio_snaive": round(float(mp_snaive_ratio), 3) if mp_snaive_ratio is not None else None,
        "test_sample_size": int(n_test),
        "thresholds_used": dict(th),
        "unmet_criteria": unmet_criteria,
        "reserves": reserves,
    }


def _select_rolling_origins_for_horizon(
    dates: pd.Series,
    horizon: int,
    frequency: str = "MS",
    max_origins: int | None = None,
    min_windows: int | None = None,
    allow_overlap: bool = False,
    align_to_year_end: bool = False,
) -> dict[str, Any]:
    """
    Sélectionne des origines chronologiques strictement causales (fenêtres croissantes) pour un horizon exact `H` :
      - Chaque origine `orig` garantit `orig >= min_train` ET `orig + H <= n` (exactement H observations futures) ;
      - Privilégie d'abord des fenêtres 100 % disjointes (pas = H, ancrées depuis la fin `n - H`) ;
      - Sur série reconstruite en mensuel avec H multiple de 12, privilégie les coupures fin décembre ;
      - Ne chevauche que si `allow_overlap=True` et `n_disjoint < min_windows`, en mesurant exactement `overlap_pct`.
    """
    n = len(dates)
    dt = pd.to_datetime(dates).reset_index(drop=True)

    if frequency == "MS":
        min_train = 24 if horizon <= 12 else 36
        if n < 36 and horizon <= 6:
            min_train = max(12, n // 2)
        default_max = 8 if horizon <= 6 else (6 if horizon <= 12 else (4 if horizon <= 24 else 3))
        min_win = min_windows if min_windows is not None else (3 if horizon <= 12 else 2)
    else:
        min_train = 4
        default_max = 5 if horizon <= 2 else 4
        min_win = min_windows if min_windows is not None else 2

    max_orig_cap = max_origins if max_origins is not None else default_max

    if n < min_train + horizon:
        return {
            "origins": [],
            "min_train": int(min_train),
            "n_disjoint_windows": 0,
            "overlap_pct": 0.0,
            "year_end_aligned": False,
            "seasons_covered": [],
            "min_windows_required": int(min_win),
            "insufficiency_reason": (
                f"Historique insuffisant pour évaluer l'horizon {horizon} "
                f"{'mois' if frequency == 'MS' else 'an(s)'} : n = {n} < {min_train + horizon} "
                f"(entraînement minimal {min_train} + horizon {horizon})."
            ),
        }

    latest_orig = n - horizon
    year_end_used = False

    # 1. Fenêtres disjointes prioritaires (step = horizon, ancrage depuis la fin)
    if align_to_year_end and frequency == "MS" and horizon % 12 == 0:
        dec_all = [o for o in range(min_train, latest_orig + 1) if dt.iloc[o - 1].month == 12]
        disjoint_rev: list[int] = []
        if dec_all:
            cur = dec_all[-1]
            disjoint_rev.append(cur)
            for cand in reversed(dec_all[:-1]):
                if cur - cand >= horizon:
                    disjoint_rev.append(cand)
                    cur = cand
                    if len(disjoint_rev) >= max_orig_cap:
                        break
        if len(disjoint_rev) >= 2:
            origins = sorted(disjoint_rev)
            year_end_used = True
        else:
            origins = sorted(list(range(latest_orig, min_train - 1, -horizon))[:max_orig_cap])
    else:
        origins = sorted(list(range(latest_orig, min_train - 1, -horizon))[:max_orig_cap])

    n_disjoint = len(origins)

    # 2. Origines glissantes avec chevauchement contrôlé si explicitement autorisé et < min_win
    if allow_overlap and len(origins) < min_win:
        step = max(3 if frequency == "MS" else 1, horizon // 2)
        cand_ov = sorted(list(range(latest_orig, min_train - 1, -step))[:max_orig_cap])
        if len(cand_ov) > len(origins):
            origins = cand_ov

    # Mesure exacte du chevauchement et des saisons couvertes
    covered_indices: list[int] = []
    start_months: list[int] = []
    for o in origins:
        covered_indices.extend(range(o, o + horizon))
        start_months.append(int(dt.iloc[o].month))
    total_pts = len(covered_indices)
    unique_pts = len(set(covered_indices))
    overlap_pct = round(100.0 * (total_pts - unique_pts) / total_pts, 1) if total_pts > 0 else 0.0

    return {
        "origins": origins,
        "min_train": int(min_train),
        "n_disjoint_windows": int(n_disjoint),
        "overlap_pct": float(overlap_pct),
        "year_end_aligned": bool(year_end_used),
        "seasons_covered": sorted(set(start_months)),
        "min_windows_required": int(min_win),
        "insufficiency_reason": "",
    }


def _aggregate_eval_records(
    records: list[dict[str, Any]],
    naive_records_by_orig: dict[int, dict[str, Any]],
    snaive_records_by_orig: dict[int, dict[str, Any]],
    model_key: str,
    model_label: str,
    eval_type: str,
) -> dict[str, Any]:
    """
    Agrège exactement (sans arrondi intermédiaire) un ensemble de fenêtres d'évaluation sur des
    dates strictement identiques à celles des références Naïf et Naïf saisonnier.
    """
    if not records:
        return {}

    y_true_all = np.concatenate([r["y_true"] for r in records])
    y_pred_all = np.concatenate([r["y_pred"] for r in records])
    abs_err_all = np.abs(y_true_all - y_pred_all)
    sq_err_all = (y_true_all - y_pred_all) ** 2
    signed_err_all = y_pred_all - y_true_all

    n_pts = int(len(y_true_all))
    agg_mae = float(np.mean(abs_err_all))
    agg_rmse = float(np.sqrt(np.mean(sq_err_all)))
    agg_bias = float(np.mean(signed_err_all))

    zero_guard = bool(np.any(np.abs(y_true_all) <= 1e-6))
    agg_mape = float(np.mean(abs_err_all / np.abs(y_true_all)) * 100.0) if not zero_guard else None
    denom_s = np.abs(y_true_all) + np.abs(y_pred_all)
    valid_s = denom_s > 1e-9
    agg_smape = float(np.mean(2.0 * abs_err_all[valid_s] / denom_s[valid_s]) * 100.0) if np.any(valid_s) else None

    # MASE moyen pondéré par points sur les fenêtres où l'échelle intra-entraînement est définie
    mase_vals = [float(r["mase_raw"]) for r in records if r.get("mase_raw") is not None and np.isfinite(r["mase_raw"])]
    agg_mase = float(np.mean(mase_vals)) if mase_vals else None

    # Ratios agrégés exacts sur ensembles de dates strictement identiques (non arrondis)
    m_ae_nv: list[np.ndarray] = []
    b_ae_nv: list[np.ndarray] = []
    win_ratios_nv: list[float] = []
    n_beats_nv = 0
    for r in records:
        orig = r["orig"]
        nv = naive_records_by_orig.get(orig)
        if nv is not None and len(nv["y_true"]) == len(r["y_true"]):
            m_ae = np.abs(r["y_true"] - r["y_pred"])
            b_ae = np.abs(nv["y_true"] - nv["y_pred"])
            m_ae_nv.append(m_ae)
            b_ae_nv.append(b_ae)
            wr = compute_exact_aggregate_ratio(m_ae, b_ae)
            if wr is not None:
                win_ratios_nv.append(wr)
                if wr < 1.0 - 1e-12:
                    n_beats_nv += 1

    agg_ratio_naive = (
        compute_exact_aggregate_ratio(np.concatenate(m_ae_nv), np.concatenate(b_ae_nv))
        if m_ae_nv
        else None
    )
    ratio_std = float(np.std(win_ratios_nv, ddof=1)) if len(win_ratios_nv) >= 2 else (0.0 if len(win_ratios_nv) == 1 else None)

    m_ae_sn: list[np.ndarray] = []
    b_ae_sn: list[np.ndarray] = []
    n_beats_sn = 0
    for r in records:
        orig = r["orig"]
        sn = snaive_records_by_orig.get(orig)
        if sn is not None and len(sn["y_true"]) == len(r["y_true"]):
            m_ae = np.abs(r["y_true"] - r["y_pred"])
            b_ae = np.abs(sn["y_true"] - sn["y_pred"])
            m_ae_sn.append(m_ae)
            b_ae_sn.append(b_ae)
            wr = compute_exact_aggregate_ratio(m_ae, b_ae)
            if wr is not None and wr < 1.0 - 1e-12:
                n_beats_sn += 1

    agg_ratio_snaive = (
        compute_exact_aggregate_ratio(np.concatenate(m_ae_sn), np.concatenate(b_ae_sn))
        if m_ae_sn
        else None
    )

    # Couverture empirique & largeurs des intervalles 80 % / 95 %
    lo80_all = np.concatenate([r["lower_80"] for r in records])
    hi80_all = np.concatenate([r["upper_80"] for r in records])
    lo95_all = np.concatenate([r["lower_95"] for r in records])
    hi95_all = np.concatenate([r["upper_95"] for r in records])

    picp_80 = compute_interval_coverage(y_true_all, lo80_all, hi80_all)
    picp_95 = compute_interval_coverage(y_true_all, lo95_all, hi95_all)
    mean_w80 = float(np.mean(hi80_all - lo80_all))
    mean_w95 = float(np.mean(hi95_all - lo95_all))
    rel_w80 = compute_interval_width_pct(y_pred_all, lo80_all, hi80_all)
    rel_w95 = compute_interval_width_pct(y_pred_all, lo95_all, hi95_all)
    cal_sizes = [int(r.get("n_cal", 0)) for r in records]
    methods_95 = list(dict.fromkeys(str(r.get("method_95", "")) for r in records if r.get("method_95")))
    methods_80 = list(dict.fromkeys(str(r.get("method_80", "")) for r in records if r.get("method_80")))

    return {
        "model_key": model_key,
        "model_label": model_label,
        "eval_type": eval_type,
        "n_windows": int(len(records)),
        "n_eval_points": n_pts,
        "agg_mae": agg_mae,
        "agg_rmse": agg_rmse,
        "agg_mape": agg_mape,
        "mape_zero_guard_triggered": zero_guard,
        "agg_smape": agg_smape,
        "agg_mase": agg_mase,
        "agg_bias": agg_bias,
        "agg_ratio_naive": agg_ratio_naive,
        "agg_ratio_snaive": agg_ratio_snaive,
        "n_beats_naive": int(n_beats_nv),
        "n_beats_snaive": int(n_beats_sn),
        "ratio_std": ratio_std,
        "picp_80": picp_80,
        "picp_95": picp_95,
        "mean_width_80": mean_w80,
        "mean_width_95": mean_w95,
        "rel_width_80_pct": rel_w80,
        "rel_width_95_pct": rel_w95,
        "mean_cal_sample_size": round(float(np.mean(cal_sizes)), 1) if cal_sizes else 0.0,
        "min_cal_sample_size": int(min(cal_sizes)) if cal_sizes else 0,
        "method_80": methods_80[-1] if methods_80 else "",
        "method_95": methods_95[-1] if methods_95 else "",
    }


def run_horizon_rolling_origin_evaluation(
    prepared: PreparedForecastSeries,
    horizon: int,
    selected_models: list[str] | None = None,
    min_windows: int | None = None,
    max_origins: int | None = None,
    allow_overlap: bool = False,
    align_to_year_end: bool | None = None,
    allow_non_negative: bool = True,
) -> dict[str, Any]:
    """
    Validation chronologique indépendante à origine glissante pour un horizon EXACT `H`
    (mensuel : 3, 6, 12, 24, 60 mois ; annuel : 1, 2, 3, 5 ans).

    Garanties scientifiques (Phases 2, 3, 4, 5, 7, 8) :
      1. Pour chaque origine `orig`, entraîne, règle les hyperparamètres (validation antérieure
         imbriquée), sélectionne le modèle automatique et calibre les intervalles STRICTEMENT
         sur `dates[:orig]` (zéro accès à `y[orig:]`) ;
      2. Génère exactement `H` prévisions comparées aux `H` observations futures `y[orig : orig + H]` ;
      3. Évalue SÉPARÉMENT :
           (A) chaque modèle fixe sur toutes les origines où il est éligible ;
           (B) la procédure de sélection automatique (le gagnant peut varier d'une origine à l'autre) ;
      4. Calcule les ratios agrégés depuis les erreurs absolues NON ARRONDIES sur dates identiques ;
      5. Retourne un statut explicite `INSUFFICIENT_HISTORY` si l'historique ne permet pas d'évaluer `H`.
    """
    from src.forecasting.data_preparation import MODEL_TIERS

    if not prepared.is_eligible or prepared.series_df.empty or horizon <= 0:
        return {
            "status": "INSUFFICIENT_HISTORY",
            "horizon_requested": int(horizon),
            "horizon_evaluated": 0,
            "frequency": prepared.frequency,
            "n_windows": 0,
            "n_disjoint_windows": 0,
            "min_windows_required": int(min_windows or 2),
            "has_sufficient_windows": False,
            "overlap_pct": 0.0,
            "year_end_aligned": False,
            "seasons_covered": [],
            "insufficiency_reason": prepared.ineligibility_reason or "Série non éligible ou horizon invalide.",
            "windows_by_model_df": pd.DataFrame(),
            "per_model_summary_df": pd.DataFrame(),
            "interval_validation_df": pd.DataFrame(),
            "per_model_metrics": {},
            "auto_selection_summary": {},
        }

    sdf = prepared.series_df.sort_values("date").reset_index(drop=True)
    dates = sdf["date"]
    y = sdf["value"].to_numpy(dtype=float)
    season = 12 if prepared.frequency == "MS" else 1
    reconstructed_pct = float(
        prepared.seasonality_audit.get(
            "reconstructed_pct",
            max(0.0, 100.0 - float(prepared.reliability.get("official_pct", 0.0))),
        )
    )
    eff_align = (
        bool(align_to_year_end)
        if align_to_year_end is not None
        else bool(prepared.frequency == "MS" and reconstructed_pct >= 50.0)
    )

    orig_plan = _select_rolling_origins_for_horizon(
        dates=dates,
        horizon=int(horizon),
        frequency=prepared.frequency,
        max_origins=max_origins,
        min_windows=min_windows,
        allow_overlap=allow_overlap,
        align_to_year_end=eff_align,
    )
    origins: list[int] = orig_plan["origins"]

    if not origins:
        return {
            "status": "INSUFFICIENT_HISTORY",
            "horizon_requested": int(horizon),
            "horizon_evaluated": 0,
            "frequency": prepared.frequency,
            "n_windows": 0,
            "n_disjoint_windows": 0,
            "min_windows_required": int(orig_plan["min_windows_required"]),
            "has_sufficient_windows": False,
            "overlap_pct": 0.0,
            "year_end_aligned": False,
            "seasons_covered": [],
            "insufficiency_reason": orig_plan["insufficiency_reason"],
            "windows_by_model_df": pd.DataFrame(),
            "per_model_summary_df": pd.DataFrame(),
            "interval_validation_df": pd.DataFrame(),
            "per_model_metrics": {},
            "auto_selection_summary": {},
        }

    cand_models = [m for m in (selected_models or prepared.eligible_models) if m in prepared.eligible_models]
    if "naive" not in cand_models:
        cand_models = ["naive"] + cand_models
    if prepared.frequency == "MS" and "seasonal_naive" not in cand_models and "seasonal_naive" in prepared.eligible_models:
        cand_models.append("seasonal_naive")

    records_by_model: dict[str, list[dict[str, Any]]] = {m: [] for m in cand_models}
    auto_records: list[dict[str, Any]] = []
    naive_by_orig: dict[int, dict[str, Any]] = {}
    snaive_by_orig: dict[int, dict[str, Any]] = {}
    window_rows: list[dict[str, Any]] = []

    for win_idx, orig in enumerate(origins, start=1):
        # Coupe causale STRICTE : aucune information >= orig n'est visible avant le scoring
        d_past = dates.iloc[:orig]
        y_past = y[:orig]
        d_fut = dates.iloc[orig : orig + horizon]
        y_fut = y[orig : orig + horizon]
        exog_past = (
            prepared.exog_df[prepared.exog_df["date"] <= pd.Timestamp(d_past.iloc[-1])].reset_index(drop=True)
            if (prepared.exog_df is not None and not prepared.exog_df.empty and "date" in prepared.exog_df.columns)
            else None
        )

        # Validation interne antérieure à l'origine pour tuning & sélection automatique
        inner_val_len = max(2 if prepared.frequency == "MS" else 1, min(horizon, max(2 if prepared.frequency == "MS" else 1, orig // 5)))
        inner_tr_end = max(3 if prepared.frequency == "YS" else 6, orig - inner_val_len)
        d_itr, y_itr = d_past.iloc[:inner_tr_end], y_past[:inner_tr_end]
        d_ival, y_ival = d_past.iloc[inner_tr_end:], y_past[inner_tr_end:]
        exog_itr = (
            exog_past[exog_past["date"] <= pd.Timestamp(d_itr.iloc[-1])].reset_index(drop=True)
            if (exog_past is not None and not exog_past.empty)
            else None
        )

        orig_sel_rows: list[dict[str, Any]] = []
        orig_model_recs: dict[str, dict[str, Any]] = {}

        for m_key in cand_models:
            tier_meta = MODEL_TIERS.get(m_key, {})
            req_m = int(tier_meta.get("min_obs_m", 12) if prepared.frequency == "MS" else tier_meta.get("min_obs_y", 4))
            if orig < req_m:
                continue
            if prepared.frequency == "YS" and m_key == "seasonal_naive":
                continue

            # 1. Hyperparamètres réglés exclusivement sur validation interne (antérieure à `orig`)
            best_hp, ival_met, ival_pred = tune_model_on_validation(
                m_key,
                d_itr,
                y_itr,
                d_ival,
                y_ival,
                exog_itr,
                frequency=prepared.frequency,
                allow_non_negative=allow_non_negative,
            )
            ival_resids = y_ival - ival_pred

            # 2. Résidus hors échantillon strictement antérieurs à `orig` (calibration conforme pré-test)
            bt_pre = run_rolling_origin_backtest(
                m_key,
                d_past,
                y_past,
                exog_past,
                frequency=prepared.frequency,
                n_splits=3,
                horizon=min(horizon, max(2, len(y_ival))),
                hyperparams=None,
                allow_non_negative=allow_non_negative,
                align_to_year_end=eff_align,
                nest_tuning=True,
            )

            # 3. Ajustement sur tout le passé [:orig] et prévision EXACTE de H pas
            fit_res = fit_and_forecast(
                m_key,
                d_past,
                y_past,
                horizon=int(horizon),
                frequency=prepared.frequency,
                exog_df=exog_past,
                hyperparams=best_hp,
                allow_non_negative=allow_non_negative,
            )
            cal_r = (
                np.concatenate([bt_pre["residuals"], ival_resids])
                if len(bt_pre["residuals"]) > 0
                else ival_resids.copy()
            )
            cal_h = (
                np.concatenate([bt_pre["residual_horizons"], np.arange(1, len(ival_resids) + 1, dtype=float)])
                if len(bt_pre["residual_horizons"]) > 0
                else np.arange(1, len(ival_resids) + 1, dtype=float)
            )
            sig_pre = estimate_residual_scale(fit_res.residuals_in_sample, bt_pre["residuals"], validation_residuals=ival_resids)
            pis = compute_prediction_intervals(
                fit_res.point_forecast,
                sig_pre,
                model_key=m_key,
                allow_non_negative=allow_non_negative,
                calibration_residuals=cal_r,
                calibration_horizons=cal_h,
                reconstructed_pct=reconstructed_pct,
            )
            met_h = compute_forecast_metrics(
                y_fut,
                fit_res.point_forecast,
                y_past,
                season=season,
                lower_80=pis["lower_80"],
                upper_80=pis["upper_80"],
                lower_95=pis["lower_95"],
                upper_95=pis["upper_95"],
            )
            iv_m = pis.get("interval_meta", {})

            rec = {
                "win_idx": win_idx,
                "orig": int(orig),
                "origin_date": pd.Timestamp(d_past.iloc[-1]).strftime("%Y-%m"),
                "test_start": pd.Timestamp(d_fut.iloc[0]).strftime("%Y-%m"),
                "test_end": pd.Timestamp(d_fut.iloc[-1]).strftime("%Y-%m"),
                "model_key": m_key,
                "model_label": MODEL_LABELS_FR.get(m_key, m_key),
                "y_true": y_fut.copy(),
                "y_pred": fit_res.point_forecast.copy(),
                "lower_80": pis["lower_80"].copy(),
                "upper_80": pis["upper_80"].copy(),
                "lower_95": pis["lower_95"].copy(),
                "upper_95": pis["upper_95"].copy(),
                "metrics": met_h,
                "mase_raw": met_h.get("mase_raw"),
                "n_cal": int(iv_m.get("calibration_sample_size", 0)),
                "method_80": str(iv_m.get("method_80", "")),
                "method_95": str(iv_m.get("method_95", "")),
                "calibration_basis": str(pis.get("calibration_basis", "")),
            }
            orig_model_recs[m_key] = rec
            records_by_model[m_key].append(rec)
            if m_key == "naive":
                naive_by_orig[orig] = rec
            if m_key == "seasonal_naive":
                snaive_by_orig[orig] = rec

            # Couverture validation pré-origine pour sélection automatique sans fuite
            val_sig = estimate_residual_scale(fit_res.residuals_in_sample, bt_pre["residuals"])
            val_pis = compute_prediction_intervals(ival_pred, val_sig, model_key=m_key, allow_non_negative=allow_non_negative)
            val_cov80 = compute_interval_coverage(y_ival, val_pis["lower_80"], val_pis["upper_80"])

            orig_sel_rows.append(
                {
                    "model_key": m_key,
                    "Modèle": MODEL_LABELS_FR.get(m_key, m_key),
                    "Val MASE": ival_met["mase"],
                    "Val sMAPE (%)": ival_met["smape"],
                    "Val Couv. IC 80 %": val_cov80,
                    "Backtest MASE": bt_pre["mean_mase"],
                    "Backtest std MASE": bt_pre["std_mase"],
                }
            )

        # Sélection automatique STRICTEMENT pré-origine (ne voit jamais y_fut)
        if orig_sel_rows:
            auto_winner, _ = select_best_model(pd.DataFrame(orig_sel_rows), reconstructed_pct=reconstructed_pct)
            if auto_winner not in orig_model_recs:
                auto_winner = next(iter(orig_model_recs.keys()))
            win_rec = dict(orig_model_recs[auto_winner])
            win_rec["selected_model_key"] = auto_winner
            win_rec["selected_model_label"] = MODEL_LABELS_FR.get(auto_winner, auto_winner)
            auto_records.append(win_rec)
        else:
            auto_winner = ""

        # Lignes détaillées par fenêtre × modèle (pour audit & export CSV)
        nv_rec = naive_by_orig.get(orig)
        sn_rec = snaive_by_orig.get(orig)
        nv_ae = np.abs(nv_rec["y_true"] - nv_rec["y_pred"]) if nv_rec is not None else None
        sn_ae = np.abs(sn_rec["y_true"] - sn_rec["y_pred"]) if sn_rec is not None else None

        for m_key, rec in orig_model_recs.items():
            m_ae = np.abs(rec["y_true"] - rec["y_pred"])
            r_nv = compute_exact_aggregate_ratio(m_ae, nv_ae) if nv_ae is not None else None
            r_sn = compute_exact_aggregate_ratio(m_ae, sn_ae) if sn_ae is not None else None
            mh = rec["metrics"]
            window_rows.append(
                {
                    "Fenêtre": f"Origine {win_idx}",
                    "Origine (Fin Train)": rec["origin_date"],
                    "Fenêtre Test": f"{rec['test_start']} → {rec['test_end']}",
                    "Horizon": int(horizon),
                    "n_eval": int(len(rec["y_true"])),
                    "model_key": m_key,
                    "Modèle": rec["model_label"],
                    "Est_Selection_Auto": bool(m_key == auto_winner),
                    "MAE": round(float(mh["mae_raw"]), 3) if mh.get("mae_raw") is not None else np.nan,
                    "RMSE": round(float(mh["rmse_raw"]), 3) if mh.get("rmse_raw") is not None else np.nan,
                    "MAPE (%)": round(float(mh["mape_raw"]), 2) if mh.get("mape_raw") is not None else np.nan,
                    "sMAPE (%)": round(float(mh["smape_raw"]), 2) if mh.get("smape_raw") is not None else np.nan,
                    "MASE": round(float(mh["mase_raw"]), 3) if mh.get("mase_raw") is not None else np.nan,
                    "Biais moyen": round(float(mh["bias_raw"]), 3) if mh.get("bias_raw") is not None else np.nan,
                    "Ratio MAE vs Naïf": round(r_nv, 3) if r_nv is not None else np.nan,
                    "Ratio MAE vs Naïf sais.": round(r_sn, 3) if r_sn is not None else np.nan,
                    "Couv. IC 80 %": mh.get("picp_80"),
                    "Couv. IC 95 %": mh.get("picp_95"),
                    "Larg. IC 80 %": mh.get("mean_width_80"),
                    "Larg. IC 95 %": mh.get("mean_width_95"),
                    "n_cal": rec["n_cal"],
                    "Base intervalles": rec["calibration_basis"],
                }
            )

    # Agrégations indépendantes : (A) chaque modèle fixe + (B) procédure de sélection automatique
    per_model_metrics: dict[str, dict[str, Any]] = {}
    summary_rows: list[dict[str, Any]] = []
    interval_rows: list[dict[str, Any]] = []

    def _append_summary(stats: dict[str, Any]) -> None:
        if not stats:
            return
        summary_rows.append(
            {
                "Type_Evaluation": stats["eval_type"],
                "model_key": stats["model_key"],
                "Modèle": stats["model_label"],
                "Horizon": int(horizon),
                "Fenêtres évaluées": stats["n_windows"],
                "Points évalués": stats["n_eval_points"],
                "MAE": round(stats["agg_mae"], 3),
                "RMSE": round(stats["agg_rmse"], 3),
                "MAPE (%)": round(stats["agg_mape"], 2) if stats["agg_mape"] is not None else np.nan,
                "sMAPE (%)": round(stats["agg_smape"], 2) if stats["agg_smape"] is not None else np.nan,
                "MASE": round(stats["agg_mase"], 3) if stats["agg_mase"] is not None else np.nan,
                "Biais moyen": round(stats["agg_bias"], 3),
                "Ratio MAE vs Naïf": round(stats["agg_ratio_naive"], 3) if stats["agg_ratio_naive"] is not None else np.nan,
                "Ratio MAE vs Naïf sais.": round(stats["agg_ratio_snaive"], 3) if stats["agg_ratio_snaive"] is not None else np.nan,
                "Victoires vs Naïf": f"{stats['n_beats_naive']}/{stats['n_windows']}",
                "Victoires vs Naïf sais.": f"{stats['n_beats_snaive']}/{stats['n_windows']}" if stats["agg_ratio_snaive"] is not None else "—",
                "Std Ratio vs Naïf": round(stats["ratio_std"], 3) if stats["ratio_std"] is not None else np.nan,
                "Couv. IC 80 %": stats["picp_80"],
                "Couv. IC 95 %": stats["picp_95"],
                "Larg. moy. IC 80 %": round(stats["mean_width_80"], 3),
                "Larg. moy. IC 95 %": round(stats["mean_width_95"], 3),
                "Larg. rel. IC 80 % (%)": stats["rel_width_80_pct"],
                "Larg. rel. IC 95 % (%)": stats["rel_width_95_pct"],
                "n_cal moyen": stats["mean_cal_sample_size"],
                "Méthode IC 95 %": stats["method_95"],
            }
        )
        interval_rows.append(
            {
                "Type_Evaluation": stats["eval_type"],
                "model_key": stats["model_key"],
                "Modèle": stats["model_label"],
                "Horizon": int(horizon),
                "Fréquence": prepared.frequency,
                "Niveau_Nominal_80_Pct": 80.0,
                "Couverture_Observee_80_Pct": stats["picp_80"],
                "Largeur_Moy_80": round(stats["mean_width_80"], 3),
                "Largeur_Rel_80_Pct": stats["rel_width_80_pct"],
                "Niveau_Nominal_95_Pct": 95.0,
                "Couverture_Observee_95_Pct": stats["picp_95"],
                "Largeur_Moy_95": round(stats["mean_width_95"], 3),
                "Largeur_Rel_95_Pct": stats["rel_width_95_pct"],
                "Taille_Echantillon_Calibration_Moy": stats["mean_cal_sample_size"],
                "Taille_Echantillon_Calibration_Min": stats["min_cal_sample_size"],
                "Taille_Echantillon_Evaluation": stats["n_eval_points"],
                "Methode_IC_80": stats["method_80"],
                "Methode_IC_95": stats["method_95"],
            }
        )

    for m_key in cand_models:
        recs = records_by_model.get(m_key, [])
        if not recs:
            continue
        m_stats = _aggregate_eval_records(
            recs,
            naive_by_orig,
            snaive_by_orig,
            model_key=m_key,
            model_label=MODEL_LABELS_FR.get(m_key, m_key),
            eval_type="Modèle fixe",
        )
        per_model_metrics[m_key] = m_stats
        _append_summary(m_stats)

    auto_summary = _aggregate_eval_records(
        auto_records,
        naive_by_orig,
        snaive_by_orig,
        model_key="auto_selection",
        model_label="Procédure de sélection automatique",
        eval_type="Procédure de sélection automatique",
    )
    if auto_summary:
        auto_summary["winners_by_origin"] = [
            f"{r['origin_date']}: {r['selected_model_label']}" for r in auto_records
        ]
        _append_summary(auto_summary)

    n_win = int(len(origins))
    min_win_req = int(orig_plan["min_windows_required"])
    status_code = "OK" if n_win >= min_win_req else "LIMITED_WINDOWS"

    return {
        "status": status_code,
        "horizon_requested": int(horizon),
        "horizon_evaluated": int(horizon),
        "frequency": prepared.frequency,
        "n_windows": n_win,
        "n_disjoint_windows": int(orig_plan["n_disjoint_windows"]),
        "min_windows_required": min_win_req,
        "has_sufficient_windows": bool(n_win >= min_win_req),
        "overlap_pct": float(orig_plan["overlap_pct"]),
        "year_end_aligned": bool(orig_plan["year_end_aligned"]),
        "seasons_covered": list(orig_plan["seasons_covered"]),
        "insufficiency_reason": (
            ""
            if n_win >= min_win_req
            else f"Seulement {n_win} fenêtre(s) disponible(s) à horizon {horizon} (minimum recommandé : {min_win_req})."
        ),
        "windows_by_model_df": pd.DataFrame(window_rows),
        "per_model_summary_df": pd.DataFrame(summary_rows),
        "interval_validation_df": pd.DataFrame(interval_rows),
        "per_model_metrics": per_model_metrics,
        "auto_selection_summary": auto_summary,
    }


def run_multi_horizon_evaluation(
    prepared: PreparedForecastSeries,
    selected_models: list[str] | None = None,
    horizons: tuple[int, ...] | list[int] | None = None,
    allow_overlap: bool = False,
    allow_non_negative: bool = True,
) -> dict[str, Any]:
    """
    Exécute indépendamment `run_horizon_rolling_origin_evaluation` sur chaque horizon standard :
      - Fréquence mensuelle (`MS`) : 3, 6, 12, 24, 60 mois
      - Fréquence annuelle (`YS`) : 1, 2, 3, 5 ans.
    """
    h_list = list(horizons) if horizons is not None else list(MONTHLY_HORIZONS if prepared.frequency == "MS" else ANNUAL_HORIZONS)
    by_horizon: dict[int, dict[str, Any]] = {}
    summary_parts: list[pd.DataFrame] = []
    interval_parts: list[pd.DataFrame] = []

    for h in h_list:
        ev = run_horizon_rolling_origin_evaluation(
            prepared=prepared,
            horizon=int(h),
            selected_models=selected_models,
            allow_overlap=allow_overlap,
            allow_non_negative=allow_non_negative,
        )
        by_horizon[int(h)] = ev
        if not ev["per_model_summary_df"].empty:
            part = ev["per_model_summary_df"].copy()
            part["Statut_Evaluation"] = ev["status"]
            part["Chevauchement (%)"] = ev["overlap_pct"]
            part["Saisons couvertes"] = len(ev["seasons_covered"])
            summary_parts.append(part)
        else:
            summary_parts.append(
                pd.DataFrame(
                    [
                        {
                            "Type_Evaluation": "Non évaluable",
                            "model_key": "none",
                            "Modèle": "Historique insuffisant",
                            "Horizon": int(h),
                            "Fenêtres évaluées": 0,
                            "Points évalués": 0,
                            "MAE": np.nan,
                            "RMSE": np.nan,
                            "MAPE (%)": np.nan,
                            "sMAPE (%)": np.nan,
                            "MASE": np.nan,
                            "Biais moyen": np.nan,
                            "Ratio MAE vs Naïf": np.nan,
                            "Ratio MAE vs Naïf sais.": np.nan,
                            "Victoires vs Naïf": "0/0",
                            "Victoires vs Naïf sais.": "—",
                            "Std Ratio vs Naïf": np.nan,
                            "Couv. IC 80 %": np.nan,
                            "Couv. IC 95 %": np.nan,
                            "Larg. moy. IC 80 %": np.nan,
                            "Larg. moy. IC 95 %": np.nan,
                            "Larg. rel. IC 80 % (%)": np.nan,
                            "Larg. rel. IC 95 % (%)": np.nan,
                            "n_cal moyen": 0.0,
                            "Méthode IC 95 %": ev.get("insufficiency_reason", "Historique insuffisant"),
                            "Statut_Evaluation": "INSUFFICIENT_HISTORY",
                            "Chevauchement (%)": 0.0,
                            "Saisons couvertes": 0,
                        }
                    ]
                )
            )
        if not ev["interval_validation_df"].empty:
            interval_parts.append(ev["interval_validation_df"].copy())

    return {
        "frequency": prepared.frequency,
        "horizons": h_list,
        "by_horizon": by_horizon,
        "horizon_summary_df": pd.concat(summary_parts, ignore_index=True) if summary_parts else pd.DataFrame(),
        "interval_validation_df": pd.concat(interval_parts, ignore_index=True) if interval_parts else pd.DataFrame(),
    }


def run_multi_period_backtest_evaluation(
    df: pd.DataFrame,
    indicator_key: str,
    segment: str | None,
    zone: str | None,
    selected_models: list[str],
    cutoffs: list[str],
    horizon: int = 12,
    frequency: str = "MS",
    reliability_mode: str = "all_observations",
    allow_non_negative: bool = True,
) -> dict[str, Any]:
    """
    Exécute la contre-épreuve chronologique multi-périodes de référence sans fuite future :
      - Pour chaque date de coupure `cutoff`, tronque strictement `df` à `Date <= cutoff`,
        ré-exécute le pipeline complet (Train / Validation / Test intact) ;
      - Évalue sur les `h_eval = min(horizon, n_test)` premiers pas de chaque fenêtre test ;
      - Calcule les ratios agrégés depuis les erreurs absolues NON ARRONDIES sur dates identiques ;
      - Distingue explicitement :
          * `windows_df` & `aggregate_ratio_naive` : procédure de sélection automatique (modèle variable par origine)
          * `by_model` & `per_model_summary_df` : chaque modèle fixe évalué séparément sur les mêmes origines.
    """
    from src.forecasting.data_preparation import prepare_forecast_series

    if df is None or df.empty or "Date" not in df.columns:
        return {
            "windows_df": pd.DataFrame(),
            "per_model_summary_df": pd.DataFrame(),
            "by_model": {},
            "aggregate_ratio_naive": None,
            "aggregate_ratio_snaive": None,
            "total_test_months": 0,
            "horizon_evaluated": 0,
            "n_windows": 0,
            "n_beats_naive": 0,
        }

    work = df.copy()
    work["_dt_cut"] = pd.to_datetime(work["Date"], errors="coerce")
    rows: list[dict[str, Any]] = []
    auto_ae_parts: list[np.ndarray] = []
    naive_ae_parts: list[np.ndarray] = []
    snaive_ae_parts: list[np.ndarray] = []
    auto_ae_for_sn: list[np.ndarray] = []

    # Stockage indépendant par modèle fixe sur les mêmes fenêtres
    fixed_ae_by_model: dict[str, list[np.ndarray]] = {m: [] for m in selected_models}
    fixed_nv_by_model: dict[str, list[np.ndarray]] = {m: [] for m in selected_models}
    fixed_sn_by_model: dict[str, list[np.ndarray]] = {m: [] for m in selected_models}
    fixed_win_ratios: dict[str, list[float]] = {m: [] for m in selected_models}
    fixed_cov80: dict[str, list[np.ndarray]] = {m: [] for m in selected_models}
    fixed_cov95: dict[str, list[np.ndarray]] = {m: [] for m in selected_models}
    fixed_true: dict[str, list[np.ndarray]] = {m: [] for m in selected_models}
    fixed_pred: dict[str, list[np.ndarray]] = {m: [] for m in selected_models}

    tot_n = 0
    h_eval_used = 0

    for cut_str in cutoffs:
        cut_dt = pd.Timestamp(cut_str)
        sub_df = work[work["_dt_cut"] <= cut_dt].drop(columns=["_dt_cut"]).copy()
        if sub_df.empty:
            continue
        prep = prepare_forecast_series(
            sub_df,
            indicator_key=indicator_key,
            segment=segment,
            zone=zone,
            frequency=frequency,
            reliability_mode=reliability_mode,
            as_of_date=cut_str,
        )
        if not prep.is_eligible:
            continue
        pipe = run_full_forecasting_pipeline(
            prep,
            horizon=max(1, int(horizon)),
            selected_models=selected_models,
            allow_non_negative=allow_non_negative,
        )
        if not pipe.get("success"):
            continue

        bk = pipe["best_model_key"]
        bart = pipe["models"][bk]
        bk_tdf = bart["test_df"]
        h_eval = int(min(int(horizon), len(bk_tdf)))
        if h_eval <= 0:
            continue
        h_eval_used = max(h_eval_used, h_eval)

        b_slice = bk_tdf.iloc[:h_eval]
        yt_b = b_slice["actual"].to_numpy(dtype=float)
        yp_b = b_slice["predicted"].to_numpy(dtype=float)
        ae_b = np.abs(yt_b - yp_b)

        nv_slice = pipe["models"]["naive"]["test_df"].iloc[:h_eval] if "naive" in pipe["models"] else None
        ae_nv = np.abs(nv_slice["actual"].to_numpy(dtype=float) - nv_slice["predicted"].to_numpy(dtype=float)) if nv_slice is not None else None

        sn_slice = pipe["models"]["seasonal_naive"]["test_df"].iloc[:h_eval] if "seasonal_naive" in pipe["models"] else None
        ae_sn = np.abs(sn_slice["actual"].to_numpy(dtype=float) - sn_slice["predicted"].to_numpy(dtype=float)) if sn_slice is not None else None

        if ae_nv is not None:
            auto_ae_parts.append(ae_b)
            naive_ae_parts.append(ae_nv)
            tot_n += h_eval
        if ae_sn is not None:
            auto_ae_for_sn.append(ae_b)
            snaive_ae_parts.append(ae_sn)

        r_nv = compute_exact_aggregate_ratio(ae_b, ae_nv) if ae_nv is not None else None
        r_sn = compute_exact_aggregate_ratio(ae_b, ae_sn) if ae_sn is not None else None

        # Enregistrer chaque modèle fixe sur cette exacte tranche [:h_eval]
        for m_k in selected_models:
            if m_k not in pipe["models"]:
                continue
            m_slice = pipe["models"][m_k]["test_df"].iloc[:h_eval]
            yt_m = m_slice["actual"].to_numpy(dtype=float)
            yp_m = m_slice["predicted"].to_numpy(dtype=float)
            ae_m = np.abs(yt_m - yp_m)
            fixed_true[m_k].append(yt_m)
            fixed_pred[m_k].append(yp_m)
            fixed_cov80[m_k].append((yt_m >= m_slice["lower_80"].to_numpy(dtype=float)) & (yt_m <= m_slice["upper_80"].to_numpy(dtype=float)))
            fixed_cov95[m_k].append((yt_m >= m_slice["lower_95"].to_numpy(dtype=float)) & (yt_m <= m_slice["upper_95"].to_numpy(dtype=float)))
            if ae_nv is not None:
                fixed_ae_by_model[m_k].append(ae_m)
                fixed_nv_by_model[m_k].append(ae_nv)
                wr_m = compute_exact_aggregate_ratio(ae_m, ae_nv)
                if wr_m is not None:
                    fixed_win_ratios[m_k].append(wr_m)
            if ae_sn is not None:
                fixed_sn_by_model[m_k].append(ae_sn)

        b_met = compute_forecast_metrics(
            yt_b,
            yp_b,
            y_train=prep.series_df["value"].to_numpy(dtype=float)[: pipe["split_meta"]["n_train"] + pipe["split_meta"]["n_val"]],
            season=12 if frequency == "MS" else 1,
            lower_80=b_slice["lower_80"].to_numpy(dtype=float),
            upper_80=b_slice["upper_80"].to_numpy(dtype=float),
            lower_95=b_slice["lower_95"].to_numpy(dtype=float),
            upper_95=b_slice["upper_95"].to_numpy(dtype=float),
        )
        t_start_s = pd.Timestamp(b_slice["date"].iloc[0]).strftime("%Y-%m")
        t_end_s = pd.Timestamp(b_slice["date"].iloc[-1]).strftime("%Y-%m")

        rows.append(
            {
                "Date de coupure": cut_dt.strftime("%Y-%m"),
                "Fenêtre de test": f"{t_start_s} → {t_end_s}",
                "Horizon évalué": h_eval,
                "n_test": h_eval,
                "Modèle retenu (Val.)": bart["model_label"],
                "model_key": bk,
                "MAE modèle": b_met["mae"],
                "MAE Naïf": round(float(np.mean(ae_nv)), 3) if ae_nv is not None else np.nan,
                "Ratio MAE vs Naïf": round(r_nv, 3) if r_nv is not None else np.nan,
                "Ratio MAE vs Naïf sais.": round(r_sn, 3) if r_sn is not None else np.nan,
                "sMAPE (%)": b_met["smape"],
                "Biais moyen": b_met["bias"],
                "Couv. IC 80 %": b_met["picp_80"],
                "Couv. IC 95 %": b_met["picp_95"],
            }
        )

    wdf = pd.DataFrame(rows)
    agg_ratio_raw = (
        compute_exact_aggregate_ratio(np.concatenate(auto_ae_parts), np.concatenate(naive_ae_parts))
        if auto_ae_parts
        else None
    )
    agg_sratio_raw = (
        compute_exact_aggregate_ratio(np.concatenate(auto_ae_for_sn), np.concatenate(snaive_ae_parts))
        if auto_ae_for_sn
        else None
    )
    agg_ratio = round(agg_ratio_raw, 3) if agg_ratio_raw is not None else None
    agg_sratio = round(agg_sratio_raw, 3) if agg_sratio_raw is not None else None
    n_beats = int((wdf["Ratio MAE vs Naïf"] < 1.0).sum()) if not wdf.empty else 0

    # Synthèse indépendante par modèle fixe (sur les mêmes fenêtres de référence)
    by_model: dict[str, dict[str, Any]] = {}
    pm_rows: list[dict[str, Any]] = []
    for m_k in selected_models:
        if not fixed_ae_by_model[m_k]:
            continue
        m_all_ae = np.concatenate(fixed_ae_by_model[m_k])
        nv_all_ae = np.concatenate(fixed_nv_by_model[m_k])
        r_m_raw = compute_exact_aggregate_ratio(m_all_ae, nv_all_ae)
        r_sn_raw = (
            compute_exact_aggregate_ratio(m_all_ae, np.concatenate(fixed_sn_by_model[m_k]))
            if fixed_sn_by_model[m_k]
            else None
        )
        yt_all = np.concatenate(fixed_true[m_k])
        yp_all = np.concatenate(fixed_pred[m_k])
        c80 = round(float(np.mean(np.concatenate(fixed_cov80[m_k])) * 100.0), 1)
        c95 = round(float(np.mean(np.concatenate(fixed_cov95[m_k])) * 100.0), 1)
        mae_m = float(np.mean(m_all_ae))
        rmse_m = float(np.sqrt(np.mean((yt_all - yp_all) ** 2)))
        bias_m = float(np.mean(yp_all - yt_all))
        n_b_m = int(sum(1 for w in fixed_win_ratios[m_k] if w < 1.0 - 1e-12))
        n_w_m = int(len(fixed_ae_by_model[m_k]))
        std_r = float(np.std(fixed_win_ratios[m_k], ddof=1)) if len(fixed_win_ratios[m_k]) >= 2 else 0.0

        by_model[m_k] = {
            "model_key": m_k,
            "model_label": MODEL_LABELS_FR.get(m_k, m_k),
            "n_windows": n_w_m,
            "n_eval_points": int(len(m_all_ae)),
            "agg_mae": mae_m,
            "agg_rmse": rmse_m,
            "agg_bias": bias_m,
            "agg_ratio_naive": r_m_raw,
            "agg_ratio_snaive": r_sn_raw,
            "n_beats_naive": n_b_m,
            "ratio_std": std_r,
            "picp_80": c80,
            "picp_95": c95,
        }
        pm_rows.append(
            {
                "Type_Evaluation": "Modèle fixe",
                "model_key": m_k,
                "Modèle": MODEL_LABELS_FR.get(m_k, m_k),
                "Horizon évalué": h_eval_used,
                "Fenêtres": n_w_m,
                "Points": int(len(m_all_ae)),
                "MAE agrégé": round(mae_m, 3),
                "RMSE agrégé": round(rmse_m, 3),
                "Biais moyen": round(bias_m, 3),
                "Ratio MAE vs Naïf": round(r_m_raw, 3) if r_m_raw is not None else np.nan,
                "Ratio MAE vs Naïf sais.": round(r_sn_raw, 3) if r_sn_raw is not None else np.nan,
                "Victoires vs Naïf": f"{n_b_m}/{n_w_m}",
                "Std Ratio vs Naïf": round(std_r, 3),
                "Couv. IC 80 %": c80,
                "Couv. IC 95 %": c95,
            }
        )

    if auto_ae_parts:
        pm_rows.append(
            {
                "Type_Evaluation": "Procédure de sélection automatique",
                "model_key": "auto_selection",
                "Modèle": "Procédure de sélection automatique",
                "Horizon évalué": h_eval_used,
                "Fenêtres": int(len(wdf)),
                "Points": int(tot_n),
                "MAE agrégé": round(float(np.mean(np.concatenate(auto_ae_parts))), 3),
                "RMSE agrégé": np.nan,
                "Biais moyen": round(float(wdf["Biais moyen"].mean()), 3) if "Biais moyen" in wdf.columns else np.nan,
                "Ratio MAE vs Naïf": agg_ratio,
                "Ratio MAE vs Naïf sais.": agg_sratio,
                "Victoires vs Naïf": f"{n_beats}/{len(wdf)}",
                "Std Ratio vs Naïf": round(float(wdf["Ratio MAE vs Naïf"].std(ddof=1)), 3) if len(wdf) >= 2 else 0.0,
                "Couv. IC 80 %": round(float(wdf["Couv. IC 80 %"].mean()), 1) if "Couv. IC 80 %" in wdf.columns else np.nan,
                "Couv. IC 95 %": round(float(wdf["Couv. IC 95 %"].mean()), 1) if "Couv. IC 95 %" in wdf.columns else np.nan,
            }
        )

    return {
        "windows_df": wdf,
        "per_model_summary_df": pd.DataFrame(pm_rows),
        "by_model": by_model,
        "aggregate_ratio_naive": agg_ratio,
        "aggregate_ratio_naive_raw": agg_ratio_raw,
        "aggregate_ratio_snaive": agg_sratio,
        "aggregate_ratio_snaive_raw": agg_sratio_raw,
        "total_test_months": tot_n,
        "horizon_evaluated": h_eval_used,
        "n_windows": int(len(wdf)),
        "n_beats_naive": n_beats,
    }
