"""02 — Cartographie territoriale et intelligence géographique (SIG)."""

from __future__ import annotations

from src.section_09_territorial import render_section_09_territorial
from ui.chart_theme import render_dataframe, render_plotly, style_figure, styled_table
from ui.components import page_footer, section_intro
from ui.layouts import render_standard_page_shell


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="PILOTAGE & DÉCISION",
        title="02 — Cartographie territoriale (SIG)",
        objective=(
            "Explorer les réseaux vérifiés OpenStreetMap (Tramway T1–T4, Busway BW1–BW2, rail ONCF, "
            "autoroutes A3–A31, 9 provinces) reliés aux indicateurs territoriaux et aux analyses d'accessibilité UTM 29N."
        ),
        show_active_filters=False,
        require_non_empty=False,
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    render_section_09_territorial(
        full_df=df_full,
        filtered_df=filtered_df,
        style_figure=style_figure,
        render_plotly=render_plotly,
        render_dataframe=render_dataframe,
        styled_table=styled_table,
        section_intro=section_intro,
        show_header=False,
        show_group_tab=False,
        show_sources_tab=False,
    )

    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)


render_page()
