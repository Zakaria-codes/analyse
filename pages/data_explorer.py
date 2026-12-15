"""14 — Exploration et exportation des données."""

from __future__ import annotations

import streamlit as st

from ui.chart_theme import render_dataframe
from ui.components import export_csv_button, kpi_row, page_footer, reliability_banner, section_header
from ui.data_context import INTERNAL_HELPER_COLS
from ui.layouts import render_standard_page_shell


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="DONNÉES & TRANSPARENCE",
        title="14 — Exploration et exportation",
        objective=(
            "Consulter, rechercher et exporter en CSV la table exacte d'observations "
            "correspondant aux filtres globaux actifs, sans altérer le schéma original."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    export_columns = [c for c in filtered_df.columns if c not in INTERNAL_HELPER_COLS]

    kpi_row(
        [
            {"label": "Lignes filtrées", "value": f"{len(filtered_df):,}".replace(",", " "), "unit": f"/ {len(df_full):,}".replace(",", " "), "tone": "teal"},
            {"label": "Variables originales", "value": str(len(export_columns)), "unit": "colonnes CSV", "tone": "default"},
            {"label": "Segments présents", "value": str(int(filtered_df["Segment"].nunique())), "unit": "segments", "tone": "default"},
            {"label": "Zones présentes", "value": str(int(filtered_df["Zone"].nunique())), "unit": "zones", "tone": "default"},
        ]
    )

    section_header("Sélection des colonnes et recherche rapide")
    c1, c2 = st.columns([2.2, 1.0])
    with c1:
        selected_cols = st.multiselect(
            "Colonnes à afficher (vide = toutes les 48 colonnes du CSV)",
            options=export_columns,
            default=["Date", "Annee", "Segment", "Zone", "Usagers_ou_Vehicules_Jour_Estime", "Voyageurs_Mois", "Taux_Saturation_Pct", "Statut_Donnee", "Source_Reference"],
            key="p14_cols",
        )
    with c2:
        search_txt = st.text_input("Recherche texte (Zone, Source, Événement)", value="", placeholder="Ex. Casablanca, ONCF...", key="p14_search")

    cols_to_show = selected_cols if selected_cols else export_columns
    work = filtered_df.copy()
    if search_txt.strip():
        q = search_txt.strip().lower()
        mask = (
            work["Zone"].astype(str).str.lower().str.contains(q, regex=False)
            | work["Segment"].astype(str).str.lower().str.contains(q, regex=False)
            | work["Source_Reference"].astype(str).str.lower().str.contains(q, regex=False)
        )
        if "Evenement_Reel_Verifie" in work.columns:
            mask = mask | work["Evenement_Reel_Verifie"].fillna("").astype(str).str.lower().str.contains(q, regex=False)
        work = work[mask]

    preview_df = work[cols_to_show].copy()
    if "Date" in preview_df.columns:
        preview_df["Date"] = preview_df["Date"].dt.strftime("%Y-%m")

    render_dataframe(preview_df, height=460)

    export_df = work[export_columns].copy()
    if "Date" in export_df.columns:
        export_df["Date"] = export_df["Date"].dt.strftime("%Y-%m")

    e1, e2 = st.columns([1.2, 1.8])
    with e1:
        export_csv_button(
            export_df,
            "mobilite_casa_settat_donnees_filtrees.csv",
            f"Télécharger les {len(export_df):,} observations (CSV complet)".replace(",", " "),
            key="p14_dl_full",
        )
    with e2:
        export_csv_button(
            preview_df,
            "mobilite_casa_settat_apercu_colonnes.csv",
            f"Télécharger uniquement les {len(cols_to_show)} colonnes affichées (CSV)",
            key="p14_dl_view",
        )

    reliability_banner(work)
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
