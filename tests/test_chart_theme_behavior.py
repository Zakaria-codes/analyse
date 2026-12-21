from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from ui import chart_theme


def test_plotly_and_dataframe_renderers_apply_streamlit_compatibility(monkeypatch) -> None:
    calls: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        chart_theme.st,
        "plotly_chart",
        lambda _fig, **kwargs: calls.append(("plot", kwargs)),
    )
    monkeypatch.setattr(
        chart_theme.st,
        "dataframe",
        lambda _df, **kwargs: calls.append(("dataframe", kwargs)),
    )

    chart_theme.render_plotly(go.Figure())
    chart_theme.render_dataframe(pd.DataFrame({"value": [1]}), hide_index=False)

    plot_kwargs = calls[0][1]
    dataframe_kwargs = calls[1][1]
    assert plot_kwargs["config"] == chart_theme.PLOTLY_CONFIG
    plot_width_key = "width" if chart_theme._PLOT_HAS_WIDTH else "use_container_width"
    plot_width_value = "stretch" if chart_theme._PLOT_HAS_WIDTH else True
    assert plot_kwargs[plot_width_key] == plot_width_value
    assert dataframe_kwargs["hide_index"] is False
    dataframe_width_key = "width" if chart_theme._DF_HAS_WIDTH else "use_container_width"
    dataframe_width_value = "stretch" if chart_theme._DF_HAS_WIDTH else True
    assert dataframe_kwargs[dataframe_width_key] == dataframe_width_value


def test_chart_formatting_helpers_preserve_empty_and_invalid_values() -> None:
    empty = pd.DataFrame()
    assert chart_theme.styled_table(empty) is empty
    assert chart_theme.styled_table(pd.DataFrame({"x": range(20)}), max_cells=5).shape == (20, 1)

    styled = chart_theme.styled_table(
        pd.DataFrame({"Annee": [2024], "Mois": [1], "count": [1200], "ratio": [1.25]})
    )
    html_table = styled.to_html()
    assert "1,200" in html_table
    assert "1.25" in html_table
    assert chart_theme.positive_mean(pd.Series([None, 0, -2, 4])) == 4.0
    assert chart_theme.positive_mean(pd.Series([None, 0, -2])) is None
    assert chart_theme.positive_sum(pd.Series([0, 2, 3])) == 5.0
    assert chart_theme.positive_sum(pd.Series([0, -1])) is None
    assert chart_theme.safe_pct_change(0, 10) is None
    assert chart_theme.safe_pct_change(None, 10) is None
    assert chart_theme.safe_pct_change(10, 15) == 50.0
    assert chart_theme.format_number(np.nan) == "—"
    assert chart_theme.format_number(1234.5) == "1 234.5"


def test_series_labels_and_theme_branches() -> None:
    source = pd.DataFrame(
        {
            "Mode": ["Tramway", "Tramway", "Bus"],
            "Zone": ["Casa", "Settat", "Casa"],
            "Date": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-01-01"]),
        }
    )
    labeled = chart_theme.build_series_column(source)
    assert labeled["Serie"].tolist() == ["Tramway — Casa", "Tramway — Settat", "Bus"]
    assert "Serie" not in source.columns

    bar = go.Figure(data=[go.Bar(x=["A"], y=[1]), go.Bar(x=["B"], y=[2])])
    bar.update_layout(title="An exceptionally long title that should wrap over multiple lines")
    themed = chart_theme.apply_plotly_theme(
        bar,
        height=500,
        subtitle="Synthetic subtitle that also wraps",
        source_note="Source: local test fixture",
    )
    assert themed.layout.height == 500
    assert "<br>" in themed.layout.title.text
    assert themed.layout.margin.b == 98
    assert len(themed.layout.annotations) == 1

    pie = go.Figure(data=[go.Pie(labels=["A", "B"], values=[1, 2])])
    chart_theme.apply_plotly_theme(pie, source_note="Fixture")
    assert pie.layout.title.text == ""
    assert len(pie.layout.annotations) == 1

    subtitle_fig = go.Figure()
    subtitle_fig.update_layout(title="<b>Preset title</b>")
    chart_theme.apply_plotly_theme(subtitle_fig, subtitle="Compact subtitle")
    assert "Compact subtitle" in subtitle_fig.layout.title.text

    multiline_fig = go.Figure()
    multiline_fig.update_layout(title="First line<br>Second line")
    chart_theme.apply_plotly_theme(multiline_fig)
    assert "<b>First line<br>Second line</b>" == multiline_fig.layout.title.text


def test_transport_comparison_sums_multizone_months_and_excludes_benchmarks() -> None:
    rows = []
    for date, year in (("2024-01-01", 2024), ("2024-02-01", 2024)):
        for zone, passengers, flow in (("Casa", 10.0, 3.0), ("Settat", 20.0, 7.0)):
            rows.append(
                {
                    "Segment": "Train_Regional_ONCF",
                    "Mode": "Train régional",
                    "Zone": zone,
                    "Date": pd.Timestamp(date),
                    "Annee": year,
                    "Est_Benchmark_National": False,
                    "Voyageurs_Mois": passengers,
                    "Usagers_ou_Vehicules_Jour_Estime": flow,
                    "Indice_Frequentation_Base100": np.nan,
                    "Temps_Trajet_Moyen_Min": np.nan,
                    "Taux_Saturation_Pct": np.nan,
                    "Reseau_Km_Reel": np.nan,
                    "Nombre_Vehicules_Flotte": np.nan,
                    "Tarif_Moyen_MAD": np.nan,
                }
            )
    rows.append(
        {
            **rows[0],
            "Segment": "Train_National_ONCF",
            "Mode": "Benchmark national",
            "Zone": "Maroc (National)",
            "Est_Benchmark_National": True,
        }
    )
    comparison = chart_theme.compute_transport_comparison(pd.DataFrame(rows))
    assert comparison["Mode de transport"].tolist() == ["Train régional"]
    assert comparison.loc[0, "Mois actifs"] == 2
    assert comparison.loc[0, "Zones"] == 2
    assert comparison.loc[0, "Voyageurs / mois moyen"] == 30.0
    assert comparison.loc[0, "Flux jour moyen"] == 10.0
    assert chart_theme.compute_transport_comparison(pd.DataFrame(rows), include_benchmarks=True).shape[0] == 2
    assert chart_theme.compute_transport_comparison(
        pd.DataFrame(columns=["Segment", "Est_Benchmark_National"])
    ).empty


def test_legacy_streamlit_width_fallback_and_table_style_failure(monkeypatch) -> None:
    calls: list[tuple[str, dict]] = []
    monkeypatch.setattr(chart_theme, "_PLOT_HAS_WIDTH", False)
    monkeypatch.setattr(chart_theme, "_DF_HAS_WIDTH", False)
    monkeypatch.setattr(
        chart_theme.st,
        "plotly_chart",
        lambda _fig, **kwargs: calls.append(("plot", kwargs)),
    )
    monkeypatch.setattr(
        chart_theme.st,
        "dataframe",
        lambda _df, **kwargs: calls.append(("dataframe", kwargs)),
    )

    chart_theme.render_plotly(go.Figure())
    chart_theme.render_dataframe(pd.DataFrame({"value": [1]}))

    assert calls[0][1]["use_container_width"] is True
    assert calls[1][1]["use_container_width"] is True

    class BrokenStyler:
        def format(self, *_args, **_kwargs):
            raise RuntimeError("styling unavailable")

    monkeypatch.setattr(
        pd.DataFrame,
        "style",
        property(lambda _frame: BrokenStyler()),
    )
    frame = pd.DataFrame({"value": [1.5]})
    assert chart_theme.styled_table(frame) is frame
