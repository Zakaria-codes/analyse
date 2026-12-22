"""01 — Synthèse & Recommandations (Page d'accueil exécutive et aide à la décision)."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from src.geo_loader import compute_geo_assets_fingerprint, load_all_layers
from src.provenance import (
    SERVICE_MILESTONES_FR,
    compute_provenance_breakdown,
    count_operational_networks,
)
from src.statistical_insights import generate_automated_statistical_insights, insights_to_dataframe
from ui.chart_theme import (
    apply_plotly_theme,
    compute_common_window_saturation,
    compute_transport_comparison,
    render_dataframe,
    render_plotly,
    safe_pct_change,
    styled_table,
)
from ui.components import (
    callout_box,
    export_csv_button,
    insight_card,
    kpi_row,
    methodological_note,
    page_footer,
    recommendation_card,
    reliability_banner,
    section_header,
    source_caption,
)
from ui.data_context import MODE_NAMES, TRANSPORT_SEGMENTS
from ui.layouts import render_standard_page_shell
from ui.theme import COLORS, MODE_COLORS


@st.cache_data(show_spinner=False, max_entries=8)
def _cached_stat_insights(df: pd.DataFrame, year_range: tuple[int, int]):
    return generate_automated_statistical_insights(df, reliability_mode="all_observations", year_range=year_range)


@st.cache_data(show_spinner=False, max_entries=4)
def _cached_gis_counts(geo_fp: str) -> dict[str, int]:
    _ = geo_fp
    layers = load_all_layers()
    return {
        "n_provinces": int(len(layers.get("provinces", []))) if layers.get("provinces") is not None else 0,
        "n_tram_pts": int(len(layers.get("tramway_stations", []))) if layers.get("tramway_stations") is not None else 0,
        "n_busway_pts": int(len(layers.get("busway_stations", []))) if layers.get("busway_stations") is not None else 0,
        "n_rail_pts": int(len(layers.get("railway_stations", []))) if layers.get("railway_stations") is not None else 0,
    }


def compute_strategic_scope_metrics(filtered_df: pd.DataFrame) -> dict[str, Any]:
    """
    Calcule de façon strictement fidèle aux filtres actifs tous les indicateurs de la Page 01 :
      - Réseaux réellement en service commercial (selon dates d'ouverture et activité > 0)
      - Ventilation de provenance excluant les 49 zéros structurels pré-ouverture des mesures actives
      - Fréquentation Tramway sur la sélection active
      - Saturation sur fenêtre commune dynamique (22 mois, 12 mois, 1 mois, etc.)
      - Constats statistiques calculés EXCLUSIVEMENT sur `filtered_df` (zéro repli silencieux vers `df_full`).
    """
    if filtered_df is None or filtered_df.empty:
        return {
            "total_obs": 0,
            "sel_min_y": None,
            "sel_max_y": None,
            "net_status": count_operational_networks(pd.DataFrame()),
            "n_transport_nat_op": 0,
            "provenance": compute_provenance_breakdown(pd.DataFrame()),
            "common_sat_df": pd.DataFrame(),
            "common_sat_meta": {"has_common_window": False, "n_common_months": 0},
            "comp_df": pd.DataFrame(),
            "insights": [],
        }

    total_obs = int(len(filtered_df))
    sel_min_y = int(filtered_df["Annee"].min())
    sel_max_y = int(filtered_df["Annee"].max())

    net_status = count_operational_networks(
        filtered_df,
        transport_segments=TRANSPORT_SEGMENTS,
        exclude_benchmarks=True,
        exclude_composite=True,
    )
    nat_status = count_operational_networks(
        filtered_df[filtered_df["Est_Benchmark_National"]] if "Est_Benchmark_National" in filtered_df.columns else pd.DataFrame(),
        transport_segments=TRANSPORT_SEGMENTS,
        exclude_benchmarks=False,
        exclude_composite=True,
    )
    provenance = compute_provenance_breakdown(filtered_df)
    common_sat_df, common_sat_meta = compute_common_window_saturation(filtered_df)
    comp_df = compute_transport_comparison(filtered_df, include_benchmarks=False, exclude_composite=True)

    # STRICTEMENT sur filtered_df — aucun élargissement silencieux vers df_full
    insights = generate_automated_statistical_insights(
        filtered_df,
        reliability_mode="all_observations",
        year_range=(sel_min_y, sel_max_y),
    )

    return {
        "total_obs": total_obs,
        "sel_min_y": sel_min_y,
        "sel_max_y": sel_max_y,
        "net_status": net_status,
        "n_transport_nat_op": int(nat_status["n_operational"]),
        "provenance": provenance,
        "common_sat_df": common_sat_df,
        "common_sat_meta": common_sat_meta,
        "comp_df": comp_df,
        "insights": insights,
    }


def _human_mode_list(segments: list[str]) -> str:
    return ", ".join(MODE_NAMES.get(s, s) for s in segments)


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="PILOTAGE & DÉCISION",
        title="01 — Synthèse & Recommandations",
        objective=(
            "Vue exécutive de la mobilité à Casablanca–Settat : dynamique des réseaux en service, tensions capacitaires "
            "comparées sur fenêtre commune dynamique, recommandations et constats strictement alignés sur vos filtres."
        ),
        show_active_filters=True,
        require_non_empty=True,
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    total_obs = int(len(filtered_df))
    sel_min_y = int(filtered_df["Annee"].min())
    sel_max_y = int(filtered_df["Annee"].max())
    period_label = f"{sel_min_y}" if sel_min_y == sel_max_y else f"{sel_min_y}–{sel_max_y}"

    regional_transport_df = filtered_df[
        filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)
        & (~filtered_df["Est_Benchmark_National"])
        & (filtered_df["Segment"] != "TCSP_Casa_Combine")
    ]

    # Réseaux réellement en service commercial (respecte les dates d'ouverture : ex. Busway 2021 = 0 en service)
    net_status = count_operational_networks(
        filtered_df,
        transport_segments=TRANSPORT_SEGMENTS,
        exclude_benchmarks=True,
        exclude_composite=True,
    )
    n_transport_reg = int(net_status["n_operational"])
    pre_segs = list(net_status["pre_service_segments"])
    nat_status = count_operational_networks(
        filtered_df[filtered_df["Est_Benchmark_National"]] if "Est_Benchmark_National" in filtered_df.columns else pd.DataFrame(),
        transport_segments=TRANSPORT_SEGMENTS,
        exclude_benchmarks=False,
        exclude_composite=True,
    )
    n_transport_nat = int(nat_status["n_operational"])

    # Provenance transparente : exclut les zéros structurels pré-ouverture des mesures actives du service
    prov = compute_provenance_breakdown(filtered_df)
    active_rows = int(prov["active_rows"])
    struct_zeros = int(prov["structural_zero_n"])
    direct_ver_n = int(prov["direct_verified_n"])
    direct_dec_n = int(prov["direct_declared_n"])
    calc_n = int(prov["calculated_n"])
    direct_active_n = direct_ver_n + direct_dec_n + calc_n
    mixed_n = int(prov["mixed_n"])
    active_direct_pct = float(prov["active_direct_or_calc_pct"])
    non_direct_active_pct = float(prov["reconstructed_or_estimated_pct"]) if active_rows > 0 else 0.0

    # Tramway Casablanca (année la plus récente dans la sélection + variation mois appariés)
    tram_df = filtered_df[(filtered_df["Segment"] == "Tramway_Casa") & (filtered_df["Voyageurs_Mois"] > 0)].sort_values("Date")
    tram_val_str, tram_unit, tram_period = "—", "", "Hors filtre"
    tram_delta_str, tram_delta_tone = None, "neu"
    if not tram_df.empty:
        tram_by_yr = tram_df.groupby("Annee").agg(total=("Voyageurs_Mois", "sum"), n_months=("Mois", "nunique")).sort_index()
        last_y = int(tram_by_yr.index[-1])
        last_total = float(tram_by_yr.loc[last_y, "total"])
        last_m = int(tram_by_yr.loc[last_y, "n_months"])
        tram_val_str = f"{last_total / 1e6:.2f} M" if last_total < 1e7 else f"{last_total / 1e6:.1f} M"
        tram_unit = "voy./an" if last_m == 12 else f"voy. ({last_m} mois)"
        tram_period = f"Année {last_y} (12 mois)" if last_m == 12 else f"{last_y} ({last_m}/12 mois)"
        if len(tram_by_yr) >= 2:
            prev_y = int(tram_by_yr.index[-2])
            shared_m = set(tram_df.loc[tram_df["Annee"] == last_y, "Mois"].dropna().astype(int)) & set(
                tram_df.loc[tram_df["Annee"] == prev_y, "Mois"].dropna().astype(int)
            )
            if shared_m:
                v_last = float(tram_df.loc[(tram_df["Annee"] == last_y) & (tram_df["Mois"].isin(shared_m)), "Voyageurs_Mois"].sum())
                v_prev = float(tram_df.loc[(tram_df["Annee"] == prev_y) & (tram_df["Mois"].isin(shared_m)), "Voyageurs_Mois"].sum())
                pct = safe_pct_change(v_prev, v_last)
                if pct is not None:
                    scope_m = "" if len(shared_m) == 12 else f" ({len(shared_m)}m)"
                    tram_delta_str = f"{pct:+.1f} % vs {prev_y}{scope_m}"
                    tram_delta_tone = "pos" if pct > 0 else ("neg" if pct < 0 else "neu")

    # Saturation alignée dynamiquement sur la fenêtre commune de la sélection
    common_sat_df, common_sat_meta = compute_common_window_saturation(filtered_df)
    comp_df = compute_transport_comparison(filtered_df, include_benchmarks=False, exclude_composite=True)
    sub_sat_hist = comp_df.dropna(subset=["Saturation moyenne (%)"]) if not comp_df.empty else pd.DataFrame()

    if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
        n_com_m = int(common_sat_meta["n_common_months"])
        top_sat_mode = str(common_sat_df.iloc[0]["Mode de transport"])
        top_sat_val = float(common_sat_df.iloc[0]["Saturation fenêtre commune (%)"])
        top_sat_period = f"{top_sat_mode} · {common_sat_meta['window_start']}→{common_sat_meta['window_end']}"
        top_sat_rel = f"Fenêtre commune ({n_com_m} mois)"
    elif not sub_sat_hist.empty:
        hi_s = sub_sat_hist.loc[sub_sat_hist["Saturation moyenne (%)"].idxmax()]
        top_sat_mode = str(hi_s["Mode de transport"])
        top_sat_val = float(hi_s["Saturation moyenne (%)"])
        top_sat_period = f"{top_sat_mode} · {hi_s['Période active']}"
        top_sat_rel = f"{int(hi_s['Mois actifs'])} mois actifs"
    else:
        top_sat_mode, top_sat_val, top_sat_period, top_sat_rel = "—", None, "Hors filtre ou pré-ouverture", ""

    # Sous-texte transparent pour KPI 1 (réseaux en service vs pré-ouverture)
    net_rel_txt = "Hors double comptage TCSP combiné"
    if pre_segs:
        net_rel_txt = f"Pré-ouverture (hors service) : {_human_mode_list(pre_segs)}"

    # Sous-texte transparent pour KPI 4 (provenance hors zéros pré-ouverture)
    if active_rows == 0 and struct_zeros > 0:
        rel_kpi_val = "0.0 %"
        rel_kpi_unit = "(hors service)"
        rel_kpi_period = f"{struct_zeros} zéro(s) structurel(s) pré-ouverture"
        rel_kpi_sub = "Aucune mesure d'exploitation active"
        rel_kpi_tone = "amber"
    else:
        rel_kpi_val = f"{active_direct_pct:.1f} %"
        rel_kpi_unit = f"(+ {prov['mixed_pct']:.1f} % mixtes)"
        rel_kpi_period = (
            f"Directes & calc. actives : {direct_active_n:,} · Mixtes : {mixed_n:,}".replace(",", " ")
            + (f" · Pré-ouv. : {struct_zeros}" if struct_zeros > 0 else "")
        )
        rel_kpi_sub = f"{active_rows:,} obs. actives / {total_obs:,} total".replace(",", " ")
        rel_kpi_tone = "success" if active_direct_pct >= 20.0 else "amber"

    # ── 1. 4 KPIs métier épurés ──────────────────────────────────────────────
    kpi_row(
        [
            {
                "label": "Réseaux régionaux en service",
                "value": str(n_transport_reg),
                "unit": "réseau" if n_transport_reg == 1 else "réseaux",
                "period": period_label + (f" · +{n_transport_nat} benchmark(s) nat." if n_transport_nat else ""),
                "reliability": net_rel_txt,
                "tone": "teal" if n_transport_reg > 0 else "amber",
            },
            {
                "label": "Tramway Casablanca",
                "value": tram_val_str,
                "unit": tram_unit,
                "delta": tram_delta_str,
                "delta_tone": tram_delta_tone,
                "period": tram_period,
                "reliability": "Casa Transports / RATP Dev (bilans désagrégés)",
                "tone": "teal",
            },
            {
                "label": "Saturation max (comparée)",
                "value": f"{top_sat_val:.1f}" if top_sat_val is not None else "—",
                "unit": "%" if top_sat_val is not None else "",
                "period": top_sat_period,
                "reliability": top_sat_rel,
                "tone": "amber" if (top_sat_val is not None and top_sat_val >= 70.0) else "default",
            },
            {
                "label": "Part directe & calculée (actives)",
                "value": rel_kpi_val,
                "unit": rel_kpi_unit,
                "period": rel_kpi_period,
                "reliability": rel_kpi_sub,
                "tone": rel_kpi_tone,
            },
        ]
    )

    if pre_segs and n_transport_reg == 0:
        milestones = " · ".join(
            f"{MODE_NAMES.get(s, s)} ({SERVICE_MILESTONES_FR.get(s, 'date de mise en service ultérieure')})"
            for s in pre_segs
        )
        callout_box(
            "Période antérieure à la mise en service commerciale",
            (
                f"Les {struct_zeros} observation(s) sélectionnée(s) correspondent à des zéros structurels pré-ouverture "
                f"(réseau non exploité sur la période {period_label}) : {milestones}. "
                "Ces zéros ne constituent ni une panne de collecte ni une activité commerciale."
            ),
            warning=True,
        )

    # ── 2. Les 2 graphiques phares ───────────────────────────────────────────
    col_main, col_side = st.columns([1.35, 1.0], gap="medium")
    with col_main:
        if "Indice_Frequentation_Base100" not in regional_transport_df.columns:
            st.warning(
                "Colonne optionnelle `Indice_Frequentation_Base100` absente du fichier chargé : "
                "trajectoire normalisée Base 100 désactivée."
            )
        else:
            idx_series = pd.to_numeric(regional_transport_df["Indice_Frequentation_Base100"], errors="coerce")
            idx_df = (
                regional_transport_df[idx_series > 0]
                .groupby(["Annee", "Mode"], as_index=False)["Indice_Frequentation_Base100"]
                .mean()
            )
            if not idx_df.empty:
                fig_trend = px.line(
                    idx_df,
                    x="Annee",
                    y="Indice_Frequentation_Base100",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={"Annee": "Année", "Indice_Frequentation_Base100": "Indice moyen (Base 100)", "Mode": "Réseau"},
                    title="Trajectoire historique des réseaux en service (Indice Base 100)",
                )
                fig_trend.add_hline(y=100, line_dash="dot", line_color=COLORS["muted"])
                render_plotly(
                    apply_plotly_theme(
                        fig_trend,
                        height=395,
                        subtitle="Réseaux régionaux distincts en service (hors TCSP combiné, pré-ouverture et benchmarks)",
                    ),
                    key="p01_base100",
                )
            else:
                st.info("Aucun réseau régional en service avec indice Base 100 sur cette sélection.")

    with col_side:
        if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
            n_com_m = int(common_sat_meta["n_common_months"])
            plot_sat = common_sat_df.sort_values("Saturation fenêtre commune (%)", ascending=True).copy()
            max_sat_val = float(plot_sat["Saturation fenêtre commune (%)"].max())
            fig_sat = px.bar(
                plot_sat,
                x="Saturation fenêtre commune (%)",
                y="Mode de transport",
                orientation="h",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text=plot_sat["Saturation fenêtre commune (%)"].map(lambda v: f"{v:.1f} %"),
                title="Saturation comparée sur fenêtre commune (%)",
                labels={"Saturation fenêtre commune (%)": "Saturation moyenne (%)", "Mode de transport": ""},
            )
            fig_sat.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11.5), cliponaxis=False)
            fig_sat.update_xaxes(range=[0, max(108.0, max_sat_val * 1.18)])
            fig_sat.update_layout(showlegend=False)
            render_plotly(
                apply_plotly_theme(
                    fig_sat,
                    height=395,
                    subtitle=(
                        f"Mois partagés uniquement : {common_sat_meta['window_start']} → {common_sat_meta['window_end']} "
                        f"({n_com_m} mois commun{'s' if n_com_m > 1 else ''})"
                    ),
                ),
                key="p01_sat_common",
            )
        elif not sub_sat_hist.empty:
            plot_sat = sub_sat_hist.sort_values("Saturation moyenne (%)", ascending=True).copy()
            max_sat_val = float(plot_sat["Saturation moyenne (%)"].max())
            n_modes_sat = len(plot_sat)
            sub_msg = (
                f"Réseau unique sélectionné ({int(plot_sat['Mois actifs'].iloc[0])} mois actifs)"
                if n_modes_sat == 1
                else "Attention : réseaux sans mois communs dans la sélection — périodes non comparables"
            )
            fig_sat = px.bar(
                plot_sat,
                x="Saturation moyenne (%)",
                y="Mode de transport",
                orientation="h",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text=plot_sat["Saturation moyenne (%)"].map(lambda v: f"{v:.1f} %"),
                title="Saturation moyenne des réseaux en service (%)",
                labels={"Saturation moyenne (%)": "Saturation moyenne (%)", "Mode de transport": ""},
            )
            fig_sat.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11.5), cliponaxis=False)
            fig_sat.update_xaxes(range=[0, max(108.0, max_sat_val * 1.18)])
            fig_sat.update_layout(showlegend=False)
            render_plotly(apply_plotly_theme(fig_sat, height=395, subtitle=sub_msg), key="p01_sat_hist")
        else:
            st.info("Aucun taux de saturation actif sur cette sélection.")

    if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
        n_com_m = int(common_sat_meta["n_common_months"])
        with st.expander(
            f"Détail du comparatif de saturation : fenêtre commune ({common_sat_meta['window_start']} → {common_sat_meta['window_end']}, {n_com_m} mois) vs historique complet",
            expanded=False,
        ):
            render_dataframe(styled_table(common_sat_df))
            st.caption(
                "Comparer des historiques de durées inégales peut inverser le classement. "
                f"L'indicateur principal ci-dessus compare strictement les mêmes {n_com_m} mois commun"
                f"{'s' if n_com_m > 1 else ''} actifs ({common_sat_meta['window_start']} → {common_sat_meta['window_end']}). "
                "Note : le TNR (84/84 lignes modélisées) et le Busway (mois actifs modélisés) justifient des comptages terrain en pointe."
            )

    # ── 3. Recommandations prioritaires (strictement sur le périmètre filtré) ──
    section_header(
        "Recommandations prioritaires sur la sélection active",
        "Chaque recommandation respecte exactement les filtres actifs (années, mois, segments, zones, statuts).",
    )

    recommendations: list[dict[str, str]] = []

    if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
        hi_c = common_sat_df.iloc[0]
        sat_val = float(hi_c["Saturation fenêtre commune (%)"])
        n_com_m = int(common_sat_meta["n_common_months"])
        win_lbl = f"{common_sat_meta['window_start']} → {common_sat_meta['window_end']} ({n_com_m} mois commun{'s' if n_com_m > 1 else ''})"
        recommendations.append(
            {
                "Priorité": "Élevée" if sat_val >= 80.0 else "Modérée",
                "Axe": "Capacité & Saturation (fenêtre commune)",
                "Constat chiffré": (
                    f"Sur la fenêtre commune ({win_lbl}), {hi_c['Mode de transport']} atteint la saturation moyenne la plus élevée "
                    f"({sat_val:.1f} %, contre {hi_c['Saturation historique complète (%)']:.1f} % sur l'ensemble de sa période filtrée)."
                ),
                "Indicateur & Période": f"Taux_Saturation_Pct (%) · {win_lbl}",
                "Périmètre": str(hi_c["Mode de transport"]),
                "Action proposée": "Réaliser des comptages terrain aux heures de pointe sur cet axe et harmoniser les définitions de capacité nominale entre opérateurs.",
                "Fiabilité & Limites": (
                    "Classement établi sur mois partagés uniquement ; les taux de saturation TNR et Busway proviennent d'estimations/modèles "
                    "et ne démontrent pas à eux seuls une pénurie de capacité sans comptage direct."
                ),
            }
        )
    elif not sub_sat_hist.empty:
        hi = sub_sat_hist.loc[sub_sat_hist["Saturation moyenne (%)"].idxmax()]
        recommendations.append(
            {
                "Priorité": "Élevée" if float(hi["Saturation moyenne (%)"]) >= 80.0 else "Modérée",
                "Axe": "Capacité & Saturation (sélection active)",
                "Constat chiffré": f"{hi['Mode de transport']} affiche une saturation moyenne de {hi['Saturation moyenne (%)']:.1f} % sur la sélection active.",
                "Indicateur & Période": f"Taux_Saturation_Pct (%) · {hi['Période active']} ({int(hi['Mois actifs'])} mois actifs)",
                "Périmètre": str(hi["Mode de transport"]),
                "Action proposée": "Compléter le suivi agrégé par des comptages directs aux heures de pointe et documenter les capacités par ligne.",
                "Fiabilité & Limites": "Moyenne calculée strictement sur les mois actifs retenus par vos filtres.",
            }
        )

    if active_rows > 0 and non_direct_active_pct > 50.0:
        recommendations.append(
            {
                "Priorité": "Élevée",
                "Axe": "Gouvernance & Données primaires",
                "Constat chiffré": (
                    f"{non_direct_active_pct:.1f} % des {active_rows:,} observations actives de la sélection proviennent de bilans annuels désagrégés, "
                    "d'interpolations ou de modèles calibrés."
                ).replace(",", " "),
                "Indicateur & Période": f"Statut_Donnee · {period_label}",
                "Périmètre": f"Sélection active ({active_rows:,} obs. actives / {total_obs:,} total)".replace(",", " "),
                "Action proposée": "Archiver les publications primaires (HCP, opérateurs TCSP/ONCF, MEE/DGR, NARSA) et organiser une collecte mensuelle directe.",
                "Fiabilité & Limites": (
                    f"Directes vérifiées : {direct_ver_n:,} · Directes déclarées : {direct_dec_n:,} · Calculées : {calc_n:,} · "
                    f"Mixtes : {mixed_n:,} · Pré-ouverture exclues : {struct_zeros:,}."
                ).replace(",", " "),
            }
        )

    # N'afficher la recommandation SIG régionale que si le périmètre filtré couvre plusieurs segments ou inclut un périmètre régional
    selected_segs = set(filtered_df["Segment"].dropna().astype(str).unique())
    if len(selected_segs) >= 2:
        gis_counts = _cached_gis_counts(compute_geo_assets_fingerprint())
        if gis_counts["n_provinces"] == 9:
            recommendations.append(
                {
                    "Priorité": "Modérée",
                    "Axe": "Intelligence territoriale (SIG)",
                    "Constat chiffré": (
                        f"{gis_counts['n_tram_pts']} points/quais Tramway, {gis_counts['n_busway_pts']} points/quais Busway "
                        f"et {gis_counts['n_rail_pts']} gares ONCF issus de l'extrait OpenStreetMap 2026 couvrent les 9 territoires."
                    ),
                    "Indicateur & Période": "Couches GeoJSON OSM 2026 (UTM 29N — EPSG:32629)",
                    "Périmètre": "Région Casablanca–Settat (9 provinces/préfectures)",
                    "Action proposée": "Compléter le SIG par des comptages par station et un graphe piéton routier afin de dépasser les tampons à vol d'oiseau (400–800 m).",
                    "Fiabilité & Limites": "Les points OSM comptabilisent les quais par sens (78 points OSM Busway vs 42 stations commerciales).",
                }
            )

    if recommendations:
        for rec in recommendations:
            recommendation_card(
                priority=rec["Priorité"],
                axis=rec["Axe"],
                finding=rec["Constat chiffré"],
                action=rec["Action proposée"],
                scope=rec["Périmètre"],
                indicator_period=rec["Indicateur & Période"],
                limits=rec["Fiabilité & Limites"],
            )
        export_csv_button(
            pd.DataFrame(recommendations),
            "recommandations_mobilite_selection.csv",
            "Exporter les recommandations de la sélection (CSV)",
            key="p01_exp_rec",
        )
    else:
        callout_box(
            "Recommandations non générées sur cette sélection",
            (
                f"La sélection active ({total_obs} observation(s), {period_label}) ne contient pas suffisamment de données "
                "actives ou comparables pour formuler une recommandation chiffrée sans sortir de votre périmètre."
            ),
            warning=False,
        )

    # ── 4. Constats statistiques clés (STRICTEMENT sur filtered_df, zéro repli silencieux) ──
    section_header(
        "Constats statistiques clés (périmètre filtré uniquement)",
        "Calculés exclusivement sur vos filtres actifs : aucun segment absent de la sélection n'est ajouté silencieusement.",
    )
    yr_sel = (sel_min_y, sel_max_y)
    insights = _cached_stat_insights(filtered_df, year_range=yr_sel)
    if insights:
        top_insights = insights[:4]
        extra_insights = insights[4:]
        c_ins1, c_ins2 = st.columns(2, gap="medium")
        for idx, ins in enumerate(top_insights):
            tone = "error" if ins.severity == "warning" else ("teal" if ins.severity == "highlight" else "navy")
            target_col = c_ins1 if idx % 2 == 0 else c_ins2
            with target_col:
                insight_card(
                    category=ins.category,
                    title=ins.title,
                    body=ins.finding_fr,
                    meta=f"{ins.indicator} · {ins.period} · {ins.reliability_note}",
                    tone=tone,
                )
        if extra_insights:
            with st.expander(f"Voir les {len(extra_insights)} constats statistiques complémentaires (sélection active)", expanded=False):
                for ins in extra_insights:
                    tone = "error" if ins.severity == "warning" else ("teal" if ins.severity == "highlight" else "navy")
                    insight_card(
                        category=ins.category,
                        title=ins.title,
                        body=ins.finding_fr,
                        meta=f"{ins.indicator} · {ins.scope} · {ins.period} · {ins.reliability_note}",
                        tone=tone,
                    )
        export_csv_button(
            insights_to_dataframe(insights),
            "constats_statistiques_selection.csv",
            "Exporter les constats de la sélection (CSV)",
            key="p01_exp_ins",
        )
    else:
        callout_box(
            "Effectif ou périmètre insuffisant pour les constats statistiques automatiques",
            (
                f"La sélection active comporte {total_obs} observation(s) sur {len(selected_segs)} segment(s) ({period_label}). "
                "Les tests comparatifs multi-réseaux, ruptures (≥ 18 mois), CAGR (≥ 36 mois) ou corrélations appariées exigent "
                "un historique plus étendu ou plusieurs segments compatibles. Aucun élargissement silencieux n'est effectué."
            ),
            warning=False,
        )

    # Comparaison régionale complète strictement ISOLÉE si un filtre est actif (avec export séparé)
    if len(filtered_df) < len(df_full):
        with st.expander(
            f"Référence régionale complète — hors filtres actifs ({int(df_full['Annee'].min())}–{int(df_full['Annee'].max())}, export séparé)",
            expanded=False,
        ):
            st.caption(
                "Cette section est volontairement isolée de votre sélection active afin de ne jamais mélanger "
                "vos filtres avec des constats régionaux globaux."
            )
            if st.checkbox("Charger les constats régionaux de référence (hors filtres)", value=False, key="p01_load_ref_insights"):
                ref_yr = (int(df_full["Annee"].min()), int(df_full["Annee"].max()))
                ref_insights = _cached_stat_insights(df_full, year_range=ref_yr)
                for ins in ref_insights[:4]:
                    tone = "error" if ins.severity == "warning" else ("teal" if ins.severity == "highlight" else "navy")
                    insight_card(
                        category=f"Référence régionale · {ins.category}",
                        title=ins.title,
                        body=ins.finding_fr,
                        meta=f"{ins.indicator} · {ins.period} · {ins.reliability_note}",
                        tone=tone,
                    )
                export_csv_button(
                    insights_to_dataframe(ref_insights),
                    "constats_reference_regionale_hors_filtres.csv",
                    "Exporter la référence régionale (CSV séparé)",
                    key="p01_exp_ref_ins",
                )

    # ── 5. Jalons documentés & Fiabilité ─────────────────────────────────────
    reliability_banner(filtered_df, extra_note="Détails complets dans les pages 02 (SIG), 03 (Réseaux) et 08 (Données)")

    if "Evenement_Reel_Verifie" in filtered_df.columns:
        ev_mask = filtered_df["Evenement_Reel_Verifie"].notna() & (filtered_df["Evenement_Reel_Verifie"].astype(str).str.strip() != "")
        events_df = filtered_df[ev_mask][["Date", "Mode", "Zone", "Evenement_Reel_Verifie", "Source_Reference"]].sort_values("Date")
        if not events_df.empty:
            with st.expander(f"Consulter les {len(events_df)} jalons d'infrastructure et événements documentés", expanded=False):
                ev_disp = events_df.copy()
                ev_disp["Mois-Année"] = ev_disp["Date"].dt.strftime("%Y-%m")
                ev_disp = ev_disp[["Mois-Année", "Mode", "Zone", "Evenement_Reel_Verifie", "Source_Reference"]].rename(
                    columns={"Mode": "Segment / Réseau", "Evenement_Reel_Verifie": "Événement documenté", "Source_Reference": "Source"}
                )
                render_dataframe(styled_table(ev_disp))

    methodological_note(
        "Précautions de lecture de la synthèse",
        (
            "- **Respect strict des filtres** : tous les KPI, graphiques, recommandations et constats portent uniquement sur la sélection active.\n"
            "- **Réseaux en service vs pré-ouverture** : les 49 zéros structurels avant mise en service (Tramway avant déc. 2012, Busway avant mars 2024) sont exclus du compteur d'exploitation et des parts de mesures directes.\n"
            "- **Non-additivité & anti-double comptage** : voyageurs collectifs et véhicules routiers ne sont jamais additionnés ; le TCSP Combiné et les benchmarks nationaux (ONCF / ADM) sont isolés.\n"
            "- **Fenêtre commune dynamique** : la saturation comparée s'aligne automatiquement sur les mois communs exacts de la sélection active."
        ),
    )
    source_caption(
        "HCP (RGPH, IPC Base 2017), Casa Transports / RATP Dev, ONCF, ADM, NARSA, MEE/DGR, Wilaya, OpenStreetMap",
        "Aucune recommandation ne suppose un lien causal non démontré ; voir Page 08 pour le statut de preuve de chaque source.",
    )
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)


render_page()
