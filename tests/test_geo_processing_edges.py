from __future__ import annotations

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, Polygon

from src.geo_processing import (
    _summarize_reliability,
    attach_canonical_territory,
    compute_accessibility_buffers,
    compute_corridor_and_network_metrics,
    compute_province_indicator_table,
    compute_spatial_analytics,
    filter_csv_for_geo,
    filter_infrastructure_by_year,
)


def test_canonical_territory_fallback_and_combined_csv_filters(monkeypatch) -> None:
    monkeypatch.setattr(
        "src.geo_processing.load_territory_mapping",
        lambda **_kwargs: pd.DataFrame(),
    )
    source = pd.DataFrame(
        {
            "Zone": ["  Zone Inconnue  ", "Casablanca"],
            "Annee": [2023, 2024],
            "Mois": [2, 3],
            "Statut_Donnee": ["Interpolee", "Reelle_Officielle"],
            "Segment": ["Bus_Casa", "Tramway_Casa"],
        }
    )
    canonical = attach_canonical_territory(source, mapping_df=pd.DataFrame())
    assert canonical["territory_id"].tolist() == ["zone inconnue", "casablanca"]
    assert canonical["geographic_level"].tolist() == ["Non classé", "Non classé"]
    assert source["Zone"].iloc[0] == "  Zone Inconnue  "

    filtered = filter_csv_for_geo(
        source,
        selected_year=2024,
        selected_month=3,
        selected_statuses=["Reelle_Officielle"],
        selected_segments=["Tramway_Casa"],
    )
    assert filtered["Zone"].tolist() == ["Casablanca"]
    assert _summarize_reliability(pd.Series(dtype=object)) == ("Non renseigné", 0.0)
    assert _summarize_reliability(
        pd.Series(["Reelle_Officielle", "Interpolee", None])
    ) == ("Reelle_Officielle", 33.3)


def test_temporal_infrastructure_filter_handles_missing_and_monthly_openings() -> None:
    assert filter_infrastructure_by_year(None, 2024) is None
    empty = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
    assert filter_infrastructure_by_year(empty, 2024).empty

    routes = gpd.GeoDataFrame(
        {
            "opening_year": [2024, 2024, 2025, None],
            "line_code": ["BW1", "T3", "A31", "Unknown"],
            "opening_date": [None, None, "2025-11-01", None],
            "network": ["Busway", "Tramway", "Highway", "Other"],
        },
        geometry=[
            Point(-7.6, 33.3),
            Point(-7.6, 33.3),
            Point(-7.6, 33.3),
            Point(-7.6, 33.3),
        ],
        crs="EPSG:4326",
    )
    january = filter_infrastructure_by_year(routes, 2024, selected_month=1)
    assert january["line_code"].tolist() == ["Unknown"]
    march = filter_infrastructure_by_year(routes, 2024, selected_month=3)
    assert set(march["line_code"]) == {"BW1", "Unknown"}
    december_2025 = filter_infrastructure_by_year(routes, 2025, selected_month=12)
    assert set(december_2025["line_code"]) == {"BW1", "T3", "A31", "Unknown"}


def test_immatriculation_subzones_aggregate_without_double_count_and_no_future_fallback() -> None:
    subzones = [
        "Casablanca - Est",
        "Casablanca - Nord",
        "Casablanca - Sud",
        "Casablanca - Sidi Bernoussi",
    ]
    rows = []
    for zone, value in zip(subzones, [1.0, 2.0, 3.0, 4.0]):
        rows.append(
            {
                "Date": "2020-01-01",
                "Annee": 2020,
                "Mois": 1,
                "Segment": "Parc_Automobile",
                "Zone": zone,
                "Statut_Donnee": "Reelle_Officielle",
                "Immatriculations_Nouvelles": value,
                "Source_Reference": "Source A",
            }
        )
    rows.append(
        {
            **rows[0],
            "Zone": "Casablanca",
            "Immatriculations_Nouvelles": 20.0,
            "Source_Reference": "Source directe",
        }
    )
    rows.extend(
        [
            {
                **rows[index],
                "Date": "2020-02-01",
                "Mois": 2,
                "Immatriculations_Nouvelles": float(index + 2),
            }
            for index in range(4)
        ]
    )
    mapping = pd.DataFrame(
        [
            {
                "csv_zone": zone,
                "territory_id": "casablanca",
                "canonical_name": "Préfecture de Casablanca",
                "geographic_level": "province",
                "is_province_mappable": zone not in subzones,
                "is_national_benchmark": False,
            }
            for zone in [*subzones, "Casablanca"]
        ]
    )
    provinces = gpd.GeoDataFrame(
        [
            {
                "territory_id": "casablanca",
                "short_name": "Casablanca",
                "territory_type": "Préfecture",
                "area_km2": 1200.0,
            }
        ],
        geometry=[Polygon([(-8, 32), (-7, 32), (-7, 34), (-8, 34)])],
        crs="EPSG:4326",
    )

    joined, ranking, meta = compute_province_indicator_table(
        pd.DataFrame(rows),
        provinces,
        "immatriculations",
        mapping_df=mapping,
        selected_year=2020,
    )
    assert joined.loc[0, "obs_count"] == 2
    assert joined.loc[0, "value"] == 17.0
    assert ranking.loc[0, "Nouvelles immatriculations (mensuelles) (véh./mois)"] == 17.0
    assert meta["used_year"] == 2020

    _, no_future_ranking, no_future_meta = compute_province_indicator_table(
        pd.DataFrame(rows),
        provinces,
        "immatriculations",
        mapping_df=mapping,
        selected_year=2019,
    )
    assert no_future_ranking.empty
    assert no_future_meta["used_year"] is None
    assert "aucune substitution future" in no_future_meta["fallback_note"]


def test_empty_accessibility_buffer_returns_zero_with_explicit_metric_units() -> None:
    buffers, metadata = compute_accessibility_buffers([None, gpd.GeoDataFrame(geometry=[])])
    assert buffers.empty
    assert str(buffers.crs) == "EPSG:4326"
    assert metadata == {"covered_area_km2": 0.0, "station_count": 0}


def test_zero_accidents_are_valid_and_month_filter_does_not_fall_back() -> None:
    provinces = gpd.GeoDataFrame(
        [
            {
                "territory_id": "casablanca",
                "short_name": "Casablanca",
                "territory_type": "Préfecture",
                "area_km2": 1200.0,
            }
        ],
        geometry=[Polygon([(-8, 32), (-7, 32), (-7, 34), (-8, 34)])],
        crs="EPSG:4326",
    )
    source = pd.DataFrame(
        {
            "Date": ["2020-01-01"],
            "Annee": [2020],
            "Mois": [1],
            "Segment": ["Securite_Routiere"],
            "Zone": ["Casablanca"],
            "Statut_Donnee": ["Reelle_Officielle"],
            "Nombre_Accidents": [0],
            "Source_Reference": ["Source officielle"],
        }
    )
    mapping = pd.DataFrame(
        [
            {
                "csv_zone": "Casablanca",
                "territory_id": "casablanca",
                "canonical_name": "Préfecture de Casablanca",
                "geographic_level": "province",
                "is_province_mappable": True,
                "is_national_benchmark": False,
            }
        ]
    )

    joined, ranking, _ = compute_province_indicator_table(
        source, provinces, "accidents", mapping_df=mapping, selected_year=2020
    )
    assert joined.loc[0, "value"] == 0
    assert ranking["Accidents corporels (mensuels) (acc./mois)"].tolist() == [0]

    _, no_month_ranking, no_month_meta = compute_province_indicator_table(
        source,
        provinces,
        "accidents",
        mapping_df=mapping,
        selected_year=2020,
        selected_month=2,
    )
    assert no_month_ranking.empty
    assert no_month_meta["fallback_note"] == "Aucune observation pour le mois 02/2020."

    empty_join, empty_ranking, empty_meta = compute_province_indicator_table(
        source,
        gpd.GeoDataFrame(geometry=[], crs="EPSG:4326"),
        "accidents",
        mapping_df=mapping,
    )
    assert empty_join.empty
    assert empty_ranking.empty
    assert empty_meta == {"error": "Couche provinces absente."}


def test_corridor_metrics_use_past_fallback_and_skip_rows_without_positive_metrics() -> None:
    source = pd.DataFrame(
        [
            {
                "Segment": "Tramway_Casa",
                "Zone": "Casablanca",
                "Annee": 2020,
                "Mois": 1,
                "Statut_Donnee": "Reelle_Officielle",
                "Usagers_ou_Vehicules_Jour_Estime": 100.0,
                "Voyageurs_Mois": 3000.0,
                "Taux_Saturation_Pct": 60.0,
                "Temps_Trajet_Moyen_Min": 20.0,
                "Source_Reference": "Source tram",
            },
            {
                "Segment": "Bus_Casa",
                "Zone": "Casablanca",
                "Annee": 2020,
                "Mois": 1,
                "Statut_Donnee": "Reelle_Officielle",
                "Usagers_ou_Vehicules_Jour_Estime": float("nan"),
                "Voyageurs_Mois": float("nan"),
                "Taux_Saturation_Pct": float("nan"),
                "Temps_Trajet_Moyen_Min": float("nan"),
                "Source_Reference": "Source vide",
            },
            {
                "Segment": "Train_National_ONCF",
                "Zone": "Maroc (National)",
                "Annee": 2020,
                "Mois": 1,
                "Statut_Donnee": "Reelle_Officielle",
                "Usagers_ou_Vehicules_Jour_Estime": 500.0,
                "Voyageurs_Mois": 1000.0,
                "Taux_Saturation_Pct": 50.0,
                "Temps_Trajet_Moyen_Min": 10.0,
                "Source_Reference": "Benchmark",
            },
        ]
    )

    metrics, metadata = compute_corridor_and_network_metrics(
        source,
        selected_year=2021,
        selected_month=12,
        selected_statuses=["Reelle_Officielle"],
    )

    assert metrics["Segment"].tolist() == ["Tramway_Casa"]
    assert metrics.loc[0, "Réseau"] == "Tramway_Casa"
    assert metrics.loc[0, "Flux journalier moyen"] == 100.0
    assert metadata == {
        "used_year": 2020,
        "fallback_note": "Aucune donnée de réseau sur 2021 : affichage de 2020.",
    }


def test_spatial_analytics_empty_layer_and_non_casablanca_buffer_metadata() -> None:
    empty_analytics, empty_summary = compute_spatial_analytics(
        gpd.GeoDataFrame(geometry=[], crs="EPSG:4326"), {}
    )
    assert empty_analytics.empty
    assert empty_summary == {}

    province = gpd.GeoDataFrame(
        [
            {
                "territory_id": "settat",
                "short_name": "Settat",
                "territory_type": "Province",
            }
        ],
        geometry=[Polygon([(-8, 32), (-7, 32), (-7, 34), (-8, 34)])],
        crs="EPSG:4326",
    )
    station = gpd.GeoDataFrame(
        geometry=[Point(-7.6, 33.3)],
        crs="EPSG:4326",
    )
    buffers, metadata = compute_accessibility_buffers(
        [station],
        radius_m=400,
        provinces_gdf=province,
    )
    assert len(buffers) == 1
    assert metadata["station_count"] == 1
    assert metadata["casablanca_area_share_pct"] is None
    assert metadata["covered_area_km2"] > 0
