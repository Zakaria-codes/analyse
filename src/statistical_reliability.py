"""
Cadre de fiabilité statistique, analyse de sensibilité et incertitude (Block Bootstrap).

Trois modes d'analyse supportés :
  1. `official_only` : Observations réelles officielles et calculées sur réel.
  2. `official_and_mixed` : Officielles + Mixtes (bilans officiels désagrégés).
  3. `all_observations` : Toutes les observations (incluant interpolées et estimées).

Règle scientifique : un intervalle de confiance (y compris par block bootstrap)
mesure la variabilité d'échantillonnage et ne quantifie jamais l'incertitude de
spécification des données synthétiques/reconstruites.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.indicator_registry import (
    RELIABILITY_MODES,
    extract_clean_indicator_frame,
    get_indicator_spec,
)
from src.statistical_validation import detect_reconstructed_seasonality


def compute_reliability_profile(
    subset_df: pd.DataFrame,
    indicator_key: str | None = None,
    total_possible_rows: int | None = None,
) -> dict[str, Any]:
    """Calcule le profil complet de fiabilité, couverture et traçabilité d'un sous-ensemble."""
    if subset_df is None or subset_df.empty:
        return {
            "effective_n": 0,
            "n_valid": 0,
            "missing_pct": 100.0,
            "official_pct": 0.0,
            "mixed_pct": 0.0,
            "interpolated_pct": 0.0,
            "estimated_pct": 0.0,
            "temporal_coverage": "—",
            "period_str": "—",
            "geographic_coverage": "0 zone",
            "n_territories": 0,
            "n_segments": 0,
            "sources": [],
            "has_reconstructed_seasonality": False,
            "reliability_grade": "Insuffisante",
            "limitations": ["Aucune observation disponible pour les filtres actifs."],
        }

    n = int(len(subset_df))
    status_col = "_cell_status" if "_cell_status" in subset_df.columns else "Statut_Donnee"
    statuses = subset_df[status_col].fillna("Non renseigné").astype(str).str.strip()
    official_n = int(statuses.isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"]).sum())
    mixed_n = int((statuses == "Mixte_Reelle_Estimee").sum())
    interp_n = int((statuses == "Interpolee").sum())
    est_n = int(statuses.isin(["Estimee_Modele", "Estimee_Dans_Ligne_Officielle"]).sum())

    official_pct = round(official_n / n * 100.0, 1)
    mixed_pct = round(mixed_n / n * 100.0, 1)
    interp_pct = round(interp_n / n * 100.0, 1)
    est_pct = round(est_n / n * 100.0, 1)

    if total_possible_rows and total_possible_rows > 0:
        missing_pct = round(max(0.0, 1.0 - n / total_possible_rows) * 100.0, 1)
    else:
        missing_pct = 0.0

    # Couverture temporelle
    if "_date" in subset_df.columns and subset_df["_date"].notna().any():
        d0 = subset_df["_date"].min().strftime("%Y-%m")
        d1 = subset_df["_date"].max().strftime("%Y-%m")
        temporal_cov = f"{d0} → {d1}"
    elif "Annee" in subset_df.columns and subset_df["Annee"].notna().any():
        temporal_cov = f"{int(subset_df['Annee'].min())} → {int(subset_df['Annee'].max())}"
    else:
        temporal_cov = "—"

    n_zones = int(subset_df["Zone"].nunique()) if "Zone" in subset_df.columns else 0
    n_segs = int(subset_df["Segment"].nunique()) if "Segment" in subset_df.columns else 0
    geo_cov = f"{n_zones} zone(s)"
    sources = (
        sorted(subset_df["Source_Reference"].dropna().astype(str).unique().tolist())
        if "Source_Reference" in subset_df.columns
        else []
    )
    seas_audit = detect_reconstructed_seasonality(subset_df)

    # Indice synthétique transparent
    if official_pct >= 80.0:
        grade = "Élevée (majorité officielle directe)"
    elif (official_pct + mixed_pct) >= 70.0:
        grade = "Modérée à élevée (ancrée sur bilans officiels)"
    elif interp_pct >= 50.0:
        grade = "Intermédiaire (majorité interpolée)"
    else:
        grade = "Prudente (part importante estimée / modélisée)"

    limitations: list[str] = []
    if indicator_key:
        try:
            spec = get_indicator_spec(indicator_key)
            limitations.append(spec.statistical_limitations)
        except KeyError:
            pass
    if seas_audit["has_reconstructed_seasonality"]:
        limitations.append(
            f"{seas_audit['reconstructed_pct']:.1f} % des observations reposent sur une désagrégation, "
            "interpolation ou modélisation : les intervalles de confiance ne capturent pas l'erreur de modèle."
        )
    if n < 30:
        limitations.append(f"Effectif réduit (n = {n} < 30) : puissance statistique limitée.")

    return {
        "effective_n": n,
        "n_valid": n,
        "missing_pct": missing_pct,
        "official_pct": official_pct,
        "mixed_pct": mixed_pct,
        "interpolated_pct": interp_pct,
        "estimated_pct": est_pct,
        "temporal_coverage": temporal_cov,
        "period_str": temporal_cov,
        "geographic_coverage": geo_cov,
        "n_territories": n_zones,
        "n_segments": n_segs,
        "sources": sources,
        "has_reconstructed_seasonality": seas_audit["has_reconstructed_seasonality"],
        "reliability_grade": grade,
        "limitations": limitations,
    }


def moving_block_bootstrap_ci(
    values: np.ndarray | pd.Series,
    statistic_fn=np.mean,
    block_length: int | None = None,
    n_boot: int = 500,
    confidence: float = 0.95,
    seed: int = 42,
    dates: pd.Series | np.ndarray | None = None,
    groups: pd.Series | np.ndarray | None = None,
) -> dict[str, Any]:
    """
    Calcule un intervalle de confiance par Moving Block Bootstrap respectant les lacunes calendaires (MI-079, AUD-026) :
      - Sur un panel multi-territoires (dates + >1 groupe) : blocs de dates calendaires contiguës entières.
      - Sur une série univariée datée (`dates` fourni, même 1 seul territoire) : blocs calendaires contigus
        ne franchissant JAMAIS une lacune temporelle (ex. déc. 2017 → jan. 2020).
      - Sans dates : repli sur blocs positionnels standard.
    """
    val_s = pd.to_numeric(pd.Series(values), errors="coerce").replace([np.inf, -np.inf], np.nan)
    if dates is not None:
        panel_dict: dict[str, Any] = {
            "v": val_s.to_numpy(dtype=float),
            "d": pd.to_datetime(dates, errors="coerce").to_numpy(),
        }
        if groups is not None:
            panel_dict["g"] = pd.Series(groups).astype(str).to_numpy()
        else:
            panel_dict["g"] = np.full(len(val_s), "__single__", dtype=object)
        panel = pd.DataFrame(panel_dict).dropna(subset=["v", "d"])
        uniq_dates = np.sort(panel["d"].unique())
        n_groups = int(panel["g"].nunique())
        if len(uniq_dates) >= 6:
            n_t = len(uniq_dates)
            date_buckets = [panel.loc[panel["d"] == dt, "v"].to_numpy(dtype=float) for dt in uniq_dates]
            b_len = block_length if block_length is not None else max(2, min(12, int(round(n_t ** (1.0 / 3.0)))))
            b_len = min(b_len, n_t)
            ts_idx = pd.DatetimeIndex(uniq_dates)
            month_ord = (ts_idx.year * 12 + ts_idx.month).to_numpy(dtype=int)
            diffs_m = np.diff(month_ord)
            # Détecter automatiquement le pas calendaire natif (mensuel = 1, annuel = 12 si majorité à 12 mois)
            step_max = 12 if (len(diffs_m) > 0 and float(np.median(diffs_m)) == 12.0) else 1

            # AUD-026 : réduire b_len si nécessaire jusqu'à trouver des blocs strictement contigus (sans franchir de lacunes)
            valid_starts: list[int] = []
            while b_len >= 1:
                valid_starts = [
                    s for s in range(0, n_t - b_len + 1)
                    if b_len == 1 or bool(np.all(np.diff(month_ord[s : s + b_len]) <= step_max))
                ]
                if valid_starts:
                    break
                b_len -= 1
            if not valid_starts:
                b_len = 1
                valid_starts = list(range(n_t))

            valid_starts_arr = np.asarray(valid_starts, dtype=int)
            n_blocks_draw = int(np.ceil(n_t / b_len))
            rng = np.random.default_rng(seed)
            boot_stats = np.empty(n_boot, dtype=float)
            for i in range(n_boot):
                starts = rng.choice(valid_starts_arr, size=n_blocks_draw, replace=True)
                drawn_dates: list[np.ndarray] = []
                count_d = 0
                for s in starts:
                    for off in range(b_len):
                        if count_d >= n_t:
                            break
                        drawn_dates.append(date_buckets[int(s) + off])
                        count_d += 1
                sample = np.concatenate(drawn_dates)
                boot_stats[i] = float(statistic_fn(sample))
            alpha = 1.0 - confidence
            mode = "date_cluster_block" if n_groups > 1 else "univariate_calendar_block"
            had_gaps = bool(np.any(diffs_m > step_max)) if len(diffs_m) > 0 else False
            return {
                "valid": True,
                "estimate": float(statistic_fn(panel["v"].to_numpy(dtype=float))),
                "ci_low": float(np.quantile(boot_stats, alpha / 2.0)),
                "ci_high": float(np.quantile(boot_stats, 1.0 - alpha / 2.0)),
                "block_length": int(b_len),
                "n_boot": int(n_boot),
                "confidence": float(confidence),
                "resampling_mode": mode,
                "gap_aware": True,
                "had_calendar_gaps": had_gaps,
                "valid_block_starts": [int(s) for s in valid_starts],
                "note": (
                    f"Block bootstrap calendaire contigu ({b_len} périodes, {n_t} dates"
                    + (f" × {n_groups} territoires" if n_groups > 1 else "")
                    + f", {n_boot} rééchantillonnages"
                    + (", sans franchissement de lacunes" if had_gaps else "")
                    + ")."
                ),
            }

    arr = np.asarray(val_s.dropna(), dtype=float)
    n = len(arr)
    if n < 6:
        return {
            "valid": False,
            "estimate": float(statistic_fn(arr)) if n > 0 else np.nan,
            "ci_low": np.nan,
            "ci_high": np.nan,
            "block_length": 0,
            "note": "Effectif insuffisant (n < 6) pour un block bootstrap fiable.",
        }

    # Règle heuristique classique l ≈ round(n^(1/3)) bornée entre 2 et 12
    b_len = block_length if block_length is not None else max(2, min(12, int(round(n ** (1.0 / 3.0)))))
    b_len = min(b_len, n)
    n_blocks_avail = n - b_len + 1
    n_blocks_draw = int(np.ceil(n / b_len))

    rng = np.random.default_rng(seed)
    boot_stats = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        starts = rng.integers(0, n_blocks_avail, size=n_blocks_draw)
        sample = np.concatenate([arr[s : s + b_len] for s in starts])[:n]
        boot_stats[i] = float(statistic_fn(sample))

    alpha = 1.0 - confidence
    ci_low = float(np.quantile(boot_stats, alpha / 2.0))
    ci_high = float(np.quantile(boot_stats, 1.0 - alpha / 2.0))
    return {
        "valid": True,
        "estimate": float(statistic_fn(arr)),
        "ci_low": ci_low,
        "ci_high": ci_high,
        "block_length": int(b_len),
        "n_boot": int(n_boot),
        "confidence": float(confidence),
        "resampling_mode": "univariate_block",
        "note": (
            f"Block bootstrap mobile (taille de bloc = {b_len} mois, {n_boot} rééchantillonnages) "
            "tenant compte de la dépendance temporelle locale ; ne mesure pas l'incertitude des données synthétiques."
        ),
    }


def compare_reliability_modes_sensitivity(
    df: pd.DataFrame,
    indicator_key: str,
    segments: list[str] | None = None,
    zones: list[str] | None = None,
    year_range: tuple[int, int] | None = None,
    months: list[int] | None = None,
    min_official_obs: int = 12,
    min_overlap_ratio: float = 0.10,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Compare les résultats clés (effectif, période couverte, moyenne, médiane, écart-type,
    IC block bootstrap) entre les 3 modes de fiabilité.

    Garde-fous scientifiques (Phase 5) :
      - Exige une taille d'échantillon officielle minimale (`min_official_obs`, ajustée à min 6 si
        la série complète compte < 24 observations) ET un recouvrement temporel comparable
        (`overlap_ratio >= min_overlap_ratio`) avant de prononcer un verdict de sensibilité.
      - Évite qu'un seul mois de lancement (ex. déc. 2012 Tramway vs 157 mois incluant T2/T3/T4)
        ne produise un faux verdict scientifique « Sensibilité élevée : 394,1 % ».
    """
    rows = []
    estimates: dict[str, float] = {}
    counts: dict[str, int] = {}
    periods: dict[str, str] = {}
    date_sets: dict[str, set[pd.Timestamp]] = {}

    for mode_key, mode_meta in RELIABILITY_MODES.items():
        sub = extract_clean_indicator_frame(
            df,
            indicator_key=indicator_key,
            reliability_mode=mode_key,
            segments=segments,
            zones=zones,
            year_range=year_range,
            months=months,
        )
        n = int(len(sub))
        counts[mode_key] = n
        if n == 0:
            periods[mode_key] = "—"
            date_sets[mode_key] = set()
            rows.append(
                {
                    "Mode de fiabilité": mode_meta["short_label"],
                    "Effectif (n)": 0,
                    "Période couverte": "—",
                    "Moyenne": np.nan,
                    "Médiane": np.nan,
                    "Écart-type": np.nan,
                    "IC 95 % inf (Bootstrap)": np.nan,
                    "IC 95 % sup (Bootstrap)": np.nan,
                    "Part officielle (%)": 0.0,
                }
            )
            continue

        vals = sub["_value"].to_numpy(dtype=float)
        mean_v = float(np.mean(vals))
        med_v = float(np.median(vals))
        std_v = float(np.std(vals, ddof=1)) if n > 1 else 0.0
        bci = moving_block_bootstrap_ci(
            vals,
            statistic_fn=np.mean,
            n_boot=300,
            dates=sub["_date"] if "_date" in sub.columns else None,
            groups=sub["territory_id"] if "territory_id" in sub.columns else None,
        )
        prof = compute_reliability_profile(sub, indicator_key=indicator_key)
        estimates[mode_key] = mean_v
        periods[mode_key] = prof["period_str"]
        if "_date" in sub.columns:
            date_sets[mode_key] = set(pd.to_datetime(sub["_date"], errors="coerce").dropna().tolist())
        else:
            date_sets[mode_key] = set()

        rows.append(
            {
                "Mode de fiabilité": mode_meta["short_label"],
                "Effectif (n)": n,
                "Période couverte": prof["period_str"],
                "Moyenne": round(mean_v, 2),
                "Médiane": round(med_v, 2),
                "Écart-type": round(std_v, 2),
                "IC 95 % inf (Bootstrap)": round(bci["ci_low"], 2) if bci["valid"] else np.nan,
                "IC 95 % sup (Bootstrap)": round(bci["ci_high"], 2) if bci["valid"] else np.nan,
                "Part officielle (%)": prof["official_pct"],
            }
        )

    all_mean = estimates.get("all_observations")
    off_mean = estimates.get("official_only")
    mix_mean = estimates.get("official_and_mixed")
    n_all = counts.get("all_observations", 0)
    n_off = counts.get("official_only", 0)
    n_all_dates = len(date_sets.get("all_observations", set()))
    overlap_dates = len(date_sets.get("all_observations", set()) & date_sets.get("official_only", set()))
    overlap_ratio = (overlap_dates / n_all_dates) if n_all_dates > 0 else (n_off / max(1, n_all))

    rel_diff_off = (
        abs(all_mean - off_mean) / abs(off_mean) * 100.0
        if (all_mean is not None and off_mean is not None and off_mean != 0)
        else None
    )
    rel_diff_mix = (
        abs(all_mean - mix_mean) / abs(mix_mean) * 100.0
        if (all_mean is not None and mix_mean is not None and mix_mean != 0)
        else None
    )

    eff_min_off = min(min_official_obs, max(6, n_all // 2)) if n_all > 0 else min_official_obs
    insufficient_sample = 0 < n_off < eff_min_off
    non_comparable_periods = (n_off > 0 and n_all > n_off and overlap_ratio < min_overlap_ratio)

    def _fmt_m(v: float | None) -> str:
        return "—" if v is None else f"{v:,.1f}".replace(",", " ")

    is_conclusive = True
    comparability_status = "comparable"

    if off_mean is None or n_off == 0:
        sensitivity_verdict = (
            "Comparaison non concluante — observations officielles insuffisantes ou périodes non comparables. "
            "Aucune observation déclarée officielle directe sur ce périmètre (n = 0) : les résultats reposent "
            "intégralement sur des données mixtes, interpolées ou modélisées."
        )
        is_sensitive = True
        is_conclusive = False
        comparability_status = "no_official_data"
    elif insufficient_sample or non_comparable_periods:
        reasons = []
        if insufficient_sample:
            reasons.append(f"effectif officiel trop faible (n = {n_off} < {eff_min_off})")
        if non_comparable_periods:
            reasons.append(
                f"recouvrement temporel trop restreint ({overlap_dates}/{max(1, n_all_dates)} mois, "
                f"soit {overlap_ratio * 100.0:.1f} %)"
            )
        diff_clause = (
            f" L'écart arithmétique brut ({rel_diff_off:.1f} %) entre la moyenne directe ({_fmt_m(off_mean)} sur {periods['official_only']}) "
            f"et la moyenne complète ({_fmt_m(all_mean)} sur {periods['all_observations']}) confond ancienneté du réseau, "
            "extensions structurelles et période couverte ; il ne mesure pas isolément le biais d'imputation."
            if rel_diff_off is not None
            else ""
        )
        sensitivity_verdict = (
            "Comparaison non concluante — observations officielles insuffisantes ou périodes non comparables "
            f"({'; '.join(reasons)}).{diff_clause}"
        )
        is_sensitive = False
        is_conclusive = False
        comparability_status = "insufficient_or_non_comparable"
    elif rel_diff_off is not None and rel_diff_off > 15.0:
        sensitivity_verdict = (
            f"Sensibilité élevée : écart relatif de {rel_diff_off:.1f} % entre les observations directes "
            f"(n = {n_off}, {periods['official_only']}, moy. {_fmt_m(off_mean)}) et l'ensemble complet "
            f"(n = {n_all}, {periods['all_observations']}, moy. {_fmt_m(all_mean)})."
        )
        is_sensitive = True
    elif rel_diff_off is not None and rel_diff_off > 5.0:
        sensitivity_verdict = (
            f"Sensibilité modérée : écart relatif de {rel_diff_off:.1f} % entre le périmètre direct "
            f"(n = {n_off}, {periods['official_only']}) et la base complète (n = {n_all}, {periods['all_observations']})."
        )
        is_sensitive = False
    else:
        sensitivity_verdict = (
            "Résultats stables entre les observations directes et la base complète "
            f"(écart relatif : {rel_diff_off:.1f} %, n direct = {n_off} / n complet = {n_all})."
            if rel_diff_off is not None
            else "Comparaison partielle uniquement."
        )
        is_sensitive = False

    return pd.DataFrame(rows), {
        "relative_diff_official_vs_all_pct": round(rel_diff_off, 2) if rel_diff_off is not None else None,
        "relative_diff_mixed_vs_all_pct": round(rel_diff_mix, 2) if rel_diff_mix is not None else None,
        "n_official": n_off,
        "n_all": n_all,
        "official_period": periods.get("official_only", "—"),
        "all_period": periods.get("all_observations", "—"),
        "temporal_overlap_ratio": round(float(overlap_ratio), 4),
        "is_conclusive": is_conclusive,
        "comparability_status": comparability_status,
        "is_sensitive": is_sensitive,
        "verdict_fr": sensitivity_verdict,
    }
