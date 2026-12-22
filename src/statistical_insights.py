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
from src.descriptive_statistics import compute_descriptive_summary
from src.indicator_registry import (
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


def generate_automated_statistical_insights(
    df: pd.DataFrame,
    reliability_mode: str = "all_observations",
    year_range: tuple[int, int] | None = None,
) -> list[StatisticalInsight]:
    """
    Exécute un balayage analytique reproductible et retourne une liste d'insights statistiques
    strictement chiffrés, accompagnés de leur périmètre, période et limites de fiabilité.
    """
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
        insights.append(
            StatisticalInsight(
                category="Volatilité & Stabilité",
                title=f"Réseau le plus volatil vs le plus stable : {most_vol[0]} / {most_stab[0]}",
                finding_fr=(
                    f"Sur la fréquentation mensuelle, « {most_vol[0]} » présente la plus forte dispersion relative "
                    f"(CV = {most_vol[1]:.1f} %, n = {most_vol[2]}), tandis que « {most_stab[0]} » affiche le profil le plus stable "
                    f"(CV = {most_stab[1]:.1f} %, n = {most_stab[2]})."
                ),
                indicator="Fréquentation mensuelle (voyageurs/mois)",
                scope="Réseaux de transport public Casablanca–Settat",
                period=f"{most_vol[3]} / {most_stab[3]}",
                reliability_note=f"Part officielle directe : {most_vol[4]:.1f} % ({most_vol[0]}) et {most_stab[4]:.1f} % ({most_stab[0]}).",
                severity="highlight",
            )
        )

    # 2. Plus fort changement historique (CAGR)
    if growth_records:
        growth_records.sort(key=lambda x: abs(x[1]), reverse=True)
        top_g = growth_records[0]
        direction = "croissance" if top_g[1] > 0 else "contraction"
        insights.append(
            StatisticalInsight(
                category="Dynamique historique",
                title=f"Évolution tendancielle la plus marquée : {top_g[0]}",
                finding_fr=(
                    f"Le segment « {top_g[0]} » enregistre la plus forte {direction} annualisée sur la période observée, "
                    f"avec un CAGR de {top_g[1]:+.1f} %/an (variation cumulée de {top_g[2]:+.1f} %)."
                ),
                indicator="Fréquentation mensuelle",
                scope=top_g[0],
                period=top_g[3],
                reliability_note=f"Part officielle : {top_g[4]:.1f} %. Les segments en phase de montée en charge affichent mécaniquement des CAGR élevés.",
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
            insights.append(
                StatisticalInsight(
                    category="Ruptures structurelles",
                    title=f"Choc brutal détecté sur {seg} ({worst['Date']})",
                    finding_fr=(
                        f"{len(breaks)} rupture(s) majeure(s) détectée(s) (|Z| ≥ 3,0). La plus forte survient en {worst['Date']} "
                        f"({worst['Type de rupture']}, variation mensuelle {worst['Variation (%)']:+.1f} %, Z = {worst['Score Z (variation)']:+.2f}). "
                        f"Événement documenté : {worst['Événement vérifié']}."
                    ),
                    indicator=get_indicator_spec(ind_key).label_fr,
                    scope=seg,
                    period=rel["period_str"],
                    reliability_note=f"Part officielle : {rel['official_pct']:.1f} %. Une rupture peut refléter un choc réel (COVID, nouvelle ligne) ou un changement de méthodologie.",
                    severity="warning",
                )
            )
            break

    # 4. Relation observée la plus forte (comparaison brut vs différencié)
    candidate_pairs = [
        ("ipc_fuel", "ipc_transport", None),
        ("network_length", "monthly_passengers", "Tramway_Casa"),
        ("ipc_fuel", "daily_flow", "Autoroute_A3_A31"),
        ("new_registrations", "accidents", None),
    ]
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
            if best_pair_info is None or abs(r_raw) > abs(best_pair_info["r_raw"]):
                best_pair_info = {
                    "kx": kx,
                    "ky": ky,
                    "r_raw": r_raw,
                    "r_det": cmp["detrended"]["r"],
                    "n": cmp["raw"]["n"],
                    "spurious": cmp["spurious_trend_risk"],
                    "meta": meta,
                }

    if best_pair_info is not None:
        sx = get_indicator_spec(best_pair_info["kx"]).label_fr
        sy = get_indicator_spec(best_pair_info["ky"]).label_fr
        r_det_txt = f"{best_pair_info['r_det']:+.3f}" if best_pair_info["r_det"] is not None else "n/a"
        sp_txt = (
            " Attention : l'association s'effondre en variations premières, signalant un fort risque de corrélation tendancielle fallacieuse."
            if best_pair_info["spurious"]
            else " L'association conserve un signal cohérent après différenciation."
        )
        insights.append(
            StatisticalInsight(
                category="Corrélations & Dépendances",
                title=f"Association Spearman notable : {sx} ↔ {sy}",
                finding_fr=(
                    f"Corrélation de Spearman brute ρ = {best_pair_info['r_raw']:+.3f} (n = {best_pair_info['n']}) "
                    f"contre ρ différencié = {r_det_txt}.{sp_txt} Corrélation n'implique pas causalité."
                ),
                indicator=f"{sx} / {sy}",
                scope=best_pair_info["meta"]["alignment_grain"],
                period=f"{best_pair_info['meta'].get('period_start', '—')} → {best_pair_info['meta'].get('period_end', '—')}",
                reliability_note=f"Part officielle moyenne : {best_pair_info['meta'].get('official_pct_mean', 0.0):.1f} %.",
                severity="warning" if best_pair_info["spurious"] else "info",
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
                    scope=seg_s,
                    period=compute_reliability_profile(clean_s)["period_str"],
                    reliability_note=(
                        f"Part mensuelle officielle directe : {seas['seasonality_audit']['official_direct_pct']:.1f} % "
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
        # MI-018 : sommer d'abord les sous-zones d'une même préfecture par date (ex: 4 sous-zones Casablanca)
        # avant de calculer la moyenne mensuelle par territoire canonique
        date_totals = (
            clean_t.groupby(["canonical_name", "_date"], as_index=False)["_value"]
            .sum()
        )
        by_terr = date_totals.groupby("canonical_name")["_value"].mean().sort_values(ascending=False)
        n_months_top = int(date_totals.loc[date_totals["canonical_name"] == by_terr.index[0], "_date"].nunique())
        top_t, low_t = by_terr.index[0], by_terr.index[-1]
        ratio = float(by_terr.iloc[0] / by_terr.iloc[-1]) if by_terr.iloc[-1] > 0 else np.nan
        rel_t = compute_reliability_profile(clean_t)
        insights.append(
            StatisticalInsight(
                category="Disparités territoriales",
                title=f"Concentration territoriale sur « {get_indicator_spec(key_t).label_fr} »",
                finding_fr=(
                    f"« {top_t} » enregistre la moyenne mensuelle consolidée la plus élevée "
                    f"({by_terr.iloc[0]:,.1f} {get_indicator_spec(key_t).unit} sur {n_months_top} mois), "
                    f"contre {by_terr.iloc[-1]:,.1f} pour « {low_t} »"
                    + (f" (rapport de {ratio:.1f}×)." if np.isfinite(ratio) else ".")
                ),
                indicator=get_indicator_spec(key_t).label_fr,
                scope=f"{clean_t['canonical_name'].nunique()} territoires provinciaux (sous-zones agrégées par date)",
                period=rel_t["period_str"],
                reliability_note=f"Part officielle : {rel_t['official_pct']:.1f} %. Comparaison effectuée hors agrégat régional et hors national.",
                severity="info",
            )
        )
        break

    # 7. Sensibilité aux données reconstruites (Modes 1 vs 2 vs 3)
    for key_sens, seg_sens in [("monthly_passengers", "Bus_Casa"), ("accidents", "Securite_Routiere")]:
        sens_df, sens_diag = compare_reliability_modes_sensitivity(
            df, indicator_key=key_sens, segments=[seg_sens], year_range=year_range
        )
        if not sens_df.empty and sens_diag.get("is_sensitive") is not None:
            delta_pct = sens_diag.get("relative_diff_official_vs_all_pct")
            insights.append(
                StatisticalInsight(
                    category="Fiabilité & Sensibilité",
                    title=f"Sensibilité aux données reconstruites : {get_indicator_spec(key_sens).label_fr} ({seg_sens})",
                    finding_fr=sens_diag["verdict_fr"],
                    indicator=get_indicator_spec(key_sens).label_fr,
                    scope=seg_sens,
                    period=f"{year_range[0]}–{year_range[1]}" if year_range else "Historique disponible",
                    reliability_note=(
                        f"Écart relatif de moyenne (Officiel seul vs Complet) : {delta_pct:+.1f} %. "
                        if delta_pct is not None
                        else "Couverture officielle partielle."
                    ),
                    severity="warning" if sens_diag["is_sensitive"] else "info",
                )
            )
            break

    # 8. Valeurs statistiques atypiques (outliers IQR sur saturation)
    clean_sat = extract_clean_indicator_frame(
        df, indicator_key="saturation_rate", reliability_mode=reliability_mode, year_range=year_range
    )
    if len(clean_sat) >= 12:
        vals = clean_sat["_value"]
        q1, q3 = float(vals.quantile(0.25)), float(vals.quantile(0.75))
        iqr = q3 - q1
        if iqr > 0:
            outliers = clean_sat[(vals < q1 - 1.5 * iqr) | (vals > q3 + 1.5 * iqr)]
            if not outliers.empty:
                rel_sat = compute_reliability_profile(clean_sat)
                max_row = outliers.loc[outliers["_value"].idxmax()]
                insights.append(
                    StatisticalInsight(
                        category="Valeurs atypiques (Outliers)",
                        title=f"{len(outliers)} observation(s) atypique(s) sur le taux de saturation",
                        finding_fr=(
                            f"La règle de Tukey (1,5 × IQR) identifie {len(outliers)} point(s) extrême(s) "
                            f"(intervalle nominal [{q1 - 1.5 * iqr:.1f} % ; {q3 + 1.5 * iqr:.1f} %]). "
                            f"Maximum observé : {max_row['_value']:.1f} % ({max_row['Segment']}, {max_row['_date'].strftime('%Y-%m')})."
                        ),
                        indicator="Taux de saturation (%)",
                        scope="Réseaux de transport public",
                        period=rel_sat["period_str"],
                        reliability_note=f"Part officielle : {rel_sat['official_pct']:.1f} %. Les outliers ne sont jamais supprimés automatiquement.",
                        severity="warning",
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
