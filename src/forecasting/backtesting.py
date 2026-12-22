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
from src.forecasting.evaluation import compute_forecast_metrics, select_best_model
from src.forecasting.models import MODEL_LABELS_FR, fit_and_forecast
from src.forecasting.uncertainty import (
    compute_interval_coverage,
    compute_interval_width_pct,
    compute_prediction_intervals,
    estimate_residual_scale,
)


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
    mase_vals = folds_df["MASE"].dropna()
    mae_vals = folds_df["MAE"].dropna()

    return {
        "folds_df": folds_df,
        "predictions_df": preds_df,
        "mean_mase": round(float(mase_vals.mean()), 3) if not mase_vals.empty else None,
        "std_mase": round(float(mase_vals.std(ddof=1)), 3) if len(mase_vals) >= 2 else 0.0,
        "mean_mae": round(float(mae_vals.mean()), 3) if not mae_vals.empty else None,
        "residuals": resids_all,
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
        #    Calibration d'incertitude STRICTEMENT pré-test (figée face à toute perturbation de y_te — AUD-040)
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
        sigma_pretest = estimate_residual_scale(te_res.residuals_in_sample, bt["residuals"], validation_residuals=val_residuals)
        te_pis = compute_prediction_intervals(te_res.point_forecast, sigma_pretest, model_key=m_key, allow_non_negative=allow_non_negative)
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

        # 4. Ré-entraînement complet de production sur 100 % de l'historique (incluant la fenêtre de test)
        #    AUD-040 : distinguer explicitement `sigma_pretest` (figée pré-test) de `sigma_fut` (ré-ajustement production 100 % historique)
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
        fut_pis = compute_prediction_intervals(full_res.point_forecast, sigma_fut, model_key=m_key, allow_non_negative=allow_non_negative)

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
            }
        )

    comparison_df = pd.DataFrame(comp_rows)

    # MI-050 & AUD-037 / AUD-038 : calculer les ratios directs MAE sur les MÊMES dates de Test
    # vs persistance Naïve ET vs Naïf saisonnier (sans jamais confondre MASE < 1 avec une victoire test)
    naive_te_mae = None
    if "naive" in model_artifacts and model_artifacts["naive"]["test_metrics"].get("mae") is not None:
        naive_te_mae = float(model_artifacts["naive"]["test_metrics"]["mae"])
    else:
        nv_fit = fit_and_forecast("naive", d_tv, y_tv, horizon=len(y_te), frequency=prepared.frequency, allow_non_negative=allow_non_negative)
        nv_m = compute_forecast_metrics(y_te, nv_fit.point_forecast, y_tv, season=season)
        naive_te_mae = nv_m.get("mae")

    snaive_te_mae = None
    if prepared.frequency == "MS":
        if "seasonal_naive" in model_artifacts and model_artifacts["seasonal_naive"]["test_metrics"].get("mae") is not None:
            snaive_te_mae = float(model_artifacts["seasonal_naive"]["test_metrics"]["mae"])
        elif len(y_tv) >= 12:
            sn_fit = fit_and_forecast("seasonal_naive", d_tv, y_tv, horizon=len(y_te), frequency=prepared.frequency, allow_non_negative=allow_non_negative)
            sn_m = compute_forecast_metrics(y_te, sn_fit.point_forecast, y_tv, season=season)
            snaive_te_mae = sn_m.get("mae")

    if naive_te_mae is not None and naive_te_mae > 1e-12 and not comparison_df.empty:
        comparison_df["Ratio MAE vs Naïf (Test)"] = (
            pd.to_numeric(comparison_df["Test MAE"], errors="coerce") / naive_te_mae
        ).round(3)
    else:
        comparison_df["Ratio MAE vs Naïf (Test)"] = np.nan

    if snaive_te_mae is not None and snaive_te_mae > 1e-12 and not comparison_df.empty:
        comparison_df["Ratio MAE vs Naïf Sais. (Test)"] = (
            pd.to_numeric(comparison_df["Test MAE"], errors="coerce") / snaive_te_mae
        ).round(3)
    else:
        comparison_df["Ratio MAE vs Naïf Sais. (Test)"] = np.nan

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
) -> dict[str, Any]:
    """
    Évalue dynamiquement la qualification scientifique d'un couple
    `(cible, modèle affiché, fréquence, horizon)` selon les 6 statuts officiels du protocole :
      1. Prévision évaluée avec résultats robustes
      2. Prévision évaluée avec réserves
      3. Scénario exploratoire
      4. Scénario rétrospectif conditionnel
      5. Données insuffisantes
      6. Prévision non admissible
    """
    if not prepared.is_eligible or horizon <= 0:
        return {
            "is_operationally_qualified": False,
            "operational_status": "Prévision non admissible",
            "model_key": model_key,
            "horizon": int(horizon),
            "frequency": prepared.frequency,
            "ratio_mae_vs_naive_test": None,
            "ratio_mae_vs_seasonal_naive_test": None,
            "test_sample_size": int(n_test),
            "unmet_criteria": [prepared.ineligibility_reason or "série ou horizon non admissible"],
            "reserves": [],
        }

    cmp_row = comparison_df[comparison_df["model_key"] == model_key] if not comparison_df.empty else pd.DataFrame()
    ratio_naive = (
        float(cmp_row["Ratio MAE vs Naïf (Test)"].iloc[0])
        if (not cmp_row.empty and "Ratio MAE vs Naïf (Test)" in cmp_row.columns and pd.notna(cmp_row["Ratio MAE vs Naïf (Test)"].iloc[0]))
        else None
    )
    ratio_snaive = (
        float(cmp_row["Ratio MAE vs Naïf Sais. (Test)"].iloc[0])
        if (not cmp_row.empty and "Ratio MAE vs Naïf Sais. (Test)" in cmp_row.columns and pd.notna(cmp_row["Ratio MAE vs Naïf Sais. (Test)"].iloc[0]))
        else None
    )
    t_met = model_artifact.get("test_metrics", {})
    picp95 = t_met.get("picp_95")
    bt_std = (
        float(cmp_row["Backtest std MASE"].iloc[0])
        if (not cmp_row.empty and "Backtest std MASE" in cmp_row.columns and pd.notna(cmp_row["Backtest std MASE"].iloc[0]))
        else None
    )

    min_test_req = 6 if prepared.frequency == "MS" else 3
    unmet_criteria: list[str] = []
    reserves: list[str] = []

    if n_test < min_test_req:
        unmet_criteria.append(f"fenêtre de test trop courte (n = {n_test} < {min_test_req})")
    if reconstructed_pct >= 50.0:
        unmet_criteria.append(f"historique majoritairement reconstruit ({reconstructed_pct:.1f} %)")
    if prepared.is_stale_origin:
        unmet_criteria.append(f"origine décalée de {prepared.reporting_lag_months} mois ({prepared.observed_through})")
    if horizon > n_test:
        unmet_criteria.append(f"horizon demandé ({horizon}) supérieur à la fenêtre de test évaluée ({n_test})")
    if ratio_naive is None or ratio_naive >= 1.0:
        unmet_criteria.append(
            f"ne bat pas la persistance naïve sur Test (ratio = {ratio_naive:.3f})"
            if ratio_naive is not None
            else "ratio MAE vs Naïf non calculable"
        )
    if prepared.frequency == "MS" and ratio_snaive is not None and ratio_snaive >= 1.0:
        unmet_criteria.append(f"ne bat pas le Naïf saisonnier sur Test (ratio = {ratio_snaive:.3f})")
    if picp95 is None or picp95 < 75.0:
        unmet_criteria.append(
            f"couverture empirique IC 95 % insuffisante ({picp95:.1f} % sur n = {n_test})"
            if picp95 is not None
            else "couverture IC 95 % indisponible"
        )
    if multi_period_agg_ratio is not None and multi_period_agg_ratio >= 1.05:
        unmet_criteria.append(
            f"instabilité multi-périodes ({multi_period_windows} fenêtres disjointes : ratio MAE agrégé = {multi_period_agg_ratio:.3f} ≥ 1,05)"
        )

    # Réserves même si les seuils de base du holdout sont franchis
    if ratio_naive is not None and 0.95 < ratio_naive < 1.0:
        gain_pct = (1.0 - ratio_naive) * 100.0
        reserves.append(f"gain marginal face au Naïf ({gain_pct:.2f} %, ratio = {ratio_naive:.3f})")
    if picp95 is not None and 75.0 <= picp95 < 85.0:
        reserves.append(f"couverture empirique IC 95 % limitée ({picp95:.1f} % sur n = {n_test})")
    if multi_period_agg_ratio is not None and 0.95 < multi_period_agg_ratio < 1.05:
        reserves.append(
            f"avantage multi-périodes modeste ({multi_period_windows} fenêtres : ratio agrégé = {multi_period_agg_ratio:.3f})"
        )
    if multi_period_agg_ratio is None:
        reserves.append("évaluation fondée sur la seule dernière fenêtre holdout (hors multi-périodes)")
    if bt_std is not None and bt_std > 0.35:
        reserves.append(f"variabilité entre plis de backtesting élevée (std MASE = {bt_std:.2f})")

    # Attribution hiérarchique du statut exact parmi les 6 statuts
    if n_test < min_test_req:
        status = "Données insuffisantes"
        is_qualified = False
    elif reconstructed_pct >= 50.0 or prepared.is_stale_origin:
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
        "frequency": prepared.frequency,
        "ratio_mae_vs_naive_test": ratio_naive,
        "ratio_mae_vs_seasonal_naive_test": ratio_snaive,
        "multi_period_agg_ratio": round(multi_period_agg_ratio, 3) if multi_period_agg_ratio is not None else None,
        "test_sample_size": int(n_test),
        "unmet_criteria": unmet_criteria,
        "reserves": reserves,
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
    Exécute une contre-épreuve chronologique multi-périodes sans aucune fuite future :
    pour chaque date de coupure `cutoff`, tronque strictement `df` à `Date <= cutoff`,
    ré-exécute la sélection de modèle sur Train/Validation uniquement, et évalue sur les
    12 derniers mois (ou fenêtre de test disjointe).
    """
    from src.forecasting.data_preparation import prepare_forecast_series

    if df is None or df.empty or "Date" not in df.columns:
        return {"windows_df": pd.DataFrame(), "aggregate_ratio_naive": None, "n_windows": 0, "n_beats_naive": 0}

    work = df.copy()
    work["_dt_cut"] = pd.to_datetime(work["Date"], errors="coerce")
    rows: list[dict[str, Any]] = []
    tot_model_ae = 0.0
    tot_naive_ae = 0.0
    tot_snaive_ae = 0.0
    tot_n = 0
    tot_n_sn = 0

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
            horizon=horizon,
            selected_models=selected_models,
            allow_non_negative=allow_non_negative,
        )
        if not pipe.get("success"):
            continue

        bk = pipe["best_model_key"]
        bart = pipe["models"][bk]
        cmp = pipe["comparison_df"]
        brow = cmp[cmp["model_key"] == bk].iloc[0]
        nrow = cmp[cmp["model_key"] == "naive"].iloc[0] if (cmp["model_key"] == "naive").any() else None
        snrow = cmp[cmp["model_key"] == "seasonal_naive"].iloc[0] if (cmp["model_key"] == "seasonal_naive").any() else None

        n_te = int(pipe["split_meta"]["n_test"])
        m_mae = float(brow["Test MAE"]) if pd.notna(brow["Test MAE"]) else np.nan
        nv_mae = float(nrow["Test MAE"]) if (nrow is not None and pd.notna(nrow["Test MAE"])) else np.nan
        sn_mae = float(snrow["Test MAE"]) if (snrow is not None and pd.notna(snrow["Test MAE"])) else np.nan
        r_nv = float(brow["Ratio MAE vs Naïf (Test)"]) if pd.notna(brow["Ratio MAE vs Naïf (Test)"]) else np.nan
        r_sn = float(brow["Ratio MAE vs Naïf Sais. (Test)"]) if pd.notna(brow["Ratio MAE vs Naïf Sais. (Test)"]) else np.nan

        if np.isfinite(m_mae) and np.isfinite(nv_mae) and n_te > 0:
            tot_model_ae += m_mae * n_te
            tot_naive_ae += nv_mae * n_te
            tot_n += n_te
        if np.isfinite(m_mae) and np.isfinite(sn_mae) and n_te > 0:
            tot_snaive_ae += sn_mae * n_te
            tot_n_sn += n_te

        rows.append(
            {
                "Date de coupure": cut_dt.strftime("%Y-%m"),
                "Fenêtre de test": f"{pipe['split_meta']['test_start']} → {pipe['split_meta']['test_end']}",
                "n_test": n_te,
                "Modèle retenu (Val.)": bart["model_label"],
                "model_key": bk,
                "MAE modèle": round(m_mae, 3) if np.isfinite(m_mae) else np.nan,
                "MAE Naïf": round(nv_mae, 3) if np.isfinite(nv_mae) else np.nan,
                "Ratio MAE vs Naïf": round(r_nv, 3) if np.isfinite(r_nv) else np.nan,
                "Ratio MAE vs Naïf sais.": round(r_sn, 3) if np.isfinite(r_sn) else np.nan,
                "sMAPE (%)": bart["test_metrics"].get("smape"),
                "Biais moyen": bart["test_metrics"].get("bias"),
                "Couv. IC 80 %": bart["test_metrics"].get("picp_80"),
                "Couv. IC 95 %": bart["test_metrics"].get("picp_95"),
            }
        )

    wdf = pd.DataFrame(rows)
    agg_ratio = round(tot_model_ae / tot_naive_ae, 3) if (tot_naive_ae > 1e-12 and tot_n > 0) else None
    agg_sratio = round(tot_model_ae / tot_snaive_ae, 3) if (tot_snaive_ae > 1e-12 and tot_n_sn > 0) else None
    n_beats = int((wdf["Ratio MAE vs Naïf"] < 1.0).sum()) if not wdf.empty else 0
    return {
        "windows_df": wdf,
        "aggregate_ratio_naive": agg_ratio,
        "aggregate_ratio_snaive": agg_sratio,
        "total_test_months": tot_n,
        "n_windows": int(len(wdf)),
        "n_beats_naive": n_beats,
    }
