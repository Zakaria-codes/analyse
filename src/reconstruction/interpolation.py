"""
Méthodes d'interpolation et de lissage d'espace d'états (Phase 3).

Implémente des algorithmes rigoureux en NumPy / SciPy (sans dépendance Cython bloquée) :
  - Interpolation linéaire
  - Interpolation géométrique / log-linéaire (stocks strictement positifs)
  - Interpolation PCHIP préservant la forme (Fritsch–Carlson)
  - Interpolation Log-PCHIP (taux de croissance composés lisses pour la démographie)
  - Reconstruction par paliers (tarifs et infrastructures discrètes)
  - Interpolation saisonnière (désaisonnalisation empirique + tendance + resaisonnalisation)
  - Lisseur d'espace d'états de Kalman (Rauch–Tung–Striebel) : niveau + pente locale + saisonnalité
    fournissant la moyenne lissée ET la variance a posteriori.
"""

from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator


def _prepare_known_mask(y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    arr = np.asarray(y, dtype=float).copy()
    known = np.isfinite(arr)
    return arr, known


def linear_interpolate(y: np.ndarray, non_negative: bool = True) -> np.ndarray:
    """Interpolation linéaire standard entre observations connues (sans extrapolation artificielle hors bornes)."""
    arr, known = _prepare_known_mask(y)
    n = len(arr)
    if known.sum() < 2:
        return arr
    idx = np.arange(n, dtype=float)
    out = np.interp(idx, idx[known], arr[known])
    out[known] = arr[known]
    if non_negative:
        out = np.maximum(0.0, out)
    return out


def log_linear_interpolate(y: np.ndarray, non_negative: bool = True) -> np.ndarray:
    """
    Interpolation géométrique (log-linéaire) : interpolée linéairement sur log(y).
    Adaptée aux stocks démographiques à croissance ou décroissance composée.
    """
    arr, known = _prepare_known_mask(y)
    pos_known = known & (arr > 0)
    if pos_known.sum() < 2:
        return linear_interpolate(arr, non_negative=non_negative)
    idx = np.arange(len(arr), dtype=float)
    log_interp = np.interp(idx, idx[pos_known], np.log(arr[pos_known]))
    out = np.exp(log_interp)
    out[known] = arr[known]
    if non_negative:
        out = np.maximum(0.0, out)
    return out


def pchip_interpolate(y: np.ndarray, non_negative: bool = True) -> np.ndarray:
    """Interpolation cubique monotone préservant la forme (PCHIP, Fritsch–Carlson)."""
    arr, known = _prepare_known_mask(y)
    if known.sum() < 2:
        return arr
    idx = np.arange(len(arr), dtype=float)
    if known.sum() == 2:
        return linear_interpolate(arr, non_negative=non_negative)
    interp = PchipInterpolator(idx[known], arr[known], extrapolate=False)
    out = interp(idx)
    # Remplir les bords hors plage par la valeur de bord connue (pas d'extrapolation cubique divergente)
    first_k = int(np.argmax(known))
    last_k = len(arr) - 1 - int(np.argmax(known[::-1]))
    out[:first_k] = arr[first_k]
    out[last_k + 1 :] = arr[last_k]
    out[known] = arr[known]
    if non_negative:
        out = np.maximum(0.0, out)
    return out


def log_pchip_interpolate(y: np.ndarray, non_negative: bool = True) -> np.ndarray:
    """Interpolation PCHIP en espace logarithmique (préserve la positivité et lisse les taux de croissance)."""
    arr, known = _prepare_known_mask(y)
    pos_known = known & (arr > 0)
    if pos_known.sum() < 3:
        return log_linear_interpolate(arr, non_negative=non_negative)
    idx = np.arange(len(arr), dtype=float)
    interp = PchipInterpolator(idx[pos_known], np.log(arr[pos_known]), extrapolate=False)
    log_out = interp(idx)
    first_k = int(np.argmax(pos_known))
    last_k = len(arr) - 1 - int(np.argmax(pos_known[::-1]))
    log_out[:first_k] = np.log(arr[first_k])
    log_out[last_k + 1 :] = np.log(arr[last_k])
    out = np.exp(log_out)
    out[known] = arr[known]
    if non_negative:
        out = np.maximum(0.0, out)
    return out


def stepwise_interpolate(y: np.ndarray) -> np.ndarray:
    """Reconstruction par paliers discrets (forward-fill puis backward-fill) pour tarifs et infrastructures."""
    arr, known = _prepare_known_mask(y)
    if known.sum() == 0:
        return arr
    out = arr.copy()
    last_val = np.nan
    for i in range(len(out)):
        if known[i]:
            last_val = out[i]
        elif np.isfinite(last_val):
            out[i] = last_val
    # Backward-fill initial si le début est manquant
    first_k = int(np.argmax(known))
    if first_k > 0:
        out[:first_k] = out[first_k]
    return out


def estimate_empirical_seasonal_factors(
    y: np.ndarray,
    months: np.ndarray,
    min_obs_per_month: int = 1,
) -> np.ndarray:
    """
    Estime un profil saisonnier multiplicatif normalisé (moyenne = 1.0 sur 12 mois)
    exclusivement à partir des observations disponibles, en divisant chaque observation
    par une tendance lissée (moyenne mobile centrée 2×12 ou fenêtre glissante 12 mois)
    pour ne jamais confondre l'observation avec sa propre tendance.
    """
    arr = np.asarray(y, dtype=float)
    mo = np.asarray(months, dtype=int)
    known = np.isfinite(arr) & (arr > 0)
    if known.sum() < 12:
        return np.ones(12, dtype=float)

    # Tendance lissée par moyenne mobile centrée sur 12 mois (après complétion linéaire temporaire des lacunes)
    filled = linear_interpolate(arr, non_negative=True)
    n = len(filled)
    if n >= 13:
        # Moyenne mobile centrée 2x12 (standard de désaisonnalisation classique)
        cma = np.full(n, np.nan, dtype=float)
        for i in range(n):
            lo = max(0, i - 6)
            hi = min(n, i + 7)
            win = filled[lo:hi]
            if len(win) >= 6:
                cma[i] = float(np.mean(win))
        trend = np.where(np.isfinite(cma) & (cma > 1e-9), cma, float(np.mean(arr[known])))
    else:
        trend = np.full(n, float(np.mean(arr[known])), dtype=float)

    ratios = np.where(known & (trend > 1e-9), arr / trend, np.nan)

    factors = np.ones(12, dtype=float)
    for m in range(1, 13):
        vals = ratios[(mo == m) & np.isfinite(ratios)]
        if len(vals) >= min_obs_per_month:
            factors[m - 1] = float(np.median(vals))
    mean_f = float(np.mean(factors))
    if mean_f > 1e-9:
        factors = factors / mean_f
    return factors


def seasonal_interpolate(
    y: np.ndarray,
    months: np.ndarray,
    seasonal_factors: np.ndarray | None = None,
    non_negative: bool = True,
) -> np.ndarray:
    """
    Interpolation saisonnière multiplicative :
      1. Désaisonnalisation des points observés par `seasonal_factors` (estimés si non fournis)
      2. Interpolation PCHIP de la composante tendance-cycle
      3. Resaisonnalisation des lacunes uniquement (les observations connues restent intactes).
    """
    arr, known = _prepare_known_mask(y)
    mo = np.asarray(months, dtype=int)
    if known.sum() < 2:
        return arr

    if seasonal_factors is None:
        factors = estimate_empirical_seasonal_factors(arr, mo)
    else:
        factors = np.asarray(seasonal_factors, dtype=float)
        if len(factors) != 12 or np.mean(factors) <= 0:
            factors = np.ones(12, dtype=float)
        else:
            factors = factors / np.mean(factors)

    f_series = np.array([factors[int(m) - 1] for m in mo], dtype=float)
    f_series = np.where(f_series > 1e-6, f_series, 1.0)

    deseas = np.where(known, arr / f_series, np.nan)
    trend = pchip_interpolate(deseas, non_negative=non_negative)
    out = trend * f_series
    out[known] = arr[known]
    if non_negative:
        out = np.maximum(0.0, out)
    return out


def kalman_state_space_smooth(
    y: np.ndarray,
    months: np.ndarray | None = None,
    seasonal: bool = True,
    seasonal_factors: np.ndarray | None = None,
    non_negative: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Lisseur d'espace d'états de Kalman (Rauch–Tung–Striebel) pour un modèle de tendance
    linéaire locale (niveau + pente) optionnellement désaisonnalisé :
      x_t = F x_{t-1} + w_t,   w_t ~ N(0, Q)
      y_t = H x_t + v_t,       v_t ~ N(0, R)
    Les observations manquantes sont gérées nativement (étape de mise à jour sautée).

    Retourne `(smoothed_mean, smoothed_std)` ; les observations connues conservent exactement
    leur valeur originale avec std = 0.
    """
    arr, known = _prepare_known_mask(y)
    n = len(arr)
    if known.sum() < 3:
        return linear_interpolate(arr, non_negative=non_negative), np.zeros(n, dtype=float)

    # Optionnel : travailler sur série désaisonnalisée si profil saisonnier disponible
    f_series = np.ones(n, dtype=float)
    if seasonal and months is not None:
        mo = np.asarray(months, dtype=int)
        factors = (
            np.asarray(seasonal_factors, dtype=float)
            if seasonal_factors is not None and len(seasonal_factors) == 12
            else estimate_empirical_seasonal_factors(arr, mo)
        )
        factors = factors / max(1e-9, float(np.mean(factors)))
        f_series = np.array([factors[int(m) - 1] for m in mo], dtype=float)
        f_series = np.where(f_series > 1e-6, f_series, 1.0)

    z = np.where(known, arr / f_series, np.nan)
    obs_vals = z[known]
    diffs = np.diff(obs_vals)
    scale_var = float(np.var(diffs)) if len(diffs) >= 2 else float(np.var(obs_vals))
    if not np.isfinite(scale_var) or scale_var <= 1e-12:
        scale_var = max(1e-6, float(np.mean(np.abs(obs_vals)) * 0.05) ** 2)

    # Modèle niveau + pente amortie (phi = 0.92 pour éviter l'explosion sur de longues lacunes)
    phi = 0.92
    F = np.array([[1.0, 1.0], [0.0, phi]], dtype=float)
    H = np.array([[1.0, 0.0]], dtype=float)
    Q = np.array([[0.35 * scale_var, 0.0], [0.0, 0.04 * scale_var]], dtype=float)
    R = np.array([[0.15 * scale_var]], dtype=float)

    first_idx = int(np.argmax(known))
    x_filt = np.zeros((n, 2), dtype=float)
    P_filt = np.zeros((n, 2, 2), dtype=float)
    x_pred = np.zeros((n, 2), dtype=float)
    P_pred = np.zeros((n, 2, 2), dtype=float)

    x_cur = np.array([z[first_idx], 0.0], dtype=float)
    P_cur = np.diag([10.0 * scale_var, 2.0 * scale_var])

    # Passe avant (Filtre de Kalman)
    for t in range(n):
        if t == 0:
            xp = x_cur.copy()
            Pp = P_cur.copy()
        else:
            xp = F @ x_filt[t - 1]
            Pp = F @ P_filt[t - 1] @ F.T + Q
        x_pred[t] = xp
        P_pred[t] = Pp

        if known[t]:
            S = float((H @ Pp @ H.T + R)[0, 0])
            K = (Pp @ H.T) / max(S, 1e-12)
            innov = z[t] - float((H @ xp)[0])
            x_filt[t] = xp + (K[:, 0] * innov)
            I_KH = np.eye(2) - K @ H
            # Forme de Joseph pour préserver la symétrie semi-définie positive
            P_filt[t] = I_KH @ Pp @ I_KH.T + K @ R @ K.T
        else:
            x_filt[t] = xp
            P_filt[t] = Pp

    # Passe arrière (Lisseur de Rauch–Tung–Striebel)
    x_smooth = x_filt.copy()
    P_smooth = P_filt.copy()
    for t in range(n - 2, -1, -1):
        Pp_next = P_pred[t + 1]
        try:
            G = P_filt[t] @ F.T @ np.linalg.pinv(Pp_next)
        except np.linalg.LinAlgError:
            G = np.zeros((2, 2), dtype=float)
        x_smooth[t] = x_filt[t] + G @ (x_smooth[t + 1] - x_pred[t + 1])
        P_smooth[t] = P_filt[t] + G @ (P_smooth[t + 1] - Pp_next) @ G.T
        # Garantir symétrie et positivité
        P_smooth[t] = 0.5 * (P_smooth[t] + P_smooth[t].T)

    mean_out = x_smooth[:, 0] * f_series
    var_out = np.maximum(0.0, P_smooth[:, 0, 0]) * (f_series ** 2)
    std_out = np.sqrt(var_out)

    # Protéger strictement les observations connues
    mean_out[known] = arr[known]
    std_out[known] = 0.0
    if non_negative:
        mean_out = np.maximum(0.0, mean_out)
    return mean_out, std_out
