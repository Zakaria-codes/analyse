"""Tests that sensitivity diagnostics do not treat calendar gaps as adjacent months."""

from __future__ import annotations

import numpy as np
import pandas as pd

import src.reconstruction.sensitivity as sensitivity


def test_cagr_volatility_uses_only_consecutive_monthly_changes(monkeypatch) -> None:
    dates = pd.date_range("2020-01-01", periods=15, freq="MS").delete(2)
    values = np.array([10, 20, 100, 110, 121, 133.1, 146.41, 161.051, 177.1561, 194.8717, 214.3589, 235.7948, 259.3743, 285.3117])
    frame = pd.DataFrame({"_date": dates, "_value": values})
    monkeypatch.setattr(sensitivity, "extract_clean_indicator_frame", lambda *args, **kwargs: frame.copy())

    result = sensitivity._cagr_and_volatility(pd.DataFrame(), "indicator", "segment", "zone")

    serial = dates.year * 12 + dates.month
    consecutive = np.diff(serial) == 1
    previous = values[:-1][consecutive]
    current = values[1:][consecutive]
    expected = 100.0 * (current - previous) / previous

    assert result["n"] == len(values)
    assert result["mom_vol_pct"] == round(float(np.std(expected, ddof=1)), 2)


def test_differenced_correlations_exclude_nonconsecutive_month_pairs(monkeypatch) -> None:
    dates = pd.to_datetime(
        [
            "2020-01-01",
            "2020-02-01",
            "2020-05-01",
            "2020-06-01",
            "2020-07-01",
            "2020-08-01",
            "2020-09-01",
            "2020-10-01",
            "2020-11-01",
            "2020-12-01",
        ]
    )
    x = np.array([1, 2, 100, 102, 103, 107, 108, 112, 113, 120], dtype=float)
    y = np.array([2, 4, 3, 8, 7, 14, 13, 22, 21, 32], dtype=float)
    frames = {
        "x_indicator": pd.DataFrame({"_date": dates, "_value": x}),
        "y_indicator": pd.DataFrame({"_date": dates, "_value": y}),
    }

    def fake_extract(_df, indicator_key, **_kwargs):
        return frames[indicator_key].copy()

    monkeypatch.setattr(sensitivity, "extract_clean_indicator_frame", fake_extract)

    result = sensitivity._aligned_pair_correlations(
        pd.DataFrame(),
        "x_indicator",
        "segment_x",
        "zone_x",
        "y_indicator",
        "segment_y",
        "zone_y",
    )

    serial = dates.year * 12 + dates.month
    consecutive = np.diff(serial) == 1
    dx = np.diff(x)[consecutive]
    dy = np.diff(y)[consecutive]
    expected = float(np.corrcoef(dx, dy)[0, 1])

    assert result["n"] == len(dates)
    assert result["diff_pearson_r"] == round(expected, 4)


def test_sensitivity_helpers_handle_short_constant_and_empty_series(monkeypatch, tmp_path) -> None:
    short_frame = pd.DataFrame(
        {"_date": pd.date_range("2020-01-01", periods=5, freq="MS"), "_value": [1, 2, 3, 4, 5]}
    )
    monkeypatch.setattr(
        sensitivity,
        "extract_clean_indicator_frame",
        lambda *_args, **_kwargs: short_frame.copy(),
    )
    assert sensitivity._cagr_and_volatility(pd.DataFrame(), "x", "s", "z") == {
        "n": 5,
        "mean": None,
        "std": None,
        "cv_pct": None,
        "mom_vol_pct": None,
        "cagr_pct": None,
    }

    constant_frame = pd.DataFrame(
        {"_date": pd.date_range("2020-01-01", periods=14, freq="MS"), "_value": [0.0] * 14}
    )
    monkeypatch.setattr(
        sensitivity,
        "extract_clean_indicator_frame",
        lambda *_args, **_kwargs: constant_frame.copy(),
    )
    constant = sensitivity._cagr_and_volatility(pd.DataFrame(), "x", "s", "z")
    assert constant["n"] == 14
    assert constant["mom_vol_pct"] is None
    assert constant["cagr_pct"] is None

    monkeypatch.setattr(
        sensitivity,
        "extract_clean_indicator_frame",
        lambda *_args, **_kwargs: pd.DataFrame(columns=["_date", "_value"]),
    )
    empty_corr = sensitivity._aligned_pair_correlations(
        pd.DataFrame(), "x", "s", "z", "y", "s", "z"
    )
    assert empty_corr == {
        "n": 0,
        "pearson_r": None,
        "spearman_rho": None,
        "kendall_tau": None,
        "diff_pearson_r": None,
    }

    markdown = sensitivity._md_table([{"A": "x|y", "B": 2}], ["A", "B"])
    assert "x\\|y" in markdown
    assert sensitivity._md_table([], ["A"]) == "_Aucune donnée._\n"
    report_path = sensitivity.write_sensitivity_report(
        {
            "generated_at": "2026-01-01 00:00 UTC",
            "descriptive_sensitivity": [],
            "correlation_sensitivity": [],
            "trajectory_sensitivity": [],
        },
        tmp_path / "sensitivity.md",
    )
    report = report_path.read_text(encoding="utf-8")
    assert "Mise en garde méthodologique" in report
    assert "_Aucune donnée._" in report


def test_sensitivity_orchestration_returns_all_comparison_sections(monkeypatch) -> None:
    dates = pd.date_range("2020-01-01", periods=24, freq="MS")
    keys = [
        ("monthly_passengers", "Tramway_Casa", "Casablanca"),
        ("monthly_passengers", "Bus_Casa", "Grand Casablanca"),
        ("daily_flow", "Autoroute_A3_A31", "Casa-Berrechid-Settat"),
        ("daily_flow", "Trafic_Routier_Postes_Permanents", "Region Casablanca-Settat"),
        ("accidents", "Securite_Routiere", "Casablanca-Settat"),
        ("fatalities", "Securite_Routiere", "Casablanca-Settat"),
        ("population", "Contexte_Demographique", "Grand Casablanca"),
        ("ipc_transport", "Contexte_Economique_IPC", "Casablanca"),
        ("ipc_fuel", "Contexte_Economique_IPC", "Casablanca"),
    ]
    frames: dict[tuple[str, str, str, str], pd.DataFrame] = {}
    for offset, (indicator, segment, zone) in enumerate(keys):
        baseline = np.arange(100.0, 124.0) + np.sin(np.arange(24)) * (offset + 1)
        frames[(indicator, segment, zone, "original")] = pd.DataFrame(
            {"_date": dates, "_value": baseline}
        )
        frames[(indicator, segment, zone, "candidate")] = pd.DataFrame(
            {"_date": dates, "_value": baseline * (1.01 + offset / 1000)}
        )

    def fake_extract(df, indicator, segments, zones, **_kwargs):
        kind = df.attrs["kind"]
        return frames[(indicator, segments[0], zones[0], kind)].copy()

    monkeypatch.setattr(sensitivity, "extract_clean_indicator_frame", fake_extract)
    original = pd.DataFrame()
    original.attrs["kind"] = "original"
    candidate = pd.DataFrame(
        columns=[
            "Segment",
            "Zone",
            "Date",
            "Voyageurs_Mois",
            "Usagers_ou_Vehicules_Jour_Estime",
            "Annee",
            "Mois",
        ]
    )
    candidate.attrs["kind"] = "candidate"

    result = sensitivity.run_statistical_sensitivity(original, candidate, seed=7)

    assert len(result["descriptive_sensitivity"]) == 8
    assert len(result["correlation_sensitivity"]) == 6
    assert result["trajectory_sensitivity"] == []
    assert all(row["n"] == 24 for row in result["descriptive_sensitivity"])
    assert all(row["n"] == 24 for row in result["correlation_sensitivity"])
