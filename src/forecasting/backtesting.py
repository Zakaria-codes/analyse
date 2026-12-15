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
    Retourne `(train_end, val_end)` définissant 3 blocs strictement chronologiques :
      - Train : `[0 : train_end]`
      - Validation : `[train_end : val_end]` (tuning & sélection de modèle)
      - Test final intact : `[val_end : n]`
    """
    if frequency == "YS":
        test_len = max(1, min(3, n // 4))
        val_len = max(1, min(3, n // 4))
    else:
        if n >= 60:
            test_len = 12
            val_len = 12
        elif n >= 36:
            test_len = 6
            val_len = 6
        else:
            test_len = max(3, n // 5)
            val_len = max(3, n // 5)

    val_end = max(6, n - test_len)
    train_end = max(4, val_end - val_len)
    return train_end, val_end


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
) -> dict[str, Any]:
    """
    Exécute un backtesting à origine glissante (expanding window / TimeSeriesSplit)
    afin de mesurer la stabilité hors échantillon multi-origines et calibrer les résidus.
    Lorsque `align_to_year_end=True` (séries mensuelles désagrégées sur bilans annuels),
    aligne les coupures sur des fins d'année civile (décembre) pour prévenir la fuite
    intra-annuelle liée au total annuel officiel.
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

        res = fit_and_forecast(
            model_key,
            d_tr,
            y_tr,
            horizon=len(y_te),
            frequency=frequency,
            exog_df=exog_df,
            hyperparams=hyperparams,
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

    # Agrégation annuelle stricte selon la nature stock vs flux vs taux
    agg_fn = "sum" if prepared.stock_or_flow == "flux" else ("last" if prepared.stock_or_flow == "stock" else "mean")
    rows = []
    for yr, g in combined.groupby("Annee"):
        # Ne pas afficher une année historique incomplète en flux si < 12 mois (sauf année en cours combinée avec projection)
        if prepared.frequency == "MS" and prepared.stock_or_flow == "flux" and len(g) < 12:
            continue
        is_proj = "Projection" in g["type"].values
        val = float(getattr(g["value"], agg_fn)())
        lo80 = float(getattr(g["lower_80"], agg_fn)())
        hi80 = float(getattr(g["upper_80"], agg_fn)())
        lo95 = float(getattr(g["lower_95"], agg_fn)())
        hi95 = float(getattr(g["upper_95"], agg_fn)())
        rows.append(
            {
                "Année": int(yr),
                "Statut": "Projection (conditionnelle)" if is_proj else "Historique",
                "Valeur annuelle": round(val, 2),
                "IC 80 % bas": round(lo80, 2),
                "IC 80 % haut": round(hi80, 2),
                "IC 95 % bas": round(lo95, 2),
                "IC 95 % haut": round(hi95, 2),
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

        # 2. Backtesting rolling-origin strictement sur Train + Validation (avant le jeu Test intact)
        bt = run_rolling_origin_backtest(
            m_key,
            d_tv,
            y_tv,
            prepared.exog_df,
            frequency=prepared.frequency,
            n_splits=4,
            horizon=min(6, max(2, len(y_val))),
            hyperparams=best_hp,
            allow_non_negative=allow_non_negative,
            align_to_year_end=align_year_end,
        )

        # Couverture pré-test sur la fenêtre Validation (à partir des résidus Train / Backtest uniquement)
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
        sigma_val_check = estimate_residual_scale(tr_fit.residuals_in_sample, bt["residuals"])
        val_pis_check = compute_prediction_intervals(val_pred, sigma_val_check, model_key=m_key, allow_non_negative=allow_non_negative)
        val_picp_80 = compute_interval_coverage(y_val, val_pis_check["lower_80"], val_pis_check["upper_80"])

        # 3. Évaluation finale sur le jeu Test intact (entraîné sur Train + Validation)
        #    Calibration d'incertitude STRICTEMENT pré-test (backtest + validation multi-pas + en échantillon)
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
        sigma_te = estimate_residual_scale(te_res.residuals_in_sample, bt["residuals"], validation_residuals=val_residuals)
        te_pis = compute_prediction_intervals(te_res.point_forecast, sigma_te, model_key=m_key, allow_non_negative=allow_non_negative)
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

        # 4. Ré-entraînement complet sur 100 % de l'historique pour la prévision future
        # Calibration d'incertitude STRICTEMENT pré-test (sans jamais consulter y_te)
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
            "sigma_fut": sigma_fut,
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
    best_key, rationale_fr = select_best_model(comparison_df, reconstructed_pct=reconstructed_pct)
    best_art = model_artifacts[best_key]

    vintage_audit = {
        "reconstructed_pct": reconstructed_pct,
        "year_end_aligned_backtest": bool(best_art["backtest"].get("year_end_aligned", False)),
        "evaluation_regime": (
            "Évaluation temps réel réaliste (série 100 % officielle mensuelle)"
            if reconstructed_pct < 5.0
            else (
                "Évaluation rétrospective contrainte (données mensuelles désagrégées sur bilans annuels ; "
                "coupures backtesting alignées sur fins d'année civile pour éviter la fuite intra-annuelle)"
            )
        ),
    }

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
    }
