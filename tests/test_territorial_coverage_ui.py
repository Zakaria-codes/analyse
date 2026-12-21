from __future__ import annotations

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Point, Polygon

import src.section_09_territorial as territorial
from src.pedestrian_accessibility import (
    COVERAGE_OUTSIDE,
    COVERAGE_SUSPICIOUS,
    COVERAGE_UNSUPPORTED,
    COVERAGE_WITHIN,
)


def _stations() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {
            "station_id": ["within-1", "suspicious-1", "outside-1", "line-1"],
            "station_name": ["Station Within", "Station Suspicious", "Station Outside", "Station Line"],
            "transport_mode": ["Tramway", "Busway", "Railway", "Railway"],
            "transport_layer": [
                "tramway_stations",
                "busway_stations",
                "railway_stations",
                "railway_stations",
            ],
            "coverage_status": [
                COVERAGE_WITHIN,
                COVERAGE_SUSPICIOUS,
                COVERAGE_OUTSIDE,
                COVERAGE_UNSUPPORTED,
            ],
            "snap_distance_m": [10.0, 900.0, float("nan"), float("nan")],
            "nearest_node": [1, 2, pd.NA, pd.NA],
        },
        geometry=[
            Point(-7.6, 33.3),
            Point(-7.61, 33.31),
            Point(-8.2, 33.4),
            LineString([(-7.62, 33.3), (-7.61, 33.3)]),
        ],
        crs="EPSG:4326",
    )


def test_station_coverage_counts_mark_missing_modes_as_unavailable() -> None:
    results = pd.DataFrame(
        {
            "transport_layer": [
                "tramway_stations",
                "tramway_stations",
                "busway_stations",
                "railway_stations",
            ],
            "coverage_status": [
                COVERAGE_WITHIN,
                COVERAGE_SUSPICIOUS,
                COVERAGE_OUTSIDE,
                COVERAGE_UNSUPPORTED,
            ],
        }
    )

    counts = territorial._station_coverage_counts(results, ["railway_stations"])

    assert counts.loc["Tramway", "Dans enveloppe + snap ≤500 m"] == 1
    assert counts.loc["Tramway", "Snap suspect"] == 1
    assert counts.loc["Busway", "Hors enveloppe (réseau N/D)"] == 1
    assert pd.isna(counts.loc["Railway", "Total"])
    assert counts.loc["Tramway", "Total"] == 2


def test_coverage_map_displays_each_status_and_non_point_geometry() -> None:
    stations = _stations()
    perimeter = Polygon([(-7.8, 33.1), (-7.4, 33.1), (-7.4, 33.5), (-7.8, 33.5)])

    fmap = territorial._build_station_coverage_map(stations, perimeter)
    rendered = fmap.get_root().render()

    for station_name in ("Station Within", "Station Suspicious", "Station Outside", "Station Line"):
        assert station_name in rendered
    for color in ("#16A34A", "#D97706", "#DC2626", "#64748B"):
        assert color in rendered
    assert "pas une frontière OSM" in rendered
    marker_count = sum(
        1
        for group in fmap._children.values()
        if hasattr(group, "_children")
        for child in group._children.values()
        if child.__class__.__name__ == "CircleMarker"
    )
    assert marker_count == 3


def test_accessibility_results_keep_missing_values_and_explain_statuses(monkeypatch) -> None:
    stations = _stations().iloc[:3].copy()
    results = pd.DataFrame(
        {
            "station_id": stations["station_id"].tolist(),
            "transport_layer": stations["transport_layer"].tolist(),
            "coverage_status": stations["coverage_status"].tolist(),
            "snap_distance_m": stations["snap_distance_m"].tolist(),
            "nearest_node": stations["nearest_node"].tolist(),
            "reachable_5min_nodes": [8.0, float("nan"), float("nan")],
            "walking_distance_5min_km": [0.4, float("nan"), float("nan")],
        }
    )

    class FakeStreamlit:
        def __init__(self) -> None:
            self.warnings: list[str] = []
            self.captions: list[str] = []
            self.tables: list[pd.DataFrame] = []
            self.metrics: list[tuple[str, int]] = []

        def warning(self, message: str) -> None:
            self.warnings.append(message)

        def markdown(self, *_args, **_kwargs) -> None:
            pass

        def caption(self, message: str) -> None:
            self.captions.append(message)

        def metric(self, label: str, value: int) -> None:
            self.metrics.append((label, value))

    fake_st = FakeStreamlit()
    monkeypatch.setattr(territorial, "st", fake_st)
    monkeypatch.setattr(territorial, "st_folium", lambda *_args, **_kwargs: None)

    territorial._render_station_accessibility_results(
        stations_network=stations,
        accessibility_df=results,
        coverage_perimeter=Polygon([(-7.8, 33.1), (-7.4, 33.1), (-7.4, 33.5), (-7.8, 33.5)]),
        missing_layers=[],
        invalid_geometry_count=0,
        unsupported_geometry_count=0,
        geometry_details=pd.DataFrame(),
        render_dataframe=lambda table: fake_st.tables.append(table),
        styled_table=lambda table: table,
    )

    result_table = fake_st.tables[-1]
    assert len(result_table) == 3
    assert result_table["coverage_status"].tolist() == [
        COVERAGE_WITHIN,
        COVERAGE_SUSPICIOUS,
        COVERAGE_OUTSIDE,
    ]
    assert result_table.loc[0, "reachable_5min_nodes"] == 8.0
    assert result_table.loc[1:, "reachable_5min_nodes"].isna().all()
    assert any("hors couverture" in warning for warning in fake_st.warnings)
    assert any("snap dépasse 500 m" in warning for warning in fake_st.warnings)
    assert any("pas à l'échelle régionale" in caption for caption in fake_st.captions)
    assert fake_st.metrics == [("Stations conservées", 3)]
