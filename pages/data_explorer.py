"""12 — Exploration et exportation des données."""

from __future__ import annotations

import streamlit as st

from ui.chart_theme import render_dataframe
from ui.components import export_csv_button, kpi_row, page_footer, reliability_banner, section_header
from ui.data_context import (
    INTERNAL_HELPER_COLS,
    attach_effective_reconstruction_methods,
    load_derived_change_log,
    load_derived_provenance,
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
            "Consulter, rechercher et exporter en CSV la table exacte d'observations (brut fidèle v1.1.0 "
            "ou couche analytique dérivée v1.2.0), ainsi que les fichiers de provenance et de validation scientifique."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    export_columns = [c for c in filtered_df.columns if c not in INTERNAL_HELPER_COLS]
    default_cols = [
        c
        for c in (
            "Date",
            "Annee",
            "Segment",
            "Zone",
            "Usagers_ou_Vehicules_Jour_Estime",
            "Voyageurs_Mois",
            "Taux_Saturation_Pct",
            "Statut_Donnee",
            "Source_Reference",
        )
        if c in export_columns
    ]

    section_header("Sélection des colonnes, mode d'export et recherche rapide")
    c1, c2 = st.columns([2.2, 1.0])
    with c1:
        selected_cols = st.multiselect(
            f"Colonnes à afficher (vide = toutes les {len(export_columns)} colonnes du CSV)",
            options=export_columns,
            default=default_cols,
            key="p12_cols",
        )
    with c2:
        search_txt = st.text_input("Recherche texte (Zone, Source, Événement)", value="", placeholder="Ex. Casablanca, ONCF...", key="p12_search")

    opt1, opt2 = st.columns([1.4, 1.4])
    with opt1:
        show_effective_lineage = st.checkbox(
            "Inclure la colonne `Methode_Effective_Cellule` dans l'aperçu (jointure métadonnées)",
            value=True,
            key="p12_show_eff_method",
        )
    with opt2:
        export_basis = st.radio(
            "Version des valeurs exportées (AUD-002 / AUD-009)",
            options=[
                "Analytique dérivée v1.2 (urbanisation cohérente + taux recalculés disponibles)",
                "Brut fidèle v1.1.0 (`mobilite_casa_settat_final.csv` strictement identique)",
            ],
            index=0,
            horizontal=False,
            key="p12_export_basis",
        )
    use_raw_basis = export_basis.startswith("Brut fidèle")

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

    # Si l'utilisateur choisit l'export brut fidèle, restaurer Taux_Urbanisation_Pct_Source
    if use_raw_basis and "Taux_Urbanisation_Pct_Source" in work.columns and "Taux_Urbanisation_Pct" in work.columns:
        work = work.copy()
        work["Taux_Urbanisation_Pct"] = work["Taux_Urbanisation_Pct_Source"]

    preview_cols = list(cols_to_show)
    if show_effective_lineage and "Methode_Effective_Cellule" not in preview_cols and "Methode_Effective_Cellule" in work.columns:
        preview_cols.append("Methode_Effective_Cellule")

    preview_df = work[preview_cols].copy()
    if "Date" in preview_df.columns and hasattr(preview_df["Date"], "dt"):
        preview_df["Date"] = preview_df["Date"].dt.strftime("%Y-%m")
    if "Trimestre" in preview_df.columns and "Trimestre_Raw" in work.columns:
        preview_df["Trimestre"] = work["Trimestre_Raw"]

    # AUD-054 : compteurs calculés APRÈS la recherche et reflétant exactement preview_df vs périmètre latéral
    kpi_row(
        [
            {"label": "Périmètre filtres latéraux", "value": f"{len(filtered_df):,}".replace(",", " "), "unit": f"/ {len(df_full):,} lignes".replace(",", " "), "tone": "default"},
            {"label": "Lignes correspondantes (aperçu)", "value": f"{len(preview_df):,}".replace(",", " "), "unit": "lignes" + (" (recherche active)" if search_txt.strip() else ""), "tone": "teal"},
            {"label": "Colonnes aperçu", "value": str(len(preview_df.columns)), "unit": f"/ {len(export_columns)} brutes" + (" (+lignage)" if "Methode_Effective_Cellule" in preview_df.columns else ""), "tone": "teal"},
            {"label": "Segments / Zones actifs", "value": f"{int(work['Segment'].nunique())} / {int(work['Zone'].nunique())}" if not work.empty else "0 / 0", "unit": "dans l'aperçu", "tone": "default"},
        ]
    )

    if preview_df.empty:
        st.info("Aucune observation ne correspond à la recherche texte dans le périmètre filtré.")
    else:
        render_dataframe(preview_df, height=460)

    # MI-060 : restaurer les formats exacts d'origine (Date YYYY-MM et Trimestre T1–T4) sur l'export complet
    export_df = work[export_columns].copy()
    if "Date" in export_df.columns and hasattr(export_df["Date"], "dt"):
        export_df["Date"] = export_df["Date"].dt.strftime("%Y-%m")
    if "Trimestre" in export_df.columns and "Trimestre_Raw" in work.columns:
        export_df["Trimestre"] = work["Trimestre_Raw"]

    full_fname = "mobilite_casa_settat_brut_fidele_filtre.csv" if use_raw_basis else "mobilite_casa_settat_analytique_filtre.csv"
    full_tag = "brut fidèle" if use_raw_basis else "analytique dérivé"

    e1, e2 = st.columns([1.2, 1.8])
    with e1:
        export_csv_button(
            export_df,
            full_fname,
            f"Télécharger {len(export_df):,} lignes × {len(export_df.columns)} col. ({full_tag}, CSV)".replace(",", " "),
            key="p12_dl_full",
        )
    with e2:
        export_csv_button(
            preview_df,
            "mobilite_casa_settat_apercu_colonnes.csv",
            f"Télécharger l'aperçu exact : {len(preview_df):,} lignes × {len(preview_df.columns)} colonnes (CSV)".replace(",", " "),
            key="p12_dl_view",
        )

    # Exports de support : métadonnées de provenance, validation empirique, journal de consolidation & couche dérivée
    meta_df = load_reconstruction_metadata()
    val_df = load_reconstruction_validation_results()
    chg_df = load_reconstruction_change_log()
    der_chg = load_derived_change_log()
    der_prov = load_derived_provenance()

    if not meta_df.empty or not val_df.empty or not chg_df.empty or not der_chg.empty:
        section_header(
            "Fichiers de support : provenance, validation, journal v1.0→v1.1 et couche dérivée v1.2",
            "Tables documentaires associées au jeu de données de production (le CSV brut reste strictement intact).",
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
                    f"Journal v1.0→v1.1 ({len(chg_df):,} cellules)".replace(",", " "),
                    key="p12_dl_chg",
                )
        if not der_chg.empty or not der_prov.empty:
            d1, d2 = st.columns(2)
            with d1:
                if not der_chg.empty:
                    export_csv_button(
                        der_chg,
                        "derived_change_log.csv",
                        f"Journal couche dérivée v1.2 ({len(der_chg):,} cellules urbanisation)".replace(",", " "),
                        key="p12_dl_der_chg",
                    )
            with d2:
                if not der_prov.empty:
                    export_csv_button(
                        der_prov,
                        "derived_provenance.csv",
                        f"Provenance couche dérivée ({len(der_prov)} règles)",
                        key="p12_dl_der_prov",
                    )

    reliability_banner(work if not work.empty else filtered_df)
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
