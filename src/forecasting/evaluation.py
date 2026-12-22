"""
Métriques d'évaluation et sélection scientifique de modèles de prévision.

Calcule : MAE, RMSE, MAPE (uniquement si valide), sMAPE, MASE, R² (complémentaire)
et couverture empirique des intervalles de prévision à 80 % et 95 % (PICP).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.forecasting.uncertainty import compute_interval_coverage

SIMPLE_BASELINES = {"naive", "seasonal_naive", "moving_average", "exponential_smoothing"}


def compute_forecast_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_train: np.ndarray,
    season: int = 12,
    lower_80: np.ndarray | None = None,
    upper_80: np.ndarray | None = None,
    lower_95: np.ndarray | None = None,
    upper_95: np.ndarray | None = None,
) -> dict[str, float | None]:
    """Calcule l'ensemble des métriques standard de prévision hors échantillon."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    ytr = np.asarray(y_train, dtype=float)
    mask = np.isfinite(yt) & np.isfinite(yp)
    yt = yt[mask]
    yp = yp[mask]

    if len(yt) == 0:
        return {
            "mae": None,
            "rmse": None,
            "mape": None,
            "smape": None,
            "mase": None,
            "bias": None,
            "r2": None,
            "picp_80": None,
            "picp_95": None,
        }

    err = yt - yp
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    bias = float(np.mean(yp - yt))  # > 0 : surestimation moyenne ; < 0 : sous-estimation moyenne

    # MAPE uniquement si toutes les valeurs réelles sont strictement non nulles
    if np.all(np.abs(yt) > 1e-6):
        mape = float(np.mean(np.abs(err / yt)) * 100.0)
    else:
        mape = None

    denom_smape = np.abs(yt) + np.abs(yp)
    valid_s = denom_smape > 1e-9
    smape = float(np.mean(2.0 * np.abs(err[valid_s]) / denom_smape[valid_s]) * 100.0) if np.any(valid_s) else None

    # MASE : ratio MAE / MAE naïve en échantillon (lag saisonnier si n_train > season, sinon lag 1)
    m = season if len(ytr) > season + 2 else 1
    if len(ytr) > m:
        naive_scale = float(np.mean(np.abs(ytr[m:] - ytr[:-m])))
        mase = float(mae / naive_scale) if naive_scale > 1e-9 else None
    else:
        mase = None

    # R² complémentaire (uniquement si variance réelle > 0 et n >= 2)
    if len(yt) >= 2 and not np.isclose(np.std(yt), 0.0):
        ss_res = float(np.sum(err ** 2))
        ss_tot = float(np.sum((yt - np.mean(yt)) ** 2))
        r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else None
    else:
        r2 = None

    picp_80 = compute_interval_coverage(yt, lower_80[mask], upper_80[mask]) if (lower_80 is not None and upper_80 is not None) else None
    picp_95 = compute_interval_coverage(yt, lower_95[mask], upper_95[mask]) if (lower_95 is not None and upper_95 is not None) else None

    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "mape": round(mape, 2) if mape is not None else None,
        "smape": round(smape, 2) if smape is not None else None,
        "mase": round(mase, 3) if mase is not None else None,
        "bias": round(bias, 3),
        "r2": round(r2, 3) if r2 is not None else None,
        "picp_80": picp_80,
        "picp_95": picp_95,
    }


def select_best_model(
    comparison_df: pd.DataFrame,
    reconstructed_pct: float = 0.0,
) -> tuple[str, str]:
    """
    Sélectionne automatiquement le meilleur modèle sur la base stricte des performances
    de validation et de la stabilité en backtesting (jamais sur le jeu Test final),
    avec principe de parcimonie renforcé lorsque la série est majoritairement reconstruite
    ou lorsque les modèles complexes ne battent pas la référence naïve en backtesting.
    """
    if comparison_df is None or comparison_df.empty:
        return "naive", "Aucun modèle évalué ; repli sur la référence naïve."

    work = comparison_df.copy()
    score_col = "Val MASE" if work["Val MASE"].notna().any() else "Val sMAPE (%)"
    work = work.dropna(subset=[score_col]).copy()
    if work.empty:
        first_key = str(comparison_df["model_key"].iloc[0])
        return first_key, "Scores de validation indisponibles ; premier modèle éligible retenu."

    # Score combiné pré-test : Validation + Backtesting glissant + pénalité d'instabilité
    bt_std = work["Backtest std MASE"].fillna(0.0) if "Backtest std MASE" in work.columns else 0.0
    if score_col == "Val MASE" and "Backtest MASE" in work.columns and work["Backtest MASE"].notna().any():
        bt_mase = work["Backtest MASE"].fillna(work["Val MASE"])
        work["_selection_score"] = 0.50 * work["Val MASE"].astype(float) + 0.50 * bt_mase.astype(float) + 0.15 * bt_std
    else:
        work["_selection_score"] = work[score_col].astype(float) + 0.15 * bt_std

    # Pénalité pré-test en cas de sous-couverture sévère des intervalles sur la fenêtre Validation (jamais sur Test)
    if "Val Couv. IC 80 %" in work.columns:
        val_cov = work["Val Couv. IC 80 %"].fillna(80.0).astype(float)
        under_cov_pen = np.where(val_cov < 50.0, 0.15 * (50.0 - val_cov) / 50.0, 0.0)
        work["_selection_score"] = work["_selection_score"] + under_cov_pen

    work = work.sort_values("_selection_score", ascending=True).reset_index(drop=True)

    top_row = work.iloc[0]
    best_key = str(top_row["model_key"])
    best_score = float(top_row["_selection_score"])

    # Règle de parcimonie scientifique (100 % pré-test, sans jamais consulter le jeu Test) :
    #   1. Si la série est majoritairement reconstruite (>= 50 %) ET qu'aucun modèle complexe
    #      ne démontre un Backtest MASE < 1,0 (incapable de battre la référence naïve en backtesting),
    #      privilégier systématiquement la meilleure baseline simple robuste.
    #   2. Sinon, appliquer une marge de parcimonie de 15 % sur série reconstruite (2 % sur série officielle).
    high_recon = reconstructed_pct >= 50.0
    top_bt_mase = float(top_row["Backtest MASE"]) if ("Backtest MASE" in top_row and pd.notna(top_row["Backtest MASE"])) else 0.0
    parsimony_factor = 1.15 if high_recon else 1.02

    if best_key not in SIMPLE_BASELINES:
        simple_rows = work[work["model_key"].isin(SIMPLE_BASELINES)]
        if not simple_rows.empty:
            best_simple = simple_rows.iloc[0]
            simple_score = float(best_simple["_selection_score"])
            no_complex_bt_skill = bool(high_recon and top_bt_mase >= 1.0)
            if no_complex_bt_skill or (simple_score <= best_score * parsimony_factor):
                best_key = str(best_simple["model_key"])
                reason_ctx = (
                    f"série à {reconstructed_pct:.1f} % reconstruite et Backtest MASE du meilleur modèle complexe = {top_bt_mase:.3f} ≥ 1,0"
                    if no_complex_bt_skill
                    else (
                        f"série à {reconstructed_pct:.1f} % reconstruite (marge parcimonie 15 %)"
                        if high_recon
                        else "écart < 2 % en validation"
                    )
                )
                rationale = (
                    f"« {best_simple['Modèle']} » retenu par principe de parcimonie ({reason_ctx}) : "
                    f"baseline robuste ({score_col} = {best_simple[score_col]:.3f}) préférée au modèle complexe "
                    f"« {top_row['Modèle']} » ({score_col} = {top_row[score_col]:.3f}) afin d'éviter le sur-ajustement "
                    "sur données reconstruites ou ruptures structurelles. Le jeu de test final est resté strictement intact."
                )
                return best_key, rationale

    mase_note = ""
    if "Val MASE" in top_row and pd.notna(top_row["Val MASE"]):
        val_mase = float(top_row["Val MASE"])
        mase_note = (
            f" (MASE validation = {val_mase:.3f}, rapporté à l'erreur naïve intra-entraînement ; "
            "comparer aux baselines hors échantillon via « Ratio MAE vs Naïf (Test) »)"
        )
    rationale = (
        f"« {top_row['Modèle']} » sélectionné automatiquement sur la validation chronologique et la stabilité "
        f"en backtesting ({score_col} = {top_row[score_col]:.3f}){mase_note}. "
        "Le jeu de test final est resté strictement intact jusqu'à l'évaluation finale."
    )
    return best_key, rationale
