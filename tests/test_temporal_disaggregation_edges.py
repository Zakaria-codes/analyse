from __future__ import annotations

import numpy as np
import pytest

from src.reconstruction.temporal_disaggregation import (
    build_annual_constraint_matrix,
    chow_lin_disaggregate,
    denton_cholette_additive,
    denton_cholette_proportional,
    month_days_vector,
    proportional_disaggregate,
    uniform_disaggregate,
)


def _two_full_years() -> tuple[np.ndarray, np.ndarray]:
    years = np.repeat([2020, 2021], 12)
    months = np.tile(np.arange(1, 13), 2)
    return years, months


def test_calendar_weights_and_annual_constraint_modes() -> None:
    years, months = _two_full_years()
    days = month_days_vector(years[:12], months[:12])
    assert days[1] == 29
    assert days.sum() == 366

    sum_matrix, sums, used = build_annual_constraint_matrix(
        years, months, {2020: 120.0, 2021: float("nan"), 2022: 90.0}, "sum"
    )
    assert used == [2020]
    assert sum_matrix.shape == (1, 24)
    assert sum_matrix[0, :12].sum() == 12
    assert sums.tolist() == [120.0]

    mean_matrix, _, _ = build_annual_constraint_matrix(
        years, months, {2020: 10.0}, "mean"
    )
    assert np.allclose(mean_matrix[0, :12], 1 / 12)

    weighted_matrix, _, _ = build_annual_constraint_matrix(
        years, months, {2020: 20.0}, "calendar_weighted_mean"
    )
    assert np.isclose(weighted_matrix[0, :12].sum(), 1.0)
    assert np.allclose(
        uniform_disaggregate(years[:12], months[:12], {2020: 120.0}), days / 366 * 120
    )
    with pytest.raises(ValueError, match="Type de contrainte inconnu"):
        build_annual_constraint_matrix(years, months, {2020: 120.0}, "invalid")


def test_uniform_and_proportional_methods_preserve_only_supported_targets() -> None:
    years, months = _two_full_years()
    indicator = np.arange(1.0, 25.0)
    uniform = uniform_disaggregate(years, months, {2020: 120.0, 2022: 50.0})
    assert np.isclose(np.nansum(uniform[:12]), 120.0)
    assert np.isnan(uniform[12:]).all()

    no_calendar_weight = uniform_disaggregate(
        years[:12], months[:12], {2020: 120.0}, calendar_weight_flows=False
    )
    assert np.all(no_calendar_weight == 10.0)

    proportional = proportional_disaggregate(
        years, months, indicator, {2020: 120.0, 2021: 240.0}
    )
    assert np.isclose(proportional[:12].sum(), 120.0)
    assert np.isclose(proportional[12:].sum(), 240.0)
    assert np.isnan(proportional_disaggregate(years, months, indicator, {2022: 1.0})).all()

    weighted = proportional_disaggregate(
        years[:12],
        months[:12],
        np.ones(12),
        {2020: 10.0},
        constraint_type="calendar_weighted_mean",
    )
    assert np.allclose(weighted, 10.0)
    with pytest.raises(ValueError, match="Type de contrainte inconnu"):
        proportional_disaggregate(years, months, indicator, {2020: 120.0}, "invalid")


def test_denton_fallbacks_and_additive_constraints_remain_finite() -> None:
    years, months = _two_full_years()
    indicator = np.arange(1.0, 25.0)

    no_full_year = denton_cholette_proportional(
        years[:6], months[:6], indicator[:6], {2020: 60.0}
    )
    assert np.isclose(no_full_year.sum(), 60.0)

    one_year = denton_cholette_proportional(
        years[:12], months[:12], indicator[:12], {2020: 120.0}
    )
    assert np.isclose(one_year.sum(), 120.0)

    reversed_years = years[::-1]
    reversed_months = months[::-1]
    reversed_indicator = indicator[::-1]
    gap_fallback = denton_cholette_proportional(
        reversed_years,
        reversed_months,
        reversed_indicator,
        {2020: 120.0, 2021: 240.0},
    )
    assert np.isclose(np.nansum(gap_fallback[reversed_years == 2020]), 120.0)
    assert np.isclose(np.nansum(gap_fallback[reversed_years == 2021]), 240.0)

    additive = denton_cholette_additive(
        years,
        months,
        indicator,
        {2020: 120.0, 2021: 240.0},
        constraint_type="sum",
    )
    assert np.isfinite(additive).all()
    assert np.isclose(additive[:12].sum(), 120.0)
    assert np.isclose(additive[12:].sum(), 240.0)


def test_chow_lin_uses_denton_fallback_when_annual_sample_is_insufficient() -> None:
    years = np.repeat(2020, 12)
    months = np.arange(1, 13)
    indicator = np.arange(1.0, 13.0)

    estimate, diagnostics = chow_lin_disaggregate(
        years, months, indicator, {2020: 120.0}, constraint_type="sum"
    )

    assert np.isclose(estimate.sum(), 120.0)
    assert diagnostics == {"rho": 0.0, "fallback": 1.0}
