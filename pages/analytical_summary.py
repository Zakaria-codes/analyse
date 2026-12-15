"""12 — Synthèse analytique et recommandations."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.statistical_insights import generate_automated_statistical_insights, insights_to_dataframe
from ui.chart_theme import (
    compute_transport_comparison,
    render_dataframe,
    safe_pct_change,
    styled_table,
)
from ui.components import (
    callout_box,
    export_csv_button,
    insight_card,
    page_footer,
    reliability_banner,
    section_header,
    source_caption,
)
from ui.data_context import TRANSPORT_SEGMENTS
from ui.layouts import render_standard_page_shell


@st.cache_data(show_spinner=False)
def _cached_stat_insights(df: pd.DataFrame, year_range: tuple[int, int]):
    return generate_automated_statistical_insights(df, reliability_mode="all_observations", year_range=year_range)


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="AIDE À LA DÉCISION",
        title="12 — Synthèse analytique et recommandations",
        objective=(
            "Synthétiser les principaux écarts de performance entre réseaux, les variations historiques "
            "première/dernière année active et les constats statistiques calculés dynamiquement."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    comparison_df = compute_transport_comparison(filtered_df, include_benchmarks=False)

    section_header(
        "Constats clés sur les réseaux de transport",
        "Calculés dynamiquement sur les réseaux régionaux présents dans la sélection active.",
    )
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        vt = comparison_df.dropna(subset=["Temps moyen (min)"]) if not comparison_df.empty else pd.DataFrame()
        if not vt.empty:
            hi = vt.loc[vt["Temps moyen (min)"].idxmax()]
            lo = vt.loc[vt["Temps moyen (min)"].idxmin()]
            insight_card(
                category="Temps de trajet",
                title=f"{lo['Temps moyen (min)']:.1f} à {hi['Temps moyen (min)']:.1f} min",
                body=f"Plus long : {hi['Mode de transport']} ({hi['Temps moyen (min)']:.1f} min) · Plus court : {lo['Mode de transport']} ({lo['Temps moyen (min)']:.1f} min).",
                tone="teal",
            )
        else:
            insight_card("Aucun temps de trajet", "Activez Tramway, Busway, TNR ou A3–A31.", category="Temps de trajet", tone="navy")

    with c2:
        vs = comparison_df.dropna(subset=["Saturation moyenne (%)"]) if not comparison_df.empty else pd.DataFrame()
        if not vs.empty:
            hi = vs.loc[vs["Saturation moyenne (%)"].idxmax()]
            lo = vs.loc[vs["Saturation moyenne (%)"].idxmin()]
            insight_card(
                category="Saturation des réseaux",
                title=f"Max : {hi['Saturation moyenne (%)']:.1f} %",
                body=f"Plus élevée : {hi['Mode de transport']} ({hi['Saturation moyenne (%)']:.1f} %) · Plus modérée : {lo['Mode de transport']} ({lo['Saturation moyenne (%)']:.1f} %).",
                tone="amber",
            )
        else:
            insight_card("Aucune saturation", "Aucun réseau avec taux de saturation actif.", category="Saturation des réseaux", tone="navy")

    with c3:
        vi = comparison_df.dropna(subset=["Indice Base 100 moyen"]) if not comparison_df.empty else pd.DataFrame()
        if not vi.empty:
            hi = vi.loc[vi["Indice Base 100 moyen"].idxmax()]
            lo = vi.loc[vi["Indice Base 100 moyen"].idxmin()]
            insight_card(
                category="Dynamique Base 100",
                title=f"Max : {hi['Indice Base 100 moyen']:.1f} pts",
                body=f"Indice max : {hi['Mode de transport']} ({hi['Indice Base 100 moyen']:.1f}) · Indice min : {lo['Mode de transport']} ({lo['Indice Base 100 moyen']:.1f}).",
                tone="navy",
            )
        else:
            insight_card("Aucun indice Base 100", "Aucun réseau avec indice normalisé actif.", category="Dynamique Base 100", tone="navy")

    callout_box(
        "Précaution d'interprétation",
        "Les écarts entre réseaux reflètent leur vocation (urbaine dense vs corridor interurbain 65–95 km), "
        "leur capacité unitaire et leur date de mise en service. Toute moyenne agrégée doit être lue au regard de la période active.",
        warning=True,
    )

    # Évolution première / dernière année active
    section_header(
        "Évolution entre la première et la dernière année active de chaque réseau",
        "Variations calculées uniquement lorsque au moins deux années positives existent dans la sélection.",
    )
    transport_src = filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS) & (~filtered_df["Est_Benchmark_National"])].copy()
    change_rows = []
    for mode in sorted(transport_src["Mode"].dropna().unique()):
        mdata = transport_src[transport_src["Mode"] == mode]

        def _chg(col: str):
            s = mdata[mdata[col] > 0].groupby("Annee")[col].mean().dropna().sort_index()
            if len(s) >= 2:
                return int(s.index[0]), int(s.index[-1]), safe_pct_change(float(s.iloc[0]), float(s.iloc[-1]))
            return None, None, None

        y0_f, y1_f, cf = _chg("Usagers_ou_Vehicules_Jour_Estime")
        y0_t, y1_t, ct = _chg("Temps_Trajet_Moyen_Min")
        y0_s, y1_s, cs = _chg("Taux_Saturation_Pct")
        fy = next((y for y in (y0_f, y0_t, y0_s) if y is not None), None)
        ly = next((y for y in (y1_f, y1_t, y1_s) if y is not None), None)
        if fy is not None and ly is not None:
            change_rows.append(
                {
                    "Réseau": mode,
                    "Première année active": fy,
                    "Dernière année active": ly,
                    "Variation du flux journalier (%)": cf,
                    "Variation du temps moyen (%)": ct,
                    "Variation de la saturation (%)": cs,
                }
            )
    if change_rows:
        chg_df = pd.DataFrame(change_rows)
        render_dataframe(styled_table(chg_df.round(2)))
        export_csv_button(chg_df.round(2), "variations_historiques_reseaux.csv", "Exporter les variations (CSV)", key="p12_exp_chg")
    else:
        st.info("Sélectionnez au moins deux années actives sur un réseau de transport pour calculer les variations.")

    # Constats statistiques automatisés (issus du moteur Data Science)
    section_header(
        "Conclusions statistiques automatisées (moteur analytique)",
        "Insights générés dynamiquement sur la plage d'années filtrée avec mention systématique des limites de fiabilité.",
    )
    yr_sel = (int(filtered_df["Annee"].min()), int(filtered_df["Annee"].max()))
    insights = _cached_stat_insights(df_full, year_range=yr_sel)
    if insights:
        for ins in insights:
            tone = "error" if ins.severity == "warning" else ("teal" if ins.severity == "highlight" else "navy")
            insight_card(
                category=ins.category,
                title=ins.title,
                body=ins.finding_fr,
                meta=f"Indicateur : {ins.indicator} | Périmètre : {ins.scope} | Période : {ins.period} | {ins.reliability_note}",
                tone=tone,
            )
        export_csv_button(insights_to_dataframe(insights), "synthese_conclusions_statistiques.csv", "Exporter toutes les conclusions (CSV)", key="p12_exp_ins")

    reliability_banner(filtered_df)
    source_caption("Calculs dynamiques sur mobilite_casa_settat_final.csv (18 sources officielles)")
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
