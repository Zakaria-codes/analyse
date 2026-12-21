"""
Moteur de régression et analyse explicative — Mobility Insights Casablanca–Settat.

Implémente avec validation chronologique stricte (zéro data leakage) :
  - Régression linéaire simple et multiple (MCO / statsmodels OLS)
  - Régression polynomiale (degré 2 ou 3 sur 1 prédicteur lorsque justifié)
  - Régression robuste (Huber RLM)
  - Régression régularisée (Ridge / Lasso avec standardisation apprise uniquement sur Train)
  - Métriques Train/Test : R², R² ajusté, MAE, RMSE
  - Diagnostics complets : VIF (multicolinéarité), Breusch–Pagan (hétéroscédasticité),
    Durbin–Watson & Ljung–Box (autocorrélation résiduelle), distance de Cook (points influents),
    détection du surapprentissage.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from statsmodels.regression.linear_model import OLS
from statsmodels.robust.norms import HuberT
from statsmodels.robust.robust_linear_model import RLM
from statsmodels.stats.diagnostic import acorr_ljungbox, het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson
from statsmodels.tools.tools import add_constant


def _r2(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    return float(1.0 - ss_res / ss_tot) if ss_tot > 0 else 0.0


def _mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def _rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def _build_chronological_cv_folds(
    n: int,
    p: int,
    train_dates: np.ndarray | None = None,
) -> list[tuple[np.ndarray, np.ndarray, str | None, str | None]]:
    """
    AUD-025 : construit des plis de validation croisée à fenêtre croissante STRICTEMENT sur dates
    calendaires uniques triées lorsque `train_dates` est fourni (jamais de découpage d'un même mois
    entre territoires frères). Retourne une liste de `(train_mask, val_mask, tr_max_date, va_min_date)`.
    """
    folds: list[tuple[np.ndarray, np.ndarray, str | None, str | None]] = []
    if train_dates is not None and len(train_dates) == n:
        dt_arr = pd.to_datetime(train_dates).to_numpy()
        uniq_dates = np.sort(np.unique(dt_arr))
        n_d = len(uniq_dates)
        if n_d < 3:
            return folds
        k_folds = min(5, max(2, n_d // 4))
        date_bounds = np.linspace(0, n_d, k_folds + 2, dtype=int)
        for f in range(1, k_folds + 1):
            d_tr_end = int(date_bounds[f])
            d_va_end = int(date_bounds[f + 1])
            if d_tr_end < 2 or d_va_end <= d_tr_end:
                continue
            tr_cut = uniq_dates[d_tr_end - 1]
            va_cut = uniq_dates[d_va_end - 1]
            tr_mask = dt_arr <= tr_cut
            va_mask = (dt_arr > tr_cut) & (dt_arr <= va_cut)
            if int(tr_mask.sum()) < p + 2 or int(va_mask.sum()) == 0:
                continue
            folds.append(
                (
                    tr_mask,
                    va_mask,
                    pd.Timestamp(tr_cut).strftime("%Y-%m-%d"),
                    pd.Timestamp(uniq_dates[d_tr_end]).strftime("%Y-%m-%d"),
                )
            )
        return folds

    k_folds = min(5, max(2, n // 6))
    fold_bounds = np.linspace(0, n, k_folds + 2, dtype=int)
    for f in range(1, k_folds + 1):
        tr_end = int(fold_bounds[f])
        va_end = int(fold_bounds[f + 1])
        if tr_end < p + 2 or va_end <= tr_end:
            continue
        tr_mask = np.zeros(n, dtype=bool)
        va_mask = np.zeros(n, dtype=bool)
        tr_mask[:tr_end] = True
        va_mask[tr_end:va_end] = True
        folds.append((tr_mask, va_mask, None, None))
    return folds


def _fit_ridge_cv_numpy(
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    train_dates: np.ndarray | None = None,
    return_folds: bool = False,
) -> tuple[Any, ...]:
    """
    RidgeCV strictement chronologique à fenêtre croissante sur dates uniques (MI-034, AUD-025) :
    aucune date n'est partagée entre pli train et pli validation et toute standardisation est locale au pli.
    """
    alphas = np.logspace(-3, 3, 25)
    n, p = X_tr.shape
    folds = _build_chronological_cv_folds(n, p, train_dates=train_dates)

    best_alpha = float(alphas[0])
    best_mse = float("inf")
    eye_p = np.eye(p)

    for a in alphas:
        mses = []
        for tr_mask, va_mask, _, _ in folds:
            X_f = X_tr[tr_mask]
            y_f_raw = y_tr[tr_mask]
            mu_x_f = np.mean(X_f, axis=0)
            sd_x_f = np.std(X_f, axis=0, ddof=0)
            sd_x_f = np.where(sd_x_f > 1e-12, sd_x_f, 1.0)
            X_f_sc = (X_f - mu_x_f) / sd_x_f
            X_v_sc = (X_tr[va_mask] - mu_x_f) / sd_x_f
            mu_y_f = float(np.mean(y_f_raw))
            beta = np.linalg.solve(X_f_sc.T @ X_f_sc + a * eye_p, X_f_sc.T @ (y_f_raw - mu_y_f))
            pred = mu_y_f + X_v_sc @ beta
            mses.append(float(np.mean((y_tr[va_mask] - pred) ** 2)))
        score = float(np.mean(mses)) if mses else float("inf")
        if score < best_mse:
            best_mse = score
            best_alpha = float(a)

    y_mean = float(np.mean(y_tr))
    yc = y_tr - y_mean
    beta_final = np.linalg.solve(X_tr.T @ X_tr + best_alpha * eye_p, X_tr.T @ yc)
    fold_dates = [(t_max, v_min) for _, _, t_max, v_min in folds]
    if return_folds:
        return beta_final, y_mean, best_alpha, fold_dates
    return beta_final, y_mean, best_alpha


def _lasso_coord_descent(X: np.ndarray, yc: np.ndarray, alpha: float, max_iter: int = 1000, tol: float = 1e-6) -> np.ndarray:
    """Descente de coordonnées exacte pour la régression Lasso (X standardisé)."""
    n, p = X.shape
    beta = np.zeros(p, dtype=float)
    col_norm_sq = np.sum(X ** 2, axis=0)
    resid = yc.copy()
    lam = n * alpha

    for _ in range(max_iter):
        max_delta = 0.0
        for j in range(p):
            if col_norm_sq[j] <= 1e-12:
                continue
            old_b = beta[j]
            resid += X[:, j] * old_b
            rho = float(np.dot(X[:, j], resid))
            if rho > lam:
                new_b = (rho - lam) / col_norm_sq[j]
            elif rho < -lam:
                new_b = (rho + lam) / col_norm_sq[j]
            else:
                new_b = 0.0
            beta[j] = new_b
            resid -= X[:, j] * new_b
            max_delta = max(max_delta, abs(new_b - old_b))
        if max_delta < tol:
            break
    return beta


def _fit_lasso_cv_numpy(
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    train_dates: np.ndarray | None = None,
    return_folds: bool = False,
) -> tuple[Any, ...]:
    """LassoCV strictement chronologique à fenêtre croissante sur dates uniques avec centrage local par pli (MI-034, AUD-025)."""
    n, p = X_tr.shape
    y_mean = float(np.mean(y_tr))
    yc = y_tr - y_mean
    alpha_max = float(np.max(np.abs(X_tr.T @ yc)) / max(1, n))
    if alpha_max <= 1e-12:
        if return_folds:
            return np.zeros(p), y_mean, 0.01, []
        return np.zeros(p), y_mean, 0.01

    alphas = np.geomspace(alpha_max * 1e-3, alpha_max, 20)
    folds = _build_chronological_cv_folds(n, p, train_dates=train_dates)

    best_alpha = float(alphas[0])
    best_mse = float("inf")
    for a in alphas:
        mses = []
        for tr_mask, va_mask, _, _ in folds:
            X_f = X_tr[tr_mask]
            y_f_raw = y_tr[tr_mask]
            mu_x_f = np.mean(X_f, axis=0)
            sd_x_f = np.std(X_f, axis=0, ddof=0)
            sd_x_f = np.where(sd_x_f > 1e-12, sd_x_f, 1.0)
            X_f_sc = (X_f - mu_x_f) / sd_x_f
            X_v_sc = (X_tr[va_mask] - mu_x_f) / sd_x_f
            mu_y_f = float(np.mean(y_f_raw))
            beta = _lasso_coord_descent(X_f_sc, y_f_raw - mu_y_f, alpha=float(a))
            pred = mu_y_f + X_v_sc @ beta
            mses.append(float(np.mean((y_tr[va_mask] - pred) ** 2)))
        score = float(np.mean(mses)) if mses else float("inf")
        if score < best_mse:
            best_mse = score
            best_alpha = float(a)

    beta_final = _lasso_coord_descent(X_tr, yc, alpha=best_alpha)
    fold_dates = [(t_max, v_min) for _, _, t_max, v_min in folds]
    if return_folds:
        return beta_final, y_mean, best_alpha, fold_dates
    return beta_final, y_mean, best_alpha


def run_explanatory_regression(
    df_panel: pd.DataFrame,
    target_col: str,
    feature_cols: list[str],
    model_type: str = "ols",
    poly_degree: int = 2,
    train_ratio: float = 0.8,
    date_col: str = "_date",
    alpha: float = 0.05,
    is_reconstructed: bool = False,
) -> dict[str, Any]:
    """
    Estime un modèle de régression explicatif avec séparation chronologique stricte Train/Test
    (aucun split aléatoire sur séries temporelles -> prévention totale du data leakage).
    """
    if df_panel.empty or target_col not in df_panel.columns:
        return {"success": False, "message": "Variable cible indisponible dans le panel aligné."}

    clean_features = [c for c in feature_cols if c in df_panel.columns and c != target_col]
    if not clean_features:
        return {"success": False, "message": "Sélectionnez au moins une variable explicative valide."}

    cols_needed = ([date_col] if date_col in df_panel.columns else []) + [target_col] + clean_features
    work = df_panel[cols_needed].copy()
    for c in [target_col] + clean_features:
        work[c] = pd.to_numeric(work[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    work = work.dropna(subset=[target_col] + clean_features).copy()

    if date_col in work.columns:
        work = work.sort_values(date_col).reset_index(drop=True)
    else:
        work = work.reset_index(drop=True)

    n_total = int(len(work))
    if n_total < 12:
        return {
            "success": False,
            "message": f"Échantillon aligné insuffisant (n = {n_total} < 12 requis).",
        }

    # MI-035 & AUD-025 : Split chronologique strict sur DATES UNIQUES (ne jamais couper un même mois entre Train et Test)
    outer_cutoff_date: str | None = None
    if date_col in work.columns:
        uniq_dates = np.sort(work[date_col].dropna().unique())
        n_dates = len(uniq_dates)
        if n_dates < 4:
            return {
                "success": False,
                "message": f"Nombre de dates calendaires uniques insuffisant ({n_dates} < 4) pour un découpage chronologique sans fuite contemporaine (AUD-025).",
            }
        cut_d_idx = max(2, min(n_dates - 1, int(np.floor(n_dates * np.clip(train_ratio, 0.6, 0.9)))))
        cutoff_date = uniq_dates[cut_d_idx - 1]
        outer_cutoff_date = pd.Timestamp(cutoff_date).strftime("%Y-%m-%d")
        train_mask = (work[date_col] <= cutoff_date).to_numpy()
        split_idx = int(train_mask.sum())
    else:
        split_idx = int(np.floor(n_total * np.clip(train_ratio, 0.6, 0.9)))
        split_idx = max(len(clean_features) + 4, min(n_total - 3, split_idx))

    if split_idx < 6 or (n_total - split_idx) < 2:
        return {"success": False, "message": "Impossible de former un découpage Train/Test chronologique disjoint."}

    # MI-035 : filtrage de variance des variables explicatives exclusivement sur TRAIN (zéro fuite Test)
    train_slice = work.iloc[:split_idx]
    non_const_features = [c for c in clean_features if not np.isclose(train_slice[c].std(ddof=1), 0.0)]
    dropped_const = [c for c in clean_features if c not in non_const_features]
    if not non_const_features:
        return {"success": False, "message": "Toutes les variables explicatives sont constantes sur l'échantillon d'entraînement."}

    if np.isclose(train_slice[target_col].std(ddof=1), 0.0):
        return {"success": False, "message": "La variable cible est constante sur l'entraînement (variance nulle) : régression impossible."}

    min_required = max(12, len(non_const_features) * 4 + 4)
    if n_total < min_required:
        return {
            "success": False,
            "message": f"Échantillon aligné insuffisant (n = {n_total} < {min_required} requis pour {len(non_const_features)} variable(s) explicative(s)).",
        }

    m_type = model_type.lower()
    design_cols = list(non_const_features)
    X_full = work[non_const_features].copy()
    if m_type == "polynomial":
        if len(non_const_features) != 1:
            return {
                "success": False,
                "message": "La régression polynomiale est réservée à un seul prédicteur principal pour limiter le surapprentissage.",
            }
        deg = int(np.clip(poly_degree, 2, 3))
        base_col = non_const_features[0]
        for d in range(2, deg + 1):
            design_cols.append(f"{base_col}^{d}")

    y_all = work[target_col].to_numpy(dtype=float)
    y_train, y_test = y_all[:split_idx], y_all[split_idx:]

    if m_type == "polynomial":
        base_col = non_const_features[0]
        x_raw = work[base_col].to_numpy(dtype=float)
        mu_tr = float(np.mean(x_raw[:split_idx]))
        sd_tr = float(np.std(x_raw[:split_idx], ddof=1)) or 1.0
        z_all = (x_raw - mu_tr) / sd_tr
        X_mat_all = np.column_stack([z_all ** d for d in range(1, int(np.clip(poly_degree, 2, 3)) + 1)])
        X_full = pd.DataFrame(X_mat_all, columns=design_cols, index=work.index)

    X_train_df = X_full.iloc[:split_idx].copy()
    X_test_df = X_full.iloc[split_idx:].copy()

    # Standardisation apprise UNIQUEMENT sur Train (zéro data leakage)
    X_tr_arr = X_train_df.to_numpy(dtype=float)
    X_te_arr = X_test_df.to_numpy(dtype=float)
    tr_mean = np.mean(X_tr_arr, axis=0)
    tr_scale = np.std(X_tr_arr, axis=0, ddof=0)
    tr_scale = np.where(tr_scale > 1e-12, tr_scale, 1.0)
    X_train_sc = (X_tr_arr - tr_mean) / tr_scale
    X_test_sc = (X_te_arr - tr_mean) / tr_scale
    y_train_sd = float(np.std(y_train, ddof=1)) or 1.0

    coef_rows: list[dict[str, Any]] = []
    intercept_val = 0.0
    bp_p = None
    cooks_d = np.full(len(y_train), np.nan)
    inner_cv_folds: list[tuple[str | None, str | None]] = []
    model_warnings: list[str] = []
    if dropped_const:
        model_warnings.append(f"Variable(s) constante(s) retirée(s) automatiquement : {', '.join(dropped_const)}.")

    if m_type in ("ols", "polynomial"):
        X_tr_sm = add_constant(X_train_df, has_constant="add")
        X_te_sm = add_constant(X_test_df, has_constant="add")
        fit = OLS(y_train, X_tr_sm).fit()
        y_pred_train = np.asarray(fit.predict(X_tr_sm), dtype=float)
        y_pred_test = np.asarray(fit.predict(X_te_sm), dtype=float)
        intercept_val = float(fit.params.iloc[0])
        conf = fit.conf_int(alpha=alpha)

        try:
            infl = fit.get_influence()
            cooks_d = np.asarray(infl.cooks_distance[0], dtype=float)
        except (ValueError, np.linalg.LinAlgError, ZeroDivisionError) as exc:
            model_warnings.append(f"Distance de Cook indisponible ({exc}).")
        try:
            _, bp_p, _, _ = het_breuschpagan(fit.resid, X_tr_sm)
            bp_p = float(bp_p)
        except (ValueError, np.linalg.LinAlgError, ZeroDivisionError) as exc:
            bp_p = None
            model_warnings.append(f"Test de Breusch–Pagan indisponible ({exc}).")

        for idx_c, col in enumerate(design_cols):
            b = float(fit.params[col])
            std_beta = float(b * (tr_scale[idx_c] / y_train_sd))
            coef_rows.append(
                {
                    "Variable": col,
                    "Coefficient": b,
                    "Erreur std": float(fit.bse[col]),
                    "IC bas": float(conf.loc[col, 0]),
                    "IC haut": float(conf.loc[col, 1]),
                    "p-value": float(fit.pvalues[col]),
                    "Beta standardisé": std_beta,
                }
            )
    elif m_type == "robust":
        X_tr_sm = add_constant(X_train_df, has_constant="add")
        X_te_sm = add_constant(X_test_df, has_constant="add")
        fit = RLM(y_train, X_tr_sm, M=HuberT()).fit()
        y_pred_train = np.asarray(fit.predict(X_tr_sm), dtype=float)
        y_pred_test = np.asarray(fit.predict(X_te_sm), dtype=float)
        intercept_val = float(fit.params.iloc[0])
        conf = fit.conf_int(alpha=alpha)
        for idx_c, col in enumerate(design_cols):
            b = float(fit.params[col])
            std_beta = float(b * (tr_scale[idx_c] / y_train_sd))
            coef_rows.append(
                {
                    "Variable": col,
                    "Coefficient": b,
                    "Erreur std": float(fit.bse[col]),
                    "IC bas": float(conf.loc[col, 0]),
                    "IC haut": float(conf.loc[col, 1]),
                    "p-value": float(fit.pvalues[col]),
                    "Beta standardisé": std_beta,
                }
            )
    elif m_type in ("ridge", "lasso"):
        tr_dates_arr = work[date_col].iloc[:split_idx].to_numpy() if date_col in work.columns else None
        if m_type == "ridge":
            beta_sc, b0, chosen_a, inner_cv_folds = _fit_ridge_cv_numpy(
                X_train_sc, y_train, train_dates=tr_dates_arr, return_folds=True
            )
        else:
            beta_sc, b0, chosen_a, inner_cv_folds = _fit_lasso_cv_numpy(
                X_train_sc, y_train, train_dates=tr_dates_arr, return_folds=True
            )
        y_pred_train = b0 + X_train_sc @ beta_sc
        y_pred_test = b0 + X_test_sc @ beta_sc
        intercept_val = float(b0 - np.sum(beta_sc * tr_mean / tr_scale))
        for idx_c, col in enumerate(design_cols):
            b_sc = float(beta_sc[idx_c])
            b_orig = float(b_sc / tr_scale[idx_c])
            coef_rows.append(
                {
                    "Variable": col,
                    "Coefficient": b_orig,
                    "Erreur std": None,
                    "IC bas": None,
                    "IC haut": None,
                    "p-value": None,
                    "Beta standardisé": float(b_sc / y_train_sd),
                }
            )
        model_warnings.append(
            f"Régularisation {m_type.upper()} (α sélectionné = {chosen_a:.4g}) : "
            "les p-values classiques ne sont pas définies pour les estimateurs pénalisés."
        )
    else:
        return {"success": False, "message": f"Type de régression non supporté : {model_type}"}

    # Calcul VIF (multicolinéarité) sur Train lorsque >= 2 prédicteurs
    coef_df = pd.DataFrame(coef_rows)
    if len(design_cols) >= 2:
        X_vif = add_constant(X_train_df, has_constant="add").to_numpy(dtype=float)
        vifs = []
        for idx_c in range(len(design_cols)):
            try:
                v = float(variance_inflation_factor(X_vif, idx_c + 1))
            except Exception:
                v = np.nan
            vifs.append(v)
        coef_df["VIF"] = vifs
    else:
        coef_df["VIF"] = 1.0

    # Métriques Train et Test chronologique
    r2_tr = _r2(y_train, y_pred_train)
    p_dim = len(design_cols)
    adj_r2_tr = float(1.0 - (1.0 - r2_tr) * (len(y_train) - 1) / max(1, len(y_train) - p_dim - 1))
    mae_tr = _mae(y_train, y_pred_train)
    rmse_tr = _rmse(y_train, y_pred_train)

    r2_te = _r2(y_test, y_pred_test) if len(y_test) >= 2 and not np.isclose(np.std(y_test), 0.0) else None
    mae_te = _mae(y_test, y_pred_test)
    rmse_te = _rmse(y_test, y_pred_test)

    resid_train = y_train - y_pred_train
    resid_test = y_test - y_pred_test
    resid_all = np.concatenate([resid_train, resid_test])
    fitted_all = np.concatenate([y_pred_train, y_pred_test])

    dw_stat = float(durbin_watson(resid_train)) if len(resid_train) >= 4 else None
    lb_p = None
    if len(resid_train) >= 12:
        try:
            lb_df = acorr_ljungbox(resid_train, lags=[min(6, len(resid_train) // 3)], return_df=True)
            lb_p = float(lb_df["lb_pvalue"].iloc[0])
        except Exception:
            lb_p = None

    max_vif = float(coef_df["VIF"].dropna().max()) if coef_df["VIF"].notna().any() else 1.0
    n_influential = int(np.sum(cooks_d > (4.0 / len(y_train)))) if np.isfinite(cooks_d).any() else 0

    if max_vif > 10.0:
        model_warnings.append(f"Multicolinéarité forte détectée (VIF max = {max_vif:.1f} > 10) : les coefficients individuels sont instables.")
    elif max_vif > 5.0:
        model_warnings.append(f"Multicolinéarité modérée détectée (VIF max = {max_vif:.1f} > 5).")

    if bp_p is not None and bp_p < alpha:
        model_warnings.append(f"Hétéroscédasticité détectée sur les résidus (Breusch–Pagan p = {bp_p:.4g} < {alpha}) : privilégier la régression robuste.")

    if dw_stat is not None and (dw_stat < 1.5 or dw_stat > 2.5):
        model_warnings.append(
            f"Autocorrélation résiduelle détectée (Durbin–Watson = {dw_stat:.2f}, idéal ≈ 2,0) : "
            "les erreurs standards MCO classiques sont probablement sous-estimées."
        )

    if n_influential > 0:
        model_warnings.append(f"{n_influential} observation(s) influente(s) identifiée(s) (distance de Cook > 4/n).")

    overfit_flag = bool((rmse_tr > 0 and rmse_te > 1.6 * rmse_tr) or (r2_te is not None and (r2_tr - r2_te) > 0.30))
    if overfit_flag:
        model_warnings.append(
            "Risque de surapprentissage ou de rupture de régime : l'erreur hors échantillon (Test chronologique) "
            "dépasse nettement l'erreur d'ajustement (Train)."
        )

    if is_reconstructed:
        model_warnings.append("Données partiellement reconstruites : les p-values et IC sont indicatifs et ne capturent pas l'incertitude de reconstruction.")

    model_warnings.append(
        "Rappel méthodologique : une régression mesure une association explicative/prédictive et ne démontre pas un lien causal."
    )

    cooks_full = np.concatenate([cooks_d, np.full(len(y_test), np.nan)])
    resid_sd = float(np.std(resid_train, ddof=1)) or 1.0
    predictions_df = pd.DataFrame(
        {
            "date": work[date_col] if date_col in work.columns else np.arange(n_total),
            "split": ["Train"] * split_idx + ["Test (chronologique)"] * (n_total - split_idx),
            "observed": y_all,
            "fitted": fitted_all,
            "residual": resid_all,
            "std_residual": resid_all / resid_sd,
            "cooks_d": cooks_full,
        }
    )

    return {
        "success": True,
        "model_type": m_type,
        "target_col": target_col,
        "feature_cols": design_cols,
        "intercept": intercept_val,
        "n_total": n_total,
        "n_train": split_idx,
        "n_test": n_total - split_idx,
        "metrics": {
            "r2_train": r2_tr,
            "adj_r2_train": adj_r2_tr,
            "mae_train": mae_tr,
            "rmse_train": rmse_tr,
            "r2_test": r2_te,
            "mae_test": mae_te,
            "rmse_test": rmse_te,
        },
        "diagnostics": {
            "max_vif": max_vif,
            "breusch_pagan_p": bp_p,
            "durbin_watson": dw_stat,
            "ljung_box_p": lb_p,
            "n_influential_cook": n_influential,
            "overfitting_risk": overfit_flag,
            "outer_cutoff_date": outer_cutoff_date,
            "inner_cv_date_splits": inner_cv_folds,
        },
        "coefficients": coef_df,
        "predictions_df": predictions_df,
        "warnings": model_warnings,
    }
