"""Numerical and calendar edge cases for time-series analysis."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.time_series_analysis import (
    _loess_1d,
    _moving_avg_centered,
    _pure_classical_decompose,
    _pure_stl_decompose,
    compute_acf_pacf,
    compute_decomposition,
    compute_rolling_correlation,
    compute_time_series_metrics,
    detect_structural_breaks,
    prepare_regular_time_series,
)


def _clean_frame(
    dates: pd.DatetimeIndex,
    values: list[float],
    segment: str = "Autoroute_A3_A31",
    zone: str = "Casa-Berrechid-Settat",
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "_date": dates,
            "_value": values,
            "Segment": segment,
            "Zone": zone,
            "Statut_Donnee": ["Reelle_Officielle"] * len(dates),
            "Methode_Estimation": ["Comptage direct"] * len(dates),
            "Source_Reference": ["Source de test"] * len(dates),
            "Evenement_Reel_Verifie": ["Travaux" if i == 2 else None for i in range(len(dates))],
        }
    )


def test_annual_daily_flow_is_calendar_weighted_and_partial_year_is_flagged() -> None:
    dates = pd.date_range("2020-01-01", periods=13, freq="MS")
    values = [10.0] * 11 + [20.0, 30.0]
    clean = _clean_frame(dates, values)

    all_years = prepare_regular_time_series(clean, "daily_flow", frequency="YS")
    series = all_years["series_df"].set_index(all_years["series_df"]["date"].dt.year)

    expected_2020 = (10.0 * 335 + 20.0 * 31) / 366
    assert series.loc[2020, "value"] == pytest.approx(expected_2020)
    assert series.loc[2021, "value"] == 30.0
    assert all_years["incomplete_years"] == [2021]
    assert "2021 (1 mois)" in " ".join(all_years["warnings"])
    assert "Travaux" in series.loc[2020, "event"]

    complete_only = prepare_regular_time_series(clean, "daily_flow", frequency="YS", exclude_incomplete_years=True)
    assert complete_only["series_df"]["date"].dt.year.tolist() == [2020]
    assert complete_only["series_df"]["value"].iloc[0] == pytest.approx(expected_2020)


def test_regular_series_reports_invalid_inputs_unit_conflicts_and_calendar_gaps() -> None:
    assert prepare_regular_time_series(pd.DataFrame(), "daily_flow")["n_observed"] == 0
    invalid_frame = _clean_frame(pd.date_range("2020-01-01", periods=1, freq="MS"), [1.0]).drop(
        columns=["_date", "_value"]
    )
    invalid = prepare_regular_time_series(invalid_frame, "daily_flow")
    assert invalid["n_observed"] == 0
    assert "Aucune observation" in invalid["warnings"][0]

    dates = pd.date_range("2022-01-01", periods=2, freq="MS")
    mixed = pd.concat(
        [
            _clean_frame(dates, [10.0, 11.0], segment="Tramway_Casa", zone="Casablanca"),
            _clean_frame(dates, [100.0, 110.0], segment="Autoroute_A3_A31"),
        ],
        ignore_index=True,
    )
    conflict = prepare_regular_time_series(mixed, "daily_flow")
    assert conflict["unit_conflict"] is True
    assert "Unités hétérogènes" in conflict["warnings"][0]

    sparse_dates = pd.DatetimeIndex(["2020-01-01", "2020-03-01"])
    sparse = prepare_regular_time_series(_clean_frame(sparse_dates, [10.0, 12.0]), "daily_flow")
    assert sparse["missing_periods"] == 1
    assert sparse["completeness_pct"] == 66.7
    assert sparse["series_df"]["value"].isna().sum() == 1


def test_stock_aggregation_sums_disjoint_provinces_but_refuses_mixed_segments() -> None:
    date = pd.DatetimeIndex(["2020-12-01"])
    provinces = pd.concat(
        [
            _clean_frame(date, [100.0], segment="Contexte_Demographique", zone="Settat"),
            _clean_frame(date, [200.0], segment="Contexte_Demographique", zone="Berrechid"),
        ],
        ignore_index=True,
    )
    additive = prepare_regular_time_series(provinces, "population", frequency="YS")
    assert additive["series_df"]["value"].iloc[0] == 300.0

    mixed_segments = pd.concat(
        [
            _clean_frame(date, [100.0], segment="Contexte_Demographique", zone="Settat"),
            _clean_frame(date, [200.0], segment="Parc_Automobile", zone="Settat"),
        ],
        ignore_index=True,
    )
    ambiguous = prepare_regular_time_series(mixed_segments, "population", frequency="YS")
    assert ambiguous["series_df"].empty
    assert any("Agrégation de stock refusée" in warning for warning in ambiguous["warnings"])


def test_annual_metrics_keep_zero_base_changes_undefined() -> None:
    dates = pd.date_range("2020-12-31", periods=4, freq="YE")
    result = compute_time_series_metrics(
        pd.DataFrame({"date": dates, "value": [0.0, 2.0, 4.0, 0.0]}),
        frequency="YS",
    )
    enriched = result["enriched_df"]
    kpis = result["kpis"]

    assert pd.isna(enriched["yoy_pct"].iloc[1])
    assert enriched["yoy_pct"].iloc[2] == 100.0
    assert kpis["undefined_mom_zero_base"] == 0
    assert kpis["total_change_pct"] is None
    assert kpis["cagr_pct"] is None
    assert enriched["base_100"].iloc[1] == 100.0
    assert enriched["ma_6"].isna().all()
    assert kpis["peak_value"] == 4.0
    empty_metrics = compute_time_series_metrics(pd.DataFrame())
    assert empty_metrics["enriched_df"].empty
    assert empty_metrics["kpis"] == {}


def test_rolling_correlation_aligns_by_date_and_differences_before_windowing() -> None:
    dates = pd.date_range("2020-01-01", periods=8, freq="MS")
    a = pd.DataFrame({"date": dates, "value": np.arange(8, dtype=float)})
    b = pd.DataFrame({"date": dates.delete(2), "value": np.delete(np.arange(8, dtype=float), 2) * 3.0})

    corr = compute_rolling_correlation(a, b, window=4, use_diff=True)

    assert len(corr) == 2
    np.testing.assert_allclose(corr["rolling_corr"], 1.0)
    assert compute_rolling_correlation(a.iloc[:3], b.iloc[:3], window=4).empty
    assert compute_rolling_correlation(pd.DataFrame(), b).empty


def test_decomposition_guards_gaps_constants_methods_and_reconstructed_data() -> None:
    dates = pd.date_range("2018-01-01", periods=48, freq="MS")
    t = np.arange(48, dtype=float)
    values = 100.0 + 0.3 * t + 12.0 * np.sin(2 * np.pi * t / 12)

    insufficient = compute_decomposition(pd.DataFrame({"date": dates[:12], "value": values[:12]}), period=12)
    assert not insufficient["success"]
    assert "insuffisantes" in insufficient["message"]

    constant = compute_decomposition(pd.DataFrame({"date": dates, "value": np.full(48, 5.0)}), period=12)
    assert not constant["success"]
    assert "constante" in constant["message"]

    gapped_values = values.copy()
    gapped_values[15:19] = np.nan
    too_gappy = compute_decomposition(pd.DataFrame({"date": dates, "value": gapped_values}), period=12)
    assert not too_gappy["success"]
    assert "Lacune temporelle trop longue" in too_gappy["message"]

    nonpositive = compute_decomposition(
        pd.DataFrame({"date": dates, "value": values - 120.0}),
        method="multiplicative",
        period=12,
    )
    assert not nonpositive["success"]
    assert "strictement positives" in nonpositive["message"]

    unknown = compute_decomposition(pd.DataFrame({"date": dates, "value": values}), method="unsupported")
    assert not unknown["success"]
    assert "non reconnue" in unknown["message"]

    gapped_values = values.copy()
    gapped_values[15] = np.nan
    interpolated = compute_decomposition(
        pd.DataFrame({"date": dates, "value": gapped_values}),
        method="additive",
        period=12,
        is_reconstructed=True,
    )
    assert interpolated["success"]
    assert len(interpolated["components_df"]) == 48
    assert any("interpolé" in warning for warning in interpolated["warnings"])
    assert any("reconstruite" in warning for warning in interpolated["warnings"])


def test_pure_decomposition_helpers_reconstruct_their_input() -> None:
    t = np.arange(48, dtype=float)
    values = 80.0 + 0.2 * t + 10.0 * np.sin(2 * np.pi * t / 12)
    trend, seasonal, residual = _pure_classical_decompose(values, period=12)
    np.testing.assert_allclose(trend + seasonal + residual, values)

    positive = 100.0 + t + 5.0 * np.sin(2 * np.pi * t / 12)
    trend_m, seasonal_m, residual_m = _pure_classical_decompose(positive, period=12, model="multiplicative")
    np.testing.assert_allclose(trend_m * seasonal_m * residual_m, positive)

    stl_trend, stl_seasonal, stl_resid = _pure_stl_decompose(values, period=12, outer_iters=1, inner_iters=1)
    np.testing.assert_allclose(stl_trend + stl_seasonal + stl_resid, values)
    assert np.isfinite(_loess_1d(values, np.ones_like(values), span=7)).all()
    np.testing.assert_array_equal(_moving_avg_centered(values, 1), values)


def test_acf_and_break_detection_handle_gaps_and_invalid_inputs() -> None:
    dates = pd.date_range("2018-01-01", periods=36, freq="MS").delete(slice(15, 21))
    values = pd.Series(np.sin(np.arange(len(dates), dtype=float)), index=dates)
    acf_result = compute_acf_pacf(values, max_lags=5)
    assert acf_result["success"]
    assert acf_result["gap_info"]["had_gaps"]
    assert acf_result["n"] == 15

    assert compute_acf_pacf(pd.Series(np.ones(12)))["success"] is False
    empty_breaks = detect_structural_breaks(pd.DataFrame({"date": dates, "value": values.to_numpy()}), z_threshold=0)
    assert empty_breaks.empty
    duplicate_dates = pd.DataFrame(
        {"date": [pd.Timestamp("2020-01-01")] * 3, "value": [1.0, 3.0, 2.0]}
    )
    assert detect_structural_breaks(duplicate_dates).empty
