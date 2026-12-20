"""
Protection des observations officielles, empreinte SHA-256 et métadonnées de provenance
au niveau indicateur (Phases 2 & 7).

Règles invariantes :
  - Le CSV original `mobilite_casa_settat_final.csv` est vérifié par SHA-256.
  - Aucune ligne `Reelle_Officielle` ou `Calculee_Donnees_Reelles` n'est modifiée.
  - Aucune ligne reconstruite n'est reclassée en observation officielle.
  - La provenance distingue les colonnes officielles des colonnes diffusées (broadcast)
    ou estimées au sein d'une même ligne (via `KPI_Estimes` et `KPI_Calcules`).
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.reconstruction.indicator_registry import (
    OFFICIAL_STATUSES,
    RECONSTRUCTION_SPECS,
    RELIABILITY_CATEGORIES,
)

# Empreinte SHA-256 archivée de la version originale v1.0.0 (préservée dans l'historique Git)
ARCHIVED_ORIGINAL_CSV_SHA256 = "319a51493e65956644e8a98e065da75d8efdc348588f48228b879bac3202ca46"

# Empreintes SHA-256 vérifiées du jeu de données consolidé définitif de production v1.1.0 (MI-006)
# - Canonique LF (identique sous Linux, macOS et Windows après normalisation CRLF -> LF)
CONSOLIDATED_CSV_SHA256_LF = "77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c"
# - Octets bruts CRLF (checkout historique Windows avant .gitattributes)
CONSOLIDATED_CSV_SHA256_CRLF = "af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706"
CONSOLIDATED_CSV_SHA256 = CONSOLIDATED_CSV_SHA256_LF

# Alias de compatibilité pointant vers le jeu de données de production faisant foi (v1.1.0)
ORIGINAL_CSV_SHA256 = CONSOLIDATED_CSV_SHA256_LF

# Colonnes diffusées (broadcast) provenant d'autres segments sur des lignes transport
BROADCAST_MACRO_COLUMNS = frozenset(
    {
        "IPC_Transport_Base2017",
        "IPC_Carburants_Base2017",
        "PIB_Regional_MDH",
        "Taux_Chomage_Pct",
        "Taux_Activite_Pct",
        "Population_Totale",
    }
)

METADATA_COLUMNS = [
    "Date",
    "Segment",
    "Zone",
    "Indicator",
    "Original_Value",
    "Reconstructed_Value",
    "Original_Status",
    "Candidate_Status",
    "Source_Reference",
    "Reconstruction_Method",
    "Benchmark_Reference",
    "Benchmark_Period",
    "Validation_Sample_Size",
    "Validation_MAE",
    "Validation_RMSE",
    "Validation_sMAPE",
    "Uncertainty_Lower",
    "Uncertainty_Upper",
    "Interval_Level",
    "Calibration_Method",
    "Reliability_Category",
    "Validation_Status",
    "Gap_Length",
    "Change_Reason",
]


def compute_file_sha256(path: str | Path) -> str:
    """Calcule le condensat SHA-256 hexadécimal (minuscules) brut d'un fichier."""
    p = Path(path)
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def compute_canonical_csv_sha256(path: str | Path) -> str:
    """
    Calcule le condensat SHA-256 canonique après normalisation des fins de ligne CRLF -> LF (MI-006).
    Garantit un contrôle identique sous Linux et Windows tout en rejetant toute altération d'un seul octet de données.
    """
    raw = Path(path).read_bytes()
    normalized = raw.replace(b"\r\n", b"\n")
    return hashlib.sha256(normalized).hexdigest().lower()


def verify_original_dataset_immutability(
    csv_path: str | Path = "mobilite_casa_settat_final.csv",
    expected_sha256: str = ORIGINAL_CSV_SHA256,
) -> dict[str, Any]:
    """
    Vérifie l'intégrité du CSV de production de façon portable (Linux LF et Windows CRLF, MI-006).
    """
    raw_sha = compute_file_sha256(csv_path)
    canonical_sha = compute_canonical_csv_sha256(csv_path)
    exp = expected_sha256.lower()

    if exp in (CONSOLIDATED_CSV_SHA256_LF, CONSOLIDATED_CSV_SHA256_CRLF):
        is_valid = canonical_sha == CONSOLIDATED_CSV_SHA256_LF
        matched_mode = "canonical_lf"
    else:
        is_valid = (raw_sha == exp) or (canonical_sha == exp)
        matched_mode = "exact_or_canonical"

    return {
        "path": str(csv_path),
        "expected_sha256": exp,
        "actual_sha256": raw_sha,
        "canonical_lf_sha256": canonical_sha,
        "verification_mode": matched_mode,
        "immutable": is_valid,
    }


def extract_official_reference(df: pd.DataFrame) -> pd.DataFrame:
    """Extrait une copie immuable de toutes les lignes officielles et calculées sur données réelles."""
    mask = df["Statut_Donnee"].isin(OFFICIAL_STATUSES)
    ref = df.loc[mask].copy()
    ref.attrs["official_count"] = int(mask.sum())
    ref.attrs["total_count"] = int(len(df))
    ref.attrs["authenticity_pct"] = round(100.0 * int(mask.sum()) / max(1, len(df)), 4)
    return ref


def parse_kpi_flag_set(cell_value: Any) -> set[str]:
    """Analyse une cellule `KPI_Estimes` ou `KPI_Calcules` (séparée par ';') en noms de colonnes."""
    if pd.isna(cell_value):
        return set()
    tokens = [tok.strip() for tok in str(cell_value).split(";") if tok.strip()]
    cleaned: set[str] = set()
    for tok in tokens:
        # Exemple: "Population_Totale(interp_RGPH)" -> "Population_Totale"
        base = tok.split("(")[0].strip()
        cleaned.add(base)
    return cleaned


def infer_indicator_level_provenance(row: pd.Series, column: str) -> dict[str, str]:
    """
    Détermine la provenance au niveau indicateur (cellule) sans supposer que chaque valeur
    d'une ligne `Reelle_Officielle` est nécessairement officielle (Phase 2).
    """
    row_status = str(row.get("Statut_Donnee", ""))
    seg = str(row.get("Segment", ""))
    spec = RECONSTRUCTION_SPECS.get(column)
    est_flags = parse_kpi_flag_set(row.get("KPI_Estimes"))
    calc_flags = parse_kpi_flag_set(row.get("KPI_Calcules"))

    # 1. Vérifier si la colonne est une variable macro diffusée (broadcast) sur un segment non natif
    if spec is not None and column in BROADCAST_MACRO_COLUMNS and seg not in spec.native_segments:
        if column in ("IPC_Transport_Base2017", "IPC_Carburants_Base2017"):
            return {
                "cell_status": "Diffusee_Officielle_IPC",
                "reliability_category": RELIABILITY_CATEGORIES["official"],
                "note": "Indicateur officiel HCP (Contexte_Economique_IPC) diffusé sur segment transport.",
            }
        if column == "Population_Totale":
            return {
                "cell_status": "Diffusee_Interpolee_RGPH",
                "reliability_category": RELIABILITY_CATEGORIES["unconstrained_model"],
                "note": "Population intercensitaire RGPH diffusée sur segment transport.",
            }
        return {
            "cell_status": "Diffusee_Palier_Annuel_Macro",
            "reliability_category": RELIABILITY_CATEGORIES["unsupported"],
            "note": "Indicateur macroéconomique annuel diffusé en palier sur segment non natif.",
        }

    # 2. Ligne officielle directe ou calculée sur données réelles
    if row_status == "Reelle_Officielle":
        if column in est_flags:
            return {
                "cell_status": "Estimee_Dans_Ligne_Officielle",
                "reliability_category": RELIABILITY_CATEGORIES["unconstrained_model"],
                "note": f"Colonne signalée dans KPI_Estimes malgré Statut_Donnee={row_status}.",
            }
        if column in calc_flags:
            return {
                "cell_status": "Calculee_Sur_Donnees_Reelles",
                "reliability_category": RELIABILITY_CATEGORIES["official_calculated"],
                "note": "Dérivée algébriquement d'observations officielles directes.",
            }
        return {
            "cell_status": "Reelle_Officielle",
            "reliability_category": RELIABILITY_CATEGORIES["official"],
            "note": "Observation directe issue de la source officielle de référence.",
        }

    if row_status == "Calculee_Donnees_Reelles":
        return {
            "cell_status": "Calculee_Donnees_Reelles",
            "reliability_category": RELIABILITY_CATEGORIES["official_calculated"],
            "note": "Indicateur agrégé directement sur comptages réels (MEE/DGR postes permanents).",
        }

    # 3. Ligne reconstruite (Mixte / Interpolée / Estimée)
    # Certains indicateurs structurels/tarifaires sur ces lignes sont des paliers opérateurs connus
    if column in ("Reseau_Km_Reel", "Nombre_Lignes", "Nombre_Stations", "Tarif_Moyen_MAD", "Frequence_Passage_Heure", "Recettes_Transport_MDH"):
        if column not in est_flags:
            return {
                "cell_status": "Palier_Operateur_Documente",
                "reliability_category": RELIABILITY_CATEGORIES["unsupported"],
                "note": "Palier structurel ou tarifaire opérateur répété mensuellement (non reconstruit par modèle).",
            }

    if row_status == "Mixte_Reelle_Estimee":
        return {
            "cell_status": "Mixte_Reelle_Estimee",
            "reliability_category": RELIABILITY_CATEGORIES["weakly_validated_constrained"],
            "note": "Désagrégation mensuelle contrainte par un bilan annuel officiel.",
        }
    if row_status == "Interpolee":
        return {
            "cell_status": "Interpolee",
            "reliability_category": RELIABILITY_CATEGORIES["unconstrained_model"],
            "note": "Interpolation entre repères historiques sans bilan mensuel direct.",
        }
    return {
        "cell_status": "Estimee_Modele",
        "reliability_category": RELIABILITY_CATEGORIES["unconstrained_model"],
        "note": "Estimation par modèle calibré / ventilation proportionnelle.",
    }


def verify_official_rows_preserved(original_df: pd.DataFrame, candidate_df: pd.DataFrame) -> dict[str, Any]:
    """
    Contrôle strict que TOUTES les observations `Reelle_Officielle` et `Calculee_Donnees_Reelles`
    ainsi que la proportion d'authenticité sont strictement identiques entre original et candidat.
    """
    if list(original_df.columns) != list(candidate_df.columns):
        return {"passed": False, "reason": "Schéma de colonnes modifié."}
    if len(original_df) != len(candidate_df):
        return {"passed": False, "reason": f"Nombre de lignes modifié ({len(original_df)} vs {len(candidate_df)})."}

    key_cols = ["Date", "Segment", "Zone"]
    keys_equal = original_df[key_cols].equals(candidate_df[key_cols])
    if not keys_equal:
        return {"passed": False, "reason": "Clés d'observation (Date, Segment, Zone) modifiées ou réordonnées."}

    # Vérifier que les statuts officiels ne changent ni en nombre ni en position
    orig_off_mask = original_df["Statut_Donnee"].isin(OFFICIAL_STATUSES)
    cand_off_mask = candidate_df["Statut_Donnee"].isin(OFFICIAL_STATUSES)
    if not orig_off_mask.equals(cand_off_mask):
        return {"passed": False, "reason": "Le périmètre des observations officielles a été altéré."}

    # Vérifier égalité exacte de toutes les cellules des lignes officielles
    diffs: list[str] = []
    orig_off = original_df.loc[orig_off_mask].reset_index(drop=True)
    cand_off = candidate_df.loc[cand_off_mask].reset_index(drop=True)
    for col in original_df.columns:
        s1 = orig_off[col]
        s2 = cand_off[col]
        if pd.api.types.is_numeric_dtype(s1) and pd.api.types.is_numeric_dtype(s2):
            eq = np.isclose(s1.to_numpy(dtype=float), s2.to_numpy(dtype=float), rtol=0.0, atol=1e-12, equal_nan=True)
            if not bool(np.all(eq)):
                diffs.append(col)
        else:
            if not s1.fillna("__NA__").astype(str).equals(s2.fillna("__NA__").astype(str)):
                diffs.append(col)

    orig_auth = round(100.0 * int(orig_off_mask.sum()) / max(1, len(original_df)), 4)
    cand_auth = round(100.0 * int(cand_off_mask.sum()) / max(1, len(candidate_df)), 4)

    return {
        "passed": len(diffs) == 0 and orig_auth == cand_auth,
        "official_rows_count": int(orig_off_mask.sum()),
        "authenticity_pct_before": orig_auth,
        "authenticity_pct_after": cand_auth,
        "modified_official_columns": diffs,
    }
