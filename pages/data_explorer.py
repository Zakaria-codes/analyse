"""12 — Exploration et exportation des données."""

from __future__ import annotations

import streamlit as st

from ui.chart_theme import render_dataframe
from ui.components import callout_box, export_csv_button, kpi_row, page_footer, reliability_banner, section_header
from ui.data_context import (
    INTERNAL_HELPER_COLS,
    load_candidate_dataset,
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
            "Consulter, rechercher et exporter en CSV la table exacte d'observations "
            "correspondant aux filtres globaux actifs, sans altérer le schéma original."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    # Sélecteur de version du jeu de données (Original en production par défaut — jamais remplacé automatiquement)
    cand_full = load_candidate_dataset()
    has_candidate = not cand_full.empty
    dataset_choice = st.radio(
        "Version du jeu de données affichée",
        options=["original", "candidate"] if has_candidate else ["original"],
        format_func=lambda v: (
            "Original de production (`mobilite_casa_settat_final.csv` — actif par défaut)"
            if v == "original"
            else "Candidat reconstruit (`data/reconstruction/mobilite_casa_settat_candidate.csv` — lecture seule)"
        ),
        horizontal=True,
        key="p12_dataset_version",
    )

    if dataset_choice == "candidate" and has_candidate:
        # Aligner les mêmes filtres actifs sur le jeu candidat (par clé Date, Segment, Zone)
        active_keys = filtered_df[["Date", "Segment", "Zone"]].drop_duplicates()
        active_df = cand_full.merge(active_keys, on=["Date", "Segment", "Zone"], how="inner")
        callout_box(
            "Version active : Jeu de données CANDIDAT (validation scientifique)",
            "Vous consultez la version candidate générée hors-ligne (462 observations officielles strictement "
            "identiques, 6,87 % d'authenticité inchangé, 0 comptage décimal interdit). Le fichier de production "
            "original n'est pas remplacé automatiquement.",
            warning=False,
        )
    else:
        active_df = filtered_df

    export_columns = [c for c in active_df.columns if c not in INTERNAL_HELPER_COLS]

    kpi_row(
        [
            {"label": "Version active", "value": "Candidat" if dataset_choice == "candidate" else "Original", "unit": "48 col.", "tone": "amber" if dataset_choice == "candidate" else "teal"},
            {"label": "Lignes filtrées", "value": f"{len(active_df):,}".replace(",", " "), "unit": f"/ {len(df_full):,}".replace(",", " "), "tone": "teal"},
            {"label": "Segments présents", "value": str(int(active_df["Segment"].nunique())), "unit": "segments", "tone": "default"},
            {"label": "Zones présentes", "value": str(int(active_df["Zone"].nunique())), "unit": "zones", "tone": "default"},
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
    work = active_df.copy()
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

    fname_prefix = "mobilite_casa_settat_candidat" if dataset_choice == "candidate" else "mobilite_casa_settat_original"
    e1, e2 = st.columns([1.2, 1.8])
    with e1:
        export_csv_button(
            export_df,
            f"{fname_prefix}_filtre.csv",
            f"Télécharger les {len(export_df):,} observations ({dataset_choice}, CSV complet)".replace(",", " "),
            key="p12_dl_full",
        )
    with e2:
        export_csv_button(
            preview_df,
            f"{fname_prefix}_apercu_colonnes.csv",
            f"Télécharger uniquement les {len(cols_to_show)} colonnes affichées (CSV)",
            key="p12_dl_view",
        )

    # Exports complémentaires de traçabilité de reconstruction (Phase 12)
    meta_df = load_reconstruction_metadata()
    val_df = load_reconstruction_validation_results()
    chg_df = load_reconstruction_change_log()
    if not meta_df.empty or not val_df.empty or not chg_df.empty:
        section_header(
            "Exports de traçabilité et validation de la reconstruction",
            "Téléchargez les métadonnées cellule par cellule, les résultats de validation empirique et le journal exhaustif des modifications.",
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
                    f"Journal des changements ({len(chg_df):,} cellules)".replace(",", " "),
                    key="p12_dl_chg",
                )

    reliability_banner(work)
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
