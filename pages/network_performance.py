"""04 — Performance comparative des réseaux."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from ui.chart_theme import (
    apply_plotly_theme,
    compute_transport_comparison,
    render_dataframe,
    render_plotly,
    styled_table,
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
from ui.theme import MODE_COLORS


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="ANALYSE DES MOBILITÉS",
        title="04 — Performance comparative des réseaux",
        objective=(
            "Comparer les indicateurs moyens d'exploitation des réseaux actifs (temps de trajet, saturation, "
            "fréquentation, linéaire, flotte et tarif moyen) hors valeurs nulles pré-ouverture."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    include_benchmarks = st.checkbox(
        "Inclure les benchmarks nationaux (Train National ONCF & Autoroutes ADM)",
        value=False,
        key="p04_include_benchmarks",
    )
    comparison_df = compute_transport_comparison(filtered_df, include_benchmarks=include_benchmarks)

    if comparison_df.empty:
        empty_state(
            "Aucun réseau de transport actif pour établir le comparatif",
            "Activez la famille « Mobilité & Réseaux Régionaux » ou réinitialisez les filtres globaux.",
        )
        page_footer()
        return

    # KPIs de synthèse comparative
    kpi_items = [
        {"label": "Réseaux comparés", "value": str(len(comparison_df)), "unit": "modes", "tone": "teal"},
    ]
    sub_sat = comparison_df.dropna(subset=["Saturation moyenne (%)"])
    if not sub_sat.empty:
        top_sat = sub_sat.loc[sub_sat["Saturation moyenne (%)"].idxmax()]
        kpi_items.append(
            {
                "label": "Saturation maximale",
                "value": f"{top_sat['Saturation moyenne (%)']:.1f}",
                "unit": "%",
                "period": str(top_sat["Mode de transport"]),
                "tone": "amber",
            }
        )
    sub_time = comparison_df.dropna(subset=["Temps moyen (min)"])
    if not sub_time.empty:
        fast_t = sub_time.loc[sub_time["Temps moyen (min)"].idxmin()]
        kpi_items.append(
            {
                "label": "Temps de trajet le plus court",
                "value": f"{fast_t['Temps moyen (min)']:.1f}",
                "unit": "min",
                "period": str(fast_t["Mode de transport"]),
                "tone": "success",
            }
        )
    sub_idx = comparison_df.dropna(subset=["Indice Base 100 moyen"])
    if not sub_idx.empty:
        top_idx = sub_idx.loc[sub_idx["Indice Base 100 moyen"].idxmax()]
        kpi_items.append(
            {
                "label": "Meilleur indice Base 100",
                "value": f"{top_idx['Indice Base 100 moyen']:.1f}",
                "unit": "pts",
                "period": str(top_idx["Mode de transport"]),
                "tone": "default",
            }
        )
    kpi_row(kpi_items)

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        if not sub_time.empty:
            fig = px.bar(
                sub_time.sort_values("Temps moyen (min)", ascending=False),
                x="Mode de transport",
                y="Temps moyen (min)",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text_auto=".1f",
                title="Temps moyen de trajet par réseau (minutes)",
            )
            fig.update_layout(showlegend=False)
            render_plotly(apply_plotly_theme(fig, 410))
        elif not sub_idx.empty:
            fig = px.bar(
                sub_idx.sort_values("Indice Base 100 moyen", ascending=False),
                x="Mode de transport",
                y="Indice Base 100 moyen",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text_auto=".1f",
                title="Indice moyen de fréquentation (Base 100)",
            )
            fig.update_layout(showlegend=False)
            render_plotly(apply_plotly_theme(fig, 410))
        else:
            st.info("Temps moyen de trajet non renseigné sur ce sous-ensemble.")

    with c2:
        if not sub_sat.empty:
            fig = px.bar(
                sub_sat.sort_values("Saturation moyenne (%)", ascending=False),
                x="Mode de transport",
                y="Saturation moyenne (%)",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text_auto=".1f",
                title="Saturation moyenne par réseau (%)",
            )
            fig.update_layout(showlegend=False)
            render_plotly(apply_plotly_theme(fig, 410))
        else:
            sub_km = comparison_df.dropna(subset=["Réseau moyen (km)"])
            if not sub_km.empty:
                fig = px.bar(
                    sub_km.sort_values("Réseau moyen (km)", ascending=False),
                    x="Mode de transport",
                    y="Réseau moyen (km)",
                    color="Mode de transport",
                    color_discrete_map=MODE_COLORS,
                    text_auto=".1f",
                    title="Linéaire moyen de réseau (km)",
                )
                fig.update_layout(showlegend=False)
                render_plotly(apply_plotly_theme(fig, 410))
            else:
                st.info("Taux de saturation non renseigné sur ce sous-ensemble.")

    section_header("Tableau comparatif multimodal détaillé")
    render_dataframe(styled_table(comparison_df.round(2)))
    export_csv_button(comparison_df.round(2), "comparatif_performance_reseaux.csv", "Exporter le comparatif (CSV)", key="p04_export")

    transport_sub = filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)]
    reliability_banner(transport_sub)
    source_caption(
        "Casa Transports / RATP Dev, M'dina Bus / Casabus Alsa, ONCF, ADM, MEE/DGR",
        "Les flux journaliers expriment des voyageurs/jour (collectifs) ou des véhicules/jour (axes routiers).",
    )
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
