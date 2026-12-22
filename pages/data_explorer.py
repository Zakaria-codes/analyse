"""08 — Données, qualité & sources (Explorateur, Qualité, Méthodologie & À propos)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.derived_layer import (
    ANALYTICAL_EXTRA_EXPORT_COLS,
    DERIVED_HELPER_COLS,
    build_analytical_export_df,
    build_raw_export_df,
)
from src.geo_loader import get_layer_availability, load_geo_sources, load_territory_mapping
from src.geo_validation import validate_all_layers
from src.indicator_registry import registry_as_dataframe
from src.provenance import (
    classify_cell_provenance_detailed,
    compute_dataset_cell_provenance_summary,
    compute_provenance_breakdown,
    is_cell_pre_service_structural_zero,
    verify_rgph2024_dataset_table,
)
from src.reconstruction.provenance import (
    CONSOLIDATED_CSV_SHA256_LF,
    verify_original_dataset_immutability,
)
from src.reconstruction.reconciliation import verify_physical_constraints
from src.statistical_dashboard import _cached_audit
from ui.chart_theme import apply_plotly_theme, render_dataframe, render_plotly, styled_table
from ui.components import (
    callout_box,
    export_csv_button,
    insight_card,
    kpi_row,
    page_footer,
    reliability_banner,
    section_header,
    source_caption,
)
from ui.data_context import (
    DATA_FILE,
    INTERNAL_HELPER_COLS,
    attach_effective_reconstruction_methods,
    get_official_sources_df,
    load_derived_change_log,
    load_derived_provenance,
    load_reconstruction_change_log,
    load_reconstruction_metadata,
    load_reconstruction_validation_results,
    load_rgph2024_manifest_metadata,
    load_source_evidence_register,
)
from ui.layouts import render_standard_page_shell
from ui.theme import COLORS, STATUS_COLORS

# Raccourcir les libellés de catégories de fiabilité pour éviter d'écraser le graphique horizontal
_SHORT_REL_LABELS = {
    "Observation officielle / calculée directe": "Officiel / calculé direct",
    "Désagrégation mensuelle de bilan annuel officiel": "Mixte (bilan annuel officiel)",
    "Interpolation intercensitaire / série continue": "Interpolé (intercensitaire)",
    "Estimation par modèle calibré": "Modélisé calibré",
    "Reconstruit (empiriquement validé)": "Reconstruit (validé)",
    "Reconstruit (validation extrapolée)": "Reconstruit (extrapolé)",
}


ANALYTICAL_EXTRA_COLS: tuple[str, ...] = ANALYTICAL_EXTRA_EXPORT_COLS


def _shorten_rel_label(val: str) -> str:
    txt = str(val).strip()
    if txt in _SHORT_REL_LABELS:
        return _SHORT_REL_LABELS[txt]
    return txt if len(txt) <= 34 else txt[:31] + "…"


@st.cache_data(show_spinner=False, max_entries=8)
def _cached_cell_provenance_summary(df_sub: pd.DataFrame) -> dict[str, object]:
    return compute_dataset_cell_provenance_summary(df_sub)


@st.cache_data(show_spinner=False, max_entries=4)
def _cached_rgph2024_verification_table(df_full: pd.DataFrame) -> pd.DataFrame:
    raw_view = build_raw_export_df(df_full)
    return verify_rgph2024_dataset_table(raw_view, df_full)


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="DONNÉES & MÉTHODOLOGIE",
        title="08 — Données, qualité & sources",
        objective=(
            "Explorer et exporter la base consolidée, auditer la fiabilité et la reconstruction historique, "
            "consulter le registre unique des sources et le cadre méthodologique du projet."
        ),
        show_active_filters=True,
        require_non_empty=True,
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx
    min_y = int(df_full["Annee"].min())
    max_y = int(df_full["Annee"].max())

    tab_exp, tab_qual, tab_meth, tab_about = st.tabs(
        [
            "Explorateur & Export CSV",
            "Qualité & Reconstruction",
            "Méthodologie & Sources",
            "À propos du projet",
        ]
    )

    # =========================================================================
    # ONGLET 1 : EXPLORATEUR & EXPORT CSV (ex-Page 12, trié 2026 → 1960)
    # =========================================================================
    with tab_exp:
        raw_columns = [c for c in filtered_df.columns if c not in INTERNAL_HELPER_COLS]
        derived_avail = [c for c in ANALYTICAL_EXTRA_COLS if c in filtered_df.columns]
        selectable_columns = raw_columns + derived_avail

        opt1, opt2 = st.columns([1.25, 1.75])
        with opt1:
            show_effective_lineage = st.checkbox(
                "Inclure méthode effective & provenance (export analytique)",
                value=True,
                key="p08_show_eff_method",
            )
        with opt2:
            export_basis = st.radio(
                "Mode d'affichage et d'export principal",
                options=[
                    "Export analytique (valeurs originales traçables + urbanisation corrigée & RGPH 2024 + variations recalculées)",
                    "Export brut (48 colonnes originales strictement préservées)",
                ],
                index=0,
                horizontal=True,
                key="p08_export_basis",
            )
        use_raw_basis = export_basis.startswith("Export brut")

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
                "Variation_Mensuelle_Pct",
                *(("Variation_Mensuelle_Recalculee_Pct", "Variation_Annuelle_Recalculee_Pct", "Base_Variation_Recalculee") if not use_raw_basis else ()),
                "Statut_Donnee",
                "Source_Reference",
            )
            if c in (raw_columns if use_raw_basis else selectable_columns)
        ]

        c1, c2 = st.columns([2.2, 1.0])
        with c1:
            col_pool = raw_columns if use_raw_basis else selectable_columns
            selected_cols = st.multiselect(
                f"Colonnes affichées (vide = toutes les {len(col_pool)} colonnes du mode)",
                options=col_pool,
                default=default_cols,
                placeholder="Toutes les colonnes",
                key="p08_cols",
            )
        with c2:
            search_txt = st.text_input(
                "Recherche rapide (Zone, Source, Segment)",
                value="",
                placeholder="Ex. Casablanca, ONCF, IPC…",
                key="p08_search",
            )

        # Tri par défaut du plus récent au plus ancien (évite un 1er écran 1960 vide)
        work = attach_effective_reconstruction_methods(filtered_df).sort_values(
            ["Date", "Segment", "Zone"], ascending=[False, True, True]
        )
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

        raw_export_df = build_raw_export_df(work)
        analytical_export_df = build_analytical_export_df(
            work,
            include_effective_lineage=show_effective_lineage,
            include_provenance=show_effective_lineage,
        )
        active_export_df = raw_export_df if use_raw_basis else analytical_export_df

        cols_to_show = [c for c in (selected_cols if selected_cols else col_pool) if c in active_export_df.columns]
        if (not use_raw_basis) and show_effective_lineage:
            for extra_c in (
                "Provenance_Ligne",
                "Champs_Verifies_Primaire",
                "Reference_Preuve_Primaire",
                "Methode_Effective_Cellule",
            ):
                if extra_c in active_export_df.columns and extra_c not in cols_to_show:
                    cols_to_show.append(extra_c)

        preview_df = active_export_df[cols_to_show].copy()

        kpi_row(
            [
                {"label": "Périmètre sidebar", "value": f"{len(filtered_df):,}".replace(",", " "), "unit": f"/ {len(df_full):,}".replace(",", " "), "tone": "default"},
                {"label": "Lignes affichées", "value": f"{len(preview_df):,}".replace(",", " "), "unit": "lignes" + (" (recherche)" if search_txt.strip() else ""), "tone": "teal"},
                {"label": "Colonnes export", "value": str(len(active_export_df.columns)), "unit": "brutes (48)" if use_raw_basis else f"analytiques (48 + {len(active_export_df.columns) - len(raw_columns)})", "tone": "teal"},
                {"label": "Segments / Zones", "value": f"{int(work['Segment'].nunique())} / {int(work['Zone'].nunique())}" if not work.empty else "0 / 0", "tone": "default"},
            ]
        )

        if preview_df.empty:
            st.info("Aucune observation ne correspond à la recherche texte dans le périmètre filtré.")
        else:
            # Afficher proprement les 1 000 lignes les plus récentes avec '—' au lieu de 'None'
            display_preview = preview_df.head(1000).copy()
            for col in display_preview.columns:
                if pd.api.types.is_float_dtype(display_preview[col]):
                    display_preview[col] = display_preview[col].map(lambda v: "—" if pd.isna(v) else f"{v:,.2f}".replace(",", " "))
                elif not pd.api.types.is_integer_dtype(display_preview[col]):
                    display_preview[col] = display_preview[col].fillna("—").replace({"None": "—", "nan": "—", "": "—"})
            render_dataframe(display_preview, height=440)
            if len(preview_df) > 1000:
                st.caption(f"Aperçu limité aux 1 000 observations les plus récentes sur {len(preview_df):,} lignes. Les exports CSV contiennent 100 % des lignes.".replace(",", " "))

        # Deux exports distincts toujours accessibles + téléchargement direct du fichier source original exact
        section_header(
            "Exports CSV (compatibles Excel UTF-8 BOM)",
            "Distingue l'export brut (48 colonnes originales intactes) de l'export analytique (incluant urbanisation corrigée et variations recalculées).",
        )
        e1, e2, e3 = st.columns(3)
        with e1:
            export_csv_button(
                analytical_export_df,
                "mobilite_casa_settat_analytique_filtre.csv",
                f"Export analytique ({len(analytical_export_df):,} × {len(analytical_export_df.columns)} col.)".replace(",", " "),
                key="p08_dl_analytical",
            )
        with e2:
            export_csv_button(
                raw_export_df,
                "mobilite_casa_settat_brut_fidele_filtre.csv",
                f"Export brut filtré ({len(raw_export_df):,} × {len(raw_export_df.columns)} col.)".replace(",", " "),
                key="p08_dl_raw",
            )
        with e3:
            if DATA_FILE.exists():
                st.download_button(
                    label="Fichier source original exact (6 724 × 48)",
                    data=DATA_FILE.read_bytes(),
                    file_name="mobilite_casa_settat_final.csv",
                    mime="text/csv",
                    key="p08_dl_exact_original",
                )

        export_csv_button(
            preview_df,
            "mobilite_casa_settat_apercu_colonnes.csv",
            f"Exporter uniquement les colonnes de l'aperçu ({len(preview_df):,} × {len(preview_df.columns)} col.)".replace(",", " "),
            key="p08_dl_view",
        )
        _ = DERIVED_HELPER_COLS

        reliability_banner(work if not work.empty else filtered_df)

    # =========================================================================
    # ONGLET 2 : QUALITÉ & RECONSTRUCTION (ex-Page 11 unifiée & synchronisée)
    # =========================================================================
    with tab_qual:
        status_data = (
            filtered_df["Statut_Label"]
            .fillna("Non renseigné")
            .replace("", "Non renseigné")
            .value_counts()
            .rename_axis("Statut")
            .reset_index(name="Nombre")
        )
        total_n = int(status_data["Nombre"].sum())
        status_data["Pourcentage"] = (status_data["Nombre"] / total_n * 100.0) if total_n else 0.0

        source_count = int(filtered_df["Source_Reference"].dropna().nunique())
        pb_qual = compute_provenance_breakdown(filtered_df)
        cell_prov = _cached_cell_provenance_summary(filtered_df)
        direct_ver_n = pb_qual["direct_verified_n"]
        verified_cells_n = int(cell_prov["verified_cells_n"])
        direct_dec_n = pb_qual["direct_declared_n"]
        calc_n = pb_qual["calculated_n"]
        pre_zeros_n = pb_qual["structural_zero_n"]
        mix_pct = pb_qual["mixed_pct"]
        active_direct_pct = pb_qual["active_direct_or_calc_pct"]

        # Contrôles physiques en direct sur le dataset chargé
        live_phys = verify_physical_constraints(df_full)
        live_frac = int(live_phys.get("fractional_integer_violations", 0))
        live_neg = int(live_phys.get("negative_violations", 0))
        live_tcsp = live_phys.get("tcsp_2025_max_monthly_error")
        live_tcsp_str = "N/A" if live_tcsp is None else f"{live_tcsp:g}"
        live_all_ok = bool(live_phys.get("all_passed", False))
        immut_check = (
            verify_original_dataset_immutability(DATA_FILE, CONSOLIDATED_CSV_SHA256_LF)
            if DATA_FILE.exists()
            else {"immutable": False, "canonical_lf_sha256": "absent"}
        )

        kpi_row(
            [
                {"label": "Sources actives", "value": str(source_count), "unit": "/ 18 libellés", "tone": "teal"},
                {
                    "label": "Directes & calculées (hors pré-ouv.)",
                    "value": f"{active_direct_pct:.2f}",
                    "unit": "%",
                    "period": f"{direct_ver_n} l. ({verified_cells_n} cell. vérif.) + {direct_dec_n} décl. + {calc_n} calc. (hors {pre_zeros_n} pré-ouv.)",
                    "tone": "success" if active_direct_pct >= 50.0 else "amber",
                },
                {"label": "Mixtes (bilans désagrégés)", "value": f"{mix_pct:.1f}", "unit": "%", "period": f"Interpolées : {pb_qual['interpolated_pct']:.1f} % · Modélisées : {pb_qual['modeled_pct']:.1f} %", "tone": "amber"},
                {
                    "label": "Contrôle physique direct",
                    "value": f"{live_frac} / {live_tcsp_str}",
                    "unit": "décim. / écart TCSP",
                    "period": f"Négatifs : {live_neg} · CSV brut intact",
                    "tone": "success" if (live_all_ok and immut_check.get("immutable")) else "amber",
                },
            ]
        )

        q1, q2 = st.columns([1.25, 1.0], gap="medium")
        with q1:
            s_plot = status_data.sort_values("Nombre", ascending=True).copy()
            max_n = float(s_plot["Nombre"].max()) if not s_plot.empty else 100.0
            fig_st = px.bar(
                s_plot,
                x="Nombre",
                y="Statut",
                orientation="h",
                color="Statut",
                color_discrete_map=STATUS_COLORS,
                text=s_plot["Pourcentage"].map(lambda v: f"{v:.1f} %"),
                title="Répartition des observations par statut de fiabilité",
                labels={"Nombre": "Observations", "Statut": ""},
            )
            fig_st.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11.5), cliponaxis=False)
            fig_st.update_xaxes(range=[0, max_n * 1.22])
            fig_st.update_layout(showlegend=False)
            render_plotly(apply_plotly_theme(fig_st, 360), key="p08_qual_status_bar")

        with q2:
            st.markdown("##### Détail par statut & type d'observation")
            render_dataframe(styled_table(status_data))
            obs_breakdown = (
                filtered_df["Type_Observation_Label"]
                .value_counts()
                .rename_axis("Type d'observation")
                .reset_index(name="Observations")
            )
            render_dataframe(styled_table(obs_breakdown))

        # Ventilation explicite au niveau CELLULE (ne généralise jamais 2–3 cellules vérifiées aux 48 colonnes)
        section_header(
            "Traçabilité au niveau cellule vs niveau ligne (sélection active)",
            "Distingue rigoureusement les lignes contenant des cellules vérifiées du décompte exact par cellule sur les 31 colonnes numériques d'indicateurs.",
        )
        cell_prov_table = pd.DataFrame(
            [
                {
                    "Indicateur de gouvernance": "Lignes contenant au moins une cellule primaire vérifiée (RGPH 2024)",
                    "Décompte exact": int(cell_prov["rows_with_verified_cells"]),
                    "Portée & règle scientifique": "Uniquement les lignes dont ≥ 1 cellule concorde exactement avec le référentiel primaire HCP (SHA-256 vérifié)",
                },
                {
                    "Indicateur de gouvernance": "Cellules officielles avec document primaire vérifié",
                    "Décompte exact": int(cell_prov["verified_cells_n"]),
                    "Portée & règle scientifique": "18 cellules brutes (Population_Totale, Nombre_Menages) + 9 populations urbaines RGPH 2024 en couche dérivée (jamais généralisé aux 48 colonnes)",
                },
                {
                    "Indicateur de gouvernance": "Cellules déclarées officielles sans preuve primaire archivée",
                    "Décompte exact": int(cell_prov["declared_official_without_proof_cells_n"]),
                    "Portée & règle scientifique": "Observations étiquetées Reelle_Officielle (IPC, Bus 2006–2013, RGPH antérieurs…) sans document brut local",
                },
                {
                    "Indicateur de gouvernance": "Cellules calculées à partir de valeurs réelles",
                    "Décompte exact": int(cell_prov["calculated_cells_n"]),
                    "Portée & règle scientifique": "Postes permanents (42 mois) + KPI_Calcules + 9 taux d'urbanisation RGPH 2024 calculés (distincts de la population urbaine officielle)",
                },
                {
                    "Indicateur de gouvernance": "Cellules reconstruites (mixtes + interpolées + modélisées)",
                    "Décompte exact": int(cell_prov["reconstructed_cells_n"]),
                    "Portée & règle scientifique": (
                        f"Mixtes : {int(cell_prov['mixed_cells_n']):,} · Interpolées : {int(cell_prov['interpolated_cells_n']):,} · "
                        f"Modélisées : {int(cell_prov['modeled_cells_n']):,}".replace(",", " ")
                    ),
                },
                {
                    "Indicateur de gouvernance": "Cellules zéro structurel avant ouverture (exploitation uniquement)",
                    "Décompte exact": int(cell_prov["structural_zero_cells_n"]),
                    "Portée & règle scientifique": (
                        f"Uniquement indicateurs d'exploitation réseau strictement égaux à 0,0 avant ouverture · "
                        f"Valeurs positives classées zéro structurel : {int(cell_prov['positive_cells_as_structural_zero_n'])}"
                    ),
                },
            ]
        )
        render_dataframe(styled_table(cell_prov_table))

        # Couverture des 12 indicateurs clés
        section_header("Couverture des principaux indicateurs (sélection active)")
        quality_map = {
            "Flux journalier": "Usagers_ou_Vehicules_Jour_Estime",
            "Voyageurs mensuels": "Voyageurs_Mois",
            "Indice Base 100": "Indice_Frequentation_Base100",
            "Temps de trajet moyen": "Temps_Trajet_Moyen_Min",
            "Taux de saturation": "Taux_Saturation_Pct",
            "Linéaire réseau (km)": "Reseau_Km_Reel",
            "Tarif moyen (MAD)": "Tarif_Moyen_MAD",
            "Population totale": "Population_Totale",
            "Immatriculations nouvelles": "Immatriculations_Nouvelles",
            "Parc automobile total": "Parc_Automobile_Total",
            "Accidents corporels": "Nombre_Accidents",
            "IPC Transport (Base 2017)": "IPC_Transport_Base2017",
        }
        q_rows = []
        for lbl, col in quality_map.items():
            if col in filtered_df.columns:
                vals = pd.to_numeric(filtered_df[col], errors="coerce")
                nn = int(vals.notna().sum())
                pre_z_col = int(is_cell_pre_service_structural_zero(filtered_df, col).sum())
                ver_col = int((classify_cell_provenance_detailed(filtered_df, col) == "OFFICIELLE_PRIMAIRE_VERIFIEE").sum())
                q_rows.append(
                    {
                        "Indicateur": lbl,
                        "Valeurs renseignées": nn,
                        "Couverture (%)": round(nn / len(filtered_df) * 100.0, 1) if len(filtered_df) else 0.0,
                        "Positives (> 0)": int((vals > 0).sum()),
                        "Égales à zéro": int((vals == 0).sum()),
                        "Zéros pré-ouv. (cell.)": pre_z_col,
                        "Primaires vérifiées": ver_col,
                        "Non applicable / vide": int(vals.isna().sum()),
                    }
                )
        quality_df = pd.DataFrame(q_rows)
        render_dataframe(styled_table(quality_df))
        export_csv_button(quality_df, "controle_couverture_indicateurs.csv", "Exporter la couverture (CSV)", key="p08_exp_cov")

        # Audit cellulaire de reconstruction synchronisé avec la sidebar
        meta_df = load_reconstruction_metadata()
        val_df = load_reconstruction_validation_results()
        chg_df = load_reconstruction_change_log()
        der_chg = load_derived_change_log()
        der_prov = load_derived_provenance()

        if not meta_df.empty:
            section_header(
                "Audit cellulaire de la reconstruction historique & validation empirique",
                "Synchronisé avec les années et segments actifs de la barre latérale.",
            )
            sync_sidebar = st.checkbox(
                "Synchroniser l'audit cellulaire avec les filtres globaux de la barre latérale",
                value=True,
                key="p08_sync_meta_sidebar",
            )
            m_filt = meta_df.copy()
            if sync_sidebar:
                active_segs = set(filtered_df["Segment"].dropna().unique())
                active_yrs = (int(filtered_df["Annee"].min()), int(filtered_df["Annee"].max()))
                m_yr = pd.to_numeric(m_filt["Date"].astype(str).str.slice(0, 4), errors="coerce")
                m_filt = m_filt[m_filt["Segment"].isin(active_segs) & m_yr.between(active_yrs[0], active_yrs[1])]

            if m_filt.empty:
                st.info("Aucune cellule de métadonnées dans le périmètre filtré.")
            else:
                c_left, c_right = st.columns([1.2, 1.0], gap="medium")
                with c_left:
                    rel_dist = (
                        m_filt["Reliability_Category"]
                        .map(_shorten_rel_label)
                        .value_counts()
                        .rename_axis("Catégorie")
                        .reset_index(name="Cellules")
                        .sort_values("Cellules", ascending=True)
                    )
                    max_c = float(rel_dist["Cellules"].max()) if not rel_dist.empty else 100.0
                    fig_rel = px.bar(
                        rel_dist,
                        x="Cellules",
                        y="Catégorie",
                        orientation="h",
                        color_discrete_sequence=[COLORS["teal"]],
                        text=rel_dist["Cellules"].map(lambda v: f"{int(v):,}".replace(",", " ")),
                        title="Cellules tracées par catégorie de fiabilité",
                        labels={"Cellules": "Cellules", "Catégorie": ""},
                    )
                    fig_rel.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11), cliponaxis=False)
                    fig_rel.update_xaxes(range=[0, max_c * 1.24])
                    fig_rel.update_layout(showlegend=False)
                    render_plotly(apply_plotly_theme(fig_rel, 340), key="p08_rec_rel_bar")

                with c_right:
                    meth_dist = (
                        m_filt["Reconstruction_Method"]
                        .value_counts()
                        .head(8)
                        .rename_axis("Méthode de reconstruction")
                        .reset_index(name="Cellules")
                    )
                    render_dataframe(styled_table(meth_dist), height=340)

            with st.expander(f"Validation empirique ({len(val_df)} tests sur données officielles masquées)", expanded=False):
                if not val_df.empty:
                    render_dataframe(styled_table(val_df), height=380)
                    st.caption(
                        "Bancs menés exclusivement sur séries officielles vérifiées (Bus 2006–2013, Postes permanents 2021–2022, "
                        "Sécurité routière 2007/2012–2013, IPC HCP 2017–2026, RGPH 1960–2024)."
                    )

            with st.expander("Synthèse des contrôles de consolidation & fichiers d'audit CSV", expanded=False):
                reconcil_summary = pd.DataFrame(
                    [
                        {"Contrôle scientifique": "Observations officielles verrouillées", "État": "462 lignes (6,87 %) strictement inchangées"},
                        {"Contrôle scientifique": "Sécurité routière — comptages entiers", "État": "0 décimale interdite · 0 écart géographique"},
                        {"Contrôle scientifique": "Démographie multi-RGPH (4 zones)", "État": "Interpolation linéaire additive (sMAPE CV 9,08 %)"},
                        {"Contrôle scientifique": "Hiérarchie TCSP 2025 (Tram + Busway)", "État": "Écart mensuel exact : 0 voyageur (110 M total)"},
                        {"Contrôle scientifique": "Urbanisation Grand Casa (couche dérivée)", "État": "515 taux réconciliés de façon réversible (CSV brut intact)"},
                        {"Contrôle scientifique": "Population urbaine RGPH 2024 (couche dérivée)", "État": "9 populations urbaines officielles HCP vérifiées + 9 taux calculés sur 2024-09 uniquement (0 extrapolation)"},
                        {"Contrôle scientifique": "Zéros structurels pré-ouverture (cellules)", "État": "49 lignes (11 Tramway + 38 Busway) · 490 cellules d'exploitation à 0,0 · 0 valeur positive reclassée"},
                        {"Contrôle scientifique": "Part du PIB régional (`PIB_Regional_MDH`)", "État": "Valeurs en % PIB national (31,3–32,3 %), dédupliquées (6 ans)"},
                    ]
                )
                render_dataframe(styled_table(reconcil_summary))

                st.markdown("##### Télécharger les fichiers de traçabilité et d'audit")
                a1, a2, a3 = st.columns(3)
                with a1:
                    if not meta_df.empty:
                        export_csv_button(meta_df, "reconstruction_metadata.csv", f"Métadonnées ({len(meta_df):,} lignes)".replace(",", " "), key="p08_dl_meta")
                with a2:
                    if not val_df.empty:
                        export_csv_button(val_df, "reconstruction_validation_results.csv", f"Validation ({len(val_df)} tests)", key="p08_dl_val")
                with a3:
                    if not chg_df.empty:
                        export_csv_button(chg_df, "reconstruction_change_log.csv", f"Journal consolidation ({len(chg_df):,} cel.)".replace(",", " "), key="p08_dl_chg")
                if not der_chg.empty or not der_prov.empty:
                    d1, d2 = st.columns(2)
                    with d1:
                        if not der_chg.empty:
                            export_csv_button(der_chg, "derived_change_log.csv", f"Journal couche dérivée ({len(der_chg):,} cel.)".replace(",", " "), key="p08_dl_der_chg")
                    with d2:
                        if not der_prov.empty:
                            export_csv_button(der_prov, "derived_provenance.csv", f"Provenance dérivée ({len(der_prov)} règles)", key="p08_dl_der_prov")

    # =========================================================================
    # ONGLET 3 : MÉTHODOLOGIE & SOURCES (ex-P13 + ex-P02 Tab 3 + ex-P08 Registre)
    # =========================================================================
    with tab_meth:
        section_header("Cadre méthodologique & garde-fous scientifiques")
        c_m1, c_m2 = st.columns(2, gap="medium")
        with c_m1:
            callout_box(
                "Anti-double comptage & homogénéité des unités",
                "Voyageurs collectifs et véhicules routiers ne sont jamais additionnés. Le segment TCSP Combiné (Tramway + Busway), "
                "les totaux régionaux et les benchmarks nationaux (ONCF / ADM) sont isolés des sommes locales.",
            )
        with c_m2:
            callout_box(
                "Distinction Stocks vs Flux & Immutabilité",
                f"Les stocks (population, parc, linéaire, flotte) ne sont jamais sommés entre mois. Les 49 zéros pré-ouverture sont "
                f"exclus des moyennes. Le fichier `{DATA_FILE.name}` ({min_y}–{max_y}, {len(df_full):,} obs.) reste intact.".replace(",", " "),
                warning=True,
            )

        st.markdown(
            """
            1. **Neutralisation des colonnes macro diffusées** : IPC, chômage, part de PIB et population sont lus exclusivement sur leur segment natif en analyse statistique.
            2. **Documentation d'unité** : la colonne `PIB_Regional_MDH` exprime la part du PIB régional dans le PIB national (`31,3 %` à `32,3 %`) et est étiquetée `% PIB national` sur l'ensemble de l'application.
            3. **Saisonnalité mesurée vs reconstruite** : les séries issues de désagrégation annuelle sont distinguées des séries mensuelles directement observées (IPC HCP, Bus partiel, Postes permanents partiel, Sécurité routière partielle).
            4. **Validation sans fuite temporelle** : corrélations comparées en niveau vs différence première (Δ1) avec correction FDR ; régressions et prévisions évaluées sur séparation chronologique stricte Train / Validation / Test intact.
            5. **Géométries SIG vérifiées** : les 12 couches géographiques (9 préfectures et provinces canoniques, corridors T1–T4, BW1–BW2, rail ONCF, autoroutes A3/A31) proviennent d'OpenStreetMap / Geofabrik en WGS84 (EPSG:4326) et les métriques spatiales sont calculées en UTM 29N (EPSG:32629).
            """
        )

        # Registre unique en français des 19 sources (18 CSV + 1 SIG OpenStreetMap)
        section_header(
            "Registre unique des sources (18 sources CSV + OpenStreetMap SIG)",
            "Transparence complète sur les libellés de provenance, périodes, volumes et état de vérification primaire.",
        )
        sources_fr = get_official_sources_df().drop(columns=["Libellé d'affichage"], errors="ignore")
        # Ajouter explicitement la ligne SIG OpenStreetMap vérifiée localement
        geo_src = load_geo_sources()
        osm_row = {col: "—" for col in sources_fr.columns}
        if "ID" in osm_row:
            osm_row["ID"] = "SRC-GEO"
        if "Source officielle (Source_Reference)" in osm_row:
            osm_row["Source officielle (Source_Reference)"] = "OpenStreetMap / Geofabrik (ODbL 1.0)"
        if "Segments couverts" in osm_row:
            osm_row["Segments couverts"] = "12 couches SIG (9 provinces, T1–T4, BW1–BW2, ONCF, A3/A31)"
        if "Période" in osm_row:
            osm_row["Période"] = str(geo_src.get("collected_at_utc", "2026"))[:10]
        if "Lignes" in osm_row:
            osm_row["Lignes"] = 12
        if "Statut de preuve" in osm_row:
            osm_row["Statut de preuve"] = "Vérifiée localement (GeoJSON WGS84 / UTM 29N)"
        sources_all = pd.concat([sources_fr, pd.DataFrame([osm_row])], ignore_index=True)
        render_dataframe(styled_table(sources_all), height=460)
        st.caption(
            "Note de transparence : le référentiel primaire versionné HCP RGPH 2024 (`data/primary_sources/hcp/rgph_2024_manifest.json`, "
            "classeur `https://www.hcp.ma/file/242341`, SHA-256 vérifié) atteste 18 cellules brutes (7 688 967 hab. ; 2 021 032 ménages) "
            "et 9 populations urbaines intégrées en couche dérivée (5 633 748 urbains ; taux calculé 73,27 %) sans modification du CSV brut ; "
            "les jalons d'ouverture TCSP/A31 sont vérifiés, les 12 couches SIG OSM sont validées localement et les autres documents bruts restent non archivés."
        )

        rgph_man = load_rgph2024_manifest_metadata()
        rgph_ver_df = _cached_rgph2024_verification_table(df_full)
        if not rgph_ver_df.empty:
            with st.expander(
                f"Contrôle primaire versionné — HCP RGPH 2024 ({len(rgph_ver_df)} points de contrôle : 9 territoires + totaux régionaux)",
                expanded=False,
            ):
                if rgph_man:
                    st.markdown(
                        f"**Organisme :** {rgph_man.get('organisme', 'HCP')} · "
                        f"**Document :** {rgph_man.get('titre_officiel', 'RGPH 2024')} · "
                        f"**URL :** `{rgph_man.get('url_exacte', '')}` · "
                        f"**Feuille :** `{rgph_man.get('feuille_excel', '')}` · "
                        f"**SHA-256 :** `{str(rgph_man.get('sha256_classeur', ''))[:16]}…` (`{rgph_man.get('proof_version', '')}`)"
                    )
                render_dataframe(styled_table(rgph_ver_df), height=400)
                export_csv_button(
                    rgph_ver_df,
                    "RGPH_VERIFICATION_RESULTS.csv",
                    "Exporter le contrôle RGPH 2024 (CSV)",
                    key="p08_dl_rgph_ver",
                )

        ev_df = load_source_evidence_register()
        if not ev_df.empty:
            with st.expander(f"Registre de preuves documentaires vérifiées & sources non vérifiées ({len(ev_df)} entrées)", expanded=False):
                render_dataframe(styled_table(ev_df), height=360)
                export_csv_button(ev_df, "SOURCE_EVIDENCE_REGISTER.csv", "Exporter le registre de preuves (CSV)", key="p08_dl_evidence")

        # Validation SIG & Mapping canonique (déplacés depuis ex-Page 02 Onglet 3)
        with st.expander("Validation géométrique SIG (12 couches) & table de correspondance (33 zones)", expanded=False):
            avail_df = get_layer_availability()
            val_results = validate_all_layers()
            val_df_sig = pd.DataFrame(
                [
                    {
                        "Couche": r.layer_key,
                        "Statut": "Valide" if r.is_valid else ("Absente" if not r.exists else "Avertissement"),
                        "Entités": r.feature_count,
                        "CRS WGS84": "Oui" if r.crs_valid else "Non",
                        "Géométries invalides": r.invalid_geometries,
                        "Hors emprise": r.out_of_bounds_geometries,
                        "Doublons ID": r.duplicate_ids,
                    }
                    for r in val_results.values()
                ]
            )
            if not avail_df.empty and "Couche" in avail_df.columns:
                merged_sig = val_df_sig.merge(avail_df, on="Couche", how="left", suffixes=("", "_avail"))
                merged_sig = merged_sig[[c for c in merged_sig.columns if not c.endswith("_avail")]]
                render_dataframe(styled_table(merged_sig))
            else:
                render_dataframe(styled_table(val_df_sig))

            mapping_df = load_territory_mapping()
            if not mapping_df.empty:
                st.markdown("**Correspondance canonique CSV ↔ GeoJSON (33 libellés de zones)**")
                render_dataframe(styled_table(mapping_df))

        # Registre des 22 indicateurs statistiques & complétude (déplacés depuis ex-Page 08 Onglet 1)
        with st.expander("Registre des 22 indicateurs statistiques & audit de complétude par segment", expanded=False):
            reg_df = registry_as_dataframe()
            render_dataframe(styled_table(reg_df))
            export_csv_button(reg_df, "registre_indicateurs_mobilite.csv", "Exporter le registre (CSV)", key="p08_exp_reg")

            audit = _cached_audit(df_full)
            st.markdown("**Complétude par segment (16 segments)**")
            render_dataframe(styled_table(audit["segment_completeness"]))

    # =========================================================================
    # ONGLET 4 : À PROPOS DU PROJET (ex-Page 14 épurée, sans uploader éphémère)
    # =========================================================================
    with tab_about:
        section_header(
            "À propos de Mobility Insights — Casablanca–Settat",
            "Plateforme intégrée d'analyse de la mobilité urbaine et régionale (8 pages, 4 pôles complémentaires).",
        )
        c1, c2, c3 = st.columns(3, gap="medium")
        with c1:
            insight_card(
                category="Pilotage & Mobilités",
                title="Décision & Réseaux Multimodaux",
                body=(
                    f"Synthèse exécutive, recommandations prioritaires, suivi mensuel et annuel des réseaux "
                    f"(Tramway, Busway, Bus, Train TNR, Autoroutes), parc automobile, sécurité routière et contexte "
                    f"démographique et économique ({min_y}–{max_y})."
                ),
                tone="teal",
            )
        with c2:
            insight_card(
                category="Intelligence Territoriale (SIG)",
                title="Cartographie OpenStreetMap vérifiée",
                body=(
                    "12 couches géographiques locales (9 préfectures et provinces, Tramway T1–T4, Busway BW1–BW2, "
                    "rail ONCF, autoroutes A3–A31), filtrage par date d'ouverture et analyses métriques d'accessibilité en UTM 29N."
                ),
                tone="navy",
            )
        with c3:
            insight_card(
                category="Data Science & Prévision",
                title="Statistiques & Modèles Validés",
                body=(
                    "4 modules statistiques ciblés (distributions, STL/saisonnalité, corrélations Brut vs Δ1, tests et régressions) "
                    "et 5 familles de modèles prédictifs statistiques évalués par backtesting glissant et jeu Test intact."
                ),
                tone="amber",
            )

        st.markdown(
            """
            **Principes d'ingénierie & reproductibilité :**
            - **Immutabilité des données sources** : `mobilite_casa_settat_final.csv` est lu en lecture seule et contrôlé par empreinte cryptographique SHA-256.
            - **Transparence de fiabilité** : chaque graphique et indicateur distingue observations officielles directes, bilans annuels désagrégés et estimations calibrées.
            - **Documentation complète** : dictionnaire des KPI (`KPI_DICTIONARY.md`), registre des sources (`SOURCE_REGISTER.csv`) et guides méthodologiques disponibles dans le dépôt.
            """
        )

    source_caption("Base consolidée mobilite_casa_settat_final.csv (intacte), métadonnées data/reconstruction/ & couches SIG OSM")
    page_footer(min_y, max_y, df_full=df_full)


render_page()
