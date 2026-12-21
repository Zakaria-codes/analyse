"""10 — Synthèse analytique et recommandations (Aide à la décision)."""

from __future__ import annotations

import hashlib
import pandas as pd
import streamlit as st

from src.forecasting.backtesting import run_full_forecasting_pipeline
from src.forecasting.data_preparation import prepare_forecast_series
from src.geo_loader import GEO_DIR, load_all_layers
from src.statistical_insights import generate_automated_statistical_insights, insights_to_dataframe
from ui.chart_theme import (
    compute_common_window_saturation,
    compute_transport_comparison,
    format_number,
    render_dataframe,
    safe_pct_change,
    styled_table,
)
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
from ui.data_context import TRANSPORT_SEGMENTS
from ui.layouts import render_standard_page_shell


@st.cache_data(show_spinner=False, max_entries=8)
def _cached_stat_insights(df: pd.DataFrame, year_range: tuple[int, int]):
    return generate_automated_statistical_insights(df, reliability_mode="all_observations", year_range=year_range)


def _geo_layers_content_fingerprint() -> str:
    """AUD-046 : empreinte SHA-256 combinée des couches GeoJSON et du mapping pour invalider le cache SIG."""
    h = hashlib.sha256()
    if GEO_DIR.exists():
        for p in sorted(GEO_DIR.glob("*")):
            if p.is_file() and p.suffix.lower() in (".geojson", ".csv", ".json"):
                h.update(p.name.encode("utf-8"))
                h.update(p.read_bytes())
    return h.hexdigest()[:24]


@st.cache_data(show_spinner=False, max_entries=4)
def _cached_gis_headline(geo_fingerprint: str) -> dict[str, int]:
    _ = geo_fingerprint
    layers = load_all_layers()
    return {
        "n_provinces": int(len(layers.get("provinces", []))) if layers.get("provinces") is not None else 0,
        "n_tram_stations": int(len(layers.get("tramway_stations", []))) if layers.get("tramway_stations") is not None else 0,
        "n_busway_stations": int(len(layers.get("busway_stations", []))) if layers.get("busway_stations") is not None else 0,
        "n_rail_stations": int(len(layers.get("railway_stations", []))) if layers.get("railway_stations") is not None else 0,
    }


@st.cache_data(show_spinner=False, max_entries=4)
def _cached_forecast_headlines(df: pd.DataFrame) -> list[dict[str, object]]:
    out = []
    for ind_key, seg, zone, label in [
        ("ipc_transport", "Contexte_Economique_IPC", "Casablanca", "IPC Transport — Casablanca (100 % Officiel)"),
        ("monthly_passengers", "Tramway_Casa", None, "Demande Tramway Casablanca"),
    ]:
        prep = prepare_forecast_series(df, ind_key, segment=seg, zone=zone, frequency="MS")
        if not prep.is_eligible:
            continue
        pipe = run_full_forecasting_pipeline(
            prep,
            horizon=12,
            selected_models=[m for m in ["naive", "seasonal_naive", "moving_average", "exponential_smoothing", "holt_winters", "arima", "sarima"] if m in prep.eligible_models],
        )
        if not pipe.get("success"):
            continue
        b_key = pipe["best_model_key"]
        art = pipe["models"][b_key]
        last_v = float(prep.series_df["value"].iloc[-1])
        end_v = float(art["future_df"]["forecast"].iloc[-1])
        chg = ((end_v - last_v) / abs(last_v) * 100.0) if abs(last_v) > 1e-9 else 0.0
        out.append(
            {
                "label": label,
                "model": art["model_label"],
                "unit": prep.unit,
                "period": prep.reliability.get("period_str", "—"),
                "official_pct": prep.reliability.get("official_pct", 0.0),
                "test_mase": art["test_metrics"]["mase"],
                "test_smape": art["test_metrics"]["smape"],
                "last_val": last_v,
                "end_val": end_v,
                "chg_pct": chg,
            }
        )
    return out


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="AIDE À LA DÉCISION",
        title="10 — Synthèse analytique et recommandations",
        objective=(
            "Consolidation transversale des résultats validés (pilotage stratégique, réseaux, SIG, "
            "statistiques avancées et prévisions) assortie de recommandations fondées exclusivement sur les données."
        ),
    )
    if ctx is None:
        return
    df_full, filtered_df = ctx

    comparison_df = compute_transport_comparison(filtered_df, include_benchmarks=False)
    gis_stats = _cached_gis_headline(_geo_layers_content_fingerprint())
    common_sat_df, common_sat_meta = compute_common_window_saturation(filtered_df)

    # ── 1. Vue synthétique inter-piliers ─────────────────────────────────────
    comp_distinct = (
        comparison_df[comparison_df["Mode de transport"] != "TCSP Combiné (Tramway + Busway)"]
        if not comparison_df.empty
        else comparison_df
    )
    st_raw = filtered_df["Statut_Donnee"].fillna("").astype(str).str.strip()
    n_tot = max(1, len(st_raw))
    n_direct = int((st_raw == "Reelle_Officielle").sum())
    n_calc = int((st_raw == "Calculee_Donnees_Reelles").sum())
    off_pct = float((n_direct + n_calc) / n_tot * 100.0)
    anchored_pct = float(st_raw.isin(["Reelle_Officielle", "Calculee_Donnees_Reelles", "Mixte_Reelle_Estimee"]).mean() * 100.0)
    kpi_row(
        [
            {
                "label": "Réseaux régionaux actifs",
                "value": str(len(comp_distinct)),
                "unit": "réseaux distincts",
                "period": f"{int(filtered_df['Annee'].min())}–{int(filtered_df['Annee'].max())} (hors TCSP comb.)",
                "tone": "teal",
            },
            {
                "label": "Stations SIG cartographiées",
                "value": str(gis_stats["n_tram_stations"] + gis_stats["n_busway_stations"] + gis_stats["n_rail_stations"]),
                "unit": "nœuds OSM",
                "period": f"{gis_stats['n_provinces']} provinces couvertes",
                "tone": "default",
            },
            {
                "label": "Part officielle & calculée",
                "value": f"{off_pct:.1f}",
                "unit": "%",
                "period": f"Directes : {n_direct} (incl. 0 pré-ouv.) · Calc. : {n_calc} · Ancrage : {anchored_pct:.1f} %",
                "tone": "amber" if off_pct < 20.0 else "success",
            },
            {
                "label": "Sources consolidées",
                "value": str(int(filtered_df["Source_Reference"].dropna().nunique())),
                "unit": "/ 18 officielles",
                "period": "Traçabilité complète",
                "tone": "default",
            },
        ]
    )

    # ── 2. Recommandations opérationnelles basées sur règles transparentes ───
    section_header(
        "Recommandations prioritaires fondées sur les données",
        "Chaque recommandation cite l'indicateur, la période, le périmètre, la mesure chiffrée, la fiabilité et ses limites (aucune hypothèse financière ni causale inventée).",
    )

    recommendations: list[dict[str, str]] = []
    comp_clean = comparison_df[comparison_df["Mode de transport"] != "TCSP Combiné (Tramway + Busway)"] if not comparison_df.empty else comparison_df

    # Règle 1 : Tension capacitaire / saturation élevée — AUD-017 : comparer sur fenêtre d'exposition commune
    vs = comp_clean.dropna(subset=["Saturation moyenne (%)"]) if not comp_clean.empty else pd.DataFrame()
    if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
        hi_c = common_sat_df.iloc[0]
        sat_val = float(hi_c["Saturation fenêtre commune (%)"])
        win_lbl = f"{common_sat_meta['window_start']} → {common_sat_meta['window_end']} ({common_sat_meta['n_common_months']} mois communs)"
        recommendations.append(
            {
                "Priorité": "Élevée" if sat_val >= 80.0 else "Modérée",
                "Axe": "Capacité & Saturation (fenêtre commune)",
                "Constat chiffré": (
                    f"Sur la fenêtre commune ({win_lbl}), {hi_c['Mode de transport']} atteint la saturation moyenne "
                    f"la plus élevée ({sat_val:.2f} % vs moyenne historique {hi_c['Saturation historique complète (%)']:.2f} %)."
                ),
                "Indicateur & Période": f"Taux_Saturation_Pct (%) · {win_lbl}",
                "Périmètre": str(hi_c["Mode de transport"]),
                "Action proposée": "Suivre prioritairement la charge aux heures de pointe et documenter les définitions de capacité nominale par réseau.",
                "Fiabilité & Limites": (
                    "Classement établi sur mois partagés uniquement (AUD-017) ; le seuil de 80 % est une convention de gestion "
                    "non issue d'une norme opérateur ; les définitions de capacité diffèrent entre TCSP urbain, rail TNR et autoroute."
                ),
            }
        )
    elif not vs.empty:
        hi = vs.loc[vs["Saturation moyenne (%)"].idxmax()]
        recommendations.append(
            {
                "Priorité": "Élevée" if hi["Saturation moyenne (%)"] >= 80.0 else "Modérée",
                "Axe": "Capacité & Saturation",
                "Constat chiffré": f"{hi['Mode de transport']} affiche la saturation moyenne la plus élevée ({hi['Saturation moyenne (%)']:.1f} %).",
                "Indicateur & Période": f"Taux_Saturation_Pct (%) · {hi['Période active']} ({int(hi['Mois actifs'])} mois actifs)",
                "Périmètre": str(hi["Mode de transport"]),
                "Action proposée": "Suivre prioritairement la charge aux heures de pointe et documenter les fréquences/capacités par ligne.",
                "Fiabilité & Limites": "Moyenne agrégée hors zéros pré-ouverture (seuil 80 % = hypothèse conventionnelle) ; fenêtres d'exposition potentiellement inégales.",
            }
        )

    # Règle 2 : Qualité & gouvernance de la donnée (toujours déclenchée si part non directe > 50 %)
    non_direct_pct = 100.0 - off_pct
    if non_direct_pct > 50.0:
        recommendations.append(
            {
                "Priorité": "Élevée",
                "Axe": "Gouvernance & Données ouvertes",
                "Constat chiffré": f"{non_direct_pct:.1f} % des observations de la sélection proviennent de désagrégations, interpolations ou estimations.",
                "Indicateur & Période": f"Statut_Donnee · {int(filtered_df['Annee'].min())}–{int(filtered_df['Annee'].max())}",
                "Périmètre": "Base consolidée Casablanca–Settat",
                "Action proposée": "Mettre en place un flux mensuel direct (billetterie TCSP/ONCF, boucles de comptage routier, NARSA) pour réduire la dépendance aux reconstructions.",
                "Fiabilité & Limites": "Audit direct exact sur mobilite_casa_settat_final.csv (6 724 obs.).",
            }
        )

    # Règle 3 : Couverture géographique SIG
    if gis_stats["n_provinces"] == 9:
        recommendations.append(
            {
                "Priorité": "Modérée",
                "Axe": "Intelligence territoriale (SIG)",
                "Constat chiffré": f"{gis_stats['n_tram_stations']} stations Tramway, {gis_stats['n_busway_stations']} stations Busway et {gis_stats['n_rail_stations']} gares ferroviaires vérifiées OSM sur 9 provinces.",
                "Indicateur & Période": "Couches GeoJSON OSM vérifiées (état actuel)",
                "Périmètre": "Région Casablanca–Settat (9 provinces/préfectures)",
                "Action proposée": "Compléter le référentiel avec des comptages par station et un graphe piéton routier afin de dépasser les tampons à vol d'oiseau (400–800 m).",
                "Fiabilité & Limites": "Géométries actuelles OpenStreetMap (ne représentent pas l'état historique ligne par ligne).",
            }
        )

    # Règle 4 : Repères prédictifs fixes — AUD-053 : exécution à la demande pour éviter un coût de 30 s à froid
    run_ref_forecasts = st.checkbox(
        "Inclure les 2 repères prédictifs fixes (base complète : IPC Transport Casablanca & Tramway — calcul à la demande, AUD-053)",
        value=False,
        key="p10_load_ref_forecasts",
    )
    if run_ref_forecasts:
        active_segments = set(filtered_df["Segment"].dropna().unique())
        fc_headlines = _cached_forecast_headlines(df_full)
        for fc in fc_headlines:
            mase_txt = f"{fc['test_mase']:.3f}" if fc["test_mase"] is not None else "n/a"
            in_filter = (
                ("Contexte_Economique_IPC" in active_segments if "IPC" in str(fc["label"]) else "Tramway_Casa" in active_segments)
                and len(filtered_df) == len(df_full)
            )
            scope_tag = "Périmètre actif" if in_filter else "Repère fixe (base complète — hors filtre courant)"
            recommendations.append(
                {
                    "Priorité": "Modérée",
                    "Axe": f"Anticipation prédictive ({fc['label']})",
                    "Constat chiffré": f"Modèle « {fc['model']} » : variation projetée {fc['chg_pct']:+.1f} % à 12 mois (Test MASE = {mase_txt}, sMAPE = {format_number(fc['test_smape'], 1)} %).",
                    "Indicateur & Période": f"{fc['unit']} · Historique {fc['period']}",
                    "Périmètre": f"{fc['label']} · {scope_tag}",
                    "Action proposée": "Utiliser la bande d'incertitude heuristique à 95 % comme fourchette indicative et ré-estimer à chaque publication officielle.",
                    "Fiabilité & Limites": f"Part officielle : {fc['official_pct']:.1f} %. Ne prédit pas les chocs exogènes ni les futures ouvertures de lignes.",
                }
            )

    rec_df = pd.DataFrame(recommendations)
    if not rec_df.empty:
        render_dataframe(styled_table(rec_df))
        export_csv_button(rec_df, "recommandations_mobilite_casa_settat.csv", "Exporter les recommandations (CSV)", key="p10_exp_rec")

    if common_sat_meta.get("has_common_window") and not common_sat_df.empty:
        with st.expander(
            f"Comparatif de saturation sur fenêtre d'exposition commune ({common_sat_meta['window_start']} → {common_sat_meta['window_end']}, {common_sat_meta['n_common_months']} mois)",
            expanded=False,
        ):
            render_dataframe(styled_table(common_sat_df))
            st.caption(
                "Note AUD-017 : comparer des moyennes historiques sur des durées différentes (ex. 22 mois pour Busway vs 84 mois pour TNR) "
                "peut inverser le classement. La colonne « Saturation fenêtre commune (%) » compare strictement les mêmes mois actifs."
            )

    # ── 3. Constats descriptifs sur les réseaux ──────────────────────────────
    section_header(
        "Constats clés sur les réseaux de transport",
        "Calculés dynamiquement sur les réseaux régionaux présents dans la sélection active.",
    )
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        vt = comp_clean.dropna(subset=["Temps moyen (min)"]) if not comp_clean.empty else pd.DataFrame()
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
        vi = comp_clean.dropna(subset=["Indice Base 100 moyen"]) if not comp_clean.empty else pd.DataFrame()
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
        "leur capacité unitaire et leur date de mise en service. Aucune recommandation ne suppose un lien causal non démontré.",
        warning=True,
    )

    # ── 4. Évolution première / dernière année active (MI-027 : dates par indicateur) ──
    section_header(
        "Évolution entre la première et la dernière année active de chaque réseau",
        "Variations calculées par indicateur avec leur propre plage d'années actives (sans confondre des dates de début distinctes).",
    )
    transport_src = filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS) & (~filtered_df["Est_Benchmark_National"])].copy()

    def _metric_span_chg(frame: pd.DataFrame, col: str) -> tuple[str, float | None]:
        s = frame[frame[col] > 0].groupby("Annee")[col].mean().dropna().sort_index()
        if len(s) >= 2:
            return f"{int(s.index[0])}–{int(s.index[-1])}", safe_pct_change(float(s.iloc[0]), float(s.iloc[-1]))
        return "—", None

    change_rows = []
    for mode in sorted(transport_src["Mode"].dropna().unique()):
        mdata = transport_src[transport_src["Mode"] == mode]
        span_f, cf = _metric_span_chg(mdata, "Usagers_ou_Vehicules_Jour_Estime")
        span_t, ct = _metric_span_chg(mdata, "Temps_Trajet_Moyen_Min")
        span_s, cs = _metric_span_chg(mdata, "Taux_Saturation_Pct")
        if any(v is not None for v in (cf, ct, cs)):
            change_rows.append(
                {
                    "Réseau": mode,
                    "Période flux": span_f,
                    "Variation du flux journalier (%)": cf,
                    "Période temps": span_t,
                    "Variation du temps moyen (%)": ct,
                    "Période saturation": span_s,
                    "Variation de la saturation (%)": cs,
                }
            )
    if change_rows:
        chg_df = pd.DataFrame(change_rows)
        render_dataframe(styled_table(chg_df.round(2)))
        export_csv_button(chg_df.round(2), "variations_historiques_reseaux.csv", "Exporter les variations (CSV)", key="p10_exp_chg")
    else:
        st.info("Sélectionnez au moins deux années actives sur un réseau de transport pour calculer les variations.")

    # ── 5. Conclusions statistiques automatisées ─────────────────────────────
    section_header(
        "Conclusions statistiques automatisées (moteur analytique)",
        "Insights générés sur la plage d'années filtrée (contexte régional global ; voir le filtre actif pour les sous-ensembles).",
    )
    yr_sel = (int(filtered_df["Annee"].min()), int(filtered_df["Annee"].max()))
    used_full_fallback = len(filtered_df) < 24
    if used_full_fallback:
        st.caption(
            f"Note : la sélection filtrée compte moins de 24 observations ({len(filtered_df)}). "
            "Les conclusions automatisées ci-dessous sont calculées sur la base complète pour préserver la robustesse statistique."
        )
    insights = _cached_stat_insights(df_full if used_full_fallback else filtered_df, year_range=yr_sel)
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
        export_csv_button(insights_to_dataframe(insights), "synthese_conclusions_statistiques.csv", "Exporter les conclusions (CSV)", key="p10_exp_ins")

    reliability_banner(filtered_df)
    source_caption("Calculs dynamiques sur mobilite_casa_settat_final.csv (18 sources officielles) & couches SIG OSM")
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()))


render_page()
