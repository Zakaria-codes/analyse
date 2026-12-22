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

# Seuils explicites de calibration conforme pré-test (échantillon fini : ceil((n+1)*(1-alpha))/n)
MIN_CONFORMAL_CAL_80 = 12
MIN_CONFORMAL_CAL_95 = 18


def get_horizon_growth_exponent(model_key: str) -> float:
    """Exposant d'élargissement d'incertitude `h ** gamma` selon la famille de modèle."""
    if model_key in ("naive", "seasonal_naive"):
        return 0.50  # marche aléatoire : écart-type ~ sqrt(h)
    if model_key in ("exponential_smoothing", "holt_winters", "arima", "sarima", "sarimax"):
        return 0.45
    return 0.42


def _conformal_quantile_finite_sample(abs_scores: np.ndarray, alpha: float) -> float:
    """
    Quantile conforme à échantillon fini :
    `k = ceil((n + 1) * (1 - alpha))`, puis k-ième statistique d'ordre (bornée à max si k > n).
    """
    s = np.sort(np.asarray(abs_scores, dtype=float))
    s = s[np.isfinite(s)]
    n = len(s)
    if n == 0:
        return 0.0
    k = int(np.ceil((n + 1) * (1.0 - alpha)))
    idx = min(max(k - 1, 0), n - 1)
    return float(s[idx])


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
    calibration_residuals: np.ndarray | None = None,
    calibration_horizons: np.ndarray | None = None,
    reconstructed_pct: float = 0.0,
) -> dict[str, Any]:
    """
    Calcule les bornes inférieures et supérieures à 80 % et 95 % STRICTEMENT pré-test :
      - Si un échantillon suffisant de résidus hors échantillon antérieurs est fourni
        (`n_cal >= 12` pour IC 80 %, `n_cal >= 18` pour IC 95 %), applique une **calibration
        conforme empirique à échantillon fini** sur les scores normalisés `|e_i| / h_i^gamma`
        (sans jamais consulter le jeu de test évalué).
      - Sinon, bascule explicitement sur des bandes **heuristiques pré-test** (`Z · sigma_1 · h^gamma`)
        ou **non calibrables** (`sigma_1 <= 0`), en renseignant intégralement les métadonnées.
    """
    preds = np.asarray(point_forecast, dtype=float)
    h_idx = np.arange(1, len(preds) + 1, dtype=float)
    gamma = get_horizon_growth_exponent(model_key)
    scale_curve = h_idx ** gamma

    # Extraire les scores de non-conformité normalisés strictement pré-test
    norm_scores = np.array([], dtype=float)
    if calibration_residuals is not None and len(calibration_residuals) > 0:
        cal_r = np.asarray(calibration_residuals, dtype=float)
        if calibration_horizons is not None and len(calibration_horizons) == len(cal_r):
            cal_h = np.maximum(1.0, np.asarray(calibration_horizons, dtype=float))
        else:
            cal_h = np.ones(len(cal_r), dtype=float)
        valid_c = np.isfinite(cal_r) & np.isfinite(cal_h) & (cal_h > 0)
        if np.any(valid_c):
            norm_scores = np.abs(cal_r[valid_c]) / (cal_h[valid_c] ** gamma)

    n_cal = int(len(norm_scores))
    sig_ok = bool(np.isfinite(sigma_1) and sigma_1 > 1e-12)
    sigmas_h = (float(sigma_1) if sig_ok else 0.0) * scale_curve

    # Niveau 80 %
    if n_cal >= MIN_CONFORMAL_CAL_80:
        q80_conf = _conformal_quantile_finite_sample(norm_scores, alpha=0.20)
        q80_floor = 0.85 * Z_80 * float(sigma_1) if sig_ok else 0.0
        q80 = max(q80_conf, q80_floor)
        method_80 = f"Calibration conforme empirique pré-test (n_cal = {n_cal}, scores |e|/h^{gamma:.2f})"
        is_cal_80 = True
    elif sig_ok:
        q80 = Z_80 * float(sigma_1)
        method_80 = f"Heuristique pré-test (Z_80·σ₁·h^{gamma:.2f} ; n_cal = {n_cal} < {MIN_CONFORMAL_CAL_80})"
        is_cal_80 = False
    else:
        q80 = 0.0
        method_80 = "Non calibrable (dispersion pré-test nulle ou indisponible)"
        is_cal_80 = False

    # Niveau 95 %
    if n_cal >= MIN_CONFORMAL_CAL_95:
        q95_conf = _conformal_quantile_finite_sample(norm_scores, alpha=0.05)
        q95_floor = 0.85 * Z_95 * float(sigma_1) if sig_ok else 0.0
        q95 = max(q95_conf, q95_floor, q80 * 1.15)
        method_95 = f"Calibration conforme empirique pré-test (n_cal = {n_cal}, scores |e|/h^{gamma:.2f})"
        is_cal_95 = True
    elif sig_ok:
        q95 = max(Z_95 * float(sigma_1), q80 * 1.20)
        method_95 = f"Heuristique pré-test (Z_95·σ₁·h^{gamma:.2f} ; n_cal = {n_cal} < {MIN_CONFORMAL_CAL_95})"
        is_cal_95 = False
    else:
        q95 = 0.0
        method_95 = "Non calibrable (dispersion pré-test nulle ou indisponible)"
        is_cal_95 = False

    half_80 = q80 * scale_curve
    half_95 = q95 * scale_curve
    lo_80 = preds - half_80
    hi_80 = preds + half_80
    lo_95 = preds - half_95
    hi_95 = preds + half_95

    if allow_non_negative:
        lo_80 = np.maximum(0.0, lo_80)
        lo_95 = np.maximum(0.0, lo_95)

    # Garantir l'emboîtement monotone strict des bandes (lo_95 <= lo_80 <= preds <= hi_80 <= hi_95)
    lo_80 = np.minimum(lo_80, preds)
    hi_80 = np.maximum(hi_80, preds)
    lo_95 = np.minimum(lo_95, lo_80)
    hi_95 = np.maximum(hi_95, hi_80)

    limits: list[str] = [
        "Calibration strictement pré-test : aucune observation du jeu d'évaluation n'est utilisée.",
    ]
    if not is_cal_95:
        limits.append(
            f"Échantillon de calibration hors échantillon limité (n_cal = {n_cal} < {MIN_CONFORMAL_CAL_95}) : "
            "l'intervalle à 95 % repose sur une approximation heuristique gaussienne."
        )
    else:
        limits.append(
            "Validité conforme sous hypothèse d'échangeabilité approximative des résidus normalisés ; "
            "les ruptures de régime soudaines (chocs macro, ouvertures de lignes) peuvent réduire la couverture."
        )
    if reconstructed_pct >= 50.0:
        limits.append(
            f"Série reconstruite à {reconstructed_pct:.1f} % : les bandes ne propagent pas l'incertitude latente de reconstruction."
        )

    if is_cal_80 and is_cal_95:
        basis_short = f"Calibration conforme pré-test (n_cal = {n_cal}, h^{gamma:.2f})"
    elif is_cal_80:
        basis_short = f"Mixte pré-test : IC 80 % conforme (n_cal = {n_cal}) · IC 95 % heuristique"
    elif sig_ok:
        basis_short = f"Heuristique pré-test (σ₁ · h^{gamma:.2f}, n_cal = {n_cal})"
    else:
        basis_short = "Non calibrable (dispersion pré-test nulle)"

    return {
        "lower_80": lo_80,
        "upper_80": hi_80,
        "lower_95": lo_95,
        "upper_95": hi_95,
        "sigma_h": sigmas_h,
        "calibration_basis": basis_short,
        "interval_meta": {
            "nominal_80": 80.0,
            "nominal_95": 95.0,
            "calibration_sample_size": n_cal,
            "is_empirically_calibrated_80": is_cal_80,
            "is_empirically_calibrated_95": is_cal_95,
            "method_80": method_80,
            "method_95": method_95,
            "gamma": gamma,
            "q80_scale": round(float(q80), 4),
            "q95_scale": round(float(q95), 4),
            "validity_limits": " ".join(limits),
        },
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
    en comparant les 3 modes de fiabilité sur UNE ORIGINE DE PRÉVISION COMMUNE et le MÊME MODÈLE (MI-075) :
      1. Officielles uniquement
      2. Officielles + Mixtes
      3. Toutes observations (incluant interpolées & estimées)
    """
    modes = [
        ("official_only", "1. Officielles uniquement"),
        ("official_and_mixed", "2. Officielles + Mixtes"),
        ("all_observations", "3. Toutes observations"),
    ]
    preps: dict[str, Any] = {}
    for m_code, _ in modes:
        preps[m_code] = prepare_forecast_series(
            df,
            indicator_key=indicator_key,
            segment=segment,
            zone=zone,
            frequency=frequency,
            reliability_mode=m_code,
        )

    # AUD-041 : utiliser le même seuil d'éligibilité adapté à la fréquence (12 en MS, 6 en YS)
    min_needed = 12 if frequency == "MS" else 6

    # MI-075 & AUD-041 : aligner les dates d'origine avant tout contraste (et recaler en fin d'année déc. pour YS)
    eligible_end_dates = [
        pd.Timestamp(p.series_df["date"].max())
        for p in preps.values()
        if p.is_eligible and p.n_observed >= min_needed and not p.series_df.empty
    ]
    common_origin = min(eligible_end_dates) if len(eligible_end_dates) >= 2 else None

    if common_origin is not None and "Date" in df.columns:
        raw_cutoff = (
            pd.Timestamp(year=common_origin.year, month=12, day=31)
            if frequency == "YS"
            else common_origin
        )
        df_dates = pd.to_datetime(df["Date"].astype(str).str.strip(), format="%Y-%m", errors="coerce")
        if df_dates.isna().any():
            df_dates = df_dates.fillna(pd.to_datetime(df["Date"], errors="coerce"))
        df_cut = df.loc[df_dates <= raw_cutoff].copy()
        for m_code, _ in modes:
            p_cut = prepare_forecast_series(
                df_cut,
                indicator_key=indicator_key,
                segment=segment,
                zone=zone,
                frequency=frequency,
                reliability_mode=m_code,
            )
            if p_cut.is_eligible and p_cut.n_observed >= min_needed:
                preps[m_code] = p_cut

    # Déterminer un modèle commun éligible sur tous les modes alignés
    common_model = model_key
    for p in preps.values():
        if p.is_eligible and p.n_observed >= min_needed:
            if common_model not in p.eligible_models:
                common_model = "exponential_smoothing" if "exponential_smoothing" in p.eligible_models else "naive"
                break

    rows: list[dict[str, Any]] = []
    forecasts_by_mode: dict[str, np.ndarray] = {}
    origins_by_mode: dict[str, pd.Timestamp] = {}

    for m_code, m_label in modes:
        prep = preps[m_code]
        if not prep.is_eligible or prep.n_observed < min_needed:
            rows.append(
                {
                    "Mode de fiabilité": m_label,
                    "Origine utilisée": "—",
                    "Obs. continues (n)": prep.n_observed,
                    "Part officielle (%)": prep.reliability.get("official_pct", 0.0),
                    "Modèle utilisé": "Non éligible (effectif insuffisant)",
                    "Prévision moyenne": np.nan,
                    "Fin d'horizon": np.nan,
                    "Écart vs Complet (%)": np.nan,
                }
            )
            continue

        sdf = prep.series_df.sort_values("date").reset_index(drop=True)
        if common_origin is not None:
            sdf_aligned = sdf[sdf["date"] <= common_origin].reset_index(drop=True)
            if len(sdf_aligned) >= min_needed:
                sdf = sdf_aligned

        origin_dt = pd.Timestamp(sdf["date"].max())
        origins_by_mode[m_code] = origin_dt
        ex_sub = prep.exog_df[prep.exog_df["date"].isin(sdf["date"])].reset_index(drop=True) if not prep.exog_df.empty else pd.DataFrame()
        res = fit_and_forecast(
            common_model,
            sdf["date"],
            sdf["value"].to_numpy(dtype=float),
            horizon=horizon,
            frequency=frequency,
            exog_df=ex_sub,
            hyperparams=hyperparams if common_model == model_key else None,
        )
        forecasts_by_mode[m_code] = res.point_forecast
        rows.append(
            {
                "Mode de fiabilité": m_label,
                "Origine utilisée": origin_dt.strftime("%Y-%m"),
                "Obs. continues (n)": int(len(sdf)),
                "Part officielle (%)": prep.reliability.get("official_pct", 0.0),
                "Modèle utilisé": res.model_label,
                "Prévision moyenne": round(float(np.mean(res.point_forecast)), 2),
                "Fin d'horizon": round(float(res.point_forecast[-1]), 2),
                "Écart vs Complet (%)": np.nan,
            }
        )

    out_df = pd.DataFrame(rows)
    if "all_observations" in forecasts_by_mode:
        ref_mean = float(np.mean(forecasts_by_mode["all_observations"]))
        ref_origin = origins_by_mode.get("all_observations")
        for idx, m_code in enumerate(["official_only", "official_and_mixed", "all_observations"]):
            if m_code in forecasts_by_mode and abs(ref_mean) > 1e-12:
                # Ne calculer l'écart % QUE si les deux modes partagent la même origine calendaire !
                if origins_by_mode.get(m_code) == ref_origin:
                    m_mean = float(np.mean(forecasts_by_mode[m_code]))
                    out_df.loc[idx, "Écart vs Complet (%)"] = round((m_mean - ref_mean) / abs(ref_mean) * 100.0, 2)

    if "official_only" not in forecasts_by_mode:
        summary = (
            "Série non prévisible en mode « Officielles uniquement » (effectif continu insuffisant) : "
            "les prévisions dépendent donc directement des données mixtes, interpolées ou estimées. "
            "Les intervalles de prévision ne quantifient pas l'erreur de reconstruction."
        )
    elif pd.isna(out_df.loc[0, "Écart vs Complet (%)"]):
        summary = (
            "Origines calendaires incompatibles entre le mode officiel seul et le jeu complet : "
            "contraste numérique masqué pour éviter toute confusion d'horizon (MI-075)."
        )
    else:
        shift = float(out_df.loc[0, "Écart vs Complet (%)"])
        orig_txt = common_origin.strftime("%Y-%m") if common_origin is not None else "commune"
        if abs(shift) >= 10.0:
            summary = (
                f"Forte sensibilité détectée à origine commune ({orig_txt}) : la prévision moyenne varie de {shift:+.1f} % "
                "lorsqu'on exclut les observations reconstruites/estimées."
            )
        else:
            summary = (
                f"Stabilité satisfaisante à origine commune ({orig_txt}) entre le périmètre officiel seul et complet "
                f"(écart moyen de {shift:+.1f} % sur l'horizon de {horizon} pas)."
            )

    return out_df, summary
