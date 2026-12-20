"""05 — Tendances et trajectoires historiques (agrégations annuelles)."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from ui.chart_theme import (
    apply_plotly_theme,
    render_dataframe,
    render_plotly,
    styled_table,
)
from ui.components import (
    empty_state,
    export_csv_button,
    page_footer,
    reliability_banner,
    section_header,
    source_caption,
)
from ui.data_context import TRANSPORT_SEGMENTS
from ui.layouts import render_standard_page_shell
from ui.theme import MODE_COLORS


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="ANALYSE DES MOBILITÉS",
        title="05 — Tendances et trajectoires historiques",
        objective=(
            "Dégager les trajectoires structurelles annuelles des réseaux (indice Base 100, volumes annuels "
            "de voyageurs, temps moyen et saturation) sans mélanger stocks et flux."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    include_benchmarks = st.checkbox(
        "Inclure les benchmarks nationaux (Train National ONCF & Autoroutes ADM)",
        value=False,
        key="p05_include_benchmarks",
    )

    annual_base = filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS) & filtered_df["Annee"].notna()].copy()
    if not include_benchmarks:
        annual_base = annual_base[~annual_base["Est_Benchmark_National"]]

    if annual_base.empty:
        empty_state(
            "Aucune série de transport disponible pour l'agrégation annuelle",
            "Élargissez la plage d'années ou activez la famille « Mobilité & Réseaux Régionaux ».",
        )
        page_footer()
        return

    annual_idx = (
        annual_base[annual_base["Indice_Frequentation_Base100"] > 0]
        .groupby(["Annee", "Mode"], as_index=False)["Indice_Frequentation_Base100"]
        .mean()
    )
    annual_voy = (
        annual_base[annual_base["Voyageurs_Mois"] > 0]
        .groupby(["Annee", "Mode"], as_index=False)
        .agg(
            Voyageurs_Annuels=("Voyageurs_Mois", "sum"),
            Mois_Couverts=("Mois", "nunique"),
        )
    )
    has_partial_years = bool((annual_voy["Mois_Couverts"] < 12).any()) if not annual_voy.empty else False
    annual_time = (
        annual_base[annual_base["Temps_Trajet_Moyen_Min"] > 0]
        .groupby(["Annee", "Mode"], as_index=False)["Temps_Trajet_Moyen_Min"]
        .mean()
    )
    annual_sat = (
        annual_base[annual_base["Taux_Saturation_Pct"] > 0]
        .groupby(["Annee", "Mode"], as_index=False)["Taux_Saturation_Pct"]
        .mean()
    )

    tab_freq, tab_perf = st.tabs(["Fréquentation annuelle & Base 100", "Temps de trajet & Saturation annuels"])

    with tab_freq:
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            if not annual_idx.empty:
                fig = px.line(
                    annual_idx,
                    x="Annee",
                    y="Indice_Frequentation_Base100",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={"Annee": "Année", "Indice_Frequentation_Base100": "Indice moyen (Base 100)", "Mode": "Réseau"},
                    title="Indice annuel moyen de fréquentation (Base 100)",
                )
                render_plotly(apply_plotly_theme(fig, 440))
            else:
                st.info("Indice Base 100 non disponible sur la sélection.")
        with c2:
            if not annual_voy.empty:
                voy_axis_lbl = "Voyageurs cumulés (sous-total filtré)" if has_partial_years else "Voyageurs cumulés / an"
                voy_title = (
                    "Volume cumulé de voyageurs (attention : années partielles)"
                    if has_partial_years
                    else "Volume annuel cumulé de voyageurs (collectifs)"
                )
                fig = px.line(
                    annual_voy,
                    x="Annee",
                    y="Voyageurs_Annuels",
                    color="Mode",
                    markers=True,
                    hover_data=["Mois_Couverts"],
                    color_discrete_map=MODE_COLORS,
                    labels={"Annee": "Année", "Voyageurs_Annuels": voy_axis_lbl, "Mode": "Réseau"},
                    title=voy_title,
                )
                render_plotly(apply_plotly_theme(fig, 440))
                if has_partial_years:
                    st.caption(
                        "Certaines années affichent un cumul partiel (< 12 mois couverts par les filtres actifs ou année de mise en service) : "
                        "voir la colonne `Mois_Couverts`."
                    )
            else:
                st.info("Volumes mensuels de voyageurs non disponibles sur la sélection.")

    with tab_perf:
        c3, c4 = st.columns(2, gap="medium")
        with c3:
            if not annual_time.empty:
                fig = px.line(
                    annual_time,
                    x="Annee",
                    y="Temps_Trajet_Moyen_Min",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={"Annee": "Année", "Temps_Trajet_Moyen_Min": "Minutes", "Mode": "Réseau"},
                    title="Temps moyen annuel par réseau",
                )
                render_plotly(apply_plotly_theme(fig, 420))
            else:
                st.info("Aucune donnée annuelle de temps de trajet disponible.")
        with c4:
            if not annual_sat.empty:
                fig = px.line(
                    annual_sat,
                    x="Annee",
                    y="Taux_Saturation_Pct",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={"Annee": "Année", "Taux_Saturation_Pct": "Saturation (%)", "Mode": "Réseau"},
                    title="Saturation annuelle moyenne par réseau",
                )
                render_plotly(apply_plotly_theme(fig, 420))
            else:
                st.info("Aucune donnée annuelle de saturation disponible.")

    section_header("Tableaux annuels agrégés")
    with st.expander("Consulter et exporter les tableaux annuels", expanded=False):
        if not annual_voy.empty:
            st.markdown("**Voyageurs annuels cumulés**")
            render_dataframe(styled_table(annual_voy.round(0)))
            export_csv_button(annual_voy.round(0), "voyageurs_annuels_reseaux.csv", "Exporter voyageurs annuels (CSV)", key="p05_exp_voy")
        if not annual_time.empty:
            st.markdown("**Temps moyen annuel (min)**")
            render_dataframe(styled_table(annual_time.round(2)))
        if not annual_sat.empty:
            st.markdown("**Saturation annuelle moyenne (%)**")
            render_dataframe(styled_table(annual_sat.round(2)))

    reliability_banner(annual_base)
    source_caption("Casa Transports / RATP Dev, ONCF, ADM, M'dina Bus / Casabus Alsa, MEE/DGR")
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
