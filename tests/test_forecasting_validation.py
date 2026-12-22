"""
Suite exhaustive de validation et non-régression du moteur de prévision (Phases 1 à 11).

Couvre :
  - Chaque horizon mensuel (3, 6, 12, 24, 60 mois) et annuel (1, 2, 3, 5 ans)
  - Évaluation indépendante des modèles fixes vs procédure de sélection automatique
  - Changement manuel de modèle, de fréquence et de série (moteur + Streamlit AppTest Page 07)
  - Historiques courts, séries constantes, valeurs nulles (garde-fou MAPE & dénominateur nul)
  - Séries reconstruites (scénario rétrospectif conditionnel) & fenêtres insuffisantes
  - Tous les 6 statuts de qualification dynamique et absence de transfert d'horizon/modèle
  - Tests de perturbation du futur (zéro fuite temporelle sur prévisions, hyperparamètres,
    sélection automatique ET intervalles conformes pré-test)
  - Calcul exact des ratios sur erreurs absolues non arrondies
  - Reproductibilité exacte des 6 références historiques d'audit (Phase 10)
  - Cohérence du cache Streamlit Page 07 & exports CSV UTF-8 BOM.
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.forecasting.backtesting import (
    ANNUAL_HORIZONS,
    IPC_REFERENCE_CUTOFFS_12M,
    MONTHLY_HORIZONS,
    QUALIFICATION_STATUSES,
    evaluate_model_qualification,
    run_full_forecasting_pipeline,
    run_horizon_rolling_origin_evaluation,
    run_multi_horizon_evaluation,
    run_multi_period_backtest_evaluation,
)
from src.forecasting.data_preparation import PreparedForecastSeries, prepare_forecast_series
from src.forecasting.evaluation import compute_exact_aggregate_ratio, compute_forecast_metrics
from src.forecasting.uncertainty import (
    MIN_CONFORMAL_CAL_80,
    MIN_CONFORMAL_CAL_95,
    compute_prediction_intervals,
)
from src.reconstruction.provenance import CONSOLIDATED_CSV_SHA256_LF
from ui.data_context import DATA_FILE, load_mobility_dataset

ROOT = Path(__file__).resolve().parent.parent
MS_MODELS = ["naive", "seasonal_naive", "moving_average", "exponential_smoothing", "holt_winters", "sarima"]
YS_MODELS = ["naive", "moving_average", "exponential_smoothing", "holt_winters", "arima"]


@pytest.fixture(scope="module")
def full_df() -> pd.DataFrame:
    return load_mobility_dataset(str(DATA_FILE))


# =============================================================================
# 1. PHASE 10 : REPRODUCTION EXACTE DES 6 RÉFÉRENCES D'AUDIT (SANS CODAGE EN DUR)
# =============================================================================


def test_phase10_reproduce_all_six_audit_reference_ratios(full_df: pd.DataFrame) -> None:
    """Reproduit les 6 ratios de référence sur les 4 fenêtres IPC (août 2023–2026) depuis erreurs non arrondies."""
    mp_t3 = run_multi_period_backtest_evaluation(
        full_df, "ipc_transport", "Contexte_Economique_IPC", "Casablanca",
        selected_models=MS_MODELS, cutoffs=list(IPC_REFERENCE_CUTOFFS_12M), horizon=3, frequency="MS",
    )
    mp_t6 = run_multi_period_backtest_evaluation(
        full_df, "ipc_transport", "Contexte_Economique_IPC", "Casablanca",
        selected_models=MS_MODELS, cutoffs=list(IPC_REFERENCE_CUTOFFS_12M), horizon=6, frequency="MS",
    )
    mp_t12 = run_multi_period_backtest_evaluation(
        full_df, "ipc_transport", "Contexte_Economique_IPC", "Casablanca",
        selected_models=MS_MODELS, cutoffs=list(IPC_REFERENCE_CUTOFFS_12M), horizon=12, frequency="MS",
    )
    mp_f12 = run_multi_period_backtest_evaluation(
        full_df, "ipc_fuel", "Contexte_Economique_IPC", "Casablanca",
        selected_models=MS_MODELS, cutoffs=list(IPC_REFERENCE_CUTOFFS_12M), horizon=12, frequency="MS",
    )

    # 1–3. IPC Transport procédure automatique : 3m ≈ 0,967 · 6m ≈ 1,152 · 12m ≈ 1,252 (strictement distincts!)
    assert mp_t3["horizon_evaluated"] == 3
    assert mp_t6["horizon_evaluated"] == 6
    assert mp_t12["horizon_evaluated"] == 12
    assert mp_t3["aggregate_ratio_naive"] == pytest.approx(0.967, abs=0.015)
    assert mp_t6["aggregate_ratio_naive"] == pytest.approx(1.152, abs=0.015)
    assert mp_t12["aggregate_ratio_naive"] == pytest.approx(1.252, abs=0.015)
    assert len({mp_t3["aggregate_ratio_naive"], mp_t6["aggregate_ratio_naive"], mp_t12["aggregate_ratio_naive"]}) == 3

    # 4. IPC Carburants procédure automatique à 12 mois : ≈ 0,999
    assert mp_f12["aggregate_ratio_naive"] == pytest.approx(0.999, abs=0.015)

    # 5. IPC Transport SARIMA fixe à 12 mois : ≈ 1,406
    assert mp_t12["by_model"]["sarima"]["agg_ratio_naive"] == pytest.approx(1.406, abs=0.015)

    # 6. IPC Carburants Moyenne mobile fixe à 12 mois : ≈ 1,270 (distinct de la procédure auto 0,999 !)
    assert mp_f12["by_model"]["moving_average"]["agg_ratio_naive"] == pytest.approx(1.270, abs=0.015)
    assert mp_f12["by_model"]["moving_average"]["agg_ratio_naive"] > mp_f12["aggregate_ratio_naive"] + 0.2


# =============================================================================
# 2. PHASES 2, 3, 4 : CHAQUE HORIZON MS (3/6/12/24/60) & YS (1/2/3/5), MODÈLES FIXES VS AUTO
# =============================================================================


def test_independent_horizon_evaluation_monthly_and_annual(full_df: pd.DataFrame) -> None:
    """Chaque horizon mensuel et annuel dispose de son propre protocole rolling-origin et de ses propres métriques."""
    prep_ms = prepare_forecast_series(full_df, "ipc_transport", "Contexte_Economique_IPC", "Casablanca", frequency="MS")
    mh_ms = run_multi_horizon_evaluation(prep_ms, selected_models=MS_MODELS, horizons=MONTHLY_HORIZONS)
    assert list(mh_ms["by_horizon"].keys()) == [3, 6, 12, 24, 60]

    # Fenêtres disjointes sans chevauchement & multi-saisons pour H=3 et H=6
    ev3 = mh_ms["by_horizon"][3]
    ev6 = mh_ms["by_horizon"][6]
    ev12 = mh_ms["by_horizon"][12]
    ev24 = mh_ms["by_horizon"][24]
    ev60 = mh_ms["by_horizon"][60]

    assert ev3["overlap_pct"] == 0.0 and len(ev3["seasons_covered"]) >= 4 and ev3["n_windows"] >= 6
    assert ev6["overlap_pct"] == 0.0 and len(ev6["seasons_covered"]) >= 2 and ev6["n_windows"] >= 6
    assert ev12["overlap_pct"] == 0.0 and ev12["n_windows"] >= 4
    assert ev24["overlap_pct"] == 0.0 and ev24["n_windows"] >= 2
    assert ev60["n_windows"] == 1 and ev60["status"] == "LIMITED_WINDOWS" and ev60["has_sufficient_windows"] is False

    # Les ratios à 3, 6 et 12 mois sont distincts (jamais copiés depuis 12 mois)
    r3 = ev3["per_model_metrics"]["moving_average"]["agg_ratio_naive"]
    r6 = ev6["per_model_metrics"]["moving_average"]["agg_ratio_naive"]
    r12 = ev12["per_model_metrics"]["moving_average"]["agg_ratio_naive"]
    assert len({round(r3, 4), round(r6, 4), round(r12, 4)}) == 3

    # Distinction explicite Modèle fixe vs Procédure de sélection automatique dans le tableau de synthèse
    pm_12 = ev12["per_model_summary_df"]
    assert "Modèle fixe" in set(pm_12["Type_Evaluation"])
    assert "Procédure de sélection automatique" in set(pm_12["Type_Evaluation"])
    for m in MS_MODELS:
        assert m in ev12["per_model_metrics"]

    # Fréquence annuelle : horizons 1, 2, 3, 5 ans évalués séparément
    prep_ys = prepare_forecast_series(full_df, "ipc_transport", "Contexte_Economique_IPC", "Casablanca", frequency="YS")
    mh_ys = run_multi_horizon_evaluation(prep_ys, selected_models=YS_MODELS, horizons=ANNUAL_HORIZONS)
    assert list(mh_ys["by_horizon"].keys()) == [1, 2, 3, 5]
    assert mh_ys["by_horizon"][1]["n_windows"] >= 3
    assert mh_ys["by_horizon"][3]["has_sufficient_windows"] is False
    assert mh_ys["by_horizon"][5]["has_sufficient_windows"] is False


def test_short_history_constant_series_and_zero_values_guards(full_df: pd.DataFrame) -> None:
    """Historiques courts, séries constantes, valeurs nulles et fenêtres insuffisantes sont gérés explicitement."""
    # 1. Série courte (Busway, n = 22 mois) : H=3 & H=6 évaluables ; H=24 & H=60 => INSUFFICIENT_HISTORY
    prep_bw = prepare_forecast_series(full_df, "monthly_passengers", "Busway_Casa", None, frequency="MS")
    ev_bw_3 = run_horizon_rolling_origin_evaluation(prep_bw, horizon=3, selected_models=["naive", "moving_average"])
    ev_bw_24 = run_horizon_rolling_origin_evaluation(prep_bw, horizon=24, selected_models=["naive", "moving_average"])
    ev_bw_60 = run_horizon_rolling_origin_evaluation(prep_bw, horizon=60, selected_models=["naive", "moving_average"])
    assert ev_bw_3["n_windows"] >= 1
    assert ev_bw_24["status"] == "INSUFFICIENT_HISTORY" and ev_bw_24["n_windows"] == 0 and ev_bw_24["horizon_evaluated"] == 0
    assert ev_bw_60["status"] == "INSUFFICIENT_HISTORY" and ev_bw_60["n_windows"] == 0

    # 2. Postes permanents (84 mois) à H=60 : 84 - 36 = 48 < 60 -> INSUFFICIENT_HISTORY
    prep_pp = prepare_forecast_series(full_df, "daily_flow", "Trafic_Routier_Postes_Permanents", None, frequency="MS")
    ev_pp_60 = run_horizon_rolling_origin_evaluation(prep_pp, horizon=60, selected_models=["naive", "exponential_smoothing"])
    assert ev_pp_60["status"] == "INSUFFICIENT_HISTORY" and ev_pp_60["n_windows"] == 0

    # 3. Série constante -> non éligible et Prévision non admissible
    dates = pd.Series(pd.date_range("2020-01-01", periods=36, freq="MS"))
    const_prep = PreparedForecastSeries(
        indicator_key="average_fare", indicator_label="Constante", unit="MAD", stock_or_flow="taux",
        segment="Test", zone="Test", frequency="MS",
        series_df=pd.DataFrame({"date": dates, "value": np.full(36, 6.0), "event": ""}),
        exog_df=pd.DataFrame(), n_observed=36, n_raw_observed=36, completeness_pct=100.0, max_gap=0,
        is_eligible=False, ineligibility_reason="Variable constante",
    )
    q_const = evaluate_model_qualification(const_prep, "naive", {}, pd.DataFrame(), horizon=6, n_test=6, reconstructed_pct=0.0)
    assert q_const["operational_status"] == "Prévision non admissible"
    assert q_const["is_operationally_qualified"] is False

    # 4. Valeurs nulles -> garde-fou MAPE (None + flag True) & dénominateur nul dans ratio agrégé -> None
    met_z = compute_forecast_metrics(np.array([0.0, 10.0, 20.0]), np.array([1.0, 11.0, 19.0]), np.array([5.0, 6.0, 7.0]), season=1)
    assert met_z["mape"] is None
    assert met_z["mape_zero_guard_triggered"] is True
    assert met_z["smape"] is not None
    assert compute_exact_aggregate_ratio(np.array([1.0, 2.0]), np.array([0.0, 0.0])) is None


# =============================================================================
# 3. PHASE 5 & PHASE 6 : EXACTITUDE SANS ARRONDI & QUALIFICATION DYNAMIQUE 6 STATUTS
# =============================================================================


def test_exact_unrounded_ratio_calculation_no_intermediate_rounding() -> None:
    """Vérifie que les ratios agrégés utilisent les erreurs absolues exactes non arrondies."""
    m_ae = np.array([0.0004, 0.0004, 0.0004, 0.0004])
    b_ae = np.array([0.0002, 0.0002, 0.0002, 0.0002])
    # Si on arrondissait chaque MAE à 3 décimales (0.000 / 0.000), le ratio échouerait ; en exact il vaut 2.0 !
    assert compute_exact_aggregate_ratio(m_ae, b_ae) == pytest.approx(2.0, abs=1e-12)


def test_qualification_thresholds_all_six_statuses_and_no_transfer(full_df: pd.DataFrame) -> None:
    """Vérifie la dépendance stricte à (Série, Modèle, Fréquence, Horizon) et l'absence de transfert."""
    prep_ipc = prepare_forecast_series(full_df, "ipc_transport", "Contexte_Economique_IPC", "Casablanca", frequency="MS")
    pipe_ipc = run_full_forecasting_pipeline(prep_ipc, horizon=12, selected_models=MS_MODELS)

    # Série reconstruite (Tramway) -> toujours Scénario rétrospectif conditionnel quel que soit l'horizon/modèle
    prep_tr = prepare_forecast_series(full_df, "monthly_passengers", "Tramway_Casa", None, frequency="MS")
    pipe_tr = run_full_forecasting_pipeline(prep_tr, horizon=12, selected_models=["naive", "exponential_smoothing"])
    ev_tr_12 = run_horizon_rolling_origin_evaluation(prep_tr, horizon=12, selected_models=["naive", "exponential_smoothing"])
    assert ev_tr_12["year_end_aligned"] is True
    q_tr = evaluate_model_qualification(
        prep_tr, "exponential_smoothing", pipe_tr["models"]["exponential_smoothing"], pipe_tr["comparison_df"],
        horizon=12, n_test=12, reconstructed_pct=99.4, horizon_eval=ev_tr_12,
    )
    assert q_tr["operational_status"] == "Scénario rétrospectif conditionnel"
    assert q_tr["is_operationally_qualified"] is False

    # Test synthétique contrôlé des 2 statuts favorables (robustes vs avec réserves) sans modifier de vraies données
    clean_prep = PreparedForecastSeries(
        indicator_key="ipc_transport", indicator_label="Synth", unit="u", stock_or_flow="indice",
        segment="Synth", zone="Synth", frequency="MS", series_df=prep_ipc.series_df,
        exog_df=pd.DataFrame(), n_observed=116, n_raw_observed=116, completeness_pct=100.0, max_gap=0,
        is_eligible=True, eligible_models=["exponential_smoothing", "naive"],
        reliability={"official_pct": 100.0}, seasonality_audit={"reconstructed_pct": 0.0},
        structural_breaks=pd.DataFrame(), is_stale_origin=False, reporting_lag_months=0,
    )
    fake_art_robust = {"test_metrics": {"picp_95": 92.0, "ratio_vs_naive_raw": 0.85, "ratio_vs_snaive_raw": 0.82}}
    fake_he_robust = {
        "horizon_evaluated": 6, "n_windows": 6, "min_windows_required": 3, "overlap_pct": 0.0,
        "per_model_metrics": {
            "exponential_smoothing": {
                "agg_ratio_naive": 0.85, "agg_ratio_snaive": 0.82, "picp_95": 92.0,
                "ratio_std": 0.10, "n_beats_naive": 5, "n_eval_points": 36,
            },
            "sarima": {
                "agg_ratio_naive": 1.30, "agg_ratio_snaive": 1.15, "picp_95": 90.0,
                "ratio_std": 0.20, "n_beats_naive": 1, "n_eval_points": 36,
            },
        },
    }
    q_rob = evaluate_model_qualification(
        clean_prep, "exponential_smoothing", fake_art_robust, pd.DataFrame(),
        horizon=6, n_test=12, reconstructed_pct=0.0, horizon_eval=fake_he_robust,
    )
    assert q_rob["operational_status"] == "Prévision évaluée avec résultats robustes"
    assert q_rob["is_operationally_qualified"] is True

    # Changer de modèle (sarima sur le même horizon 6) -> perd immédiatement la qualification !
    q_sar = evaluate_model_qualification(
        clean_prep, "sarima", fake_art_robust, pd.DataFrame(),
        horizon=6, n_test=12, reconstructed_pct=0.0, horizon_eval=fake_he_robust,
    )
    assert q_sar["operational_status"] == "Scénario exploratoire"
    assert q_sar["is_operationally_qualified"] is False

    # Changer d'horizon vers 60 mois non évalué (0 fenêtre) -> Données insuffisantes (jamais transféré depuis H=6 !)
    fake_he_60 = {"horizon_evaluated": 0, "n_windows": 0, "min_windows_required": 2, "overlap_pct": 0.0, "per_model_metrics": {}}
    q_60 = evaluate_model_qualification(
        clean_prep, "exponential_smoothing", fake_art_robust, pd.DataFrame(),
        horizon=60, n_test=12, reconstructed_pct=0.0, horizon_eval=fake_he_60,
    )
    assert q_60["operational_status"] == "Données insuffisantes"
    assert q_60["is_operationally_qualified"] is False

    # Gain marginal (ratio 0,97) -> Prévision évaluée avec réserves
    fake_he_res = {
        "horizon_evaluated": 6, "n_windows": 6, "min_windows_required": 3, "overlap_pct": 0.0,
        "per_model_metrics": {
            "exponential_smoothing": {
                "agg_ratio_naive": 0.97, "agg_ratio_snaive": 0.90, "picp_95": 88.0,
                "ratio_std": 0.12, "n_beats_naive": 4, "n_eval_points": 36,
            }
        },
    }
    q_res = evaluate_model_qualification(
        clean_prep, "exponential_smoothing", fake_art_robust, pd.DataFrame(),
        horizon=6, n_test=12, reconstructed_pct=0.0, horizon_eval=fake_he_res,
    )
    assert q_res["operational_status"] == "Prévision évaluée avec réserves"
    assert q_res["is_operationally_qualified"] is True
    assert q_res["operational_status"] in QUALIFICATION_STATUSES

    # Vérifier aussi que l'IPC Transport à H=60 (1 seule fenêtre) n'est JAMAIS qualifié
    ev_ipc_60 = run_horizon_rolling_origin_evaluation(prep_ipc, horizon=60, selected_models=["naive", "sarima"])
    q_ipc_60 = evaluate_model_qualification(
        prep_ipc, "sarima", pipe_ipc["models"]["sarima"], pipe_ipc["comparison_df"],
        horizon=60, n_test=12, reconstructed_pct=0.0, horizon_eval=ev_ipc_60,
    )
    assert q_ipc_60["is_operationally_qualified"] is False


# =============================================================================
# 4. PHASE 7 & PHASE 8 : PERTURBATION FUTURE (ZÉRO FUITE) & INTERVALLES CONFORMES
# =============================================================================


def test_future_perturbation_zero_temporal_leakage_across_origins() -> None:
    """
    Modifier artificiellement les observations futures APRÈS une origine ne doit modifier
    strictement ni les prévisions, ni les hyperparamètres, ni les intervalles, ni le choix
    du modèle automatique produits aux origines antérieures.
    """
    n = 72
    dates = pd.Series(pd.date_range("2018-01-01", periods=n, freq="MS"))
    t = np.arange(n, dtype=float)
    y_base = 100.0 + 0.6 * t + 14.0 * np.sin(2.0 * np.pi * t / 12.0) + 0.5 * np.cos(2.0 * np.pi * t / 6.0)
    y_pert = y_base.copy()
    # Perturbation massive des 12 derniers mois (postérieurs aux origines antérieures à index 60)
    y_pert[60:] = y_pert[60:] * 10.0 + 5000.0

    def _make_prep(vals: np.ndarray) -> PreparedForecastSeries:
        return PreparedForecastSeries(
            indicator_key="ipc_transport", indicator_label="Perturb", unit="u", stock_or_flow="indice",
            segment="Test", zone="Test", frequency="MS",
            series_df=pd.DataFrame({"date": dates, "value": vals, "event": ""}),
            exog_df=pd.DataFrame(), n_observed=n, n_raw_observed=n, completeness_pct=100.0, max_gap=0,
            is_eligible=True, eligible_models=["naive", "seasonal_naive", "moving_average", "exponential_smoothing", "holt_winters"],
            reliability={"official_pct": 100.0}, seasonality_audit={"reconstructed_pct": 0.0},
        )

    models_test = ["naive", "seasonal_naive", "moving_average", "exponential_smoothing", "holt_winters"]
    ev_a = run_horizon_rolling_origin_evaluation(_make_prep(y_base), horizon=6, selected_models=models_test, max_origins=6)
    ev_b = run_horizon_rolling_origin_evaluation(_make_prep(y_pert), horizon=6, selected_models=models_test, max_origins=6)

    # Les fenêtres dont la date de fin Test est STRICTEMENT < 2023-01 (index 60) doivent être BIT-FOR-BIT identiques !
    wa = ev_a["windows_by_model_df"]
    wb = ev_b["windows_by_model_df"]
    past_mask_a = wa["Origine (Fin Train)"] <= "2022-06"
    past_mask_b = wb["Origine (Fin Train)"] <= "2022-06"
    sub_a = wa[past_mask_a].reset_index(drop=True)
    sub_b = wb[past_mask_b].reset_index(drop=True)
    assert len(sub_a) >= 10
    assert len(sub_a) == len(sub_b)
    for col in ("MAE", "RMSE", "Biais moyen", "Couv. IC 80 %", "Couv. IC 95 %", "Larg. IC 80 %", "Larg. IC 95 %", "Est_Selection_Auto"):
        pd.testing.assert_series_equal(sub_a[col], sub_b[col], check_exact=False, atol=1e-9)


def test_conformal_prediction_intervals_calibration_and_heuristic_fallback(full_df: pd.DataFrame) -> None:
    """Vérifie la calibration conforme pré-test (n_cal >= 18), le repli heuristique (n_cal < 12) et le cas non calibrable."""
    rng = np.random.default_rng(7)
    preds = np.full(6, 100.0)
    cal_r = rng.normal(0.0, 3.0, size=24)
    cal_h = np.tile(np.arange(1, 7, dtype=float), 4)

    # 1. Calibration conforme empirique (n_cal = 24 >= 18)
    pis_conf = compute_prediction_intervals(preds, sigma_1=2.0, model_key="moving_average", calibration_residuals=cal_r, calibration_horizons=cal_h)
    meta_c = pis_conf["interval_meta"]
    assert meta_c["calibration_sample_size"] == 24
    assert meta_c["is_empirically_calibrated_80"] is True
    assert meta_c["is_empirically_calibrated_95"] is True
    assert "conforme" in meta_c["method_95"].lower()
    assert (pis_conf["lower_95"] <= pis_conf["lower_80"]).all()
    assert (pis_conf["upper_80"] <= pis_conf["upper_95"]).all()

    # 2. Repli heuristique explicite (n_cal = 6 < 12)
    pis_heur = compute_prediction_intervals(preds, sigma_1=2.0, model_key="moving_average", calibration_residuals=cal_r[:6], calibration_horizons=cal_h[:6])
    assert pis_heur["interval_meta"]["is_empirically_calibrated_80"] is False
    assert pis_heur["interval_meta"]["is_empirically_calibrated_95"] is False
    assert "heuristique" in pis_heur["interval_meta"]["method_95"].lower()
    assert MIN_CONFORMAL_CAL_80 == 12 and MIN_CONFORMAL_CAL_95 == 18

    # 3. Non calibrable (sigma_1 = 0 et aucun résidu)
    pis_nc = compute_prediction_intervals(preds, sigma_1=0.0, model_key="naive")
    assert "non calibrable" in pis_nc["interval_meta"]["method_95"].lower()

    # 4. Amélioration réelle de la couverture 95 % sur IPC Transport (H=6 et H=12)
    prep_ipc = prepare_forecast_series(full_df, "ipc_transport", "Contexte_Economique_IPC", "Casablanca", frequency="MS")
    ev12 = run_horizon_rolling_origin_evaluation(prep_ipc, horizon=12, selected_models=["naive", "moving_average", "exponential_smoothing"])
    assert ev12["per_model_metrics"]["moving_average"]["picp_95"] >= 85.0
    assert not ev12["interval_validation_df"].empty


# =============================================================================
# 5. PHASE 9 & PHASE 11 : REPRODUCTIBILITÉ, CACHE, EXPORTS & APPTEST PAGE 07
# =============================================================================


def test_reproducibility_cache_coherence_exports_and_page07_apptest(full_df: pd.DataFrame) -> None:
    """Vérifie reproductibilité déterministe, changement manuel de modèle, cache par horizon, exports CSV et Page 07."""
    # 1. Reproductibilité déterministe (deux exécutions identiques -> résultat identique)
    prep = prepare_forecast_series(full_df, "ipc_transport", "Contexte_Economique_IPC", "Casablanca", frequency="MS")
    e1 = run_horizon_rolling_origin_evaluation(prep, horizon=6, selected_models=["naive", "moving_average"])
    e2 = run_horizon_rolling_origin_evaluation(prep, horizon=6, selected_models=["naive", "moving_average"])
    pd.testing.assert_frame_equal(e1["per_model_summary_df"], e2["per_model_summary_df"])

    # 2. Export CSV UTF-8 BOM roundtrip des tables de benchmark et d'intervalles
    for tbl in (e1["per_model_summary_df"], e1["windows_by_model_df"], e1["interval_validation_df"]):
        raw_csv_bytes = tbl.to_csv(index=False).encode("utf-8-sig")
        assert raw_csv_bytes.startswith(b"\xef\xbb\xbf")
        reloaded = pd.read_csv(io.BytesIO(raw_csv_bytes), encoding="utf-8-sig")
        assert len(reloaded) == len(tbl)

    # 3. Cohérence du cache Page 07 selon l'horizon (H=3 vs H=12 doivent renvoyer des évaluations distinctes)
    import pages.forecasting as pfc

    c3 = pfc._cached_horizon_eval(
        full_df, "fp_test", "ipc_transport", "Contexte_Economique_IPC", "Casablanca",
        "MS", "all_observations", 3, ("naive", "moving_average"), True,
    )
    c12 = pfc._cached_horizon_eval(
        full_df, "fp_test", "ipc_transport", "Contexte_Economique_IPC", "Casablanca",
        "MS", "all_observations", 12, ("naive", "moving_average"), True,
    )
    assert c3["horizon_evaluated"] == 3 and c12["horizon_evaluated"] == 12
    assert c3["per_model_metrics"]["moving_average"]["agg_ratio_naive"] != c12["per_model_metrics"]["moving_average"]["agg_ratio_naive"]

    # 4. Streamlit AppTest Page 07 : changement manuel de modèle actualise bien le rendu sans exception
    at = AppTest.from_file(str(ROOT / "pages" / "forecasting.py"), default_timeout=60)
    at.session_state["_mi_full_df"] = full_df
    at.session_state["_mi_filtered_df"] = full_df
    at.run()
    assert not at.exception
    html_init = " ".join(str(el.value) for el in at.get("html"))
    assert "Horizon demandé" in html_init
    assert "12 mois" in html_init
    assert "Calibration conforme pré-test" in html_init

    # Basculer manuellement sur SARIMA et vérifier que la page se met à jour proprement
    sb_key = "fc_interactive_model_ipc_transport_casa_MS_all_observations_12"
    at.selectbox(key=sb_key).set_value("sarima").run()
    assert not at.exception
    html_sar = " ".join(str(el.value) for el in at.get("html"))
    assert "SARIMA" in html_sar
    assert html_sar != html_init

    # 5. Intégrité SHA-256 du CSV brut préservée
    actual_sha = hashlib.sha256(DATA_FILE.read_bytes().replace(b"\r\n", b"\n")).hexdigest().lower()
    assert actual_sha == CONSOLIDATED_CSV_SHA256_LF
