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
        "Contributions du groupe & Documents complémentaires (optionnel)",
        "Espace optionnel de consultation des livrables validés du projet et de dépôt temporaire en session.",
    )

    with st.expander("Livrables validés du projet & analyses complémentaires", expanded=False):
        st.markdown(
            """
            **Livrables scientifiques et techniques inclus dans le dépôt :**
            - `KPI_DICTIONARY.md` & `KPI_VALIDATION.csv` : dictionnaire des KPI et validation indépendante.
            - `SOURCE_REGISTER.csv` : registre transparent de vérification des 18 libellés sources + couches SIG OSM.
            - `CORRECTION_STATUS.csv` & `CORRECTION_TRACKER.csv` : suivi consolidé des audits (`AUD-001` à `AUD-066` et `MI-001` à `MI-080`).
            - `docs/ACADEMIC_REPORT.md`, `docs/STATISTICAL_METHODOLOGY.md`, `docs/FORECASTING_METHODOLOGY.md`, `docs/GIS_METHODOLOGY.md`.
            - `reports/archive/` : archives historiques des audits et bilans (dont `RAPPORT_CORRECTIONS.md` et `RAPPORT_FACTUEL_TRAVAUX.md`).
            """
        )

    with st.expander("Dépôt temporaire de documents complémentaires (session uniquement)", expanded=False):
        max_files = 10
        max_total_mb = 15.0
        st.caption(
            f"Quota de sécurité de session (MI-065) : maximum {max_files} fichiers et {max_total_mb:.0f} Mo au total. "
            "Les fichiers ne sont ni persistés sur disque ni partagés entre utilisateurs."
        )

        uploaded_files = st.file_uploader(
            "Importer des documents (PDF, Word, PowerPoint, Excel)",
            type=["pdf", "docx", "pptx", "xlsx"],
            accept_multiple_files=True,
            key="group_documents_page14",
        )

        if uploaded_files:
            if len(uploaded_files) > max_files:
                st.warning(f"Limite dépassée : seuls les {max_files} premiers documents sont retenus (reçus : {len(uploaded_files)}).")
                uploaded_files = uploaded_files[:max_files]

            accepted_files = []
            cum_bytes = 0
            max_bytes = int(max_total_mb * 1024 * 1024)
            for f_obj in uploaded_files:
                # AUD-058 : vérifier d'abord la métadonnée de taille avant toute matérialisation en mémoire,
                # puis ne lire les octets qu'une seule fois par fichier accepté.
                meta_size = getattr(f_obj, "size", None)
                if isinstance(meta_size, (int, float)) and meta_size >= 0:
                    if cum_bytes + int(meta_size) > max_bytes:
                        safe_name = str(f_obj.name).replace("[", "\\[").replace("]", "\\]").replace("*", "\\*").replace("_", "\\_").replace("`", "'")
                        st.warning(f"Quota cumulé de {max_total_mb:.0f} Mo atteint : document ignoré avant lecture ({safe_name}).")
                        continue
                payload = f_obj.getvalue()
                f_bytes = len(payload)
                if cum_bytes + f_bytes > max_bytes:
                    safe_name = str(f_obj.name).replace("[", "\\[").replace("]", "\\]").replace("*", "\\*").replace("_", "\\_").replace("`", "'")
                    st.warning(f"Quota cumulé de {max_total_mb:.0f} Mo atteint : document ignoré ({safe_name}).")
                    continue
                cum_bytes += f_bytes
                accepted_files.append((f_obj.name, payload, f_bytes))

            if accepted_files:
                st.success(f"{len(accepted_files)} document(s) retenu(s) ({cum_bytes / 1024:.1f} Ko au total).")
                for idx, (fname, payload, f_bytes) in enumerate(accepted_files):
                    # Afficher le nom de fichier en texte brut échappé (jamais en Markdown non filtré)
                    st.text(f"Document #{idx + 1} : {fname} ({f_bytes / 1024:.1f} Ko)")
                    st.download_button(
                        label=f"Télécharger le document #{idx + 1}",
                        data=payload,
                        file_name=fname,
                        key=f"download_p14_{idx}_{f_bytes}",
                    )

    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
