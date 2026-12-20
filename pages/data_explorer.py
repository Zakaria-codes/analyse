"""12 — Exploration et exportation des données."""

from __future__ import annotations

import streamlit as st

from ui.chart_theme import render_dataframe
from ui.components import export_csv_button, kpi_row, page_footer, reliability_banner, section_header
from ui.data_context import (
    INTERNAL_HELPER_COLS,
    attach_effective_reconstruction_methods,
    load_reconstruction_change_log,
    load_reconstruction_metadata,
    load_reconstruction_validation_results,
)
from ui.layouts import render_standard_page_shell


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="DONNÉES & TRANSPARENCE",
        title="12 — Exploration et exportation",
        objective=(
            "Consulter, rechercher et exporter en CSV la table exacte d'observations du jeu de données "
            "de production consolidé (`mobilite_casa_settat_final.csv`, v1.1.0), ainsi que ses fichiers "
            "de métadonnées de provenance et de validation scientifique."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    export_columns = [c for c in filtered_df.columns if c not in INTERNAL_HELPER_COLS]

    kpi_row(
        [
            {"label": "Dataset de production", "value": "v1.1.0", "unit": "48 col.", "tone": "teal"},
            {"label": "Lignes filtrées", "value": f"{len(filtered_df):,}".replace(",", " "), "unit": f"/ {len(df_full):,}".replace(",", " "), "tone": "teal"},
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
            key="p12_cols",
        )
    with c2:
        search_txt = st.text_input("Recherche texte (Zone, Source, Événement)", value="", placeholder="Ex. Casablanca, ONCF...", key="p12_search")

    cols_to_show = selected_cols if selected_cols else export_columns
    work = attach_effective_reconstruction_methods(filtered_df)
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

    show_effective_lineage = st.checkbox(
        "Afficher la méthode effective de reconstruction au niveau cellule (jointure métadonnées v1.1.0)",
        value=True,
        key="p12_show_eff_method",
    )
    preview_cols = list(cols_to_show)
    if show_effective_lineage and "Methode_Effective_Cellule" not in preview_cols and "Methode_Effective_Cellule" in work.columns:
        preview_cols.append("Methode_Effective_Cellule")

    preview_df = work[preview_cols].copy()
    if "Date" in preview_df.columns:
        preview_df["Date"] = preview_df["Date"].dt.strftime("%Y-%m")
    if "Trimestre" in preview_df.columns and "Trimestre_Raw" in work.columns:
        preview_df["Trimestre"] = work["Trimestre_Raw"]

    render_dataframe(preview_df, height=460)

    # MI-060 : restaurer les formats exacts d'origine (Date YYYY-MM et Trimestre T1–T4) sur l'export 48 colonnes
    export_df = work[export_columns].copy()
    if "Date" in export_df.columns:
        export_df["Date"] = export_df["Date"].dt.strftime("%Y-%m")
    if "Trimestre" in export_df.columns and "Trimestre_Raw" in work.columns:
        export_df["Trimestre"] = work["Trimestre_Raw"]

    e1, e2 = st.columns([1.2, 1.8])
    with e1:
        export_csv_button(
            export_df,
            "mobilite_casa_settat_final_filtre.csv",
            f"Télécharger les {len(export_df):,} observations (CSV complet)".replace(",", " "),
            key="p12_dl_full",
        )
    with e2:
        export_csv_button(
            preview_df,
            "mobilite_casa_settat_apercu_colonnes.csv",
            f"Télécharger uniquement les {len(cols_to_show)} colonnes affichées (CSV)",
            key="p12_dl_view",
        )

    # Exports de support : métadonnées de provenance, validation empirique & journal de consolidation
    meta_df = load_reconstruction_metadata()
    val_df = load_reconstruction_validation_results()
    chg_df = load_reconstruction_change_log()
    if not meta_df.empty or not val_df.empty or not chg_df.empty:
        section_header(
            "Fichiers de support : provenance, validation et journal de consolidation",
            "Tables documentaires associées au dataset unique de production (ne constituent pas un dataset alternatif).",
        )
        r1, r2, r3 = st.columns(3)
        with r1:
            if not meta_df.empty:
                export_csv_button(
                    meta_df,
                    "reconstruction_metadata.csv",
                    f"Métadonnées & incertitude ({len(meta_df):,} lignes)".replace(",", " "),
                    key="p12_dl_meta",
                )
        with r2:
            if not val_df.empty:
                export_csv_button(
                    val_df,
                    "reconstruction_validation_results.csv",
                    f"Résultats de validation ({len(val_df)} tests)",
                    key="p12_dl_val",
                )
        with r3:
            if not chg_df.empty:
                export_csv_button(
                    chg_df,
                    "reconstruction_change_log.csv",
                    f"Journal de consolidation ({len(chg_df):,} cellules)".replace(",", " "),
                    key="p12_dl_chg",
                )

    reliability_banner(work)
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
