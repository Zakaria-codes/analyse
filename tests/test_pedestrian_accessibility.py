"""Unit tests for graph-based pedestrian accessibility."""
from collections import Counter

import folium
import geopandas as gpd
import networkx as nx
import osmnx as ox
import pandas as pd
import pytest
from pyproj import CRS
from shapely.geometry import LineString, Point

from src.pedestrian_accessibility import (
    COVERAGE_INVALID,
    COVERAGE_OUTSIDE,
    COVERAGE_SUSPICIOUS,
    COVERAGE_UNSUPPORTED,
    COVERAGE_WITHIN,
    accessibility_methodology,
    build_station_service_area,
    classify_station_coverage,
    compute_station_accessibility,
    graph_coverage_perimeter,
    load_pedestrian_graph,
)
from src.section_09_territorial import (
    _build_station_coverage_map,
    _missing_station_layers,
    _station_coverage_counts,
)


@pytest.fixture
def walking_graph():
    graph = nx.MultiDiGraph(crs="EPSG:32629")
    graph.add_node(1, x=500000.0, y=3700000.0)
    graph.add_node(2, x=500100.0, y=3700000.0)
    graph.add_node(3, x=500200.0, y=3700000.0)
    graph.add_edge(1, 2, length=100.0, geometry=LineString([
        (500000.0, 3700000.0), (500100.0, 3700000.0)
    ]))
    graph.add_edge(2, 3, length=100.0, geometry=LineString([
        (500100.0, 3700000.0), (500200.0, 3700000.0)
    ]))
    return graph


@pytest.fixture
def stations():
    return gpd.GeoDataFrame(
        {"name": ["Station test"]},
        geometry=[Point(500000.0, 3700000.0)],
        crs="EPSG:32629",
    )


def test_accessibility_counts_reachable_network(walking_graph, stations):
    result = compute_station_accessibility(
        walking_graph, stations, thresholds_min=[1], walking_speed_kmh=6.0
    )
    assert len(result) == 1
    assert result.loc[0, "station_id"] == "Station test"
    assert result.loc[0, "reachable_nodes_1min"] == 2
    assert result.loc[0, "reachable_edges_1min"] == 1


def test_service_area_is_polygonal_and_non_empty(walking_graph, stations):
    area = build_station_service_area(
        walking_graph, stations.iloc[[0]], minutes=1, walking_speed_kmh=6.0
    )
    assert not area.is_empty
    assert area.area > 0


def test_bidirectional_arcs_count_as_one_physical_link(walking_graph, stations):
    walking_graph.add_edge(2, 1, length=100.0)
    result = compute_station_accessibility(
        walking_graph, stations, thresholds_min=[2], walking_speed_kmh=6.0
    )
    assert result.loc[0, "reachable_nodes_2min"] == 3
    assert result.loc[0, "reachable_edges_2min"] == 2


def test_parallel_osm_ways_count_separately_and_reverse_arcs_once(stations):
    graph = nx.MultiDiGraph(crs="EPSG:32629")
    graph.add_node(1, x=500000.0, y=3700000.0)
    graph.add_node(2, x=500100.0, y=3700000.0)
    graph.add_edge(1, 2, length=100.0, osmid=[20, 10])
    graph.add_edge(2, 1, length=100.0, osmid=[10, 20])
    graph.add_edge(1, 2, length=100.0, osmid=30)
    graph.add_edge(2, 1, length=100.0, osmid=30)

    result = compute_station_accessibility(
        graph, stations, thresholds_min=[2], walking_speed_kmh=6.0
    )

    assert result.loc[0, "reachable_edges_2min"] == 2


def test_result_preserves_source_station_identity(walking_graph):
    station = gpd.GeoDataFrame(
        {
            "osm_id": ["node:123"],
            "station_name": ["Casa Test"],
            "mode": ["tram"],
        },
        geometry=[Point(500000.0, 3700000.0)],
        crs="EPSG:32629",
    )

    result = compute_station_accessibility(walking_graph, station, thresholds_min=[1])

    assert result.loc[0, "station_id"] == "node:123"
    assert result.loc[0, "station_name"] == "Casa Test"
    assert result.loc[0, "transport_mode"] == "tram"


def test_batch_station_snapping_preserves_feature_order(walking_graph):
    stations = gpd.GeoDataFrame(
        {"osm_id": ["node:1", "node:3"]},
        geometry=[
            Point(500000.0, 3700000.0),
            Point(500200.0, 3700000.0),
        ],
        crs="EPSG:32629",
    )

    result = compute_station_accessibility(walking_graph, stations, thresholds_min=[1])

    assert result["nearest_node"].tolist() == ["1", "3"]
    assert result["snap_distance_m"].tolist() == [0.0, 0.0]


def test_rejects_geographic_graph_crs(walking_graph, stations):
    walking_graph.graph["crs"] = "EPSG:4326"
    with pytest.raises(ValueError, match="projected CRS"):
        compute_station_accessibility(walking_graph, stations)


def test_empty_service_area_for_no_outbound_reachable_edges(walking_graph, stations):
    station_at_dead_end = gpd.GeoDataFrame(
        geometry=[Point(500200.0, 3700000.0)], crs="EPSG:32629"
    )
    area = build_station_service_area(
        walking_graph, station_at_dead_end, minutes=1, walking_speed_kmh=6.0
    )
    assert area.is_empty


def test_load_projects_graphml_to_metric_crs(tmp_path):
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    graph.add_node(1, x=-7.6, y=33.5)
    graph.add_node(2, x=-7.599, y=33.5)
    graph.add_edge(1, 2, length=100.0)
    graph_path = tmp_path / "walking.graphml"
    ox.save_graphml(graph, filepath=graph_path)

    projected = load_pedestrian_graph(graph_path)

    assert CRS.from_user_input(projected.graph["crs"]) == CRS.from_epsg(32629)
    assert 600_000 < projected.nodes[1]["x"] < 700_000


def test_service_area_excludes_edges_whose_cost_exceeds_budget():
    graph = nx.MultiDiGraph(crs="EPSG:32629")
    graph.add_node(1, x=500000.0, y=3700000.0)
    graph.add_node(2, x=500020.0, y=3700000.0)
    graph.add_node(3, x=500040.0, y=3700000.0)
    graph.add_edge(1, 2, length=20.0)
    graph.add_edge(
        1, 3, length=40.0,
        geometry=LineString([
            (500000.0, 3700000.0),
            (500020.0, 3700100.0),
            (500040.0, 3700000.0),
        ]),
    )
    graph.add_edge(2, 3, length=200.0)
    station = gpd.GeoDataFrame(
        geometry=[Point(500000.0, 3700000.0)], crs="EPSG:32629"
    )

    area = build_station_service_area(
        graph, station, minutes=1, walking_speed_kmh=6.0, edge_buffer_m=2.0
    )

    assert not area.covers(Point(500030.0, 3700000.0))


def test_missing_graphml_raises_actionable_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="Run scripts/collect_pedestrian_network.py"):
        load_pedestrian_graph(tmp_path / "missing.graphml")


def test_empty_graphml_is_rejected(tmp_path):
    graph_path = tmp_path / "empty.graphml"
    ox.save_graphml(nx.MultiDiGraph(crs="EPSG:4326"), filepath=graph_path)

    with pytest.raises(ValueError, match="empty"):
        load_pedestrian_graph(graph_path)


def test_missing_station_layers_are_identified():
    layers = {
        "tramway_stations": gpd.GeoDataFrame(geometry=[], crs="EPSG:4326"),
        "busway_stations": None,
        "railway_stations": gpd.GeoDataFrame(
            geometry=[Point(-7.6, 33.5)], crs="EPSG:4326"
        ),
    }

    assert _missing_station_layers(layers) == [
        "tramway_stations",
        "busway_stations",
    ]


def test_missing_layer_coverage_counts_remain_missing_not_zero():
    accessibility = pd.DataFrame(
        {
            "transport_layer": ["tramway_stations"],
            "coverage_status": [COVERAGE_WITHIN],
        }
    )

    counts = _station_coverage_counts(
        accessibility,
        missing_layers=["busway_stations", "railway_stations"],
    )

    assert counts.loc["Tramway", "Dans enveloppe + snap ≤500 m"] == 1
    assert counts.loc["Tramway", "Total"] == 1
    assert counts.loc["Busway"].isna().all()
    assert counts.loc["Railway"].isna().all()


def test_rejects_missing_crs(walking_graph):
    no_crs = gpd.GeoDataFrame(geometry=[Point(0, 0)])
    with pytest.raises(ValueError, match="CRS"):
        compute_station_accessibility(walking_graph, no_crs)


def test_rejects_empty_station_set(walking_graph, stations):
    empty = stations.iloc[0:0]
    with pytest.raises(ValueError, match="at least one station"):
        compute_station_accessibility(walking_graph, empty)


def test_retains_null_station_geometry_with_explicit_status(walking_graph):
    stations = gpd.GeoDataFrame(geometry=[None], crs="EPSG:32629")
    result = compute_station_accessibility(
        walking_graph, stations, thresholds_min=[1]
    )

    assert len(result) == 1
    assert result.loc[0, "coverage_status"] == COVERAGE_INVALID
    assert pd.isna(result.loc[0, "reachable_nodes_1min"])


def test_retains_non_point_station_geometry_with_explicit_status(walking_graph):
    stations = gpd.GeoDataFrame(
        geometry=[LineString([(500000.0, 3700000.0), (500100.0, 3700000.0)])],
        crs="EPSG:32629",
    )
    result = compute_station_accessibility(
        walking_graph, stations, thresholds_min=[1]
    )

    assert len(result) == 1
    assert result.loc[0, "coverage_status"] == COVERAGE_UNSUPPORTED
    assert pd.isna(result.loc[0, "reachable_nodes_1min"])


def test_classifies_stations_by_graph_coverage_and_retains_all_rows(walking_graph):
    stations = gpd.GeoDataFrame(
        {
            "osm_id": ["within", "suspicious", "outside"],
            "mode": ["tram", "tram", "tram"],
        },
        geometry=[
            Point(500000.0, 3700000.0),
            Point(505000.0, 3705000.0),
            Point(520000.0, 3700000.0),
        ],
        crs="EPSG:32629",
    )
    sparse_graph = nx.MultiDiGraph(crs="EPSG:32629")
    for node, x, y in (
        (1, 500000.0, 3700000.0),
        (2, 510000.0, 3700000.0),
        (3, 510000.0, 3710000.0),
        (4, 500000.0, 3710000.0),
    ):
        sparse_graph.add_node(node, x=x, y=y)
    sparse_graph.add_edges_from(
        [(1, 2, {"length": 10000.0}), (2, 3, {"length": 10000.0}),
         (3, 4, {"length": 10000.0}), (4, 1, {"length": 10000.0})]
    )

    classified = classify_station_coverage(sparse_graph, stations)
    result = compute_station_accessibility(
        sparse_graph, stations, thresholds_min=[1], walking_speed_kmh=6.0
    )

    assert classified["coverage_status"].tolist() == [
        COVERAGE_WITHIN,
        COVERAGE_SUSPICIOUS,
        COVERAGE_OUTSIDE,
    ]
    assert classified["osm_id"].tolist() == ["within", "suspicious", "outside"]
    assert classified["mode"].tolist() == ["tram", "tram", "tram"]
    assert result["station_id"].tolist() == ["within", "suspicious", "outside"]
    assert result["coverage_status"].tolist() == [
        COVERAGE_WITHIN,
        COVERAGE_SUSPICIOUS,
        COVERAGE_OUTSIDE,
    ]
    assert pd.notna(result.loc[0, "reachable_nodes_1min"])
    assert pd.isna(result.loc[1, "reachable_nodes_1min"])
    assert pd.isna(result.loc[2, "reachable_nodes_1min"])


def test_220_stations_preserve_results_and_map_each_status_once():
    graph = nx.MultiDiGraph(crs="EPSG:32629")
    for node, x, y in (
        (1, 500000.0, 3700000.0),
        (2, 510000.0, 3700000.0),
        (3, 510000.0, 3710000.0),
        (4, 500000.0, 3710000.0),
    ):
        graph.add_node(node, x=x, y=y)
    graph.add_edges_from(
        [
            (1, 2, {"length": 10000.0}),
            (2, 3, {"length": 10000.0}),
            (3, 4, {"length": 10000.0}),
            (4, 1, {"length": 10000.0}),
        ]
    )
    geometries = (
        [Point(500000.0, 3700000.0)] * 185
        + [Point(505000.0, 3705000.0)] * 4
        + [Point(520000.0, 3700000.0)] * 31
    )
    stations = gpd.GeoDataFrame(
        {
            "osm_id": [f"station-{index:03d}" for index in range(220)],
            "station_name": [f"Station {index:03d}" for index in range(220)],
            "mode": ["tram"] * 220,
            "transport_layer": ["tramway_stations"] * 220,
        },
        geometry=geometries,
        crs="EPSG:32629",
    )

    results = compute_station_accessibility(graph, stations)
    map_data = stations.copy()
    map_data["coverage_status"] = results["coverage_status"].to_numpy()
    map_data["snap_distance_m"] = results["snap_distance_m"].to_numpy()
    map_data["nearest_node"] = results["nearest_node"].to_numpy()
    coverage_map = _build_station_coverage_map(
        map_data, graph_coverage_perimeter(graph)
    )

    assert len(results) == 220
    assert results["station_id"].is_unique
    assert results["coverage_status"].notna().all()
    assert Counter(results["coverage_status"]) == {
        COVERAGE_WITHIN: 185,
        COVERAGE_SUSPICIOUS: 4,
        COVERAGE_OUTSIDE: 31,
    }
    reachable_columns = [
        column for column in results.columns
        if column.startswith(("reachable_", "walking_distance_"))
    ]
    within = results["coverage_status"] == COVERAGE_WITHIN
    not_routed = results["coverage_status"].isin(
        [COVERAGE_SUSPICIOUS, COVERAGE_OUTSIDE]
    )
    assert results.loc[within, reachable_columns].notna().all().all()
    assert results.loc[not_routed, reachable_columns].isna().all().all()

    marker_groups = {
        layer.layer_name: [
            child
            for child in layer._children.values()
            if isinstance(child, folium.vector_layers.CircleMarker)
        ]
        for layer in coverage_map._children.values()
        if isinstance(layer, folium.map.FeatureGroup)
    }
    expected_groups = {
        "Dans l'enveloppe + snap ≤ 500 m (calcul possible)": (185, "#16A34A"),
        "Dans l'enveloppe + snap > 500 m (à vérifier)": (4, "#D97706"),
        "Hors enveloppe du graphe local (résultat N/D)": (31, "#DC2626"),
    }
    assert len(marker_groups) == 5
    all_markers = []
    for layer_name, (expected_count, expected_color) in expected_groups.items():
        markers = marker_groups[layer_name]
        assert len(markers) == expected_count
        assert {marker.options["color"] for marker in markers} == {expected_color}
        for marker in markers:
            children = {child._name: child for child in marker._children.values()}
            assert "Tooltip" in children
            assert "Popup" in children
            all_markers.append((marker, children["Tooltip"].text))
    assert len(all_markers) == 220
    assert len({tooltip for _marker, tooltip in all_markers}) == 220
    layer_control = next(
        child
        for child in coverage_map._children.values()
        if isinstance(child, folium.map.LayerControl)
    )
    assert layer_control.options["collapsed"] is True


def test_rejects_fractional_time_threshold(walking_graph, stations):
    with pytest.raises(ValueError, match="integer minutes"):
        compute_station_accessibility(walking_graph, stations, thresholds_min=[1.5])


def test_rejects_invalid_speed(walking_graph, stations):
    with pytest.raises(ValueError, match="positive"):
        compute_station_accessibility(walking_graph, stations, walking_speed_kmh=0)


def test_methodology_discloses_approximation():
    note = accessibility_methodology().lower()
    assert "ne constitue" in note
    assert "osm" in note
