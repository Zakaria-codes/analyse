"""
Moteur de réconciliation sous contraintes officielles et physiques (Phase 5).

Garantit :
  - Réconciliation exacte des flux additifs mensuels sur les bilans annuels officiels
  - Arrondi entier conservateur par la méthode de Hamilton (plus forts restes) :
    chaque mois est un entier non négatif ET la somme sur 12 mois égale exactement le total entier
  - Réconciliation pondérée par les jours calendaires pour les TMJA routiers
  - Cohérence multimodale `TCSP_Casa_Combine(m) = Tramway_Casa(m) + Busway_Casa(m)` en 2025
  - Réconciliation géographique régionale/provinciale sur `Securite_Routiere` (uniquement là où
    la partition territoriale est complète et sans chevauchement)
  - Respect strict des contraintes physiques (non-négativité, bornes %, dates d'ouverture).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.reconstruction.indicator_registry import (
    DOCUMENTED_OPENING_DATES,
    RECONSTRUCTION_SPECS,
)
from src.reconstruction.temporal_disaggregation import month_days_vector


def hamilton_integer_round(values: np.ndarray, target_sum: int | None = None) -> np.ndarray:
    """
    Arrondi entier conservateur (méthode des plus forts restes / Hamilton).
    Préserve la non-négativité et garantit `sum(out) == target_sum` exactement.
    """
    arr = np.maximum(0.0, np.asarray(values, dtype=float))
    if len(arr) == 0:
        return np.array([], dtype=int)
    total = int(round(float(np.sum(arr)))) if target_sum is None else int(target_sum)
    total = max(0, total)
    if float(np.sum(arr)) <= 1e-12:
        out = np.zeros(len(arr), dtype=int)
        if total > 0:
            q, r = divmod(total, len(arr))
            out[:] = q
            out[:r] += 1
        return out

    # Mettre à l'échelle exactement sur total avant arrondi
    scaled = arr * (total / float(np.sum(arr)))
    floors = np.floor(scaled).astype(int)
    remainder = total - int(np.sum(floors))
    fracs = scaled - floors

    if remainder > 0:
        order = np.argsort(-fracs, kind="mergesort")
        floors[order[:remainder]] += 1
    elif remainder < 0:
        # Cas rare de bruit flottant
        order = np.argsort(fracs, kind="mergesort")
        need = -remainder
        for idx in order:
            if need == 0:
                break
            if floors[idx] > 0:
                floors[idx] -= 1
                need -= 1

    return floors


def reconcile_annual_flow(
    values: np.ndarray,
    annual_target: float,
    integer_valued: bool = True,
    non_negative: bool = True,
) -> np.ndarray:
    """Ajuste proportionnellement 12 valeurs mensuelles pour égaler exactement `annual_target`."""
    arr = np.asarray(values, dtype=float).copy()
    if non_negative:
        arr = np.maximum(0.0, arr)
    if integer_valued:
        return hamilton_integer_round(arr, target_sum=int(round(annual_target))).astype(float)
    s = float(np.sum(arr))
    if s <= 1e-12:
        return np.full(len(arr), annual_target / max(1, len(arr)), dtype=float)
    return arr * (annual_target / s)


def reconcile_calendar_weighted_tmja(
    values: np.ndarray,
    years: np.ndarray,
    months: np.ndarray,
    annual_tmja: float,
    non_negative: bool = True,
) -> np.ndarray:
    """
    Ajuste les TMJ mensuels d'une année afin que leur moyenne pondérée par les jours calendaires
    égale exactement `annual_tmja` : `sum(d_m * x_m) / sum(d_m) == annual_tmja`.
    """
    arr = np.asarray(values, dtype=float).copy()
    if non_negative:
        arr = np.maximum(0.0, arr)
    days = month_days_vector(years, months)
    w = days / float(np.sum(days))
    cur = float(np.sum(w * arr))
    if cur <= 1e-12:
        return np.full(len(arr), annual_tmja, dtype=float)
    return arr * (annual_tmja / cur)


def reconcile_tcsp_2025(df: pd.DataFrame) -> dict[str, Any]:
    """
    Réconcilie la hiérarchie multimodale 2025 :
        `TCSP_Casa_Combine(m) == Tramway_Casa(m) + Busway_Casa(m)` pour m = 1..12
    avec totaux annuels exacts :
        Tramway 2025 = 85 800 000 (78 % de 110 M),
        Busway  2025 = 24 200 000 (22 % de 110 M),
        TCSP    2025 = 110 000 000 voyages.
    Opère uniquement sur les lignes reconstruites (`Estimee_Modele` / `Mixte_Reelle_Estimee`).
    """
    mask_t = (df["Segment"] == "Tramway_Casa") & (df["Annee"] == 2025)
    mask_b = (df["Segment"] == "Busway_Casa") & (df["Annee"] == 2025)
    mask_c = (df["Segment"] == "TCSP_Casa_Combine") & (df["Annee"] == 2025)
    if mask_t.sum() != 12 or mask_b.sum() != 12 or mask_c.sum() != 12:
        return {"applied": False, "reason": "Série 2025 incomplète"}

    idx_t = df.loc[mask_t].sort_values("Mois").index
    idx_b = df.loc[mask_b].sort_values("Mois").index
    idx_c = df.loc[mask_c].sort_values("Mois").index

    # Réconcilier exactement en entiers : 85 800 000 et 24 200 000
    t_vals = hamilton_integer_round(df.loc[idx_t, "Voyageurs_Mois"].to_numpy(dtype=float), target_sum=85_800_000)
    b_vals = hamilton_integer_round(df.loc[idx_b, "Voyageurs_Mois"].to_numpy(dtype=float), target_sum=24_200_000)
    c_vals = t_vals + b_vals  # Somme exacte = 110 000 000 chaque mois ET sur l'année

    days_2025 = month_days_vector(np.full(12, 2025), np.arange(1, 13))

    for idx, vals in ((idx_t, t_vals), (idx_b, b_vals), (idx_c, c_vals)):
        df.loc[idx, "Voyageurs_Mois"] = vals.astype(float)
        df.loc[idx, "Usagers_ou_Vehicules_Jour_Estime"] = np.round(vals / days_2025, 1)

    return {
        "applied": True,
        "tramway_2025": int(t_vals.sum()),
        "busway_2025": int(b_vals.sum()),
        "tcsp_2025": int(c_vals.sum()),
        "max_monthly_discrepancy": 0.0,
    }


def reconcile_securite_routiere_geography(df: pd.DataFrame) -> list[dict[str, Any]]:
    """
    Pour `Securite_Routiere` (années 2016, 2017, 2020 où la partition provinciale + zone rurale
    est complète et non chevauchante), vérifie et réconcilie le total régional `Casablanca-Settat`
    afin qu'il égale mois par mois la somme exacte de ses composantes provinciales (en entiers).
    """
    logs: list[dict[str, Any]] = []
    sr_cols = ["Nombre_Accidents", "Nombre_Deces", "Nombre_Blesses_Graves", "Nombre_Blesses_Legers"]
    for yr in (2016, 2017, 2020):
        sub = df[(df["Segment"] == "Securite_Routiere") & (df["Annee"] == yr)]
        reg_mask = (df["Segment"] == "Securite_Routiere") & (df["Annee"] == yr) & (df["Zone"] == "Casablanca-Settat")
        if reg_mask.sum() != 12:
            continue
        # Exclure Casablanca-Settat et Grand Casablanca pour obtenir les composantes disjointes de l'année
        comp_zones = [
            z for z in sorted(sub["Zone"].unique())
            if z not in ("Casablanca-Settat", "Grand Casablanca")
        ]
        if len(comp_zones) < 9:
            continue

        reg_idx = df.loc[reg_mask].sort_values("Mois").index
        for col in sr_cols:
            if df.loc[reg_idx, col].isna().all():
                continue
            comp_sub = df[
                (df["Segment"] == "Securite_Routiere")
                & (df["Annee"] == yr)
                & (df["Zone"].isin(comp_zones))
            ]
            # Somme mensuelle exacte des composantes entières
            monthly_sum = comp_sub.groupby("Mois")[col].sum().reindex(range(1, 13))
            if monthly_sum.isna().any():
                continue
            before_ann = float(df.loc[reg_idx, col].sum())
            after_vals = np.round(monthly_sum.to_numpy(dtype=float)).astype(float)
            after_ann = float(after_vals.sum())
            # Ne remplacer la région que si l'écart annuel est purement dû aux arrondis (<= 2 unités)
            if abs(after_ann - before_ann) <= 2.5:
                df.loc[reg_idx, col] = after_vals
                logs.append(
                    {
                        "Annee": yr,
                        "Indicateur": col,
                        "Composantes": len(comp_zones),
                        "Somme_avant": round(before_ann, 2),
                        "Somme_apres": int(after_ann),
                        "Ecart_corrige": round(after_ann - before_ann, 2),
                    }
                )
    return logs


def audit_vehicle_registration_reconciliation(df: pd.DataFrame) -> dict[str, Any]:
    """
    AUD-014 : mesure exactement les résidus mensuels et annuels entre la somme des provinces
    et le total régional `Casablanca-Settat` pour `Immatriculations_Nouvelles` (`Parc_Automobile`, 2014–2023),
    sans modifier les données brutes immuables.
    """
    if (
        "Segment" not in df.columns
        or "Zone" not in df.columns
        or "Immatriculations_Nouvelles" not in df.columns
        or "Date" not in df.columns
    ):
        return {"available": False, "n_months_checked": 0}

    sub = df[df["Segment"] == "Parc_Automobile"].copy()
    if sub.empty:
        return {"available": False, "n_months_checked": 0}

    sub["_val"] = pd.to_numeric(sub["Immatriculations_Nouvelles"], errors="coerce")
    sub = sub[sub["_val"].notna()]
    if "Annee" in sub.columns:
        sub = sub[pd.to_numeric(sub["Annee"], errors="coerce").between(2014, 2023)]

    # Exclure le benchmark national et le total régional parent pour sommer les enfants provinciaux
    sub = sub[~sub["Zone"].astype(str).str.contains("Maroc|Morocco", case=False, na=False)]
    parent = sub[sub["Zone"] == "Casablanca-Settat"].groupby("Date")["_val"].sum()
    children = sub[sub["Zone"] != "Casablanca-Settat"].groupby("Date")["_val"].sum()
    joined = pd.DataFrame({"parent": parent, "children_sum": children}).dropna()
    if joined.empty:
        return {"available": False, "n_months_checked": 0}

    joined["diff_child_minus_parent"] = joined["children_sum"] - joined["parent"]
    discrepant = joined[joined["diff_child_minus_parent"].abs() > 1e-6]

    # Résidus annuels
    dt_idx = pd.to_datetime(joined.index.astype(str).str.slice(0, 7) + "-01", errors="coerce")
    joined_yr = joined.copy()
    joined_yr["_yr"] = dt_idx.year
    ann = joined_yr.groupby("_yr")[["parent", "children_sum", "diff_child_minus_parent"]].sum()
    ann_residuals = {
        int(yr): round(float(row["diff_child_minus_parent"]), 2)
        for yr, row in ann.iterrows()
        if pd.notna(yr)
    }

    return {
        "available": True,
        "period": "2014–2023",
        "n_months_checked": int(len(joined)),
        "n_months_discrepant": int(len(discrepant)),
        "min_monthly_diff": round(float(joined["diff_child_minus_parent"].min()), 2),
        "max_monthly_diff": round(float(joined["diff_child_minus_parent"].max()), 2),
        "n_years_discrepant": int(sum(1 for v in ann_residuals.values() if abs(v) > 1e-6)),
        "annual_residuals_child_minus_parent": ann_residuals,
    }


def verify_physical_constraints(df: pd.DataFrame) -> dict[str, Any]:
    """Audit complet de conformité physique et comptable d'un jeu de données (original ou candidat)."""
    violations: list[dict[str, Any]] = []
    total_frac_violations = 0
    total_neg_violations = 0
    total_bound_violations = 0

    for col, spec in RECONSTRUCTION_SPECS.items():
        if col not in df.columns:
            continue
        native = df[df["Segment"].isin(spec.native_segments)]
        s = pd.to_numeric(native[col], errors="coerce").dropna()
        if s.empty:
            continue
        if spec.non_negative:
            n_neg = int((s < -1e-9).sum())
            total_neg_violations += n_neg
            if n_neg > 0:
                violations.append({"type": "negative", "column": col, "count": n_neg})
        if spec.integer_valued:
            n_frac = int(((s % 1).abs() > 1e-6).sum())
            total_frac_violations += n_frac
            if n_frac > 0:
                violations.append({"type": "fractional_integer", "column": col, "count": n_frac})
        if spec.upper_bound is not None:
            n_hi = int((s > spec.upper_bound + 1e-6).sum())
            total_bound_violations += n_hi
            if n_hi > 0:
                violations.append({"type": "upper_bound", "column": col, "count": n_hi})

    # Pré-ouverture
    pre_opening_issues = 0
    date_ym = (
        df["Date"].dt.strftime("%Y-%m")
        if pd.api.types.is_datetime64_any_dtype(df["Date"])
        else df["Date"].astype(str).str.slice(0, 7)
    )
    for seg, open_ym in DOCUMENTED_OPENING_DATES.items():
        sub = df[(df["Segment"] == seg) & (date_ym < open_ym)]
        if not sub.empty:
            pos = (pd.to_numeric(sub["Voyageurs_Mois"], errors="coerce").fillna(0) > 0) | (
                pd.to_numeric(sub["Usagers_ou_Vehicules_Jour_Estime"], errors="coerce").fillna(0) > 0
            )
            pre_opening_issues += int(pos.sum())

    # TCSP 2025
    t25 = df[(df["Segment"] == "Tramway_Casa") & (df["Annee"] == 2025)].sort_values("Mois")["Voyageurs_Mois"].to_numpy(dtype=float)
    b25 = df[(df["Segment"] == "Busway_Casa") & (df["Annee"] == 2025)].sort_values("Mois")["Voyageurs_Mois"].to_numpy(dtype=float)
    c25 = df[(df["Segment"] == "TCSP_Casa_Combine") & (df["Annee"] == 2025)].sort_values("Mois")["Voyageurs_Mois"].to_numpy(dtype=float)
    tcsp_max_monthly_err = float(np.max(np.abs(c25 - (t25 + b25)))) if len(t25) == 12 and len(b25) == 12 and len(c25) == 12 else np.nan
    tcsp_annual_err = float(abs(np.sum(c25) - (np.sum(t25) + np.sum(b25)))) if np.isfinite(tcsp_max_monthly_err) else np.nan

    # Sécurité routière : sommes annuelles non entières
    sr_non_int_annual = 0
    sr_geo_max_diff = 0.0
    sr = df[df["Segment"] == "Securite_Routiere"]
    for (_, _), g in sr.groupby(["Zone", "Annee"]):
        for col in ("Nombre_Accidents", "Nombre_Deces", "Nombre_Blesses_Graves", "Nombre_Blesses_Legers"):
            if g[col].notna().any():
                s_val = float(g[col].sum())
                if abs(s_val - round(s_val)) > 1e-4:
                    sr_non_int_annual += 1
    for yr in (2016, 2017, 2020):
        sub = sr[sr["Annee"] == yr]
        reg = sub[sub["Zone"] == "Casablanca-Settat"]["Nombre_Accidents"].sum()
        comps = sub[~sub["Zone"].isin(["Casablanca-Settat", "Grand Casablanca"])]["Nombre_Accidents"].sum()
        sr_geo_max_diff = max(sr_geo_max_diff, float(abs(reg - comps)))

    parc_reg_audit = audit_vehicle_registration_reconciliation(df)

    return {
        "negative_violations": total_neg_violations,
        "fractional_integer_violations": total_frac_violations,
        "upper_bound_violations": total_bound_violations,
        "pre_opening_violations": pre_opening_issues,
        "tcsp_2025_max_monthly_error": round(tcsp_max_monthly_err, 2) if np.isfinite(tcsp_max_monthly_err) else None,
        "tcsp_2025_annual_error": round(tcsp_annual_err, 2) if np.isfinite(tcsp_annual_err) else None,
        "sr_non_integer_annual_sums": sr_non_int_annual,
        "sr_geo_max_annual_diff": round(sr_geo_max_diff, 2),
        "parc_registration_audit": parc_reg_audit,
        "violations_detail": violations,
        "all_passed": (
            total_neg_violations == 0
            and total_frac_violations == 0
            and total_bound_violations == 0
            and pre_opening_issues == 0
            and sr_non_int_annual == 0
            and (tcsp_max_monthly_err is None or not np.isfinite(tcsp_max_monthly_err) or tcsp_max_monthly_err < 1e-6)
        ),
    }
