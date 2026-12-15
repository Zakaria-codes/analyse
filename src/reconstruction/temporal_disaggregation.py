"""
Méthodes économétriques de désagrégation temporelle annuelle → mensuelle (Phase 3).

Implémente des méthodes standards des instituts statistiques (FMI, Eurostat, INSEE, HCP) :
  - Désagrégation uniforme (référence naïve / pondérée par jours calendaires)
  - Désagrégation proportionnelle année par année (pro-rata classique)
  - Denton–Cholette proportionnel (1971 / 1984) : élimine l'effet escalier décembre→janvier
    tout en respectant EXACTEMENT les bilans annuels (somme, moyenne ou moyenne pondérée jours).
  - Denton–Cholette additif (1984)
  - Chow–Lin (1971) GLS avec résidus AR(1) et régresseurs auxiliaires mensuels.
"""

from __future__ import annotations

import calendar
import numpy as np


def month_days_vector(years: np.ndarray, months: np.ndarray) -> np.ndarray:
    """Retourne le nombre exact de jours calendaires (28, 29, 30 ou 31) pour chaque couple (année, mois)."""
    return np.array(
        [calendar.monthrange(int(y), int(m))[1] for y, m in zip(years, months)],
        dtype=float,
    )


def build_annual_constraint_matrix(
    years: np.ndarray,
    months: np.ndarray,
    annual_targets: dict[int, float],
    constraint_type: str = "sum",
) -> tuple[np.ndarray, np.ndarray, list[int]]:
    """
    Construit la matrice de contraintes linéaires `C` (m × T) et le vecteur cible `b` (m,)
    tels que `C @ x = b` pour chaque année disposant d'un bilan officiel complet (12 mois présents).

    `constraint_type` :
      - `"sum"` : somme des 12 mois = bilan annuel (ex. voyageurs, accidents, immatriculations)
      - `"mean"` : moyenne arithmétique des 12 mois = moyenne annuelle (ex. indices IPC)
      - `"calendar_weighted_mean"` : moyenne pondérée par jours calendaires = TMJA annuel.
    """
    yrs = np.asarray(years, dtype=int)
    mos = np.asarray(months, dtype=int)
    days = month_days_vector(yrs, mos)
    T = len(yrs)

    rows: list[np.ndarray] = []
    targets: list[float] = []
    used_years: list[int] = []

    for yr in sorted(annual_targets.keys()):
        target = float(annual_targets[yr])
        if not np.isfinite(target):
            continue
        idx = np.where(yrs == int(yr))[0]
        if len(idx) != 12:
            continue
        c_row = np.zeros(T, dtype=float)
        if constraint_type == "sum":
            c_row[idx] = 1.0
        elif constraint_type == "mean":
            c_row[idx] = 1.0 / 12.0
        elif constraint_type == "calendar_weighted_mean":
            w = days[idx]
            c_row[idx] = w / float(np.sum(w))
        else:
            raise ValueError(f"Type de contrainte inconnu : {constraint_type}")
        rows.append(c_row)
        targets.append(target)
        used_years.append(int(yr))

    if not rows:
        return np.zeros((0, T), dtype=float), np.zeros(0, dtype=float), []
    return np.vstack(rows), np.asarray(targets, dtype=float), used_years


def uniform_disaggregate(
    years: np.ndarray,
    months: np.ndarray,
    annual_targets: dict[int, float],
    constraint_type: str = "sum",
    calendar_weight_flows: bool = True,
) -> np.ndarray:
    """Référence de base : répartition uniforme (ou proportionnelle au nombre de jours du mois)."""
    yrs = np.asarray(years, dtype=int)
    mos = np.asarray(months, dtype=int)
    days = month_days_vector(yrs, mos)
    out = np.full(len(yrs), np.nan, dtype=float)

    for yr, target in annual_targets.items():
        idx = np.where(yrs == int(yr))[0]
        if len(idx) == 0 or not np.isfinite(target):
            continue
        if constraint_type == "sum":
            if calendar_weight_flows:
                w = days[idx] / float(np.sum(days[idx]))
                out[idx] = target * w
            else:
                out[idx] = target / len(idx)
        else:
            out[idx] = target
    return out


def proportional_disaggregate(
    years: np.ndarray,
    months: np.ndarray,
    indicator: np.ndarray,
    annual_targets: dict[int, float],
    constraint_type: str = "sum",
    non_negative: bool = True,
) -> np.ndarray:
    """
    Désagrégation proportionnelle classique année par année (pro-rata) :
    ajuste chaque année indépendamment par un ratio constant `k_y = target_y / agg(I_y)`.
    """
    yrs = np.asarray(years, dtype=int)
    mos = np.asarray(months, dtype=int)
    ind = np.asarray(indicator, dtype=float).copy()
    ind = np.where(np.isfinite(ind) & (ind > 0), ind, 1.0)
    days = month_days_vector(yrs, mos)
    out = np.full(len(yrs), np.nan, dtype=float)

    for yr, target in annual_targets.items():
        idx = np.where(yrs == int(yr))[0]
        if len(idx) == 0 or not np.isfinite(target):
            continue
        sub = ind[idx]
        if constraint_type == "sum":
            denom = float(np.sum(sub))
        elif constraint_type == "mean":
            denom = float(np.mean(sub))
        elif constraint_type == "calendar_weighted_mean":
            w = days[idx] / float(np.sum(days[idx]))
            denom = float(np.sum(w * sub))
        else:
            raise ValueError(f"Type de contrainte inconnu : {constraint_type}")
        if denom <= 1e-12:
            out[idx] = target / (len(idx) if constraint_type == "sum" else 1.0)
        else:
            out[idx] = sub * (target / denom)

    if non_negative:
        out = np.where(np.isfinite(out), np.maximum(0.0, out), out)
    return out


def denton_cholette_proportional(
    years: np.ndarray,
    months: np.ndarray,
    indicator: np.ndarray,
    annual_targets: dict[int, float],
    constraint_type: str = "sum",
    non_negative: bool = True,
    reg_eps: float = 1e-10,
) -> np.ndarray:
    """
    Désagrégation temporelle de Denton–Cholette proportionnelle (Cholette 1984 / Manuel FMI QNA).

    Résout exactement le programme quadratique sous contraintes linéaires :
        min_x  sum_{t=2}^T ( x_t / I_t - x_{t-1} / I_{t-1} )^2
        s.t.   C x = b
    Par le système KKT exact :
        [ 2 M   C^T ] [ x      ] = [ 0 ]
        [  C     0  ] [ lambda ]   [ b ]
    où M = D^T D, D = Delta @ diag(1 / I), et Delta est la matrice de différences premières (T-1) × T
    (version Cholette sans condition artificielle en t=0).

    Garantit :
      - Respect exact des bilans annuels (`C x = b` à < 1e-8 près)
      - Élimination de l'effet escalier décembre -> janvier (mouvement lisse du ratio x_t / I_t).
    """
    yrs = np.asarray(years, dtype=int)
    mos = np.asarray(months, dtype=int)
    ind = np.asarray(indicator, dtype=float).copy()
    T = len(yrs)

    C, b, used_years = build_annual_constraint_matrix(yrs, mos, annual_targets, constraint_type=constraint_type)
    if len(used_years) == 0:
        return proportional_disaggregate(yrs, mos, ind, annual_targets, constraint_type, non_negative)
    if len(used_years) == 1:
        # Pour une seule année isolée, le ratio constant x_t/I_t = k est la solution exacte (objectif = 0)
        return proportional_disaggregate(yrs, mos, ind, annual_targets, constraint_type, non_negative)

    # Restreindre le système KKT aux mois couverts par les années contraintes (évite les colonnes libres singulières)
    active_mask = np.isin(yrs, used_years)
    active_idx = np.where(active_mask)[0]
    C_sub = C[:, active_idx]
    ind_sub = ind[active_idx]
    ind_sub = np.where(np.isfinite(ind_sub) & (ind_sub > 1e-9), ind_sub, 1.0)
    Ta = len(active_idx)
    m = C_sub.shape[0]

    # Matrice de différences premières Cholette : ne pas pénaliser les sauts à travers une lacune > 1 mois
    # (ex. 2007-12 -> 2010-01 n'est pas consécutif)
    month_serial = yrs[active_idx] * 12 + mos[active_idx]
    diff_rows: list[np.ndarray] = []
    for i in range(1, Ta):
        if month_serial[i] - month_serial[i - 1] == 1:
            row = np.zeros(Ta, dtype=float)
            row[i - 1] = -1.0 / ind_sub[i - 1]
            row[i] = 1.0 / ind_sub[i]
            diff_rows.append(row)

    if not diff_rows:
        return proportional_disaggregate(yrs, mos, ind, annual_targets, constraint_type, non_negative)

    D = np.vstack(diff_rows)
    # Normaliser la matrice quadratique pour une excellente condition numérique
    scale_i = float(np.median(ind_sub))
    D_scaled = D * scale_i
    M = 2.0 * (D_scaled.T @ D_scaled) + reg_eps * np.eye(Ta)

    # Système KKT
    KKT = np.zeros((Ta + m, Ta + m), dtype=float)
    KKT[:Ta, :Ta] = M
    KKT[:Ta, Ta:] = C_sub.T
    KKT[Ta:, :Ta] = C_sub
    rhs = np.zeros(Ta + m, dtype=float)
    rhs[Ta:] = b

    try:
        sol = np.linalg.solve(KKT, rhs)
    except np.linalg.LinAlgError:
        sol = np.linalg.lstsq(KKT, rhs, rcond=None)[0]

    x_sub = sol[:Ta]

    # Garde-fou de non-négativité : si un choc extrême crée une valeur négative, projection proportionnelle par année
    if non_negative and np.any(x_sub < 0):
        x_sub = np.maximum(0.0, x_sub)
        for row_i, yr in enumerate(used_years):
            y_pos = np.where(yrs[active_idx] == yr)[0]
            cur_agg = float(np.dot(C_sub[row_i, y_pos], x_sub[y_pos]))
            if cur_agg > 1e-12:
                x_sub[y_pos] *= b[row_i] / cur_agg

    out = np.full(T, np.nan, dtype=float)
    out[active_idx] = x_sub
    return out


def denton_cholette_additive(
    years: np.ndarray,
    months: np.ndarray,
    indicator: np.ndarray,
    annual_targets: dict[int, float],
    constraint_type: str = "sum",
    non_negative: bool = True,
    reg_eps: float = 1e-10,
) -> np.ndarray:
    """
    Désagrégation temporelle de Denton–Cholette additive (Cholette 1984) :
        min_x  sum_{t=2}^T ( (x_t - I_t) - (x_{t-1} - I_{t-1}) )^2
        s.t.   C x = b
    Idéale pour les indices (ex. IPC) ou séries additives.
    """
    yrs = np.asarray(years, dtype=int)
    mos = np.asarray(months, dtype=int)
    ind = np.asarray(indicator, dtype=float).copy()
    T = len(yrs)

    C, b, used_years = build_annual_constraint_matrix(yrs, mos, annual_targets, constraint_type=constraint_type)
    if len(used_years) == 0:
        return uniform_disaggregate(yrs, mos, annual_targets, constraint_type=constraint_type)

    active_mask = np.isin(yrs, used_years)
    active_idx = np.where(active_mask)[0]
    C_sub = C[:, active_idx]
    ind_sub = np.where(np.isfinite(ind[active_idx]), ind[active_idx], 0.0)
    Ta = len(active_idx)
    m = C_sub.shape[0]

    month_serial = yrs[active_idx] * 12 + mos[active_idx]
    diff_rows: list[np.ndarray] = []
    for i in range(1, Ta):
        if month_serial[i] - month_serial[i - 1] == 1:
            row = np.zeros(Ta, dtype=float)
            row[i - 1] = -1.0
            row[i] = 1.0
            diff_rows.append(row)

    if not diff_rows:
        return uniform_disaggregate(yrs, mos, annual_targets, constraint_type=constraint_type)

    D = np.vstack(diff_rows)
    M = 2.0 * (D.T @ D) + reg_eps * np.eye(Ta)

    # Variable centrée u = x - I => min u^T M u s.t. C u = b - C I
    KKT = np.zeros((Ta + m, Ta + m), dtype=float)
    KKT[:Ta, :Ta] = M
    KKT[:Ta, Ta:] = C_sub.T
    KKT[Ta:, :Ta] = C_sub
    rhs = np.zeros(Ta + m, dtype=float)
    rhs[Ta:] = b - C_sub @ ind_sub

    try:
        sol = np.linalg.solve(KKT, rhs)
    except np.linalg.LinAlgError:
        sol = np.linalg.lstsq(KKT, rhs, rcond=None)[0]

    x_sub = ind_sub + sol[:Ta]
    if non_negative and np.any(x_sub < 0):
        x_sub = np.maximum(0.0, x_sub)
        for row_i, yr in enumerate(used_years):
            y_pos = np.where(yrs[active_idx] == yr)[0]
            cur_agg = float(np.dot(C_sub[row_i, y_pos], x_sub[y_pos]))
            if cur_agg > 1e-12:
                x_sub[y_pos] *= b[row_i] / cur_agg

    out = np.full(T, np.nan, dtype=float)
    out[active_idx] = x_sub
    return out


def chow_lin_disaggregate(
    years: np.ndarray,
    months: np.ndarray,
    X_aux: np.ndarray,
    annual_targets: dict[int, float],
    constraint_type: str = "sum",
    non_negative: bool = True,
    rho_grid: tuple[float, ...] = (0.0, 0.3, 0.5, 0.7, 0.85, 0.92),
) -> tuple[np.ndarray, dict[str, float]]:
    """
    Désagrégation temporelle de Chow–Lin (1971) par moindres carrés généralisés (GLS)
    avec structure de covariance AR(1) des résidus mensuels `V_ij = rho^{|i-j|}` :
      1. Sélection de `rho` par maximum de vraisemblance profilée sur les agrégats annuels.
      2. Estimation GLS `beta_hat = (X_L^T V_L^{-1} X_L)^{-1} X_L^T V_L^{-1} b`.
      3. Redistribution exacte des résidus annuels : `x_hat = X beta_hat + V C^T V_L^{-1} (b - C X beta_hat)`.

    Retourne `(x_hat, diagnostics)` où `diagnostics` contient `rho` et `r2_annual`.
    """
    yrs = np.asarray(years, dtype=int)
    mos = np.asarray(months, dtype=int)
    X = np.asarray(X_aux, dtype=float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    T = len(yrs)

    C, b, used_years = build_annual_constraint_matrix(yrs, mos, annual_targets, constraint_type=constraint_type)
    if len(used_years) < 2:
        # Trop peu d'années pour estimer un modèle GLS : repli sur Denton-Cholette
        ind = X[:, 0] if X.shape[1] >= 1 else np.ones(T)
        return (
            denton_cholette_proportional(yrs, mos, ind, annual_targets, constraint_type, non_negative),
            {"rho": 0.0, "fallback": 1.0},
        )

    active_mask = np.isin(yrs, used_years)
    active_idx = np.where(active_mask)[0]
    C_sub = C[:, active_idx]
    X_sub = X[active_idx]
    # Vérifier si l'indicateur varie réellement (> 1 % de CV) d'une année à l'autre une fois agrégé ;
    # évite la quasi-colinéarité induite par les années bissextiles (366 vs 365 jours)
    X_L_raw = C_sub @ X_sub
    has_interannual_var = any(
        float(np.std(X_L_raw[:, j])) > 0.01 * max(1.0, float(np.mean(np.abs(X_L_raw[:, j]))))
        for j in range(X_sub.shape[1])
    )
    has_const = any(np.allclose(X_sub[:, j], X_sub[0, j]) for j in range(X_sub.shape[1]))
    if has_interannual_var and not has_const:
        X_sub = np.column_stack([np.ones(len(active_idx), dtype=float), X_sub])

    # S'assurer que p < m (nombre de régresseurs < nombre d'années observées)
    m = len(b)
    if X_sub.shape[1] >= m:
        X_sub = X_sub[:, : max(1, m - 1)]

    Ta = len(active_idx)
    idx_grid = np.arange(Ta)
    dist_mat = np.abs(idx_grid[:, None] - idx_grid[None, :])
    # Normalisation d'échelle pour la stabilité numérique (indépendante de l'unité millions vs indices)
    b_scale = max(1.0, float(np.mean(np.abs(b))))
    b_norm = b / b_scale
    col_scales = np.maximum(1e-6, np.mean(np.abs(X_sub), axis=0))
    X_norm = X_sub / col_scales
    X_L = C_sub @ X_norm

    best_nll = float("inf")
    best_x = None
    best_rho = 0.0
    best_r2 = np.nan

    for rho in rho_grid:
        V = (rho ** dist_mat) / max(1e-6, 1.0 - rho ** 2)
        V_L = C_sub @ V @ C_sub.T + 1e-8 * np.eye(m)
        try:
            V_L_inv = np.linalg.inv(V_L)
            sign, logdet = np.linalg.slogdet(V_L)
            if sign <= 0:
                continue
            XtVinv = X_L.T @ V_L_inv
            beta = np.linalg.pinv(XtVinv @ X_L + 1e-8 * np.eye(X_norm.shape[1])) @ (XtVinv @ b_norm)
            resid_L = b_norm - X_L @ beta
            quad = float(resid_L.T @ V_L_inv @ resid_L)
            sigma2 = max(1e-12, quad / m)
            nll = 0.5 * (logdet + m * np.log(sigma2))
            if nll < best_nll:
                best_nll = nll
                best_rho = float(rho)
                best_x = (X_norm @ beta + V @ C_sub.T @ (V_L_inv @ resid_L)) * b_scale
                ss_tot = float(np.sum((b_norm - np.mean(b_norm)) ** 2))
                best_r2 = 1.0 - float(np.sum(resid_L ** 2)) / ss_tot if ss_tot > 1e-12 else np.nan
        except np.linalg.LinAlgError:
            continue

    if best_x is None:
        ind = X[:, 0] if X.shape[1] >= 1 else np.ones(T)
        return (
            denton_cholette_proportional(yrs, mos, ind, annual_targets, constraint_type, non_negative),
            {"rho": 0.0, "fallback": 1.0},
        )

    if non_negative and np.any(best_x < 0):
        best_x = np.maximum(0.0, best_x)
        for row_i, yr in enumerate(used_years):
            y_pos = np.where(yrs[active_idx] == yr)[0]
            cur_agg = float(np.dot(C_sub[row_i, y_pos], best_x[y_pos]))
            if cur_agg > 1e-12:
                best_x[y_pos] *= b[row_i] / cur_agg

    out = np.full(T, np.nan, dtype=float)
    out[active_idx] = best_x
    return out, {"rho": best_rho, "r2_annual": round(float(best_r2), 4) if np.isfinite(best_r2) else np.nan}
