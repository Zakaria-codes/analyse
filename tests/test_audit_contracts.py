"""
Contrats de validation indépendants issus de l'audit (AUD-001 à AUD-066).
Intègre les 15 contrôles indépendants initiaux (sans chemin absolu) ainsi que
les tests de non-régression ciblés pour les 5 P0 et les corrections P1/P2/P3.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.correlation_analysis import (
    build_aligned_indicator_panel as panel,
    compute_pairwise_correlation,
    compute_raw_vs_detrended_correlation,
)
from src.derived_layer import apply_derived_analytical_layer
from src.descriptive_statistics import (
    compute_descriptive_summary as summary,
    compute_indicator_descriptive_profile,
)
from src.forecasting.backtesting import (
    run_full_forecasting_pipeline,
    run_rolling_origin_backtest,
)
from src.forecasting.data_preparation import prepare_forecast_series
from src.forecasting.models import fit_and_forecast
from src.forecasting.uncertainty import compute_forecast_reliability_sensitivity
from src.geo_loader import compute_geo_assets_fingerprint, load_all_layers, load_territory_mapping
from src.geo_processing import (
    compute_corridor_and_network_metrics,
    compute_province_indicator_table,
    compute_spatial_analytics,
    filter_infrastructure_by_year,
)
from src.indicator_registry import extract_clean_indicator_frame as extract
from src.multivariate_analysis import build_provincial_multivariate_table, run_pca_analysis
from src.reconstruction.provenance import (
    CONSOLIDATED_CSV_SHA256_LF,
    verify_original_dataset_immutability,
)
from src.reconstruction.reconciliation import (
    audit_vehicle_registration_reconciliation,
    verify_physical_constraints,
)
from src.regression_analysis import run_explanatory_regression
from src.section_09_territorial import _dataframe_population_fingerprint
from src.statistical_reliability import moving_block_bootstrap_ci
from src.time_series_analysis import (
    compute_stationarity_tests,
    compute_time_series_metrics,
    prepare_regular_time_series as ts,
)
from ui.chart_theme import compute_common_window_saturation, compute_transport_comparison
from ui.data_context import (
    DERIVED_DATASET_FILE,
    load_mobility_dataset,
    load_source_register,
    validate_mobility_dataframe,
)

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def d() -> pd.DataFrame:
    return load_mobility_dataset()


@pytest.fixture(scope="module")
def raw_csv() -> pd.DataFrame:
    return pd.read_csv(ROOT / "mobilite_casa_settat_final.csv", low_memory=False)


# =============================================================================
# 15 CONTRÔLES INDÉPENDANTS INITIAUX (evidence/checks/test_contracts.py)
# =============================================================================


@pytest.mark.parametrize(
    "ind,want",
    [("accidents", 2486), ("new_registrations", 6335), ("population", 7302928)],
)
def test_grain(d: pd.DataFrame, ind: str, want: int) -> None:
    a = extract(d, ind, year_range=(2020, 2020), months=[1])
    assert ts(a, ind, "MS")["series_df"].value.iloc[0] == want


def test_no_preopening(d: pd.DataFrame) -> None:
    b = d[(d.Segment == "Busway_Casa") & (d.Annee == 2022)]
    t = compute_transport_comparison(b)
    assert t.empty or t["Mois actifs"].iloc[0] == 0


def test_annual_rate(d: pd.DataFrame) -> None:
    b = d[(d.Segment == "Tramway_Casa") & (d.Annee == 2025)]
    expected = np.average(b.Usagers_ou_Vehicules_Jour_Estime, weights=b.Date.dt.days_in_month)
    assert compute_transport_comparison(b)["Flux jour moyen"].iloc[0] == pytest.approx(expected)


def test_urban(d: pd.DataFrame) -> None:
    q = d.dropna(subset=["Population_Urbaine", "Population_Totale", "Taux_Urbanisation_Pct"])
    delta = abs(100 * q.Population_Urbaine / q.Population_Totale - q.Taux_Urbanisation_Pct)
    assert int((delta > 0.011).sum()) == 0


def test_rail(d: pd.DataFrame) -> None:
    a = extract(d, "monthly_passengers", segments=["Train_Regional_ONCF"], year_range=(2023, 2023))
    assert ts(a, "monthly_passengers", "MS")["series_df"].value.sum() == 20224621


def test_alias(d: pd.DataFrame) -> None:
    a = extract(d, "population", zones=["Préfecture de Casablanca", "Settat"])
    assert a.Zone.nunique() == 2


def test_segment(d: pd.DataFrame) -> None:
    keys = ["monthly_passengers", "ipc_transport"]
    a, _ = panel(d, keys, segment_filter="Autoroute_A3_A31", year_range=(2000, 2026))
    assert a.empty or len(a.dropna(subset=keys)) == 0


def test_ipc_summary(d: pd.DataFrame) -> None:
    q = d[
        (d.Annee == 2025)
        & (d.Zone == "Casablanca")
        & (d.Segment == "Contexte_Economique_IPC")
    ].IPC_Transport_Base2017
    s = summary(q)
    for k, v in dict(
        mean=q.mean(),
        median=q.median(),
        variance=q.var(),
        std=q.std(),
        iqr=q.quantile(0.75) - q.quantile(0.25),
    ).items():
        assert s[k] == pytest.approx(v)


def test_singleton() -> None:
    v = summary(np.array([1.0]))["variance"]
    assert v is None or np.isnan(v)


def test_annual_traffic_control(d: pd.DataFrame) -> None:
    b = d[(d.Segment == "Autoroute_A3_A31") & (d.Annee == 2025)]
    expected = np.average(b.Usagers_ou_Vehicules_Jour_Estime, weights=b.Date.dt.days_in_month)
    assert ts(extract(b, "daily_flow"), "daily_flow", "YS")["series_df"].value.iloc[0] == pytest.approx(expected)


def test_estimated_time_excluded(d: pd.DataFrame) -> None:
    assert extract(d, "travel_time", reliability_mode="official_only").empty


def test_monthly_totals(d: pd.DataFrame) -> None:
    q = d[(d.Annee == 2025) & d.Segment.isin(["TCSP_Casa_Combine", "Tramway_Casa", "Busway_Casa"])]
    z = q.pivot(index="Date", columns="Segment", values="Voyageurs_Mois")
    assert len(z) == 12 and (z.Tramway_Casa + z.Busway_Casa == z.TCSP_Casa_Combine).all()


def test_death_accuracy_not_accident_accuracy() -> None:
    a = pd.read_csv(ROOT / "data" / "reconstruction" / "reconstruction_metadata.csv")
    q = a[(a.Indicator == "Nombre_Accidents") & (a.Gap_Length == 12)]
    assert len(q) > 0 and q.Validation_MAE.eq(13.833).all()


# =============================================================================
# CONTRÔLES P0 SUPPLÉMENTAIRES & LOT 1 (AUD-001 à AUD-012, AUD-031)
# =============================================================================


def test_aud001_rail_daily_flow_and_january_2023(d: pd.DataFrame) -> None:
    a_m = extract(d, "monthly_passengers", segments=["Train_Regional_ONCF"], year_range=(2023, 2023))
    s_m = ts(a_m, "monthly_passengers", "MS")["series_df"]
    assert s_m.loc[s_m["date"] == pd.Timestamp("2023-01-01"), "value"].iloc[0] == pytest.approx(1659404.0)

    a_d = extract(d, "daily_flow", segments=["Train_Regional_ONCF"], year_range=(2023, 2023))
    s_d_y = ts(a_d, "daily_flow", "YS")["series_df"]
    raw_2023 = d[(d.Segment == "Train_Regional_ONCF") & (d.Annee == 2023)]
    m_sum = raw_2023.groupby("Date")["Usagers_ou_Vehicules_Jour_Estime"].sum()
    expected_daily = float(np.average(m_sum.to_numpy(), weights=m_sum.index.days_in_month))
    assert s_d_y["value"].iloc[0] == pytest.approx(expected_daily, rel=1e-4)


def test_aud002_aud009_derived_layer_preserves_raw_and_fixes_urban_and_growth(raw_csv: pd.DataFrame) -> None:
    # CSV brut strictement intact (SHA-256 canonique LF)
    immut = verify_original_dataset_immutability(ROOT / "mobilite_casa_settat_final.csv", CONSOLIDATED_CSV_SHA256_LF)
    assert immut["immutable"] is True
    assert DERIVED_DATASET_FILE.exists()

    derived, report = apply_derived_analytical_layer(raw_csv, include_growth_helpers=True)
    assert report["urbanization_cells_recalculated"] == 515
    assert report["urbanization_official_cells_untouched"] == 0
    assert report["urbanization_max_delta_after_pp"] <= 0.011

    # Vérifier le contrôle de croissance exacte Nouaceur 2004-09 (+6,59 %) et Postes Permanents 2020-01 (-20,07 %)
    noua = derived[
        (derived["Segment"] == "Contexte_Demographique")
        & (derived["Zone"] == "Province de Nouaceur")
        & (derived["Date"] == "2004-09")
    ]
    assert not noua.empty
    assert float(noua["Variation_Annuelle_Recalculee_Pct"].iloc[0]) == pytest.approx(6.59, abs=0.02)

    trp = derived[(derived["Segment"] == "Trafic_Routier_Postes_Permanents") & (derived["Date"] == "2020-01")]
    assert not trp.empty
    assert float(trp["Variation_Mensuelle_Recalculee_Pct"].iloc[0]) == pytest.approx(-20.07, abs=0.05)


def test_aud003_descriptive_profile_blocks_mixed_daily_units(d: pd.DataFrame) -> None:
    prof = compute_indicator_descriptive_profile(d, "daily_flow", year_range=(2000, 2026))
    assert prof["unit_conflict"] is True
    assert prof["summary"]["mean"] is None
    assert prof["summary"]["ci_low"] is None
    assert prof["summary"]["ci_high"] is None
    assert "homogeneous_subgroups" in prof and len(prof["homogeneous_subgroups"]) == 2


def test_aud004_aud007_aud008_aud012_reconstruction_metadata_and_changelog() -> None:
    meta = pd.read_csv(ROOT / "data" / "reconstruction" / "reconstruction_metadata.csv", low_memory=False)
    chg = pd.read_csv(ROOT / "data" / "reconstruction" / "reconstruction_change_log.csv", low_memory=False)
    val = pd.read_csv(ROOT / "data" / "reconstruction" / "reconstruction_validation_results.csv", low_memory=False)

    # AUD-004 : séparation stricte par indicateur (accidents != décès ; blessés sans score direct)
    acc12 = meta[(meta["Indicator"] == "Nombre_Accidents") & (meta["Gap_Length"] == 12)]
    dec12 = meta[(meta["Indicator"] == "Nombre_Deces") & (meta["Gap_Length"] == 12)]
    bg12 = meta[(meta["Indicator"] == "Nombre_Blesses_Graves") & (meta["Gap_Length"] == 12)]
    bl12 = meta[(meta["Indicator"] == "Nombre_Blesses_Legers") & (meta["Gap_Length"] == 12)]
    assert acc12["Validation_MAE"].eq(13.833).all()
    assert dec12["Validation_MAE"].eq(2.583).all()
    assert bg12["Validation_MAE"].isna().all()
    assert bl12["Validation_MAE"].isna().all()

    # AUD-007 : déc. 2012 Tramway Temps_Trajet_Moyen_Min (KPI_Estimes) & Postes Permanents distingués
    tram_tt = meta[(meta["Date"] == "2012-12") & (meta["Segment"] == "Tramway_Casa") & (meta["Indicator"] == "Temps_Trajet_Moyen_Min")]
    assert len(tram_tt) == 1
    assert "KPI_Estimes" in str(tram_tt["Reconstruction_Method"].iloc[0])
    assert "directe" not in str(tram_tt["Reconstruction_Method"].iloc[0]).lower()
    trp_calc = meta[(meta["Segment"] == "Trafic_Routier_Postes_Permanents") & (meta["Original_Status"] == "Calculee_Donnees_Reelles")]
    assert not trp_calc.empty
    assert trp_calc["Reconstruction_Method"].str.contains("calculé", case=False).all()

    # AUD-008 : journal exhaustif de toutes les 7 870 cellules modifiées (primaires + dérivées)
    assert len(chg) == 7870
    assert int((chg["Indicator"] == "Indice_Frequentation_Base100").sum()) == 91
    assert int((chg["Indicator"] == "Variation_Mensuelle_Pct").sum()) == 2019
    assert int((chg["Indicator"] == "Variation_Annuelle_Pct").sum()) == 1961

    # AUD-012 : longueurs réelles des lacunes intercensitaires RGPH (119, 131, 143) & Kalman non saisonnier validé
    demo_gaps = set(meta[(meta["Segment"] == "Contexte_Demographique") & (meta["Indicator"] == "Population_Totale") & (meta["Gap_Length"] > 0)]["Gap_Length"].astype(int).tolist())
    assert {119, 131, 143}.issubset(demo_gaps)
    assert (val["method"] == "kalman_state_space_nonseasonal").any()


# =============================================================================
# LOT 2 : PROVENANCE SOURCES, DÉDUPLICATION ÉCO, INGESTION (AUD-006..AUD-051)
# =============================================================================


def test_aud006_aud032_source_register_exact_verbatim_join(raw_csv: pd.DataFrame) -> None:
    reg = load_source_register()
    assert not reg.empty
    csv_refs = set(raw_csv["Source_Reference"].dropna().astype(str).unique())
    reg_refs = set(reg["Source_Reference_Label"].dropna().astype(str).unique())
    assert csv_refs.issubset(reg_refs), f"Clés Source_Reference non résolues : {csv_refs - reg_refs}"
    # Vérifier le volume total joint (6 724 lignes = 100 %)
    joined = raw_csv.merge(reg, left_on="Source_Reference", right_on="Source_Reference_Label", how="left")
    assert joined["Source_ID"].isna().sum() == 0
    # Vérifier la distinction de preuve primaire (18 cellules RGPH vs reste provisoire/modèle)
    rgph_row = reg[reg["Source_ID"] == "SRC-01"].iloc[0]
    assert int(rgph_row["Primary_Verified_Cell_Count"]) == 18


def test_aud013_annual_economic_covariates_deduplicated_counts(d: pd.DataFrame) -> None:
    assert len(extract(d, "gdp_share_pct", reliability_mode="official_only")) == 6
    assert len(extract(d, "unemployment_rate", reliability_mode="official_only")) == 9
    assert len(extract(d, "activity_rate", reliability_mode="official_only")) == 8


def test_aud014_vehicle_registration_audit_residuals(raw_csv: pd.DataFrame) -> None:
    audit = audit_vehicle_registration_reconciliation(raw_csv)
    assert audit["available"] is True
    assert audit["n_months_checked"] == 120
    assert audit["n_months_discrepant"] == 71
    assert audit["min_monthly_diff"] == -3.0
    assert audit["max_monthly_diff"] == 2.0


def test_aud047_aud048_ingestion_rejects_day_duplicates_and_tracks_coercions() -> None:
    # 1. Doublon mensuel déguisé (2025-01 vs 2025-01-31) -> bloqué
    dup_df = pd.DataFrame(
        {
            "Date": ["2025-01", "2025-01-31"],
            "Annee": [2025, 2025],
            "Mois": [1, 1],
            "Segment": ["Tramway_Casa", "Tramway_Casa"],
            "Zone": ["Casablanca", "Casablanca"],
            "Statut_Donnee": ["Mixte_Reelle_Estimee", "Mixte_Reelle_Estimee"],
            "Voyageurs_Mois": [1000, 2000],
            "Usagers_ou_Vehicules_Jour_Estime": [30, 60],
        }
    )
    with pytest.raises(ValueError, match="dupliquées"):
        validate_mobility_dataframe(dup_df)

    # 2. Contradiction Annee/Mois vs Date -> bloquée
    bad_cal = pd.DataFrame(
        {
            "Date": ["2025-01"],
            "Annee": [2024],
            "Mois": [1],
            "Segment": ["Tramway_Casa"],
            "Zone": ["Casablanca"],
            "Statut_Donnee": ["Mixte_Reelle_Estimee"],
            "Voyageurs_Mois": [1000],
            "Usagers_ou_Vehicules_Jour_Estime": [30],
        }
    )
    with pytest.raises(ValueError, match="Incohérence calendaire"):
        validate_mobility_dataframe(bad_cal)

    # 3. Chaînes non numériques, dates invalides, infinités et overflow -> compteurs exacts
    noisy = pd.DataFrame(
        {
            "Date": ["2025-01", "2025-02", "not-a-date", "2025-03"],
            "Annee": [2025, 2025, 2025, 2025],
            "Segment": ["Tramway_Casa", "Tramway_Casa", "Tramway_Casa", ""],
            "Zone": ["Casablanca", "Casablanca", "Casablanca", "Casablanca"],
            "Statut_Donnee": ["Mixte_Reelle_Estimee"] * 4,
            "Voyageurs_Mois": ["bad_str", float("inf"), 100, 200],
            "Usagers_ou_Vehicules_Jour_Estime": [1e18, 50.0, 10.0, 20.0],
        }
    )
    clean_out, rep = validate_mobility_dataframe(noisy)
    assert len(clean_out) == 2
    assert rep["quarantined_invalid_date"] == 1
    assert rep["quarantined_null_key"] == 1
    assert rep["coerced_invalid_numeric_cells"] == 1
    assert rep["non_finite_numeric_cells"] == 1
    assert rep["overflow_numeric_cells"] == 1


def test_aud051_live_physical_check_detects_inconsistent_tcsp(raw_csv: pd.DataFrame) -> None:
    bad = raw_csv.copy()
    mask = (bad["Segment"] == "TCSP_Casa_Combine") & (bad["Date"] == "2025-01")
    bad.loc[mask, "Voyageurs_Mois"] = bad.loc[mask, "Voyageurs_Mois"] + 999.0
    phys = verify_physical_constraints(bad)
    assert phys["all_passed"] is False
    assert phys["tcsp_2025_max_monthly_error"] == pytest.approx(999.0)


# =============================================================================
# LOT 3 : STATISTIQUES, CORRÉLATIONS, RÉGRESSION, MULTIVARIÉ (AUD-015..033)
# =============================================================================


def test_aud015_day_weighted_rates_consistent_across_views(d: pd.DataFrame) -> None:
    # A3 2025 & Postes 2024 doivent concorder entre compute_transport_comparison, TS et SIG
    b_a3 = d[(d.Segment == "Autoroute_A3_A31") & (d.Annee == 2025)]
    exp_a3 = float(np.average(b_a3.Usagers_ou_Vehicules_Jour_Estime, weights=b_a3.Date.dt.days_in_month))
    assert compute_transport_comparison(b_a3)["Flux jour moyen"].iloc[0] == pytest.approx(exp_a3)
    corr_a3, _ = compute_corridor_and_network_metrics(b_a3, selected_year=2025)
    assert corr_a3.loc[corr_a3["Segment"] == "Autoroute_A3_A31", "Flux journalier moyen"].iloc[0] == pytest.approx(exp_a3)


def test_aud017_common_window_saturation_orders_tnr_above_busway(d: pd.DataFrame) -> None:
    com_df, meta = compute_common_window_saturation(d)
    assert meta["has_common_window"] is True
    assert meta["window_start"] == "2024-03"
    assert meta["window_end"] == "2025-12"
    assert meta["n_common_months"] == 22
    assert com_df.iloc[0]["Mode de transport"] == "Train TNR Casa–Settat"
    assert com_df.iloc[0]["Saturation fenêtre commune (%)"] == pytest.approx(91.986, abs=0.05)


def test_aud019_aud020_overlap_and_perimeter_break(d: pd.DataFrame) -> None:
    # AUD-019 : parent + enfant explicite détecté
    prof_ov = compute_indicator_descriptive_profile(
        d, "accidents", zones=["Casablanca-Settat", "Casablanca"], year_range=(2020, 2020), months=[1]
    )
    assert prof_ov["geographic_overlap_detected"] is True
    assert prof_ov["summary"]["mean"] is None

    # AUD-020 : série accidents 2007 (Grand Casa) -> 2020 (Casa-Settat) bloque le CAGR unique
    acc_all = extract(d, "accidents", year_range=(2000, 2026))
    acc_ts = ts(acc_all, "accidents", "MS")
    met = compute_time_series_metrics(acc_ts["series_df"], frequency="MS")
    assert met["kpis"]["cagr_pct"] is None
    assert met["kpis"]["perimeter_break_note"] is not None


def test_aud022_aud024_local_ipc_match_and_permutation_invariant_panel(d: pd.DataFrame) -> None:
    # AUD-022 : Tramway_Casa + IPC Transport -> déc. 2025 = 116.4 (Casablanca uniquement, jamais 122.0)
    p_tram, _ = panel(d, ["monthly_passengers", "ipc_transport"], segment_filter="Tramway_Casa", year_range=(2017, 2025))
    dec25 = p_tram[p_tram["_date"] == pd.Timestamp("2025-12-01")]
    assert len(dec25) == 1
    assert float(dec25["ipc_transport"].iloc[0]) == pytest.approx(116.4, abs=1e-6)

    # AUD-024 : autocorrélation invariante sous permutation intra-date + corrélation centrée intra-territoire
    p_sr, _ = panel(d, ["accidents", "fatalities"], year_range=(2016, 2020))
    res1 = compute_raw_vs_detrended_correlation(p_sr, "accidents", "fatalities", method="pearson")
    assert res1["within_territory"] is not None
    assert res1["within_territory"]["r"] < res1["raw"]["r"] - 0.2
    assert res1["raw"]["p_value_valid"] is False

    # Permuter l'ordre des territoires à l'intérieur de chaque date (compatible pandas 2.x et 3.x)
    rng = np.random.default_rng(123)
    p_perm = p_sr.assign(_r=rng.random(len(p_sr))).sort_values(["_date", "_r"]).drop(columns=["_r"]).reset_index(drop=True)
    r_a = compute_pairwise_correlation(p_sr["accidents"], p_sr["fatalities"], dates=p_sr["_date"], territories=p_sr["territory_id"])
    r_b = compute_pairwise_correlation(p_perm["accidents"], p_perm["fatalities"], dates=p_perm["_date"], territories=p_perm["territory_id"])
    assert r_a["lag1_autocorr_max"] == pytest.approx(r_b["lag1_autocorr_max"], abs=1e-9)


def test_aud025_regression_inner_cv_disjoint_calendar_dates(d: pd.DataFrame) -> None:
    p_reg, _ = panel(d, ["new_registrations", "accidents"], year_range=(2016, 2020))
    for m_type in ("ridge", "lasso"):
        res = run_explanatory_regression(p_reg, target_col="accidents", feature_cols=["new_registrations"], model_type=m_type)
        assert res["success"] is True
        splits = res["diagnostics"]["inner_cv_date_splits"]
        assert len(splits) >= 2
        for tr_max, va_min in splits:
            assert tr_max is not None and va_min is not None
            assert tr_max < va_min, f"Fuite contemporaine sur pli interne {m_type}: {tr_max} >= {va_min}"


def test_aud026_single_series_bootstrap_respects_calendar_gap() -> None:
    d1 = pd.date_range("2016-01-01", periods=12, freq="MS")
    d2 = pd.date_range("2020-01-01", periods=12, freq="MS")
    dates = np.concatenate([d1, d2])
    vals = np.linspace(10.0, 50.0, len(dates))
    bb = moving_block_bootstrap_ci(vals, dates=dates, block_length=4, n_boot=100)
    assert bb["valid"] is True
    assert bb["resampling_mode"] == "univariate_calendar_block"
    assert bb["had_calendar_gaps"] is True
    # Aucun début de bloc de longueur 4 ne doit chevaucher la coupure index 11 -> 12 (2017-12 -> 2020-01)
    for s in bb["valid_block_starts"]:
        assert not (s <= 11 < s + bb["block_length"] - 1)


def test_aud028_aud033_multivariate_annual_labels_and_loo_stability(d: pd.DataFrame) -> None:
    prov_df, warns = build_provincial_multivariate_table(d, year_range=(2000, 2026))
    assert not prov_df.empty
    assert not any("mensuelles" in c.lower() for c in prov_df.columns)
    assert any("annuelles moyennes" in c.lower() for c in prov_df.columns)
    assert "provincial_audit" in prov_df.attrs
    assert prov_df.attrs["provincial_audit"]["n_included_provinces"] == 7
    assert len(prov_df.attrs["provincial_audit"]["excluded_provinces"]) == 2

    feat_cols = [c for c in prov_df.columns if c not in ("territory_id", "canonical_name")]
    pca = run_pca_analysis(prov_df, feat_cols, label_col="canonical_name")
    assert pca["success"] is True
    assert pca["loo_stability"] is not None
    assert pca["loo_stability"]["pc1_range_pp"] > 0


# =============================================================================
# LOT 4 : PRÉVISIONS & ANTI-FUITES (AUD-035, AUD-036, AUD-040, AUD-041, AUD-042)
# =============================================================================


def test_aud036_test_tail_does_not_change_eligibility() -> None:
    # Fixture 12 mois : 10 premiers points constants (2 valeurs), 2 derniers test perturbés
    dates = pd.date_range("2025-01-01", periods=12, freq="MS")
    base = pd.DataFrame(
        {
            "Date": dates,
            "Annee": dates.year,
            "Mois": dates.month,
            "Segment": ["Tramway_Casa"] * 12,
            "Zone": ["Casablanca"] * 12,
            "Statut_Donnee": ["Reelle_Officielle"] * 12,
            "Voyageurs_Mois": [100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100],
        }
    )
    perturbed = base.copy()
    perturbed.loc[10:, "Voyageurs_Mois"] = [500, 900]
    p1 = prepare_forecast_series(base, "monthly_passengers", segment="Tramway_Casa", frequency="MS")
    p2 = prepare_forecast_series(perturbed, "monthly_passengers", segment="Tramway_Casa", frequency="MS")
    assert p1.is_eligible == p2.is_eligible is False


def test_aud035_rolling_backtest_invariant_to_future_perturbation() -> None:
    dates = pd.Series(pd.date_range("2020-01-01", periods=48, freq="MS"))
    y = 100.0 + np.arange(48) * 2.0 + 10.0 * np.sin(2 * np.pi * np.arange(48) / 12.0)
    y_pert = y.copy()
    y_pert[-4:] = y_pert[-4:] * 5.0
    bt1 = run_rolling_origin_backtest("exponential_smoothing", dates, y, None, frequency="MS", n_splits=3, horizon=4, hyperparams=None, nest_tuning=True)
    bt2 = run_rolling_origin_backtest("exponential_smoothing", dates, y_pert, None, frequency="MS", n_splits=3, horizon=4, hyperparams=None, nest_tuning=True)
    # Le premier pli (antérieur aux 4 derniers mois) doit produire des prédictions strictement identiques
    f1 = bt1["predictions_df"][bt1["predictions_df"]["fold"] == "Origine 1"]["predicted"].to_numpy()
    f2 = bt2["predictions_df"][bt2["predictions_df"]["fold"] == "Origine 1"]["predicted"].to_numpy()
    assert np.allclose(f1, f2, atol=1e-9)


def test_aud040_pretest_bands_frozen_under_test_tail_perturbation(d: pd.DataFrame) -> None:
    prep1 = prepare_forecast_series(d, "monthly_passengers", segment="Tramway_Casa", frequency="YS")
    prep2 = prepare_forecast_series(d, "monthly_passengers", segment="Tramway_Casa", frequency="YS")
    prep2.series_df.iloc[-1, prep2.series_df.columns.get_loc("value")] *= 10.0
    out1 = run_full_forecasting_pipeline(prep1, horizon=2, selected_models=["naive"])
    out2 = run_full_forecasting_pipeline(prep2, horizon=2, selected_models=["naive"])
    assert out1["models"]["naive"]["sigma_pretest"] == pytest.approx(out2["models"]["naive"]["sigma_pretest"], abs=1e-9)
    assert np.allclose(
        out1["models"]["naive"]["test_df"]["lower_80"].to_numpy(),
        out2["models"]["naive"]["test_df"]["lower_80"].to_numpy(),
        atol=1e-9,
    )


def test_aud041_annual_ipc_sensitivity_succeeds_for_9_years(d: pd.DataFrame) -> None:
    sens_df, _ = compute_forecast_reliability_sensitivity(
        d,
        indicator_key="ipc_transport",
        segment="Contexte_Economique_IPC",
        zone="Casablanca",
        model_key="naive",
        horizon=2,
        frequency="YS",
    )
    assert len(sens_df) == 3
    assert sens_df["Prévision moyenne"].notna().all()


def test_aud042_dynamic_as_of_date_flags_stale_origins(d: pd.DataFrame) -> None:
    p_old_ref = prepare_forecast_series(d, "monthly_passengers", segment="Bus_Casa", frequency="MS", as_of_date="2023-06-01")
    p_cur_ref = prepare_forecast_series(d, "monthly_passengers", segment="Bus_Casa", frequency="MS", as_of_date="2026-08-01")
    assert p_old_ref.is_stale_origin is False
    assert p_cur_ref.is_stale_origin is True
    assert p_cur_ref.reporting_lag_months >= 40


# =============================================================================
# LOT 5 : SIG, CACHE, OUTILLAGE, ERREURS, BACKEND ML (AUD-043..AUD-063)
# =============================================================================


def test_aud043_aud044_aud046_gis_temporal_area_and_cache(d: pd.DataFrame) -> None:
    layers = load_all_layers()
    mapping = load_territory_mapping()

    # AUD-043 : transitions Jan / Mar / Sep 2024 + distinction couches OSM statiques non datées
    tram_jan24 = filter_infrastructure_by_year(layers["tramway_routes"], 2024, selected_month=1)
    tram_sep24 = filter_infrastructure_by_year(layers["tramway_routes"], 2024, selected_month=9)
    assert "T3" not in set(tram_jan24["line_code"].tolist())
    assert "T3" in set(tram_sep24["line_code"].tolist())
    assert bool(tram_sep24["opening_date_verified"].all())

    rail_st = filter_infrastructure_by_year(layers["railway_stations"], 1960, selected_month=1)
    assert not bool(rail_st["opening_date_verified"].any())

    # AUD-044 : surface projetée UTM 29N cohérente entre densité choroplèthe et analyse spatiale
    dens_gdf, _, _ = compute_province_indicator_table(d, layers["provinces"], "population_density", mapping_df=mapping, selected_year=2024)
    pop_gdf, _, _ = compute_province_indicator_table(d, layers["provinces"], "population", mapping_df=mapping, selected_year=2024)
    ana_df, _ = compute_spatial_analytics(layers["provinces"], layers, pop_joined_gdf=pop_gdf, selected_year=2024)
    casa_dens_area = float(dens_gdf.loc[dens_gdf["territory_id"] == "casablanca", "area_km2"].iloc[0])
    casa_ana_area = float(ana_df.loc[ana_df["territory_id"] == "casablanca", "Surface (km²)"].iloc[0])
    assert round(casa_dens_area, 1) == pytest.approx(casa_ana_area, abs=0.05)

    # AUD-046 : empreintes contenu sensibles aux modifications même à nombre de lignes constant
    fp_geo = compute_geo_assets_fingerprint()
    assert len(fp_geo) == 24
    fp_d1 = _dataframe_population_fingerprint(d)
    d_mod = d.copy()
    mask_pop = (d_mod["Segment"] == "Contexte_Demographique") & (d_mod["Population_Totale"].notna())
    first_i = d_mod.index[mask_pop][0]
    d_mod.at[first_i, "Population_Totale"] = float(d_mod.at[first_i, "Population_Totale"]) + 1000.0
    fp_d2 = _dataframe_population_fingerprint(d_mod)
    assert fp_d1 != fp_d2


def test_aud058_aud059_aud060_aud063_security_tooling_errors_and_ml_backend() -> None:
    # AUD-058 : limite upload serveur alignée sur 15 Mo
    cfg = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert "maxUploadSize = 15" in cfg

    # AUD-059 : exécution directe scripts/extract_from_geofabrik.py --dry-run sans PYTHONPATH
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "extract_from_geofabrik.py"), "--dry-run"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "[DRY-RUN] Imports OK" in proc.stdout

    # AUD-060 : statut ADF/KPSS explicite sur série constante et courte
    const_s = pd.Series(np.full(30, 5.0), index=pd.date_range("2020-01-01", periods=30, freq="MS"))
    st_const = compute_stationarity_tests(const_s)
    assert st_const["level"]["adf_status"] == "constant"
    assert st_const["level"]["kpss_status"] == "constant"

    # AUD-063 : backend GBDT déterministe par défaut (gbdt_l2_numpy)
    dates = pd.Series(pd.date_range("2020-01-01", periods=48, freq="MS"))
    y = 100.0 + np.arange(48) * 1.5 + 5.0 * np.sin(2 * np.pi * np.arange(48) / 12.0)
    res_gbdt = fit_and_forecast("xgboost", dates, y, horizon=3, frequency="MS")
    assert res_gbdt.backend == "gbdt_l2_numpy"
