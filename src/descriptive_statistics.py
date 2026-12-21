"""
Moteur de statistiques descriptives avancées — Mobility Insights Casablanca–Settat.

Calcule de manière rigoureuse et adaptée à l'échelle de mesure :
  - Effectifs, valeurs manquantes, moyenne, moyenne pondérée, médiane, mode
  - Min, max, étendue, variance, écart-type, quartiles, IQR, percentiles (P5–P95)
  - Coefficient de variation (uniquement si moyenne > 0 et valeurs non négatives)
  - Asymétrie (skewness), kurtosis en excès, MAD (écart absolu médian)
  - Intervalles de confiance paramétriques (Student) et block bootstrap (séries temporelles)
  - Comparaisons interactives par mode, zone, province, année, mois, période historique et statut.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from src.indicator_registry import (
    PUBLIC_TRANSIT_SEGMENTS,
    ROAD_TRAFFIC_SEGMENTS,
    extract_clean_indicator_frame,
    get_indicator_spec,
    has_heterogeneous_units,
    resolve_non_overlapping_geographic_grain,
)
from src.statistical_reliability import (
    compute_reliability_profile,
    moving_block_bootstrap_ci,
)


def assign_historical_period(years: pd.Series) -> pd.Series:
    """Associe chaque année à une grande période historique de mobilité à Casablanca–Settat."""
    y = pd.to_numeric(years, errors="coerce")
    conditions = [
        y < 2000,
        (y >= 2000) & (y <= 2011),
        (y >= 2012) & (y <= 2019),
        (y >= 2020) & (y <= 2021),
        y >= 2022,
    ]
    labels = [
        "1960–1999 (Historique)",
        "2000–2011 (Pré-Tramway)",
        "2012–2019 (Ère Tramway T1–T2)",
        "2020–2021 (Choc COVID-19)",
        "2022–2026 (Expansion T3–T4 & Busway)",
    ]
    return pd.Series(np.select(conditions, labels, default="Non classée"), index=years.index)


def compute_descriptive_summary(
    values: pd.Series | np.ndarray,
    weights: pd.Series | np.ndarray | None = None,
    stock_or_flow: str = "flux",
    unit: str = "",
    confidence_level: float = 0.95,
    is_time_series: bool = False,
    total_expected: int | None = None,
    dates: pd.Series | np.ndarray | None = None,
    groups: pd.Series | np.ndarray | None = None,
) -> dict[str, Any]:
    """
    Calcule un profil statistique descriptif complet pour une série numérique.

    Ne remplace jamais NaN par 0 et désactive les statistiques non pertinentes
    (ex. CV si valeurs négatives ou moyenne nulle, asymétrie si n < 3 ou série constante).
    """
    raw = pd.Series(values, dtype="float64").replace([np.inf, -np.inf], np.nan)
    n_total = int(total_expected) if total_expected is not None else int(len(raw))
    valid_mask = raw.notna()
    clean = raw[valid_mask]
    n_valid = int(len(clean))
    n_missing = max(0, n_total - n_valid)
    missing_pct = round((n_missing / n_total) * 100.0, 2) if n_total > 0 else 0.0

    base: dict[str, Any] = {
        "n_valid": n_valid,
        "n_missing": n_missing,
        "missing_pct": missing_pct,
        "unit": unit,
        "stock_or_flow": stock_or_flow,
        "is_constant": False,
        "mean": None,
        "weighted_mean": None,
        "median": None,
        "mode": None,
        "min": None,
        "max": None,
        "range": None,
        "variance": None,
        "std": None,
        "q1": None,
        "q3": None,
        "iqr": None,
        "p5": None,
        "p10": None,
        "p25": None,
        "p50": None,
        "p75": None,
        "p90": None,
        "p95": None,
        "cv_pct": None,
        "skewness": None,
        "excess_kurtosis": None,
        "mad": None,
        "ci_low": None,
        "ci_high": None,
        "ci_method": "Non calculable (n < 2)",
        "block_boot_ci_low": None,
        "block_boot_ci_high": None,
        "notes": [],
    }

    if n_valid == 0:
        base["notes"].append("Aucune observation valide disponible.")
        return base

    arr = clean.to_numpy(dtype=float)
    mean_val = float(np.mean(arr))
    med_val = float(np.median(arr))
    min_val = float(np.min(arr))
    max_val = float(np.max(arr))
    q5, q10, q25, q50, q75, q90, q95 = [float(v) for v in np.percentile(arr, [5, 10, 25, 50, 75, 90, 95])]
    iqr_val = q75 - q25
    mad_val = float(np.median(np.abs(arr - med_val)))

    # AUD-027 : pour n < 2, la variance d'échantillon (ddof=1) est mathématiquement indéfinie (None),
    # jamais 0.0 (réservé aux constantes répliquées n >= 2).
    if n_valid >= 2:
        var_val: float | None = float(np.var(arr, ddof=1))
        std_val: float | None = float(np.std(arr, ddof=1))
        is_const = bool(np.isclose(std_val, 0.0, atol=1e-12))
        if is_const:
            var_val = 0.0
            std_val = 0.0
    else:
        var_val = None
        std_val = None
        is_const = False
        base["notes"].append("Effectif n = 1 : la variance et l'écart-type d'échantillon (ddof = 1) sont indéfinis.")

    # Moyenne pondérée (si poids fournis, positifs et alignés)
    w_mean = None
    if weights is not None:
        w_series = pd.Series(weights, dtype="float64").replace([np.inf, -np.inf], np.nan)
        if len(w_series) == len(raw):
            both = valid_mask & w_series.notna() & (w_series > 0)
            if int(both.sum()) > 0:
                w_arr = w_series[both].to_numpy(dtype=float)
                v_arr = raw[both].to_numpy(dtype=float)
                w_mean = float(np.average(v_arr, weights=w_arr))

    # Mode uniquement lorsqu'une valeur se répète effectivement
    vc = clean.round(6).value_counts()
    mode_val = float(vc.index[0]) if (not vc.empty and int(vc.iloc[0]) >= 2) else None

    # Coefficient de variation uniquement pour échelle positive/ratio avec moyenne > 0 et std défini
    cv_pct = None
    if std_val is not None and not is_const and mean_val > 0 and min_val >= 0:
        cv_pct = float((std_val / mean_val) * 100.0)
    elif min_val < 0:
        base["notes"].append("CV non calculé : la variable contient des valeurs négatives (échelle d'intervalle).")

    skew_val = None
    kurt_val = None
    if is_const:
        base["notes"].append("Variable constante (variance nulle) : asymétrie, kurtosis et IC non informatifs.")
    elif n_valid >= 3:
        skew_val = float(stats.skew(arr, bias=False))
        if n_valid >= 4:
            kurt_val = float(stats.kurtosis(arr, fisher=True, bias=False))

    # Intervalle de confiance paramétrique (Student)
    ci_low, ci_high, ci_method = None, None, "Non calculable (série constante ou n < 2)"
    if n_valid >= 2 and not is_const:
        se = std_val / np.sqrt(n_valid)
        t_crit = float(stats.t.ppf(1.0 - (1.0 - confidence_level) / 2.0, df=n_valid - 1))
        ci_low = float(mean_val - t_crit * se)
        ci_high = float(mean_val + t_crit * se)
        ci_method = f"IC Student {int(confidence_level * 100)} % (suppose indépendance)"

    # Block bootstrap si série temporelle suffisamment longue (MI-079 : par clusters de dates en multi-territoires)
    bb_low, bb_high = None, None
    if is_time_series and n_valid >= 12 and not is_const:
        bb = moving_block_bootstrap_ci(
            clean,
            statistic_fn=np.mean,
            block_length=max(3, min(6, n_valid // 4)),
            n_boot=400,
            confidence=confidence_level,
            dates=dates,
            groups=groups,
        )
        bb_low = bb.get("ci_low") if bb.get("valid") else None
        bb_high = bb.get("ci_high") if bb.get("valid") else None
        if bb_low is not None:
            ci_method = f"IC Student + Block Bootstrap {int(confidence_level * 100)} % ({bb.get('resampling_mode', 'block')})"

    base.update(
        {
            "is_constant": is_const,
            "mean": mean_val,
            "weighted_mean": w_mean,
            "median": med_val,
            "mode": mode_val,
            "min": min_val,
            "max": max_val,
            "range": max_val - min_val,
            "variance": var_val,
            "std": std_val,
            "q1": q25,
            "q3": q75,
            "iqr": iqr_val,
            "p5": q5,
            "p10": q10,
            "p25": q25,
            "p50": q50,
            "p75": q75,
            "p90": q90,
            "p95": q95,
            "cv_pct": cv_pct,
            "skewness": skew_val,
            "excess_kurtosis": kurt_val,
            "mad": mad_val,
            "ci_low": ci_low,
            "ci_high": ci_high,
            "ci_method": ci_method,
            "block_boot_ci_low": bb_low,
            "block_boot_ci_high": bb_high,
        }
    )
    return base


def compute_indicator_descriptive_profile(
    df: pd.DataFrame,
    indicator_key: str,
    reliability_mode: str = "all_observations",
    segments: list[str] | None = None,
    zones: list[str] | None = None,
    year_range: tuple[int, int] | None = None,
    months: list[int] | None = None,
    confidence_level: float = 0.95,
    exclude_national: bool = True,
) -> dict[str, Any]:
    """Extrait l'indicateur nettoyé et calcule ses statistiques descriptives + profil de fiabilité."""
    spec = get_indicator_spec(indicator_key)
    clean_df = extract_clean_indicator_frame(
        df,
        indicator_key=indicator_key,
        reliability_mode=reliability_mode,
        exclude_national=exclude_national,
        exclude_composite=True,
        segments=segments,
        zones=zones,
        year_range=year_range,
        months=months,
    )
    # AUD-019 : contrôler les chevauchements parent/enfant y compris lorsque `zones` est explicitement fourni
    grain_meta: dict[str, Any] = {"grain_mode": "explicit_zones", "rows_dropped_overlap": 0, "perimeter_break": False, "warnings": []}
    overlap_detected = False
    if not clean_df.empty:
        resolved_df, g_meta = resolve_non_overlapping_geographic_grain(clean_df, indicator_key)
        if not zones:
            clean_df = resolved_df
            grain_meta = g_meta
        elif int(g_meta.get("rows_dropped_overlap", 0)) > 0:
            overlap_detected = True
            grain_meta = dict(g_meta)
            overlap_msg = (
                "AUD-019 : la sélection explicite de zones contient des territoires emboîtés parent/enfant "
                "(ex. Région + Préfecture/Province). Aucune moyenne globale n'est calculée afin d'empêcher "
                "tout double comptage ; consultez la comparaison séparée par territoire."
            )
            grain_meta["warnings"] = list(g_meta.get("warnings", [])) + [overlap_msg]
            per_zone_subgroups: list[dict[str, Any]] = []
            for z_label, z_grp in clean_df.groupby("Zone", sort=True):
                per_zone_subgroups.append(
                    {
                        "label": str(z_label),
                        "unit": spec.unit,
                        "n": int(len(z_grp)),
                        "n_records": int(len(z_grp)),
                        "summary": compute_descriptive_summary(
                            z_grp["_value"],
                            stock_or_flow=spec.stock_or_flow,
                            unit=spec.unit,
                            confidence_level=confidence_level,
                            is_time_series=z_grp["_date"].nunique() >= 12,
                            dates=z_grp["_date"] if "_date" in z_grp.columns else None,
                            groups=z_grp["territory_id"] if "territory_id" in z_grp.columns else None,
                        ),
                        "reliability": compute_reliability_profile(z_grp),
                    }
                )
            blocked_ov = compute_descriptive_summary(pd.Series(dtype=float), stock_or_flow=spec.stock_or_flow, unit=spec.unit)
            blocked_ov["n_total"] = int(len(clean_df))
            blocked_ov["n_valid"] = int(len(clean_df))
            blocked_ov["geographic_overlap_detected"] = True
            blocked_ov["notes"] = [overlap_msg]
            return {
                "indicator_key": indicator_key,
                "spec": spec,
                "data": resolved_df,
                "summary": blocked_ov,
                "reliability": compute_reliability_profile(clean_df),
                "grain_meta": grain_meta,
                "overlap_detected": True,
                "geographic_overlap_detected": True,
                "unit_conflict": False,
                "unit_conflict_message": "",
                "homogeneous_subgroups": per_zone_subgroups,
            }

    reliability = compute_reliability_profile(clean_df)
    is_ts = clean_df["_date"].nunique() >= 12 if not clean_df.empty else False

    # AUD-003 : bloquer tout calcul commun (moyenne, médiane, IC) lorsque des unités physiques
    # incompatibles sont mélangées (ex. voyageurs/jour vs véhicules/jour, ou flottes hétérogènes).
    unit_conflict, unit_conflict_msg = has_heterogeneous_units(clean_df, indicator_key)
    homogeneous_subgroups: list[dict[str, Any]] = []
    if unit_conflict and not clean_df.empty and "Segment" in clean_df.columns:
        if indicator_key == "daily_flow":
            subgroup_defs = [
                ("Transports collectifs (voyageurs/jour)", "voyageurs/jour", clean_df["Segment"].isin(PUBLIC_TRANSIT_SEGMENTS)),
                ("Trafic routier (véhicules/jour)", "véhicules/jour", clean_df["Segment"].isin(ROAD_TRAFFIC_SEGMENTS)),
            ]
        else:
            subgroup_defs = [
                (str(seg), spec.unit, clean_df["Segment"] == seg)
                for seg in sorted(clean_df["Segment"].dropna().unique().tolist())
            ]
        for grp_label, grp_unit, grp_mask in subgroup_defs:
            sub_g = clean_df[grp_mask]
            if not sub_g.empty:
                homogeneous_subgroups.append(
                    {
                        "label": grp_label,
                        "unit": grp_unit,
                        "n": int(len(sub_g)),
                        "n_records": int(len(sub_g)),
                        "summary": compute_descriptive_summary(
                            sub_g["_value"],
                            stock_or_flow=spec.stock_or_flow,
                            unit=grp_unit,
                            confidence_level=confidence_level,
                            is_time_series=sub_g["_date"].nunique() >= 12,
                            dates=sub_g["_date"] if "_date" in sub_g.columns else None,
                            groups=sub_g["territory_id"] if "territory_id" in sub_g.columns else None,
                        ),
                        "reliability": compute_reliability_profile(sub_g),
                    }
                )
        blocked_summary = compute_descriptive_summary(pd.Series(dtype=float), stock_or_flow=spec.stock_or_flow, unit=spec.unit)
        blocked_summary["n_total"] = int(len(clean_df))
        blocked_summary["n_valid"] = int(len(clean_df))
        blocked_summary["unit_conflict"] = True
        blocked_summary["notes"] = [unit_conflict_msg]
        return {
            "indicator_key": indicator_key,
            "spec": spec,
            "data": clean_df,
            "summary": blocked_summary,
            "reliability": reliability,
            "grain_meta": grain_meta,
            "overlap_detected": overlap_detected,
            "geographic_overlap_detected": overlap_detected,
            "unit_conflict": True,
            "unit_conflict_message": unit_conflict_msg,
            "homogeneous_subgroups": homogeneous_subgroups,
        }

    # MI-039 : calculer la couverture calendaire attendue (entités × mois calendaires de la plage observée)
    total_expected_grid: int | None = None
    if not clean_df.empty and "_date" in clean_df.columns and clean_df["_date"].notna().any():
        expected_sum = 0
        for (_, _), grp_e in clean_df.groupby(["Segment", "Zone"], sort=False):
            d_min, d_max = grp_e["_date"].min(), grp_e["_date"].max()
            if pd.notna(d_min) and pd.notna(d_max):
                n_cal_months = (d_max.year - d_min.year) * 12 + (d_max.month - d_min.month) + 1
                if months:
                    grid_m = pd.date_range(d_min, d_max, freq="MS")
                    n_cal_months = int(grid_m.month.isin(months).sum())
                expected_sum += max(len(grp_e), n_cal_months)
        if expected_sum > 0:
            total_expected_grid = int(expected_sum)

    # MI-040 : restreindre la pondération par Population_Totale aux seuls taux démographiques/macro compatibles
    # (jamais sur saturation_rate, travel_time ou average_fare qui nécessiteraient des poids de capacité/trafic)
    pop_weight_allowed_keys = {"urbanization_rate", "unemployment_rate", "activity_rate"}
    weights = None
    if indicator_key in pop_weight_allowed_keys and "Population_Totale" in clean_df.columns:
        w = pd.to_numeric(clean_df["Population_Totale"], errors="coerce")
        if w.notna().sum() >= 2 and (w.dropna() > 0).all():
            weights = w

    summary = compute_descriptive_summary(
        clean_df["_value"] if not clean_df.empty else pd.Series(dtype=float),
        weights=weights,
        stock_or_flow=spec.stock_or_flow,
        unit=spec.unit,
        confidence_level=confidence_level,
        is_time_series=is_ts,
        total_expected=total_expected_grid,
        dates=clean_df["_date"] if not clean_df.empty and "_date" in clean_df.columns else None,
        groups=clean_df["territory_id"] if not clean_df.empty and "territory_id" in clean_df.columns else None,
    )
    return {
        "indicator_key": indicator_key,
        "spec": spec,
        "data": clean_df,
        "summary": summary,
        "reliability": reliability,
        "grain_meta": grain_meta,
        "overlap_detected": overlap_detected,
        "geographic_overlap_detected": overlap_detected,
        "unit_conflict": False,
        "unit_conflict_message": "",
        "homogeneous_subgroups": homogeneous_subgroups,
    }


def compute_group_comparison(
    clean_df: pd.DataFrame,
    indicator_key: str,
    group_by: str = "Segment",
    confidence_level: float = 0.95,
) -> pd.DataFrame:
    """
    Calcule les statistiques descriptives ventilées par modalité (mode, zone, province, année, mois, période, statut).
    Ajoute systématiquement effectif, période, unité et part officielle.
    """
    if clean_df.empty or "_value" not in clean_df.columns:
        return pd.DataFrame()

    spec = get_indicator_spec(indicator_key)
    work = clean_df.copy()
    if group_by == "Periode_Historique":
        work["Periode_Historique"] = assign_historical_period(work["Annee"])
    elif group_by not in work.columns:
        return pd.DataFrame()

    rows = []
    for grp, g in work.groupby(group_by, dropna=False):
        if pd.isna(grp) or str(grp).strip() == "":
            continue
        s = compute_descriptive_summary(
            g["_value"],
            stock_or_flow=spec.stock_or_flow,
            unit=spec.unit,
            confidence_level=confidence_level,
            is_time_series=False,
        )
        rel = compute_reliability_profile(g)
        rows.append(
            {
                "Groupe": str(grp),
                "n": s["n_valid"],
                "Moyenne": round(s["mean"], 2) if s["mean"] is not None else None,
                "Médiane": round(s["median"], 2) if s["median"] is not None else None,
                "Écart-type": round(s["std"], 2) if s["std"] is not None else None,
                "CV (%)": round(s["cv_pct"], 2) if s["cv_pct"] is not None else None,
                "Min": round(s["min"], 2) if s["min"] is not None else None,
                "Q1": round(s["q1"], 2) if s["q1"] is not None else None,
                "Q3": round(s["q3"], 2) if s["q3"] is not None else None,
                "Max": round(s["max"], 2) if s["max"] is not None else None,
                "IQR": round(s["iqr"], 2) if s["iqr"] is not None else None,
                "MAD": round(s["mad"], 2) if s["mad"] is not None else None,
                "Asymétrie": round(s["skewness"], 3) if s["skewness"] is not None else None,
                "Part officielle (%)": rel["official_pct"],
                "Période": rel["period_str"],
                "Unité": spec.unit,
            }
        )

    res = pd.DataFrame(rows)
    if not res.empty and group_by not in ("Annee", "Mois", "Periode_Historique"):
        res = res.sort_values("Moyenne", ascending=False, na_position="last").reset_index(drop=True)
    return res


def compute_ecdf(values: pd.Series | np.ndarray) -> pd.DataFrame:
    """Calcule la fonction de répartition empirique (ECDF)."""
    arr = np.sort(pd.Series(values, dtype="float64").replace([np.inf, -np.inf], np.nan).dropna().to_numpy())
    if len(arr) == 0:
        return pd.DataFrame(columns=["x", "ecdf"])
    y = np.arange(1, len(arr) + 1) / float(len(arr))
    return pd.DataFrame({"x": arr, "ecdf": y})


def compute_kde_curve(values: pd.Series | np.ndarray, n_points: int = 160) -> pd.DataFrame:
    """Calcule une estimation de densité par noyau gaussien (KDE) si la variance est non nulle."""
    arr = pd.Series(values, dtype="float64").replace([np.inf, -np.inf], np.nan).dropna().to_numpy()
    if len(arr) < 5 or np.isclose(np.std(arr), 0.0):
        return pd.DataFrame(columns=["x", "density"])
    try:
        kde = stats.gaussian_kde(arr)
        grid = np.linspace(float(arr.min()), float(arr.max()), n_points)
        return pd.DataFrame({"x": grid, "density": kde(grid)})
    except Exception:
        return pd.DataFrame(columns=["x", "density"])
