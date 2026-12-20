"""
Moteur d'intelligence saisonnière — Mobility Insights Casablanca–Settat.

Fournit :
  - Matrice Année × Mois (heatmap)
  - Profils et indices saisonniers mensuels (Base 100 = moyenne globale)
  - Mois de pointe, mois creux, amplitude saisonnière et variabilité mensuelle
  - Comparaison des profils saisonniers entre périodes historiques
  - Comparaison multi-modes (Tramway, Busway, Bus, Taxi, TNR, Trafic routier...)
  - Séparation explicite observations officielles directes vs mensuelles reconstruites.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.indicator_registry import (
    extract_clean_indicator_frame,
    get_indicator_spec,
)
from src.statistical_validation import detect_reconstructed_seasonality
from src.time_series_analysis import prepare_regular_time_series

MONTH_NAMES_FR = {
    1: "Jan",
    2: "Fév",
    3: "Mar",
    4: "Avr",
    5: "Mai",
    6: "Juin",
    7: "Juil",
    8: "Août",
    9: "Sep",
    10: "Oct",
    11: "Nov",
    12: "Déc",
}


def _compute_monthly_profile_from_frame(frame: pd.DataFrame, indicator_key: str) -> pd.DataFrame:
    """Calcule le profil saisonnier mensuel (mois 1..12) sur un grain géographique unique et déterministe."""
    if frame.empty or "_date" not in frame.columns or "_value" not in frame.columns:
        return pd.DataFrame()

    prep = prepare_regular_time_series(frame, indicator_key=indicator_key, frequency="MS")
    sdf = prep["series_df"]
    if sdf.empty or "value" not in sdf.columns:
        return pd.DataFrame()

    monthly = sdf.dropna(subset=["value"]).copy()
    if monthly.empty:
        return pd.DataFrame()

    monthly["year"] = monthly["date"].dt.year
    monthly["month"] = monthly["date"].dt.month

    overall_mean = float(monthly["value"].mean())
    rows = []
    for m in range(1, 13):
        sub = monthly[monthly["month"] == m]["value"]
        if sub.empty:
            continue
        m_mean = float(sub.mean())
        m_med = float(sub.median())
        m_std = float(sub.std(ddof=1)) if len(sub) >= 2 else 0.0
        cv_pct = float((m_std / m_mean) * 100.0) if (m_mean > 0 and len(sub) >= 2) else None
        idx_100 = float((m_mean / overall_mean) * 100.0) if overall_mean != 0 else np.nan
        rows.append(
            {
                "Mois_Num": m,
                "Mois": MONTH_NAMES_FR[m],
                "Nb années": int(len(sub)),
                "Moyenne": round(m_mean, 2),
                "Médiane": round(m_med, 2),
                "Écart-type": round(m_std, 2),
                "CV mensuel (%)": round(cv_pct, 2) if cv_pct is not None else None,
                "Indice saisonnier (Base 100)": round(idx_100, 2) if not np.isnan(idx_100) else None,
                "Écart absolu vs moyenne": round(m_mean - overall_mean, 2),
            }
        )
    return pd.DataFrame(rows)


def compute_seasonality_profile(
    clean_df: pd.DataFrame,
    indicator_key: str,
) -> dict[str, Any]:
    """
    Calcule le profil saisonnier complet (matrice Année × Mois, indices, pointe/creux,
    amplitude et ventilation Officiel direct vs Reconstruit) en respectant un grain géographique
    unique (MI-001) et une agrégation stock par entité (MI-002).
    """
    get_indicator_spec(indicator_key)
    empty_res: dict[str, Any] = {
        "success": False,
        "year_month_matrix": pd.DataFrame(),
        "monthly_profile": pd.DataFrame(),
        "peak_month": None,
        "trough_month": None,
        "seasonal_amplitude_pts": None,
        "official_profile": pd.DataFrame(),
        "reconstructed_profile": pd.DataFrame(),
        "seasonality_audit": detect_reconstructed_seasonality(clean_df),
        "warnings": [],
    }
    if clean_df.empty or "_date" not in clean_df.columns or "_value" not in clean_df.columns:
        empty_res["warnings"].append("Aucune donnée disponible pour l'analyse saisonnière.")
        return empty_res

    work = clean_df.dropna(subset=["_date", "_value"]).copy()
    prep = prepare_regular_time_series(work, indicator_key=indicator_key, frequency="MS")
    if prep.get("unit_conflict"):
        empty_res["warnings"].extend(prep.get("warnings", []))
        return empty_res

    monthly = prep["series_df"].dropna(subset=["value"]).copy()
    if monthly.empty:
        empty_res["warnings"].extend(prep.get("warnings", []) or ["Aucune série mensuelle agrégeable."])
        return empty_res

    monthly["Annee"] = monthly["date"].dt.year
    monthly["Mois"] = monthly["date"].dt.month

    if monthly["Mois"].nunique() < 3:
        empty_res["warnings"].append("Moins de 3 mois distincts observés : analyse saisonnière non pertinente.")
        return empty_res

    pivot = monthly.pivot(index="Annee", columns="Mois", values="value")
    pivot = pivot.reindex(columns=range(1, 13))
    pivot.columns = [MONTH_NAMES_FR[m] for m in range(1, 13)]

    profile = _compute_monthly_profile_from_frame(work, indicator_key)

    # Ventilation séparée Officiel direct vs Reconstruit/Mixte/Estimé (en utilisant _cell_status si disponible)
    methods = work["Methode_Estimation"].fillna("").astype(str) if "Methode_Estimation" in work.columns else pd.Series([""] * len(work), index=work.index)
    status_col = "_cell_status" if "_cell_status" in work.columns else "Statut_Donnee"
    statuses = work[status_col].fillna("").astype(str) if status_col in work.columns else pd.Series([""] * len(work), index=work.index)

    official_direct_mask = statuses.isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"]) & ~methods.str.contains(
        "saisonnalite|desagregation|interpolation", case=False, regex=True
    )
    off_profile = _compute_monthly_profile_from_frame(work[official_direct_mask], indicator_key)
    rec_profile = _compute_monthly_profile_from_frame(work[~official_direct_mask], indicator_key)

    peak_month, trough_month, amp_pts = None, None, None
    valid_idx = profile.dropna(subset=["Indice saisonnier (Base 100)"])
    if not valid_idx.empty:
        p_row = valid_idx.loc[valid_idx["Indice saisonnier (Base 100)"].idxmax()]
        t_row = valid_idx.loc[valid_idx["Indice saisonnier (Base 100)"].idxmin()]
        peak_month = f"{p_row['Mois']} ({p_row['Indice saisonnier (Base 100)']:.1f})"
        trough_month = f"{t_row['Mois']} ({t_row['Indice saisonnier (Base 100)']:.1f})"
        amp_pts = round(float(p_row["Indice saisonnier (Base 100)"] - t_row["Indice saisonnier (Base 100)"]), 2)

    seas_audit = detect_reconstructed_seasonality(work)
    warnings_list: list[str] = list(prep.get("geographic_grain", {}).get("warnings", []))
    if seas_audit["has_reconstructed_seasonality"]:
        warnings_list.append(
            f"Attention méthodologique : {seas_audit['reconstructed_pct']} % des observations de cette sélection "
            f"utilisent une saisonnalité reconstruite/désagrégée ({', '.join(seas_audit['methods_detected'][:2])}). "
            "Seule la courbe « Officiel direct » reflète des variations mensuelles mesurées sans reconstruction."
        )

    return {
        "success": True,
        "year_month_matrix": pivot,
        "monthly_profile": profile,
        "peak_month": peak_month,
        "trough_month": trough_month,
        "seasonal_amplitude_pts": amp_pts,
        "official_profile": off_profile,
        "reconstructed_profile": rec_profile,
        "n_official_direct": int(official_direct_mask.sum()),
        "n_reconstructed": int((~official_direct_mask).sum()),
        "seasonality_audit": seas_audit,
        "warnings": warnings_list,
    }


def compare_seasonality_across_periods(
    clean_df: pd.DataFrame,
    indicator_key: str,
    split_year: int | None = None,
) -> pd.DataFrame:
    """Compare les indices saisonniers mensuels entre deux sous-périodes historiques."""
    get_indicator_spec(indicator_key)
    if clean_df.empty or "_date" not in clean_df.columns:
        return pd.DataFrame()

    years = clean_df["_date"].dt.year.dropna().unique()
    if len(years) < 2:
        return pd.DataFrame()

    if split_year is None:
        split_year = int(np.median(years))

    p1 = clean_df[clean_df["_date"].dt.year <= split_year]
    p2 = clean_df[clean_df["_date"].dt.year > split_year]
    if p1.empty or p2.empty:
        return pd.DataFrame()

    lbl1 = f"{int(p1['_date'].dt.year.min())}–{int(p1['_date'].dt.year.max())}"
    lbl2 = f"{int(p2['_date'].dt.year.min())}–{int(p2['_date'].dt.year.max())}"

    prof1 = _compute_monthly_profile_from_frame(p1, indicator_key)
    prof2 = _compute_monthly_profile_from_frame(p2, indicator_key)
    if prof1.empty or prof2.empty:
        return pd.DataFrame()

    prof1["Période"] = lbl1
    prof2["Période"] = lbl2
    return pd.concat([prof1, prof2], ignore_index=True)


def compare_seasonality_across_modes(
    df: pd.DataFrame,
    segments: list[str] | None = None,
    reliability_mode: str = "all_observations",
    year_range: tuple[int, int] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Compare les profils saisonniers normalisés (Indice Base 100) entre modes de transport
    (Tramway, Busway, Bus, Taxi, TNR, Trafic routier postes permanents / Autoroute A3–A31).

    Retourne (long_profile_df, mode_summary_df) avec la part officielle directe de chaque mode.
    """
    mode_map = [
        ("Tramway_Casa", "monthly_passengers", "Tramway Casablanca"),
        ("Busway_Casa", "monthly_passengers", "Busway Casablanca"),
        ("Bus_Casa", "monthly_passengers", "Bus Casablanca"),
        ("Taxi_Casa", "monthly_passengers", "Taxis Casablanca"),
        ("TNR_Casa_Settat", "monthly_passengers", "TNR Casa–Settat"),
        ("Autoroute_A3_A31", "daily_flow", "Autoroute A3–A31 (TMJA)"),
        ("Trafic_Routier_Postes_Permanents", "daily_flow", "Postes permanents routiers"),
    ]
    if segments:
        mode_map = [m for m in mode_map if m[0] in segments]

    long_frames = []
    summary_rows = []
    for seg, ind_key, label in mode_map:
        clean = extract_clean_indicator_frame(
            df,
            indicator_key=ind_key,
            reliability_mode=reliability_mode,
            exclude_national=True,
            exclude_composite=True,
            segments=[seg],
            year_range=year_range,
        )
        if clean.empty:
            continue
        prof_res = compute_seasonality_profile(clean, ind_key)
        if not prof_res["success"]:
            continue
        prof = prof_res["monthly_profile"].copy()
        prof["Mode"] = label
        prof["Segment"] = seg
        prof["Part officielle directe (%)"] = prof_res["seasonality_audit"]["official_direct_pct"]
        long_frames.append(prof)

        summary_rows.append(
            {
                "Mode": label,
                "Segment": seg,
                "Indicateur": get_indicator_spec(ind_key).label_fr,
                "Mois de pointe": prof_res["peak_month"],
                "Mois creux": prof_res["trough_month"],
                "Amplitude (pts Base 100)": prof_res["seasonal_amplitude_pts"],
                "Part officielle directe (%)": prof_res["seasonality_audit"]["official_direct_pct"],
                "Nature saisonnalité": (
                    "Mesurée directement"
                    if prof_res["seasonality_audit"]["official_direct_pct"] >= 80.0
                    else (
                        "Mixte (partiellement reconstruite)"
                        if prof_res["seasonality_audit"]["official_direct_pct"] > 0.0
                        else "Reconstruite / estimée"
                    )
                ),
            }
        )

    long_df = pd.concat(long_frames, ignore_index=True) if long_frames else pd.DataFrame()
    summary_df = pd.DataFrame(summary_rows)
    return long_df, summary_df
