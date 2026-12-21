from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, Polygon

import src.section_09_territorial as territorial
from src.pedestrian_accessibility import COVERAGE_WITHIN


class _FakeContext:
    def __init__(self, owner) -> None:
        self.owner = owner

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def metric(self, label, value, **_kwargs) -> None:
        self.owner.metrics.append((label, value))


class _FakeStreamlit:
    def __init__(self) -> None:
        self.session_state = {}
        self.messages: list[str] = []
        self.metrics: list[tuple[str, object]] = []
        self.tab_labels: list[str] = []
        self.clicked_buttons = {"run_pedestrian_accessibility"}

    def tabs(self, labels):
        self.tab_labels = list(labels)
        return [_FakeContext(self) for _ in labels]

    def columns(self, spec, **_kwargs):
        count = spec if isinstance(spec, int) else len(spec)
        return [_FakeContext(self) for _ in range(count)]

    def selectbox(self, _label, options, index=0, **_kwargs):
        return options[index]

    def multiselect(self, _label, options, default=None, **_kwargs):
        return default or []

    def checkbox(self, _label, value=False, key=None, **_kwargs):
        return self.session_state.get(key, value)

    def radio(self, _label, options, index=0, **_kwargs):
        return options[index]

    def button(self, *_args, **kwargs):
        return kwargs.get("key") in self.clicked_buttons

    def metric(self, label, value, **_kwargs) -> None:
        self.metrics.append((label, value))

    def expander(self, *_args, **_kwargs):
        return _FakeContext(self)

    def spinner(self, *_args, **_kwargs):
        return nullcontext()

    def file_uploader(self, *_args, **_kwargs):
        return []

    def __getattr__(self, name):
        if name in {
            "markdown",
            "caption",
            "info",
            "warning",
            "error",
            "success",
            "header",
            "subheader",
            "divider",
            "html",
            "write",
            "download_button",
        }:
            return lambda *args, **_kwargs: self.messages.extend(
                str(arg) for arg in args if isinstance(arg, str)
            )
        raise AttributeError(name)


def test_territorial_page_renders_synthetic_local_data_without_browser(
    monkeypatch,
) -> None:
    polygon = Polygon([(-8, 32), (-7, 32), (-7, 34), (-8, 34)])
    provinces = gpd.GeoDataFrame(
        [
            {
                "territory_id": "casablanca",
                "short_name": "Casablanca",
                "name_fr": "Préfecture de Casablanca",
                "territory_type": "Préfecture",
                "area_km2": 1200.0,
            }
        ],
        geometry=[polygon],
        crs="EPSG:4326",
    )
    layers = {"provinces": provinces, "municipalities": gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")}
    station_layers = {
        layer_name: gpd.GeoDataFrame(
            {
                "station_id": [layer_name],
                "station_name": [layer_name.replace("_stations", "").title()],
                "osm_id": [layer_name],
                "mode": [layer_name],
            },
            geometry=[Point(-7.6, 33.3)],
            crs="EPSG:4326",
        )
        for layer_name in (
            "tramway_stations",
            "busway_stations",
            "railway_stations",
        )
    }
    mobility = pd.DataFrame(
        {
            "Annee": [2024],
            "Mois": [1],
            "Statut_Label": ["Officiel"],
            "Segment": ["Contexte_Demographique"],
            "Zone": ["Casablanca"],
        }
    )
    ranking = pd.DataFrame(
        {"Territoire": ["Casablanca"], "Population (hab.)": [1000.0]}
    )
    indicator_meta = {
        "covered_provinces": 1,
        "total_provinces": 1,
        "indicator_label": "Population",
        "unit": "hab.",
        "used_year": 2024,
        "fallback_note": None,
    }
    fake_st = _FakeStreamlit()
    monkeypatch.setattr(territorial, "st", fake_st)
    monkeypatch.setattr(
        territorial,
        "load_all_layers",
        lambda layer_keys=None, **_kwargs: (
            station_layers if layer_keys is not None else layers
        ),
    )
    monkeypatch.setattr(territorial, "load_territory_mapping", pd.DataFrame)
    monkeypatch.setattr(territorial, "load_geo_sources", dict)
    monkeypatch.setattr(
        territorial,
        "compute_spatial_analytics",
        lambda *_args, **_kwargs: (
            pd.DataFrame(),
            {
                "total_provinces": 1,
                "total_stations": 0,
                "total_tram_stations": 0,
                "total_busway_stations": 0,
                "total_rail_stations": 0,
                "total_routes": 0,
                "total_mapped_km": 0.0,
                "km_tramway": 0.0,
                "km_busway": 0.0,
                "km_railway": 0.0,
                "km_highways": 0.0,
            },
        ),
    )
    monkeypatch.setattr(
        territorial,
        "validate_csv_geo_join",
        lambda *_args, **_kwargs: {
            "matched_provinces_count": 1,
            "coverage_pct": 100.0,
            "mapped_csv_zones": 1,
            "total_csv_zones": 1,
        },
    )
    monkeypatch.setattr(
        territorial,
        "compute_province_indicator_table",
        lambda *_args, **_kwargs: (provinces.copy(), ranking.copy(), dict(indicator_meta)),
    )
    monkeypatch.setattr(
        territorial,
        "compute_corridor_and_network_metrics",
        lambda *_args, **_kwargs: (pd.DataFrame(), {}),
    )
    monkeypatch.setattr(
        territorial,
        "build_gis_map",
        lambda *_args, **_kwargs: object(),
    )
    monkeypatch.setattr(territorial, "st_folium", lambda *_args, **_kwargs: {})
    monkeypatch.setattr(
        territorial,
        "_cached_spatial_tab_summary",
        lambda *_args, **_kwargs: (
            pd.DataFrame([{"territory_id": "casablanca", "Population": 1000}]),
            {"total_tram_stations": 0, "total_busway_stations": 0, "total_rail_stations": 0, "total_mapped_km": 0.0},
            pd.DataFrame([{"Rayon euclidien (vol d'oiseau)": "500 m"}]),
            {"used_year": 2024},
        ),
    )
    monkeypatch.setattr(territorial, "get_layer_availability", pd.DataFrame)
    monkeypatch.setattr(territorial, "validate_all_layers", dict)
    monkeypatch.setattr(territorial, "build_territory_ranking_chart", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(territorial, "build_infrastructure_distribution_chart", lambda *_args, **_kwargs: object())
    graph = type("FakePedestrianGraph", (), {"graph": {"crs": "EPSG:32629"}})()
    monkeypatch.setattr(territorial, "load_pedestrian_graph", lambda _path: graph)
    routing_calls = []

    def fake_accessibility(_graph, station_gdf, thresholds_min, walking_speed_kmh):
        routing_calls.append((thresholds_min, walking_speed_kmh))
        return pd.DataFrame(
            {
                "station_id": station_gdf["station_id"].tolist(),
                "transport_layer": station_gdf["transport_layer"].tolist(),
                "coverage_status": [COVERAGE_WITHIN] * len(station_gdf),
                "snap_distance_m": [20.0] * len(station_gdf),
                "nearest_node": list(range(len(station_gdf))),
                "reachable_5min_nodes": [5.0] * len(station_gdf),
                "walking_distance_5min_km": [0.375] * len(station_gdf),
            }
        )

    monkeypatch.setattr(territorial, "compute_station_accessibility", fake_accessibility)
    coverage_perimeter = gpd.GeoSeries(
        [Polygon([(-7.8, 33.1), (-7.4, 33.1), (-7.4, 33.5), (-7.8, 33.5)])],
        crs="EPSG:4326",
    ).to_crs("EPSG:32629").iloc[0]
    monkeypatch.setattr(
        territorial,
        "graph_coverage_perimeter",
        lambda *_args, **_kwargs: coverage_perimeter,
    )
    real_path_exists = Path.exists
    monkeypatch.setattr(
        Path,
        "exists",
        lambda path: True
        if path.name == "casablanca_walk.graphml"
        else real_path_exists(path),
    )
    rendered_tables: list[pd.DataFrame] = []

    territorial.render_section_09_territorial(
        mobility,
        mobility,
        style_figure=lambda fig, _height: fig,
        render_plotly=lambda *_args, **_kwargs: None,
        render_dataframe=lambda frame: rendered_tables.append(frame),
        styled_table=lambda frame: frame,
        section_intro=lambda *_args, **_kwargs: None,
    )

    assert len(fake_st.tab_labels) == 4
    assert fake_st.metrics
    assert any("Accessibilité piétonne" in message for message in fake_st.messages)
    assert any("Couverture des zones tampons" in message for message in fake_st.messages)
    assert rendered_tables
    assert fake_st.session_state["geo_last_territory_key"] == "all|all"
    payload = fake_st.session_state["pedestrian_accessibility_payload"]
    assert len(payload["stations_network"]) == 3
    assert payload["accessibility_df"]["coverage_status"].tolist() == [COVERAGE_WITHIN] * 3
    assert routing_calls == [((5, 10, 15), 4.5)]
