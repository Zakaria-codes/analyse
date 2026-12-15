"""07 — Contexte démographique et économique."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from ui.chart_theme import apply_plotly_theme, format_number, positive_mean, render_plotly
from ui.components import empty_state, kpi_row, page_footer, reliability_banner, source_caption
from ui.layouts import render_standard_page_shell
from ui.theme import COLORS


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="ANALYSE DES MOBILITÉS",
        title="07 — Contexte démographique et économique",
        objective=(
            "Mettre en perspective les flux de mobilité avec la croissance démographique (RGPH 1960–2024) "
            "et les indices officiels des prix à la consommation Transport & Carburants (HCP Base 2017, 2017–2026)."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    demo_df = filtered_df[filtered_df["Segment"] == "Contexte_Demographique"].copy()
    eco_df = filtered_df[filtered_df["Segment"] == "Contexte_Economique_IPC"].copy()

    if demo_df.empty and eco_df.empty:
        empty_state(
            "Aucune observation démographique ou économique dans la sélection",
            "Activez la famille « Contexte Démo & Économique » ou réinitialisez les filtres latéraux.",
        )
        page_footer()
        return

    macro_source = eco_df if not eco_df.empty else filtered_df
    kpi_items = []
    if macro_source["IPC_Transport_Base2017"].notna().any():
        kpi_items.append(
            {
                "label": "IPC Transport moyen",
                "value": format_number(positive_mean(macro_source["IPC_Transport_Base2017"]), 1),
                "unit": "Base 2017",
                "reliability": "HCP Officiel",
                "tone": "teal",
            }
        )
    if macro_source["IPC_Carburants_Base2017"].notna().any():
        kpi_items.append(
            {
                "label": "IPC Carburants moyen",
                "value": format_number(positive_mean(macro_source["IPC_Carburants_Base2017"]), 1),
                "unit": "Base 2017",
                "reliability": "HCP Officiel",
                "tone": "amber",
            }
        )
    if macro_source["Taux_Chomage_Pct"].notna().any():
        kpi_items.append(
            {
                "label": "Taux de chômage moyen",
                "value": format_number(positive_mean(macro_source["Taux_Chomage_Pct"]), 1),
                "unit": "%",
                "reliability": "HCP Régional",
                "tone": "default",
            }
        )
    if macro_source["PIB_Regional_MDH"].notna().any():
        kpi_items.append(
            {
                "label": "Part du PIB régional",
                "value": format_number(positive_mean(macro_source["PIB_Regional_MDH"]), 1),
                "unit": "% PIB national",
                "reliability": "Colonne PIB_Regional_MDH",
                "tone": "success",
            }
        )
    if kpi_items:
        kpi_row(kpi_items)

    tab_demo, tab_eco = st.tabs(["Démographie, Urbanisation & Ménages (RGPH)", "IPC Transport, Carburants & Indicateurs Macro"])

    with tab_demo:
        if demo_df.empty:
            st.info("Aucune observation « Contexte Démographique (RGPH) » dans la sélection.")
        else:
            demo_metrics = {
                "Population totale": "Population_Totale",
                "Nombre de ménages": "Nombre_Menages",
                "Population urbaine": "Population_Urbaine",
                "Taux d'urbanisation (%)": "Taux_Urbanisation_Pct",
            }
            avail = {k: v for k, v in demo_metrics.items() if demo_df[v].notna().any()}
            chosen = st.selectbox("Indicateur démographique", list(avail.keys()), key="p07_demo_select")
            col = avail[chosen]
            d_plot = demo_df.dropna(subset=[col]).sort_values("Date")
            fig = px.line(
                d_plot,
                x="Date",
                y=col,
                color="Zone",
                labels={"Date": "Date", col: chosen, "Zone": "Territoire"},
                title=f"Trajectoire démographique : {chosen}",
            )
            render_plotly(apply_plotly_theme(fig, 460))
            st.caption(
                "Note : « Grand Casablanca » retrace la série métropolitaine historique (1960–2014), "
                "tandis que les préfectures et provinces détaillent Casablanca–Settat jusqu'en 2024."
            )

    with tab_eco:
        ipc_data = macro_source.dropna(subset=["IPC_Transport_Base2017", "IPC_Carburants_Base2017"], how="all").sort_values("Date")
        if ipc_data.empty:
            st.info("Aucune donnée d'IPC Transport ou Carburants disponible sur la période sélectionnée.")
        elif not eco_df.empty:
            ec1, ec2 = st.columns(2, gap="medium")
            with ec1:
                fig = px.line(
                    eco_df.sort_values("Date"),
                    x="Date",
                    y="IPC_Transport_Base2017",
                    color="Zone",
                    labels={"Date": "Date", "IPC_Transport_Base2017": "IPC Transport (Base 100 = 2017)", "Zone": "Ville"},
                    title="IPC Transport (Base 2017 = 100)",
                )
                fig.add_hline(y=100, line_dash="dot", line_color=COLORS["muted"])
                render_plotly(apply_plotly_theme(fig, 400))
            with ec2:
                fig = px.line(
                    eco_df.sort_values("Date"),
                    x="Date",
                    y="IPC_Carburants_Base2017",
                    color="Zone",
                    labels={"Date": "Date", "IPC_Carburants_Base2017": "IPC Carburants (Base 100 = 2017)", "Zone": "Ville"},
                    title="IPC Carburants (Base 2017 = 100)",
                )
                fig.add_hline(y=100, line_dash="dot", line_color=COLORS["muted"])
                render_plotly(apply_plotly_theme(fig, 400))
        else:
            annual_macro = ipc_data.groupby("Annee", as_index=False)[["IPC_Transport_Base2017", "IPC_Carburants_Base2017"]].mean()
            fig = px.line(
                annual_macro,
                x="Annee",
                y=["IPC_Transport_Base2017", "IPC_Carburants_Base2017"],
                markers=True,
                labels={"value": "Indice Base 2017", "Annee": "Année", "variable": "Indice"},
                title="Évolution annuelle moyenne des indices IPC Transport & Carburants",
            )
            render_plotly(apply_plotly_theme(fig, 400))

    combined = filtered_df[filtered_df["Segment"].isin({"Contexte_Demographique", "Contexte_Economique_IPC"})]
    reliability_banner(combined if not combined.empty else filtered_df)
    source_caption(
        "HCP RGPH (1960–2024), HCP Base de Données Statistiques IPC Base 2017 (2017–2026)",
        "La colonne PIB_Regional_MDH exprime la part du PIB régional dans le PIB national (%).",
    )
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
