"""11 — Fiabilité et traçabilité des données."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.reconstruction.provenance import (
    CONSOLIDATED_CSV_SHA256_LF,
    verify_original_dataset_immutability,
)
from src.reconstruction.reconciliation import verify_physical_constraints
from ui.chart_theme import apply_plotly_theme, render_dataframe, render_plotly, styled_table
from ui.components import (
    callout_box,
    export_csv_button,
    kpi_row,
    page_footer,
    section_header,
    source_caption,
)
from ui.data_context import (
    DATA_FILE,
    get_official_sources_df,
    load_reconstruction_change_log,
    load_reconstruction_metadata,
    load_reconstruction_validation_results,
)
from ui.layouts import render_standard_page_shell
from ui.theme import COLORS, STATUS_COLORS


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="DONNÉES & TRANSPARENCE",
        title="11 — Fiabilité et traçabilité des données",
        objective=(
            "Contrôler la répartition des statuts de fiabilité, la complétude des indicateurs, "
            "les méthodes de reconstruction statistique et l'inventaire des 18 sources officielles."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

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
    method_count = int(filtered_df["Methode_Estimation"].dropna().nunique())
    st_raw = filtered_df["Statut_Donnee"].fillna("").astype(str).str.strip()
    direct_labelled_n = int((st_raw == "Reelle_Officielle").sum())
    derived_real_n = int((st_raw == "Calculee_Donnees_Reelles").sum())
    pre_service_zeros_n = int(
        (
            (st_raw == "Reelle_Officielle")
            & (filtered_df["Segment"].isin({"Tramway_Casa", "Busway_Casa", "TCSP_Casa_Combine"}))
            & (pd.to_numeric(filtered_df["Voyageurs_Mois"], errors="coerce").fillna(-1) == 0)
        ).sum()
    )
    direct_pct = (direct_labelled_n / total_n * 100.0) if total_n else 0.0
    derived_pct = (derived_real_n / total_n * 100.0) if total_n else 0.0
    mix_pct = float((st_raw == "Mixte_Reelle_Estimee").mean() * 100.0)

    kpi_row(
        [
            {"label": "Sources distinctes actives", "value": str(source_count), "unit": "/ 18 libellés", "tone": "teal"},
            {"label": "Étiquetées directes", "value": f"{direct_pct:.2f}", "unit": "%", "period": f"{direct_labelled_n} lignes (dont {pre_service_zeros_n} zéros pré-service)", "tone": "success"},
            {"label": "Calculées sur réel", "value": f"{derived_pct:.2f}", "unit": "%", "period": f"{derived_real_n} lignes (postes permanents)", "tone": "default"},
            {"label": "Part mixte (bilans réels)", "value": f"{mix_pct:.1f}", "unit": "%", "period": f"{method_count} méthodes CSV", "tone": "amber"},
        ]
    )

    q1, q2 = st.columns([1.2, 1.0], gap="medium")
    with q1:
        # Graphique en barres horizontales (plus lisible et rigoureux qu'un camembert)
        fig = px.bar(
            status_data.sort_values("Nombre", ascending=True),
            x="Nombre",
            y="Statut",
            orientation="h",
            color="Statut",
            color_discrete_map=STATUS_COLORS,
            text=status_data.sort_values("Nombre", ascending=True)["Pourcentage"].map(lambda v: f"{v:.1f} %"),
            title="Répartition des observations par statut de donnée",
            labels={"Nombre": "Nombre d'observations", "Statut": "Statut de fiabilité"},
        )
        fig.update_layout(showlegend=False)
        render_plotly(apply_plotly_theme(fig, 380))

    with q2:
        section_header("Détail par statut & type d'observation")
        render_dataframe(status_data.style.format({"Nombre": "{:,}", "Pourcentage": "{:.2f}%"}))
        obs_breakdown = (
            filtered_df["Type_Observation_Label"]
            .value_counts()
            .rename_axis("Type d'observation")
            .reset_index(name="Observations")
        )
        render_dataframe(styled_table(obs_breakdown))

    # Contrôle de couverture des principaux indicateurs
    section_header(
        "Contrôle de couverture des principaux indicateurs",
        "Les valeurs manquantes reflètent le caractère non applicable d'un indicateur sur certains segments (ex. saturation sur RGPH).",
    )
    quality_map = {
        "Flux journalier (Usagers_ou_Vehicules_Jour_Estime)": "Usagers_ou_Vehicules_Jour_Estime",
        "Voyageurs mensuels (Voyageurs_Mois)": "Voyageurs_Mois",
        "Indice Base 100 (Indice_Frequentation_Base100)": "Indice_Frequentation_Base100",
        "Temps de trajet moyen (Temps_Trajet_Moyen_Min)": "Temps_Trajet_Moyen_Min",
        "Taux de saturation (Taux_Saturation_Pct)": "Taux_Saturation_Pct",
        "Linéaire réseau (Reseau_Km_Reel)": "Reseau_Km_Reel",
        "Tarif moyen (Tarif_Moyen_MAD)": "Tarif_Moyen_MAD",
        "Population totale (Population_Totale)": "Population_Totale",
        "Immatriculations nouvelles (Immatriculations_Nouvelles)": "Immatriculations_Nouvelles",
        "Parc automobile total (Parc_Automobile_Total)": "Parc_Automobile_Total",
        "Accidents corporels (Nombre_Accidents)": "Nombre_Accidents",
        "IPC Transport Base 2017 (IPC_Transport_Base2017)": "IPC_Transport_Base2017",
    }
    q_rows = []
    for lbl, col in quality_map.items():
        if col in filtered_df.columns:
            vals = pd.to_numeric(filtered_df[col], errors="coerce")
            nn = int(vals.notna().sum())
            q_rows.append(
                {
                    "Indicateur": lbl,
                    "Valeurs renseignées": nn,
                    "Couverture (%)": round(nn / len(filtered_df) * 100.0, 1) if len(filtered_df) else 0.0,
                    "Valeurs positives (> 0)": int((vals > 0).sum()),
                    "Valeurs égales à zéro": int((vals == 0).sum()),
                    "Non applicable / manquant": int(vals.isna().sum()),
                }
            )
    quality_df = pd.DataFrame(q_rows)
    render_dataframe(styled_table(quality_df))
    export_csv_button(quality_df, "controle_couverture_indicateurs.csv", "Exporter la couverture (CSV)", key="p11_exp_cov")

    # Inventaire des 18 sources consolidées (depuis SOURCE_REGISTER.csv — AUD-006, AUD-032)
    section_header(
        "Inventaire complet des 18 sources consolidées (SOURCE_REGISTER.csv)",
        "Libellés verbatim de `Source_Reference`, état de preuve primaire et volumes d'observations.",
    )
    official_sources = get_official_sources_df()
    render_dataframe(styled_table(official_sources), height=520)
    total_src_rows = int(official_sources["Lignes"].sum()) if "Lignes" in official_sources.columns else 0
    st.caption(
        f"Total registre : {len(official_sources)} libellés verbatim · {total_src_rows:,} observations mensuelles "
        "(18 cellules RGPH 2024 recoupées en vérification externe ; documents primaires PDF/tableaux bruts non archivés localement).".replace(",", " ")
    )

    with st.expander("Référentiel détaillé des sources et méthodes d'estimation (sélection active)", expanded=False):
        s_cols = [c for c in ["Famille", "Mode", "Statut_Label", "Methode_Estimation", "Source_Reference"] if c in filtered_df.columns]
        sources_df = (
            filtered_df[s_cols]
            .drop_duplicates()
            .sort_values(s_cols)
            .rename(
                columns={
                    "Mode": "Segment / Réseau",
                    "Statut_Label": "Statut",
                    "Methode_Estimation": "Méthode d'estimation / construction",
                    "Source_Reference": "Source de référence",
                }
            )
        )
        render_dataframe(styled_table(sources_df))
        export_csv_button(sources_df, "referentiel_sources_methodes.csv", "Exporter le référentiel (CSV)", key="p11_exp_ref")

    # ── Sous-section dédiée : Fiabilité de la reconstruction historique & validation empirique (Phase 12) ──
    _render_reconstruction_reliability_subsection(df_full)

    source_caption("Base consolidée mobilite_casa_settat_final.csv (intacte), couche dérivée data/derived/ & métadonnées data/reconstruction/")
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


def _render_reconstruction_reliability_subsection(df_full: pd.DataFrame) -> None:
    """Affiche l'audit de reconstruction, la provenance par indicateur, la validation empirique et les contrôles en direct (AUD-051)."""
    meta_df = load_reconstruction_metadata()
    val_df = load_reconstruction_validation_results()
    chg_df = load_reconstruction_change_log()

    # AUD-051 : recalculer EN DIRECT les contraintes physiques et la concordance d'empreinte sur le dataset chargé
    live_phys = verify_physical_constraints(df_full)
    live_frac = int(live_phys.get("fractional_integer_violations", 0))
    live_neg = int(live_phys.get("negative_violations", 0))
    live_tcsp = live_phys.get("tcsp_2025_max_monthly_error")
    live_tcsp_str = "N/A" if live_tcsp is None else f"{live_tcsp:g}"
    live_all_ok = bool(live_phys.get("all_passed", False))
    parc_audit = live_phys.get("parc_registration_audit", {}) or {}
    derived_rep = df_full.attrs.get("derived_layer_report", {}) or {}

    immut_check = verify_original_dataset_immutability(DATA_FILE, CONSOLIDATED_CSV_SHA256_LF) if DATA_FILE.exists() else {"immutable": False, "canonical_lf_sha256": "absent"}
    is_prod_snapshot = bool(immut_check.get("immutable", False)) and len(df_full) == 6724 and live_all_ok

    section_header(
        "Audit scientifique de la reconstruction historique & contrôles en direct",
        (
            "Traçabilité au niveau cellule (indicateur × date × segment × zone), validation sur séries officielles "
            "masquées, vérifications physiques calculées en direct sur les données chargées et incertitude calibrée."
        ),
    )

    if not live_all_ok:
        callout_box(
            "Alerte de contrôle physique en direct (AUD-051)",
            (
                f"Les contrôles calculés en direct sur le jeu de données chargé détectent des écarts : "
                f"décimales interdites={live_frac}, valeurs négatives={live_neg}, écart mensuel TCSP 2025={live_tcsp_str}, "
                f"sommes annuelles SR non entières={live_phys.get('sr_non_integer_annual_sums', 0)}. "
                "L'instantané archivé v1.0 → v1.1 ci-dessous ne couvre pas cet état temporaire."
            ),
            warning=True,
        )

    if meta_df.empty:
        callout_box(
            "Métadonnées de reconstruction non générées",
            "Exécutez `python scripts/run_reconstruction_pipeline.py --full` pour générer les tables de provenance, "
            "validation empirique et comparaison Original vs Candidat.",
            warning=True,
        )
        return

    callout_box(
        "Principe d'intégrité v1.1.0 & couche analytique dérivée v1.2.0",
        (
            f"Fichier source `{DATA_FILE.name}` (SHA-256 LF `{str(immut_check.get('canonical_lf_sha256', ''))[:12]}…`, "
            f"{'conforme au manifeste de production' if is_prod_snapshot else 'état différent du manifeste de production'}). "
            "Les 462 lignes étiquetées officielles/calculées (6,87 %) restent verrouillées octet par octet ; "
            f"la couche analytique dérivée (`data/derived/`) corrige de façon réversible "
            f"{int(derived_rep.get('urbanization_cells_recalculated', 0))} taux d'urbanisation interpolés "
            "sans toucher au CSV brut."
        ),
        warning=not is_prod_snapshot,
    )

    n_meta = len(meta_df)
    n_mod = len(chg_df)
    n_unc = int(meta_df["Uncertainty_Lower"].notna().sum())
    n_rec_cells = int((~meta_df["Original_Status"].isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"])).sum())
    unc_pct = (100.0 * n_unc / max(1, n_rec_cells))

    kpi_row(
        [
            {"label": "Cellules tracées (métadonnées)", "value": f"{n_meta:,}".replace(",", " "), "unit": "cellules", "tone": "teal"},
            {"label": "Journal exhaustif v1.0 → v1.1", "value": f"{n_mod:,}".replace(",", " "), "unit": "cellules (primaires + dérivées)", "tone": "amber"},
            {"label": "Incertitude calibrée", "value": f"{unc_pct:.1f}", "unit": f"% ({n_unc:,})".replace(",", " "), "tone": "default"},
            {
                "label": "Contrôle direct : décimales / TCSP",
                "value": f"{live_frac} / {live_tcsp_str}",
                "unit": f"négatifs={live_neg} (calcul en direct)",
                "tone": "success" if live_all_ok else "amber",
            },
        ]
    )

    if parc_audit.get("available"):
        st.caption(
            f"Contrôle d'additivité Parc Automobile (AUD-014, 2014–2023, données brutes immuables) : "
            f"{parc_audit['n_months_discrepant']}/{parc_audit['n_months_checked']} mois présentent un résidu d'arrondi "
            f"entre somme des provinces et total régional Casablanca-Settat "
            f"(min = {parc_audit['min_monthly_diff']:+.0f}, max = {parc_audit['max_monthly_diff']:+.0f} immatriculations/mois)."
        )

    # Filtres dédiés (Phase 12)
    f1, f2, f3 = st.columns(3)
    with f1:
        ind_opts = sorted(meta_df["Indicator"].dropna().unique().tolist())
        sel_inds = st.multiselect("Indicateur", options=ind_opts, default=[], key="p11_rec_ind")
        seg_opts = sorted(meta_df["Segment"].dropna().unique().tolist())
        sel_segs = st.multiselect("Segment", options=seg_opts, default=[], key="p11_rec_seg")
    with f2:
        zone_opts = sorted(meta_df["Zone"].dropna().unique().tolist())
        sel_zones = st.multiselect("Zone géographique", options=zone_opts, default=[], key="p11_rec_zone")
        meth_opts = sorted(meta_df["Reconstruction_Method"].dropna().unique().tolist())
        sel_meths = st.multiselect("Méthode de reconstruction", options=meth_opts, default=[], key="p11_rec_meth")
    with f3:
        rel_opts = sorted(meta_df["Reliability_Category"].dropna().unique().tolist())
        sel_rels = st.multiselect("Catégorie de fiabilité", options=rel_opts, default=[], key="p11_rec_rel")
        years_col = pd.to_numeric(meta_df["Date"].astype(str).str.slice(0, 4), errors="coerce")
        yr_min, yr_max = int(years_col.min()), int(years_col.max())
        sel_yrs = st.slider("Période historique", min_value=yr_min, max_value=yr_max, value=(yr_min, yr_max), key="p11_rec_yr")

    m_filt = meta_df.copy()
    m_filt["_yr"] = years_col
    m_filt = m_filt[m_filt["_yr"].between(sel_yrs[0], sel_yrs[1])]
    if sel_inds:
        m_filt = m_filt[m_filt["Indicator"].isin(sel_inds)]
    if sel_segs:
        m_filt = m_filt[m_filt["Segment"].isin(sel_segs)]
    if sel_zones:
        m_filt = m_filt[m_filt["Zone"].isin(sel_zones)]
    if sel_meths:
        m_filt = m_filt[m_filt["Reconstruction_Method"].isin(sel_meths)]
    if sel_rels:
        m_filt = m_filt[m_filt["Reliability_Category"].isin(sel_rels)]

    tab_prov, tab_val, tab_comp = st.tabs(
        [
            "Provenance & méthodes",
            f"Validation empirique ({len(val_df)} tests)",
            "Consolidation v1.0 → v1.1 (archive documentée)",
        ]
    )

    with tab_prov:
        if m_filt.empty:
            st.info("Aucune entrée de métadonnées ne correspond aux filtres actifs.")
        else:
            c_left, c_right = st.columns([1.15, 1.0], gap="medium")
            with c_left:
                rel_dist = (
                    m_filt["Reliability_Category"]
                    .value_counts()
                    .rename_axis("Catégorie de fiabilité")
                    .reset_index(name="Cellules")
                )
                fig_rel = px.bar(
                    rel_dist.sort_values("Cellules", ascending=True),
                    x="Cellules",
                    y="Catégorie de fiabilité",
                    orientation="h",
                    color_discrete_sequence=[COLORS["teal"]],
                    title="Répartition des cellules par catégorie de fiabilité (sélection)",
                )
                render_plotly(apply_plotly_theme(fig_rel, 340), key="p11_rec_rel_bar")
            with c_right:
                meth_dist = (
                    m_filt["Reconstruction_Method"]
                    .value_counts()
                    .head(10)
                    .rename_axis("Méthode")
                    .reset_index(name="Cellules")
                )
                render_dataframe(styled_table(meth_dist), height=340)

            show_cols = [
                "Date", "Segment", "Zone", "Indicator", "Original_Value", "Reconstructed_Value",
                "Original_Status", "Reconstruction_Method", "Validation_Status", "Gap_Length", "Validation_sMAPE",
                "Uncertainty_Lower", "Uncertainty_Upper", "Calibration_Method", "Reliability_Category",
            ]
            render_dataframe(m_filt[[c for c in show_cols if c in m_filt.columns]].head(300), height=360)
            st.caption(
                f"Affichage des 300 premières entrées sur {len(m_filt):,} cellules filtrées. "
                "Les bornes d'incertitude sont laissées vides lorsque la calibration empirique n'est pas disponible.".replace(",", " ")
            )

    with tab_val:
        if val_df.empty:
            st.info("Aucun résultat de validation empirique disponible.")
        else:
            v_show = val_df.copy()
            if sel_inds:
                v_show = v_show[v_show["indicator"].isin(sel_inds)]
            render_dataframe(styled_table(v_show), height=420)
            st.caption(
                "Expériences conduites exclusivement sur les 5 familles d'observations officielles vérifiées "
                "(Bus_Casa 2006–2013, Postes Permanents 2021–2022, Sécurité Routière 2007/2012–2013, IPC HCP 2017–2026, RGPH 1960–2024)."
            )

    with tab_comp:
        if not is_prod_snapshot:
            st.warning(
                "Instantané d'archive v1.0 → v1.1 : le jeu de données actuellement chargé diffère du "
                "manifeste consolidé de production (contrôles en direct affichés ci-dessus)."
            )
        reconcil_summary = pd.DataFrame(
            [
                {"Contrôle scientifique": "Observations officielles verrouillées", "Archive v1.0.0": "462 (6,87 %)", "Consolidé v1.1.0": "462 (6,87 % — inchangé)", "Décision": "Préservé"},
                {"Contrôle scientifique": "Sécurité routière — comptages décimaux", "Archive v1.0.0": "1 490 décimales / 91 sommes", "Consolidé v1.1.0": "0 décimale / 0 écart géo", "Décision": "Accepté (validation directe)"},
                {"Contrôle scientifique": "Démographie multi-RGPH (4 zones)", "Archive v1.0.0": "PCHIP (sMAPE 11,97 %)", "Consolidé v1.1.0": "Linéaire (sMAPE 9,08 %, additif)", "Décision": "Accepté (CV 10 RGPH)"},
                {"Contrôle scientifique": "Bus_Casa (2014–2018 & Mixte)", "Archive v1.0.0": "Saut jan. 41,66 % (4,96×)", "Consolidé v1.1.0": "Kalman/Denton : 9,46 % (1,09×)", "Décision": "Accepté (révision documentée AUD-031)"},
                {"Contrôle scientifique": "Postes Permanents (29 mois intérieurs)", "Archive v1.0.0": "Saut jan. 34,23 % (2,41×)", "Consolidé v1.1.0": "PCHIP : 16,49 % (CAGR −3,65 %)", "Décision": "Accepté (42 mois réels)"},
                {"Contrôle scientifique": "Hiérarchie TCSP 2025 (Tram + Busway)", "Archive v1.0.0": "Écart max 520 voy./mois", "Consolidé v1.1.0": "Écart exact 0 voy. (110 M)", "Décision": "Accepté (comptable)"},
                {"Contrôle scientifique": "Urbanisation Grand Casa (couche dérivée v1.2)", "Archive v1.0.0": "515 taux discordants", "Consolidé v1.1.0": "Corrigé dans data/derived/ (CSV brut intact)", "Décision": "Couche dérivée réversible (AUD-002)"},
                {"Contrôle scientifique": "Tramway 2013–2024 & Saturation", "Archive v1.0.0": "Original Casa Transports", "Consolidé v1.1.0": "Conservé intact (0 sat. modifiée)", "Décision": "Rejeté (non transférable)"},
                {"Contrôle scientifique": "A3–A31, ADM & ONCF National", "Archive v1.0.0": "Original MEE/ADM/ONCF", "Consolidé v1.1.0": "Conservé intact", "Décision": "Rejeté (aucun banc direct)"},
                {"Contrôle scientifique": "PIB_Regional_MDH (% vs MDH)", "Archive v1.0.0": "31,3–32,3 % (unité ambiguë)", "Consolidé v1.1.0": "Préservé intact & dédupliqué (6 ans)", "Décision": "Conservé (non fabriqué)"},
            ]
        )
        render_dataframe(styled_table(reconcil_summary), height=390)
        if not chg_df.empty:
            chg_summary = (
                chg_df.groupby(["Segment", "Indicator", "Method"], as_index=False)
                .agg(
                    Cellules_modifiees=("Delta", "size"),
                    Ecart_rel_median_pct=("Delta_Pct", lambda s: round(float(s.abs().median()), 2) if s.notna().any() else 0.0),
                )
                .sort_values("Cellules_modifiees", ascending=False)
            )
            st.markdown(f"##### Synthèse des {len(chg_df):,} cellules modifiées tracées (v1.0 → v1.1, primaires + dérivées)".replace(",", " "))
            render_dataframe(styled_table(chg_summary), height=300)


render_page()
