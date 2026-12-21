"""Smoke and regression tests for core statistical Plotly charts."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.statistical_visualization import (
    plot_correlation_heatmap,
    plot_acf_pacf_chart,
    plot_decomposition_panels,
    plot_dendrogram_plotly,
    plot_ecdf_chart,
    plot_group_distribution,
    plot_histogram_kde,
    plot_lag_correlation_bars,
    plot_pca_scree_and_biplot,
    plot_quantiles_chart,
    plot_regression_diagnostics,
    plot_scatter_with_trendline,
    plot_seasonal_profile_chart,
    plot_time_series_with_ma,
    plot_year_month_heatmap,
)
from scipy.cluster.hierarchy import linkage


def test_histogram_kde_and_ecdf_render_expected_traces() -> None:
    values = pd.Series([1.0, 2.0, 2.5, 3.0, 4.0])
    kde = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "density": [0.1, 0.2, 0.2, 0.1]})
    summary = {"mean": 2.5, "median": 2.5}

    hist = plot_histogram_kde(values, kde, summary, "Durée", "min")
    assert len(hist.data) == 2
    assert hist.data[0].type == "histogram"
    assert hist.data[1].name == "Densité KDE (noyau gaussien)"

    ecdf = plot_ecdf_chart(
        pd.DataFrame({"x": [1.0, 2.0, 3.0], "ecdf": [1 / 3, 2 / 3, 1.0]}),
        "Durée",
        "min",
    )
    assert len(ecdf.data) == 1
    assert np.allclose(np.asarray(ecdf.data[0].y, dtype=float), [100 / 3, 200 / 3, 100.0], rtol=1e-12, atol=1e-12)


def test_quantile_chart_omits_unavailable_percentiles() -> None:
    summary = {
        "p5": 1.0,
        "p10": None,
        "p25": 2.0,
        "p50": 3.0,
        "p75": 4.0,
        "p90": None,
        "p95": 5.0,
    }
    fig = plot_quantiles_chart(summary, "Trafic", "véh./j")
    assert list(fig.data[0].x) == ["P5", "Q1 (P25)", "Médiane (P50)", "Q3 (P75)", "P95"]
    assert list(fig.data[0].y) == [1.0, 2.0, 3.0, 4.0, 5.0]


def test_correlation_heatmap_preserves_labels_and_values() -> None:
    matrix = pd.DataFrame([[1.0, -0.5], [-0.5, 1.0]], columns=["x", "y"], index=["x", "y"])
    fig = plot_correlation_heatmap(matrix, {"x": "Population", "y": "Trafic"}, "Spearman")

    assert list(fig.data[0].x) == ["Population", "Trafic"]
    assert list(fig.data[0].y) == ["Population", "Trafic"]
    assert np.asarray(fig.data[0].z).shape == (2, 2)


def test_scatter_plot_adds_trendline_for_non_degenerate_sample() -> None:
    frame = pd.DataFrame(
        {
            "_date": pd.date_range("2020-01-01", periods=5, freq="MS"),
            "population": [10, 20, 30, 40, 50],
            "traffic": [12, 19, 33, 39, 51],
        }
    )
    fig = plot_scatter_with_trendline(
        frame, "population", "traffic", "Population", "Trafic", "hab.", "véh./j"
    )

    assert len(fig.data) == 2
    assert fig.data[0].name == "Observations alignées"
    assert "Tendance linéaire (MCO)" == fig.data[1].name


def test_time_series_chart_includes_available_moving_averages_and_breaks() -> None:
    frame = pd.DataFrame(
        {
            "date": pd.date_range("2021-01-01", periods=4, freq="MS"),
            "value": [10, 12, 11, 15],
            "ma_3": [np.nan, np.nan, 11.0, 12.7],
            "ma_12": [np.nan, np.nan, np.nan, np.nan],
        }
    )
    breaks = pd.DataFrame(
        {"Date": ["2021-03"], "Valeur": [11.0], "Événement vérifié": ["Travaux routiers"]}
    )
    fig = plot_time_series_with_ma(frame, "Trafic", "véh./j", breaks_df=breaks)

    assert [trace.name for trace in fig.data] == [
        "Série observée",
        "MM 3 périodes",
        "Rupture structurelle (|Z| ≥ seuil)",
    ]


def test_year_month_heatmap_and_seasonal_profile_support_empty_series() -> None:
    pivot = pd.DataFrame([[10.0, 12.0], [11.0, 13.0]], index=[2023, 2024], columns=[1, 2])
    heatmap = plot_year_month_heatmap(pivot, "Trafic", "véh./j")
    assert heatmap.data[0].type == "heatmap"
    assert list(heatmap.data[0].y) == ["2023", "2024"]

    empty = pd.DataFrame(columns=["Mois", "Indice saisonnier (Base 100)"])
    profile = pd.DataFrame({"Mois": [1, 2], "Indice saisonnier (Base 100)": [95.0, 105.0]})
    seasonal = plot_seasonal_profile_chart(profile, empty, empty, "Trafic")
    assert [trace.name for trace in seasonal.data] == ["Profil global (Base 100)"]


def test_group_and_lag_charts_preserve_group_values_and_significance_colors() -> None:
    clean = pd.DataFrame(
        {"mode": ["Tram", "Tram", "Bus", "Bus", None], "_value": [10.0, 12.0, 7.0, 9.0, 50.0]}
    )
    box = plot_group_distribution(clean, "mode", "Trafic", "usagers", chart_type="box")
    violin = plot_group_distribution(clean, "mode", "Trafic", "usagers", chart_type="violin")
    assert {trace.type for trace in box.data} == {"box"}
    assert {trace.type for trace in violin.data} == {"violin"}
    assert set().union(*(set(trace.x) for trace in box.data)) == {"Tram", "Bus"}

    lags = pd.DataFrame({"lag": [-1, 0, 1], "r": [0.8, 0.1, -0.7], "ci_bound": [0.4, 0.4, 0.4]})
    lag_chart = plot_lag_correlation_bars(lags, "X", "Y")
    assert list(lag_chart.data[0].y) == [0.8, 0.1, -0.7]
    assert list(lag_chart.data[0].marker.color) == ["#0F766E", "#94A3B8", "#0F766E"]
    assert len(lag_chart.layout.shapes) == 2


def test_decomposition_and_acf_pacf_charts_map_components_and_nonzero_lags() -> None:
    dates = pd.date_range("2020-01-01", periods=24, freq="MS")
    components = pd.DataFrame(
        {
            "date": dates,
            "observed": np.arange(24, dtype=float),
            "trend": np.arange(24, dtype=float) / 2,
            "seasonal": np.tile([1.0, -1.0], 12),
            "resid": np.zeros(24),
        }
    )
    decomp = plot_decomposition_panels(components, "stl", "Flux", "usagers")
    assert [trace.name for trace in decomp.data] == ["Originale", "Tendance", "Saisonnalité", "Résidus"]
    assert decomp.data[-1].type == "bar"

    acf_table = pd.DataFrame(
        {"lag": [0, 1, 2], "acf": [1.0, 0.5, 0.2], "pacf": [1.0, 0.4, 0.1], "ci_bound": [0.3] * 3}
    )
    correlogram = plot_acf_pacf_chart(acf_table, "Flux")
    assert list(correlogram.data[0].x) == [1, 2]
    assert list(correlogram.data[1].y) == [0.4, 0.1]


def test_regression_pca_and_dendrogram_charts_include_diagnostic_traces() -> None:
    predictions = pd.DataFrame(
        {
            "split": ["Train"] * 4 + ["Test (chronologique)"] * 2,
            "observed": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
            "fitted": [1.1, 1.9, 3.2, 3.8, 4.7, 6.1],
            "residual": [-0.1, 0.1, -0.2, 0.2, 0.3, -0.1],
            "std_residual": [-0.5, 0.5, -1.0, 1.0, 1.5, -0.5],
        }
    )
    observed_fitted, residuals = plot_regression_diagnostics(predictions, "Trafic", "véh./j")
    assert [trace.name for trace in observed_fitted.data] == [
        "Train",
        "Test (chronologique)",
        "Ajustement parfait (y = x)",
    ]
    assert [trace.name for trace in residuals.data] == ["Résidus Train", "Quantiles", "Droite normale"]

    pca = {
        "scree_df": pd.DataFrame(
            {"Composante": ["CP1", "CP2"], "Variance expliquée (%)": [60.0, 25.0], "Variance cumulée (%)": [60.0, 85.0]}
        ),
        "scores_df": pd.DataFrame({"CP1": [-1.0, 1.0], "CP2": [0.5, -0.5], "Label": ["Casa", "Settat"]}),
        "loadings_df": pd.DataFrame({"CP1": [0.8], "CP2": [0.6], "Variable": ["Population"]}),
        "var_pc1_pc2_pct": 85.0,
    }
    scree, biplot = plot_pca_scree_and_biplot(pca)
    assert [trace.type for trace in scree.data] == ["bar", "scatter"]
    assert len(biplot.data) == 2
    assert biplot.data[0].mode == "markers+text"

    linkage_matrix = linkage(np.array([[0.0], [1.0], [3.0], [8.0]]), method="ward")
    dendrogram = plot_dendrogram_plotly(linkage_matrix, ["A", "B", "C", "D"])
    assert len(dendrogram.data) == 3
    assert set(dendrogram.layout.xaxis.ticktext) == {"A", "B", "C", "D"}
