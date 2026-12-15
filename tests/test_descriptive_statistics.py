"""Tests automatisés pour le moteur de statistiques descriptives."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.descriptive_statistics import (
    compute_descriptive_summary,
    compute_ecdf,
    compute_group_comparison,
    compute_indicator_descriptive_profile,
    compute_kde_curve,
)

DATA_PATH = Path(__file__).resolve().parents[1] / "mobilite_casa_settat_final.csv"


def test_controlled_descriptive_accuracy() -> None:
    data = pd.Series([10.0, 20.0, 20.0, 30.0, 40.0, np.nan, np.inf])
    res = compute_descriptive_summary(data, stock_or_flow="flux", unit="voyageurs")

    assert res["n_valid"] == 5
    assert res["n_missing"] == 2
    assert res["mean"] == pytest.approx(24.0)
    assert res["median"] == pytest.approx(20.0)
    assert res["mode"] == pytest.approx(20.0)
    assert res["min"] == pytest.approx(10.0)
    assert res["max"] == pytest.approx(40.0)
    assert res["range"] == pytest.approx(30.0)
    assert res["variance"] == pytest.approx(130.0)
    assert res["std"] == pytest.approx(np.sqrt(130.0))
    assert res["q1"] == pytest.approx(20.0)
    assert res["q3"] == pytest.approx(30.0)
    assert res["iqr"] == pytest.approx(10.0)
    assert res["mad"] == pytest.approx(10.0)
    assert res["cv_pct"] == pytest.approx((np.sqrt(130.0) / 24.0) * 100.0)
    assert res["ci_low"] < res["mean"] < res["ci_high"]


def test_weighted_mean_and_negative_cv_guard() -> None:
    vals = pd.Series([-10.0, 0.0, 20.0, 30.0])
    weights = pd.Series([1.0, 1.0, 2.0, 6.0])
    res = compute_descriptive_summary(vals, weights=weights)
    # Weighted mean = (-10*1 + 0*1 + 20*2 + 30*6) / 10 = 21.0
    assert res["weighted_mean"] == pytest.approx(21.0)
    assert res["cv_pct"] is None  # désactivé en présence de valeurs négatives


def test_constant_and_empty_series_handling() -> None:
    const_res = compute_descriptive_summary(pd.Series([26.67] * 12))
    assert const_res["is_constant"] is True
    assert const_res["std"] == 0.0
    assert const_res["skewness"] is None
    assert const_res["cv_pct"] is None

    empty_res = compute_descriptive_summary(pd.Series([np.nan, np.nan]))
    assert empty_res["n_valid"] == 0
    assert empty_res["mean"] is None


def test_ecdf_and_kde() -> None:
    rng = np.random.default_rng(7)
    s = pd.Series(rng.normal(100, 15, size=80))
    ecdf = compute_ecdf(s)
    assert len(ecdf) == 80
    assert ecdf["ecdf"].iloc[-1] == pytest.approx(1.0)
    kde = compute_kde_curve(s)
    assert len(kde) == 160
    assert (kde["density"] >= 0).all()


def test_group_comparison_on_real_dataset() -> None:
    df = pd.read_csv(DATA_PATH)
    prof = compute_indicator_descriptive_profile(df, "monthly_passengers", reliability_mode="all_observations")
    comp = compute_group_comparison(prof["data"], "monthly_passengers", group_by="Segment")
    assert not comp.empty
    assert "TCSP_Casa_Combine" not in comp["Groupe"].values
    assert "Part officielle (%)" in comp.columns
