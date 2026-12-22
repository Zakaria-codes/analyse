"""
Couche analytique dérivée, reproductible et réversible — Mobility Insights Casablanca–Settat.

Principes directeurs (AUD-002, AUD-009, AUD-031) :
  - Le fichier brut de production `mobilite_casa_settat_final.csv` reste STRICTEMENT en lecture seule
    (empreinte SHA-256 intacte, aucune écriture sur la source).
  - La couche dérivée corrige les incohérences arithmétiques internes démontrées sur les seules
    observations reconstruites (`Interpolee` / `Mixte_Reelle_Estimee` / `Estimee_Modele`), sans
    jamais altérer aucune des 462 lignes officielles (`Reelle_Officielle` / `Calculee_Donnees_Reelles`).
  - Conserve les colonnes sources originales (`*_Source`) et produit un journal exhaustif
    avant/après, un manifeste SHA-256 et une table de provenance par cellule sous `data/derived/`.
"""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

OFFICIAL_STATUSES = frozenset({"Reelle_Officielle", "Calculee_Donnees_Reelles"})

DERIVED_HELPER_COLS = frozenset(
    {
        "Population_Urbaine_Source",
        "RGPH2024_Urban_Derived_Flag",
        "Taux_Urbanisation_Pct_Source",
        "Taux_Urbanisation_Derived_Flag",
        "Variation_Mensuelle_Recalculee_Pct",
        "Variation_Annuelle_Recalculee_Pct",
        "Base_Variation_Recalculee",
    }
)

ANALYTICAL_EXTRA_EXPORT_COLS: tuple[str, ...] = (
    "Population_Urbaine_Source",
    "RGPH2024_Urban_Derived_Flag",
    "Taux_Urbanisation_Pct_Source",
    "Taux_Urbanisation_Derived_Flag",
    "Variation_Mensuelle_Recalculee_Pct",
    "Variation_Annuelle_Recalculee_Pct",
    "Base_Variation_Recalculee",
)

_UI_HELPER_ONLY_COLS = frozenset(
    {
        "Mode",
        "Famille",
        "Mode_Transport_Label",
        "Statut_Label",
        "Type_Observation_Label",
        "Est_Benchmark_National",
        "Trimestre_Raw",
        "Methode_Effective_Cellule",
        "Has_Primary_Verified_Cells",
        "Champs_Verifies_Primaire",
        "Reference_Preuve_Primaire",
        "Provenance_Ligne_Code",
        "Provenance_Ligne",
    }
)


def _format_export_calendar(frame: pd.DataFrame, source_work: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    if "Date" in out.columns and hasattr(out["Date"], "dt"):
        out["Date"] = out["Date"].dt.strftime("%Y-%m")
    if "Trimestre" in out.columns and "Trimestre_Raw" in source_work.columns:
        out["Trimestre"] = source_work.loc[out.index, "Trimestre_Raw"]
    return out


def build_raw_export_df(work_df: pd.DataFrame) -> pd.DataFrame:
    """
    Construit l'EXPORT BRUT (strictement 48 colonnes originales, valeurs sources préservées
    sans aucune modification analytique ni colonne calculée ajoutée).
    """
    excluded = _UI_HELPER_ONLY_COLS | DERIVED_HELPER_COLS
    raw_cols = [c for c in work_df.columns if c not in excluded]
    out = work_df[raw_cols].copy()
    if "Population_Urbaine_Source" in work_df.columns and "Population_Urbaine" in out.columns:
        out["Population_Urbaine"] = work_df["Population_Urbaine_Source"]
    if "Taux_Urbanisation_Pct_Source" in work_df.columns and "Taux_Urbanisation_Pct" in out.columns:
        out["Taux_Urbanisation_Pct"] = work_df["Taux_Urbanisation_Pct_Source"]
    return _format_export_calendar(out, work_df)


def build_analytical_export_df(
    work_df: pd.DataFrame,
    include_effective_lineage: bool = True,
    include_provenance: bool = True,
) -> pd.DataFrame:
    """
    Construit l'EXPORT ANALYTIQUE enrichi en utilisant le moteur centralisé `src/provenance.py` :
      - Conserve les 48 colonnes traçables (avec `Taux_Urbanisation_Pct` réconcilié et les
        9 populations urbaines RGPH 2024 officielles intégrées sur 2024-09 uniquement)
      - Inclut explicitement `Population_Urbaine_Source`, `RGPH2024_Urban_Derived_Flag`,
        `Taux_Urbanisation_Pct_Source`, `Taux_Urbanisation_Derived_Flag`,
        `Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct` et `Base_Variation_Recalculee`
      - Ajoute optionnellement `Provenance_Ligne`, `Champs_Verifies_Primaire`, `Reference_Preuve_Primaire`
        (strictement alignés sur l'interface Page 08) et `Methode_Effective_Cellule`.
    """
    from src.provenance import build_row_primary_verification_columns

    excluded = _UI_HELPER_ONLY_COLS | DERIVED_HELPER_COLS
    raw_cols = [c for c in work_df.columns if c not in excluded]
    extra_cols = [c for c in ANALYTICAL_EXTRA_EXPORT_COLS if c in work_df.columns]
    out = work_df[raw_cols + extra_cols].copy()
    if include_provenance and not work_df.empty:
        prov_info = build_row_primary_verification_columns(work_df)
        out["Provenance_Ligne"] = prov_info["Provenance_Ligne"]
        out["Champs_Verifies_Primaire"] = prov_info["Champs_Verifies_Primaire"]
        out["Reference_Preuve_Primaire"] = prov_info["Reference_Preuve_Primaire"]
    if include_effective_lineage and "Methode_Effective_Cellule" in work_df.columns:
        out["Methode_Effective_Cellule"] = work_df["Methode_Effective_Cellule"]
    return _format_export_calendar(out, work_df)

# Bases primaires explicites par segment pour le recalcul reproductible des variations MoM / YoY (AUD-009)
SEGMENT_PRIMARY_GROWTH_COL: dict[str, str] = {
    "Contexte_Demographique": "Population_Totale",
    "Tramway_Casa": "Voyageurs_Mois",
    "Busway_Casa": "Voyageurs_Mois",
    "TCSP_Casa_Combine": "Voyageurs_Mois",
    "Bus_Casa": "Voyageurs_Mois",
    "TNR_Casa_Settat": "Voyageurs_Mois",
    "Train_National_ONCF": "Voyageurs_Mois",
    "Train_Regional_ONCF": "Voyageurs_Mois",
    "Autoroute_A3_A31": "Usagers_ou_Vehicules_Jour_Estime",
    "Autoroutes_National_ADM": "Usagers_ou_Vehicules_Jour_Estime",
    "Trafic_Routier_Postes_Permanents": "Usagers_ou_Vehicules_Jour_Estime",
    "Securite_Routiere": "Nombre_Accidents",
    "Parc_Automobile": "Immatriculations_Nouvelles",
    "Contexte_Economique_IPC": "IPC_Transport_Base2017",
    "Reseau_Routier_Terrestre": "Reseau_Km_Reel",
    "Taxi_Casa": "Nombre_Taxis",
}


def compute_consistent_growth_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcule des colonnes de variation MoM et YoY strictement reproductibles sur décalages
    calendaires exacts (1 mois et 12 mois) au sein de chaque couple `(Segment, Zone)`,
    sans jamais écraser les colonnes sources ni diviser par 0 ou franchir de lacunes (AUD-009).
    """
    out = df.copy()
    out["Variation_Mensuelle_Recalculee_Pct"] = np.nan
    out["Variation_Annuelle_Recalculee_Pct"] = np.nan
    out["Base_Variation_Recalculee"] = ""

    if out.empty or not {"Segment", "Zone", "Annee", "Mois"}.issubset(out.columns):
        return out

    yrs = pd.to_numeric(out["Annee"], errors="coerce")
    mos = pd.to_numeric(out["Mois"], errors="coerce")
    serial_all = yrs * 12 + mos

    for (seg, _zone), grp in out.groupby(["Segment", "Zone"], sort=False):
        base_col = SEGMENT_PRIMARY_GROWTH_COL.get(str(seg))
        if not base_col or base_col not in out.columns:
            continue
        sub_idx = grp.assign(_ser=serial_all.loc[grp.index]).sort_values("_ser").index
        ser = serial_all.loc[sub_idx].to_numpy(dtype=float)
        vals = pd.to_numeric(out.loc[sub_idx, base_col], errors="coerce").to_numpy(dtype=float)

        val_by_month = {
            int(s): float(v)
            for s, v in zip(ser, vals)
            if np.isfinite(s) and np.isfinite(v)
        }
        mom = np.full(len(sub_idx), np.nan, dtype=float)
        yoy = np.full(len(sub_idx), np.nan, dtype=float)
        for i, (s, v) in enumerate(zip(ser, vals)):
            if not (np.isfinite(s) and np.isfinite(v)):
                continue
            s_int = int(s)
            prev_m = val_by_month.get(s_int - 1)
            if prev_m is not None and prev_m > 1e-9:
                mom[i] = round(100.0 * (v - prev_m) / prev_m, 2)
            prev_y = val_by_month.get(s_int - 12)
            if prev_y is not None and prev_y > 1e-9:
                yoy[i] = round(100.0 * (v - prev_y) / prev_y, 2)

        out.loc[sub_idx, "Variation_Mensuelle_Recalculee_Pct"] = mom
        out.loc[sub_idx, "Variation_Annuelle_Recalculee_Pct"] = yoy
        out.loc[sub_idx, "Base_Variation_Recalculee"] = base_col

    return out


def apply_derived_analytical_layer(
    df: pd.DataFrame,
    include_growth_helpers: bool = True,
    include_rgph2024_urban: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Applique la couche analytique dérivée en mémoire sans modifier le CSV brut :
      1. AUD-002 : recalcule `Taux_Urbanisation_Pct = round(100 * Population_Urbaine / Population_Totale, 2)`
         uniquement sur les lignes non officielles où les deux populations sont présentes, positives et
         cohérentes (`Population_Urbaine <= Population_Totale`), en conservant la valeur brute dans
         `Taux_Urbanisation_Pct_Source`.
      2. RGPH 2024 (couche dérivée distincte, non extrapolée) : intègre les 9 valeurs officielles
         vérifiées de `Population_Urbaine` (HCP classeur `Population_légale!D179:D187`, SHA-256 vérifié)
         strictement sur `2024-09` lorsque `Population_Urbaine` brute est manquante et que
         `Population_Totale` est conforme au référentiel primaire, puis calcule
         `Taux_Urbanisation_Pct = round(100 * Population_Urbaine / Population_Totale, 2)`
         (distinguant l'observation officielle de la population urbaine du taux calculé).
         Les valeurs brutes sont préservées dans `Population_Urbaine_Source` et `Taux_Urbanisation_Pct_Source`.
      3. AUD-009 : ajoute les variations MoM/YoY recalculées sur bases explicites et mois calendaires exacts.

    Retourne `(derived_df, report)` avec les compteurs exacts et le journal des cellules modifiées.
    """
    out = df.copy()
    changes: list[dict[str, Any]] = []
    report: dict[str, Any] = {
        "layer_version": "1.2.1-derived",
        "urbanization_pairs_checked": 0,
        "urbanization_cells_recalculated": 0,
        "urbanization_official_cells_untouched": 0,
        "urbanization_incompatible_denominator_rows": 0,
        "urbanization_max_delta_after_pp": 0.0,
        "rgph2024_urban_cells_integrated": 0,
        "rgph2024_urbanization_rates_calculated": 0,
        "changes": changes,
    }

    if {"Population_Urbaine", "Population_Totale", "Taux_Urbanisation_Pct"}.issubset(out.columns):
        out["Population_Urbaine_Source"] = pd.to_numeric(out["Population_Urbaine"], errors="coerce")
        out["RGPH2024_Urban_Derived_Flag"] = False
        out["Taux_Urbanisation_Pct_Source"] = pd.to_numeric(out["Taux_Urbanisation_Pct"], errors="coerce")
        out["Taux_Urbanisation_Derived_Flag"] = False

        pop_u = out["Population_Urbaine_Source"]
        pop_t = pd.to_numeric(out["Population_Totale"], errors="coerce")
        rate_src = out["Taux_Urbanisation_Pct_Source"]
        status_s = out["Statut_Donnee"].fillna("").astype(str).str.strip() if "Statut_Donnee" in out.columns else pd.Series("", index=out.index)

        complete_mask = pop_u.notna() & pop_t.notna() & rate_src.notna() & (pop_t > 0)
        report["urbanization_pairs_checked"] = int(complete_mask.sum())

        incompat_mask = complete_mask & ((pop_u < 0) | (pop_u > pop_t))
        report["urbanization_incompatible_denominator_rows"] = int(incompat_mask.sum())

        recalc_raw = np.where(complete_mask & (~incompat_mask), 100.0 * pop_u / pop_t, np.nan)
        recalc_rounded = np.round(recalc_raw, 2)
        delta_before = np.abs(recalc_raw - rate_src.to_numpy(dtype=float))

        is_off = status_s.isin(OFFICIAL_STATUSES).to_numpy(dtype=bool)
        needs_fix = complete_mask.to_numpy(dtype=bool) & (~incompat_mask.to_numpy(dtype=bool)) & (delta_before > 0.011)
        off_skip = needs_fix & is_off
        apply_fix = needs_fix & (~is_off)

        report["urbanization_official_cells_untouched"] = int(off_skip.sum())
        report["urbanization_cells_recalculated"] = int(apply_fix.sum())

        if apply_fix.any():
            new_vals = rate_src.to_numpy(dtype=float).copy()
            new_vals[apply_fix] = recalc_rounded[apply_fix]
            out["Taux_Urbanisation_Pct"] = new_vals
            out.loc[out.index[apply_fix], "Taux_Urbanisation_Derived_Flag"] = True

            for pos in np.where(apply_fix)[0]:
                idx = out.index[pos]
                d_val = out.at[idx, "Date"]
                d_str = d_val.strftime("%Y-%m") if hasattr(d_val, "strftime") else str(d_val)[:7]
                changes.append(
                    {
                        "Date": d_str,
                        "Segment": str(out.at[idx, "Segment"]) if "Segment" in out.columns else "",
                        "Zone": str(out.at[idx, "Zone"]) if "Zone" in out.columns else "",
                        "Indicator": "Taux_Urbanisation_Pct",
                        "Original_Status": str(status_s.at[idx]),
                        "Derived_Cell_Status": "Calculee_Couche_Derivee_Sur_Interpolee",
                        "Formula": "100 * Population_Urbaine / Population_Totale",
                        "Source_Value": round(float(rate_src.iloc[pos]), 4),
                        "Derived_Value": round(float(recalc_rounded[pos]), 4),
                        "Delta_pp": round(float(recalc_rounded[pos] - rate_src.iloc[pos]), 4),
                        "Population_Urbaine": float(pop_u.iloc[pos]),
                        "Population_Totale": float(pop_t.iloc[pos]),
                        "Method": "Recalcul arithmétique dérivé : 100 × Population_Urbaine / Population_Totale (arrondi 0,01 pp)",
                        "Reason": "AUD-002 : réconciliation du taux d'urbanisation avec Population_Totale interpolée linéairement (v1.1.0), sans modification du CSV brut.",
                    }
                )

        # Étape 2 : Intégration en couche dérivée (2024-09 uniquement, aucune extrapolation) des 9 populations
        # urbaines officielles vérifiées RGPH 2024 (HCP Population_légale!D179:D187) + calcul du taux d'urbanisation.
        if include_rgph2024_urban and {"Segment", "Zone"}.issubset(out.columns):
            from src.provenance import (
                _as_datetime_series,
                load_rgph2024_primary_reference,
                verify_cells_against_primary_reference,
            )

            ref_df = load_rgph2024_primary_reference()
            urb_ref = ref_df[ref_df["Indicateur"] == "Population_Urbaine"] if not ref_df.empty else pd.DataFrame()
            if not urb_ref.empty:
                pop_tot_verified, _ = verify_cells_against_primary_reference(out, "Population_Totale")
                dt_ym = _as_datetime_series(out).dt.strftime("%Y-%m").fillna("")
                segs_s = out["Segment"].fillna("").astype(str).str.strip()
                zones_s = out["Zone"].fillna("").astype(str).str.strip()

                urb_integrated = 0
                rate_calculated = 0
                for _, r in urb_ref.iterrows():
                    seg_r = str(r["Segment"]).strip()
                    zone_r = str(r["Zone"]).strip()
                    per_r = str(r["Periode"]).strip()
                    urb_val = float(r["Valeur_Officielle"])
                    cell_src = f"{r['Feuille_Excel']}!{r['Cellule_Source']}"
                    sha_short = str(r["Document_SHA256"])[:12]

                    row_match = (
                        (segs_s == seg_r)
                        & (zones_s == zone_r)
                        & (dt_ym == per_r)
                        & pop_tot_verified
                        & pd.to_numeric(out["Population_Urbaine"], errors="coerce").isna()
                    )
                    for idx in out.index[row_match]:
                        pt_val = float(pd.to_numeric(out.at[idx, "Population_Totale"], errors="coerce"))
                        if not (np.isfinite(pt_val) and pt_val > 0 and 0.0 <= urb_val <= pt_val):
                            continue
                        calc_rate = round(100.0 * urb_val / pt_val, 2)
                        out.at[idx, "Population_Urbaine"] = urb_val
                        out.at[idx, "Taux_Urbanisation_Pct"] = calc_rate
                        out.at[idx, "RGPH2024_Urban_Derived_Flag"] = True
                        urb_integrated += 1
                        rate_calculated += 1
                        changes.append(
                            {
                                "Date": per_r,
                                "Segment": seg_r,
                                "Zone": zone_r,
                                "Indicator": "Population_Urbaine",
                                "Original_Status": str(status_s.at[idx]),
                                "Derived_Cell_Status": "OFFICIELLE_PRIMAIRE_VERIFIEE",
                                "Formula": f"Observation primaire HCP ({cell_src}, sha256:{sha_short})",
                                "Source_Value": np.nan,
                                "Derived_Value": urb_val,
                                "Delta_pp": np.nan,
                                "Population_Urbaine": urb_val,
                                "Population_Totale": pt_val,
                                "Method": f"Intégration couche dérivée 2024-09 depuis référentiel primaire HCP RGPH 2024 ({cell_src})",
                                "Reason": "RGPH 2024 : population urbaine officielle vérifiée intégrée en couche dérivée uniquement (CSV brut intact, aucune extrapolation).",
                            }
                        )
                        changes.append(
                            {
                                "Date": per_r,
                                "Segment": seg_r,
                                "Zone": zone_r,
                                "Indicator": "Taux_Urbanisation_Pct",
                                "Original_Status": str(status_s.at[idx]),
                                "Derived_Cell_Status": "CALCULEE_SUR_REELLES",
                                "Formula": "100 * Population_Urbaine / Population_Totale",
                                "Source_Value": np.nan,
                                "Derived_Value": calc_rate,
                                "Delta_pp": np.nan,
                                "Population_Urbaine": urb_val,
                                "Population_Totale": pt_val,
                                "Method": "Calcul dérivé sur valeurs officielles vérifiées RGPH 2024 : 100 × Population_Urbaine / Population_Totale",
                                "Reason": "RGPH 2024 : taux d'urbanisation calculé distinct de l'observation officielle de population urbaine (2024-09 uniquement).",
                            }
                        )

                report["rgph2024_urban_cells_integrated"] = urb_integrated
                report["rgph2024_urbanization_rates_calculated"] = rate_calculated

        # Contrôle post-recalcul sur l'ensemble des couples complets (historiques + 9 lignes RGPH 2024)
        post_pop_u = pd.to_numeric(out["Population_Urbaine"], errors="coerce")
        post_rate = pd.to_numeric(out["Taux_Urbanisation_Pct"], errors="coerce")
        valid_post = post_pop_u.notna() & pop_t.notna() & post_rate.notna() & (pop_t > 0) & (post_pop_u <= pop_t)
        if valid_post.any():
            post_delta = np.abs(100.0 * post_pop_u[valid_post] / pop_t[valid_post] - post_rate[valid_post])
            report["urbanization_max_delta_after_pp"] = round(float(post_delta.max()), 6)

    if include_growth_helpers:
        out = compute_consistent_growth_columns(out)

    out.attrs["derived_layer_report"] = {k: v for k, v in report.items() if k != "changes"}
    return out, report


def _sha256_lf(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest().lower()


def _write_deterministic_csv_gz(df: pd.DataFrame, gz_path: Path) -> tuple[str, str]:
    """Écrit un CSV UTF-8 LF compressé en gzip déterministe (mtime=0) et retourne (sha256_lf, sha256_gz)."""
    csv_bytes = df.to_csv(index=False, lineterminator="\n").encode("utf-8")
    sha_lf = hashlib.sha256(csv_bytes).hexdigest().lower()
    with gz_path.open("wb") as raw_fh:
        with gzip.GzipFile(filename=gz_path.stem, mode="wb", fileobj=raw_fh, compresslevel=9, mtime=0) as gz_fh:
            gz_fh.write(csv_bytes)
    sha_gz = hashlib.sha256(gz_path.read_bytes()).hexdigest().lower()
    return sha_lf, sha_gz


def export_derived_analytical_artifacts(
    raw_csv_path: str | Path = "mobilite_casa_settat_final.csv",
    output_dir: str | Path = "data/derived",
    compress: bool = True,
) -> dict[str, Any]:
    """
    Génère la version dérivée analytique distincte, réversible et documentée dans `data/derived/` :
      - `mobilite_casa_settat_analytique.csv.gz` (ou `.csv` si `compress=False`, schéma exact 48 colonnes)
      - `derived_change_log.csv` (journal exhaustif avant/après des cellules recalculées)
      - `derived_provenance.csv` (provenance au niveau cellule dérivée)
      - `derived_manifest.json` (empreintes SHA-256 source + dérivée et contrôles).
    Ne modifie JAMAIS `raw_csv_path`.
    """
    raw_path = Path(raw_csv_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_df = pd.read_csv(raw_path, encoding="utf-8-sig", low_memory=False)
    orig_cols = list(raw_df.columns)
    derived_df, report = apply_derived_analytical_layer(raw_df, include_growth_helpers=False)

    if compress:
        csv_out = out_dir / "mobilite_casa_settat_analytique.csv.gz"
        derived_lf_sha, derived_gz_sha = _write_deterministic_csv_gz(derived_df[orig_cols], csv_out)
    else:
        csv_out = out_dir / "mobilite_casa_settat_analytique.csv"
        derived_df[orig_cols].to_csv(csv_out, index=False, encoding="utf-8", lineterminator="\n")
        derived_lf_sha = _sha256_lf(csv_out)
        derived_gz_sha = None

    chg_df = pd.DataFrame(report["changes"])
    chg_out = out_dir / "derived_change_log.csv"
    chg_df.to_csv(chg_out, index=False, encoding="utf-8", lineterminator="\n")

    prov_rows = [
        {
            "Date": r["Date"],
            "Segment": r["Segment"],
            "Zone": r["Zone"],
            "Indicator": r["Indicator"],
            "Source_Status": r["Original_Status"],
            "Derived_Cell_Status": r.get("Derived_Cell_Status", "Calculee_Couche_Derivee_Sur_Interpolee"),
            "Formula": r.get("Formula", "100 * Population_Urbaine / Population_Totale"),
            "Source_Value": r["Source_Value"],
            "Derived_Value": r["Derived_Value"],
        }
        for r in report["changes"]
    ]
    prov_out = out_dir / "derived_provenance.csv"
    pd.DataFrame(prov_rows).to_csv(prov_out, index=False, encoding="utf-8", lineterminator="\n")

    derived_meta: dict[str, Any] = {
        "path": str(csv_out).replace("\\", "/"),
        "rows": int(len(derived_df)),
        "columns": int(len(orig_cols)),
        "compression": "gzip" if compress else "none",
        "canonical_lf_sha256": derived_lf_sha,
        "reversible": True,
    }
    if derived_gz_sha is not None:
        derived_meta["gzip_sha256"] = derived_gz_sha

    manifest = {
        "layer_version": report["layer_version"],
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_csv": {
            "path": str(raw_path).replace("\\", "/"),
            "rows": int(len(raw_df)),
            "columns": int(len(orig_cols)),
            "canonical_lf_sha256": _sha256_lf(raw_path),
            "read_only_preserved": True,
        },
        "derived_csv": derived_meta,
        "summary": {k: v for k, v in report.items() if k != "changes"},
        "artifacts": {
            "change_log": str(chg_out).replace("\\", "/"),
            "provenance": str(prov_out).replace("\\", "/"),
        },
    }
    man_out = out_dir / "derived_manifest.json"
    man_out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest
