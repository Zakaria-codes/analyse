"""08 — Analyse statistique avancée et intelligence des mobilités."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.reconstruction.sensitivity import run_statistical_sensitivity
from src.statistical_dashboard import render_statistical_intelligence_section
from ui.chart_theme import render_dataframe, styled_table
from ui.components import callout_box, page_footer, section_header
from ui.data_context import load_candidate_dataset
from ui.layouts import render_standard_page_shell


@st.cache_data(show_spinner=False, max_entries=4)
def _cached_reconstruction_sensitivity(orig_df: pd.DataFrame, cand_df: pd.DataFrame) -> dict:
    return run_statistical_sensitivity(orig_df, cand_df, validation_out=None, seed=42)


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

    cand_df = load_candidate_dataset()
    active_df = df_full
    if not cand_df.empty:
        ds_ver = st.radio(
            "Jeu de données analysé par le moteur statistique",
            options=["original", "candidate"],
            format_func=lambda v: (
                "Original de production (`mobilite_casa_settat_final.csv` — défaut)"
                if v == "original"
                else "Candidat reconstruit (`data/reconstruction/mobilite_casa_settat_candidate.csv` — lecture seule)"
            ),
            horizontal=True,
            key="p08_ds_version",
        )
        if ds_ver == "candidate":
            active_df = cand_df
            callout_box(
                "Mode actif : Jeu de données CANDIDAT",
                "Les calculs statistiques ci-dessous utilisent le jeu de données candidat (taux d'authenticité "
                "inchangé à 6,87 %). Une corrélation plus forte ou une p-valeur plus faible ne prouvent pas une "
                "authenticité supérieure.",
                warning=False,
            )

    render_statistical_intelligence_section(active_df, show_banner=False)

    if not cand_df.empty:
        section_header(
            "Sensibilité statistique à la reconstruction : Original vs Candidat",
            "Identifie les indicateurs et corrélations dont les conclusions varient selon la méthode de reconstruction historique.",
        )
        with st.expander("Comparer les statistiques descriptives et corrélations (Original vs Candidat)", expanded=False):
            sens = _cached_reconstruction_sensitivity(df_full, cand_df)
            callout_box(
                "Mise en garde méthodologique",
                "Une corrélation élevée sur deux séries reconstruites par le même profil saisonnier (ex. Accidents vs Décès "
                "en 2016–2020 : r = +0,82 dans l'original contre -0,26 sans saisonnalité partagée) peut être un artefact "
                "de reconstruction. Privilégiez les séries officielles ou agrégées annuellement.",
                warning=True,
            )
            st.markdown("##### Sensibilité des statistiques descriptives, volatilité et CAGR")
            render_dataframe(styled_table(pd.DataFrame(sens["descriptive_sensitivity"])))
            st.markdown("##### Sensibilité des corrélations (niveaux bruts vs variations mensuelles ΔMoM)")
            render_dataframe(styled_table(pd.DataFrame(sens["correlation_sensitivity"])))

    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
