"""06 — Analyse statistique ciblée (4 modules directs)."""

from __future__ import annotations

from src.statistical_dashboard import render_statistical_intelligence_section
from ui.components import page_footer
from ui.layouts import render_standard_page_shell


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="DATA SCIENCE & PRÉVISION",
        title="06 — Analyse statistique ciblée",
        objective=(
            "Exploration statistique en 4 modules directs : distributions et sensibilité à la fiabilité, "
            "tendances et saisonnalité (STL, ruptures, officiel vs reconstruit), corrélations brutes vs "
            "différenciées (Δ1 + FDR) et tests d'hypothèses / régressions chronologiques."
        ),
        show_active_filters=False,
        require_non_empty=False,
    )
    if ctx is None:
        return
    df_full, _ = ctx

    render_statistical_intelligence_section(df_full, show_banner=False)
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)


render_page()
