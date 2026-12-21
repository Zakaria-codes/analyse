"""01 — Tableau de bord stratégique (Page d'accueil exécutive)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ui.chart_theme import (
    apply_plotly_theme,
    compute_transport_comparison,
    render_dataframe,
    render_plotly,
    safe_pct_change,
    styled_table,
)
from ui.components import (
    insight_card,
    kpi_row,
    methodological_note,
    page_footer,
    reliability_banner,
    section_header,
    source_caption,
)
from ui.data_context import TRANSPORT_SEGMENTS
from ui.layouts import render_standard_page_shell
from ui.theme import COLORS, MODE_COLORS


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="PILOTAGE STRATÉGIQUE",
        title="01 — Tableau de bord stratégique",
        objective=(
            "Vue exécutive des réseaux de mobilité urbaine et régionale, de l'équilibre multimodal, "
            "des dynamiques territoriales et de la fiabilité des données à Casablanca–Settat."
        ),
        show_active_filters=True,
        require_non_empty=True,
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    # ── 1. KPIs exécutifs (5 cartes uniformes, contextualisées — MI-009, MI-015) ──
    total_obs = len(filtered_df)
    n_segments = int(filtered_df["Segment"].nunique())
    regional_transport_df = filtered_df[
        filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)
        & (~filtered_df["Est_Benchmark_National"])
        & (filtered_df["Segment"] != "TCSP_Casa_Combine")
    ]
    n_transport_reg = int(regional_transport_df["Segment"].nunique())
    n_transport_all = int(filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)]["Segment"].nunique())
    n_zones = int(filtered_df["Zone"].nunique())
    has_national = bool(filtered_df["Est_Benchmark_National"].any())
    sel_min_y = int(filtered_df["Annee"].min())
    sel_max_y = int(filtered_df["Annee"].max())
    n_years = int(filtered_df["Annee"].nunique())

    st_raw = filtered_df["Statut_Donnee"].fillna("").astype(str).str.strip()
    labelled_direct_n = int((st_raw == "Reelle_Officielle").sum())
    derived_real_n = int((st_raw == "Calculee_Donnees_Reelles").sum())
    mixed_n = int((st_raw == "Mixte_Reelle_Estimee").sum())
    pre_service_zeros_n = int(
        (
            (st_raw == "Reelle_Officielle")
            & (filtered_df["Segment"].isin({"Tramway_Casa", "Busway_Casa", "TCSP_Casa_Combine"}))
            & (pd.to_numeric(filtered_df["Voyageurs_Mois"], errors="coerce").fillna(-1) == 0)
        ).sum()
    )
    direct_labelled_pct = labelled_direct_n / total_obs * 100.0 if total_obs else 0.0
    derived_pct = derived_real_n / total_obs * 100.0 if total_obs else 0.0
    anchored_pct = (labelled_direct_n + derived_real_n + mixed_n) / total_obs * 100.0 if total_obs else 0.0

    # MI-015 : contrôler l'exposition mensuelle avant d'afficher "voy./an" ou une variation annuelle
    tram_df = filtered_df[(filtered_df["Segment"] == "Tramway_Casa") & (filtered_df["Voyageurs_Mois"] > 0)].sort_values("Date")
    tram_delta_str = None
    tram_delta_tone = "neu"
    tram_val_str = "—"
    tram_unit = ""
    tram_period = "Hors filtre"
    if not tram_df.empty:
        tram_by_yr = tram_df.groupby("Annee").agg(
            total=("Voyageurs_Mois", "sum"),
            n_months=("Mois", "nunique"),
        ).sort_index()
        last_y = int(tram_by_yr.index[-1])
        last_total = float(tram_by_yr.loc[last_y, "total"])
        last_m = int(tram_by_yr.loc[last_y, "n_months"])
        tram_val_str = f"{last_total / 1e6:.2f} M" if last_total < 1e7 else f"{last_total / 1e6:.1f} M"
        tram_unit = "voy./an" if last_m == 12 else f"voy. ({last_m} mois)"
        tram_period = f"Année {last_y} (12 mois)" if last_m == 12 else f"{last_y} (partiel : {last_m}/12 mois)"
        if len(tram_by_yr) >= 2:
            prev_y = int(tram_by_yr.index[-2])
            # Comparer uniquement sur mois identiques (matched periods)
            m_last = set(tram_df.loc[tram_df["Annee"] == last_y, "Mois"].dropna().astype(int))
            m_prev = set(tram_df.loc[tram_df["Annee"] == prev_y, "Mois"].dropna().astype(int))
            shared_m = m_last & m_prev
            if shared_m:
                v_last = float(tram_df.loc[(tram_df["Annee"] == last_y) & (tram_df["Mois"].isin(shared_m)), "Voyageurs_Mois"].sum())
                v_prev = float(tram_df.loc[(tram_df["Annee"] == prev_y) & (tram_df["Mois"].isin(shared_m)), "Voyageurs_Mois"].sum())
                pct = safe_pct_change(v_prev, v_last)
                if pct is not None:
                    scope_m = "" if len(shared_m) == 12 else f" ({len(shared_m)}m)"
                    tram_delta_str = f"{pct:+.1f} % vs {prev_y}{scope_m}"
                    tram_delta_tone = "pos" if pct > 0 else ("neg" if pct < 0 else "neu")

    scope_geo_caption = "Région + benchmarks nationaux" if has_national else "Périmètre régional Casa–Settat"
    kpi_row(
        [
            {
                "label": "Observations actives",
                "value": f"{total_obs:,}".replace(",", " "),
                "unit": "lignes",
                "period": f"{sel_min_y}–{sel_max_y} ({n_years} ans)",
                "reliability": f"{n_segments} segments",
                "tone": "teal",
            },
            {
                "label": "Réseaux régionaux distincts",
                "value": str(n_transport_reg),
                "unit": f"({n_transport_all} total)",
                "period": "Hors TCSP combiné & national",
                "reliability": f"{n_segments} segments actifs",
                "tone": "default",
            },
            {
                "label": "Libellés de zones actifs",
                "value": str(n_zones),
                "unit": "libellés",
                "period": scope_geo_caption,
                "reliability": "9 provinces canoniques (SIG)",
                "tone": "default",
            },
            {
                "label": "Ancrage bilans & réel",
                "value": f"{anchored_pct:.1f}",
                "unit": "%",
                "period": f"Étiqueté direct : {direct_labelled_pct:.2f} % ({labelled_direct_n}) · Dérivé : {derived_pct:.2f} % ({derived_real_n})",
                "reliability": f"Mixte : {mixed_n:,} · Zéros pré-service : {pre_service_zeros_n}".replace(",", " "),
                "tone": "success" if anchored_pct >= 50.0 else "amber",
            },
            {
                "label": "Tramway Casablanca",
                "value": tram_val_str,
                "unit": tram_unit,
                "delta": tram_delta_str,
                "delta_tone": tram_delta_tone,
                "period": tram_period,
                "reliability": "Casa Transports / RATP Dev",
                "tone": "teal",
            },
        ]
    )

    # ── 2. Tendance historique principale & Comparaison modale (AU-DESSUS DE LA LIGNE) ──
    transport_reg = filtered_df[
        filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)
        & (~filtered_df["Est_Benchmark_National"])
        & (filtered_df["Segment"] != "TCSP_Casa_Combine")
    ].copy()

    col_main, col_side = st.columns([1.45, 1.0], gap="medium")
    with col_main:
        if "Indice_Frequentation_Base100" not in transport_reg.columns:
            st.warning(
                "Colonne optionnelle `Indice_Frequentation_Base100` absente du fichier chargé : "
                "trajectoire normalisée Base 100 désactivée (AUD-049)."
            )
        else:
            idx_series = pd.to_numeric(transport_reg["Indice_Frequentation_Base100"], errors="coerce")
            idx_df = (
                transport_reg[idx_series > 0]
                .groupby(["Annee", "Mode"], as_index=False)["Indice_Frequentation_Base100"]
                .mean()
            )
            if not idx_df.empty:
                fig_trend = px.line(
                    idx_df,
                    x="Annee",
                    y="Indice_Frequentation_Base100",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={"Annee": "Année", "Indice_Frequentation_Base100": "Indice moyen (Base 100)", "Mode": "Réseau"},
                    title="Trajectoire historique normalisée des réseaux (Indice Base 100)",
                )
                fig_trend.add_hline(y=100, line_dash="dot", line_color=COLORS["muted"])
                render_plotly(
                    apply_plotly_theme(
                        fig_trend,
                        height=390,
                        subtitle="Hors TCSP combiné et benchmarks nationaux · unités normalisées",
                    )
                )
            else:
                st.info("Activez au moins un réseau régional pour afficher la trajectoire historique Base 100.")

    with col_side:
        comp_df = compute_transport_comparison(filtered_df, include_benchmarks=False)
        comp_df_clean = comp_df[comp_df["Mode de transport"] != "TCSP Combiné (Tramway + Busway)"] if not comp_df.empty else comp_df
        sub_sat = comp_df_clean.dropna(subset=["Saturation moyenne (%)"]) if not comp_df_clean.empty else pd.DataFrame()
        if not sub_sat.empty:
            sub_sat_sorted = sub_sat.sort_values("Saturation moyenne (%)", ascending=True)
            fig_mod = px.bar(
                sub_sat_sorted,
                x="Saturation moyenne (%)",
                y="Mode de transport",
                orientation="h",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text_auto=".1f",
                title="Saturation moyenne des réseaux actifs (%)",
            )
            # AUD-056 : placer les étiquettes hors barre en bleu marine foncé (#132F3E sur fond blanc > 13:1)
            # pour éviter le contraste insuffisant blanc sur ocre #C97A1D (3,34:1)
            max_sat_val = float(sub_sat_sorted["Saturation moyenne (%)"].max()) if not sub_sat_sorted.empty else 100.0
            fig_mod.update_traces(
                textposition="outside",
                textfont=dict(color=COLORS["navy"], size=11.5),
                cliponaxis=False,
            )
            fig_mod.update_xaxes(range=[0, max(105.0, max_sat_val * 1.18)])
            fig_mod.update_layout(showlegend=False)
            render_plotly(
                apply_plotly_theme(
                    fig_mod,
                    height=390,
                    subtitle="Moyenne historique hors pré-ouverture · voir page 10 pour fenêtres communes (AUD-017)",
                )
            )
        elif not comp_df_clean.empty and comp_df_clean["Voyageurs / mois moyen"].notna().any():
            sub_voy = comp_df_clean.dropna(subset=["Voyageurs / mois moyen"]).sort_values("Voyageurs / mois moyen", ascending=True)
            fig_mod = px.bar(
                sub_voy,
                x="Voyageurs / mois moyen",
                y="Mode de transport",
                orientation="h",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text_auto=".2s",
                title="Fréquentation mensuelle moyenne par réseau",
            )
            fig_mod.update_layout(showlegend=False)
            render_plotly(apply_plotly_theme(fig_mod, height=390))
        else:
            st.info("Aucun indicateur comparatif disponible sur ce périmètre.")

    # ── 3. Synthèse territoriale & Constats clés ─────────────────────────────
    section_header(
        "Synthèse territoriale et constats clés",
        "Aperçu des volumes par grand domaine et des écarts de performance observés sur la sélection.",
    )

    c_terr, c_ins = st.columns([1.2, 1.0], gap="medium")
    with c_terr:
        # Répartition des observations par famille analytique (bar chart horizontal propre)
        fam_counts = (
            filtered_df.groupby("Famille", as_index=False)
            .agg(Observations=("Segment", "count"), Segments=("Segment", "nunique"), Zones=("Zone", "nunique"))
            .sort_values("Observations", ascending=True)
        )
        fig_fam = px.bar(
            fam_counts,
            x="Observations",
            y="Famille",
            orientation="h",
            text="Observations",
            color_discrete_sequence=[COLORS["teal"]],
            title="Couverture de la base par grand domaine analytique",
        )
        fig_fam.update_layout(showlegend=False)
        render_plotly(apply_plotly_theme(fig_fam, height=310))

    with c_ins:
        valid_sat = comp_df_clean.dropna(subset=["Saturation moyenne (%)"]) if not comp_df_clean.empty else pd.DataFrame()
        if not valid_sat.empty:
            hi_s = valid_sat.loc[valid_sat["Saturation moyenne (%)"].idxmax()]
            lo_s = valid_sat.loc[valid_sat["Saturation moyenne (%)"].idxmin()]
            insight_card(
                category="Tension capacitaire",
                title=f"Saturation la plus élevée : {hi_s['Mode de transport']}",
                body=(
                    f"Saturation moyenne de {hi_s['Saturation moyenne (%)']:.1f} % ({hi_s['Période active']}, "
                    f"{int(hi_s['Mois actifs'])} mois actifs), "
                    f"contre {lo_s['Saturation moyenne (%)']:.1f} % sur {lo_s['Mode de transport']}."
                ),
                tone="amber",
            )
        valid_time = comp_df_clean.dropna(subset=["Temps moyen (min)"]) if not comp_df_clean.empty else pd.DataFrame()
        if not valid_time.empty:
            hi_t = valid_time.loc[valid_time["Temps moyen (min)"].idxmax()]
            lo_t = valid_time.loc[valid_time["Temps moyen (min)"].idxmin()]
            insight_card(
                category="Temps de parcours",
                title=f"Écart urbain vs corridor : {lo_t['Temps moyen (min)']:.1f} à {hi_t['Temps moyen (min)']:.1f} min",
                body=(
                    f"Temps moyen le plus court sur {lo_t['Mode de transport']} ({lo_t['Temps moyen (min)']:.1f} min) "
                    f"et le plus long sur {hi_t['Mode de transport']} ({hi_t['Temps moyen (min)']:.1f} min)."
                ),
                tone="teal",
            )

        # Jalons vérifiés
        if "Evenement_Reel_Verifie" in filtered_df.columns:
            ev_mask = filtered_df["Evenement_Reel_Verifie"].notna() & (filtered_df["Evenement_Reel_Verifie"].astype(str).str.strip() != "")
            ev_count = int(ev_mask.sum())
            insight_card(
                category="Jalons d'infrastructure vérifiés",
                title=f"{ev_count} événement(s) historique(s) documenté(s)",
                body="Mises en service T1–T4, Busway BW1–BW2, choc COVID-19 et ruptures d'exploitation tracés dans la base.",
                tone="navy",
            )

    # ── 4. Fiabilité, jalons détaillés et précautions ────────────────────────
    section_header("Traçabilité et fiabilité de la sélection")
    reliability_banner(filtered_df, extra_note="Utilisez les pages 02 (SIG) et 08 (Statistiques) pour les analyses approfondies")

    if "Evenement_Reel_Verifie" in filtered_df.columns:
        ev_mask = filtered_df["Evenement_Reel_Verifie"].notna() & (filtered_df["Evenement_Reel_Verifie"].astype(str).str.strip() != "")
        events_df = filtered_df[ev_mask][["Date", "Mode", "Zone", "Evenement_Reel_Verifie", "Source_Reference"]].sort_values("Date")
        if not events_df.empty:
            with st.expander(f"Consulter les {len(events_df)} jalons historiques vérifiés dans la période", expanded=False):
                ev_disp = events_df.copy()
                ev_disp["Mois-Année"] = ev_disp["Date"].dt.strftime("%Y-%m")
                ev_disp = ev_disp[["Mois-Année", "Mode", "Zone", "Evenement_Reel_Verifie", "Source_Reference"]].rename(
                    columns={"Mode": "Segment / Réseau", "Evenement_Reel_Verifie": "Événement vérifié", "Source_Reference": "Source"}
                )
                render_dataframe(styled_table(ev_disp))

    methodological_note(
        "Précautions méthodologiques de lecture du tableau de bord",
        (
            "- **Non-additivité des flux** : les voyageurs collectifs et les véhicules routiers ne sont jamais additionnés en un total unique.\n"
            "- **Anti-double comptage** : le segment `TCSP Combiné` (Tramway + Busway) et les benchmarks nationaux (ONCF / ADM) sont exclus des graphiques comparatifs régionaux.\n"
            "- **Transparence des sources** : chaque observation porte son statut (`Réelle officielle`, `Calculée`, `Mixte`, `Interpolée`, `Estimée`)."
        ),
    )
    source_caption(
        "HCP (RGPH, IPC Base 2017), Casa Transports / RATP Dev, ONCF, ADM, NARSA, MEE/DGR, Wilaya",
        "Les moyennes dépendent des années actives disponibles pour chaque segment.",
    )
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
