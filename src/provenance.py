"""
Système centralisé de qualification de la provenance cellulaire et de mise en service des réseaux
— Mobility Insights Casablanca–Settat.

Distingue explicitement les 9 niveaux de preuve au niveau cellule :
  1. Donnée officielle avec document primaire vérifié
  2. Donnée déclarée officielle sans document primaire disponible
  3. Donnée calculée à partir de valeurs réelles
  4. Donnée issue d'un bilan annuel désagrégé
  5. Donnée interpolée
  6. Donnée modélisée
  7. Zéro structurel avant ouverture
  8. Donnée indisponible
  9. Donnée non applicable

Garantit également :
  - Qu'une cellule listée dans `KPI_Estimes` n'hérite jamais du caractère officiel de sa ligne ;
  - Que les 49 zéros structurels pré-ouverture (Tramway janv.–nov. 2012, Busway janv. 2021–févr. 2024)
    sont exclus des mesures d'activité/disponibilité réelle du service tout en conservant les vrais zéros
    observés après ouverture (ex. mois sans décès routier à Nouaceur en 2016) ;
  - Que le compteur de réseaux opérationnels respecte les dates documentées de mise en service.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

# ── 9 catégories explicites de provenance cellulaire ─────────────────────────
PROVENANCE_LABELS_FR: dict[str, str] = {
    "OFFICIELLE_PRIMAIRE_VERIFIEE": "Donnée officielle avec document primaire vérifié",
    "OFFICIELLE_DECLAREE_SANS_DOCUMENT": "Donnée déclarée officielle sans document primaire disponible",
    "CALCULEE_SUR_REELLES": "Donnée calculée à partir de valeurs réelles",
    "BILAN_ANNUEL_DESAGREGE": "Donnée issue d'un bilan annuel désagrégé",
    "INTERPOLEE": "Donnée interpolée",
    "MODELISEE": "Donnée modélisée",
    "ZERO_STRUCTUREL_PRE_OUVERTURE": "Zéro structurel avant ouverture",
    "INDISPONIBLE": "Donnée indisponible",
    "NON_APPLICABLE": "Donnée non applicable",
}

# ── Dates documentées de mise en service commerciale ─────────────────────────
# Sources vérifiées : Casa Transports (T1 12 déc. 2012, BW1/BW2 1er mars 2024, T3/T4 23 sept. 2024),
# ADM (A3 2001, A31 27 nov. 2025).
SERVICE_OPENING_DATES: dict[str, pd.Timestamp] = {
    "Tramway_Casa": pd.Timestamp("2012-12-01"),
    "Busway_Casa": pd.Timestamp("2024-03-01"),
    "TCSP_Casa_Combine": pd.Timestamp("2024-03-01"),
    "Autoroute_A3_A31": pd.Timestamp("2001-01-01"),
}

SERVICE_MILESTONES_FR: dict[str, str] = {
    "Tramway_Casa": "T1 : 12 déc. 2012 · T2 : 24 janv. 2019 · T3 & T4 : 23 sept. 2024",
    "Busway_Casa": "BW1 & BW2 : 1er mars 2024",
    "TCSP_Casa_Combine": "Combinaison Tramway + Busway (à partir de mars 2024 ; consolidé 2025 dans le CSV)",
    "Autoroute_A3_A31": "A3 Casa–Settat : 2001 · A31 Tit Mellil–Berrechid : 27 nov. 2025",
}

# ── Cellules primaires vérifiées sur documents officiels publics (HCP RGPH 2024) ──
# 9 préfectures/provinces de Casablanca–Settat × {Population_Totale, Nombre_Menages} au 1er sept. 2024
# Total région vérifié sur hcp.ma : 7 688 967 habitants et 2 021 032 ménages.
PRIMARY_VERIFIED_RGPH2024_ZONES: frozenset[str] = frozenset(
    {
        "Préfecture de Casablanca",
        "Préfecture de Mohammadia",
        "Province d'El Jadida",
        "Province de Benslimane",
        "Province de Berrechid",
        "Province de Médiouna",
        "Province de Nouaceur",
        "Province de Settat",
        "Province de Sidi Bennour",
    }
)
PRIMARY_VERIFIED_RGPH2024_COLS: frozenset[str] = frozenset({"Population_Totale", "Nombre_Menages"})

# Colonnes opérationnelles permettant de confirmer l'activité réelle d'un réseau de transport
_OPERATIONAL_ACTIVITY_COLS: tuple[str, ...] = (
    "Voyageurs_Mois",
    "Usagers_ou_Vehicules_Jour_Estime",
    "Taux_Saturation_Pct",
    "Nombre_Vehicules_Flotte",
    "Nombre_Taxis",
)

# Colonnes macro diffusées sur des segments non natifs (ne jamais hériter du statut officiel de la ligne)
_BROADCAST_MACRO_COLS: frozenset[str] = frozenset(
    {
        "IPC_Transport_Base2017",
        "IPC_Carburants_Base2017",
        "PIB_Regional_MDH",
        "Taux_Chomage_Pct",
        "Taux_Activite_Pct",
        "Population_Totale",
        "Population_Urbaine",
        "Taux_Urbanisation_Pct",
        "Nombre_Menages",
    }
)


def _parse_flag_tokens(cell_value: Any) -> set[str]:
    if pd.isna(cell_value):
        return set()
    tokens = [tok.strip() for tok in str(cell_value).split(";") if tok.strip()]
    return {tok.split("(")[0].strip() for tok in tokens if tok.split("(")[0].strip()}


def _as_datetime_series(df: pd.DataFrame) -> pd.Series:
    if "Date" in df.columns:
        return pd.to_datetime(df["Date"], errors="coerce")
    if "_date" in df.columns:
        return pd.to_datetime(df["_date"], errors="coerce")
    if {"Annee", "Mois"}.issubset(df.columns):
        return pd.to_datetime(
            dict(
                year=pd.to_numeric(df["Annee"], errors="coerce"),
                month=pd.to_numeric(df["Mois"], errors="coerce"),
                day=1,
            ),
            errors="coerce",
        )
    return pd.Series(pd.NaT, index=df.index)


def is_pre_service_structural_zero_mask(df: pd.DataFrame) -> pd.Series:
    """
    Identifie précisément les lignes correspondant à un zéro structurel avant mise en service
    d'une infrastructure datée (ex. Tramway janv.–nov. 2012 : 11 mois ; Busway janv. 2021–févr. 2024 : 38 mois).
    Ne marque JAMAIS un vrai zéro observé après ouverture (ex. mois sans décès routier).
    """
    if df is None or df.empty or "Segment" not in df.columns:
        return pd.Series(False, index=df.index if df is not None else [], dtype=bool)

    dates = _as_datetime_series(df)
    segs = df["Segment"].fillna("").astype(str).str.strip()
    mask = pd.Series(False, index=df.index, dtype=bool)

    voy = pd.to_numeric(df["Voyageurs_Mois"], errors="coerce") if "Voyageurs_Mois" in df.columns else pd.Series(float("nan"), index=df.index)
    flux = (
        pd.to_numeric(df["Usagers_ou_Vehicules_Jour_Estime"], errors="coerce")
        if "Usagers_ou_Vehicules_Jour_Estime" in df.columns
        else pd.Series(float("nan"), index=df.index)
    )
    zero_activity = (voy.fillna(0.0) <= 0.0) & (flux.fillna(0.0) <= 0.0) & (voy.notna() | flux.notna())

    for seg_name, open_dt in SERVICE_OPENING_DATES.items():
        seg_mask = (segs == seg_name) & dates.notna() & (dates < open_dt) & zero_activity
        mask = mask | seg_mask

    return mask


def is_segment_operational_in_frame(df_seg: pd.DataFrame, segment: str) -> bool:
    """
    Vérifie si un segment de transport est réellement en service commercial sur la sélection fournie :
      1. Si une date documentée d'ouverture existe (`SERVICE_OPENING_DATES`), au moins une observation
         doit être postérieure ou égale à cette date ;
      2. Au moins un indicateur opérationnel pertinent doit être strictement positif (> 0)
         après cette date (les zéros structurels pré-ouverture ne comptent pas comme service actif).
    """
    if df_seg is None or df_seg.empty:
        return False

    work = df_seg.copy()
    open_dt = SERVICE_OPENING_DATES.get(str(segment).strip())
    if open_dt is not None:
        dates = _as_datetime_series(work)
        work = work[dates.notna() & (dates >= open_dt)]
        if work.empty:
            return False

    for col in _OPERATIONAL_ACTIVITY_COLS:
        if col in work.columns:
            vals = pd.to_numeric(work[col], errors="coerce")
            if (vals > 0).any():
                return True
    return False


def count_operational_networks(
    df: pd.DataFrame,
    transport_segments: set[str] | frozenset[str] | None = None,
    exclude_benchmarks: bool = True,
    exclude_composite: bool = True,
) -> dict[str, Any]:
    """
    Dénombre les réseaux réellement opérationnels sur la sélection filtrée (en excluant
    les réseaux uniquement présents par des zéros structurels pré-ouverture, ex. Busway en 2021).
    """
    from ui.data_context import NATIONAL_BENCHMARK_SEGMENTS, TRANSPORT_SEGMENTS

    allowed_segs = set(transport_segments if transport_segments is not None else TRANSPORT_SEGMENTS)
    if exclude_composite:
        allowed_segs.discard("TCSP_Casa_Combine")
    if exclude_benchmarks:
        allowed_segs -= set(NATIONAL_BENCHMARK_SEGMENTS)

    if df is None or df.empty or "Segment" not in df.columns:
        return {
            "n_operational": 0,
            "operational_segments": [],
            "pre_service_segments": [],
            "inactive_or_unmeasured_segments": [],
            "n_present_segments": 0,
        }

    sub = df[df["Segment"].isin(allowed_segs)].copy()
    if exclude_benchmarks and "Est_Benchmark_National" in sub.columns:
        sub = sub[~sub["Est_Benchmark_National"]]

    if sub.empty:
        return {
            "n_operational": 0,
            "operational_segments": [],
            "pre_service_segments": [],
            "inactive_or_unmeasured_segments": [],
            "n_present_segments": 0,
        }

    pre_mask = is_pre_service_structural_zero_mask(sub)
    operational: list[str] = []
    pre_only: list[str] = []
    inactive: list[str] = []

    for seg in sorted(sub["Segment"].dropna().astype(str).unique()):
        seg_df = sub[sub["Segment"] == seg]
        if is_segment_operational_in_frame(seg_df, seg):
            operational.append(seg)
        elif pre_mask.loc[seg_df.index].all():
            pre_only.append(seg)
        else:
            open_dt = SERVICE_OPENING_DATES.get(seg)
            dates = _as_datetime_series(seg_df)
            if open_dt is not None and dates.notna().all() and (dates < open_dt).all():
                pre_only.append(seg)
            else:
                inactive.append(seg)

    return {
        "n_operational": len(operational),
        "operational_segments": operational,
        "pre_service_segments": pre_only,
        "inactive_or_unmeasured_segments": inactive,
        "n_present_segments": len(operational) + len(pre_only) + len(inactive),
    }


def classify_cell_provenance_detailed(
    df: pd.DataFrame,
    column: str,
    native_segments: tuple[str, ...] | set[str] | frozenset[str] | None = None,
) -> pd.Series:
    """
    Qualification centralisée au niveau cellule selon la taxonomie à 9 catégories explicites.
    Garantit qu'une cellule listée dans `KPI_Estimes` n'hérite jamais d'un statut officiel,
    et distingue les zéros structurels pré-ouverture, les données indisponibles et les données
    non applicables.
    """
    if df is None or df.empty:
        return pd.Series(dtype=str)

    if column not in df.columns:
        return pd.Series("INDISPONIBLE", index=df.index, dtype=str)

    if native_segments is None:
        try:
            from src.indicator_registry import get_indicator_spec

            native_set = set(get_indicator_spec(column).native_segments)
        except KeyError:
            native_set = set()
    else:
        native_set = set(native_segments)

    segs = df["Segment"].fillna("").astype(str).str.strip() if "Segment" in df.columns else pd.Series("", index=df.index)
    zones = df["Zone"].fillna("").astype(str).str.strip() if "Zone" in df.columns else pd.Series("", index=df.index)
    row_status = (
        df["Statut_Donnee"].fillna("").astype(str).str.strip()
        if "Statut_Donnee" in df.columns
        else pd.Series("", index=df.index)
    )
    dates = _as_datetime_series(df)
    vals = df[column]
    is_null = vals.isna()

    result = pd.Series("INDISPONIBLE", index=df.index, dtype=str)

    # 1. Statut de base par ligne sur les cellules renseignées
    status_map = {
        "Reelle_Officielle": "OFFICIELLE_DECLAREE_SANS_DOCUMENT",
        "Calculee_Donnees_Reelles": "CALCULEE_SUR_REELLES",
        "Mixte_Reelle_Estimee": "BILAN_ANNUEL_DESAGREGE",
        "Interpolee": "INTERPOLEE",
        "Estimee_Modele": "MODELISEE",
    }
    mapped = row_status.map(status_map).fillna("MODELISEE")
    result = result.where(is_null, mapped)

    # 2. Cellules nulles : distinguer Non applicable (hors segment natif) vs Indisponible (sur segment natif)
    if native_set:
        non_native = ~segs.isin(native_set)
        result = result.where(~(is_null & non_native), "NON_APPLICABLE")
        # Valeurs diffusées (broadcast) sur segment non natif
        if column in _BROADCAST_MACRO_COLS:
            bcast_non_null = (~is_null) & non_native
            if column in ("Population_Totale", "Population_Urbaine", "Taux_Urbanisation_Pct", "Nombre_Menages"):
                result = result.where(~bcast_non_null, "INTERPOLEE")
            elif column in ("PIB_Regional_MDH", "Taux_Chomage_Pct", "Taux_Activite_Pct"):
                result = result.where(~bcast_non_null, "BILAN_ANNUEL_DESAGREGE")

    # 3. Zéros structurels pré-ouverture (avant mise en service documentée)
    pre_mask = is_pre_service_structural_zero_mask(df)
    if pre_mask.any():
        result = result.where(~(pre_mask & (~is_null)), "ZERO_STRUCTUREL_PRE_OUVERTURE")

    # 4. Vérification stricte de `KPI_Calcules` (une cellule calculée sur ligne officielle est CALCULEE_SUR_REELLES)
    if "KPI_Calcules" in df.columns:
        is_calc = df["KPI_Calcules"].map(lambda v: column in _parse_flag_tokens(v)).astype(bool)
        is_direct = result == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"
        result = result.where(~(is_direct & is_calc & (~is_null)), "CALCULEE_SUR_REELLES")

    # 5. Vérification stricte de `KPI_Estimes` (jamais d'héritage officiel sur cellule estimée !)
    if "KPI_Estimes" in df.columns:
        is_est = df["KPI_Estimes"].map(lambda v: column in _parse_flag_tokens(v)).astype(bool)
        is_off_or_calc = result.isin(["OFFICIELLE_DECLAREE_SANS_DOCUMENT", "OFFICIELLE_PRIMAIRE_VERIFIEE", "CALCULEE_SUR_REELLES"])
        result = result.where(~(is_off_or_calc & is_est & (~is_null)), "MODELISEE")

    # 6. Sous-ensemble primaire vérifié sur documents officiels HCP (RGPH 2024 : 9 provinces × 2 indicateurs = 18 cellules)
    if column in PRIMARY_VERIFIED_RGPH2024_COLS:
        rgph24_verified = (
            (~is_null)
            & (segs == "Contexte_Demographique")
            & (row_status == "Reelle_Officielle")
            & (dates == pd.Timestamp("2024-09-01"))
            & zones.isin(PRIMARY_VERIFIED_RGPH2024_ZONES)
            & (result == "OFFICIELLE_DECLAREE_SANS_DOCUMENT")
        )
        result = result.where(~rgph24_verified, "OFFICIELLE_PRIMAIRE_VERIFIEE")

    return result


def compute_provenance_breakdown(
    df: pd.DataFrame,
    column: str | None = None,
) -> dict[str, Any]:
    """
    Calcule la ventilation transparente des observations (au niveau ligne si `column=None`,
    ou au niveau cellule si `column` est fourni), en séparant explicitement les 49 zéros
    structurels pré-ouverture des mesures actives du service.
    """
    if df is None or df.empty:
        return {
            "total_rows": 0,
            "active_rows": 0,
            "direct_verified_n": 0,
            "direct_declared_n": 0,
            "calculated_n": 0,
            "mixed_n": 0,
            "interpolated_n": 0,
            "modeled_n": 0,
            "structural_zero_n": 0,
            "unavailable_n": 0,
            "not_applicable_n": 0,
            "direct_verified_pct": 0.0,
            "direct_declared_pct": 0.0,
            "calculated_pct": 0.0,
            "mixed_pct": 0.0,
            "interpolated_pct": 0.0,
            "modeled_pct": 0.0,
            "structural_zero_pct": 0.0,
            "active_direct_or_calc_pct": 0.0,
            "reconstructed_or_estimated_pct": 0.0,
        }

    if column is not None:
        cats = classify_cell_provenance_detailed(df, column)
    else:
        row_status = (
            df["Statut_Donnee"].fillna("").astype(str).str.strip()
            if "Statut_Donnee" in df.columns
            else pd.Series("", index=df.index)
        )
        segs = df["Segment"].fillna("").astype(str).str.strip() if "Segment" in df.columns else pd.Series("", index=df.index)
        zones = df["Zone"].fillna("").astype(str).str.strip() if "Zone" in df.columns else pd.Series("", index=df.index)
        dates = _as_datetime_series(df)
        pre_mask = is_pre_service_structural_zero_mask(df)

        status_map = {
            "Reelle_Officielle": "OFFICIELLE_DECLAREE_SANS_DOCUMENT",
            "Calculee_Donnees_Reelles": "CALCULEE_SUR_REELLES",
            "Mixte_Reelle_Estimee": "BILAN_ANNUEL_DESAGREGE",
            "Interpolee": "INTERPOLEE",
            "Estimee_Modele": "MODELISEE",
        }
        cats = row_status.map(status_map).fillna("MODELISEE")
        cats = cats.where(~pre_mask, "ZERO_STRUCTUREL_PRE_OUVERTURE")
        rgph24_rows = (
            (segs == "Contexte_Demographique")
            & (row_status == "Reelle_Officielle")
            & (dates == pd.Timestamp("2024-09-01"))
            & zones.isin(PRIMARY_VERIFIED_RGPH2024_ZONES)
        )
        cats = cats.where(~rgph24_rows, "OFFICIELLE_PRIMAIRE_VERIFIEE")

    counts = cats.value_counts().to_dict()
    total_n = int(len(df))
    c_ver = int(counts.get("OFFICIELLE_PRIMAIRE_VERIFIEE", 0))
    c_dec = int(counts.get("OFFICIELLE_DECLAREE_SANS_DOCUMENT", 0))
    c_cal = int(counts.get("CALCULEE_SUR_REELLES", 0))
    c_mix = int(counts.get("BILAN_ANNUEL_DESAGREGE", 0))
    c_int = int(counts.get("INTERPOLEE", 0))
    c_mod = int(counts.get("MODELISEE", 0))
    c_zpr = int(counts.get("ZERO_STRUCTUREL_PRE_OUVERTURE", 0))
    c_ind = int(counts.get("INDISPONIBLE", 0))
    c_na = int(counts.get("NON_APPLICABLE", 0))

    denom_all = max(1, total_n)
    # Effectif exploitable hors zéros structurels pré-ouverture, indisponibles et N/A
    active_n = c_ver + c_dec + c_cal + c_mix + c_int + c_mod
    denom_active = max(1, active_n)

    return {
        "total_rows": total_n,
        "active_rows": active_n,
        "direct_verified_n": c_ver,
        "direct_declared_n": c_dec,
        "calculated_n": c_cal,
        "mixed_n": c_mix,
        "interpolated_n": c_int,
        "modeled_n": c_mod,
        "structural_zero_n": c_zpr,
        "unavailable_n": c_ind,
        "not_applicable_n": c_na,
        "direct_verified_pct": round(c_ver / denom_all * 100.0, 2),
        "direct_declared_pct": round(c_dec / denom_all * 100.0, 2),
        "calculated_pct": round(c_cal / denom_all * 100.0, 2),
        "mixed_pct": round(c_mix / denom_all * 100.0, 2),
        "interpolated_pct": round(c_int / denom_all * 100.0, 2),
        "modeled_pct": round(c_mod / denom_all * 100.0, 2),
        "structural_zero_pct": round(c_zpr / denom_all * 100.0, 2),
        "active_direct_or_calc_pct": round((c_ver + c_dec + c_cal) / denom_active * 100.0, 2) if active_n > 0 else 0.0,
        "reconstructed_or_estimated_pct": round((c_mix + c_int + c_mod) / denom_active * 100.0, 2) if active_n > 0 else 0.0,
    }
