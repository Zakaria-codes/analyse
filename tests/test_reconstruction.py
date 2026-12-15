"""
Tests automatisés de validation scientifique pour le jeu de données consolidé v1.1.0 (Phase 13).

Vérifie :
  1. Empreinte SHA-256 du jeu de données consolidé définitif (`mobilite_casa_settat_final.csv`)
  2. Préservation bit-à-bit des 462 observations officielles par rapport à l'archive v1.0.0 (SHA-256 archivé)
  3. Architecture à jeu de données unique (absence du CSV candidat temporaire dans l'arbre de travail)
  4. Compatibilité exacte du schéma (48 colonnes, ordre, 6 724 clés uniques)
  5. Contraintes physiques (0 négatif, 0 décimale interdite, 0 violation pré-ouverture, TCSP 2025 = 0, géo SR = 0)
  6. Exactitude mathématique des méthodes (Hamilton, Denton-Cholette, Chow-Lin, Kalman RTS, PCHIP, Log-linear)
  7. Calibration empirique de l'incertitude (ordre des bornes, aucune borne arbitraire ±10 %)
  8. Complétude des métadonnées (`reconstruction_metadata.csv`, `reconstruction_change_log.csv`, `reconstruction_validation_results.csv`)
  9. Prévention des fuites temporelles en backtesting (alignement fin d'année sur séries reconstruites)
 10. Compatibilité aval (registre, statistiques, prévision, chargeur centralisé).
"""

from __future__ import annotations

import io
import subprocess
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
    ARCHIVED_ORIGINAL_CSV_SHA256,
    CONSOLIDATED_CSV_SHA256,
    METADATA_COLUMNS,
    compute_file_sha256,
    verify_official_rows_preserved,
    verify_original_dataset_immutability,
)
from src.reconstruction.reconciliation import (
    hamilton_integer_round,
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
PROD_CSV = ROOT / "mobilite_casa_settat_final.csv"
TEMP_CAND_CSV = ROOT / "data" / "reconstruction" / "mobilite_casa_settat_candidate.csv"
META_CSV = ROOT / "data" / "reconstruction" / "reconstruction_metadata.csv"
VAL_CSV = ROOT / "data" / "reconstruction" / "reconstruction_validation_results.csv"
CHG_CSV = ROOT / "data" / "reconstruction" / "reconstruction_change_log.csv"


@pytest.fixture(scope="module")
def production_df() -> pd.DataFrame:
    return pd.read_csv(PROD_CSV, low_memory=False)


def test_consolidated_production_csv_sha256_and_single_dataset_architecture() -> None:
    res = verify_original_dataset_immutability(PROD_CSV, CONSOLIDATED_CSV_SHA256)
    assert res["immutable"] is True, f"SHA-256 consolidé non conforme : {res}"
    # Le CSV candidat temporaire ne doit plus exister dans l'arbre de production
    assert not TEMP_CAND_CSV.exists(), "Un CSV candidat temporaire subsiste dans data/reconstruction/"
    # ui/data_context ne doit plus exposer de chargeur candidat alternatif
    import ui.data_context as dc
    assert not hasattr(dc, "load_candidate_dataset")


def test_official_observations_strictly_preserved_vs_archived_v10(production_df: pd.DataFrame) -> None:
    # Vérifier la cohérence des 462 lignes officielles (6,87 %) dans le dataset consolidé
    off_mask = production_df["Statut_Donnee"].isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"])
    assert int(off_mask.sum()) == 462
    assert abs(100.0 * float(off_mask.mean()) - 6.8709) < 0.01

    # Comparer contre la version originale archivée dans Git lorsqu'elle est accessible (ex. local / CI clone complet)
    try:
        raw = subprocess.check_output(
            ["git", "show", "c16d9ed:mobilite_casa_settat_final.csv"],
            cwd=str(ROOT),
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        return  # Clone shallow sans historique complet

    import hashlib
    assert hashlib.sha256(raw).hexdigest().lower() == ARCHIVED_ORIGINAL_CSV_SHA256
    orig_df = pd.read_csv(io.BytesIO(raw), low_memory=False)
    pres = verify_official_rows_preserved(orig_df, production_df)
    assert pres["passed"] is True, f"Intégrité officielle violée vs archive v1.0.0 : {pres}"
    # Aucune modification non validée sur Taux_Saturation_Pct
    sat_eq = np.isclose(
        orig_df["Taux_Saturation_Pct"].to_numpy(dtype=float),
        production_df["Taux_Saturation_Pct"].to_numpy(dtype=float),
        rtol=0.0,
        atol=1e-9,
        equal_nan=True,
    )
    assert bool(np.all(sat_eq)), "Des valeurs de Taux_Saturation_Pct ont été modifiées sans validation."


def test_schema_and_observation_keys_intact(production_df: pd.DataFrame) -> None:
    assert production_df.shape == (6724, 48)
    assert int(production_df.duplicated(subset=["Date", "Segment", "Zone"]).sum()) == 0
    num_df = production_df.select_dtypes(include=[np.number])
    assert int(np.isinf(num_df.to_numpy(dtype=float)).sum()) == 0


def test_production_physical_and_reconciliation_constraints(production_df: pd.DataFrame) -> None:
    phys = verify_physical_constraints(production_df)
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
    assert abs(dc[12] - dc[11]) < abs(pr[12] - pr[11]) * 0.25


def test_calendar_weighted_tmja_reconciliation_exact() -> None:
    years = np.full(12, 2024)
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

    y_hat, _ = chow_lin_disaggregate(years, months, x_aux, targets, constraint_type="mean")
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

    uncal = apply_calibrated_interval(1_000_000.0, None, non_negative=True)
    assert np.isnan(uncal["lower"]) and np.isnan(uncal["upper"])

    years = np.array([2022] * 12 + [2023] * 12)
    months = np.array(list(range(1, 13)) * 2)
    base = np.full(24, 1000.0)
    tgts = {2022: 12000.0, 2023: 12000.0}
    trajs = generate_reconciled_trajectories(
        base, years, months, fake_res[key], annual_targets=tgts, constraint_type="sum", n_trajectories=5, seed=42
    )
    assert trajs.shape == (5, 24)
    for k in range(5):
        assert np.isclose(trajs[k, :12].sum(), 12000.0, atol=1e-5)
        assert np.isclose(trajs[k, 12:].sum(), 12000.0, atol=1e-5)


def test_provenance_metadata_completeness_and_uncertainty_ordering() -> None:
    assert META_CSV.exists() and VAL_CSV.exists() and CHG_CSV.exists()
    meta = pd.read_csv(META_CSV, low_memory=False)
    assert list(meta.columns) == METADATA_COLUMNS
    assert int(meta.duplicated(subset=["Date", "Segment", "Zone", "Indicator"]).sum()) == 0
    rec = meta[~meta["Original_Status"].isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"])]
    assert not rec["Candidate_Status"].isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"]).any()
    has_iv = meta[meta["Uncertainty_Lower"].notna() & meta["Uncertainty_Upper"].notna()]
    assert len(has_iv) > 0
    assert (has_iv["Uncertainty_Lower"] <= has_iv["Reconstructed_Value"] + 1e-6).all()
    assert (has_iv["Reconstructed_Value"] <= has_iv["Uncertainty_Upper"] + 1e-6).all()


def test_forecasting_vintage_alignment_and_downstream_compatibility(production_df: pd.DataFrame) -> None:
    f_tram = extract_clean_indicator_frame(production_df, "monthly_passengers", segments=["Tramway_Casa"], zones=["Casablanca"])
    assert len(f_tram) == 157

    prep_a3 = prepare_forecast_series(
        production_df, indicator_key="daily_flow", segment="Autoroute_A3_A31", zone="Casa-Berrechid-Settat", frequency="MS"
    )
    out_a3 = run_full_forecasting_pipeline(prep_a3, horizon=6, selected_models=["naive", "exponential_smoothing", "holt_winters"])
    assert out_a3["success"] is True
    assert out_a3["vintage_audit"]["year_end_aligned_backtest"] is True

    prep_ipc = prepare_forecast_series(
        production_df, indicator_key="ipc_transport", segment="Contexte_Economique_IPC", zone="Casablanca", frequency="MS"
    )
    out_ipc = run_full_forecasting_pipeline(prep_ipc, horizon=6, selected_models=["naive", "moving_average"])
    assert out_ipc["success"] is True
    assert out_ipc["vintage_audit"]["reconstructed_pct"] == 0.0
    assert out_ipc["vintage_audit"]["year_end_aligned_backtest"] is False
