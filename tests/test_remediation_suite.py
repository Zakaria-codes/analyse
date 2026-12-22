"""
Suite complète de non-régression, d'intégration et de cohérence scientifique (Phases 2 à 10).

Couvre :
  - Phase 2 : Qualification cellulaire (9 catégories), 49 zéros pré-ouverture, KPI_Estimes/KPI_Calcules, registre de preuves.
  - Phase 3 : Suppression du repli silencieux Page 01 (0, 1, 11, 12, 23, 24 obs., mono-mois, mono-réseau),
              Busway 2021 = 0 réseau en service, fenêtre commune dynamique (22, 12, 1 mois).
  - Phase 4 : Exports CSV Brut (48 col.) vs Analytique (recalculs MoM/YoY + base + urbanisation + UTF-8 BOM).
  - Phase 5 : Périodes appariées exactes des corrélations (2016, 2017, 2020), 3 coefficients, sensibilité (0, 1, 12+ mois).
  - Phase 6 : Qualification dynamique à 6 statuts par modèle/horizon/fréquence & contre-épreuve multi-périodes 4 fenêtres IPC.
  - Phase 8 : Mode SIG hors ligne (« Fond vectoriel local (hors ligne) ») & garde JS `tileerror`.
  - Phase 9/10 : Chargement paresseux Page 06, `ui/filters.py` complet, `app.py` AppTest, Page 08 mono-année.
"""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.correlation_analysis import build_aligned_indicator_panel, compute_raw_vs_detrended_correlation
from src.derived_layer import build_analytical_export_df, build_raw_export_df
from src.forecasting.backtesting import (
    QUALIFICATION_STATUSES,
    evaluate_model_qualification,
    run_full_forecasting_pipeline,
    run_multi_period_backtest_evaluation,
)
from src.forecasting.data_preparation import prepare_forecast_series
from src.geo_loader import load_all_layers
from src.geo_visualization import BASEMAPS, build_gis_map
from src.provenance import (
    PROVENANCE_LABELS_FR,
    classify_cell_provenance_detailed,
    compute_provenance_breakdown,
    count_operational_networks,
    is_pre_service_structural_zero_mask,
    is_segment_operational_in_frame,
)
from src.statistical_insights import generate_automated_statistical_insights
from src.statistical_reliability import compare_reliability_modes_sensitivity
from ui.chart_theme import (
    compute_common_window_saturation,
    format_compact_number,
    format_number,
    styled_table,
)
from ui.data_context import (
    DATA_FILE,
    load_mobility_dataset,
    load_source_evidence_register,
)
from ui.filters import (
    apply_global_filters,
    get_active_filter_summary,
    get_period_presets,
    has_active_filters,
    init_filter_state,
    reset_global_filters,
)

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def full_df() -> pd.DataFrame:
    return load_mobility_dataset(str(DATA_FILE))


@pytest.fixture(scope="module")
def raw_df() -> pd.DataFrame:
    return pd.read_csv(DATA_FILE, encoding="utf-8-sig", low_memory=False)


# =============================================================================
# PHASE 2 : PROVENANCE CELLULAIRE (9 CATÉGORIES), ZÉROS PRÉ-OUVERTURE & SOURCES
# =============================================================================


def test_phase2_cell_provenance_9_categories_and_kpi_estimes_guard(raw_df: pd.DataFrame) -> None:
    assert len(PROVENANCE_LABELS_FR) == 9

    # 1. RGPH 2024 : 9 lignes x {Population_Totale, Nombre_Menages} = 18 cellules primaires vérifiées
    pop_cats = classify_cell_provenance_detailed(raw_df, "Population_Totale", ("Contexte_Demographique",))
    men_cats = classify_cell_provenance_detailed(raw_df, "Nombre_Menages", ("Contexte_Demographique",))
    assert int((pop_cats == "OFFICIELLE_PRIMAIRE_VERIFIEE").sum()) == 9
    assert int((men_cats == "OFFICIELLE_PRIMAIRE_VERIFIEE").sum()) == 9

    # 2. Tramway 2012-12 Temps_Trajet_Moyen_Min figure dans KPI_Estimes -> MODELISEE (jamais officielle)
    tt_cats = classify_cell_provenance_detailed(raw_df, "Temps_Trajet_Moyen_Min")
    tram_dec12_idx = raw_df[(raw_df["Segment"] == "Tramway_Casa") & (raw_df["Date"] == "2012-12")].index
    assert len(tram_dec12_idx) == 1
    assert tt_cats.loc[tram_dec12_idx[0]] == "MODELISEE"

    # 3. 49 zéros structurels pré-ouverture identifiés exactement (11 Tramway + 38 Busway)
    pre_mask = is_pre_service_structural_zero_mask(raw_df)
    assert int(pre_mask.sum()) == 49
    assert int(pre_mask[raw_df["Segment"] == "Tramway_Casa"].sum()) == 11
    assert int(pre_mask[raw_df["Segment"] == "Busway_Casa"].sum()) == 38

    # 4. Les vrais zéros post-ouverture (ex. décès = 0 à Nouaceur en 2016) NE sont PAS des zéros pré-ouverture
    noua16_mask = (raw_df["Segment"] == "Securite_Routiere") & (raw_df["Zone"].str.contains("Nouaceur", na=False)) & (raw_df["Annee"] == 2016)
    assert not bool(pre_mask[noua16_mask].any())

    # 5. Non applicable vs Indisponible sur colonnes nulles
    voy_cats = classify_cell_provenance_detailed(raw_df, "Voyageurs_Mois")
    ipc_rows = raw_df["Segment"] == "Contexte_Economique_IPC"
    assert (voy_cats[ipc_rows] == "NON_APPLICABLE").all()

    # 6. Breakdown global : 6724 lignes, 49 zéros structurels, 413 directes/calculées actives
    pb = compute_provenance_breakdown(raw_df)
    assert pb["total_rows"] == 6724
    assert pb["structural_zero_n"] == 49
    assert pb["direct_verified_n"] == 9
    assert pb["direct_verified_n"] + pb["direct_declared_n"] + pb["calculated_n"] == 413
    assert pb["active_rows"] == 6724 - 49


def test_phase2_source_evidence_register_complete() -> None:
    ev = load_source_evidence_register()
    assert not ev.empty
    required_cols = {
        "Organisme",
        "Titre_Exact",
        "URL_Officielle",
        "Date_Publication",
        "Date_Consultation",
        "Page_ou_Tableau",
        "Indicateur",
        "Periode",
        "Perimetre_Geographique",
        "Unite",
        "Valeur_Primaire",
        "Transformation",
        "Statut_Verification",
        "Licence_Reutilisation",
    }
    assert required_cols.issubset(set(ev.columns))
    # Vérifier qu'on conserve honnêtement des sources NON VÉRIFIÉES
    assert ev["Statut_Verification"].str.contains("NON VÉRIFIÉE", case=False).any()
    assert ev["Statut_Verification"].str.contains("VÉRIFIÉE", case=False).any()


# =============================================================================
# PHASE 3 : FILTRES STRICTEMENT RESPECTÉS, RÉSEAUX EN SERVICE & FENÊTRE COMMUNE
# =============================================================================


def test_phase3_operational_networks_respect_opening_dates(full_df: pd.DataFrame) -> None:
    # Cas obligatoire : Busway + année 2021 == 0 réseau en service
    bw_2021 = full_df[(full_df["Segment"] == "Busway_Casa") & (full_df["Annee"] == 2021)]
    res_bw21 = count_operational_networks(bw_2021)
    assert res_bw21["n_operational"] == 0
    assert "Busway_Casa" in res_bw21["pre_service_segments"]
    assert not is_segment_operational_in_frame(bw_2021, "Busway_Casa")

    # Busway février 2024 (pré-ouverture) vs mars 2024 (ouverture 1er mars 2024)
    bw_feb24 = full_df[(full_df["Segment"] == "Busway_Casa") & (full_df["Date"] == pd.Timestamp("2024-02-01"))]
    bw_mar24 = full_df[(full_df["Segment"] == "Busway_Casa") & (full_df["Date"] == pd.Timestamp("2024-03-01"))]
    assert count_operational_networks(bw_feb24)["n_operational"] == 0
    assert count_operational_networks(bw_mar24)["n_operational"] == 1

    # Tramway avant déc. 2012 vs déc. 2012
    tr_nov12 = full_df[(full_df["Segment"] == "Tramway_Casa") & (full_df["Date"] == pd.Timestamp("2012-11-01"))]
    tr_dec12 = full_df[(full_df["Segment"] == "Tramway_Casa") & (full_df["Date"] == pd.Timestamp("2012-12-01"))]
    assert count_operational_networks(tr_nov12)["n_operational"] == 0
    assert count_operational_networks(tr_dec12)["n_operational"] == 1


def test_phase3_dynamic_common_window_saturation_22_12_and_1_month(full_df: pd.DataFrame) -> None:
    # 1. Mars 2024 -> Décembre 2025 = 22 mois communs
    df_22, meta_22 = compute_common_window_saturation(full_df)
    assert meta_22["has_common_window"] is True
    assert meta_22["n_common_months"] == 22
    assert meta_22["window_start"] == "2024-03"
    assert meta_22["window_end"] == "2025-12"
    assert not df_22.empty

    # 2. Janvier 2025 -> Décembre 2025 = 12 mois communs
    sub_2025 = full_df[full_df["Annee"] == 2025]
    df_12, meta_12 = compute_common_window_saturation(sub_2025)
    assert meta_12["has_common_window"] is True
    assert meta_12["n_common_months"] == 12
    assert meta_12["window_start"] == "2025-01"
    assert meta_12["window_end"] == "2025-12"

    # 3. Un seul mois sélectionné (juin 2025) = 1 mois commun si disponible
    sub_1m = full_df[(full_df["Annee"] == 2025) & (full_df["Mois"] == 6)]
    df_1, meta_1 = compute_common_window_saturation(sub_1m)
    assert meta_1["has_common_window"] is True
    assert meta_1["n_common_months"] == 1
    assert meta_1["is_short_window"] is True
    assert len(df_1) >= 2


@pytest.mark.parametrize("n_rows", [0, 1, 11, 12, 23, 24])
def test_phase3_page01_strict_scope_sizes_no_silent_fallback(full_df: pd.DataFrame, n_rows: int) -> None:
    tram_2024_2025 = full_df[(full_df["Segment"] == "Tramway_Casa") & (full_df["Annee"].isin([2024, 2025]))].sort_values("Date")
    subset = tram_2024_2025.tail(n_rows).copy()
    yr = (int(subset["Annee"].min()), int(subset["Annee"].max())) if not subset.empty else None
    insights = generate_automated_statistical_insights(subset, year_range=yr) if not subset.empty else []

    # Aucune conclusion ne doit citer un segment absent de la sélection (Busway, TNR, Carburants, Accidents)
    for ins in insights:
        blob = f"{ins.title} {ins.finding_fr} {ins.scope}".lower()
        assert "busway" not in blob
        assert "tnr" not in blob
        assert "carburant" not in blob
        assert "accident" not in blob


def test_phase3_page01_apptest_tramway_2025_and_busway_2021(full_df: pd.DataFrame) -> None:
    # 1. Tramway 2025 (12 observations) : zéro fuite Busway / TNR / Carburants
    tram_2025 = apply_global_filters(full_df, year_range=(2025, 2025), modes=["Tramway de Casablanca"])
    assert len(tram_2025) == 12
    at = AppTest.from_file(str(ROOT / "pages" / "strategic_dashboard.py"), default_timeout=30)
    at.session_state["_mi_full_df"] = full_df
    at.session_state["_mi_filtered_df"] = tram_2025
    at.run()
    assert not at.exception
    rendered_html = " ".join(str(el.value) for el in at.get("html"))
    assert "85.8 M" in rendered_html
    assert "Busway" not in rendered_html
    assert "TNR" not in rendered_html

    # 2. Busway 2021 (12 zéros pré-ouverture) : 0 réseau en service & 0.0 % directes actives
    bw_2021 = apply_global_filters(full_df, year_range=(2021, 2021), modes=["Busway de Casablanca"])
    assert len(bw_2021) == 12
    at2 = AppTest.from_file(str(ROOT / "pages" / "strategic_dashboard.py"), default_timeout=30)
    at2.session_state["_mi_full_df"] = full_df
    at2.session_state["_mi_filtered_df"] = bw_2021
    at2.run()
    assert not at2.exception
    rendered_bw = " ".join(str(el.value) for el in at2.get("html"))
    assert "0.0 %" in rendered_bw
    assert "pré-ouverture" in rendered_bw.lower()

    # 3. Année 2025 multi-réseaux : la légende doit afficher 12 mois (jamais 22 codé en dur)
    df_2025 = apply_global_filters(full_df, year_range=(2025, 2025))
    at3 = AppTest.from_file(str(ROOT / "pages" / "strategic_dashboard.py"), default_timeout=30)
    at3.session_state["_mi_full_df"] = full_df
    at3.session_state["_mi_filtered_df"] = df_2025
    at3.run()
    assert not at3.exception
    captions = " ".join(str(c.value) for c in at3.caption)
    assert "12 mois communs" in captions
    assert "mêmes 22 mois" not in captions


# =============================================================================
# PHASE 4 : EXPORTS CSV BRUT VS ANALYTIQUE (ROUNDTRIP UTF-8 BOM)
# =============================================================================


def test_phase4_raw_and_analytical_csv_exports_roundtrip(full_df: pd.DataFrame) -> None:
    raw_exp = build_raw_export_df(full_df)
    ana_exp = build_analytical_export_df(full_df, include_effective_lineage=True, include_provenance=True)

    # Export brut : strictement 48 colonnes originales
    assert raw_exp.shape == (6724, 48)
    assert "Variation_Mensuelle_Recalculee_Pct" not in raw_exp.columns

    # Export analytique : inclut les variations recalculées, leur base, l'urbanisation source/flag et la provenance
    for col in (
        "Taux_Urbanisation_Pct",
        "Taux_Urbanisation_Pct_Source",
        "Taux_Urbanisation_Derived_Flag",
        "Variation_Mensuelle_Recalculee_Pct",
        "Variation_Annuelle_Recalculee_Pct",
        "Base_Variation_Recalculee",
        "Provenance_Ligne",
    ):
        assert col in ana_exp.columns

    # Roundtrip réel UTF-8 BOM (identique au bouton de téléchargement Streamlit)
    csv_bytes = ana_exp.to_csv(index=False).encode("utf-8-sig")
    assert csv_bytes.startswith(b"\xef\xbb\xbf")
    reloaded = pd.read_csv(io.BytesIO(csv_bytes), encoding="utf-8-sig", low_memory=False)

    # Contrôle obligatoire 1 : Postes Permanents 2020-01 (-20,07 % recalculée vs -65,96 % historique)
    pp = reloaded[(reloaded["Segment"] == "Trafic_Routier_Postes_Permanents") & (reloaded["Date"] == "2020-01")].iloc[0]
    assert float(pp["Variation_Mensuelle_Recalculee_Pct"]) == pytest.approx(-20.07, abs=0.05)
    assert float(pp["Variation_Mensuelle_Pct"]) == pytest.approx(-65.96, abs=0.05)

    # Contrôle obligatoire 2 : Nouaceur 2004-09 (+6,59 % recalculée vs 0,00 % historique)
    no = reloaded[(reloaded["Segment"] == "Contexte_Demographique") & (reloaded["Zone"] == "Province de Nouaceur") & (reloaded["Date"] == "2004-09")].iloc[0]
    assert float(no["Variation_Annuelle_Recalculee_Pct"]) == pytest.approx(6.59, abs=0.05)
    assert float(no["Variation_Annuelle_Pct"]) == pytest.approx(0.0, abs=0.01)

    # Vérifier le décompte exact des divergences > 0,1 point
    m_cmp = reloaded[["Variation_Mensuelle_Pct", "Variation_Mensuelle_Recalculee_Pct"]].dropna()
    y_cmp = reloaded[["Variation_Annuelle_Pct", "Variation_Annuelle_Recalculee_Pct"]].dropna()
    assert int((np.abs(m_cmp["Variation_Mensuelle_Pct"] - m_cmp["Variation_Mensuelle_Recalculee_Pct"]) > 0.1).sum()) == 1761
    assert int((np.abs(y_cmp["Variation_Annuelle_Pct"] - y_cmp["Variation_Annuelle_Recalculee_Pct"]) > 0.1).sum()) == 1553


# =============================================================================
# PHASE 5 : CORRÉLATIONS APPARIÉES & SENSIBILITÉ (0, 1, 12+ MOIS)
# =============================================================================


def test_phase5_paired_correlation_exact_years_and_three_coefficients(full_df: pd.DataFrame) -> None:
    panel, meta = build_aligned_indicator_panel(full_df, ["new_registrations", "accidents"])
    assert meta["common_years"] == [2016, 2017, 2020]
    assert meta["missing_years"] == [2018, 2019]
    assert meta["n_common_months"] == 36
    assert meta["n_common_territories"] == 7
    assert meta["n_paired_obs"] == 252
    assert meta["period_start"] == "2016-01"
    assert meta["period_end"] == "2020-12"
    assert "2016, 2017 et 2020" in meta["paired_period_label"]
    assert "2004" not in meta["paired_period_label"]

    cmp = compute_raw_vs_detrended_correlation(panel, "new_registrations", "accidents", method="spearman")
    assert cmp["raw"]["r"] == pytest.approx(0.868, abs=0.01)
    assert cmp["raw"]["n"] == 252
    assert cmp["detrended"]["r"] == pytest.approx(0.356, abs=0.01)
    assert cmp["detrended"]["n"] == 238
    assert cmp["within_territory"]["r"] == pytest.approx(0.027, abs=0.01)

    # La carte d'insight statistique doit refléter la période appariée et les 3 coefficients
    insights = generate_automated_statistical_insights(full_df)
    corr_ins = [i for i in insights if i.category == "Corrélations & Dépendances"]
    assert corr_ins
    assert "2004" not in corr_ins[0].period


def test_phase5_sensitivity_sufficiency_0_1_and_12_official_months(full_df: pd.DataFrame) -> None:
    # 1. Zéro mois officiel : TNR_Casa_Settat (100 % modélisé)
    _, diag_0 = compare_reliability_modes_sensitivity(full_df, "monthly_passengers", segments=["TNR_Casa_Settat"])
    assert diag_0["n_official"] == 0
    assert diag_0["is_conclusive"] is False
    assert "Comparaison non concluante" in diag_0["verdict_fr"]

    # 2. Un seul mois officiel : Tramway_Casa (déc. 2012 lancement vs 157 mois)
    sens_1, diag_1 = compare_reliability_modes_sensitivity(full_df, "monthly_passengers", segments=["Tramway_Casa"])
    assert diag_1["n_official"] == 1
    assert diag_1["is_conclusive"] is False
    assert diag_1["is_sensitive"] is False
    assert "Comparaison non concluante" in diag_1["verdict_fr"]
    assert "Sensibilité élevée" not in diag_1["verdict_fr"]
    assert "Période couverte" in sens_1.columns

    # 3. ≥ 12 mois officiels comparables : Bus_Casa (72 mois officiels / 216 mois)
    _, diag_72 = compare_reliability_modes_sensitivity(full_df, "monthly_passengers", segments=["Bus_Casa"], year_range=(2006, 2018))
    assert diag_72["n_official"] == 72
    assert diag_72["is_conclusive"] is True


# =============================================================================
# PHASE 6 : QUALIFICATION DYNAMIQUE 6 STATUTS & CONTRE-ÉPREUVE 4 FENÊTRES IPC
# =============================================================================


def test_phase6_dynamic_qualification_and_no_hardcoded_qualifie(full_df: pd.DataFrame) -> None:
    # Vérifier qu'aucun libellé statique du catalogue Page 07 ne code « Qualifié » en dur
    fc_src = (ROOT / "pages" / "forecasting.py").read_text(encoding="utf-8")
    assert "100 % Officiel · Qualifié" not in fc_src

    # IPC Transport à 12 mois vs 24 mois vs annuel 3 ans
    p12 = prepare_forecast_series(full_df, "ipc_transport", "Contexte_Economique_IPC", "Casablanca", frequency="MS")
    pipe12 = run_full_forecasting_pipeline(p12, horizon=12, selected_models=["naive", "seasonal_naive", "moving_average"])
    assert pipe12["qualification"]["operational_status"] in QUALIFICATION_STATUSES
    assert set(pipe12["qualification_by_model"].keys()) == {"naive", "seasonal_naive", "moving_average"}
    # Naïf ne bat jamais Naïf (ratio = 1.0) -> Scénario exploratoire
    assert pipe12["qualification_by_model"]["naive"]["operational_status"] == "Scénario exploratoire"
    assert pipe12["qualification_by_model"]["naive"]["is_operationally_qualified"] is False

    # À 24 mois : jamais qualifié
    pipe24 = run_full_forecasting_pipeline(p12, horizon=24, selected_models=["naive", "moving_average"])
    assert pipe24["qualification"]["operational_status"] == "Scénario exploratoire"
    assert pipe24["qualification"]["is_operationally_qualified"] is False

    # En annuel : Données insuffisantes (n_test = 2 < 3)
    pys = prepare_forecast_series(full_df, "ipc_transport", "Contexte_Economique_IPC", "Casablanca", frequency="YS")
    pipe_ys = run_full_forecasting_pipeline(pys, horizon=3, selected_models=["naive", "moving_average"])
    assert pipe_ys["qualification"]["operational_status"] == "Données insuffisantes"
    assert pipe_ys["qualification"]["is_operationally_qualified"] is False

    # Série reconstruite (Tramway) -> Scénario rétrospectif conditionnel
    p_tr = prepare_forecast_series(full_df, "monthly_passengers", "Tramway_Casa", None, frequency="MS")
    pipe_tr = run_full_forecasting_pipeline(p_tr, horizon=12, selected_models=["naive", "moving_average"])
    assert pipe_tr["qualification"]["operational_status"] == "Scénario rétrospectif conditionnel"

    # Qualification avec multi_period_agg_ratio = 1.252 -> rétrogradée en Scénario exploratoire
    q_mp = evaluate_model_qualification(
        p12,
        "moving_average",
        pipe12["models"]["moving_average"],
        pipe12["comparison_df"],
        horizon=12,
        n_test=12,
        reconstructed_pct=0.0,
        multi_period_agg_ratio=1.252,
        multi_period_windows=4,
    )
    assert q_mp["operational_status"] == "Scénario exploratoire"
    assert q_mp["is_operationally_qualified"] is False


def test_phase6_ipc_4_window_multi_period_reproducible(full_df: pd.DataFrame) -> None:
    mp = run_multi_period_backtest_evaluation(
        full_df,
        indicator_key="ipc_transport",
        segment="Contexte_Economique_IPC",
        zone="Casablanca",
        selected_models=["naive", "seasonal_naive", "moving_average", "exponential_smoothing", "holt_winters", "sarima"],
        cutoffs=["2023-08-01", "2024-08-01", "2025-08-01", "2026-08-01"],
        horizon=12,
        frequency="MS",
    )
    assert mp["n_windows"] == 4
    ratios = mp["windows_df"]["Ratio MAE vs Naïf"].tolist()
    assert ratios[0] == pytest.approx(1.402, abs=0.02)
    assert ratios[1] == pytest.approx(2.292, abs=0.02)
    assert ratios[2] == pytest.approx(1.000, abs=0.02)
    assert ratios[3] == pytest.approx(0.994, abs=0.02)
    assert mp["aggregate_ratio_naive"] == pytest.approx(1.252, abs=0.02)


# =============================================================================
# PHASE 8 & 9 : SIG HORS LIGNE, FORMATAGE SANS INF/NAN, FILTRES, APP.PY, PAGE 06/08
# =============================================================================


def test_phase8_gis_offline_basemap_and_guard() -> None:
    assert "Fond vectoriel local (hors ligne)" in BASEMAPS
    assert BASEMAPS["Fond vectoriel local (hors ligne)"]["tiles"] is None
    layers = load_all_layers()
    fmap = build_gis_map(
        layers=layers,
        viz_mode="Carte des infrastructures",
        active_layers={"region": True, "provinces": True, "tramway_routes": True},
        basemap_name="Fond vectoriel local (hors ligne)",
    )
    html_out = fmap.get_root().render()
    assert "mi-offline-tile-banner" in html_out
    assert "tileerror" in html_out

    # Carte vectorielle 100 % locale (Plotly embarqué, zéro requête externe)
    from src.geo_visualization import build_offline_vector_plotly_map

    fig_off = build_offline_vector_plotly_map(
        layers=layers,
        active_layers={"provinces": True, "tramway": True, "busway": True, "railway": True, "highways": True},
    )
    assert len(fig_off.data) >= 5


def test_phase9_formatting_never_exposes_inf_or_nan() -> None:
    assert format_number(float("inf")) == "—"
    assert format_number(float("-inf")) == "—"
    assert format_number(float("nan")) == "—"
    assert format_compact_number(float("inf")) == "—"
    assert format_compact_number(float("nan")) == "—"
    st_tbl = styled_table(pd.DataFrame({"a": [1.0, float("inf"), None], "b": ["ok", "None", "NaN"]}))
    rendered = st_tbl.to_html() if hasattr(st_tbl, "to_html") else str(st_tbl)
    assert "inf" not in rendered.lower()


def test_phase10_filters_full_lifecycle_and_edge_cases(full_df: pd.DataFrame) -> None:
    import streamlit as st

    st.session_state.clear()
    init_filter_state(full_df)
    assert not has_active_filters(full_df)
    assert len(get_period_presets(2025, 2025)) == 1

    # Filtres combinés : années, mois, familles, modes, zones, statuts, exclude_national
    f_combo = apply_global_filters(
        full_df,
        year_range=(2024, 2025),
        families=["Mobilité & Réseaux Régionaux"],
        modes=["Tramway de Casablanca", "Busway de Casablanca"],
        zones=["Casablanca"],
        months=[3, 4, 5],
        exclude_national=True,
    )
    assert not f_combo.empty
    assert set(f_combo["Mois"].unique()).issubset({3, 4, 5})
    assert not bool(f_combo["Est_Benchmark_National"].any())

    # Résumé des filtres actifs & réinitialisation
    st.session_state["_gf_year_range"] = (2024, 2025)
    st.session_state["_gf_modes"] = ["Tramway de Casablanca", "Busway de Casablanca", "Train TNR Casa–Settat"]
    st.session_state["_gf_zones"] = ["Casablanca"]
    st.session_state["_gf_months"] = [1, 2]
    st.session_state["_gf_exclude_national"] = True
    assert has_active_filters(full_df) is True
    summary = get_active_filter_summary(full_df)
    assert any("2024–2025" in s for s in summary)
    assert any("Hors benchmarks nationaux" in s for s in summary)

    reset_global_filters(full_df)
    assert has_active_filters(full_df) is False
    assert apply_global_filters(pd.DataFrame()).empty


def test_phase10_entrypoint_app_py_and_page06_lazy_modules_and_page08_single_year(full_df: pd.DataFrame) -> None:
    # 1. Point d'entrée réel app.py via AppTest
    at_app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45)
    at_app.run()
    assert not at_app.exception

    # 2. Page 06 chargement paresseux : bascule sur les 4 modules sans exception
    at_p6 = AppTest.from_file(str(ROOT / "pages" / "statistical_intelligence.py"), default_timeout=45)
    at_p6.session_state["_mi_full_df"] = full_df
    at_p6.session_state["_mi_filtered_df"] = full_df
    at_p6.run()
    assert not at_p6.exception
    # Basculer vers les modules 2, 3 et 4
    for mod_label in [
        "2. Tendances, Ruptures & Saisonnalité",
        "3. Corrélations (Brut vs Δ1)",
        "4. Tests d'hypothèses & Régression",
    ]:
        at_p6.radio(key="stat_active_module").set_value(mod_label).run()
        assert not at_p6.exception, f"Exception sur Page 06 module {mod_label}: {at_p6.exception}"

    # 3. Nouvelle Page 08 (data_explorer.py) sur jeu mono-année (2025) et 1 seule ligne
    df_2025 = full_df[full_df["Annee"] == 2025].head(12).copy()
    at_p8 = AppTest.from_file(str(ROOT / "pages" / "data_explorer.py"), default_timeout=30)
    at_p8.session_state["_mi_full_df"] = df_2025
    at_p8.session_state["_mi_filtered_df"] = df_2025
    at_p8.run()
    assert not at_p8.exception

    at_p8_1 = AppTest.from_file(str(ROOT / "pages" / "data_explorer.py"), default_timeout=30)
    at_p8_1.session_state["_mi_full_df"] = df_2025.head(1).copy()
    at_p8_1.session_state["_mi_filtered_df"] = df_2025.head(1).copy()
    at_p8_1.run()
    assert not at_p8_1.exception
