"""01 — Synthèse & Recommandations (Page d'accueil exécutive et aide à la décision)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.geo_loader import compute_geo_assets_fingerprint, load_all_layers
from src.statistical_insights import generate_automated_statistical_insights, insights_to_dataframe
from ui.chart_theme import (
    apply_plotly_theme,
    compute_common_window_saturation,
    compute_transport_comparison,
    render_dataframe,
    render_plotly,
    safe_pct_change,
    styled_table,
)
from ui.components import (
    callout_box,
    export_csv_button,
    insight_card,
    kpi_row,
    methodological_note,
    page_footer,
    recommendation_card,
    reliability_banner,
    section_header,
    source_caption,
)
from ui.data_context import TRANSPORT_SEGMENTS
from ui.layouts import render_standard_page_shell
from ui.theme import COLORS, MODE_COLORS


@st.cache_data(show_spinner=False, max_entries=8)
def _cached_stat_insights(df: pd.DataFrame, year_range: tuple[int, int]):
    return generate_automated_statistical_insights(df, reliability_mode="all_observations", year_range=year_range)


@st.cache_data(show_spinner=False, max_entries=4)
def _cached_gis_counts(geo_fp: str) -> dict[str, int]:
    _ = geo_fp
    layers = load_all_layers()
    return {
        "n_provinces": int(len(layers.get("provinces", []))) if layers.get("provinces") is not None else 0,
        "n_tram_pts": int(len(layers.get("tramway_stations", []))) if layers.get("tramway_stations") is not None else 0,
        "n_busway_pts": int(len(layers.get("busway_stations", []))) if layers.get("busway_stations") is not None else 0,
        "n_rail_pts": int(len(layers.get("railway_stations", []))) if layers.get("railway_stations") is not None else 0,
    }


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="PILOTAGE & DÉCISION",
        title="01 — Synthèse & Recommandations",
        objective=(
            "Vue exécutive de la mobilité à Casablanca–Settat : dynamique des réseaux, tensions capacitaires "
            "comparées sur fenêtre commune, recommandations prioritaires et constats statistiques validés."
        ),
        show_active_filters=True,
        require_non_empty=True,
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    total_obs = len(filtered_df)
    sel_min_y = int(filtered_df["Annee"].min())
    sel_max_y = int(filtered_df["Annee"].max())

    regional_transport_df = filtered_df[
        filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)
        & (~filtered_df["Est_Benchmark_National"])
        & (filtered_df["Segment"] != "TCSP_Casa_Combine")
    ]
    n_transport_reg = int(regional_transport_df["Segment"].nunique())
    n_transport_nat = int(
        filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS) & filtered_df["Est_Benchmark_National"]]["Segment"].nunique()
    )

    # Fiabilité claire : direct + calculé vs bilans réels désagrégés (zéro ambiguïté 55,2 % vs 93,1 %)
    st_raw = filtered_df["Statut_Donnee"].fillna("").astype(str).str.strip()
    direct_n = int(st_raw.isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"]).sum())
    mixed_n = int((st_raw == "Mixte_Reelle_Estimee").sum())
    direct_pct = direct_n / total_obs * 100.0 if total_obs else 0.0
    mixed_pct = mixed_n / total_obs * 100.0 if total_obs else 0.0
    anchored_pct = direct_pct + mixed_pct

    # Tramway Casablanca (année complète la plus récente + variation matched-months)
    tram_df = filtered_df[(filtered_df["Segment"] == "Tramway_Casa") & (filtered_df["Voyageurs_Mois"] > 0)].sort_values("Date")
    tram_val_str, tram_unit, tram_period = "—", "", "Hors filtre"
    tram_delta_str, tram_delta_tone = None, "neu"
    if not tram_df.empty:
        tram_by_yr = tram_df.groupby("Annee").agg(total=("Voyageurs_Mois", "sum"), n_months=("Mois", "nunique")).sort_index()
        last_y = int(tram_by_yr.index[-1])
        last_total = float(tram_by_yr.loc[last_y, "total"])
        last_m = int(tram_by_yr.loc[last_y, "n_months"])
        tram_val_str = f"{last_total / 1e6:.2f} M" if last_total < 1e7 else f"{last_total / 1e6:.1f} M"
        tram_unit = "voy./an" if last_m == 12 else f"voy. ({last_m} mois)"
        tram_period = f"Année {last_y} (12 mois)" if last_m == 12 else f"{last_y} ({last_m}/12 mois)"
        if len(tram_by_yr) >= 2:
            prev_y = int(tram_by_yr.index[-2])
            shared_m = set(tram_df.loc[tram_df["Annee"] == last_y, "Mois"].dropna().astype(int)) & set(
                tram_df.loc[tram_df["Annee"] == prev_y, "Mois"].dropna().astype(int)
            )
            if shared_m:
                v_last = float(tram_df.loc[(tram_df["Annee"] == last_y) & (tram_df["Mois"].isin(shared_m)), "Voyageurs_Mois"].sum())
                v_prev = float(tram_df.loc[(tram_df["Annee"] == prev_y) & (tram_df["Mois"].isin(shared_m)), "Voyageurs_Mois"].sum())
                pct = safe_pct_change(v_prev, v_last)
                if pct is not None:
                    scope_m = "" if len(shared_m) == 12 else f" ({len(shared_m)}m)"
                    tram_delta_str = f"{pct:+.1f} % vs {prev_y}{scope_m}"
                    tram_delta_tone = "pos" if pct > 0 else ("neg" if pct < 0 else "neu")

    # Saturation maximale alignée partout sur la fenêtre d'exposition commune (2024-03 → 2025-12)
    common_sat_df, common_sat_meta = compute_common_window_saturation(filtered_df)
    comp_df = compute_transport_comparison(filtered_df, include_benchmarks=False, exclude_composite=True)
    sub_sat_hist = comp_df.dropna(subset=["Saturation moyenne (%)"]) if not comp_df.empty else pd.DataFrame()

    if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
        top_sat_mode = str(common_sat_df.iloc[0]["Mode de transport"])
        top_sat_val = float(common_sat_df.iloc[0]["Saturation fenêtre commune (%)"])
        top_sat_period = f"{top_sat_mode} · {common_sat_meta['window_start']}→{common_sat_meta['window_end']}"
        top_sat_rel = f"Fenêtre commune ({common_sat_meta['n_common_months']} mois)"
    elif not sub_sat_hist.empty:
        hi_s = sub_sat_hist.loc[sub_sat_hist["Saturation moyenne (%)"].idxmax()]
        top_sat_mode = str(hi_s["Mode de transport"])
        top_sat_val = float(hi_s["Saturation moyenne (%)"])
        top_sat_period = f"{top_sat_mode} · {hi_s['Période active']}"
        top_sat_rel = f"{int(hi_s['Mois actifs'])} mois actifs"
    else:
        top_sat_mode, top_sat_val, top_sat_period, top_sat_rel = "—", None, "Hors filtre", ""

    # ── 1. 4 KPIs métier épurés (zéro compteur technique de lignes CSV) ──────
    kpi_row(
        [
            {
                "label": "Réseaux régionaux actifs",
                "value": str(n_transport_reg),
                "unit": "réseau" if n_transport_reg == 1 else "réseaux",
                "period": f"{sel_min_y}–{sel_max_y}" + (f" · +{n_transport_nat} benchmark(s) nat." if n_transport_nat else ""),
                "reliability": "Hors double comptage TCSP combiné",
                "tone": "teal",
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
            {
                "label": "Saturation max (comparée)",
                "value": f"{top_sat_val:.1f}" if top_sat_val is not None else "—",
                "unit": "%" if top_sat_val is not None else "",
                "period": top_sat_period,
                "reliability": top_sat_rel,
                "tone": "amber" if (top_sat_val is not None and top_sat_val >= 70.0) else "default",
            },
            {
                "label": "Données directes / ancrées",
                "value": f"{direct_pct:.1f} %",
                "unit": f"(ancrage {anchored_pct:.1f} %)",
                "period": f"Directes & calc. : {direct_n:,} · Bilans réels : {mixed_n:,}".replace(",", " "),
                "reliability": f"Total sélection : {total_obs:,} obs.".replace(",", " "),
                "tone": "success" if direct_pct >= 20.0 else "amber",
            },
        ]
    )

    # ── 2. Les 2 graphiques phares (au-dessus de la ligne de flottaison) ─────
    col_main, col_side = st.columns([1.35, 1.0], gap="medium")
    with col_main:
        if "Indice_Frequentation_Base100" not in regional_transport_df.columns:
            st.warning(
                "Colonne optionnelle `Indice_Frequentation_Base100` absente du fichier chargé : "
                "trajectoire normalisée Base 100 désactivée."
            )
        else:
            idx_series = pd.to_numeric(regional_transport_df["Indice_Frequentation_Base100"], errors="coerce")
            idx_df = (
                regional_transport_df[idx_series > 0]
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
                    title="Trajectoire historique des réseaux (Indice Base 100)",
                )
                fig_trend.add_hline(y=100, line_dash="dot", line_color=COLORS["muted"])
                render_plotly(
                    apply_plotly_theme(
                        fig_trend,
                        height=395,
                        subtitle="Réseaux régionaux distincts (hors TCSP combiné et benchmarks nationaux)",
                    ),
                    key="p01_base100",
                )
            else:
                st.info("Activez au moins un réseau régional pour afficher la trajectoire Base 100.")

    with col_side:
        if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
            plot_sat = common_sat_df.sort_values("Saturation fenêtre commune (%)", ascending=True).copy()
            max_sat_val = float(plot_sat["Saturation fenêtre commune (%)"].max())
            fig_sat = px.bar(
                plot_sat,
                x="Saturation fenêtre commune (%)",
                y="Mode de transport",
                orientation="h",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text=plot_sat["Saturation fenêtre commune (%)"].map(lambda v: f"{v:.1f} %"),
                title="Saturation comparée sur fenêtre commune (%)",
                labels={"Saturation fenêtre commune (%)": "Saturation moyenne (%)", "Mode de transport": ""},
            )
            fig_sat.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11.5), cliponaxis=False)
            fig_sat.update_xaxes(range=[0, max(108.0, max_sat_val * 1.18)])
            fig_sat.update_layout(showlegend=False)
            render_plotly(
                apply_plotly_theme(
                    fig_sat,
                    height=395,
                    subtitle=(
                        f"Mois partagés uniquement : {common_sat_meta['window_start']} → {common_sat_meta['window_end']} "
                        f"({common_sat_meta['n_common_months']} mois)"
                    ),
                ),
                key="p01_sat_common",
            )
        elif not sub_sat_hist.empty:
            plot_sat = sub_sat_hist.sort_values("Saturation moyenne (%)", ascending=True).copy()
            max_sat_val = float(plot_sat["Saturation moyenne (%)"].max())
            fig_sat = px.bar(
                plot_sat,
                x="Saturation moyenne (%)",
                y="Mode de transport",
                orientation="h",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text=plot_sat["Saturation moyenne (%)"].map(lambda v: f"{v:.1f} %"),
                title="Saturation moyenne des réseaux actifs (%)",
                labels={"Saturation moyenne (%)": "Saturation moyenne (%)", "Mode de transport": ""},
            )
            fig_sat.update_traces(textposition="outside", textfont=dict(color=COLORS["navy"], size=11.5), cliponaxis=False)
            fig_sat.update_xaxes(range=[0, max(108.0, max_sat_val * 1.18)])
            fig_sat.update_layout(showlegend=False)
            render_plotly(apply_plotly_theme(fig_sat, height=395, subtitle="Moyenne sur mois actifs de la sélection"), key="p01_sat_hist")
        else:
            st.info("Aucun taux de saturation actif sur cette sélection.")

    if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
        with st.expander(
            f"Détail du comparatif de saturation : fenêtre commune ({common_sat_meta['window_start']} → {common_sat_meta['window_end']}) vs historique complet",
            expanded=False,
        ):
            render_dataframe(styled_table(common_sat_df))
            st.caption(
                "Comparer des historiques de durées inégales (ex. 22 mois Busway vs 84 mois Train TNR) inverse le classement. "
                "L'indicateur principal ci-dessus compare strictement les mêmes 22 mois actifs."
            )

    # ── 3. Recommandations prioritaires (cartes structurées lisibles) ────────
    section_header(
        "Recommandations prioritaires fondées sur les données",
        "Chaque recommandation précise l'indicateur mesuré, le périmètre exact, l'action et ses limites méthodologiques.",
    )

    gis_counts = _cached_gis_counts(compute_geo_assets_fingerprint())
    recommendations: list[dict[str, str]] = []

    if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
        hi_c = common_sat_df.iloc[0]
        sat_val = float(hi_c["Saturation fenêtre commune (%)"])
        win_lbl = f"{common_sat_meta['window_start']} → {common_sat_meta['window_end']} ({common_sat_meta['n_common_months']} mois communs)"
        recommendations.append(
            {
                "Priorité": "Élevée" if sat_val >= 80.0 else "Modérée",
                "Axe": "Capacité & Saturation (fenêtre commune)",
                "Constat chiffré": (
                    f"Sur la fenêtre commune ({win_lbl}), {hi_c['Mode de transport']} atteint la saturation la plus élevée "
                    f"({sat_val:.1f} %, contre {hi_c['Saturation historique complète (%)']:.1f} % sur l'ensemble de son historique)."
                ),
                "Indicateur & Période": f"Taux_Saturation_Pct (%) · {win_lbl}",
                "Périmètre": str(hi_c["Mode de transport"]),
                "Action proposée": "Suivre prioritairement la charge aux heures de pointe sur cet axe et harmoniser les définitions de capacité nominale entre opérateurs.",
                "Fiabilité & Limites": (
                    "Classement établi sur mois partagés uniquement ; le seuil de 80 % est une convention de gestion et les capacités "
                    "diffèrent entre TCSP urbain, rail interurbain TNR et autoroute."
                ),
            }
        )
    elif not sub_sat_hist.empty:
        hi = sub_sat_hist.loc[sub_sat_hist["Saturation moyenne (%)"].idxmax()]
        recommendations.append(
            {
                "Priorité": "Élevée" if float(hi["Saturation moyenne (%)"]) >= 80.0 else "Modérée",
                "Axe": "Capacité & Saturation",
                "Constat chiffré": f"{hi['Mode de transport']} affiche la saturation moyenne la plus élevée ({hi['Saturation moyenne (%)']:.1f} %).",
                "Indicateur & Période": f"Taux_Saturation_Pct (%) · {hi['Période active']} ({int(hi['Mois actifs'])} mois actifs)",
                "Périmètre": str(hi["Mode de transport"]),
                "Action proposée": "Suivre prioritairement la charge aux heures de pointe et documenter les fréquences et capacités par ligne.",
                "Fiabilité & Limites": "Moyenne agrégée hors pré-ouverture sur la sélection active.",
            }
        )

    non_direct_pct = 100.0 - direct_pct
    if non_direct_pct > 50.0:
        recommendations.append(
            {
                "Priorité": "Élevée",
                "Axe": "Gouvernance & Données ouvertes",
                "Constat chiffré": (
                    f"{non_direct_pct:.1f} % des {total_obs:,} observations de la sélection proviennent de bilans annuels désagrégés, "
                    "d'interpolations ou d'estimations calibrées."
                ).replace(",", " "),
                "Indicateur & Période": f"Statut_Donnee · {sel_min_y}–{sel_max_y}",
                "Périmètre": f"Sélection active ({total_obs:,} obs.)".replace(",", " "),
                "Action proposée": "Mettre en place une remontée mensuelle directe (billetterie TCSP/ONCF, boucles routières, bilans NARSA) pour réduire le recours aux reconstructions.",
                "Fiabilité & Limites": f"Calcul direct sur la sélection courante ({direct_n:,} obs. directes/calculées ; {mixed_n:,} mixtes ancrées sur bilans).".replace(",", " "),
            }
        )

    if gis_counts["n_provinces"] == 9:
        recommendations.append(
            {
                "Priorité": "Modérée",
                "Axe": "Intelligence territoriale (SIG)",
                "Constat chiffré": (
                    f"{gis_counts['n_tram_pts']} points d'arrêt Tramway, {gis_counts['n_busway_pts']} points/quais Busway "
                    f"et {gis_counts['n_rail_pts']} gares ONCF vérifiés OpenStreetMap couvrent la région (9 provinces)."
                ),
                "Indicateur & Période": "Couches GeoJSON OSM vérifiées (UTM 29N)",
                "Périmètre": "Région Casablanca–Settat (9 provinces/préfectures)",
                "Action proposée": "Compléter le SIG par des comptages par station et un graphe piéton routier afin de dépasser les tampons à vol d'oiseau (400–800 m).",
                "Fiabilité & Limites": "Les points OSM comptabilisent les quais par sens (ex. 78 points OSM Busway vs 42 stations commerciales).",
            }
        )

    for rec in recommendations:
        recommendation_card(
            priority=rec["Priorité"],
            axis=rec["Axe"],
            finding=rec["Constat chiffré"],
            action=rec["Action proposée"],
            scope=rec["Périmètre"],
            indicator_period=rec["Indicateur & Période"],
            limits=rec["Fiabilité & Limites"],
        )

    if recommendations:
        export_csv_button(
            pd.DataFrame(recommendations),
            "recommandations_mobilite_casa_settat.csv",
            "Exporter les recommandations (CSV)",
            key="p01_exp_rec",
        )

    # ── 4. Constats statistiques clés (ex-P10 & ex-P08 Tab 10 unifiés) ───────
    section_header(
        "Constats statistiques clés (moteur analytique)",
        "Synthèse factuelle calculée sur la plage d'années filtrée (corrélation ne vaut jamais causalité).",
    )
    yr_sel = (sel_min_y, sel_max_y)
    used_full_fallback = len(filtered_df) < 24
    insights = _cached_stat_insights(df_full if used_full_fallback else filtered_df, year_range=yr_sel)
    if insights:
        top_insights = insights[:4]
        extra_insights = insights[4:]
        c_ins1, c_ins2 = st.columns(2, gap="medium")
        for idx, ins in enumerate(top_insights):
            tone = "error" if ins.severity == "warning" else ("teal" if ins.severity == "highlight" else "navy")
            target_col = c_ins1 if idx % 2 == 0 else c_ins2
            with target_col:
                insight_card(
                    category=ins.category,
                    title=ins.title,
                    body=ins.finding_fr,
                    meta=f"{ins.indicator} · {ins.period} · {ins.reliability_note}",
                    tone=tone,
                )
        if extra_insights:
            with st.expander(f"Voir les {len(extra_insights)} constats statistiques complémentaires", expanded=False):
                for ins in extra_insights:
                    tone = "error" if ins.severity == "warning" else ("teal" if ins.severity == "highlight" else "navy")
                    insight_card(
                        category=ins.category,
                        title=ins.title,
                        body=ins.finding_fr,
                        meta=f"{ins.indicator} · {ins.scope} · {ins.period} · {ins.reliability_note}",
                        tone=tone,
                    )
        export_csv_button(
            insights_to_dataframe(insights),
            "constats_statistiques_mobilite.csv",
            "Exporter les constats statistiques (CSV)",
            key="p01_exp_ins",
        )

    # ── 5. Jalons vérifiés & Fiabilité ───────────────────────────────────────
    reliability_banner(filtered_df, extra_note="Détails complets dans les pages 02 (SIG), 03 (Réseaux) et 08 (Données)")

    if "Evenement_Reel_Verifie" in filtered_df.columns:
        ev_mask = filtered_df["Evenement_Reel_Verifie"].notna() & (filtered_df["Evenement_Reel_Verifie"].astype(str).str.strip() != "")
        events_df = filtered_df[ev_mask][["Date", "Mode", "Zone", "Evenement_Reel_Verifie", "Source_Reference"]].sort_values("Date")
        if not events_df.empty:
            with st.expander(f"Consulter les {len(events_df)} jalons d'infrastructure et événements vérifiés", expanded=False):
                ev_disp = events_df.copy()
                ev_disp["Mois-Année"] = ev_disp["Date"].dt.strftime("%Y-%m")
                ev_disp = ev_disp[["Mois-Année", "Mode", "Zone", "Evenement_Reel_Verifie", "Source_Reference"]].rename(
                    columns={"Mode": "Segment / Réseau", "Evenement_Reel_Verifie": "Événement vérifié", "Source_Reference": "Source"}
                )
                render_dataframe(styled_table(ev_disp))

    methodological_note(
        "Précautions de lecture de la synthèse",
        (
            "- **Non-additivité des flux** : voyageurs collectifs et véhicules routiers ne sont jamais additionnés.\n"
            "- **Anti-double comptage** : le segment `TCSP Combiné` (Tramway + Busway) et les benchmarks nationaux (ONCF / ADM) sont isolés des indicateurs régionaux.\n"
            "- **Fenêtre commune** : la saturation comparée aligne strictement les réseaux sur leurs mois actifs partagés."
        ),
    )
    source_caption(
        "HCP (RGPH, IPC Base 2017), Casa Transports / RATP Dev, ONCF, ADM, NARSA, MEE/DGR, Wilaya, OpenStreetMap",
        "Aucune recommandation ne suppose un lien causal non démontré.",
    )
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)


render_page()
