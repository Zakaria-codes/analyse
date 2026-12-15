"""11 — Fiabilité et traçabilité des données."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ui.chart_theme import apply_plotly_theme, render_dataframe, render_plotly, styled_table
from ui.components import (
    export_csv_button,
    kpi_row,
    page_footer,
    section_header,
    source_caption,
)
from ui.data_context import get_official_sources_df
from ui.layouts import render_standard_page_shell
from ui.theme import STATUS_COLORS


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
    off_pct = float(st_raw.isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"]).mean() * 100.0)
    mix_pct = float((st_raw == "Mixte_Reelle_Estimee").mean() * 100.0)

    kpi_row(
        [
            {"label": "Sources distinctes actives", "value": str(source_count), "unit": "/ 18 sources", "tone": "teal"},
            {"label": "Méthodes statistiques", "value": str(method_count), "unit": "méthodes", "tone": "default"},
            {"label": "Part officielle directe", "value": f"{off_pct:.1f}", "unit": "%", "tone": "success"},
            {"label": "Part mixte (bilans réels)", "value": f"{mix_pct:.1f}", "unit": "%", "tone": "amber"},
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

    # Inventaire des 18 sources officielles
    section_header(
        "Inventaire complet des 18 sources officielles consolidées",
        "Segments couverts, périodes et volumes d'observations du dataset source.",
    )
    official_sources = get_official_sources_df()
    render_dataframe(styled_table(official_sources), height=520)
    st.caption(
        f"Total consolidé : {len(official_sources)} sources officielles · "
        f"{int(official_sources['Lignes'].sum()):,} observations mensuelles.".replace(",", " ")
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

    source_caption("Base consolidée mobilite_casa_settat_final.csv (intacte)")
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
