"""03 — Réseaux de transport (Fréquentation, Saturation, Comparatif multimodal et Offre)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ui.chart_theme import (
    apply_plotly_theme,
    build_series_column,
    compute_common_window_saturation,
    compute_full_year_variations,
    compute_transport_comparison,
    format_compact_number,
    format_number,
    render_dataframe,
    render_plotly,
    styled_table,
)
from ui.components import (
    callout_box,
    empty_state,
    export_csv_button,
    kpi_row,
    page_footer,
    reliability_banner,
    section_header,
    source_caption,
)
from ui.data_context import TRANSPORT_SEGMENTS
from ui.layouts import render_standard_page_shell
from ui.theme import COLORS, MODE_COLORS

ROAD_TRAFFIC_SEGMENTS = frozenset(
    {"Autoroute_A3_A31", "Trafic_Routier_Postes_Permanents", "Autoroutes_National_ADM"}
)
TRANSIT_SEGMENTS = frozenset(TRANSPORT_SEGMENTS) - ROAD_TRAFFIC_SEGMENTS


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="ANALYSE DES MOBILITÉS",
        title="03 — Réseaux de transport",
        objective=(
            "Suivre et comparer les réseaux collectifs et axes routiers (fréquentation mensuelle ou annuelle, "
            "indice Base 100, saturation, temps de parcours, comparatif multimodal et offre exploitée)."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    # ── Contrôles unifiés (respecte le commutateur Benchmarks de la sidebar, zéro contradiction) ──
    c_gran, c_zero, c_tcsp = st.columns([1.2, 1.35, 1.45])
    with c_gran:
        granularity = st.radio(
            "Granularité temporelle",
            options=["Mensuelle", "Annuelle"],
            horizontal=True,
            key="p03_granularity",
        )
    with c_zero:
        exclude_zeros = st.checkbox(
            "Masquer les mois pré-ouverture (= 0)",
            value=True,
            key="p03_exclude_zeros",
        )
    with c_tcsp:
        include_tcsp_combined = st.checkbox(
            "Afficher l'agrégat TCSP Combiné (Tram + Busway)",
            value=False,
            key="p03_include_tcsp",
            help="Désactivé par défaut pour éviter le double comptage avec Tramway et Busway.",
        )

    transport_df = (
        filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)]
        .dropna(subset=["Date"])
        .sort_values("Date")
        .copy()
    )
    if not include_tcsp_combined:
        transport_df = transport_df[transport_df["Segment"] != "TCSP_Casa_Combine"]

    if transport_df.empty:
        empty_state(
            "Aucune série de réseau de transport dans les filtres actuels",
            "Activez la famille « Mobilité & Réseaux Régionaux » ou réinitialisez les filtres latéraux.",
        )
        page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)
        return

    include_bench_effective = bool(transport_df["Est_Benchmark_National"].any())
    comp_df = compute_transport_comparison(
        transport_df,
        include_benchmarks=include_bench_effective,
        exclude_composite=not include_tcsp_combined,
    )
    common_sat_df, common_sat_meta = compute_common_window_saturation(filtered_df)

    # ── 4 KPIs métier cohérents (suppression des moyennes hétérogènes trompeuses) ──
    n_modes = int(transport_df["Mode"].nunique())
    kpi_items = [
        {
            "label": "Réseaux comparés",
            "value": str(n_modes),
            "unit": "réseau" if n_modes == 1 else "réseaux",
            "period": f"{int(transport_df['Annee'].min())}–{int(transport_df['Annee'].max())}",
            "reliability": "Inclut benchmarks nat." if include_bench_effective else "Périmètre régional",
            "tone": "teal",
        }
    ]

    if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
        top_s = common_sat_df.iloc[0]
        kpi_items.append(
            {
                "label": "Saturation max (fenêtre commune)",
                "value": f"{top_s['Saturation fenêtre commune (%)']:.1f}",
                "unit": "%",
                "period": f"{top_s['Mode de transport']} ({common_sat_meta['window_start']}→{common_sat_meta['window_end']})",
                "tone": "amber",
            }
        )
    elif not comp_df.empty and comp_df["Saturation moyenne (%)"].notna().any():
        sub_s = comp_df.dropna(subset=["Saturation moyenne (%)"])
        hi_s = sub_s.loc[sub_s["Saturation moyenne (%)"].idxmax()]
        kpi_items.append(
            {
                "label": "Saturation moyenne" if n_modes == 1 else "Saturation maximale",
                "value": f"{hi_s['Saturation moyenne (%)']:.1f}",
                "unit": "%",
                "period": str(hi_s["Mode de transport"]),
                "tone": "amber",
            }
        )

    sub_voy = comp_df.dropna(subset=["Voyageurs / mois moyen"]) if not comp_df.empty else pd.DataFrame()
    if not sub_voy.empty:
        hi_v = sub_voy.loc[sub_voy["Voyageurs / mois moyen"].idxmax()]
        kpi_items.append(
            {
                "label": "Fréquentation mensuelle" if n_modes == 1 else "Leader transport collectif",
                "value": format_compact_number(float(hi_v["Voyageurs / mois moyen"]), 2),
                "unit": "voy./mois",
                "period": f"{hi_v['Mode de transport']} ({hi_v['Période active']})",
                "tone": "default",
            }
        )

    sub_idx = comp_df.dropna(subset=["Indice Base 100 moyen"]) if not comp_df.empty else pd.DataFrame()
    if not sub_idx.empty:
        hi_i = sub_idx.loc[sub_idx["Indice Base 100 moyen"].idxmax()]
        kpi_items.append(
            {
                "label": "Indice Base 100 moyen" if n_modes == 1 else "Meilleur indice Base 100",
                "value": f"{hi_i['Indice Base 100 moyen']:.1f}",
                "unit": "pts",
                "period": str(hi_i["Mode de transport"]),
                "tone": "default",
            }
        )

    kpi_row(kpi_items)

    # ── 4 Onglets unifiés ────────────────────────────────────────────────────
    tab_freq, tab_sat_time, tab_comp, tab_supply = st.tabs(
        [
            "Fréquentation & Base 100",
            "Saturation & Temps de parcours",
            "Comparatif multimodal",
            "Offre, Flotte & Tarifs",
        ]
    )

    is_annual = granularity == "Annuelle"

    # =========================================================================
    # ONGLET 1 : FRÉQUENTATION (TC & ROUTE SÉPARÉS) + INDICE BASE 100
    # =========================================================================
    with tab_freq:
        transit_sub = transport_df[transport_df["Segment"].isin(TRANSIT_SEGMENTS)].copy()
        road_sub = transport_df[transport_df["Segment"].isin(ROAD_TRAFFIC_SEGMENTS)].copy()

        c_tc, c_rd = st.columns(2, gap="medium")
        with c_tc:
            voy_df = transit_sub.dropna(subset=["Voyageurs_Mois"]).copy()
            if exclude_zeros:
                voy_df = voy_df[voy_df["Voyageurs_Mois"] > 0]
            if voy_df.empty:
                st.info("Aucune série de voyageurs collectifs sur cette sélection.")
            elif is_annual:
                ann_voy = (
                    voy_df.groupby(["Annee", "Mode"], as_index=False)
                    .agg(Voyageurs=("Voyageurs_Mois", "sum"), Mois_Couverts=("Mois", "nunique"))
                )
                has_partial = bool((ann_voy["Mois_Couverts"] < 12).any())
                fig_tc = px.line(
                    ann_voy,
                    x="Annee",
                    y="Voyageurs",
                    color="Mode",
                    markers=True,
                    hover_data=["Mois_Couverts"],
                    color_discrete_map=MODE_COLORS,
                    labels={"Annee": "Année", "Voyageurs": "Voyageurs / an", "Mode": "Réseau"},
                    title="Transports collectifs : voyageurs cumulés par an",
                )
                render_plotly(
                    apply_plotly_theme(
                        fig_tc,
                        420,
                        subtitle="Attention : certaines années de lancement sont partielles (< 12 mois)" if has_partial else "Années pleines",
                    ),
                    key="p03_tc_ann",
                )
            else:
                voy_df = build_series_column(voy_df)
                use_mc = voy_df["Serie"].equals(voy_df["Mode"])
                fig_tc = px.line(
                    voy_df,
                    x="Date",
                    y="Voyageurs_Mois",
                    color="Mode" if use_mc else "Serie",
                    color_discrete_map=MODE_COLORS if use_mc else None,
                    hover_data=["Zone", "Statut_Label"],
                    labels={"Date": "Date", "Voyageurs_Mois": "Voyageurs / mois", "Mode": "Réseau", "Serie": "Réseau — Zone"},
                    title="Transports collectifs : voyageurs mensuels",
                )
                render_plotly(apply_plotly_theme(fig_tc, 420, subtitle="Unité homogène : voyageurs/mois"), key="p03_tc_ms")

        with c_rd:
            rd_df = road_sub.dropna(subset=["Usagers_ou_Vehicules_Jour_Estime"]).copy()
            if exclude_zeros:
                rd_df = rd_df[rd_df["Usagers_ou_Vehicules_Jour_Estime"] > 0]
            if rd_df.empty:
                st.info("Aucune série de trafic routier (Autoroutes A3–A31 / Postes permanents) sur cette sélection.")
            elif is_annual:
                # Moyenne annuelle pondérée calendaire (TMJA)
                rd_df["_days"] = rd_df["Date"].dt.days_in_month
                rd_df["_wx"] = rd_df["Usagers_ou_Vehicules_Jour_Estime"] * rd_df["_days"]
                ann_rd = (
                    rd_df.groupby(["Annee", "Mode"], as_index=False)
                    .agg(wx=("_wx", "sum"), d=("_days", "sum"))
                )
                ann_rd["TMJA"] = ann_rd["wx"] / ann_rd["d"]
                fig_rd = px.line(
                    ann_rd,
                    x="Annee",
                    y="TMJA",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={"Annee": "Année", "TMJA": "Véhicules / jour (TMJA)", "Mode": "Axe"},
                    title="Axes routiers : trafic journalier moyen annuel (TMJA)",
                )
                render_plotly(apply_plotly_theme(fig_rd, 420, subtitle="Unité homogène : véhicules/jour (séparé des voyageurs TC)"), key="p03_rd_ann")
            else:
                fig_rd = px.line(
                    rd_df,
                    x="Date",
                    y="Usagers_ou_Vehicules_Jour_Estime",
                    color="Mode",
                    color_discrete_map=MODE_COLORS,
                    hover_data=["Zone", "Statut_Label"],
                    labels={"Date": "Date", "Usagers_ou_Vehicules_Jour_Estime": "Véhicules / jour (TMJA)", "Mode": "Axe"},
                    title="Axes routiers : trafic journalier estimé (véhicules/jour)",
                )
                render_plotly(apply_plotly_theme(fig_rd, 420, subtitle="Unité homogène : véhicules/jour (séparé des voyageurs TC)"), key="p03_rd_ms")

        # Indice normalisé Base 100 (Mensuel ou Annuel)
        idx_df = transport_df.dropna(subset=["Indice_Frequentation_Base100"]).copy()
        if exclude_zeros:
            idx_df = idx_df[idx_df["Indice_Frequentation_Base100"] > 0]
        if not idx_df.empty:
            if is_annual:
                idx_plot = idx_df.groupby(["Annee", "Mode"], as_index=False)["Indice_Frequentation_Base100"].mean()
                fig_idx = px.line(
                    idx_plot,
                    x="Annee",
                    y="Indice_Frequentation_Base100",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={"Annee": "Année", "Indice_Frequentation_Base100": "Indice moyen (Base 100)", "Mode": "Réseau"},
                    title="Dynamique comparée annuelle sur indice normalisé (Base 100)",
                )
            else:
                idx_df = build_series_column(idx_df)
                use_mc = idx_df["Serie"].equals(idx_df["Mode"])
                fig_idx = px.line(
                    idx_df,
                    x="Date",
                    y="Indice_Frequentation_Base100",
                    color="Mode" if use_mc else "Serie",
                    color_discrete_map=MODE_COLORS if use_mc else None,
                    hover_data=["Zone", "Statut_Label"],
                    labels={"Date": "Date", "Indice_Frequentation_Base100": "Indice (Base 100)", "Mode": "Réseau"},
                    title="Dynamique comparée mensuelle sur indice normalisé (Base 100)",
                )
            fig_idx.add_hline(y=100, line_dash="dot", line_color=COLORS["muted"])
            render_plotly(
                apply_plotly_theme(fig_idx, 420, subtitle="L'indice Base 100 neutralise les écarts d'unités (voyageurs vs véhicules)"),
                key=f"p03_idx_{granularity}",
            )

    # =========================================================================
    # ONGLET 2 : SATURATION & TEMPS DE PARCOURS
    # =========================================================================
    with tab_sat_time:
        sat_df = transport_df[pd.to_numeric(transport_df["Taux_Saturation_Pct"], errors="coerce") > 0].copy()
        time_df = transport_df[pd.to_numeric(transport_df["Temps_Trajet_Moyen_Min"], errors="coerce") > 0].copy()

        s_col, t_col = st.columns(2, gap="medium")
        with s_col:
            if sat_df.empty:
                st.info("Taux de saturation non disponible pour ce filtre (documenté en données mixtes/estimées sur Tramway, Busway, TNR et A3–A31).")
            else:
                if is_annual:
                    sat_plot = sat_df.groupby(["Annee", "Mode"], as_index=False)["Taux_Saturation_Pct"].mean()
                    fig_sat = px.line(
                        sat_plot,
                        x="Annee",
                        y="Taux_Saturation_Pct",
                        color="Mode",
                        markers=True,
                        color_discrete_map=MODE_COLORS,
                        labels={"Annee": "Année", "Taux_Saturation_Pct": "Saturation moyenne (%)", "Mode": "Réseau"},
                        title="Évolution annuelle du taux de saturation (%)",
                    )
                else:
                    fig_sat = px.line(
                        sat_df,
                        x="Date",
                        y="Taux_Saturation_Pct",
                        color="Mode",
                        markers=True,
                        color_discrete_map=MODE_COLORS,
                        hover_data=["Zone", "Capacite_Infra"],
                        labels={"Date": "Date", "Taux_Saturation_Pct": "Taux de saturation (%)", "Mode": "Réseau"},
                        title="Évolution mensuelle du taux de saturation (%)",
                    )
                render_plotly(apply_plotly_theme(fig_sat, 420), key=f"p03_sat_{granularity}")

        with t_col:
            if time_df.empty:
                st.info("Temps moyen de trajet non renseigné sur ce filtre.")
            else:
                # Distinguer la série réellement dynamique (Autoroutes A3–A31) des durées commerciales fixes (TCSP/TNR)
                a3_time = time_df[time_df["Segment"] == "Autoroute_A3_A31"].copy()
                const_modes = time_df[time_df["Segment"] != "Autoroute_A3_A31"].groupby("Mode")["Temps_Trajet_Moyen_Min"].mean().sort_values()

                if not a3_time.empty:
                    if is_annual:
                        a3_plot = a3_time.groupby("Annee", as_index=False)["Temps_Trajet_Moyen_Min"].mean()
                        fig_t = px.line(
                            a3_plot,
                            x="Annee",
                            y="Temps_Trajet_Moyen_Min",
                            markers=True,
                            color_discrete_sequence=[MODE_COLORS["Autoroutes A3–A31"]],
                            labels={"Annee": "Année", "Temps_Trajet_Moyen_Min": "Minutes"},
                            title="Autoroutes A3–A31 : évolution du temps de trajet (seule série dynamique)",
                        )
                    else:
                        fig_t = px.line(
                            a3_time,
                            x="Date",
                            y="Temps_Trajet_Moyen_Min",
                            markers=True,
                            color_discrete_sequence=[MODE_COLORS["Autoroutes A3–A31"]],
                            labels={"Date": "Date", "Temps_Trajet_Moyen_Min": "Minutes"},
                            title="Autoroutes A3–A31 : évolution du temps de trajet (seule série dynamique)",
                        )
                    for m_name, m_val in const_modes.items():
                        fig_t.add_hline(
                            y=float(m_val),
                            line_dash="dot",
                            line_color=MODE_COLORS.get(str(m_name), COLORS["muted"]),
                            annotation_text=f"{m_name} ({m_val:.1f} min, fixe)",
                            annotation_position="top left",
                        )
                    render_plotly(
                        apply_plotly_theme(fig_t, 420, subtitle="Lignes pointillées : temps commerciaux de référence constants"),
                        key=f"p03_time_{granularity}",
                    )
                else:
                    ref_df = time_df.groupby("Mode", as_index=False)["Temps_Trajet_Moyen_Min"].mean().sort_values("Temps_Trajet_Moyen_Min", ascending=True)
                    fig_t = px.bar(
                        ref_df,
                        x="Temps_Trajet_Moyen_Min",
                        y="Mode",
                        orientation="h",
                        color="Mode",
                        color_discrete_map=MODE_COLORS,
                        text=ref_df["Temps_Trajet_Moyen_Min"].map(lambda v: f"{v:.1f} min"),
                        title="Temps de trajet commerciaux de référence (valeurs constantes)",
                        labels={"Temps_Trajet_Moyen_Min": "Minutes", "Mode": ""},
                    )
                    fig_t.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11.5), cliponaxis=False)
                    fig_t.update_xaxes(range=[0, float(ref_df["Temps_Trajet_Moyen_Min"].max()) * 1.22])
                    fig_t.update_layout(showlegend=False)
                    render_plotly(apply_plotly_theme(fig_t, 420), key="p03_time_ref")

    # =========================================================================
    # ONGLET 3 : COMPARATIF MULTIMODAL & VARIATIONS ANNÉES PLEINES (ex-P04 + ex-P10)
    # =========================================================================
    with tab_comp:
        if len(comp_df) >= 2:
            c1, c2 = st.columns(2, gap="medium")
            with c1:
                sub_t = comp_df.dropna(subset=["Temps moyen (min)"])
                if not sub_t.empty:
                    st_s = sub_t.sort_values("Temps moyen (min)", ascending=True)
                    fig_bt = px.bar(
                        st_s,
                        x="Temps moyen (min)",
                        y="Mode de transport",
                        orientation="h",
                        color="Mode de transport",
                        color_discrete_map=MODE_COLORS,
                        text=st_s["Temps moyen (min)"].map(lambda v: f"{v:.1f} min"),
                        title="Temps moyen de trajet par réseau (urbain vs corridor 65 km)",
                        labels={"Temps moyen (min)": "Minutes", "Mode de transport": ""},
                    )
                    fig_bt.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11.5), cliponaxis=False)
                    fig_bt.update_xaxes(range=[0, float(st_s["Temps moyen (min)"].max()) * 1.22])
                    fig_bt.update_layout(showlegend=False)
                    render_plotly(apply_plotly_theme(fig_bt, 380), key="p03_comp_time")
                else:
                    st.info("Temps moyen de trajet non renseigné sur ce sous-ensemble.")
            with c2:
                if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
                    cs_plot = common_sat_df.sort_values("Saturation fenêtre commune (%)", ascending=True)
                    fig_bs = px.bar(
                        cs_plot,
                        x="Saturation fenêtre commune (%)",
                        y="Mode de transport",
                        orientation="h",
                        color="Mode de transport",
                        color_discrete_map=MODE_COLORS,
                        text=cs_plot["Saturation fenêtre commune (%)"].map(lambda v: f"{v:.1f} %"),
                        title=f"Saturation sur fenêtre commune ({common_sat_meta['window_start']}→{common_sat_meta['window_end']})",
                        labels={"Saturation fenêtre commune (%)": "Saturation (%)", "Mode de transport": ""},
                    )
                    fig_bs.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11.5), cliponaxis=False)
                    fig_bs.update_xaxes(range=[0, max(108.0, float(cs_plot["Saturation fenêtre commune (%)"].max()) * 1.18)])
                    fig_bs.update_layout(showlegend=False)
                    render_plotly(apply_plotly_theme(fig_bs, 380), key="p03_comp_sat")
                else:
                    sub_s = comp_df.dropna(subset=["Saturation moyenne (%)"])
                    if not sub_s.empty:
                        ss_plot = sub_s.sort_values("Saturation moyenne (%)", ascending=True)
                        fig_bs = px.bar(
                            ss_plot,
                            x="Saturation moyenne (%)",
                            y="Mode de transport",
                            orientation="h",
                            color="Mode de transport",
                            color_discrete_map=MODE_COLORS,
                            text=ss_plot["Saturation moyenne (%)"].map(lambda v: f"{v:.1f} %"),
                            title="Saturation moyenne par réseau (%)",
                            labels={"Saturation moyenne (%)": "Saturation (%)", "Mode de transport": ""},
                        )
                        fig_bs.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11.5), cliponaxis=False)
                        fig_bs.update_xaxes(range=[0, max(108.0, float(ss_plot["Saturation moyenne (%)"].max()) * 1.18)])
                        fig_bs.update_layout(showlegend=False)
                        render_plotly(apply_plotly_theme(fig_bs, 380), key="p03_comp_sat_h")
        else:
            callout_box(
                "Sélection mono-réseau",
                "Un seul réseau est sélectionné dans les filtres : consultez sa fiche synthétique détaillée dans le tableau ci-dessous.",
            )

        section_header("Tableau comparatif multimodal détaillé")
        render_dataframe(styled_table(comp_df.round(2)))
        export_csv_button(comp_df.round(2), "comparatif_performance_reseaux.csv", "Exporter le comparatif (CSV)", key="p03_exp_comp")

        # Variations historiques sur années pleines (12 mois) uniquement (corrige le +552 % Tramway 2012)
        var_df = compute_full_year_variations(transport_df, include_benchmarks=include_bench_effective)
        if not var_df.empty:
            section_header(
                "Variations historiques entre première et dernière année pleine (12 mois)",
                "Les années de lancement partielles (< 12 mois, ex. déc. 2012 Tramway) sont exclues pour éviter des taux artificiels.",
            )
            render_dataframe(styled_table(var_df.round(2)))
            export_csv_button(var_df.round(2), "variations_annees_pleines_reseaux.csv", "Exporter les variations (CSV)", key="p03_exp_var")

    # =========================================================================
    # ONGLET 4 : OFFRE, FLOTTE & TARIFS
    # =========================================================================
    with tab_supply:
        supply_metrics = {
            "Linéaire réseau exploité (km)": "Reseau_Km_Reel",
            "Flotte en exploitation (véhicules / rames / taxis)": "Nombre_Vehicules_Flotte",
            "Nombre de stations": "Nombre_Stations",
            "Nombre de lignes": "Nombre_Lignes",
            "Fréquence de passage (véh. ou trains / heure)": "Frequence_Passage_Heure",
            "Tarif moyen (MAD)": "Tarif_Moyen_MAD",
            "Recettes de transport (MDH)": "Recettes_Transport_MDH",
        }
        available_supply = {
            lbl: c for lbl, c in supply_metrics.items() if c in transport_df.columns and transport_df[c].dropna().gt(0).any()
        }
        if not available_supply:
            st.info("Aucun indicateur d'offre ou de tarification disponible pour cette sélection.")
        else:
            chosen = st.selectbox("Indicateur d'offre ou d'exploitation", options=list(available_supply.keys()), key="p03_supply_select")
            scol = available_supply[chosen]
            sdata = transport_df[transport_df[scol] > 0].dropna(subset=[scol]).copy()
            if is_annual:
                s_plot = sdata.groupby(["Annee", "Mode"], as_index=False)[scol].mean()
                fig_sup = px.line(
                    s_plot,
                    x="Annee",
                    y=scol,
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={"Annee": "Année", scol: chosen, "Mode": "Réseau"},
                    title=f"Évolution annuelle : {chosen}",
                )
            else:
                sdata = build_series_column(sdata)
                use_mc = sdata["Serie"].equals(sdata["Mode"])
                fig_sup = px.line(
                    sdata,
                    x="Date",
                    y=scol,
                    color="Mode" if use_mc else "Serie",
                    color_discrete_map=MODE_COLORS if use_mc else None,
                    hover_data=["Zone", "Capacite_Infra"],
                    labels={"Date": "Date", scol: chosen, "Mode": "Réseau", "Serie": "Réseau — Zone"},
                    title=f"Évolution mensuelle : {chosen}",
                )
            render_plotly(apply_plotly_theme(fig_sup, 420), key=f"p03_sup_{scol}_{granularity}")

    # ── Traçabilité & Export (cohérent avec le sous-ensemble affiché) ────────
    section_header("Traçabilité & export des séries")
    reliability_banner(transport_df)
    export_csv_button(
        transport_df[
            [
                "Date",
                "Mode",
                "Zone",
                "Usagers_ou_Vehicules_Jour_Estime",
                "Voyageurs_Mois",
                "Indice_Frequentation_Base100",
                "Taux_Saturation_Pct",
                "Temps_Trajet_Moyen_Min",
                "Statut_Label",
                "Source_Reference",
            ]
        ],
        "reseaux_transport_series_filtrees.csv",
        "Exporter les séries filtrées (CSV)",
        key="p03_export",
    )
    source_caption(
        "Casa Transports / RATP Dev, M'dina Bus / Casabus Alsa, ONCF, ADM, MEE/DGR, Wilaya",
        "Les voyageurs collectifs et les véhicules routiers (TMJA) sont présentés sur des graphiques distincts.",
    )
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)


render_page()
