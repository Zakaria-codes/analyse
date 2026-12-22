"""
Générateur dynamique d'insights statistiques — Mobility Insights Casablanca–Settat.

Produit des conclusions statistiques factuelles en français strictement fondées sur des calculs
réels effectués sur le dataset filtré :
  - Relations observées les plus fortes (brutes vs différenciées)
  - Plus grands changements historiques (CAGR, croissance cumulée)
  - Réseaux les plus volatils vs indicateurs les plus stables
  - Motifs saisonniers notables (avec distinction officiel direct vs reconstruit)
  - Ruptures structurelles majeures
  - Valeurs statistiques atypiques (outliers IQR / MAD)
  - Écarts majeurs entre territoires comparables (9 provinces canoniques)
  - Sensibilité des résultats à l'exclusion des données reconstruites / estimées.

Aucune conclusion non étayée par les données n'est générée.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.correlation_analysis import (
    build_aligned_indicator_panel,
    compute_raw_vs_detrended_correlation,
)
from src.descriptive_statistics import (
    analyze_extremes_and_tukey_anomalies,
    compute_descriptive_summary,
    format_extremes_and_tukey_summary_fr,
)
from src.indicator_registry import (
    COMPOSITE_SEGMENTS,
    NATIONAL_BENCHMARK_SEGMENTS,
    NATIONAL_ZONES,
    RELIABILITY_MODES,
    classify_cell_provenance,
    extract_clean_indicator_frame,
    get_indicator_spec,
)
from src.seasonality_analysis import compute_seasonality_profile
from src.statistical_reliability import (
    compare_reliability_modes_sensitivity,
    compute_reliability_profile,
)
from src.time_series_analysis import (
    compute_time_series_metrics,
    detect_structural_breaks,
    prepare_regular_time_series,
)
from ui.data_context import MODE_NAMES


def _seg_label(seg: str) -> str:
    return MODE_NAMES.get(seg, seg)


@dataclass
class StatisticalInsight:
    category: str
    title: str
    finding_fr: str
    indicator: str
    scope: str
    period: str
    reliability_note: str
    severity: str = "info"  # info | warning | highlight


def analyze_filtered_indicator_extremes(
    df: pd.DataFrame,
    indicator_key: str = "saturation_rate",
    *,
    reliability_mode: str = "all_observations",
    segments: list[str] | None = None,
    zones: list[str] | None = None,
    year_range: tuple[int, int] | None = None,
    months: list[int] | None = None,
    exclude_national: bool = True,
) -> dict[str, object]:
    """
    Prépare le sous-ensemble natif filtré d'un indicateur en conservant le décompte exact
    des valeurs manquantes et des zéros structurels pré-ouverture, puis délègue au moteur
    centralisé `analyze_extremes_and_tukey_anomalies()`.
    Respecte strictement tous les filtres actifs sans réintroduire d'observation extérieure.
    """
    spec = get_indicator_spec(indicator_key)
    if df is None or df.empty or spec.column not in df.columns:
        return analyze_extremes_and_tukey_anomalies(
            pd.DataFrame(),
            value_col=spec.column,
            unit=spec.unit,
            indicator_label=spec.label_fr,
            segment_labels=MODE_NAMES,
        )

    work = df.copy()
    work["Segment"] = work["Segment"].fillna("").astype(str).str.strip()
    work["Zone"] = work["Zone"].fillna("").astype(str).str.strip() if "Zone" in work.columns else ""
    work["Statut_Donnee"] = work["Statut_Donnee"].fillna("Non renseigné").astype(str).str.strip() if "Statut_Donnee" in work.columns else "Non renseigné"

    work = work[work["Segment"].isin(spec.native_segments)]
    work = work[~work["Segment"].isin(COMPOSITE_SEGMENTS)]
    if exclude_national:
        work = work[~work["Segment"].isin(NATIONAL_BENCHMARK_SEGMENTS) & ~work["Zone"].isin(NATIONAL_ZONES)]
    if segments:
        work = work[work["Segment"].isin(segments)]
    if zones:
        work = work[work["Zone"].isin(zones)]
    if year_range is not None and "Annee" in work.columns:
        work = work[pd.to_numeric(work["Annee"], errors="coerce").between(year_range[0], year_range[1])]
    if months and "Mois" in work.columns:
        work = work[pd.to_numeric(work["Mois"], errors="coerce").isin(months)]

    if work.empty:
        return analyze_extremes_and_tukey_anomalies(
            work,
            value_col=spec.column,
            unit=spec.unit,
            indicator_label=spec.label_fr,
            segment_labels=MODE_NAMES,
        )

    # Normalisation Date
    if "Date" in work.columns:
        if not pd.api.types.is_datetime64_any_dtype(work["Date"]):
            dt = pd.to_datetime(work["Date"].astype(str).str.strip(), format="%Y-%m", errors="coerce")
            if dt.isna().any():
                dt = dt.fillna(pd.to_datetime(work["Date"], errors="coerce"))
            work["_date"] = dt
        else:
            work["_date"] = work["Date"]
    else:
        work["_date"] = pd.NaT

    # Provenance au niveau cellule avant filtrage de fiabilité (conserve les zéros structurels pour traçabilité)
    work["_cell_status"] = classify_cell_provenance(work, spec.column, spec.native_segments)
    allowed_statuses = set(RELIABILITY_MODES.get(reliability_mode, RELIABILITY_MODES["all_observations"])["statuses"])
    if spec.exclude_preopening_zeros:
        allowed_statuses = allowed_statuses | {"Zero_Structurel_Pre_Ouverture"}
    # Conserver les cellules manquantes du périmètre natif pour les comptabiliser en n_missing
    raw_num = pd.to_numeric(work[spec.column], errors="coerce").replace([np.inf, -np.inf], np.nan)
    keep_mask = work["_cell_status"].isin(allowed_statuses) | raw_num.isna()
    work = work[keep_mask].copy()

    return analyze_extremes_and_tukey_anomalies(
        work,
        value_col=spec.column,
        date_col="_date",
        segment_col="Segment",
        zone_col="Zone",
        raw_column=spec.column if spec.exclude_preopening_zeros else None,
        native_segments=spec.native_segments if spec.exclude_preopening_zeros else None,
        unit=spec.unit,
        indicator_label=spec.label_fr,
        segment_labels=MODE_NAMES,
    )


def generate_automated_statistical_insights(
    df: pd.DataFrame,
    reliability_mode: str = "all_observations",
    year_range: tuple[int, int] | None = None,
    segments: list[str] | None = None,
    zones: list[str] | None = None,
    months: list[int] | None = None,
) -> list[StatisticalInsight]:
    """
    Exécute un balayage analytique reproductible et retourne une liste d'insights statistiques
    strictement chiffrés, accompagnés de leur périmètre, période et limites de fiabilité.
    """
    if df is None or df.empty:
        return []

    work_df = df.copy()
    if segments and "Segment" in work_df.columns:
        work_df = work_df[work_df["Segment"].isin(segments)]
    if zones and "Zone" in work_df.columns:
        work_df = work_df[work_df["Zone"].isin(zones)]
    if months and "Mois" in work_df.columns:
        work_df = work_df[pd.to_numeric(work_df["Mois"], errors="coerce").isin(months)]
    if work_df.empty:
        return []
    df = work_df

    insights: list[StatisticalInsight] = []

    # 1. Volatilité et stabilité des réseaux de transport public (fréquentation mensuelle)
    vol_records = []
    growth_records = []
    for seg in ["Tramway_Casa", "Busway_Casa", "Bus_Casa", "Taxi_Casa", "TNR_Casa_Settat"]:
        clean = extract_clean_indicator_frame(
            df,
            indicator_key="monthly_passengers",
            reliability_mode=reliability_mode,
            segments=[seg],
            year_range=year_range,
        )
        if len(clean) < 12:
            continue
        desc = compute_descriptive_summary(clean["_value"], stock_or_flow="flux", unit="voyageurs/mois")
        rel = compute_reliability_profile(clean)
        ts_prep = prepare_regular_time_series(clean, "monthly_passengers", frequency="MS")
        ts_met = compute_time_series_metrics(ts_prep["series_df"], frequency="MS")
        kpis = ts_met["kpis"]
        if desc["cv_pct"] is not None:
            vol_records.append((seg, desc["cv_pct"], len(clean), rel["period_str"], rel["official_pct"]))
        if kpis.get("cagr_pct") is not None and kpis.get("total_change_pct") is not None and len(clean) >= 36:
            growth_records.append((seg, kpis["cagr_pct"], kpis["total_change_pct"], rel["period_str"], rel["official_pct"]))

    if len(vol_records) >= 2:
        vol_records.sort(key=lambda x: x[1], reverse=True)
        most_vol = vol_records[0]
        most_stab = vol_records[-1]
        v_lbl, s_lbl = _seg_label(most_vol[0]), _seg_label(most_stab[0])
        insights.append(
            StatisticalInsight(
                category="Volatilité & Stabilité",
                title=f"Réseau le plus volatil vs le plus stable : {v_lbl} / {s_lbl}",
                finding_fr=(
                    f"Sur la fréquentation mensuelle, « {v_lbl} » présente la plus forte dispersion relative "
                    f"(CV = {most_vol[1]:.1f} %, n = {most_vol[2]}), tandis que « {s_lbl} » affiche le profil le plus stable "
                    f"(CV = {most_stab[1]:.1f} %, n = {most_stab[2]})."
                ),
                indicator="Fréquentation mensuelle (voyageurs/mois)",
                scope="Réseaux de transport public sélectionnés",
                period=f"{most_vol[3]} / {most_stab[3]}",
                reliability_note=f"Part déclarée directe : {most_vol[4]:.1f} % ({v_lbl}) et {most_stab[4]:.1f} % ({s_lbl}).",
                severity="highlight",
            )
        )

    # 2. Plus fort changement historique (CAGR)
    if growth_records:
        growth_records.sort(key=lambda x: abs(x[1]), reverse=True)
        top_g = growth_records[0]
        g_lbl = _seg_label(top_g[0])
        direction = "croissance" if top_g[1] > 0 else "contraction"
        insights.append(
            StatisticalInsight(
                category="Dynamique historique",
                title=f"Évolution tendancielle la plus marquée : {g_lbl}",
                finding_fr=(
                    f"Le réseau « {g_lbl} » enregistre la plus forte {direction} annualisée sur la période sélectionnée, "
                    f"avec un CAGR de {top_g[1]:+.1f} %/an (variation cumulée de {top_g[2]:+.1f} %)."
                ),
                indicator="Fréquentation mensuelle",
                scope=g_lbl,
                period=top_g[3],
                reliability_note=f"Part déclarée directe : {top_g[4]:.1f} %. Les segments en phase de montée en charge affichent mécaniquement des CAGR élevés.",
                severity="highlight",
            )
        )

    # 3. Rupture structurelle majeure (ex. Tramway ou Autoroute)
    for seg, ind_key in [("Tramway_Casa", "monthly_passengers"), ("Autoroute_A3_A31", "daily_flow")]:
        clean = extract_clean_indicator_frame(
            df, indicator_key=ind_key, reliability_mode=reliability_mode, segments=[seg], year_range=year_range
        )
        if len(clean) < 18:
            continue
        ts_prep = prepare_regular_time_series(clean, ind_key, frequency="MS")
        breaks = detect_structural_breaks(ts_prep["series_df"], z_threshold=3.0)
        if not breaks.empty:
            worst = breaks.loc[breaks["Score Z (variation)"].abs().idxmax()]
            rel = compute_reliability_profile(clean)
            seg_lbl = _seg_label(seg)
            ev_txt = str(worst.get("Événement vérifié") or "").strip()
            ev_sentence = (
                f"Événement documenté : {ev_txt}."
                if ev_txt and ev_txt not in ("—", "-", "nan", "None")
                else "Aucun événement documenté associé dans le registre."
            )
            insights.append(
                StatisticalInsight(
                    category="Ruptures structurelles",
                    title=f"Choc brutal détecté sur {seg_lbl} ({worst['Date']})",
                    finding_fr=(
                        f"{len(breaks)} rupture(s) majeure(s) détectée(s) (|Z| ≥ 3,0). La plus forte survient en {worst['Date']} "
                        f"({worst['Type de rupture']}, variation mensuelle {worst['Variation (%)']:+.1f} %, Z = {worst['Score Z (variation)']:+.2f}). "
                        f"{ev_sentence}"
                    ),
                    indicator=get_indicator_spec(ind_key).label_fr,
                    scope=seg_lbl,
                    period=rel["period_str"],
                    reliability_note=f"Part déclarée directe : {rel['official_pct']:.1f} %. Une rupture peut refléter un choc réel (COVID, nouvelle ligne) ou un changement de méthodologie.",
                    severity="warning",
                )
            )
            break

    # 4. Relation observée la plus forte (comparaison brut vs Δ1 vs centrage territorial, périodes appariées exactes)
    candidate_pairs = [
        ("ipc_fuel", "ipc_transport", None),
        ("network_length", "monthly_passengers", "Tramway_Casa"),
        ("ipc_fuel", "daily_flow", "Autoroute_A3_A31"),
        ("new_registrations", "accidents", None),
    ]
    evaluated_pairs = 0
    best_pair_info = None
    for kx, ky, seg_f in candidate_pairs:
        panel, meta = build_aligned_indicator_panel(
            df, [kx, ky], reliability_mode=reliability_mode, segment_filter=seg_f, year_range=year_range
        )
        if panel.empty or kx not in panel.columns or ky not in panel.columns:
            continue
        cmp = compute_raw_vs_detrended_correlation(
            panel, kx, ky, method="spearman", is_reconstructed=meta.get("is_heavily_reconstructed", True)
        )
        r_raw = cmp["raw"]["r"]
        if r_raw is not None and cmp["raw"]["n"] >= 12:
            evaluated_pairs += 1
            if best_pair_info is None or abs(r_raw) > abs(best_pair_info["r_raw"]):
                within_obj = cmp.get("within_territory")
                best_pair_info = {
                    "kx": kx,
                    "ky": ky,
                    "r_raw": r_raw,
                    "r_det": cmp["detrended"]["r"],
                    "n_det": cmp["detrended"]["n"],
                    "r_within": within_obj["r"] if isinstance(within_obj, dict) else None,
                    "n": cmp["raw"]["n"],
                    "spurious": cmp["spurious_trend_risk"],
                    "meta": meta,
                }

    if best_pair_info is not None:
        sx = get_indicator_spec(best_pair_info["kx"]).label_fr
        sy = get_indicator_spec(best_pair_info["ky"]).label_fr
        meta_b = best_pair_info["meta"]
        r_det_txt = f"{best_pair_info['r_det']:+.3f} (n = {best_pair_info['n_det']})" if best_pair_info["r_det"] is not None else "n/a"
        r_within = best_pair_info["r_within"]
        within_txt = f" ; ρ centré intra-territoire = {r_within:+.3f}" if r_within is not None else ""
        n_terr = int(meta_b.get("n_common_territories", 1))
        n_m = int(meta_b.get("n_common_months", 0))
        terr_detail = f"{n_terr} territoires, {n_m} mois communs" if n_terr > 1 else f"{n_m} mois communs"
        size_effect_risk = bool(r_within is not None and abs(best_pair_info["r_raw"]) >= 0.55 and abs(r_within) < 0.20)
        if best_pair_info["spurious"]:
            caution_txt = (
                " Attention : l'association s'effondre en différences premières, indiquant un risque élevé "
                "d'effet de tendance commune."
            )
        elif size_effect_risk:
            caution_txt = (
                " Lecture prudente : l'association disparaît presque après centrage par territoire "
                f"(ρ = {r_within:+.3f}), ce qui reflète surtout un effet de taille territoriale et non un lien causal local."
            )
        else:
            caution_txt = (
                " Lecture descriptive uniquement : une association en différences premières reste exposée "
                "aux saisonnalités communes ou aux profils mensuels reconstruits."
            )
        sel_note = (
            f"Plus forte association brute retenue parmi {evaluated_pairs} couple(s) candidat(s) évalué(s) sur {len(candidate_pairs)}."
        )
        rec_pct_pair = float(meta_b.get("reconstructed_pct_mean", 100.0 - float(meta_b.get("official_pct_mean", 0.0))))
        period_disp = meta_b.get("paired_period_label") or f"{meta_b.get('period_start', '—')} → {meta_b.get('period_end', '—')}"
        insights.append(
            StatisticalInsight(
                category="Corrélations & Dépendances",
                title=f"Association Spearman descriptive : {sx} ↔ {sy}",
                finding_fr=(
                    f"ρ brut = {best_pair_info['r_raw']:+.3f} (n = {best_pair_info['n']}, {terr_detail}) ; "
                    f"ρ en différences premières Δ1 = {r_det_txt}{within_txt}.{caution_txt} "
                    "Corrélation n'implique jamais causalité."
                ),
                indicator=f"{sx} / {sy}",
                scope=f"{meta_b['alignment_grain']} ({terr_detail})",
                period=period_disp,
                reliability_note=(
                    f"Part directe : {meta_b.get('official_pct_mean', 0.0):.1f} % (part reconstruite : {rec_pct_pair:.1f} %). "
                    f"{sel_note}"
                ),
                severity="warning" if (best_pair_info["spurious"] or size_effect_risk or rec_pct_pair >= 50.0) else "info",
            )
        )

    # 5. Saisonnalité mesurée directement (IPC Carburants ou Postes permanents / Bus officiel)
    for seg_s, key_s in [("Trafic_Routier_Postes_Permanents", "daily_flow"), ("Contexte_Economique_IPC", "ipc_fuel")]:
        clean_s = extract_clean_indicator_frame(
            df, indicator_key=key_s, reliability_mode=reliability_mode, segments=[seg_s], year_range=year_range
        )
        if len(clean_s) < 24:
            continue
        seas = compute_seasonality_profile(clean_s, key_s)
        if seas["success"] and seas["seasonal_amplitude_pts"] is not None:
            insights.append(
                StatisticalInsight(
                    category="Saisonnalité",
                    title=f"Profil saisonnier sur {get_indicator_spec(key_s).label_fr}",
                    finding_fr=(
                        f"Mois de pointe : {seas['peak_month']} ; mois creux : {seas['trough_month']} "
                        f"(amplitude saisonnière de {seas['seasonal_amplitude_pts']:.1f} points Base 100)."
                    ),
                    indicator=get_indicator_spec(key_s).label_fr,
                    scope=_seg_label(seg_s),
                    period=compute_reliability_profile(clean_s)["period_str"],
                    reliability_note=(
                        f"Part mensuelle directe : {seas['seasonality_audit']['official_direct_pct']:.1f} % "
                        f"(part reconstruite : {seas['seasonality_audit']['reconstructed_pct']:.1f} %)."
                    ),
                    severity="info",
                )
            )
            break

    # 6. Écarts territoriaux majeurs entre provinces (immatriculations ou accidents — MI-018)
    for key_t in ["new_registrations", "accidents"]:
        clean_t = extract_clean_indicator_frame(
            df,
            indicator_key=key_t,
            reliability_mode=reliability_mode,
            exclude_regional_aggregates=True,
            year_range=year_range,
        )
        if clean_t.empty or clean_t["canonical_name"].nunique() < 4:
            continue
        date_totals = (
            clean_t.groupby(["canonical_name", "_date"], as_index=False)["_value"]
            .sum()
        )
        by_terr = date_totals.groupby("canonical_name")["_value"].mean().sort_values(ascending=False)
        n_months_top = int(date_totals.loc[date_totals["canonical_name"] == by_terr.index[0], "_date"].nunique())
        top_t, low_t = by_terr.index[0], by_terr.index[-1]
        ratio = float(by_terr.iloc[0] / by_terr.iloc[-1]) if by_terr.iloc[-1] > 0 else np.nan
        rel_t = compute_reliability_profile(clean_t)
        top_val_fmt = f"{by_terr.iloc[0]:,.1f}".replace(",", " ")
        low_val_fmt = f"{by_terr.iloc[-1]:,.1f}".replace(",", " ")
        insights.append(
            StatisticalInsight(
                category="Disparités territoriales",
                title=f"Concentration territoriale sur « {get_indicator_spec(key_t).label_fr} »",
                finding_fr=(
                    f"« {top_t} » enregistre la moyenne mensuelle consolidée la plus élevée "
                    f"({top_val_fmt} {get_indicator_spec(key_t).unit} sur {n_months_top} mois), "
                    f"contre {low_val_fmt} pour « {low_t} »"
                    + (f" (rapport de {ratio:.1f}×)." if np.isfinite(ratio) else ".")
                ),
                indicator=get_indicator_spec(key_t).label_fr,
                scope=f"{clean_t['canonical_name'].nunique()} territoires provinciaux (sous-zones agrégées par date)",
                period=rel_t["period_str"],
                reliability_note=f"Part directe : {rel_t['official_pct']:.1f} %. Comparaison effectuée hors agrégat régional et hors national.",
                severity="info",
            )
        )
        break

    # 7. Sensibilité aux données reconstruites (Modes 1 vs 2 vs 3)
    for key_sens, seg_sens in [("monthly_passengers", "Bus_Casa"), ("accidents", "Securite_Routiere")]:
        sens_df, sens_diag = compare_reliability_modes_sensitivity(
            df, indicator_key=key_sens, segments=[seg_sens], year_range=year_range
        )
        if not sens_df.empty and int(sens_df["Effectif (n)"].max()) >= 12:
            delta_pct = sens_diag.get("relative_diff_official_vs_all_pct")
            seg_lbl = _seg_label(seg_sens)
            insights.append(
                StatisticalInsight(
                    category="Fiabilité & Sensibilité",
                    title=f"Sensibilité aux données reconstruites : {get_indicator_spec(key_sens).label_fr} ({seg_lbl})",
                    finding_fr=sens_diag["verdict_fr"],
                    indicator=get_indicator_spec(key_sens).label_fr,
                    scope=seg_lbl,
                    period=f"{year_range[0]}–{year_range[1]}" if year_range else "Historique disponible",
                    reliability_note=(
                        f"Écart arithmétique (Direct vs Complet) : {delta_pct:+.1f} % ({'comparaison concluante' if sens_diag.get('is_conclusive') else 'comparaison non concluante'})."
                        if delta_pct is not None
                        else "Couverture officielle insuffisante ou absente."
                    ),
                    severity="warning" if (sens_diag.get("is_sensitive") or not sens_diag.get("is_conclusive", True)) else "info",
                )
            )
            break

    # 8. Extrêmes globaux & valeurs statistiques atypiques (Tukey 1,5 × IQR sur taux de saturation)
    sat_analysis = analyze_filtered_indicator_extremes(
        df,
        indicator_key="saturation_rate",
        reliability_mode=reliability_mode,
        year_range=year_range,
        months=months,
    )
    if sat_analysis["n_valid"] > 0 or sat_analysis["n_structural_zeros"] > 0:
        formatted = format_extremes_and_tukey_summary_fr(
            sat_analysis,
            subject_label="La saturation",
            mean_verb="moyenne atteint",
        )
        seg_labels_sat = sat_analysis.get("distinct_segment_labels") or []
        if len(seg_labels_sat) == 1:
            sat_scope = str(seg_labels_sat[0])
        elif seg_labels_sat:
            sat_scope = f"{len(seg_labels_sat)} réseaux sélectionnés ({', '.join(seg_labels_sat[:3])}" + ("…" if len(seg_labels_sat) > 3 else "") + ")"
        else:
            sat_scope = "Sélection active"

        if sat_analysis["n_valid"] > 0 and sat_analysis.get("period_start") and sat_analysis.get("period_end"):
            sat_period = (
                str(sat_analysis["period_start"])
                if sat_analysis["period_start"] == sat_analysis["period_end"]
                else f"{sat_analysis['period_start']} → {sat_analysis['period_end']}"
            )
        elif year_range is not None:
            sat_period = f"{year_range[0]}" if year_range[0] == year_range[1] else f"{year_range[0]}–{year_range[1]}"
        else:
            sat_period = "Période sélectionnée"

        has_anoms = int(sat_analysis["n_total_anomalies"]) > 0
        is_pre_only = sat_analysis["tukey_status"] == "PRE_OPENING_ONLY"
        insights.append(
            StatisticalInsight(
                category="Extrêmes globaux & Valeurs atypiques (Tukey)",
                title=formatted["title"],
                finding_fr=formatted["finding_fr"],
                indicator="Taux de saturation (%)",
                scope=sat_scope,
                period=sat_period,
                reliability_note=formatted["reliability_note"],
                severity="warning" if (has_anoms or is_pre_only or sat_analysis.get("is_mostly_non_direct")) else "info",
            )
        )

    return insights


def insights_to_dataframe(insights: list[StatisticalInsight]) -> pd.DataFrame:
    """Convertit la liste d'insights en DataFrame exportable en CSV."""
    if not insights:
        return pd.DataFrame()
    return pd.DataFrame(
        [
            {
                "Catégorie": ins.category,
                "Titre": ins.title,
                "Constat statistique": ins.finding_fr,
                "Indicateur": ins.indicator,
                "Périmètre": ins.scope,
                "Période": ins.period,
                "Fiabilité & limites": ins.reliability_note,
            }
            for ins in insights
        ]
    )
