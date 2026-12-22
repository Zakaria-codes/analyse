"""Pedestrian-network accessibility analytics for Casablanca.

Distances are shortest-path distances on the OSM walking graph (metres), not
Euclidean buffers. Service-area polygons are cartographic approximations made
by buffering reachable network edges; they are not population coverage.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable

import geopandas as gpd
import networkx as nx
import osmnx as ox
import pandas as pd
from pyproj import CRS
from shapely.geometry import GeometryCollection, LineString, MultiPoint
from shapely.ops import unary_union

METRIC_CRS = "EPSG:32629"
DEFAULT_WALKING_SPEED_KMH = 4.5
DEFAULT_THRESHOLDS_MIN = (5, 10, 15)
DEFAULT_COVERAGE_MARGIN_M = 500.0

COVERAGE_WITHIN = "within_graph_coverage"
COVERAGE_SUSPICIOUS = "suspicious_snap_distance"
COVERAGE_OUTSIDE = "outside_graph_coverage"
COVERAGE_INVALID = "invalid_geometry"
COVERAGE_UNSUPPORTED = "unsupported_geometry"


def _is_metric_projected_crs(crs: CRS) -> bool:
    return (
        crs.is_projected
        and len(crs.axis_info) >= 2
        and all(
            axis.unit_conversion_factor is not None
            and math.isclose(axis.unit_conversion_factor, 1.0)
            for axis in crs.axis_info[:2]
        )
    )


def load_pedestrian_graph(path: str | Path, target_crs: str = METRIC_CRS) -> nx.MultiDiGraph:
    """Load a locally cached OSMnx GraphML graph and project it to metric CRS."""
    graph_path = Path(path)
    if not graph_path.is_file():
        raise FileNotFoundError(
            f"Pedestrian graph not found: {graph_path}. "
            "Run scripts/collect_pedestrian_network.py first."
        )
    graph = ox.load_graphml(filepath=graph_path)
    if graph.number_of_nodes() == 0 or graph.number_of_edges() == 0:
        raise ValueError("The pedestrian graph is empty.")
    graph_crs = graph.graph.get("crs")
    if graph_crs is None:
        raise ValueError("The pedestrian graph has no CRS metadata.")
    target = CRS.from_user_input(target_crs)
    if not _is_metric_projected_crs(target):
        raise ValueError("target_crs must be a projected CRS with metre units.")
    if CRS.from_user_input(graph_crs) != target:
        graph = ox.project_graph(graph, to_crs=target.to_string())
    _validate_graph(graph)
    return graph


def _validate_graph(graph: nx.MultiDiGraph) -> None:
    if not isinstance(graph, (nx.MultiDiGraph, nx.MultiGraph)):
        raise TypeError("graph must be a NetworkX MultiGraph or MultiDiGraph.")
    if graph.number_of_nodes() == 0 or graph.number_of_edges() == 0:
        raise ValueError("graph must contain at least one node and one edge.")
    graph_crs = graph.graph.get("crs")
    if not graph_crs:
        raise ValueError("graph must declare its coordinate reference system.")
    if not _is_metric_projected_crs(CRS.from_user_input(graph_crs)):
        raise ValueError("graph must use a projected CRS with metre units.")
    for _u, _v, data in graph.edges(data=True):
        try:
            length = float(data["length"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("every pedestrian edge must have a length in metres.") from exc
        if not math.isfinite(length) or length < 0:
            raise ValueError("pedestrian edge lengths must be finite and non-negative.")
    for data in graph.nodes.values():
        try:
            x, y = float(data["x"]), float(data["y"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("every pedestrian graph node must have x/y coordinates.") from exc
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError("pedestrian graph node coordinates must be finite.")


def graph_coverage_perimeter(
    graph: nx.MultiDiGraph,
    margin_m: float = DEFAULT_COVERAGE_MARGIN_M,
):
    """Return an approximate node-hull screening perimeter, not an OSM boundary."""
    _validate_graph(graph)
    if not math.isfinite(margin_m) or margin_m < 0:
        raise ValueError("margin_m must be a finite, non-negative distance.")
    node_hull = MultiPoint(
        [(float(data["x"]), float(data["y"])) for data in graph.nodes.values()]
    ).convex_hull
    return node_hull.buffer(margin_m)


def classify_station_coverage(
    graph: nx.MultiDiGraph,
    stations_gdf: gpd.GeoDataFrame,
    snap_threshold_m: float = DEFAULT_COVERAGE_MARGIN_M,
) -> gpd.GeoDataFrame:
    """Keep every input station and classify it against an approximate spatial footprint.

    The footprint is the graph-node convex hull buffered by ``snap_threshold_m``.
    It is not an official OSM boundary or proof of network continuity. Within
    the perimeter, a station is suspicious if its nearest-node distance still
    exceeds the same threshold.
    """
    _validate_graph(graph)
    if not isinstance(stations_gdf, gpd.GeoDataFrame):
        raise TypeError("stations_gdf must be a GeoDataFrame.")
    if stations_gdf.empty:
        raise ValueError("stations_gdf must contain at least one station.")
    if stations_gdf.crs is None:
        raise ValueError("stations_gdf must declare a CRS.")
    if not math.isfinite(snap_threshold_m) or snap_threshold_m <= 0:
        raise ValueError("snap_threshold_m must be a positive finite distance.")

    stations = stations_gdf.to_crs(graph.graph["crs"]).copy()
    perimeter = graph_coverage_perimeter(graph, margin_m=snap_threshold_m)
    geometries = stations.geometry
    nearest_nodes: list[object] = [pd.NA] * len(stations)
    snap_distances = [float("nan")] * len(stations)
    statuses = [COVERAGE_INVALID] * len(stations)
    valid_positions: list[int] = []

    for position, geometry in enumerate(geometries):
        if geometry is None or geometry.is_empty or not geometry.is_valid:
            continue
        if geometry.geom_type != "Point":
            statuses[position] = COVERAGE_UNSUPPORTED
            continue
        if not math.isfinite(geometry.x) or not math.isfinite(geometry.y):
            continue
        valid_positions.append(position)

    if valid_positions:
        valid_geometries = geometries.iloc[valid_positions]
        nodes, distances = ox.distance.nearest_nodes(
            graph,
            X=valid_geometries.x.to_numpy(),
            Y=valid_geometries.y.to_numpy(),
            return_dist=True,
        )
        for position, geometry, node, distance in zip(
            valid_positions, valid_geometries, nodes, distances
        ):
            distance = float(distance)
            nearest_nodes[position] = node
            snap_distances[position] = distance
            if not perimeter.covers(geometry):
                statuses[position] = COVERAGE_OUTSIDE
            elif distance > snap_threshold_m:
                statuses[position] = COVERAGE_SUSPICIOUS
            else:
                statuses[position] = COVERAGE_WITHIN

    stations["nearest_node"] = nearest_nodes
    stations["snap_distance_m"] = snap_distances
    stations["coverage_status"] = statuses
    return stations


def _station_identifier(row: pd.Series, index: object) -> str:
    for column in ("station_id", "osm_id", "id", "station_name", "name", "name_fr", "nom"):
        value = row.get(column)
        if pd.notna(value) and str(value).strip():
            return str(value).strip()
    return str(index)


def _station_name(row: pd.Series) -> str | None:
    for column in ("station_name", "name", "name_fr", "nom"):
        value = row.get(column)
        if pd.notna(value) and str(value).strip():
            return str(value).strip()
    return None


def _reachable_nodes(
    graph: nx.MultiDiGraph,
    source_node: int,
    cutoff_m: float,
) -> dict[int, float]:
    return nx.single_source_dijkstra_path_length(
        graph, source=source_node, cutoff=cutoff_m, weight="length"
    )


def _physical_link_key(
    u: object,
    v: object,
    edge_data: dict[str, object],
) -> tuple[frozenset, tuple[str, ...]]:
    osmids = edge_data.get("osmid")
    if isinstance(osmids, (list, tuple, set)):
        way_ids = tuple(sorted(str(osmid) for osmid in osmids))
    elif osmids is None:
        way_ids = ()
    else:
        way_ids = (str(osmids),)
    return frozenset((u, v)), way_ids


def compute_station_accessibility(
    graph: nx.MultiDiGraph,
    stations_gdf: gpd.GeoDataFrame,
    thresholds_min: Iterable[int] = DEFAULT_THRESHOLDS_MIN,
    walking_speed_kmh: float = DEFAULT_WALKING_SPEED_KMH,
) -> pd.DataFrame:
    """Compute network reach while retaining stations outside graph coverage.

    Reachable-edge counts represent unique undirected node links, even when
    the walking graph stores a bidirectional link as two directed arcs.
    Stations classified outside coverage or with suspicious snaps retain their
    metadata but receive missing accessibility counts rather than misleading
    zeroes.
    """
    if stations_gdf is None:
        raise ValueError("stations_gdf must contain at least one station.")
    if not math.isfinite(walking_speed_kmh) or walking_speed_kmh <= 0:
        raise ValueError("walking_speed_kmh must be positive.")

    threshold_values = list(thresholds_min)
    if any(not math.isfinite(value) or int(value) != value for value in threshold_values):
        raise ValueError("thresholds_min must contain positive integer minutes.")
    thresholds = sorted({int(value) for value in threshold_values})
    if not thresholds or thresholds[0] <= 0:
        raise ValueError("thresholds_min must contain positive minute values.")

    stations = classify_station_coverage(graph, stations_gdf)
    rows: list[dict[str, object]] = []
    for index, station in stations.iterrows():
        status = station["coverage_status"]
        node = station["nearest_node"]
        snap_distance = station["snap_distance_m"]
        row: dict[str, object] = {
            "station_id": _station_identifier(station, index),
            "station_name": _station_name(station),
            "transport_mode": station.get("mode"),
            "transport_layer": station.get("transport_layer"),
            "province_name": station.get("province_name"),
            "nearest_node": str(node) if pd.notna(node) else pd.NA,
            "snap_distance_m": (
                round(float(snap_distance), 1) if pd.notna(snap_distance) else pd.NA
            ),
            "coverage_status": status,
        }
        if status != COVERAGE_WITHIN:
            for minutes in thresholds:
                row[f"reachable_nodes_{minutes}min"] = pd.NA
                row[f"reachable_edges_{minutes}min"] = pd.NA
                row[f"walking_distance_{minutes}min_km"] = pd.NA
            rows.append(row)
            continue

        snap_distance = float(snap_distance)
        max_budget_m = walking_speed_kmh * 1000 / 60 * thresholds[-1]
        distances = _reachable_nodes(graph, node, max(max_budget_m - snap_distance, 0))
        edge_costs: dict[tuple[frozenset, tuple[str, ...]], float] = {}
        for u, source_distance in distances.items():
            for v, keyed_edges in graph[u].items():
                for data in keyed_edges.values():
                    edge_cost = source_distance + float(data["length"]) + snap_distance
                    if edge_cost > max_budget_m:
                        continue
                    link = _physical_link_key(u, v, data)
                    edge_costs[link] = min(edge_cost, edge_costs.get(link, math.inf))
        for minutes in thresholds:
            budget_m = walking_speed_kmh * 1000 / 60 * minutes
            reachable = {n for n, distance in distances.items()
                         if distance + snap_distance <= budget_m}
            row[f"reachable_nodes_{minutes}min"] = len(reachable)
            row[f"reachable_edges_{minutes}min"] = sum(
                1 for edge_cost in edge_costs.values() if edge_cost <= budget_m
            )
            row[f"walking_distance_{minutes}min_km"] = round(budget_m / 1000, 2)
        rows.append(row)
    return pd.DataFrame(rows)


def build_station_service_area(
    graph: nx.MultiDiGraph,
    station: gpd.GeoSeries | gpd.GeoDataFrame,
    minutes: int = 10,
    walking_speed_kmh: float = DEFAULT_WALKING_SPEED_KMH,
    edge_buffer_m: float = 20.0,
):
    """Return a conservative visual corridor around network edges reachable in time.

    The returned geometry is in the graph CRS. It is not a true pedestrian
    isochrone polygon: it buffers reachable street segments for map display.
    """
    if not isinstance(station, (gpd.GeoSeries, gpd.GeoDataFrame)):
        raise TypeError("station must be a one-feature GeoSeries or GeoDataFrame.")
    if len(station) != 1:
        raise ValueError("station must contain exactly one feature.")
    if station.crs is None:
        raise ValueError("station must declare a CRS.")
    if (
        not math.isfinite(walking_speed_kmh)
        or not math.isfinite(edge_buffer_m)
        or not math.isfinite(minutes)
        or minutes <= 0
        or walking_speed_kmh <= 0
        or edge_buffer_m <= 0
    ):
        raise ValueError("minutes, walking speed and edge buffer must be positive.")

    station_frame = (
        gpd.GeoDataFrame(geometry=station, crs=station.crs)
        if isinstance(station, gpd.GeoSeries)
        else station
    )
    classified = classify_station_coverage(graph, station_frame)
    coverage_status = classified.iloc[0]["coverage_status"]
    if coverage_status in (COVERAGE_OUTSIDE, COVERAGE_SUSPICIOUS):
        return GeometryCollection()
    if coverage_status != COVERAGE_WITHIN:
        raise ValueError("station must have a valid, non-empty point geometry.")

    point = classified.geometry.iloc[0]
    source = classified.iloc[0]["nearest_node"]
    snap_distance = classified.iloc[0]["snap_distance_m"]
    budget_m = walking_speed_kmh * 1000 / 60 * minutes - snap_distance
    if budget_m <= 0:
        return GeometryCollection()

    distances = _reachable_nodes(graph, source, budget_m)
    edge_buffers = []
    for u, v, data in graph.edges(data=True):
        if u not in distances or distances[u] + float(data["length"]) > budget_m:
            continue
        geometry = data.get("geometry")
        if geometry is None:
            geometry = LineString([
                (graph.nodes[u]["x"], graph.nodes[u]["y"]),
                (graph.nodes[v]["x"], graph.nodes[v]["y"]),
            ])
        if not geometry.is_empty:
            edge_buffers.append(geometry.buffer(edge_buffer_m))
    if not edge_buffers:
        return GeometryCollection()
    return unary_union(edge_buffers).buffer(0)


def accessibility_methodology() -> str:
    """Return the user-facing methodological disclaimer."""
    return (
        "Distances de plus court chemin sur le réseau piéton OSM, à vitesse "
        "constante de 4,5 km/h. Les surfaces affichées sont des corridors "
        "cartographiques obtenus par tamponnage des segments accessibles ; "
        "elles ne constituent ni une isochrone piétonne exacte, ni une mesure "
        "de population desservie. La qualité dépend de l'exhaustivité OSM."
    )
