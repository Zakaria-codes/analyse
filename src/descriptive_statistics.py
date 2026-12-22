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


# =============================================================================
# EXTRÊMES GLOBAUX & DÉTECTION D'ANOMALIES TUKEY (IQR) CENTRALISÉS
# =============================================================================

FRENCH_MONTHS_LOWER: dict[int, str] = {
    1: "janvier",
    2: "février",
    3: "mars",
    4: "avril",
    5: "mai",
    6: "juin",
    7: "juillet",
    8: "août",
    9: "septembre",
    10: "octobre",
    11: "novembre",
    12: "décembre",
}

EXTREME_CATEGORY_LABELS_FR: dict[str, str] = {
    "VALEUR_MINIMALE_GLOBALE": "Valeur minimale globale",
    "VALEUR_MAXIMALE_GLOBALE": "Valeur maximale globale",
    "VALEUR_ATYPIQUE_BASSE": "Valeur atypique basse (Tukey)",
    "VALEUR_ATYPIQUE_HAUTE": "Valeur atypique haute (Tukey)",
    "VALEUR_STRUCTURELLE": "Valeur structurelle pré-ouverture",
    "VALEUR_MANQUANTE": "Valeur manquante",
    "OBSERVATION_STANDARD": "Observation standard",
}


def format_fr_metric_value(value: float | None, unit: str = "", decimals: int = 1) -> str:
    """Formate une valeur numérique en français (virgule décimale, entiers exacts sans ,0 superflu)."""
    if value is None or not np.isfinite(value):
        return "—"
    v = round(float(value), 10)
    if abs(v) >= 1000.0 and abs(v - round(v)) < 1e-9:
        num_str = f"{int(round(v)):,}".replace(",", " ")
    elif abs(v - round(v)) < 1e-9:
        num_str = f"{int(round(v))}"
    else:
        num_str = f"{v:,.{decimals}f}".replace(",", " ").replace(".", ",")
        if "," in num_str:
            num_str = num_str.rstrip("0").rstrip(",")
    u = str(unit or "").strip()
    return f"{num_str} {u}".strip()


def _pl(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular}" if int(n) == 1 else f"{n} {plural}"


def _format_date_fr(ts: pd.Timestamp | None, include_year: bool = True) -> str:
    if ts is None or pd.isna(ts):
        return "date non renseignée"
    m_lbl = FRENCH_MONTHS_LOWER.get(int(ts.month), f"{int(ts.month):02d}")
    return f"{m_lbl} {int(ts.year)}" if include_year else m_lbl


def _build_observation_record(
    row: pd.Series,
    val: float,
    category: str,
    date_col: str | None,
    segment_col: str | None,
    zone_col: str | None,
    segment_labels: dict[str, str] | None,
) -> dict[str, Any]:
    ts = pd.NaT
    if date_col and date_col in row.index and pd.notna(row[date_col]):
        ts = pd.Timestamp(row[date_col])
    seg_raw = str(row[segment_col]).strip() if (segment_col and segment_col in row.index and pd.notna(row[segment_col])) else ""
    seg_lbl = (segment_labels or {}).get(seg_raw, seg_raw) if seg_raw else ""
    zone_lbl = str(row[zone_col]).strip() if (zone_col and zone_col in row.index and pd.notna(row[zone_col])) else ""
    return {
        "value": float(val),
        "date": ts if pd.notna(ts) else None,
        "date_iso": ts.strftime("%Y-%m") if pd.notna(ts) else None,
        "year": int(ts.year) if pd.notna(ts) else None,
        "month": int(ts.month) if pd.notna(ts) else None,
        "month_name_fr": FRENCH_MONTHS_LOWER.get(int(ts.month)) if pd.notna(ts) else None,
        "date_fr": _format_date_fr(ts, include_year=True) if pd.notna(ts) else None,
        "segment": seg_raw,
        "segment_label": seg_lbl,
        "zone": zone_lbl,
        "category": category,
        "category_label_fr": EXTREME_CATEGORY_LABELS_FR.get(category, category),
    }


def _detect_date_continuity(dates_series: pd.Series, group_series: pd.Series | None = None) -> tuple[bool | None, int]:
    """Détecte si les dates mensuelles valides sont consécutives ou comportent des lacunes calendaires."""
    valid_d = pd.to_datetime(dates_series, errors="coerce").dropna()
    if len(valid_d) < 2:
        return None, 0

    def _gaps_in_dates(dt_col: pd.Series) -> int:
        ym = sorted({(int(t.year), int(t.month)) for t in dt_col})
        if len(ym) < 2:
            return 0
        ord_m = [y * 12 + (m - 1) for y, m in ym]
        span = ord_m[-1] - ord_m[0] + 1
        return max(0, span - len(ord_m))

    if group_series is not None:
        tmp = pd.DataFrame({"_d": pd.to_datetime(dates_series, errors="coerce"), "_g": group_series}).dropna(subset=["_d"])
        total_gaps = 0
        checked = False
        for _, grp in tmp.groupby("_g", sort=False):
            if grp["_d"].nunique() >= 2:
                checked = True
                total_gaps += _gaps_in_dates(grp["_d"])
        if not checked:
            return None, 0
        return (total_gaps == 0), int(total_gaps)

    gaps = _gaps_in_dates(valid_d)
    return (gaps == 0), int(gaps)


def analyze_extremes_and_tukey_anomalies(
    data: pd.DataFrame | pd.Series | np.ndarray,
    value_col: str = "_value",
    *,
    date_col: str | None = None,
    segment_col: str | None = "Segment",
    zone_col: str | None = "Zone",
    structural_zero_mask: pd.Series | np.ndarray | None = None,
    raw_column: str | None = None,
    native_segments: tuple[str, ...] | None = None,
    unit: str = "",
    indicator_label: str = "",
    segment_labels: dict[str, str] | None = None,
    min_tukey_n: int = 4,
    expected_total: int | None = None,
) -> dict[str, Any]:
    """
    Calcule séparément les statistiques descriptives globales (min, max, moyenne, médiane, Q1, Q3,
    IQR, écart-type, effectifs valides/manquants/structurels) sur l'ENSEMBLE des observations
    valides du périmètre filtré, puis applique la détection d'anomalies de Tukey (1,5 × IQR)
    en distinguant explicitement :
      - Valeur minimale globale (`VALEUR_MINIMALE_GLOBALE`)
      - Valeur maximale globale (`VALEUR_MAXIMALE_GLOBALE`)
      - Valeur atypique basse (`VALEUR_ATYPIQUE_BASSE`)
      - Valeur atypique haute (`VALEUR_ATYPIQUE_HAUTE`)
      - Valeur structurelle pré-ouverture (`VALEUR_STRUCTURELLE`)
      - Valeur manquante (`VALEUR_MANQUANTE`)

    Ne supprime jamais automatiquement une anomalie statistique et ne remplace jamais NaN par 0.
    """
    if isinstance(data, pd.DataFrame):
        work = data.copy()
        vcol = value_col if value_col in work.columns else (raw_column if (raw_column and raw_column in work.columns) else value_col)
        if vcol not in work.columns:
            work[vcol] = np.nan
    else:
        work = pd.DataFrame({value_col: pd.Series(data)})
        vcol = value_col

    if date_col is None:
        if "_date" in work.columns:
            date_col = "_date"
        elif "Date" in work.columns:
            date_col = "Date"

    if date_col and date_col in work.columns:
        parsed_dt = pd.to_datetime(work[date_col], errors="coerce")
        if parsed_dt.isna().any() and work[date_col].notna().any():
            parsed_dt = parsed_dt.fillna(pd.to_datetime(work[date_col].astype(str).str.strip(), format="%Y-%m", errors="coerce"))
        work["_dt_parsed"] = parsed_dt
        eff_date_col: str | None = "_dt_parsed"
    else:
        eff_date_col = None

    eff_seg_col = segment_col if (segment_col and segment_col in work.columns) else None
    eff_zone_col = zone_col if (zone_col and zone_col in work.columns) else None

    raw_vals = pd.to_numeric(work[vcol], errors="coerce").astype("float64").replace([np.inf, -np.inf], np.nan)
    work["_num_val"] = raw_vals

    # Masque des zéros structurels pré-ouverture (strictement distingués des zéros post-ouverture et des manquants)
    if structural_zero_mask is not None:
        struct_mask = pd.Series(structural_zero_mask, index=work.index).fillna(False).astype(bool)
    elif raw_column and eff_seg_col and eff_date_col:
        from src.provenance import is_cell_pre_service_structural_zero

        probe = work.copy()
        if raw_column not in probe.columns:
            probe[raw_column] = probe["_num_val"]
        if "Date" not in probe.columns:
            probe["Date"] = probe[eff_date_col]
        struct_mask = is_cell_pre_service_structural_zero(probe, raw_column, native_segments=native_segments)
    else:
        struct_mask = pd.Series(False, index=work.index, dtype=bool)

    missing_mask = raw_vals.isna() & (~struct_mask)
    valid_mask = raw_vals.notna() & (~struct_mask)

    n_total_rows = int(len(work))
    n_structural_zeros = int(struct_mask.sum())
    n_valid = int(valid_mask.sum())
    n_missing_in_rows = int(missing_mask.sum())
    if expected_total is not None and int(expected_total) > (n_valid + n_structural_zeros):
        n_missing = max(n_missing_in_rows, int(expected_total) - n_valid - n_structural_zeros)
    else:
        n_missing = n_missing_in_rows

    valid_df = work[valid_mask].copy()
    if eff_date_col:
        sort_cols = [c for c in [eff_date_col, eff_seg_col, eff_zone_col] if c]
        valid_df = valid_df.sort_values(sort_cols, na_position="last")

    # Profil de fiabilité sur les observations actives valides (ou sur l'ensemble si uniquement pré-ouverture)
    rel_source = valid_df if not valid_df.empty else work
    if not rel_source.empty and ("_cell_status" in rel_source.columns or "Statut_Donnee" in rel_source.columns):
        rel_profile = compute_reliability_profile(rel_source)
        official_pct = float(rel_profile.get("official_pct", 0.0))
        reconstructed_pct = round(max(0.0, 100.0 - official_pct), 1)
    else:
        rel_profile = {"official_pct": 0.0, "period_str": "—", "n": n_valid}
        official_pct = None
        reconstructed_pct = None

    result: dict[str, Any] = {
        "indicator_label": indicator_label,
        "unit": unit,
        "n_total_rows": n_total_rows,
        "n_valid": n_valid,
        "n_missing": n_missing,
        "n_structural_zeros": n_structural_zeros,
        "min": None,
        "max": None,
        "mean": None,
        "median": None,
        "q1": None,
        "q3": None,
        "iqr": None,
        "std": None,
        "is_constant": False,
        "has_negative_values": False,
        "global_min_records": [],
        "global_max_records": [],
        "n_min_ties": 0,
        "n_max_ties": 0,
        "tukey_applicable": False,
        "tukey_status": "EMPTY",
        "tukey_reason_fr": "",
        "tukey_lower_fence": None,
        "tukey_upper_fence": None,
        "low_anomalies": [],
        "high_anomalies": [],
        "n_low_anomalies": 0,
        "n_high_anomalies": 0,
        "n_total_anomalies": 0,
        "anomalies_never_auto_removed": True,
        "dates_consecutive": None,
        "n_calendar_gaps": 0,
        "n_distinct_dates": 0,
        "distinct_years": [],
        "distinct_months": [],
        "distinct_segments": [],
        "distinct_segment_labels": [],
        "period_start": None,
        "period_end": None,
        "official_pct": official_pct,
        "reconstructed_pct": reconstructed_pct,
        "is_mostly_non_direct": bool(official_pct is not None and official_pct < 50.0),
        "reliability_profile": rel_profile,
        "classified_df": pd.DataFrame(),
    }

    if eff_seg_col and not work.empty:
        segs_all = sorted(work[eff_seg_col].dropna().astype(str).str.strip().unique().tolist())
        segs_all = [s for s in segs_all if s]
        result["distinct_segments"] = segs_all
        result["distinct_segment_labels"] = [(segment_labels or {}).get(s, s) for s in segs_all]

    # Cas 1 : aucune observation valide (vide ou uniquement pré-ouverture)
    if n_valid == 0:
        if n_structural_zeros > 0:
            result["tukey_status"] = "PRE_OPENING_ONLY"
            result["tukey_reason_fr"] = (
                f"Période antérieure à la mise en service commerciale : {n_structural_zeros} zéro(s) structurel(s) "
                "pré-ouverture exclus des statistiques d'exploitation active."
            )
        else:
            result["tukey_status"] = "EMPTY"
            result["tukey_reason_fr"] = "Aucune observation valide disponible dans la sélection active."
        # Construire le tableau classifié même si tout est structurel / manquant
        if not work.empty:
            cats = np.where(struct_mask, EXTREME_CATEGORY_LABELS_FR["VALEUR_STRUCTURELLE"], EXTREME_CATEGORY_LABELS_FR["VALEUR_MANQUANTE"])
            result["classified_df"] = pd.DataFrame(
                {
                    "Date": work[eff_date_col].dt.strftime("%Y-%m") if eff_date_col else None,
                    "Segment": work[eff_seg_col] if eff_seg_col else None,
                    "Zone": work[eff_zone_col] if eff_zone_col else None,
                    "Valeur": raw_vals,
                    "Categorie_Observation": cats,
                    "Est_Minimum_Global": False,
                    "Est_Maximum_Global": False,
                    "Est_Atypique_Basse": False,
                    "Est_Atypique_Haute": False,
                    "Est_Zero_Structurel": struct_mask.to_numpy(dtype=bool),
                    "Est_Manquante": missing_mask.to_numpy(dtype=bool),
                }
            )
        return result

    # Statistiques descriptives globales sur l'ENSEMBLE des observations valides (jamais sur le sous-ensemble outliers)
    vals = valid_df["_num_val"].to_numpy(dtype=float)
    min_val = float(np.min(vals))
    max_val = float(np.max(vals))
    mean_val = float(np.mean(vals))
    med_val = float(np.median(vals))
    q1_val = float(np.percentile(vals, 25))
    q3_val = float(np.percentile(vals, 75))
    iqr_val = float(q3_val - q1_val)
    std_val: float | None = float(np.std(vals, ddof=1)) if n_valid >= 2 else None
    is_const = bool(n_valid >= 2 and np.isclose(min_val, max_val, atol=1e-12))
    if is_const:
        std_val = 0.0
        iqr_val = 0.0

    # Extrema globaux avec gestion complète des ex æquo
    min_tie_mask = np.isclose(vals, min_val, atol=1e-9)
    max_tie_mask = np.isclose(vals, max_val, atol=1e-9)
    min_records = [
        _build_observation_record(valid_df.iloc[i], float(vals[i]), "VALEUR_MINIMALE_GLOBALE", eff_date_col, eff_seg_col, eff_zone_col, segment_labels)
        for i in np.flatnonzero(min_tie_mask)
    ]
    max_records = [
        _build_observation_record(valid_df.iloc[i], float(vals[i]), "VALEUR_MAXIMALE_GLOBALE", eff_date_col, eff_seg_col, eff_zone_col, segment_labels)
        for i in np.flatnonzero(max_tie_mask)
    ]

    # Métadonnées temporelles et continuité des dates
    if eff_date_col and valid_df[eff_date_col].notna().any():
        d_valid = valid_df[eff_date_col].dropna()
        result["n_distinct_dates"] = int(d_valid.nunique())
        result["distinct_years"] = sorted({int(t.year) for t in d_valid})
        result["distinct_months"] = sorted({int(t.month) for t in d_valid})
        result["period_start"] = d_valid.min().strftime("%Y-%m")
        result["period_end"] = d_valid.max().strftime("%Y-%m")
        grp_key = valid_df[eff_seg_col] if eff_seg_col else None
        is_consec, n_gaps = _detect_date_continuity(valid_df[eff_date_col], group_series=grp_key)
        result["dates_consecutive"] = is_consec
        result["n_calendar_gaps"] = n_gaps

    if eff_seg_col:
        segs_valid = sorted(valid_df[eff_seg_col].dropna().astype(str).str.strip().unique().tolist())
        segs_valid = [s for s in segs_valid if s]
        result["distinct_segments"] = segs_valid
        result["distinct_segment_labels"] = [(segment_labels or {}).get(s, s) for s in segs_valid]

    # Règle de Tukey (1,5 × IQR) avec conditions d'utilisation strictes
    tukey_applicable = False
    tukey_lower: float | None = None
    tukey_upper: float | None = None
    low_anomalies: list[dict[str, Any]] = []
    high_anomalies: list[dict[str, Any]] = []
    low_mask_valid = np.zeros(n_valid, dtype=bool)
    high_mask_valid = np.zeros(n_valid, dtype=bool)

    if n_valid == 1:
        tukey_status = "SINGLE_OBSERVATION"
        tukey_reason = "Une seule observation valide : dispersion et méthode de Tukey non applicables."
    elif n_valid < int(min_tukey_n):
        tukey_status = "INSUFFICIENT_SAMPLE"
        tukey_reason = f"Effectif insuffisant (n = {n_valid} < {min_tukey_n}) pour appliquer la règle de Tukey (1,5 × IQR)."
    elif is_const:
        tukey_status = "CONSTANT_SERIES"
        tukey_reason = "Série constante (écart-type et IQR nuls) : aucune valeur atypique."
    elif iqr_val <= 1e-12:
        tukey_status = "ZERO_IQR"
        tukey_reason = (
            "Écart interquartile nul (Q1 = Q3) : les bornes de Tukey (1,5 × IQR) sont dégénérées ; "
            "les valeurs minimales et maximales globales restent présentées."
        )
    else:
        tukey_applicable = True
        tukey_lower = float(q1_val - 1.5 * iqr_val)
        tukey_upper = float(q3_val + 1.5 * iqr_val)
        low_mask_valid = vals < tukey_lower - 1e-12
        high_mask_valid = vals > tukey_upper + 1e-12

        low_indices = np.flatnonzero(low_mask_valid)
        low_indices = low_indices[np.argsort(vals[low_indices], kind="mergesort")]
        low_anomalies = [
            _build_observation_record(valid_df.iloc[i], float(vals[i]), "VALEUR_ATYPIQUE_BASSE", eff_date_col, eff_seg_col, eff_zone_col, segment_labels)
            for i in low_indices
        ]

        high_indices = np.flatnonzero(high_mask_valid)
        high_indices = high_indices[np.argsort(-vals[high_indices], kind="mergesort")]
        high_anomalies = [
            _build_observation_record(valid_df.iloc[i], float(vals[i]), "VALEUR_ATYPIQUE_HAUTE", eff_date_col, eff_seg_col, eff_zone_col, segment_labels)
            for i in high_indices
        ]

        if low_anomalies and high_anomalies:
            tukey_status = "BOTH_LOW_AND_HIGH"
            tukey_reason = "Anomalies basses et hautes détectées simultanément selon la méthode de Tukey (1,5 × IQR)."
        elif low_anomalies:
            tukey_status = "LOW_ONLY"
            tukey_reason = "Anomalie(s) basse(s) uniquement détectée(s) selon la méthode de Tukey (1,5 × IQR)."
        elif high_anomalies:
            tukey_status = "HIGH_ONLY"
            tukey_reason = "Anomalie(s) haute(s) uniquement détectée(s) selon la méthode de Tukey (1,5 × IQR)."
        else:
            tukey_status = "NO_ANOMALIES"
            tukey_reason = "Aucune valeur atypique détectée selon la méthode de Tukey (1,5 × IQR)."

    # Table complète de classification par observation (jamais de suppression d'anomalies)
    is_min_all = pd.Series(False, index=work.index, dtype=bool)
    is_max_all = pd.Series(False, index=work.index, dtype=bool)
    is_low_all = pd.Series(False, index=work.index, dtype=bool)
    is_high_all = pd.Series(False, index=work.index, dtype=bool)

    is_min_all.loc[valid_df.index] = min_tie_mask
    is_max_all.loc[valid_df.index] = max_tie_mask
    is_low_all.loc[valid_df.index] = low_mask_valid
    is_high_all.loc[valid_df.index] = high_mask_valid

    cat_labels = []
    for idx_r in work.index:
        if bool(struct_mask.loc[idx_r]):
            cat_labels.append(EXTREME_CATEGORY_LABELS_FR["VALEUR_STRUCTURELLE"])
        elif bool(missing_mask.loc[idx_r]):
            cat_labels.append(EXTREME_CATEGORY_LABELS_FR["VALEUR_MANQUANTE"])
        elif bool(is_low_all.loc[idx_r]) and bool(is_min_all.loc[idx_r]):
            cat_labels.append("Valeur atypique basse (minimum global)")
        elif bool(is_high_all.loc[idx_r]) and bool(is_max_all.loc[idx_r]):
            cat_labels.append("Valeur atypique haute (maximum global)")
        elif bool(is_low_all.loc[idx_r]):
            cat_labels.append(EXTREME_CATEGORY_LABELS_FR["VALEUR_ATYPIQUE_BASSE"])
        elif bool(is_high_all.loc[idx_r]):
            cat_labels.append(EXTREME_CATEGORY_LABELS_FR["VALEUR_ATYPIQUE_HAUTE"])
        elif bool(is_min_all.loc[idx_r]) and bool(is_max_all.loc[idx_r]):
            cat_labels.append("Valeur constante (minimum et maximum globaux)")
        elif bool(is_min_all.loc[idx_r]):
            cat_labels.append(EXTREME_CATEGORY_LABELS_FR["VALEUR_MINIMALE_GLOBALE"])
        elif bool(is_max_all.loc[idx_r]):
            cat_labels.append(EXTREME_CATEGORY_LABELS_FR["VALEUR_MAXIMALE_GLOBALE"])
        else:
            cat_labels.append(EXTREME_CATEGORY_LABELS_FR["OBSERVATION_STANDARD"])

    classified_df = pd.DataFrame(
        {
            "Date": work[eff_date_col].dt.strftime("%Y-%m") if eff_date_col else None,
            "Segment": work[eff_seg_col].map(lambda s: (segment_labels or {}).get(str(s), str(s))) if eff_seg_col else None,
            "Zone": work[eff_zone_col] if eff_zone_col else None,
            "Valeur": raw_vals,
            "Categorie_Observation": cat_labels,
            "Est_Minimum_Global": is_min_all.to_numpy(dtype=bool),
            "Est_Maximum_Global": is_max_all.to_numpy(dtype=bool),
            "Est_Atypique_Basse": is_low_all.to_numpy(dtype=bool),
            "Est_Atypique_Haute": is_high_all.to_numpy(dtype=bool),
            "Est_Zero_Structurel": struct_mask.to_numpy(dtype=bool),
            "Est_Manquante": missing_mask.to_numpy(dtype=bool),
        }
    )

    result.update(
        {
            "min": min_val,
            "max": max_val,
            "mean": mean_val,
            "median": med_val,
            "q1": q1_val,
            "q3": q3_val,
            "iqr": iqr_val,
            "std": std_val,
            "is_constant": is_const,
            "has_negative_values": bool(min_val < 0.0),
            "global_min_records": min_records,
            "global_max_records": max_records,
            "n_min_ties": int(len(min_records)),
            "n_max_ties": int(len(max_records)),
            "tukey_applicable": tukey_applicable,
            "tukey_status": tukey_status,
            "tukey_reason_fr": tukey_reason,
            "tukey_lower_fence": tukey_lower,
            "tukey_upper_fence": tukey_upper,
            "low_anomalies": low_anomalies,
            "high_anomalies": high_anomalies,
            "n_low_anomalies": int(len(low_anomalies)),
            "n_high_anomalies": int(len(high_anomalies)),
            "n_total_anomalies": int(len(low_anomalies) + len(high_anomalies)),
            "classified_df": classified_df,
        }
    )
    return result


def _format_record_ref_fr(rec: dict[str, Any], multi_segment: bool, single_year: int | None) -> str:
    """Formate la référence contextuelle (segment + mois année) d'une observation extrême ou atypique."""
    _ = single_year
    parts: list[str] = []
    if multi_segment and rec.get("segment_label"):
        parts.append(str(rec["segment_label"]))
    if rec.get("date") is not None:
        parts.append(_format_date_fr(rec["date"], include_year=True))
    elif rec.get("zone"):
        parts.append(str(rec["zone"]))
    return ", ".join(parts)


def _format_record_list_fr(records: list[dict[str, Any]], multi_segment: bool, single_year: int | None, max_items: int = 3) -> str:
    refs = [_format_record_ref_fr(r, multi_segment=multi_segment, single_year=single_year) for r in records]
    refs = [r for r in refs if r]
    if not refs:
        return ""
    if len(refs) <= max_items:
        return ", ".join(refs)
    return ", ".join(refs[:max_items]) + f" (+ {len(refs) - max_items} autre(s))"


def format_extremes_and_tukey_summary_fr(
    analysis: dict[str, Any],
    *,
    subject_label: str = "La série",
    mean_verb: str = "atteint en moyenne",
) -> dict[str, str]:
    """
    Génère dynamiquement un titre, un constat statistique en français et une note de fiabilité
    strictement cohérents avec `analyze_extremes_and_tukey_anomalies()`.
    Ne confond jamais une anomalie basse avec le maximum global ni une anomalie haute avec le minimum global.
    """
    unit = str(analysis.get("unit") or "").strip()
    n_valid = int(analysis.get("n_valid", 0))
    n_missing = int(analysis.get("n_missing", 0))
    n_struct = int(analysis.get("n_structural_zeros", 0))
    multi_seg = len(analysis.get("distinct_segments") or []) > 1
    distinct_years = analysis.get("distinct_years") or []
    single_year = int(distinct_years[0]) if len(distinct_years) == 1 else None

    # Note de fiabilité et précautions d'interprétation
    rel_parts: list[str] = []
    off_pct = analysis.get("official_pct")
    rec_pct = analysis.get("reconstructed_pct")
    if n_valid > 0 and off_pct is not None:
        if off_pct < 50.0:
            rel_parts.append(
                f"Série majoritairement estimée/reconstruite (part directe : {format_fr_metric_value(off_pct, '%')} ; "
                f"estimée/mixte/interpolée : {format_fr_metric_value(rec_pct, '%')})"
            )
        else:
            rel_parts.append(f"Part directe : {format_fr_metric_value(off_pct, '%')}")
    if n_struct > 0:
        rel_parts.append(
            f"{_pl(n_struct, 'zéro structurel pré-ouverture exclu', 'zéros structurels pré-ouverture exclus')} des calculs d'exploitation active"
        )
    if n_missing > 0:
        rel_parts.append(f"{_pl(n_missing, 'valeur manquante non imputée', 'valeurs manquantes non imputées')}")
    rel_parts.append(
        "Les valeurs atypiques ne sont jamais supprimées automatiquement et ne fondent pas d'interprétation causale sans vérification"
    )
    reliability_note = " · ".join(rel_parts) + "."

    # Cas pré-ouverture seule ou vide
    if n_valid == 0:
        if n_struct > 0:
            return {
                "title": f"Période pré-ouverture : {_pl(n_struct, 'zéro structurel', 'zéros structurels')} ({subject_label})",
                "finding_fr": (
                    f"{subject_label} ne comporte aucune observation d'exploitation active dans la sélection : "
                    f"{'la ligne enregistrée correspond' if n_struct == 1 else f'les {n_struct} lignes enregistrées correspondent'} "
                    "exclusivement à des zéros structurels pré-ouverture (avant mise en service commerciale). "
                    "Aucun minimum, maximum ni anomalie d'exploitation n'est calculé."
                ),
                "reliability_note": reliability_note,
            }
        return {
            "title": f"Aucune observation valide ({subject_label})",
            "finding_fr": (
                f"Aucune observation numérique valide n'est disponible pour {subject_label.lower()} dans la sélection active"
                + (f" ({_pl(n_missing, 'valeur manquante', 'valeurs manquantes')})." if n_missing > 0 else ".")
            ),
            "reliability_note": reliability_note,
        }

    mean_txt = format_fr_metric_value(analysis["mean"], unit)
    med_txt = format_fr_metric_value(analysis["median"], unit)
    min_txt = format_fr_metric_value(analysis["min"], unit)
    max_txt = format_fr_metric_value(analysis["max"], unit)
    q1_txt = format_fr_metric_value(analysis["q1"], unit)
    q3_txt = format_fr_metric_value(analysis["q3"], unit)
    iqr_txt = format_fr_metric_value(analysis["iqr"], unit)
    std_txt = format_fr_metric_value(analysis["std"], unit) if analysis["std"] is not None else "indéfini"

    # Cas n = 1
    if n_valid == 1:
        only_rec = analysis["global_min_records"][0]
        ref_only = _format_record_ref_fr(only_rec, multi_segment=multi_seg, single_year=None)
        return {
            "title": f"Observation unique ({min_txt}) — {subject_label}",
            "finding_fr": (
                f"{subject_label} comporte une seule observation valide dans la sélection : {min_txt}"
                + (f" ({ref_only})" if ref_only else "")
                + ". Le minimum global, le maximum global et la moyenne coïncident ; l'écart-type et la détection d'anomalies de Tukey sont non applicables (n = 1)."
            ),
            "reliability_note": reliability_note,
        }

    # Construction de la phrase descriptive globale (sur TOUTES les observations valides)
    if single_year is not None and not multi_seg and n_valid == 12 and len(analysis.get("distinct_months") or []) == 12:
        scope_phrase = f"sur les 12 mois de l'année {single_year}"
    elif single_year is not None and not multi_seg:
        scope_phrase = f"sur {n_valid} observation(s) de l'année {single_year}"
    elif analysis.get("period_start") and analysis.get("period_end"):
        if analysis["period_start"] == analysis["period_end"]:
            scope_phrase = f"sur {n_valid} observation(s) ({analysis['period_start']})"
        else:
            scope_phrase = f"sur {n_valid} observations ({analysis['period_start']} → {analysis['period_end']})"
    else:
        scope_phrase = f"sur {n_valid} observations valides"

    sentences: list[str] = []

    if analysis["is_constant"]:
        sentences.append(
            f"{subject_label} est constante {scope_phrase}, égale à {mean_txt} "
            f"(minimum global = maximum global = {min_txt}, Q1 = Q3 = {q1_txt}, IQR = {iqr_txt}, écart-type = {std_txt})."
        )
        sentences.append("La méthode de Tukey (1,5 × IQR) n'est pas applicable sur une série constante : aucune valeur atypique détectée.")
        title = f"Série constante ({min_txt}) — aucune valeur atypique"
    else:
        sentences.append(
            f"{subject_label} {mean_verb} {mean_txt} {scope_phrase} "
            f"(médiane : {med_txt} ; Q1–Q3 : {q1_txt}–{q3_txt} ; IQR : {iqr_txt} ; écart-type : {std_txt})."
        )

        # Phrase explicite des extrêmes globaux (avec gestion des ex æquo)
        min_recs = analysis["global_min_records"]
        max_recs = analysis["global_max_records"]
        if len(min_recs) > 1:
            min_ctx = _format_record_list_fr(min_recs, multi_segment=multi_seg, single_year=single_year)
            min_phrase = f"Le minimum global de {min_txt} est atteint ex æquo sur {len(min_recs)} observations" + (f" ({min_ctx})" if min_ctx else "")
        else:
            min_ref = _format_record_ref_fr(min_recs[0], multi_segment=multi_seg, single_year=single_year)
            if min_ref and not multi_seg and min_recs[0].get("date") is not None:
                min_phrase = f"Le minimum global est de {min_txt} en {min_ref}"
            else:
                min_phrase = f"Le minimum global est de {min_txt}" + (f" ({min_ref})" if min_ref else "")

        if len(max_recs) > 1:
            max_ctx = _format_record_list_fr(max_recs, multi_segment=multi_seg, single_year=single_year)
            max_phrase = f"le maximum global de {max_txt} est atteint ex æquo sur {len(max_recs)} observations" + (f" ({max_ctx})" if max_ctx else "")
        else:
            max_ref = _format_record_ref_fr(max_recs[0], multi_segment=multi_seg, single_year=single_year)
            if max_ref and not multi_seg and max_recs[0].get("date") is not None:
                max_phrase = f"le maximum global est de {max_txt} en {max_ref}"
            else:
                max_phrase = f"le maximum global est de {max_txt}" + (f" ({max_ref})" if max_ref else "")

        sentences.append(f"{min_phrase} et {max_phrase}.")

        # Phrase Tukey distincte des extrêmes globaux
        status = analysis["tukey_status"]
        if not analysis["tukey_applicable"]:
            sentences.append(analysis["tukey_reason_fr"])
            title = f"Extrêmes globaux ({min_txt} à {max_txt}) — Tukey non applicable"
        else:
            lo_f = format_fr_metric_value(analysis["tukey_lower_fence"], unit)
            hi_f = format_fr_metric_value(analysis["tukey_upper_fence"], unit)
            low_anoms = analysis["low_anomalies"]
            high_anoms = analysis["high_anomalies"]
            n_lo = len(low_anoms)
            n_hi = len(high_anoms)
            n_tot = n_lo + n_hi

            if status == "NO_ANOMALIES":
                sentences.append(
                    f"La méthode de Tukey (1,5 × IQR ; bornes [{lo_f} ; {hi_f}]) n'identifie aucune valeur atypique basse ni haute."
                )
                title = f"Extrêmes globaux ({min_txt} à {max_txt}) — aucune valeur atypique"
            elif status == "LOW_ONLY":
                if n_lo == 1:
                    r0 = low_anoms[0]
                    ref0 = _format_record_ref_fr(r0, multi_segment=multi_seg, single_year=single_year)
                    loc0 = f"en {ref0}" if (ref0 and not multi_seg and r0.get("date") is not None) else (f"({ref0})" if ref0 else "")
                    sentences.append(
                        f"La méthode de Tukey (1,5 × IQR ; bornes [{lo_f} ; {hi_f}]) identifie 1 valeur atypique basse : "
                        f"{format_fr_metric_value(r0['value'], unit)} {loc0}".strip() + ", sans valeur atypique haute."
                    )
                else:
                    lowest = low_anoms[0]
                    refs_lo = _format_record_list_fr(low_anoms, multi_segment=multi_seg, single_year=single_year)
                    sentences.append(
                        f"La méthode de Tukey (1,5 × IQR ; bornes [{lo_f} ; {hi_f}]) identifie {n_lo} valeurs atypiques basses "
                        f"(plus basse : {format_fr_metric_value(lowest['value'], unit)} ; {refs_lo}), sans valeur atypique haute."
                    )
                title = f"{_pl(n_lo, 'valeur atypique basse', 'valeurs atypiques basses')} — extrêmes globaux {min_txt} à {max_txt}"
            elif status == "HIGH_ONLY":
                if n_hi == 1:
                    r0 = high_anoms[0]
                    ref0 = _format_record_ref_fr(r0, multi_segment=multi_seg, single_year=single_year)
                    loc0 = f"en {ref0}" if (ref0 and not multi_seg and r0.get("date") is not None) else (f"({ref0})" if ref0 else "")
                    sentences.append(
                        f"La méthode de Tukey (1,5 × IQR ; bornes [{lo_f} ; {hi_f}]) identifie 1 valeur atypique haute : "
                        f"{format_fr_metric_value(r0['value'], unit)} {loc0}".strip() + ", sans valeur atypique basse."
                    )
                else:
                    highest = high_anoms[0]
                    refs_hi = _format_record_list_fr(high_anoms, multi_segment=multi_seg, single_year=single_year)
                    sentences.append(
                        f"La méthode de Tukey (1,5 × IQR ; bornes [{lo_f} ; {hi_f}]) identifie {n_hi} valeurs atypiques hautes "
                        f"(plus haute : {format_fr_metric_value(highest['value'], unit)} ; {refs_hi}), sans valeur atypique basse."
                    )
                title = f"{_pl(n_hi, 'valeur atypique haute', 'valeurs atypiques hautes')} — extrêmes globaux {min_txt} à {max_txt}"
            else:
                lowest = low_anoms[0]
                highest = high_anoms[0]
                ref_lo = _format_record_ref_fr(lowest, multi_segment=multi_seg, single_year=single_year)
                ref_hi = _format_record_ref_fr(highest, multi_segment=multi_seg, single_year=single_year)
                sentences.append(
                    f"La méthode de Tukey (1,5 × IQR ; bornes [{lo_f} ; {hi_f}]) identifie {n_tot} valeurs atypiques : "
                    f"{_pl(n_lo, 'basse', 'basses')} (minimum atypique : {format_fr_metric_value(lowest['value'], unit)}"
                    + (f", {ref_lo}" if ref_lo else "")
                    + f") et {_pl(n_hi, 'haute', 'hautes')} (maximum atypique : {format_fr_metric_value(highest['value'], unit)}"
                    + (f", {ref_hi}" if ref_hi else "")
                    + ")."
                )
                title = f"{n_tot} valeurs atypiques ({_pl(n_lo, 'basse', 'basses')}, {_pl(n_hi, 'haute', 'hautes')}) — extrêmes {min_txt} à {max_txt}"

    if analysis.get("dates_consecutive") is False and int(analysis.get("n_calendar_gaps", 0)) > 0:
        n_g = int(analysis["n_calendar_gaps"])
        sentences.append(f"Dates non consécutives dans la sélection ({_pl(n_g, 'mois calendaire manquant', 'mois calendaires manquants')}).")
    if n_missing > 0:
        sentences.append(f"{_pl(n_missing, 'valeur manquante recensée et non imputée', 'valeurs manquantes recensées et non imputées')}.")

    return {
        "title": title,
        "finding_fr": " ".join(sentences),
        "reliability_note": reliability_note,
    }
