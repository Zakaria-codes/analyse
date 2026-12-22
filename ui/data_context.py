"""
Contexte de données partagé et mis en cache — Mobility Insights Casablanca–Settat.

Préserve intégralement la logique de chargement, les nomenclatures et le fichier CSV
`mobilite_casa_settat_final.csv` sans aucune modification des valeurs sources.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from src.derived_layer import DERIVED_HELPER_COLS, apply_derived_analytical_layer

def _resolve_csv_artifact(base_csv: Path) -> Path:
    """Résout un artefact tabulaire en préférant `.csv` puis `.csv.gz` (compatible `pd.read_csv`)."""
    if base_csv.exists():
        return base_csv
    gz_path = base_csv.with_suffix(".csv.gz")
    if gz_path.exists():
        return gz_path
    return base_csv


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_FILE = BASE_DIR / "mobilite_casa_settat_final.csv"
SOURCE_REGISTER_FILE = BASE_DIR / "SOURCE_REGISTER.csv"
SOURCE_EVIDENCE_REGISTER_FILE = BASE_DIR / "SOURCE_EVIDENCE_REGISTER.csv"
RECONSTRUCTION_DIR = BASE_DIR / "data" / "reconstruction"
RECONSTRUCTION_METADATA_FILE = _resolve_csv_artifact(RECONSTRUCTION_DIR / "reconstruction_metadata.csv")
RECONSTRUCTION_VALIDATION_FILE = RECONSTRUCTION_DIR / "reconstruction_validation_results.csv"
RECONSTRUCTION_CHANGELOG_FILE = _resolve_csv_artifact(RECONSTRUCTION_DIR / "reconstruction_change_log.csv")
DERIVED_DIR = BASE_DIR / "data" / "derived"
DERIVED_DATASET_FILE = _resolve_csv_artifact(DERIVED_DIR / "mobilite_casa_settat_analytique.csv")
DERIVED_CHANGELOG_FILE = DERIVED_DIR / "derived_change_log.csv"
DERIVED_PROVENANCE_FILE = DERIVED_DIR / "derived_provenance.csv"
DERIVED_MANIFEST_FILE = DERIVED_DIR / "derived_manifest.json"
PRIMARY_SOURCES_HCP_DIR = BASE_DIR / "data" / "primary_sources" / "hcp"
RGPH2024_REFERENCE_FILE = PRIMARY_SOURCES_HCP_DIR / "rgph_2024_reference.csv"
RGPH2024_MANIFEST_FILE = PRIMARY_SOURCES_HCP_DIR / "rgph_2024_manifest.json"

MODE_NAMES = {
    "Tramway_Casa": "Tramway de Casablanca",
    "Busway_Casa": "Busway de Casablanca",
    "TCSP_Casa_Combine": "TCSP Combiné (Tramway + Busway)",
    "Bus_Casa": "Bus Urbain (M'dina Bus / Casabus)",
    "Taxi_Casa": "Taxis de Casablanca",
    "TNR_Casa_Settat": "Train TNR Casa–Settat",
    "Train_Regional_ONCF": "Train Régional ONCF (Gares)",
    "Autoroute_A3_A31": "Autoroutes A3–A31",
    "Trafic_Routier_Postes_Permanents": "Trafic Routier Régional (Postes)",
    "Train_National_ONCF": "Train National ONCF (Benchmark)",
    "Autoroutes_National_ADM": "Autoroutes Nationales ADM (Benchmark)",
    "Parc_Automobile": "Parc Automobile & Immatriculations",
    "Reseau_Routier_Terrestre": "Réseau Routier Classé",
    "Securite_Routiere": "Sécurité Routière",
    "Contexte_Demographique": "Contexte Démographique (RGPH)",
    "Contexte_Economique_IPC": "Contexte Économique & IPC",
}

SEGMENT_FAMILIES = {
    "Tramway_Casa": "Mobilité & Réseaux Régionaux",
    "Busway_Casa": "Mobilité & Réseaux Régionaux",
    "TCSP_Casa_Combine": "Mobilité & Réseaux Régionaux",
    "Bus_Casa": "Mobilité & Réseaux Régionaux",
    "Taxi_Casa": "Mobilité & Réseaux Régionaux",
    "TNR_Casa_Settat": "Mobilité & Réseaux Régionaux",
    "Train_Regional_ONCF": "Mobilité & Réseaux Régionaux",
    "Autoroute_A3_A31": "Mobilité & Réseaux Régionaux",
    "Trafic_Routier_Postes_Permanents": "Mobilité & Réseaux Régionaux",
    "Train_National_ONCF": "Benchmarks Nationaux (Maroc)",
    "Autoroutes_National_ADM": "Benchmarks Nationaux (Maroc)",
    "Parc_Automobile": "Parc Auto, Routes & Sécurité",
    "Reseau_Routier_Terrestre": "Parc Auto, Routes & Sécurité",
    "Securite_Routiere": "Parc Auto, Routes & Sécurité",
    "Contexte_Demographique": "Contexte Démo & Économique",
    "Contexte_Economique_IPC": "Contexte Démo & Économique",
}

FAMILIES_ORDER = [
    "Mobilité & Réseaux Régionaux",
    "Benchmarks Nationaux (Maroc)",
    "Parc Auto, Routes & Sécurité",
    "Contexte Démo & Économique",
]

TRANSPORT_SEGMENTS = {
    "Tramway_Casa",
    "Busway_Casa",
    "TCSP_Casa_Combine",
    "Bus_Casa",
    "Taxi_Casa",
    "TNR_Casa_Settat",
    "Train_Regional_ONCF",
    "Autoroute_A3_A31",
    "Trafic_Routier_Postes_Permanents",
    "Train_National_ONCF",
    "Autoroutes_National_ADM",
}

NATIONAL_BENCHMARK_SEGMENTS = {"Train_National_ONCF", "Autoroutes_National_ADM"}

NATIONAL_ZONES = {
    "Maroc (National)",
    "Morocco (National)",
    "Maroc (Réseau Routier National)",
}

MODE_TRANSPORT_LABELS = {
    "tramway": "Tramway",
    "busway": "Busway (BHNS)",
    "multimodal_tcsp": "TCSP Multimodal",
    "bus": "Autobus Urbain",
    "taxi": "Taxis (Petits & Grands)",
    "rail": "Ferroviaire (ONCF)",
    "highway": "Autoroutes",
    "road_traffic": "Comptages Routiers",
    "road_vehicles": "Parc Automobile",
    "road_infrastructure": "Infrastructure Routière",
    "road_safety": "Sécurité Routière",
    "demographics": "Démographie (RGPH)",
    "transport_economy": "Économie & IPC Transport",
}

STATUS_LABELS = {
    "Reelle_Officielle": "Déclarée officielle (sans document primaire)",
    "Calculee_Donnees_Reelles": "Calculée sur valeurs réelles",
    "Mixte_Reelle_Estimee": "Mixte (bilan annuel désagrégé)",
    "Interpolee": "Interpolée (intercensitaire / série)",
    "Estimee_Modele": "Modélisée (estimation calibrée)",
}

# Libellés unifiés pour les filtres de fiabilité & graphiques, dérivés du moteur centralisé `src/provenance.py`
PROVENANCE_FILTER_LABELS = {
    "OFFICIELLE_PRIMAIRE_VERIFIEE": "Officielle vérifiée (document primaire HCP)",
    "OFFICIELLE_DECLAREE_SANS_DOCUMENT": "Déclarée officielle (sans document primaire)",
    "CALCULEE_SUR_REELLES": "Calculée sur valeurs réelles",
    "BILAN_ANNUEL_DESAGREGE": "Mixte (bilan annuel désagrégé)",
    "INTERPOLEE": "Interpolée (intercensitaire / série)",
    "MODELISEE": "Modélisée (estimation calibrée)",
    "ZERO_STRUCTUREL_PRE_OUVERTURE": "Zéro structurel pré-ouverture (hors service)",
}

OBS_TYPE_LABELS = {
    "Observation_Reelle": "Observation réelle directe",
    "Serie_Mensuelle_Reconstruite": "Série mensuelle reconstruite",
    "Contexte_Demographique": "Contexte démographique",
    "Contexte_Economique": "Contexte économique",
}

INTERNAL_HELPER_COLS = {
    "Mode",
    "Famille",
    "Mode_Transport_Label",
    "Statut_Label",
    "Type_Observation_Label",
    "Est_Benchmark_National",
    "Trimestre_Raw",
    "Methode_Effective_Cellule",
} | set(DERIVED_HELPER_COLS)

REQUIRED_COLUMNS = (
    "Date",
    "Annee",
    "Segment",
    "Zone",
    "Statut_Donnee",
    "Voyageurs_Mois",
    "Usagers_ou_Vehicules_Jour_Estime",
)

NUMERIC_COLUMNS = [
    "Annee",
    "Mois",
    "Reseau_Km_Reel",
    "Usagers_ou_Vehicules_Jour_Estime",
    "Indice_Frequentation_Base100",
    "Temps_Trajet_Moyen_Min",
    "Taux_Saturation_Pct",
    "Tarif_Moyen_MAD",
    "Voyageurs_Mois",
    "Variation_Mensuelle_Pct",
    "Variation_Annuelle_Pct",
    "Nombre_Lignes",
    "Nombre_Stations",
    "Nombre_Vehicules_Flotte",
    "Routes_Revetues_Km",
    "Frequence_Passage_Heure",
    "Recettes_Transport_MDH",
    "IPC_Transport_Base2017",
    "IPC_Carburants_Base2017",
    "PIB_Regional_MDH",
    "Taux_Chomage_Pct",
    "Taux_Activite_Pct",
    "Population_Totale",
    "Population_Urbaine",
    "Taux_Urbanisation_Pct",
    "Nombre_Menages",
    "Parc_Automobile_Total",
    "Immatriculations_Nouvelles",
    "Nombre_Taxis",
    "Nombre_Accidents",
    "Nombre_Deces",
    "Nombre_Blesses_Graves",
    "Nombre_Blesses_Legers",
]

OFFICIAL_SOURCES_RECORDS = [
    ("HCP RGPH / Archives Demographiques", "Contexte_Demographique", "1960-01 -> 2024-12", 2568),
    ("NARSA / METL / DRET / Archives Historiques", "Parc_Automobile", "1965-01 -> 2023-12", 2052),
    ("MTL / NARSA Bilans Provinciaux", "Securite_Routiere", "2016-01 -> 2020-12", 384),
    ("Casa Transports / RATP Dev Casablanca", "Busway_Casa; TCSP_Casa_Combine; Tramway_Casa", "2012-01 -> 2025-12", 252),
    ("MEE / HCP Annuaires Statistiques", "Reseau_Routier_Terrestre", "2017-01 -> 2024-12", 240),
    ("HCP Base de Donnees Statistiques (IPC Base 2017)", "Contexte_Economique_IPC", "2017-01 -> 2026-08", 232),
    ("M'dina Bus / Cour des Comptes (dataset_2_enriched.csv)", "Bus_Casa", "2006-01 -> 2018-12", 132),
    ("Wilaya / Ministere de l'Interieur / HCP", "Taxi_Casa", "2003-01 -> 2014-12", 120),
    ("MEE/DGR Recensement Circulation Routiere & ADM", "Autoroute_A3_A31", "2017-01 -> 2025-12", 108),
    ("ADM Rapports Financiers", "Autoroutes_National_ADM", "2019-01 -> 2025-12", 84),
    ("ONCF / AMMC Rapports annuels", "Train_National_ONCF", "2019-01 -> 2025-12", 84),
    ("ONCF / AMMC Rapports annuels (modele corridor TNR)", "TNR_Casa_Settat", "2019-01 -> 2025-12", 84),
    ("Gendarmerie Royale / HCP", "Securite_Routiere", "2007-01 -> 2013-12", 84),
    ("MEE/DGR Postes Permanents de Comptage", "Trafic_Routier_Postes_Permanents", "2018-01 -> 2024-12", 84),
    ("RATC / ECI Al Baida / HCP", "Bus_Casa", "1997-01 -> 2003-12", 84),
    ("Casabus Alsa / ECI Al Baida / HCP", "Bus_Casa", "2019-01 -> 2022-12", 48),
    ("M'dina Bus / ECI Al Baida / HCP", "Bus_Casa", "2004-01 -> 2009-12", 48),
    ("ONCF / HCP Annuaire Statistique Regional 2023", "Train_Regional_ONCF", "2023-01 -> 2023-12", 36),
]

CANONICAL_OPTIONAL_COLUMNS = (
    "Mois",
    "Trimestre",
    "Mode_Transport",
    "Indice_Frequentation_Base100",
    "Temps_Trajet_Moyen_Min",
    "Taux_Saturation_Pct",
    "Tarif_Moyen_MAD",
    "Variation_Mensuelle_Pct",
    "Variation_Annuelle_Pct",
    "Reseau_Km_Reel",
    "Nombre_Lignes",
    "Nombre_Stations",
    "Nombre_Vehicules_Flotte",
    "Source_Reference",
    "Methode_Estimation",
    "Type_Observation",
    "Evenement_Reel_Verifie",
)


def _file_content_fingerprint(path: Path) -> str:
    """Calcule une empreinte rapide (taille + mtime_ns + SHA-256) pour invalider le cache dès modification (MI-058)."""
    if not path.exists():
        return "missing"
    stat = path.stat()
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return f"{stat.st_size}:{stat.st_mtime_ns}:{h.hexdigest()[:16]}"


def validate_mobility_dataframe(data: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Valide le contrat de schéma, la canonicalisation mensuelle YYYY-MM, la cohérence calendaire
    (Date vs Annee/Mois/Trimestre), l'unicité des clés composites (Date, Segment, Zone),
    la validité des identifiants et les coercitions/infinités numériques (AUD-047, AUD-048, AUD-049).
    """
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in data.columns]
    if missing_cols:
        raise ValueError(
            f"Schéma CSV invalide : colonne(s) obligatoire(s) absente(s) : {', '.join(missing_cols)}."
        )

    missing_optional = [c for c in CANONICAL_OPTIONAL_COLUMNS if c not in data.columns]

    report: dict[str, Any] = {
        "raw_rows": int(len(data)),
        "quarantined_invalid_date": 0,
        "quarantined_null_key": 0,
        "non_canonical_day_dates": 0,
        "calendar_part_mismatches": 0,
        "coerced_invalid_numeric_cells": 0,
        "coerced_by_column": {},
        "non_finite_numeric_cells": 0,
        "overflow_numeric_cells": 0,
        "duplicate_keys_detected": 0,
        "missing_optional_columns": missing_optional,
        "warnings": [],
    }

    if data.empty:
        report["warnings"].append("Le fichier CSV ne contient aucune ligne d'observation.")
        return data, report

    # Préserver la représentation brute du Trimestre (ex: T1–T4) pour export fidèle (MI-060)
    if "Trimestre" in data.columns:
        data["Trimestre_Raw"] = data["Trimestre"].copy()

    # AUD-047 : valider strictement YYYY-MM et normaliser toutes les dates valides au 1er du mois
    # AVANT la vérification d'unicité de clé (empêche 2025-01-31 à côté de 2025-01 de passer).
    raw_dates = data["Date"].astype(str).str.strip()
    strict_ym_mask = raw_dates.str.match(r"^\d{4}-(0[1-9]|1[0-2])$", na=False)
    parsed_ym = pd.to_datetime(raw_dates, format="%Y-%m", errors="coerce")
    if parsed_ym.isna().any():
        fallback = pd.to_datetime(raw_dates, format="mixed", errors="coerce")
        non_canon_mask = parsed_ym.isna() & fallback.notna()
        report["non_canonical_day_dates"] = int(non_canon_mask.sum())
        parsed_ym = parsed_ym.fillna(fallback)

    invalid_date_mask = parsed_ym.isna()
    report["quarantined_invalid_date"] = int(invalid_date_mask.sum())
    # Canonicaliser au 1er jour du mois (période mensuelle YYYY-MM-01)
    canonical_month = pd.Series(pd.NaT, index=data.index, dtype="datetime64[ns]")
    valid_dt_mask = parsed_ym.notna()
    if valid_dt_mask.any():
        canonical_month.loc[valid_dt_mask] = parsed_ym.loc[valid_dt_mask].dt.to_period("M").dt.to_timestamp()
    data["Date"] = canonical_month

    if report["non_canonical_day_dates"] > 0:
        report["warnings"].append(
            f"{report['non_canonical_day_dates']} date(s) hors format canonique YYYY-MM normalisée(s) au 1er du mois "
            "pour le contrôle d'unicité mensuelle (AUD-047)."
        )

    # Identifiants clés non nuls
    seg_raw = data["Segment"]
    zone_raw = data["Zone"]
    null_key_mask = (
        seg_raw.isna()
        | zone_raw.isna()
        | (seg_raw.astype(str).str.strip() == "")
        | (zone_raw.astype(str).str.strip() == "")
        | (seg_raw.astype(str).str.strip().str.lower() == "nan")
        | (zone_raw.astype(str).str.strip().str.lower() == "nan")
    )
    report["quarantined_null_key"] = int(null_key_mask.sum())

    bad_rows = invalid_date_mask | null_key_mask
    if bad_rows.any():
        report["warnings"].append(
            f"{int(bad_rows.sum())} ligne(s) malformée(s) écartée(s) en quarantaine "
            f"(dates invalides={report['quarantined_invalid_date']}, clés nulles={report['quarantined_null_key']})."
        )
        data = data.loc[~bad_rows].copy()

    if data.empty:
        report["warnings"].append("Aucune ligne valide ne subsiste après quarantaine des dates/clés.")
        return data, report

    data["Segment"] = data["Segment"].astype(str).str.strip()
    data["Zone"] = data["Zone"].astype(str).str.strip()

    # AUD-047 : réconcilier Annee, Mois et Trimestre fournis avec Date canonique (rejeter toute contradiction)
    expected_year = data["Date"].dt.year
    expected_month = data["Date"].dt.month
    expected_quarter = data["Date"].dt.quarter

    cal_errors: list[str] = []
    if "Annee" in data.columns:
        yr_num = pd.to_numeric(data["Annee"], errors="coerce")
        yr_mismatch = yr_num.notna() & (yr_num.round().astype("Int64") != expected_year)
        if yr_mismatch.any():
            n_m = int(yr_mismatch.sum())
            report["calendar_part_mismatches"] += n_m
            cal_errors.append(f"Annee contradictoire sur {n_m} ligne(s)")
    if "Mois" in data.columns:
        mo_num = pd.to_numeric(data["Mois"], errors="coerce")
        mo_mismatch = mo_num.notna() & (mo_num.round().astype("Int64") != expected_month)
        if mo_mismatch.any():
            n_m = int(mo_mismatch.sum())
            report["calendar_part_mismatches"] += n_m
            cal_errors.append(f"Mois contradictoire sur {n_m} ligne(s)")
    if "Trimestre" in data.columns:
        tr_num = pd.to_numeric(data["Trimestre"], errors="coerce")
        tr_txt = data["Trimestre"].astype(str).str.extract(r"([1-4])", expand=False)
        tr_parsed = tr_num.fillna(pd.to_numeric(tr_txt, errors="coerce"))
        tr_mismatch = tr_parsed.notna() & (tr_parsed.round().astype("Int64") != expected_quarter)
        if tr_mismatch.any():
            n_m = int(tr_mismatch.sum())
            report["calendar_part_mismatches"] += n_m
            cal_errors.append(f"Trimestre contradictoire sur {n_m} ligne(s)")

    if cal_errors:
        raise ValueError(
            "Incohérence calendaire détectée entre Date et les colonnes dérivées ("
            + " ; ".join(cal_errors)
            + ") : chargement bloqué (AUD-047)."
        )

    # Unicité stricte de la clé composite mensuelle (Date canonique, Segment, Zone) (MI-056, AUD-047)
    dup_mask = data.duplicated(subset=["Date", "Segment", "Zone"], keep=False)
    if dup_mask.any():
        n_dups = int(dup_mask.sum())
        report["duplicate_keys_detected"] = n_dups
        raise ValueError(
            f"Clés composites mensuelles (Date, Segment, Zone) dupliquées détectées ({n_dups} lignes en doublon) : "
            "chargement bloqué pour empêcher tout double comptage silencieux."
        )

    # AUD-048 : conversion numérique contrôlée avec comptage des chaînes non vides coercées en NaN,
    # détection d'infinités et débordements (> 1e15).
    for column in NUMERIC_COLUMNS:
        if column in data.columns:
            raw_series = data[column]
            if not pd.api.types.is_numeric_dtype(raw_series):
                raw_str = raw_series.astype(str).str.strip()
                non_empty_raw = raw_series.notna() & (raw_str != "") & (~raw_str.str.lower().isin({"nan", "none", "null", "na"}))
            else:
                non_empty_raw = raw_series.notna()
            num = pd.to_numeric(raw_series, errors="coerce")
            coerced_mask = non_empty_raw & num.isna()
            if coerced_mask.any():
                n_coerced = int(coerced_mask.sum())
                report["coerced_invalid_numeric_cells"] += n_coerced
                report["coerced_by_column"][column] = n_coerced
            inf_mask = np.isinf(num.to_numpy(dtype=float, na_value=0.0))
            if inf_mask.any():
                report["non_finite_numeric_cells"] += int(inf_mask.sum())
                num = num.replace([np.inf, -np.inf], np.nan)
            # Garde contre les valeurs déraisonnables/overflow (> 1e15)
            overflow_mask = num.abs() > 1e15
            if overflow_mask.any():
                report["overflow_numeric_cells"] += int(overflow_mask.sum())
                num = num.mask(overflow_mask, np.nan)
            data[column] = num

    if report["coerced_invalid_numeric_cells"] > 0:
        cols_detail = ", ".join(f"{k}={v}" for k, v in report["coerced_by_column"].items())
        report["warnings"].append(
            f"{report['coerced_invalid_numeric_cells']} valeur(s) textuelle(s) non numérique(s) neutralisée(s) en NaN "
            f"({cols_detail})."
        )

    if report["non_finite_numeric_cells"] > 0 or report["overflow_numeric_cells"] > 0:
        report["warnings"].append(
            f"Valeurs numériques non finies ({report['non_finite_numeric_cells']}) ou hors bornes (>1e15 : "
            f"{report['overflow_numeric_cells']}) neutralisées en NaN."
        )

    if missing_optional:
        report["warnings"].append(
            f"{len(missing_optional)} colonne(s) optionnelle(s) absente(s) du schéma canonique 48 colonnes : "
            + ", ".join(missing_optional[:8])
            + ("..." if len(missing_optional) > 8 else "")
            + "."
        )

    _ = strict_ym_mask
    return data, report


@st.cache_data(show_spinner=False, max_entries=4)
def _load_mobility_dataset_cached(file_path_str: str, content_fingerprint: str) -> pd.DataFrame:
    """Charge et enrichit le dataset principal sans altérer aucune valeur observée (clé liée au contenu)."""
    _ = content_fingerprint
    target = Path(file_path_str)
    data = pd.read_csv(target, encoding="utf-8-sig", low_memory=False)
    data, validation_report = validate_mobility_dataframe(data)

    if "Trimestre" in data.columns:
        trimestre_num = pd.to_numeric(data["Trimestre"], errors="coerce")
        trimestre_text = data["Trimestre"].astype(str).str.extract(r"([1-4])", expand=False)
        data["Trimestre"] = trimestre_num.fillna(pd.to_numeric(trimestre_text, errors="coerce"))

    if "Mois" not in data.columns and "Date" in data.columns and data["Date"].notna().any():
        data["Mois"] = data["Date"].dt.month
    if "Trimestre" not in data.columns and "Date" in data.columns and data["Date"].notna().any():
        data["Trimestre"] = data["Date"].dt.quarter

    data["Mode"] = data["Segment"].map(MODE_NAMES).fillna(data["Segment"])
    data["Famille"] = data["Segment"].map(SEGMENT_FAMILIES).fillna("Autres séries")

    if "Mode_Transport" in data.columns:
        data["Mode_Transport_Label"] = (
            data["Mode_Transport"].astype(str).str.strip().map(MODE_TRANSPORT_LABELS).fillna(data["Mode_Transport"].astype(str))
        )
    else:
        data["Mode_Transport_Label"] = data["Mode"]

    if "Statut_Donnee" not in data.columns:
        data["Statut_Donnee"] = "Non renseigné"
    data["Statut_Label"] = (
        data["Statut_Donnee"]
        .fillna("Non renseigné")
        .astype(str)
        .str.strip()
        .map(STATUS_LABELS)
        .fillna(data["Statut_Donnee"].fillna("Non renseigné").astype(str))
    )

    if "Type_Observation" not in data.columns:
        data["Type_Observation"] = "Non renseigné"
    data["Type_Observation_Label"] = (
        data["Type_Observation"]
        .fillna("Non renseigné")
        .astype(str)
        .str.strip()
        .map(OBS_TYPE_LABELS)
        .fillna(data["Type_Observation"].fillna("Non renseigné").astype(str))
    )

    if "Source_Reference" not in data.columns:
        data["Source_Reference"] = "Non renseignée"
    if "Methode_Estimation" not in data.columns:
        data["Methode_Estimation"] = "Non renseignée"

    data["Est_Benchmark_National"] = (
        data["Segment"].isin(NATIONAL_BENCHMARK_SEGMENTS) | data["Zone"].isin(NATIONAL_ZONES)
    )
    data, derived_report = apply_derived_analytical_layer(data, include_growth_helpers=True)

    # Centralisation stricte : Statut_Label est dérivé du moteur unique `src/provenance.py`
    # afin que filtres globaux, graphiques Page 08 et exports analytiques soient 100 % cohérents.
    from src.provenance import classify_row_provenance_detailed

    row_prov_codes = classify_row_provenance_detailed(data)
    data["Statut_Label"] = row_prov_codes.map(PROVENANCE_FILTER_LABELS).fillna(data["Statut_Label"])

    data.attrs["validation_report"] = validation_report
    data.attrs["derived_layer_report"] = {k: v for k, v in derived_report.items() if k != "changes"}
    data.attrs["content_fingerprint"] = content_fingerprint
    return data


def load_mobility_dataset(file_path: str | None = None) -> pd.DataFrame:
    """Charge le dataset principal avec invalidation automatique du cache dès modification du fichier (MI-058)."""
    target = Path(file_path) if file_path else DATA_FILE
    fp = _file_content_fingerprint(target)
    return _load_mobility_dataset_cached(str(target.resolve()), fp)


def load_source_register(file_path: str | Path | None = None) -> pd.DataFrame:
    """Charge `SOURCE_REGISTER.csv` avec cache lié au contenu (AUD-006, AUD-032)."""
    target = Path(file_path) if file_path else SOURCE_REGISTER_FILE
    if not target.exists():
        return pd.DataFrame()
    return _load_support_csv_cached(str(target.resolve()), _file_content_fingerprint(target))


def load_source_evidence_register(file_path: str | Path | None = None) -> pd.DataFrame:
    """Charge le registre de preuves documentaires `SOURCE_EVIDENCE_REGISTER.csv`."""
    target = Path(file_path) if file_path else SOURCE_EVIDENCE_REGISTER_FILE
    if not target.exists():
        return pd.DataFrame()
    return _load_support_csv_cached(str(target.resolve()), _file_content_fingerprint(target))


def load_rgph2024_reference(file_path: str | Path | None = None) -> pd.DataFrame:
    """Charge la table primaire versionnée HCP RGPH 2024 (`data/primary_sources/hcp/rgph_2024_reference.csv`)."""
    from src.provenance import load_rgph2024_primary_reference

    return load_rgph2024_primary_reference(str(Path(file_path).resolve()) if file_path else None)


def load_rgph2024_manifest_metadata(file_path: str | Path | None = None) -> dict[str, Any]:
    """Charge le manifeste primaire versionné HCP RGPH 2024 (`data/primary_sources/hcp/rgph_2024_manifest.json`)."""
    from src.provenance import load_rgph2024_manifest

    return load_rgph2024_manifest(str(Path(file_path).resolve()) if file_path else None)


def get_official_sources_df() -> pd.DataFrame:
    """Construit l'inventaire des 18 sources depuis `SOURCE_REGISTER.csv` (libellés verbatim + état de preuve, AUD-032)."""
    reg = load_source_register()
    if not reg.empty and "Source_ID" in reg.columns:
        csv_rows = reg[~reg["Source_ID"].astype(str).str.startswith("SRC-GEO")].copy()
        if not csv_rows.empty:
            cols_map = {
                "Source_ID": "ID",
                "Source_Reference_Label": "Source officielle (Source_Reference)",
                "Display_Label_FR": "Libellé d'affichage",
                "Segments_Covered": "Segments couverts",
                "Period_Covered": "Période",
                "Row_Count": "Lignes",
                "Primary_Verified_Cell_Count": "Cellules vérifiées primaires",
                "Verification_State": "Statut de preuve",
            }
            avail = [c for c in cols_map if c in csv_rows.columns]
            return csv_rows[avail].rename(columns=cols_map).reset_index(drop=True)
    return pd.DataFrame(
        OFFICIAL_SOURCES_RECORDS,
        columns=["Source officielle (Source_Reference)", "Segments couverts", "Période", "Lignes"],
    )


def load_derived_change_log(file_path: str | Path | None = None) -> pd.DataFrame:
    target = Path(file_path) if file_path else DERIVED_CHANGELOG_FILE
    if not target.exists():
        return pd.DataFrame()
    return _load_support_csv_cached(str(target.resolve()), _file_content_fingerprint(target))


def load_derived_provenance(file_path: str | Path | None = None) -> pd.DataFrame:
    target = Path(file_path) if file_path else DERIVED_PROVENANCE_FILE
    if not target.exists():
        return pd.DataFrame()
    return _load_support_csv_cached(str(target.resolve()), _file_content_fingerprint(target))


@st.cache_data(show_spinner=False, max_entries=6)
def _load_support_csv_cached(file_path_str: str, content_fingerprint: str) -> pd.DataFrame:
    _ = content_fingerprint
    p = Path(file_path_str)
    if not p.exists():
        return pd.DataFrame()
    return pd.read_csv(p, low_memory=False)


def load_reconstruction_metadata(file_path: str | Path | None = None) -> pd.DataFrame:
    target = _resolve_csv_artifact(Path(file_path)) if file_path else _resolve_csv_artifact(RECONSTRUCTION_DIR / "reconstruction_metadata.csv")
    if not target.exists():
        return pd.DataFrame()
    meta = _load_support_csv_cached(str(target.resolve()), _file_content_fingerprint(target))
    if meta.empty or not {"Segment", "Gap_Length", "Validation_Status"}.issubset(meta.columns):
        return meta
    # MI-013 : aligner l'affichage des statuts de validation des longues lacunes (48m/60m > bancs 6m/12m)
    out = meta.copy()
    gap_num = pd.to_numeric(out["Gap_Length"], errors="coerce")
    bus_60_mask = (out["Segment"] == "Bus_Casa") & (gap_num == 60) & out["Validation_Status"].astype(str).str.startswith("Empiriquement validée")
    sec_48_mask = (out["Segment"] == "Securite_Routiere") & (gap_num == 48) & out["Validation_Status"].astype(str).str.startswith("Empiriquement validée")
    out.loc[bus_60_mask, "Validation_Status"] = "Validation extrapolée (lacune 60 mois > banc 12 mois)"
    out.loc[sec_48_mask, "Validation_Status"] = "Validation extrapolée (lacune 48 mois > banc 6 mois)"
    return out


def load_reconstruction_validation_results(file_path: str | Path | None = None) -> pd.DataFrame:
    target = Path(file_path) if file_path else RECONSTRUCTION_VALIDATION_FILE
    if not target.exists():
        return pd.DataFrame()
    return _load_support_csv_cached(str(target.resolve()), _file_content_fingerprint(target))


def load_reconstruction_change_log(file_path: str | Path | None = None) -> pd.DataFrame:
    target = _resolve_csv_artifact(Path(file_path)) if file_path else _resolve_csv_artifact(RECONSTRUCTION_DIR / "reconstruction_change_log.csv")
    if not target.exists():
        return pd.DataFrame()
    return _load_support_csv_cached(str(target.resolve()), _file_content_fingerprint(target))


def attach_effective_reconstruction_methods(df: pd.DataFrame) -> pd.DataFrame:
    """
    Joint la méthode effective de reconstruction au niveau (Date, Segment, Zone) depuis
    `reconstruction_metadata.csv` sans écraser `Methode_Estimation` d'origine (MI-011).
    """
    out = df.copy()
    meta = load_reconstruction_metadata()
    if meta.empty or not {"Date", "Segment", "Zone", "Indicator", "Reconstruction_Method"}.issubset(meta.columns):
        out["Methode_Effective_Cellule"] = out.get("Methode_Estimation", "Non renseignée")
        return out

    key_df = meta[["Date", "Segment", "Zone", "Indicator", "Reconstruction_Method"]].dropna(subset=["Reconstruction_Method"]).copy()
    key_df["Date_Str"] = key_df["Date"].astype(str).str.slice(0, 7)
    key_df["Entry"] = key_df["Indicator"].astype(str) + ": " + key_df["Reconstruction_Method"].astype(str)
    grouped = (
        key_df.groupby(["Date_Str", "Segment", "Zone"], sort=False)["Entry"]
        .apply(lambda s: " | ".join(dict.fromkeys(s.tolist())))
        .reset_index()
        .rename(columns={"Entry": "_meta_effective"})
    )

    if pd.api.types.is_datetime64_any_dtype(out["Date"]):
        out["_date_str"] = out["Date"].dt.strftime("%Y-%m")
    else:
        out["_date_str"] = out["Date"].astype(str).str.slice(0, 7)

    merged = out.merge(
        grouped,
        left_on=["_date_str", "Segment", "Zone"],
        right_on=["Date_Str", "Segment", "Zone"],
        how="left",
    )
    merged["Methode_Effective_Cellule"] = merged["_meta_effective"].fillna(
        merged.get("Methode_Estimation", "Non renseignée")
    )
    return merged.drop(columns=["_date_str", "Date_Str", "_meta_effective"], errors="ignore")
