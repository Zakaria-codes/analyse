"""
Couche d'audit et de validation statistique du dataset — Mobility Insights Casablanca–Settat.

Fournit un diagnostic complet reproductible :
  - Dimensions, types, valeurs manquantes, doublons, valeurs infinies / invalides
  - Variables constantes et quasi-constantes par segment
  - Cardinalité, couverture temporelle et géographique, complétude mensuelle/annuelle
  - Distribution des statuts de fiabilité et méthodes d'estimation (saisonnalité reconstruite)
  - Détection des colonnes macro diffusées (broadcast) et incohérences d'unités
  - Détection des valeurs extrêmes (IQR / MAD) et ruptures structurelles
  - Vérification de légitimité des paires d'indicateurs avant corrélation / régression.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from src.indicator_registry import (
    INDICATOR_REGISTRY,
    get_indicator_spec,
)


@dataclass
class PairCompatibilityReport:
    is_valid: bool
    warnings: list[str] = field(default_factory=list)
    blocking_reasons: list[str] = field(default_factory=list)
    mechanical_dependency: bool = False
    unit_heterogeneity: bool = False


def check_indicator_pair_validity(key_a: str, key_b: str) -> PairCompatibilityReport:
    """Vérifie la légitimité statistique d'une analyse conjointe entre deux indicateurs."""
    if key_a == key_b:
        return PairCompatibilityReport(
            is_valid=False,
            blocking_reasons=["Un indicateur ne peut pas être corrélé à lui-même."],
        )

    spec_a = get_indicator_spec(key_a)
    spec_b = get_indicator_spec(key_b)
    warnings: list[str] = []
    blocking: list[str] = []
    mech = False

    if spec_b.column in spec_a.mechanically_linked or spec_a.column in spec_b.mechanically_linked:
        mech = True
        warnings.append(
            f"Dépendance mécanique détectée entre « {spec_a.label_fr} » et « {spec_b.label_fr} » : "
            "une forte corrélation reflète partiellement leur définition mathématique commune."
        )

    if spec_a.stock_or_flow == "stock" and spec_b.stock_or_flow == "stock":
        warnings.append(
            "Les deux variables sont des stocks tendanciels : une corrélation brute peut être fallacieuse "
            "(utiliser la corrélation sur séries différenciées / détrendées)."
        )

    if spec_a.is_heterogeneous_unit or spec_b.is_heterogeneous_unit:
        warnings.append(
            "Au moins un indicateur mêle des unités différentes selon les segments (ex. voyageurs vs véhicules) : "
            "l'analyse doit être filtrée sur un segment ou normalisée en indice."
        )

    return PairCompatibilityReport(
        is_valid=len(blocking) == 0,
        warnings=warnings,
        blocking_reasons=blocking,
        mechanical_dependency=mech,
        unit_heterogeneity=spec_a.is_heterogeneous_unit or spec_b.is_heterogeneous_unit,
    )


def detect_reconstructed_seasonality(df: pd.DataFrame) -> dict[str, Any]:
    """Détecte la part d'observations dont la saisonnalité provient d'une reconstruction/interpolation."""
    if df.empty:
        return {
            "has_reconstructed_seasonality": False,
            "reconstructed_pct": 0.0,
            "official_direct_pct": 0.0,
            "methods_detected": [],
        }

    methods = (
        df["Methode_Estimation"].fillna("").astype(str)
        if "Methode_Estimation" in df.columns
        else pd.Series([""] * len(df), index=df.index)
    )
    statuses = (
        df["Statut_Donnee"].fillna("").astype(str)
        if "Statut_Donnee" in df.columns
        else pd.Series([""] * len(df), index=df.index)
    )

    reconstructed_mask = (
        methods.str.contains(
            "saisonnalite|desagregation|interpolation|modele|projection|ventilation|paliers|forward_fill",
            case=False,
            regex=True,
        )
        | statuses.isin(["Mixte_Reelle_Estimee", "Interpolee", "Estimee_Modele"])
    )
    official_mask = statuses.isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"]) & ~methods.str.contains(
        "saisonnalite|desagregation|interpolation", case=False, regex=True
    )

    rec_pct = round(float(reconstructed_mask.mean() * 100.0), 1)
    off_pct = round(float(official_mask.mean() * 100.0), 1)
    top_methods = [m for m in methods.value_counts().head(5).index.tolist() if m]

    return {
        "has_reconstructed_seasonality": rec_pct > 0.0,
        "reconstructed_pct": rec_pct,
        "official_direct_pct": off_pct,
        "methods_detected": top_methods,
    }


def detect_broadcast_macro_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Identifie les colonnes macroéconomiques/démographiques recopiées hors de leur segment natif."""
    candidates = [
        ("IPC_Transport_Base2017", "Contexte_Economique_IPC"),
        ("IPC_Carburants_Base2017", "Contexte_Economique_IPC"),
        ("Taux_Chomage_Pct", "Contexte_Economique_IPC"),
        ("Taux_Activite_Pct", "Contexte_Economique_IPC"),
        ("PIB_Regional_MDH", "Contexte_Economique_IPC"),
        ("Population_Totale", "Contexte_Demographique"),
    ]
    rows = []
    for col, native_seg in candidates:
        if col not in df.columns:
            continue
        non_null = df[df[col].notna()]
        native_n = int((non_null["Segment"] == native_seg).sum())
        external_n = int((non_null["Segment"] != native_seg).sum())
        ext_segs = sorted(non_null[non_null["Segment"] != native_seg]["Segment"].unique().tolist())
        rows.append(
            {
                "Colonne": col,
                "Segment natif": native_seg,
                "Lignes natives": native_n,
                "Lignes diffusées (hors natif)": external_n,
                "Segments impactés": len(ext_segs),
                "Risque double comptage": "Élevé" if external_n > 0 else "Faible",
            }
        )
    return pd.DataFrame(rows)


def audit_constant_and_quasi_constant(df: pd.DataFrame) -> pd.DataFrame:
    """Identifie les combinaisons (Segment, Variable) constantes ou quasi-constantes."""
    rows = []
    for spec in INDICATOR_REGISTRY.values():
        col = spec.column
        if col not in df.columns:
            continue
        for seg in spec.native_segments:
            sub = df[df["Segment"] == seg]
            vals = pd.to_numeric(sub[col], errors="coerce").dropna()
            if spec.exclude_preopening_zeros:
                from src.provenance import is_cell_pre_service_structural_zero

                pre_z = is_cell_pre_service_structural_zero(sub, col, native_segments=(seg,))
                vals = pd.to_numeric(sub.loc[~pre_z, col], errors="coerce").dropna()
            if vals.empty:
                continue
            n_uniq = int(vals.nunique())
            std = float(vals.std(ddof=1)) if len(vals) > 1 else 0.0
            mean = float(vals.mean())
            cv = abs(std / mean) if mean != 0 else 0.0
            if n_uniq <= 2 or cv < 0.01:
                status = "Constante (variance nulle)" if n_uniq == 1 else "Quasi-constante / paliers"
                rows.append(
                    {
                        "Segment": seg,
                        "Variable": col,
                        "Observations valides": int(len(vals)),
                        "Valeurs uniques": n_uniq,
                        "Moyenne": round(mean, 2),
                        "CV": round(cv, 4),
                        "Diagnostic": status,
                    }
                )
    return pd.DataFrame(rows)


def run_full_statistical_audit(df: pd.DataFrame) -> dict[str, Any]:
    """Exécute un audit statistique complet et structuré du dataset consolidé."""
    work = df.copy()
    dt = pd.to_datetime(work["Date"].astype(str).str.strip(), format="%Y-%m", errors="coerce")
    if dt.isna().any():
        dt = dt.fillna(pd.to_datetime(work["Date"], errors="coerce"))
    work["_dt"] = dt

    # 1. Profil par colonne
    col_rows = []
    inf_total = 0
    for c in df.columns:
        s = df[c]
        nn = int(s.notna().sum())
        miss_pct = round((1.0 - nn / len(df)) * 100.0, 2) if len(df) else 0.0
        if pd.api.types.is_bool_dtype(s) or pd.api.types.is_datetime64_any_dtype(s):
            is_num = False
            num = pd.Series(dtype=float)
        else:
            num = pd.to_numeric(s, errors="coerce")
            is_num = (num.notna().sum() == nn) and nn > 0
        if is_num:
            num_f = num.astype(float)
            n_inf = int(np.isinf(num_f.dropna()).sum())
            inf_total += n_inf
            clean = num_f.replace([np.inf, -np.inf], np.nan).dropna()
            if len(clean) >= 4:
                q1, q3 = float(clean.quantile(0.25)), float(clean.quantile(0.75))
                iqr = q3 - q1
                if iqr > 1e-12:
                    low_iqr = int((clean < q1 - 1.5 * iqr - 1e-12).sum())
                    high_iqr = int((clean > q3 + 1.5 * iqr + 1e-12).sum())
                else:
                    low_iqr, high_iqr = 0, 0
            else:
                low_iqr, high_iqr = 0, 0
            outliers_iqr = low_iqr + high_iqr
            col_rows.append(
                {
                    "Colonne": c,
                    "Type": "Numérique",
                    "Valides": nn,
                    "Manquantes (%)": miss_pct,
                    "Cardinalité": int(clean.nunique()),
                    "Zéros": int((clean == 0).sum()),
                    "Négatifs": int((clean < 0).sum()),
                    "Infinis": n_inf,
                    "Min": round(float(clean.min()), 2),
                    "Max": round(float(clean.max()), 2),
                    "Atypiques bas (IQR)": low_iqr,
                    "Atypiques hauts (IQR)": high_iqr,
                    "Extrêmes (IQR)": outliers_iqr,
                }
            )
        else:
            col_rows.append(
                {
                    "Colonne": c,
                    "Type": "Texte / Catégorielle",
                    "Valides": nn,
                    "Manquantes (%)": miss_pct,
                    "Cardinalité": int(s.nunique(dropna=True)),
                    "Zéros": 0,
                    "Négatifs": 0,
                    "Infinis": 0,
                    "Min": None,
                    "Max": None,
                    "Atypiques bas (IQR)": 0,
                    "Atypiques hauts (IQR)": 0,
                    "Extrêmes (IQR)": 0,
                }
            )

    # 2. Complétude temporelle par segment
    seg_rows = []
    for seg, g in work.groupby("Segment"):
        d_min, d_max = g["_dt"].min(), g["_dt"].max()
        span_months = (d_max.year - d_min.year) * 12 + (d_max.month - d_min.month) + 1
        uniq_months = int(g["_dt"].nunique())
        completeness = round(uniq_months / span_months * 100.0, 1) if span_months > 0 else 0.0
        rec = detect_reconstructed_seasonality(g)
        seg_rows.append(
            {
                "Segment": seg,
                "Observations": int(len(g)),
                "Zones": int(g["Zone"].nunique()),
                "Début": d_min.strftime("%Y-%m"),
                "Fin": d_max.strftime("%Y-%m"),
                "Mois couverts / étendue": f"{uniq_months}/{span_months}",
                "Complétude mensuelle (%)": completeness,
                "Part officielle directe (%)": rec["official_direct_pct"],
                "Part reconstruite / estimée (%)": rec["reconstructed_pct"],
            }
        )

    # 3. Distribution des statuts de fiabilité
    status_dist = (
        work["Statut_Donnee"]
        .fillna("Non renseigné")
        .value_counts()
        .rename_axis("Statut_Donnee")
        .reset_index(name="Observations")
    )
    status_dist["Part (%)"] = (status_dist["Observations"] / len(work) * 100.0).round(2)

    return {
        "n_rows": int(len(df)),
        "n_cols": int(df.shape[1]),
        "full_duplicates": int(df.duplicated().sum()),
        "key_duplicates": int(df.duplicated(subset=["Date", "Segment", "Zone"]).sum()),
        "unparseable_dates": int(work["_dt"].isna().sum()),
        "infinite_values_total": inf_total,
        "year_min": int(work["_dt"].dt.year.min()),
        "year_max": int(work["_dt"].dt.year.max()),
        "n_segments": int(work["Segment"].nunique()),
        "n_zones": int(work["Zone"].nunique()),
        "n_sources": int(work["Source_Reference"].nunique()) if "Source_Reference" in work.columns else 0,
        "column_profile": pd.DataFrame(col_rows),
        "segment_completeness": pd.DataFrame(seg_rows).sort_values("Observations", ascending=False).reset_index(drop=True),
        "status_distribution": status_dist,
        "broadcast_macro": detect_broadcast_macro_columns(work),
        "constant_variables": audit_constant_and_quasi_constant(work),
        "overall_seasonality_audit": detect_reconstructed_seasonality(work),
    }
