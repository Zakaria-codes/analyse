"""05 — Contexte démographique et économique."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ui.chart_theme import apply_plotly_theme, format_number, positive_mean, render_plotly
from ui.components import empty_state, kpi_row, page_footer, reliability_banner, section_header, source_caption
from ui.layouts import render_standard_page_shell
from ui.theme import COLORS


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="ANALYSE DES MOBILITÉS",
        title="05 — Contexte démographique & économique",
        objective=(
            "Mettre en perspective les mobilités avec la croissance démographique (RGPH 1960–2024), "
            "les indices officiels HCP des prix Transport & Carburants (2017–2026) et les indicateurs macro régionaux."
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
        page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)
        return

    def _annual_unique_series(df_in: pd.DataFrame, col_name: str) -> pd.Series:
        if df_in.empty or col_name not in df_in.columns or "Annee" not in df_in.columns:
            return pd.Series(dtype=float)
        sub = df_in[["Annee", col_name]].dropna(subset=["Annee", col_name]).copy()
        if sub.empty:
            return pd.Series(dtype=float)
        return sub.groupby("Annee")[col_name].first().sort_index()

    kpi_items = []
    if not eco_df.empty and "IPC_Transport_Base2017" in eco_df.columns and eco_df["IPC_Transport_Base2017"].notna().any():
        kpi_items.append(
            {
                "label": "IPC Transport moyen",
                "value": format_number(positive_mean(eco_df["IPC_Transport_Base2017"]), 1),
                "unit": "Base 2017",
                "period": f"{int(eco_df['IPC_Transport_Base2017'].notna().sum())} obs. mensuelles natives",
                "reliability": "Série officielle HCP",
                "tone": "teal",
            }
        )
    if not eco_df.empty and "IPC_Carburants_Base2017" in eco_df.columns and eco_df["IPC_Carburants_Base2017"].notna().any():
        kpi_items.append(
            {
                "label": "IPC Carburants moyen",
                "value": format_number(positive_mean(eco_df["IPC_Carburants_Base2017"]), 1),
                "unit": "Base 2017",
                "period": f"{int(eco_df['IPC_Carburants_Base2017'].notna().sum())} obs. mensuelles natives",
                "reliability": "Série officielle HCP",
                "tone": "amber",
            }
        )

    chom_ann = _annual_unique_series(eco_df, "Taux_Chomage_Pct")
    if not chom_ann.empty:
        kpi_items.append(
            {
                "label": "Taux de chômage moyen",
                "value": format_number(float(chom_ann.mean()), 1),
                "unit": "%",
                "period": f"{len(chom_ann)} années régionales ({int(chom_ann.index.min())}–{int(chom_ann.index.max())})",
                "reliability": "Indicateur annuel dédupliqué",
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
                "period": f"{len(gdp_ann)} années régionales ({int(gdp_ann.index.min())}–{int(gdp_ann.index.max())})",
                "reliability": "Comptes régionaux HCP (annuel)",
                "tone": "success",
            }
        )
    act_ann = _annual_unique_series(eco_df, "Taux_Activite_Pct")

    if kpi_items:
        kpi_row(kpi_items)

    tab_demo, tab_eco = st.tabs(
        [
            "Démographie, Urbanisation & Ménages (RGPH)",
            "IPC Transport, Carburants & Macroéconomie",
        ]
    )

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
            show_markers = col in ("Population_Urbaine", "Taux_Urbanisation_Pct")
            fig = px.line(
                d_plot,
                x="Date",
                y=col,
                color="Zone",
                markers=show_markers,
                labels={"Date": "Date", col: chosen, "Zone": "Territoire"},
                title=f"Trajectoire démographique : {chosen}",
            )
            # Annotation claire de la réforme territoriale 2014 (Grand Casablanca → Casablanca–Settat)
            if not d_plot.empty and int(d_plot["Annee"].min()) <= 2014 <= int(d_plot["Annee"].max()):
                fig.add_vline(
                    x=pd.Timestamp("2014-09-01"),
                    line_dash="dot",
                    line_color=COLORS["amber"],
                    line_width=1.6,
                )
                fig.add_annotation(
                    x=pd.Timestamp("2014-09-01"),
                    y=1.0,
                    yref="paper",
                    text="Réforme 2014 (RGPH)",
                    showarrow=False,
                    xanchor="left",
                    yanchor="top",
                    font=dict(size=10.5, color=COLORS["amber"]),
                    bgcolor="rgba(255,255,255,0.85)",
                )
            render_plotly(apply_plotly_theme(fig, 450), key="p05_demo_line")
            if col == "Population_Urbaine":
                st.caption(
                    "Note : les 9 points RGPH 2024 (sept. 2024, total 5 633 748 urbains) sont issus du classeur primaire HCP vérifié "
                    "(intégrés en couche analytique dérivée sans extrapolation aux autres mois ; CSV brut intact). "
                    "La série « Grand Casablanca » retrace l'historique 1960–2004."
                )
            elif col == "Taux_Urbanisation_Pct":
                st.caption(
                    "Note : les 9 taux RGPH 2024 (sept. 2024, taux régional 73,27 %) sont calculés en couche dérivée "
                    "(Population_Urbaine / Population_Totale × 100 — statut CALCULEE_SUR_REELLES, distinct de la population urbaine officielle) "
                    "sans extrapolation aux autres mois."
                )
            else:
                st.caption(
                    "Note : « Grand Casablanca » retrace la série métropolitaine historique (1960–2014), tandis que les 9 préfectures "
                    "et provinces détaillent la région Casablanca–Settat à partir du RGPH 2014 jusqu'en 2024."
                )

    with tab_eco:
        if eco_df.empty:
            st.info(
                "Le segment natif « Contexte Économique & IPC » est exclu par les filtres actifs. "
                "Les colonnes IPC diffusées sur d'autres segments ne sont pas utilisées en remplacement."
            )
        else:
            ec1, ec2 = st.columns(2, gap="medium")
            with ec1:
                fig_t = px.line(
                    eco_df.sort_values("Date"),
                    x="Date",
                    y="IPC_Transport_Base2017",
                    color="Zone",
                    labels={"Date": "Date", "IPC_Transport_Base2017": "IPC Transport (Base 100 = 2017)", "Zone": "Ville"},
                    title="IPC Transport — Casablanca & Settat (Base 2017 = 100)",
                )
                fig_t.add_hline(y=100, line_dash="dot", line_color=COLORS["muted"])
                render_plotly(apply_plotly_theme(fig_t, 390), key="p05_ipc_trans")

            with ec2:
                fig_f = px.line(
                    eco_df.sort_values("Date"),
                    x="Date",
                    y="IPC_Carburants_Base2017",
                    color="Zone",
                    labels={"Date": "Date", "IPC_Carburants_Base2017": "IPC Carburants (Base 100 = 2017)", "Zone": "Ville"},
                    title="IPC Carburants — Casablanca & Settat (Base 2017 = 100)",
                )
                fig_f.add_hline(y=100, line_dash="dot", line_color=COLORS["muted"])
                render_plotly(apply_plotly_theme(fig_f, 390), key="p05_ipc_fuel")

            # Graphique annuel des indicateurs macroéconomiques régionaux dédupliqués (Chômage, Activité, Part PIB)
            if not chom_ann.empty or not gdp_ann.empty or not act_ann.empty:
                section_header(
                    "Indicateurs macroéconomiques régionaux annuels (dédupliqués)",
                    "Séries annuelles uniques pour la région Casablanca–Settat (sans gonflement mensuel).",
                )
                fig_macro = go.Figure()
                if not gdp_ann.empty:
                    fig_macro.add_trace(
                        go.Scatter(
                            x=gdp_ann.index.astype(int),
                            y=gdp_ann.values,
                            mode="lines+markers",
                            name="Part du PIB national (%)",
                            line=dict(color=COLORS["teal"], width=2.4),
                        )
                    )
                if not act_ann.empty:
                    fig_macro.add_trace(
                        go.Scatter(
                            x=act_ann.index.astype(int),
                            y=act_ann.values,
                            mode="lines+markers",
                            name="Taux d'activité (%)",
                            line=dict(color=COLORS["steel"], width=2.2),
                        )
                    )
                if not chom_ann.empty:
                    fig_macro.add_trace(
                        go.Scatter(
                            x=chom_ann.index.astype(int),
                            y=chom_ann.values,
                            mode="lines+markers",
                            name="Taux de chômage (%)",
                            line=dict(color=COLORS["amber"], width=2.2),
                        )
                    )
                fig_macro.update_xaxes(title_text="Année", dtick=1)
                fig_macro.update_yaxes(title_text="Pourcentage (%)")
                fig_macro.update_layout(title="Évolution annuelle : Part du PIB national, Taux d'activité et Chômage (%)")
                render_plotly(apply_plotly_theme(fig_macro, 360), key="p05_macro_ann")

                # UNE SEULE note méthodologique claire (corrige la note dupliquée)
                st.caption(
                    f"Déduplication annuelle : Part du PIB régional ({len(gdp_ann)} ans), Taux de chômage ({len(chom_ann)} ans) "
                    f"et Taux d'activité ({len(act_ann)} ans) sont publiés annuellement par le HCP et ramenés au grain région-année unique."
                )

    combined = filtered_df[filtered_df["Segment"].isin({"Contexte_Demographique", "Contexte_Economique_IPC"})]
    reliability_banner(combined if not combined.empty else filtered_df)
    source_caption(
        "HCP RGPH (1960–2024), HCP Base de Données Statistiques IPC Base 2017 (2017–2026) & Comptes régionaux",
        "La part du PIB régional dans le PIB national est exprimée en %.",
    )
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)


render_page()
