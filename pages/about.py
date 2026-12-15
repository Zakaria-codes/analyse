"""14 — À propos et contributions du groupe."""

from __future__ import annotations

import streamlit as st

from ui.components import insight_card, page_footer, section_header
from ui.layouts import render_standard_page_shell


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="DONNÉES & TRANSPARENCE",
        title="14 — À propos et contributions du groupe",
        objective=(
            "Présentation du projet Mobility Insights Casablanca–Settat, de son architecture modulaire "
            "et espace dédié aux documents et analyses complémentaires des membres du groupe."
        ),
        show_active_filters=False,
        require_non_empty=False,
    )
    if ctx is None:
        return
    df_full, _ = ctx

    section_header("Présentation de la plateforme")
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        insight_card(
            category="Business Intelligence",
            title="Pilotage & Analyse Multimodale",
            body="Tableaux de bord stratégiques, suivi temporel, comparatifs réseaux, parc automobile, sécurité routière et contexte macro-démographique (1960–2026).",
            tone="teal",
        )
    with c2:
        insight_card(
            category="Intelligence Territoriale (SIG)",
            title="Cartographie GIS vérifiée OSM",
            body="12 couches géographiques vérifiées (9 provinces, T1–T4, BW1–BW2, rail ONCF, autoroutes A3–A31), filtres temporels d'ouverture et analyses spatiales UTM 29N.",
            tone="navy",
        )
    with c3:
        insight_card(
            category="Data Science & Statistiques",
            title="Moteur Statistique & Prédictif",
            body="Analyse statistique en 5 pôles (10 modules) et moteur de prévision chronologique (10 modèles, backtesting à origine glissante, incertitude 80/95 % et projections 2030).",
            tone="amber",
        )

    section_header(
        "Contributions du groupe & Documents complémentaires",
        "Espace préservé pour centraliser les rapports, présentations et livrables des membres du projet.",
    )

    with st.expander("Analyses complémentaires du groupe", expanded=False):
        st.info(
            "Espace réservé aux analyses complémentaires : graphiques, "
            "résultats statistiques, modélisations économétriques et conclusions "
            "transmis par les autres membres."
        )

    with st.expander("Sources complémentaires et dépôt de documents (session)", expanded=True):
        st.markdown(
            """
            **Documents du projet :**
            - Rapports et analyses des membres du groupe.
            - Sources officielles et références statistiques (HCP, Casa Transports, ONCF, ADM, NARSA, MEE/DGR).
            - Documentation technique et méthodologique (`reports/FINAL_AUDIT.md`, `docs/STATISTICAL_METHODOLOGY.md`, `docs/FORECASTING_METHODOLOGY.md`, `docs/GIS_METHODOLOGY.md`).
            - Présentations et livrables académiques.
            """
        )

        uploaded_files = st.file_uploader(
            "Importer des documents (PDF, Word, PowerPoint, Excel)",
            type=["pdf", "docx", "pptx", "xlsx"],
            accept_multiple_files=True,
            key="group_documents_page14",
        )

        if uploaded_files:
            st.success(f"{len(uploaded_files)} document(s) importé(s).")
            for idx, file in enumerate(uploaded_files):
                st.write(f"Document : **{file.name}** ({len(file.getvalue()) / 1024:.1f} Ko)")
                st.download_button(
                    label=f"Télécharger {file.name}",
                    data=file.getvalue(),
                    file_name=file.name,
                    key=f"download_p14_{idx}_{file.name}",
                )

        st.caption(
            "Les fichiers importés sont disponibles pendant la session en cours. "
            "Pour les conserver durablement, un stockage externe ou serveur devra être configuré."
        )

    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
