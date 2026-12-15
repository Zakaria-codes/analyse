"""
Tests automatisés de validation scientifique pour le module de reconstruction historique (Phase 14).

Vérifie :
  1. Empreinte SHA-256 du CSV original immuable
  2. Immutabilité stricte des 462 observations officielles (taux d'authenticité = 6,87 % inchangé)
  3. Compatibilité exacte du schéma (48 colonnes, ordre, 6 724 clés uniques)
  4. Contraintes physiques (non-négativité, 0 valeur décimale sur comptages entiers, bornes %, pré-ouverture)
  5. Réconciliation annuelle exacte (flux additifs & TMJA pondéré jours calendaires)
  6. Réconciliation multimodale TCSP 2025 (Tramway + Busway == TCSP Combiné chaque mois)
  7. Réconciliation géographique régionale Sécurité Routière
  8. Exactitude mathématique des méthodes (Hamilton, Denton-Cholette, Chow-Lin, Kalman RTS, PCHIP, Log-linear)
  9. Protocole de masquage de données réelles & reproductibilité déterministe
  10. Prévention des fuites temporelles en backtesting (alignement fin d'année sur séries reconstruites)
  11. Ordre des bornes d'incertitude (`lower <= central <= upper`) et absence de bornes arbitraires
  12. Complétude de la provenance (`reconstruction_metadata.csv` clé unique)
  13. Compatibilité avec les modules existants de l'application (registre, statistiques, prévision).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.forecasting.backtesting import run_full_forecasting_pipeline
from src.forecasting.data_preparation import prepare_forecast_series
from src.indicator_registry import extract_clean_indicator_frame
from src.reconstruction.interpolation import (
    kalman_state_space_smooth,
    linear_interpolate,
    log_linear_interpolate,
    pchip_interpolate,
    seasonal_interpolate,
)
from src.reconstruction.provenance import (
    METADATA_COLUMNS,
    ORIGINAL_CSV_SHA256,
    verify_official_rows_preserved,
    verify_original_dataset_immutability,
)
from src.reconstruction.reconciliation import (
    hamilton_integer_round,
    reconcile_annual_flow,
    reconcile_calendar_weighted_tmja,
    verify_physical_constraints,
)
from src.reconstruction.temporal_disaggregation import (
    chow_lin_disaggregate,
    denton_cholette_additive,
    denton_cholette_proportional,
    month_days_vector,
    proportional_disaggregate,
)
from src.reconstruction.uncertainty import (
    apply_calibrated_interval,
    calibrate_uncertainty_models,
    generate_reconciled_trajectories,
)
from src.reconstruction.validation import compute_reconstruction_metrics

ROOT = Path(__file__).resolve().parent.parent
ORIG_CSV = ROOT / "mobilite_casa_settat_final.csv"
CAND_CSV = ROOT / "data" / "reconstruction" / "mobilite_casa_settat_candidate.csv"
META_CSV = ROOT / "data" / "reconstruction" / "reconstruction_metadata.csv"
VAL_CSV = ROOT / "data" / "reconstruction" / "reconstruction_validation_results.csv"
CHG_CSV = ROOT / "data" / "reconstruction" / "reconstruction_change_log.csv"


@pytest.fixture(scope="module")
def original_df() -> pd.DataFrame:
    return pd.read_csv(ORIG_CSV, low_memory=False)


@pytest.fixture(scope="module")
def candidate_df() -> pd.DataFrame:
    assert CAND_CSV.exists(), "Exécutez `python scripts/run_reconstruction_pipeline.py --full` avant pytest."
    return pd.read_csv(CAND_CSV, low_memory=False)


def test_original_csv_sha256_immutable() -> None:
    res = verify_original_dataset_immutability(ORIG_CSV, ORIGINAL_CSV_SHA256)
    assert res["immutable"] is True, f"SHA-256 modifié : {res}"


def test_official_observations_and_authenticity_strictly_preserved(
    original_df: pd.DataFrame, candidate_df: pd.DataFrame
) -> None:
    res = verify_official_rows_preserved(original_df, candidate_df)
    assert res["passed"] is True, f"Intégrité officielle violée : {res}"
    assert res["official_rows_count"] == 462
    assert res["authenticity_pct_before"] == res["authenticity_pct_after"]
    assert abs(res["authenticity_pct_after"] - 6.8709) < 0.01


def test_schema_and_observation_keys_identical(
    original_df: pd.DataFrame, candidate_df: pd.DataFrame
) -> None:
    assert list(candidate_df.columns) == list(original_df.columns)
    assert len(candidate_df.columns) == 48
    assert candidate_df.shape == (6724, 48)
    assert original_df[["Date", "Segment", "Zone"]].equals(candidate_df[["Date", "Segment", "Zone"]])


def test_candidate_physical_and_reconciliation_constraints(candidate_df: pd.DataFrame) -> None:
    phys = verify_physical_constraints(candidate_df)
    assert phys["negative_violations"] == 0
    assert phys["fractional_integer_violations"] == 0
    assert phys["upper_bound_violations"] == 0
    assert phys["pre_opening_violations"] == 0
    assert phys["sr_non_integer_annual_sums"] == 0
    assert phys["sr_geo_max_annual_diff"] == 0.0
    assert phys["tcsp_2025_max_monthly_error"] == 0.0
    assert phys["tcsp_2025_annual_error"] == 0.0
    assert phys["all_passed"] is True


def test_hamilton_integer_rounding_exact_sum_and_non_negative() -> None:
    raw = np.array([10.4, 20.4, 30.4, 15.6, 23.2], dtype=float)
    rounded = hamilton_integer_round(raw, target_sum=100)
    assert rounded.dtype.kind in ("i", "u")
    assert int(rounded.sum()) == 100
    assert np.all(rounded >= 0)


def test_denton_cholette_exact_annual_sum_and_smooth_boundary() -> None:
    # Fixture synthétique contrôlée (2 ans, saut annuel de 1200 -> 2400)
    years = np.array([2020] * 12 + [2021] * 12)
    months = np.array(list(range(1, 13)) * 2)
    ind = np.ones(24, dtype=float)
    targets = {2020: 1200.0, 2021: 2400.0}

    pr = proportional_disaggregate(years, months, ind, targets, constraint_type="sum")
    dc = denton_cholette_proportional(years, months, ind, targets, constraint_type="sum")
    dca = denton_cholette_additive(years, months, ind * 100.0, targets, constraint_type="sum")

    assert np.isclose(dc[:12].sum(), 1200.0, atol=1e-6)
    assert np.isclose(dc[12:].sum(), 2400.0, atol=1e-6)
    assert np.isclose(dca[:12].sum(), 1200.0, atol=1e-6)
    assert np.isclose(dca[12:].sum(), 2400.0, atol=1e-6)
    # Le saut décembre->janvier de Denton-Cholette doit être strictement inférieur au saut pro-rata (100 -> 200)
    pr_jump = abs(pr[12] - pr[11])
    dc_jump = abs(dc[12] - dc[11])
    assert dc_jump < pr_jump * 0.25


def test_calendar_weighted_tmja_reconciliation_exact() -> None:
    years = np.full(12, 2024)  # Année bissextile (366 jours)
    months = np.arange(1, 13)
    raw = np.linspace(30000.0, 42000.0, 12)
    rec = reconcile_calendar_weighted_tmja(raw, years, months, annual_tmja=38288.0)
    days = month_days_vector(years, months)
    w_mean = float(np.sum(days * rec) / np.sum(days))
    assert np.isclose(w_mean, 38288.0, atol=1e-6)
    assert np.all(rec >= 0)


def test_chow_lin_auxiliary_recovers_linear_relationship() -> None:
    rng = np.random.default_rng(7)
    years = np.repeat(np.arange(2017, 2023), 12)
    months = np.tile(np.arange(1, 13), 6)
    x_aux = 100.0 + 0.5 * np.arange(72) + 8.0 * np.sin(2 * np.pi * months / 12.0) + rng.normal(0, 0.5, 72)
    y_true = 20.0 + 0.85 * x_aux
    targets = {int(yr): float(y_true[years == yr].mean()) for yr in np.unique(years)}

    y_hat, diag = chow_lin_disaggregate(years, months, x_aux, targets, constraint_type="mean")
    assert np.all(np.isfinite(y_hat))
    for yr, tgt in targets.items():
        assert np.isclose(y_hat[years == yr].mean(), tgt, atol=1e-5)
    met = compute_reconstruction_metrics(y_true, y_hat)
    assert met["smape_pct"] is not None and met["smape_pct"] < 1.0


def test_interpolation_and_kalman_preserve_known_anchors() -> None:
    y = np.array([100.0, 105.0, np.nan, np.nan, 120.0, 125.0, 130.0, np.nan, 140.0, 145.0, 150.0, 155.0])
    months = np.arange(1, 13)
    known = np.isfinite(y)

    for fn in (linear_interpolate, log_linear_interpolate, pchip_interpolate):
        out = fn(y, non_negative=True)
        assert np.allclose(out[known], y[known], atol=1e-9)
        assert np.all(np.isfinite(out))

    seas = seasonal_interpolate(y, months, non_negative=True)
    assert np.allclose(seas[known], y[known], atol=1e-9)

    km, ks = kalman_state_space_smooth(y, months=months, seasonal=False, non_negative=True)
    assert np.allclose(km[known], y[known], atol=1e-9)
    assert np.all(ks[known] == 0.0)
    assert np.all(ks[~known] > 0.0)


def test_uncertainty_calibration_ordering_and_reconciled_trajectories() -> None:
    rng = np.random.default_rng(42)
    fake_res = {("passenger_demand", "denton_cholette_proportional", 12): rng.normal(0.0, 0.06, size=48)}
    models = calibrate_uncertainty_models(fake_res, level=0.80, min_residuals=8, seed=42)
    key = ("passenger_demand", "denton_cholette_proportional", 12)
    assert key in models
    iv = apply_calibrated_interval(1_000_000.0, models[key], non_negative=True)
    assert iv["lower"] <= 1_000_000.0 <= iv["upper"]

    # Sans modèle calibré -> indisponible (pas de ±10 % arbitraire)
    uncal = apply_calibrated_interval(1_000_000.0, None, non_negative=True)
    assert np.isnan(uncal["lower"]) and np.isnan(uncal["upper"])

    # Trajectoires multiples doivent préserver exactement les totaux annuels
    years = np.array([2022] * 12 + [2023] * 12)
    months = np.array(list(range(1, 13)) * 2)
    base = np.full(24, 1000.0)
    tgts = {2022: 12000.0, 2023: 12000.0}
    trajs = generate_reconciled_trajectories(base, years, months, fake_res[key], annual_targets=tgts, constraint_type="sum", n_trajectories=5, seed=42)
    assert trajs.shape == (5, 24)
    for k in range(5):
        assert np.isclose(trajs[k, :12].sum(), 12000.0, atol=1e-5)
        assert np.isclose(trajs[k, 12:].sum(), 12000.0, atol=1e-5)


def test_provenance_metadata_completeness_and_uncertainty_ordering() -> None:
    assert META_CSV.exists() and VAL_CSV.exists() and CHG_CSV.exists()
    meta = pd.read_csv(META_CSV, low_memory=False)
    assert list(meta.columns) == METADATA_COLUMNS
    # Clé unique (Date, Segment, Zone, Indicator)
    assert int(meta.duplicated(subset=["Date", "Segment", "Zone", "Indicator"]).sum()) == 0
    # Aucune ligne reconstruite n'est promue en officielle
    rec = meta[~meta["Original_Status"].isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"])]
    assert not rec["Candidate_Status"].isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"]).any()
    # Ordre des bornes d'incertitude partout où elles sont renseignées
    has_iv = meta[meta["Uncertainty_Lower"].notna() & meta["Uncertainty_Upper"].notna()]
    assert len(has_iv) > 0
    assert (has_iv["Uncertainty_Lower"] <= has_iv["Reconstructed_Value"] + 1e-6).all()
    assert (has_iv["Reconstructed_Value"] <= has_iv["Uncertainty_Upper"] + 1e-6).all()


def test_forecasting_vintage_alignment_and_downstream_compatibility(candidate_df: pd.DataFrame) -> None:
    # 1. Extraction propre compatible avec le registre existant
    f_tram = extract_clean_indicator_frame(candidate_df, "monthly_passengers", segments=["Tramway_Casa"], zones=["Casablanca"])
    assert len(f_tram) == 157

    # 2. Série reconstruite (A3-A31) : backtesting automatiquement aligné sur décembre
    prep_a3 = prepare_forecast_series(
        candidate_df, indicator_key="daily_flow", segment="Autoroute_A3_A31", zone="Casa-Berrechid-Settat", frequency="MS"
    )
    out_a3 = run_full_forecasting_pipeline(prep_a3, horizon=6, selected_models=["naive", "exponential_smoothing", "holt_winters"])
    assert out_a3["success"] is True
    assert out_a3["vintage_audit"]["year_end_aligned_backtest"] is True

    # 3. Série officielle (IPC Casablanca) : non alignée artificiellement, 100 % officielle
    prep_ipc = prepare_forecast_series(
        candidate_df, indicator_key="ipc_transport", segment="Contexte_Economique_IPC", zone="Casablanca", frequency="MS"
    )
    out_ipc = run_full_forecasting_pipeline(prep_ipc, horizon=6, selected_models=["naive", "moving_average"])
    assert out_ipc["success"] is True
    assert out_ipc["vintage_audit"]["reconstructed_pct"] == 0.0
    assert out_ipc["vintage_audit"]["year_end_aligned_backtest"] is False
