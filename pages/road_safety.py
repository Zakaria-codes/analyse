"""04 — Motorisation, réseau routier et sécurité routière."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ui.chart_theme import apply_plotly_theme, format_number, positive_mean, render_plotly
from ui.components import callout_box, empty_state, kpi_row, page_footer, reliability_banner, source_caption
from ui.layouts import render_standard_page_shell
from ui.theme import COLORS


def _year_span(frame: pd.DataFrame) -> str:
    if frame is None or frame.empty or "Annee" not in frame.columns:
        return "Hors sélection"
    yrs = pd.to_numeric(frame["Annee"], errors="coerce").dropna().astype(int)
    if yrs.empty:
        return "Hors sélection"
    lo, hi = int(yrs.min()), int(yrs.max())
    return f"{lo}" if lo == hi else f"{lo}–{hi}"


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="ANALYSE DES MOBILITÉS",
        title="04 — Motorisation, routes & sécurité",
        objective=(
            "Analyser territorialement le parc automobile et les immatriculations (1965–2023), "
            "l'accidentalité routière (2007–2020) et le réseau routier classé (2017–2024) à Casablanca–Settat."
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
            "Activez la famille « Parc Auto, Routes & Sécurité » ou élargissez la plage d'années dans la barre latérale.",
        )
        page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)
        return

    # KPIs métier uniquement (suppression des compteurs techniques de lignes CSV)
    reg_imm = parc_df[(parc_df["Zone"] == "Casablanca-Settat") & parc_df["Immatriculations_Nouvelles"].notna()]
    if not reg_imm.empty:
        imm_kpi_val = format_number(float(reg_imm["Immatriculations_Nouvelles"].mean()), 0)
        imm_kpi_period = f"Région Casa–Settat ({_year_span(reg_imm)})"
    else:
        non_nat_imm = parc_df[
            (~parc_df["Zone"].isin({"Morocco (National)", "Maroc (National)", "Casablanca-Settat", "Grand Casablanca"}))
            & parc_df["Immatriculations_Nouvelles"].notna()
        ]
        imm_kpi_val = format_number(positive_mean(non_nat_imm["Immatriculations_Nouvelles"]), 0)
        imm_kpi_period = f"Moy./zone ({_year_span(non_nat_imm)})"

    reg_secu = secu_df[(secu_df["Zone"] == "Casablanca-Settat") & secu_df["Nombre_Accidents"].notna()]
    if not reg_secu.empty:
        acc_kpi_val = format_number(float(reg_secu["Nombre_Accidents"].mean()), 1)
        acc_kpi_period = f"Région Casa–Settat ({_year_span(reg_secu)})"
    else:
        gc_secu = secu_df[(secu_df["Zone"] == "Grand Casablanca") & secu_df["Nombre_Accidents"].notna()]
        if not gc_secu.empty:
            acc_kpi_val = format_number(float(gc_secu["Nombre_Accidents"].mean()), 1)
            acc_kpi_period = f"Grand Casablanca ({_year_span(gc_secu)})"
        else:
            prov_secu = secu_df[
                (~secu_df["Zone"].isin({"Casablanca-Settat", "Grand Casablanca", "Casablanca - Médiouna - Nouaceur"}))
                & secu_df["Nombre_Accidents"].notna()
            ]
            acc_kpi_val = format_number(float(prov_secu["Nombre_Accidents"].mean()), 1) if not prov_secu.empty else "—"
            acc_kpi_period = f"Moy./province ({_year_span(prov_secu)})" if not prov_secu.empty else "Couverture 2007–2020"

    reg_routes = routes_df[(routes_df["Zone"] == "Casablanca-Settat") & routes_df["Reseau_Km_Reel"].notna()].sort_values("Date")
    if not reg_routes.empty:
        route_kpi_val = format_number(float(reg_routes["Reseau_Km_Reel"].iloc[-1]), 0)
        route_kpi_period = f"Région Casa–Settat ({int(reg_routes['Annee'].iloc[-1])})"
    else:
        route_kpi_val = format_number(positive_mean(routes_df["Reseau_Km_Reel"]), 0) if not routes_df.empty else "—"
        route_kpi_period = f"Couverture {_year_span(routes_df)}" if not routes_df.empty else "Couverture 2017–2024"

    taxi_pos = taxi_df[taxi_df["Nombre_Taxis"].notna()].sort_values("Date") if not taxi_df.empty else pd.DataFrame()
    taxi_kpi_val = format_number(float(taxi_pos["Nombre_Taxis"].iloc[-1]), 0) if not taxi_pos.empty else "—"
    taxi_kpi_period = f"Dernier relevé ({int(taxi_pos['Annee'].iloc[-1])})" if not taxi_pos.empty else "Couverture 2003–2014"

    kpi_row(
        [
            {
                "label": "Immatriculations moy./mois",
                "value": imm_kpi_val,
                "unit": "véh./mois",
                "period": imm_kpi_period,
                "reliability": "NARSA / METL",
                "tone": "teal",
            },
            {
                "label": "Accidents moy./mois",
                "value": acc_kpi_val,
                "unit": "acc./mois",
                "period": acc_kpi_period,
                "reliability": "MTL / NARSA / GR",
                "tone": "amber",
            },
            {
                "label": "Réseau routier classé",
                "value": route_kpi_val,
                "unit": "km",
                "period": route_kpi_period,
                "reliability": "MEE / HCP",
                "tone": "default",
            },
            {
                "label": "Flotte de taxis (Casa)",
                "value": taxi_kpi_val,
                "unit": "taxis",
                "period": taxi_kpi_period,
                "reliability": "Wilaya / HCP",
                "tone": "default",
            },
        ]
    )

    tab_parc, tab_secu, tab_routes = st.tabs(
        [
            "Parc, Immatriculations & Taxis (1965–2023)",
            "Sécurité routière (2007–2020)",
            "Infrastructure routière (2017–2024)",
        ]
    )

    # =========================================================================
    # ONGLET 1 : PARC AUTOMOBILE, IMMATRICULATIONS & TAXIS
    # =========================================================================
    with tab_parc:
        if parc_df.empty and taxi_df.empty:
            callout_box(
                "Couverture temporelle : Parc 1965–2023 · Taxis 2003–2014",
                "Aucune observation disponible dans les filtres actifs (années ou statut de fiabilité). "
                "Élargissez la plage d'années ou incluez les bilans mixtes/estimés dans la barre latérale.",
                warning=True,
            )
        else:
            if not parc_df.empty:
                aggregate_parc = {"Casablanca-Settat", "Grand Casablanca"}
                national_parc = {"Morocco (National)", "Maroc (National)"}

                # Détecter les échelles réellement peuplées pour éviter un écran vide sous filtre strict (ex. officiel seul)
                scale_opts = [
                    "Détail provincial & préfectoral (hors totaux agrégés)",
                    "Totaux régionaux (Casablanca–Settat / Grand Casablanca)",
                    "Benchmark national (Maroc)",
                ]
                has_detail = not parc_df[~parc_df["Zone"].isin(aggregate_parc | national_parc)].empty
                has_reg = not parc_df[parc_df["Zone"].isin(aggregate_parc)].empty
                default_scale_idx = 0 if has_detail else (1 if has_reg else 2)

                parc_scale = st.radio(
                    "Échelle territoriale",
                    options=scale_opts,
                    index=default_scale_idx,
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
                            labels={"Date": "Date", "Immatriculations_Nouvelles": "Immatriculations / mois", "Zone": "Territoire"},
                            title="Évolution mensuelle des nouvelles immatriculations",
                        )
                        render_plotly(apply_plotly_theme(fig, 430), key="p04_imm_line")
                    else:
                        st.info("Pas de série d'immatriculations pour cette échelle sur la période et le statut sélectionnés.")

                with pc2:
                    stock_data = p_view.dropna(subset=["Parc_Automobile_Total"]).sort_values("Date")
                    if not stock_data.empty:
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
                            title="Stock du parc automobile (ruptures visibles sur lacunes)",
                        )
                        fig.update_traces(connectgaps=False)
                        render_plotly(
                            apply_plotly_theme(fig, 430, subtitle="Les périodes non observées (ex. 1970–2012) restent interrompues"),
                            key="p04_stock_line",
                        )
                    elif not imm_data.empty:
                        imm_by_zone = (
                            imm_data.groupby("Zone", as_index=False)["Immatriculations_Nouvelles"]
                            .mean()
                            .sort_values("Immatriculations_Nouvelles", ascending=True)
                        )
                        fig = px.bar(
                            imm_by_zone,
                            x="Immatriculations_Nouvelles",
                            y="Zone",
                            orientation="h",
                            color_discrete_sequence=[COLORS["teal"]],
                            text=imm_by_zone["Immatriculations_Nouvelles"].map(lambda v: f"{v:,.0f}".replace(",", " ")),
                            labels={"Zone": "", "Immatriculations_Nouvelles": "Moyenne mensuelle (véh./mois)"},
                            title="Immatriculations mensuelles moyennes par territoire",
                        )
                        fig.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11), cliponaxis=False)
                        fig.update_xaxes(range=[0, float(imm_by_zone["Immatriculations_Nouvelles"].max()) * 1.24])
                        fig.update_layout(showlegend=False)
                        render_plotly(apply_plotly_theme(fig, 430), key="p04_imm_bar")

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
                    render_plotly(apply_plotly_theme(fig, 350), key="p04_taxi_line")

    # =========================================================================
    # ONGLET 2 : SÉCURITÉ ROUTIÈRE (2007–2020, auto-bascule Grand Casa en officiel)
    # =========================================================================
    with tab_secu:
        if secu_df.empty:
            callout_box(
                "Sécurité routière — couverture disponible : 2007–2020",
                "La période sélectionnée dans la barre latérale ne chevauche pas les bilans disponibles (2007–2013 Grand Casablanca "
                "et 2016–2020 par province). Sélectionnez une plage incluant 2007–2020 pour consulter ces séries.",
                warning=True,
            )
        else:
            regional_secu = {"Casablanca-Settat", "Grand Casablanca", "Casablanca - Médiouna - Nouaceur"}
            has_prov_secu = not secu_df[~secu_df["Zone"].isin(regional_secu)].empty
            has_reg_secu = not secu_df[secu_df["Zone"].isin(regional_secu)].empty
            default_secu_idx = 0 if has_prov_secu else (1 if has_reg_secu else 0)

            sc_ctrl1, sc_ctrl2 = st.columns([1.3, 1.0])
            with sc_ctrl1:
                secu_scale = st.radio(
                    "Périmètre géographique",
                    options=["Provinces & Préfectures détaillées", "Agrégats régionaux (Casablanca–Settat / Grand Casa)"],
                    index=default_secu_idx,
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

            s_view = (
                secu_df[~secu_df["Zone"].isin(regional_secu)]
                if secu_scale.startswith("Provinces")
                else secu_df[secu_df["Zone"].isin(regional_secu)]
            )
            s_view = s_view.dropna(subset=[secu_col]).sort_values("Date")

            if s_view.empty and secu_scale.startswith("Provinces") and has_reg_secu:
                # Auto-bascule transparente (ex. en mode Réelle officielle où seul Grand Casa 2007–2013 est direct)
                s_view = secu_df[secu_df["Zone"].isin(regional_secu)].dropna(subset=[secu_col]).sort_values("Date")
                st.caption("Bascule automatique vers les agrégats régionaux (seules observations disponibles pour le statut de fiabilité sélectionné).")

            if s_view.empty:
                st.info("Aucune donnée pour cet indicateur et ce périmètre sur la période filtrée.")
            else:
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
                        labels={"Date": "Date", secu_col: f"{secu_label} / mois", "Zone": "Territoire"},
                        title=f"Évolution mensuelle : {secu_label}",
                    )
                    fig.update_traces(connectgaps=False)
                    render_plotly(
                        apply_plotly_theme(fig, 430, subtitle="Les ruptures reflètent les années absentes (ex. 2018–2019)"),
                        key="p04_secu_line",
                    )
                with sc2:
                    # Barres horizontales + étiquettes externes en navy (corrige les chiffres pivotés verticalement)
                    zone_tot = s_view.groupby("Zone", as_index=False)[secu_col].mean().sort_values(secu_col, ascending=True)
                    max_z = float(zone_tot[secu_col].max()) if not zone_tot.empty else 10.0
                    fig = px.bar(
                        zone_tot,
                        x=secu_col,
                        y="Zone",
                        orientation="h",
                        color_discrete_sequence=[COLORS["amber"]],
                        text=zone_tot[secu_col].map(lambda v: f"{v:,.1f}".replace(",", " ")),
                        labels={"Zone": "", secu_col: "Moyenne mensuelle"},
                        title=f"Moyenne mensuelle par territoire ({secu_label})",
                    )
                    fig.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11), cliponaxis=False)
                    fig.update_xaxes(range=[0, max_z * 1.24])
                    fig.update_layout(showlegend=False)
                    render_plotly(apply_plotly_theme(fig, 430), key="p04_secu_bar")

    # =========================================================================
    # ONGLET 3 : INFRASTRUCTURE ROUTIÈRE CLASSÉE (2017–2024)
    # =========================================================================
    with tab_routes:
        if routes_df.empty:
            callout_box(
                "Infrastructure routière classée — couverture disponible : 2017–2024",
                "Aucune observation pour les filtres actuels. Le détail provincial est documenté sur l'année 2020 et le suivi régional/national sur 2017–2024.",
                warning=True,
            )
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
                        .sort_values("Reseau_Km_Reel", ascending=True)
                    )
                    fig = px.bar(
                        prov_agg,
                        x="Reseau_Km_Reel",
                        y="Zone",
                        orientation="h",
                        color_discrete_sequence=[COLORS["steel"]],
                        text=prov_agg["Reseau_Km_Reel"].map(lambda v: f"{v:,.0f} km".replace(",", " ")),
                        labels={"Zone": "", "Reseau_Km_Reel": "Kilomètres classés"},
                        title="Réseau routier classé par province (année de référence 2020)",
                    )
                    fig.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11), cliponaxis=False)
                    fig.update_xaxes(range=[0, float(prov_agg["Reseau_Km_Reel"].max()) * 1.25])
                    fig.update_layout(showlegend=False)
                    render_plotly(apply_plotly_theme(fig, 400), key="p04_routes_prov")
                else:
                    st.info("Détail provincial routier disponible sur l'année de référence 2020 (élargissez la plage pour l'afficher).")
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
                    render_plotly(apply_plotly_theme(fig, 400), key="p04_routes_reg")
                else:
                    st.info("Série régionale/nationale routière non disponible sur cette sélection.")

    combined = filtered_df[filtered_df["Segment"].isin({"Parc_Automobile", "Taxi_Casa", "Securite_Routiere", "Reseau_Routier_Terrestre"})]
    reliability_banner(combined)
    source_caption("NARSA / METL / DRET, MTL, Gendarmerie Royale, MEE / HCP, Wilaya")
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)


render_page()
