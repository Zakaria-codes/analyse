"""08 — Analyse statistique avancée et intelligence des mobilités."""

from __future__ import annotations

import streamlit as st

from src.statistical_dashboard import render_statistical_intelligence_section
from ui.components import callout_box, page_footer, section_header
from ui.layouts import render_standard_page_shell


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="DATA SCIENCE & INTELLIGENCE PRÉDICTIVE",
        title="08 — Analyse statistique avancée",
        objective=(
            "Moteur statistique complet en 5 pôles (10 modules analytiques) exécuté sur le jeu de données "
            "de production consolidé : distributions, corrélations brutes vs détrendées, séries temporelles "
            "STL/ADF/KPSS, tests d'hypothèses, régressions chronologiques, ACP/clustering territorial et fiabilité."
        ),
        show_active_filters=False,
        require_non_empty=False,
    )
    if ctx is None:
        return
    df_full, _ = ctx

    render_statistical_intelligence_section(df_full, show_banner=False)

    section_header(
        "Précautions de sensibilité liées à la reconstruction historique",
        "Rappel des enseignements établis lors de la consolidation v1.1.0 (détails dans reports/STATISTICAL_SENSITIVITY_ANALYSIS.md).",
    )
    with st.expander("Voir les conclusions sensibles aux hypothèses de reconstruction", expanded=False):
        callout_box(
            "Corrélation ne vaut jamais causalité — ni authenticité mensuelle",
            "93,13 % des observations mensuelles du jeu de données sont reconstruites (bilans annuels désagrégés, "
            "interpolations intercensitaires ou estimations calibrées). La consolidation v1.1.0 a notamment éliminé "
            "un artefact majeur sur la sécurité routière 2016–2020 où un profil saisonnier partagé produisait une "
            "corrélation artificielle Accidents vs Décès de r = +0,824 (ramenée à r = -0,256 sans saisonnalité imposée). "
            "Pour toute inférence haute fréquence, utilisez le sélecteur de mode de fiabilité (Officielles uniquement) "
            "ou agrégez à l'échelle annuelle.",
            warning=True,
        )

    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
