"""03 — Dynamique temporelle des déplacements et de l'offre."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from ui.chart_theme import (
    apply_plotly_theme,
    build_series_column,
    format_number,
    positive_mean,
    render_plotly,
)
from ui.components import (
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


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="ANALYSE DES MOBILITÉS",
        title="03 — Dynamique temporelle des déplacements",
        objective=(
            "Analyser l'évolution mensuelle de la fréquentation, de l'indice Base 100, des temps de trajet, "
            "de la saturation et de l'offre exploitée (linéaire, flotte, stations, tarifs)."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    # Filtres contextuels pertinents
    c1, c2 = st.columns(2)
    with c1:
        include_benchmarks = st.checkbox(
            "Inclure les benchmarks nationaux (Train National ONCF & Autoroutes ADM)",
            value=False,
            key="p03_include_benchmarks",
        )
    with c2:
        exclude_zeros = st.checkbox(
            "Masquer les mois antérieurs à la mise en service (valeurs = 0)",
            value=True,
            key="p03_exclude_zeros",
        )

    transport_df = (
        filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)]
        .dropna(subset=["Date"])
        .sort_values("Date")
        .copy()
    )
    if not include_benchmarks:
        transport_df = transport_df[~transport_df["Est_Benchmark_National"]]

    if transport_df.empty:
        empty_state(
            "Aucune série de réseau de transport dans les filtres actuels",
            "Activez la famille « Mobilité & Réseaux Régionaux » ou réinitialisez les filtres latéraux.",
        )
        page_footer()
        return

    # KPIs contextuels
    kpi_row(
        [
            {
                "label": "Réseaux actifs",
                "value": str(int(transport_df["Mode"].nunique())),
                "unit": "réseaux",
                "period": f"{int(transport_df['Annee'].min())}–{int(transport_df['Annee'].max())}",
                "tone": "teal",
            },
            {
                "label": "Indice Base 100 moyen",
                "value": format_number(positive_mean(transport_df["Indice_Frequentation_Base100"]), 1),
                "unit": "pts",
                "period": "Hors zéros pré-ouverture",
                "tone": "default",
            },
            {
                "label": "Temps moyen de trajet",
                "value": format_number(positive_mean(transport_df["Temps_Trajet_Moyen_Min"]), 1),
                "unit": "min",
                "period": "Tram, Busway, TNR, A3–A31",
                "tone": "default",
            },
            {
                "label": "Saturation moyenne",
                "value": format_number(positive_mean(transport_df["Taux_Saturation_Pct"]), 1),
                "unit": "%",
                "period": "Réseaux documentés",
                "tone": "amber",
            },
        ]
    )

    tab_flux, tab_mois, tab_idx, tab_time, tab_sat, tab_supply = st.tabs(
        [
            "Flux journaliers",
            "Voyageurs mensuels",
            "Indice Base 100",
            "Temps de trajet",
            "Taux de saturation",
            "Offre, Flotte & Tarifs",
        ]
    )

    with tab_flux:
        col = "Usagers_ou_Vehicules_Jour_Estime"
        data = transport_df.dropna(subset=[col]).copy()
        if exclude_zeros:
            data = data[data[col] > 0]
        if data.empty:
            st.info("Aucune donnée de flux journalier disponible pour cette sélection.")
        else:
            data = build_series_column(data)
            use_mode_color = data["Serie"].equals(data["Mode"])
            fig = px.line(
                data,
                x="Date",
                y=col,
                color="Mode" if use_mode_color else "Serie",
                color_discrete_map=MODE_COLORS if use_mode_color else None,
                hover_data=["Zone", "Statut_Label", "Source_Reference"],
                labels={"Date": "Date", col: "Usagers ou véhicules / jour", "Mode": "Réseau", "Serie": "Réseau — Zone"},
                title="Évolution mensuelle des flux journaliers estimés",
            )
            render_plotly(apply_plotly_theme(fig, 460))
            tcsp_flux = data[data["Segment"] == "TCSP_Casa_Combine"]
            if not tcsp_flux.empty:
                tcsp_span = (
                    f"{int(tcsp_flux['Annee'].min())}"
                    if tcsp_flux["Annee"].min() == tcsp_flux["Annee"].max()
                    else f"{int(tcsp_flux['Annee'].min())}–{int(tcsp_flux['Annee'].max())}"
                )
                tcsp_note = f" « TCSP Combiné » couvre les flux positifs mesurés sur {tcsp_span} ({len(tcsp_flux)} mois)."
            else:
                tcsp_note = ""
            st.caption(
                "Note : les réseaux collectifs expriment des voyageurs/jour, tandis que les axes routiers "
                "(Autoroutes A3–A31, Postes permanents) expriment des véhicules/jour (TMJA)." + tcsp_note
            )

    with tab_mois:
        col = "Voyageurs_Mois"
        data = transport_df.dropna(subset=[col]).copy()
        if exclude_zeros:
            data = data[data[col] > 0]
        if data.empty:
            st.info("Aucune donnée de voyageurs mensuels disponible pour cette sélection.")
        else:
            data = build_series_column(data)
            use_mode_color = data["Serie"].equals(data["Mode"])
            fig = px.line(
                data,
                x="Date",
                y=col,
                color="Mode" if use_mode_color else "Serie",
                color_discrete_map=MODE_COLORS if use_mode_color else None,
                hover_data=["Zone", "Statut_Label"],
                labels={"Date": "Date", col: "Voyageurs / mois", "Mode": "Réseau", "Serie": "Réseau — Zone"},
                title="Évolution du volume mensuel de voyageurs (transports collectifs)",
            )
            render_plotly(apply_plotly_theme(fig, 460))
            tcsp_mois = data[data["Segment"] == "TCSP_Casa_Combine"]
            if not tcsp_mois.empty:
                tcsp_m_span = (
                    f"{int(tcsp_mois['Annee'].min())}"
                    if tcsp_mois["Annee"].min() == tcsp_mois["Annee"].max()
                    else f"{int(tcsp_mois['Annee'].min())}–{int(tcsp_mois['Annee'].max())}"
                )
                st.caption(
                    f"Couverture dynamique : « TCSP Combiné (Tramway + Busway) » couvre les voyageurs mensuels positifs "
                    f"sur {tcsp_m_span} ({len(tcsp_mois)} mois)."
                )

    with tab_idx:
        col = "Indice_Frequentation_Base100"
        data = transport_df.dropna(subset=[col]).copy()
        if exclude_zeros:
            data = data[data[col] > 0]
        if data.empty:
            st.info("Aucun indice de fréquentation Base 100 disponible pour cette sélection.")
        else:
            data = build_series_column(data)
            use_mode_color = data["Serie"].equals(data["Mode"])
            fig = px.line(
                data,
                x="Date",
                y=col,
                color="Mode" if use_mode_color else "Serie",
                color_discrete_map=MODE_COLORS if use_mode_color else None,
                hover_data=["Zone", "Statut_Label"],
                labels={"Date": "Date", col: "Indice (Base 100)", "Mode": "Réseau", "Serie": "Réseau — Zone"},
                title="Dynamique comparée sur indice normalisé (Base 100)",
            )
            fig.add_hline(y=100, line_dash="dot", line_color=COLORS["muted"], annotation_text="Base 100", annotation_position="top left")
            render_plotly(apply_plotly_theme(fig, 460))
            st.caption("L'indice Base 100 neutralise l'hétérogénéité d'unités (voyageurs vs véhicules).")

    with tab_time:
        col = "Temps_Trajet_Moyen_Min"
        data = transport_df[transport_df[col] > 0].dropna(subset=[col]).copy()
        if data.empty:
            st.info("Temps moyen de trajet disponible sur Tramway, Busway, Train TNR Casa–Settat et Autoroutes A3–A31.")
        else:
            fig = px.line(
                data,
                x="Date",
                y=col,
                color="Mode",
                markers=True,
                color_discrete_map=MODE_COLORS,
                hover_data=["Zone", "Capacite_Infra"],
                labels={"Date": "Date", col: "Temps moyen (minutes)", "Mode": "Réseau"},
                title="Évolution mensuelle du temps moyen de trajet",
            )
            render_plotly(apply_plotly_theme(fig, 420))

    with tab_sat:
        col = "Taux_Saturation_Pct"
        data = transport_df[transport_df[col] > 0].dropna(subset=[col]).copy()
        if data.empty:
            st.info("Taux de saturation disponible sur Tramway, Busway, Train TNR Casa–Settat et Autoroutes A3–A31.")
        else:
            fig = px.line(
                data,
                x="Date",
                y=col,
                color="Mode",
                markers=True,
                color_discrete_map=MODE_COLORS,
                hover_data=["Zone", "Capacite_Infra"],
                labels={"Date": "Date", col: "Taux de saturation (%)", "Mode": "Réseau"},
                title="Évolution mensuelle du taux de saturation",
            )
            render_plotly(apply_plotly_theme(fig, 420))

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
            sdata = build_series_column(sdata)
            use_mode_color = sdata["Serie"].equals(sdata["Mode"])
            fig = px.line(
                sdata,
                x="Date",
                y=scol,
                color="Mode" if use_mode_color else "Serie",
                color_discrete_map=MODE_COLORS if use_mode_color else None,
                hover_data=["Zone", "Capacite_Infra"],
                labels={"Date": "Date", scol: chosen, "Mode": "Réseau", "Serie": "Réseau — Zone"},
                title=f"Évolution de l'offre : {chosen}",
            )
            render_plotly(apply_plotly_theme(fig, 420))

    section_header("Traçabilité & export")
    reliability_banner(transport_df)
    export_csv_button(
        transport_df[["Date", "Mode", "Zone", "Usagers_ou_Vehicules_Jour_Estime", "Voyageurs_Mois", "Indice_Frequentation_Base100", "Taux_Saturation_Pct", "Temps_Trajet_Moyen_Min", "Statut_Label", "Source_Reference"]],
        "dynamique_temporelle_mobilite.csv",
        "Exporter les séries temporelles filtrées (CSV)",
        key="p03_export",
    )
    source_caption("Casa Transports / RATP Dev, M'dina Bus / Casabus Alsa, ONCF, ADM, MEE/DGR, Wilaya")
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
