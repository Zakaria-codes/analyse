"""08 — Analyse statistique avancée et intelligence des mobilités."""

from __future__ import annotations

from src.statistical_dashboard import render_statistical_intelligence_section
from ui.components import page_footer
from ui.layouts import render_standard_page_shell


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="DATA SCIENCE & INTELLIGENCE PRÉDICTIVE",
        title="08 — Analyse statistique avancée",
        objective=(
            "Moteur statistique complet en 5 pôles (10 modules analytiques) : distributions, corrélations "
            "brutes vs détrendées, séries temporelles STL/ADF/KPSS, tests d'hypothèses, régressions chronologiques, "
            "ACP/clustering territorial et analyse de fiabilité."
        ),
        show_active_filters=False,
        require_non_empty=False,
    )
    if ctx is None:
        return
    df_full, _ = ctx

    render_statistical_intelligence_section(df_full, show_banner=False)
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
