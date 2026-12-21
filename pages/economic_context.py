"""07 — Contexte démographique et économique."""

from __future__ import annotations

import pandas as pd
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

    # MI-029 & AUD-013 : utiliser strictement le segment natif Contexte_Economique_IPC et dédupliquer
    # les covariables annuelles répétées (PIB, chômage, activité) au grain région-année unique (6, 9, 8 ans).
    kpi_items = []
    if not eco_df.empty and "IPC_Transport_Base2017" in eco_df.columns and eco_df["IPC_Transport_Base2017"].notna().any():
        kpi_items.append(
            {
                "label": "IPC Transport moyen",
                "value": format_number(positive_mean(eco_df["IPC_Transport_Base2017"]), 1),
                "unit": "Base 2017",
                "period": f"n = {int(eco_df['IPC_Transport_Base2017'].notna().sum())} obs. mensuelles natives",
                "reliability": "Étiqueté officiel HCP (sans archive locale)",
                "tone": "teal",
            }
        )
    if not eco_df.empty and "IPC_Carburants_Base2017" in eco_df.columns and eco_df["IPC_Carburants_Base2017"].notna().any():
        kpi_items.append(
            {
                "label": "IPC Carburants moyen",
                "value": format_number(positive_mean(eco_df["IPC_Carburants_Base2017"]), 1),
                "unit": "Base 2017",
                "period": f"n = {int(eco_df['IPC_Carburants_Base2017'].notna().sum())} obs. mensuelles natives",
                "reliability": "Étiqueté officiel HCP (sans archive locale)",
                "tone": "amber",
            }
        )

    def _annual_unique_series(df_in: pd.DataFrame, col_name: str) -> pd.Series:
        if df_in.empty or col_name not in df_in.columns or "Annee" not in df_in.columns:
            return pd.Series(dtype=float)
        sub = df_in[["Annee", col_name]].dropna(subset=["Annee", col_name]).copy()
        if sub.empty:
            return pd.Series(dtype=float)
        return sub.groupby("Annee")[col_name].first().sort_index()

    chom_ann = _annual_unique_series(eco_df, "Taux_Chomage_Pct")
    if not chom_ann.empty:
        kpi_items.append(
            {
                "label": "Taux de chômage moyen",
                "value": format_number(float(chom_ann.mean()), 1),
                "unit": "%",
                "period": f"n = {len(chom_ann)} années régionales uniques ({int(chom_ann.index.min())}–{int(chom_ann.index.max())})",
                "reliability": "Palier annuel dédupliqué (AUD-013)",
                "tone": "default",
            }
        )
    gdp_ann = _annual_unique_series(eco_df, "PIB_Regional_MDH")
    if not gdp_ann.empty:
        kpi_items.append(
            {
                "label": "Part du PIB régional",
                "value": format_number(float(gdp_ann.mean()), 1),
                "unit": "% PIB national",
                "period": f"n = {len(gdp_ann)} années régionales uniques ({int(gdp_ann.index.min())}–{int(gdp_ann.index.max())})",
                "reliability": "Col. PIB_Regional_MDH (unité % non MDH)",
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
        if eco_df.empty:
            st.info(
                "Le segment natif « Contexte Économique & IPC » est exclu par les filtres actifs. "
                "Les colonnes IPC diffusées sur d'autres segments ne sont volontairement pas lues en remplacement (MI-029)."
            )
        else:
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

            act_ann = _annual_unique_series(eco_df, "Taux_Activite_Pct")
            if not chom_ann.empty or not gdp_ann.empty or not act_ann.empty:
                st.caption(
                    "Note AUD-013 : `PIB_Regional_MDH` (part en % du PIB national, "
                    f"n = {len(gdp_ann)} années), `Taux_Chomage_Pct` (n = {len(chom_ann)} années) et "
                    f"`Taux_Activite_Pct` (n = {len(act_ann)} années) sont des indicateurs régionaux annuels "
                    "répétés mensuellement sur Casablanca et Settat ; ils sont dédupliqués au grain région-année "
                    "pour éviter tout gonflement artificiel d'effectif."
                )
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

            act_ann = _annual_unique_series(eco_df, "Taux_Activite_Pct")
            if not chom_ann.empty or not gdp_ann.empty or not act_ann.empty:
                st.caption(
                    "Note AUD-013 : `PIB_Regional_MDH` (part en % du PIB national, "
                    f"n = {len(gdp_ann)} années), `Taux_Chomage_Pct` (n = {len(chom_ann)} années) et "
                    f"`Taux_Activite_Pct` (n = {len(act_ann)} années) sont des indicateurs régionaux annuels "
                    "répétés mensuellement sur Casablanca et Settat ; ils sont dédupliqués au grain région-année "
                    "pour éviter tout gonflement artificiel d'effectif."
                )

    combined = filtered_df[filtered_df["Segment"].isin({"Contexte_Demographique", "Contexte_Economique_IPC"})]
    reliability_banner(combined if not combined.empty else filtered_df)
    source_caption(
        "HCP RGPH (1960–2024), HCP Base de Données Statistiques IPC Base 2017 (2017–2026)",
        "La colonne PIB_Regional_MDH exprime la part du PIB régional dans le PIB national (%).",
    )
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
