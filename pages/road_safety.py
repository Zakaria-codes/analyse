"""06 — Parc automobile, réseau routier et sécurité routière."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ui.chart_theme import apply_plotly_theme, format_number, positive_mean, render_plotly
from ui.components import empty_state, kpi_row, page_footer, reliability_banner, source_caption
from ui.layouts import render_standard_page_shell


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="ANALYSE DES MOBILITÉS",
        title="06 — Parc automobile, réseau routier et sécurité routière",
        objective=(
            "Analyser territorialement la motorisation (parc, immatriculations, taxis), "
            "l'accidentalité routière et le réseau routier classé de la région Casablanca–Settat."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    parc_df = filtered_df[filtered_df["Segment"] == "Parc_Automobile"].copy()
    taxi_df = filtered_df[filtered_df["Segment"] == "Taxi_Casa"].copy()
    secu_df = filtered_df[filtered_df["Segment"] == "Securite_Routiere"].copy()
    routes_df = filtered_df[filtered_df["Segment"] == "Reseau_Routier_Terrestre"].copy()

    if parc_df.empty and taxi_df.empty and secu_df.empty and routes_df.empty:
        empty_state(
            "Aucune observation des segments Parc, Routes ou Sécurité routière",
            "Activez la famille « Parc Auto, Routes & Sécurité » ou réinitialisez les filtres latéraux.",
        )
        page_footer()
        return

    # MI-017 : cadrer les cartes KPI sur un niveau géographique unique et non mélangé (jamais régional + provincial + national)
    reg_imm = parc_df[(parc_df["Zone"] == "Casablanca-Settat") & parc_df["Immatriculations_Nouvelles"].notna()]
    if not reg_imm.empty:
        imm_kpi_val = format_number(float(reg_imm["Immatriculations_Nouvelles"].mean()), 0)
        imm_kpi_period = f"Région Casa–Settat (n = {len(reg_imm)} mois)"
    else:
        non_nat_imm = parc_df[(~parc_df["Zone"].isin({"Morocco (National)", "Maroc (National)", "Casablanca-Settat", "Grand Casablanca"})) & parc_df["Immatriculations_Nouvelles"].notna()]
        imm_kpi_val = format_number(positive_mean(non_nat_imm["Immatriculations_Nouvelles"]), 0)
        imm_kpi_period = f"Moy./zone hors national (n = {len(non_nat_imm)})"

    reg_secu = secu_df[(secu_df["Zone"] == "Casablanca-Settat") & secu_df["Nombre_Accidents"].notna()]
    if not reg_secu.empty:
        acc_kpi_val = format_number(float(reg_secu["Nombre_Accidents"].mean()), 1)
        acc_kpi_period = f"Région Casa–Settat (n = {len(reg_secu)} mois)"
    else:
        gc_secu = secu_df[(secu_df["Zone"] == "Grand Casablanca") & secu_df["Nombre_Accidents"].notna()]
        if not gc_secu.empty:
            acc_kpi_val = format_number(float(gc_secu["Nombre_Accidents"].mean()), 1)
            acc_kpi_period = f"Grand Casablanca (n = {len(gc_secu)} mois)"
        else:
            prov_secu = secu_df[(~secu_df["Zone"].isin({"Casablanca-Settat", "Grand Casablanca", "Casablanca - Médiouna - Nouaceur"})) & secu_df["Nombre_Accidents"].notna()]
            acc_kpi_val = format_number(float(prov_secu["Nombre_Accidents"].mean()), 1) if not prov_secu.empty else "—"
            acc_kpi_period = f"Moy./province zéros inclus (n = {len(prov_secu)} obs.)"

    # KPIs de synthèse
    kpi_row(
        [
            {
                "label": "Observations Parc & Taxis",
                "value": f"{len(parc_df) + len(taxi_df):,}".replace(",", " "),
                "unit": "lignes",
                "period": "NARSA / METL / Wilaya",
                "tone": "teal",
            },
            {
                "label": "Immatriculations moy./mois",
                "value": imm_kpi_val,
                "unit": "véh./mois",
                "period": imm_kpi_period,
                "tone": "default",
            },
            {
                "label": "Accidents moy./mois",
                "value": acc_kpi_val,
                "unit": "accidents",
                "period": acc_kpi_period,
                "tone": "amber",
            },
            {
                "label": "Observations Réseau routier",
                "value": f"{len(routes_df):,}".replace(",", " "),
                "unit": "lignes",
                "period": "MEE / HCP",
                "tone": "default",
            },
        ]
    )

    tab_parc, tab_secu, tab_routes = st.tabs(
        [
            "Parc automobile, Immatriculations & Taxis",
            "Sécurité routière (Accidents & Victimes)",
            "Infrastructure routière classée",
        ]
    )

    with tab_parc:
        if parc_df.empty and taxi_df.empty:
            st.info("Aucune observation des segments « Parc Automobile » ou « Taxis » dans la sélection.")
        else:
            if not parc_df.empty:
                aggregate_parc = {"Casablanca-Settat", "Grand Casablanca"}
                national_parc = {"Morocco (National)", "Maroc (National)"}

                parc_scale = st.radio(
                    "Échelle territoriale pour les immatriculations & le parc",
                    options=[
                        "Détail provincial & préfectoral (hors totaux agrégés)",
                        "Totaux régionaux (Casablanca–Settat / Grand Casablanca)",
                        "Benchmark national (Maroc)",
                    ],
                    horizontal=True,
                    key="p06_parc_scale",
                )
                if parc_scale.startswith("Détail"):
                    p_view = parc_df[~parc_df["Zone"].isin(aggregate_parc | national_parc)]
                elif parc_scale.startswith("Totaux"):
                    p_view = parc_df[parc_df["Zone"].isin(aggregate_parc)]
                else:
                    p_view = parc_df[parc_df["Zone"].isin(national_parc)]

                pc1, pc2 = st.columns(2, gap="medium")
                with pc1:
                    imm_data = p_view.dropna(subset=["Immatriculations_Nouvelles"]).sort_values("Date")
                    if not imm_data.empty:
                        fig = px.line(
                            imm_data,
                            x="Date",
                            y="Immatriculations_Nouvelles",
                            color="Zone",
                            labels={"Date": "Date", "Immatriculations_Nouvelles": "Nouvelles immatriculations / mois", "Zone": "Territoire"},
                            title="Évolution mensuelle des immatriculations nouvelles",
                        )
                        render_plotly(apply_plotly_theme(fig, 440))
                    else:
                        st.info("Pas de série d'immatriculations pour cette échelle sur la période.")

                with pc2:
                    stock_data = p_view.dropna(subset=["Parc_Automobile_Total"]).sort_values("Date")
                    if not stock_data.empty:
                        # AUD-030 : ne jamais relier par un trait continu des décennies non observées (ex. 1970→2012→2018)
                        reindexed_parts = []
                        for z_name, z_grp in stock_data.groupby("Zone", sort=True):
                            z_sub = z_grp[["Date", "Parc_Automobile_Total"]].drop_duplicates("Date").sort_values("Date").copy()
                            if len(z_sub) >= 2:
                                dates_z = pd.DatetimeIndex(z_sub["Date"])
                                full_grid = pd.date_range(dates_z.min(), dates_z.max(), freq="MS")
                                if len(full_grid) <= 1200:
                                    z_grid = pd.DataFrame({"Date": full_grid}).merge(z_sub, on="Date", how="left")
                                    z_grid["Zone"] = z_name
                                    reindexed_parts.append(z_grid)
                                else:
                                    z_sub["Zone"] = z_name
                                    reindexed_parts.append(z_sub)
                            else:
                                z_sub["Zone"] = z_name
                                reindexed_parts.append(z_sub)
                        plot_stock = pd.concat(reindexed_parts, ignore_index=True) if reindexed_parts else stock_data
                        fig = px.line(
                            plot_stock,
                            x="Date",
                            y="Parc_Automobile_Total",
                            color="Zone",
                            markers=True,
                            labels={"Date": "Date", "Parc_Automobile_Total": "Véhicules en circulation", "Zone": "Territoire"},
                            title="Évolution du stock de parc automobile (ruptures visibles sur périodes non observées)",
                        )
                        fig.update_traces(connectgaps=False)
                        render_plotly(apply_plotly_theme(fig, 440))
                        st.caption(
                            "Note AUD-030 : les périodes dépourvues d'observation (ex. lacunes pluriannuelles 1970–2012 et 2012–2018 "
                            "sur le stock national) sont laissées volontairement interrompues (`connectgaps=False`)."
                        )
                    elif not imm_data.empty:
                        imm_by_zone = imm_data.groupby("Zone", as_index=False)["Immatriculations_Nouvelles"].mean().sort_values("Immatriculations_Nouvelles", ascending=False)
                        fig = px.bar(
                            imm_by_zone,
                            x="Zone",
                            y="Immatriculations_Nouvelles",
                            color="Zone",
                            text_auto=".0f",
                            labels={"Zone": "Territoire", "Immatriculations_Nouvelles": "Moyenne mensuelle"},
                            title="Immatriculations mensuelles moyennes par territoire",
                        )
                        fig.update_layout(showlegend=False)
                        render_plotly(apply_plotly_theme(fig, 440))

            if not taxi_df.empty:
                t_data = taxi_df.dropna(subset=["Nombre_Taxis"]).sort_values("Date")
                if not t_data.empty:
                    fig = px.line(
                        t_data,
                        x="Date",
                        y="Nombre_Taxis",
                        color="Zone",
                        markers=True,
                        labels={"Date": "Date", "Nombre_Taxis": "Flotte de taxis (petits + grands)", "Zone": "Périmètre"},
                        title="Évolution de la flotte de taxis à Casablanca (2003–2014)",
                    )
                    render_plotly(apply_plotly_theme(fig, 360))

    with tab_secu:
        if secu_df.empty:
            st.info("Aucune observation « Sécurité Routière » (couverture 2007–2020) dans la sélection.")
        else:
            regional_secu = {"Casablanca-Settat", "Grand Casablanca", "Casablanca - Médiouna - Nouaceur"}
            sc_ctrl1, sc_ctrl2 = st.columns([1.3, 1.0])
            with sc_ctrl1:
                secu_scale = st.radio(
                    "Périmètre géographique",
                    options=["Provinces & Préfectures détaillées", "Agrégats régionaux (Casablanca–Settat / Grand Casa)"],
                    horizontal=True,
                    key="p06_secu_scale",
                )
            with sc_ctrl2:
                secu_map = {
                    "Accidents corporels": "Nombre_Accidents",
                    "Décès": "Nombre_Deces",
                    "Blessés graves": "Nombre_Blesses_Graves",
                    "Blessés légers": "Nombre_Blesses_Legers",
                }
                secu_label = st.selectbox("Indicateur d'accidentalité", list(secu_map.keys()), key="p06_secu_metric")
                secu_col = secu_map[secu_label]

            s_view = secu_df[~secu_df["Zone"].isin(regional_secu)] if secu_scale.startswith("Provinces") else secu_df[secu_df["Zone"].isin(regional_secu)]
            s_view = s_view.dropna(subset=[secu_col]).sort_values("Date")

            if s_view.empty:
                st.info("Aucune donnée pour cet indicateur et ce périmètre sur la période filtrée.")
            else:
                # MI-025 : réindexer chaque zone sur une grille mensuelle complète pour couper les courbes sur les lacunes (2018–2019)
                reindexed_parts = []
                for z_name, g_z in s_view.groupby("Zone", sort=True):
                    g_clean = g_z.sort_values("Date").drop_duplicates("Date")
                    full_grid = pd.date_range(g_clean["Date"].min(), g_clean["Date"].max(), freq="MS")
                    g_full = pd.DataFrame({"Date": full_grid}).merge(g_clean[["Date", secu_col]], on="Date", how="left")
                    g_full["Zone"] = z_name
                    reindexed_parts.append(g_full)
                s_plot = pd.concat(reindexed_parts, ignore_index=True)

                sc1, sc2 = st.columns([1.25, 1.0], gap="medium")
                with sc1:
                    fig = px.line(
                        s_plot,
                        x="Date",
                        y=secu_col,
                        color="Zone",
                        labels={"Date": "Date", secu_col: f"{secu_label} / mois", "Zone": "Zone"},
                        title=f"Évolution mensuelle : {secu_label}",
                    )
                    fig.update_traces(connectgaps=False)
                    render_plotly(apply_plotly_theme(fig, 440, subtitle="Les ruptures de tracé reflètent les années absentes du jeu de données (ex. 2018–2019)"))
                with sc2:
                    zone_tot = s_view.groupby("Zone", as_index=False)[secu_col].mean().sort_values(secu_col, ascending=False)
                    fig = px.bar(
                        zone_tot,
                        x="Zone",
                        y=secu_col,
                        color="Zone",
                        text_auto=".1f",
                        labels={"Zone": "Territoire", secu_col: "Moyenne mensuelle"},
                        title=f"Moyenne mensuelle par territoire ({secu_label})",
                    )
                    fig.update_layout(showlegend=False)
                    render_plotly(apply_plotly_theme(fig, 440))

    with tab_routes:
        if routes_df.empty:
            st.info("Aucune observation « Réseau Routier Classé » (couverture 2017–2024) dans la sélection.")
        else:
            prov_routes = routes_df[~routes_df["Zone"].isin({"Casablanca-Settat", "Maroc (Réseau Routier National)"})]
            reg_nat = routes_df[routes_df["Zone"].isin({"Casablanca-Settat", "Maroc (Réseau Routier National)"})]

            rc1, rc2 = st.columns(2, gap="medium")
            with rc1:
                if not prov_routes.empty:
                    prov_agg = (
                        prov_routes.dropna(subset=["Reseau_Km_Reel"])
                        .sort_values("Date")
                        .groupby("Zone", as_index=False)["Reseau_Km_Reel"]
                        .last()
                        .sort_values("Reseau_Km_Reel", ascending=False)
                    )
                    fig = px.bar(
                        prov_agg,
                        x="Zone",
                        y="Reseau_Km_Reel",
                        color="Zone",
                        text_auto=".0f",
                        labels={"Zone": "Province / Préfecture", "Reseau_Km_Reel": "Kilomètres classés"},
                        title="Réseau routier classé par province / préfecture (km)",
                    )
                    fig.update_layout(showlegend=False)
                    render_plotly(apply_plotly_theme(fig, 410))
                else:
                    st.info("Détail provincial routier disponible sur l'année de référence 2020.")
            with rc2:
                if not reg_nat.empty:
                    fig = px.line(
                        reg_nat.sort_values("Date"),
                        x="Date",
                        y="Reseau_Km_Reel",
                        color="Zone",
                        markers=True,
                        labels={"Date": "Date", "Reseau_Km_Reel": "Linéaire routier (km)", "Zone": "Périmètre"},
                        title="Linéaire routier classé : Région Casa–Settat vs National",
                    )
                    render_plotly(apply_plotly_theme(fig, 410))

    combined = filtered_df[filtered_df["Segment"].isin({"Parc_Automobile", "Taxi_Casa", "Securite_Routiere", "Reseau_Routier_Terrestre"})]
    reliability_banner(combined)
    source_caption("NARSA / METL / DRET, MTL, Gendarmerie Royale, MEE / HCP, Wilaya")
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
