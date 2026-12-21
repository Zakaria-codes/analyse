from __future__ import annotations

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Point, Polygon

from src.geo_visualization import (
    build_gis_map,
    build_infrastructure_distribution_chart,
    build_territory_ranking_chart,
)


def _gdf(rows: list[dict], geometry, crs: str = "EPSG:4326") -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(rows, geometry=geometry, crs=crs)


def test_full_infrastructure_map_renders_layers_tooltips_and_selected_extent() -> None:
    polygon = Polygon([(-8, 32), (-7, 32), (-7, 34), (-8, 34)])
    line = LineString([(-7.7, 33.2), (-7.6, 33.3)])
    province_rows = [
        {
            "territory_id": territory_id,
            "short_name": territory_id.title(),
            "name_fr": territory_id.title(),
            "territory_type": "Province",
            "area_km2": 1200.0,
            "value": float(index + 1),
            "period_used": "2024",
            "dominant_status": "Officiel",
            "obs_count": 12,
            "source_ref": "Source locale",
        }
        for index, territory_id in enumerate(
            ["casablanca", "berrechid", "settat", "mediouna", "benslimane"]
        )
    ]
    provinces = _gdf(province_rows, [polygon] * len(province_rows))
    layers = {
        "region": _gdf([{"name_fr": "Casablanca-Settat", "iso_code": "MA-06", "area_km2": 20000}], [polygon]),
        "provinces": provinces,
        "municipalities": _gdf(
            [{"municipality_id": "muni-1", "name_fr": "Commune 1", "province_name": "Casablanca", "area_km2": 25.0, "province_id": "casablanca"}],
            [polygon],
        ),
        "tramway_routes": _gdf(
            [{"name": "Ligne T1", "line_code": "T1", "operator": "Opérateur", "opening_date": "2012-12-12", "length_km": 10.0}],
            [line],
        ),
        "tramway_stations": _gdf(
            [{"station_name": "Tramway Centre", "lines": "T1", "province_name": "Casablanca"}],
            [Point(-7.6, 33.3)],
        ),
        "busway_routes": _gdf(
            [{"name": "Ligne BW1", "line_code": "BW1", "operator": "Opérateur", "opening_date": "2024-03-01", "length_km": 5.0}],
            [line],
        ),
        "busway_stations": _gdf(
            [{"station_name": "Busway Centre", "lines": "BW1", "province_name": "Casablanca"}],
            [Point(-7.61, 33.31)],
        ),
        "railway_routes": _gdf([{"name": "Voie ONCF", "operator": "ONCF", "length_km": 30.0}], [line]),
        "railway_stations": _gdf(
            [{"station_name": "Gare Centre", "station_type": "Gare", "operator": "ONCF", "province_name": "Casablanca"}],
            [Point(-7.62, 33.32)],
        ),
        "highways": _gdf(
            [
                {"name": "A3", "line_code": "A3", "segment": "Autoroute_A3_A31", "operator": "ADM", "opening_date": "2010-01-01", "length_km": 20.0},
            ],
            [line],
        ),
        "highway_nodes": _gdf(
            [{"node_type": "Péage", "node_name": "Péage 1", "province_name": "Casablanca", "osm_id": "1"}],
            [Point(-7.63, 33.33)],
        ),
        "major_roads": _gdf(
            [{"name": "Route nationale", "road_category": "Route Nationale", "length_km": 8.0}],
            [line],
        ),
    }
    layers["buffers"] = _gdf(
        [{"label": "500 m", "covered_area_km2": 2.0}],
        [polygon],
    )
    corridors = pd.DataFrame(
        [
            {
                "Segment": segment,
                "Zone": zone,
                "Flux journalier moyen": 1000.0,
                "Unité flux": "voyageurs/j",
                "Voyageurs / mois moyen": 30000.0,
                "Saturation moyenne (%)": 65.0,
                "Temps moyen (min)": 15.0,
                "Statut dominant": "Officiel",
                "Réseau": segment,
                "Source": "Source locale",
            }
            for segment, zone in [
                ("Tramway_Casa", "Casablanca"),
                ("Busway_Casa", "Casablanca"),
                ("Bus_Casa", "Casablanca"),
                ("TNR_Casa_Settat", "Settat"),
                ("Autoroute_A3_A31", "Berrechid"),
                ("Trafic_Routier_Postes_Permanents", "Mediouna"),
                ("Train_Regional_ONCF", "Settat"),
            ]
        ]
    )
    active_layers = {key: True for key in layers}

    fmap = build_gis_map(
        layers,
        "Carte de la demande de mobilité",
        active_layers,
        provinces_indicator_gdf=provinces,
        indicator_meta={"unit": "voyageurs", "indicator_label": "Flux"},
        corridor_metrics_df=corridors,
        buffer_gdf=layers["buffers"],
        selected_province_id="casablanca",
        selected_municipality_id="muni-1",
        use_clustering=False,
        auto_fit_bounds=True,
    )
    rendered = fmap.get_root().render()

    for label in (
        "Casablanca-Settat",
        "Ligne T1",
        "Ligne BW1",
        "Gare Centre",
        "Tramway Centre",
        "Busway Centre",
        "Péage 1",
        "Route nationale",
        "Tramway_Casa (Casablanca)",
    ):
        assert label in rendered
    assert "Tampon vol" in rendered
    assert "Recherche" in rendered or "Rechercher une province" in rendered


def test_saturation_and_chart_edges() -> None:
    polygon = Polygon([(-8, 32), (-7, 32), (-7, 34), (-8, 34)])
    provinces = _gdf(
        [
            {"territory_id": "casablanca", "short_name": "Casa", "name_fr": "Casablanca", "territory_type": "Province", "area_km2": 1.0, "value": 20.0}
        ],
        [polygon],
    )
    highways = _gdf(
        [{"name": "A3", "line_code": "A3", "segment": "Autoroute_A3_A31", "length_km": 10.0}],
        [LineString([(-7.7, 33.2), (-7.6, 33.3)])],
    )
    metrics = pd.DataFrame(
        [{"Segment": "Autoroute_A3_A31", "Saturation moyenne (%)": 90.0}]
    )
    fmap = build_gis_map(
        {"provinces": provinces, "highways": highways},
        "Carte de saturation",
        {"provinces": True, "highways": True},
        corridor_metrics_df=metrics,
        auto_fit_bounds=True,
    )
    rendered = fmap.get_root().render()
    assert "Échelle saturation" in rendered
    assert "#DC2626" in rendered

    ranked = build_territory_ranking_chart(
        pd.DataFrame({"Territoire": ["B", "A"], "value": [0.0, 0.0]}),
        "value",
        "Classement",
    )
    assert list(ranked.data[0].y) == ["B", "A"]
    assert ranked.layout.xaxis.range is None

    distribution = build_infrastructure_distribution_chart({"km_tramway": 3.0})
    assert len(distribution.data) == 4
    tramway_trace = next(trace for trace in distribution.data if trace.name == "Tramway (T1–T4)")
    assert list(tramway_trace.y) == [3.0]
