"""
Tests automatisés de validation géographique, spatiale et cartographique — Section 09.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest

from src.geo_loader import (
    BASE_DIR,
    WGS84_CRS,
    get_layer_availability,
    load_all_layers,
    load_geo_sources,
    load_geojson_layer,
    load_territory_mapping,
)
from src.geo_processing import (
    GEO_INDICATORS,
    compute_accessibility_buffers,
    compute_corridor_and_network_metrics,
    compute_province_indicator_table,
    compute_spatial_analytics,
    filter_infrastructure_by_year,
)
from src.geo_validation import validate_all_layers, validate_csv_geo_join, validate_layer
from src.geo_visualization import VIZ_MODES, build_gis_map


@pytest.fixture(scope="module")
def csv_df() -> pd.DataFrame:
    df = pd.read_csv(BASE_DIR / "mobilite_casa_settat_final.csv", encoding="utf-8-sig", low_memory=False)
    df["Mode"] = df["Segment"]
    df["Statut_Label"] = df["Statut_Donnee"]
    return df


@pytest.fixture(scope="module")
def layers() -> dict[str, gpd.GeoDataFrame]:
    return load_all_layers()


def test_core_geojson_layers_exist_and_valid(layers):
    required = [
        "region",
        "provinces",
        "tramway_routes",
        "tramway_stations",
        "railway_routes",
        "railway_stations",
        "highways",
    ]
    for key in required:
        res = validate_layer(key, layers[key])
        assert res.exists, f"Couche requise absente : {key}"
        assert res.feature_count > 0, f"Couche vide : {key}"
        assert res.crs_valid, f"CRS invalide pour {key}"
        assert res.invalid_geometries == 0, f"Géométries invalides dans {key}"
        assert res.empty_geometries == 0, f"Géométries vides dans {key}"
        assert res.out_of_bounds_geometries == 0, f"Coordonnées hors emprise dans {key}"
        assert res.duplicate_ids == 0, f"Identifiants dupliqués dans {key}"


def test_all_nine_provinces_present_with_valid_areas(layers):
    provinces = layers["provinces"]
    expected = {
        "casablanca",
        "mohammedia",
        "el_jadida",
        "settat",
        "berrechid",
        "benslimane",
        "nouaceur",
        "mediouna",
        "sidi_bennour",
    }
    found = set(provinces["territory_id"].tolist())
    assert expected == found, f"Provinces manquantes : {expected - found}"
    assert (provinces["area_km2"] > 50).all(), "Surface provinciale anormalement faible"
    assert provinces["area_km2"].sum() > 15000, "Surface totale régionale trop faible"


def test_sources_registry_complete():
    reg = load_geo_sources()
    assert reg, "sources.json vide ou absent"
    assert reg.get("crs_output") == WGS84_CRS
    assert reg.get("crs_metric_calculations") == "EPSG:32629"
    assert "collected_at_utc" in reg
    assert "ODbL" in reg.get("primary_source", {}).get("license", "")
    assert len(reg.get("limitations", [])) >= 3


def test_territory_mapping_covers_all_csv_zones(csv_df, layers):
    mapping = load_territory_mapping()
    assert not mapping.empty
    diag = validate_csv_geo_join(csv_df, layers["provinces"], mapping_df=mapping)
    assert diag["unmapped_csv_zones"] == [], f"Zones CSV non mappées : {diag['unmapped_csv_zones']}"
    assert diag["coverage_pct"] == 100.0
    assert diag["matched_provinces_count"] == 9


def test_temporal_filter_hides_lines_before_opening(layers):
    tram = layers["tramway_routes"]
    # Avant 2012 : aucune ligne tramway opérationnelle
    assert filter_infrastructure_by_year(tram, 2011).empty
    # En 2020 : T1 et T2 seulement (pas T3 ni T4 ouverts en sept. 2024)
    tram_2020 = filter_infrastructure_by_year(tram, 2020)
    codes_2020 = set(tram_2020["line_code"].tolist())
    assert "T3" not in codes_2020
    assert "T4" not in codes_2020
    assert "T1" in codes_2020

    bw = layers.get("busway_routes")
    if bw is not None and not bw.empty:
        assert filter_infrastructure_by_year(bw, 2023).empty
        assert not filter_infrastructure_by_year(bw, 2024).empty

    hw = layers["highways"]
    hw_2024 = filter_infrastructure_by_year(hw, 2024)
    if "A31" in set(hw["line_code"].tolist()):
        assert "A31" not in set(hw_2024["line_code"].tolist())


def test_province_indicator_joins_and_fallback(csv_df, layers):
    mapping = load_territory_mapping()
    # Population 2024 : 9 provinces couvertes
    pop_gdf, rank_pop, meta_pop = compute_province_indicator_table(
        csv_df, layers["provinces"], "population", mapping_df=mapping, selected_year=2024
    )
    assert meta_pop["covered_provinces"] == 9
    assert not rank_pop.empty

    # Densité de population > 0
    dens_gdf, rank_dens, _ = compute_province_indicator_table(
        csv_df, layers["provinces"], "population_density", mapping_df=mapping, selected_year=2024
    )
    assert (dens_gdf["value"].dropna() > 0).all()

    # Sécurité routière sur 2025 -> fallback documenté vers 2020
    _, rank_acc, meta_acc = compute_province_indicator_table(
        csv_df, layers["provinces"], "accidents", mapping_df=mapping, selected_year=2025
    )
    assert meta_acc["used_year"] == 2020
    assert meta_acc["fallback_note"] is not None
    assert not rank_acc.empty


def test_corridor_metrics_no_national_or_tcsp_double_count(csv_df):
    corr_df, _ = compute_corridor_and_network_metrics(csv_df, selected_year=2025)
    assert not corr_df.empty
    segs = set(corr_df["Segment"].tolist())
    assert "TCSP_Casa_Combine" not in segs
    assert "Train_National_ONCF" not in segs
    assert "Autoroutes_National_ADM" not in segs


def test_spatial_analytics_and_accessibility_buffers(csv_df, layers):
    mapping = load_territory_mapping()
    pop_gdf, _, _ = compute_province_indicator_table(
        csv_df, layers["provinces"], "population", mapping_df=mapping, selected_year=2024
    )
    analytics_df, summary = compute_spatial_analytics(
        layers["provinces"], layers, pop_joined_gdf=pop_gdf, selected_year=2025
    )
    assert len(analytics_df) == 9
    assert summary["total_stations"] > 0
    assert summary["total_mapped_km"] > 0

    buf_gdf, bmeta = compute_accessibility_buffers(
        [layers["tramway_stations"], layers["railway_stations"]],
        radius_m=500,
        provinces_gdf=layers["provinces"],
    )
    assert not buf_gdf.empty
    assert str(buf_gdf.crs) == WGS84_CRS
    assert bmeta["covered_area_km2"] > 0
    assert "vol d'oiseau" in bmeta["disclaimer"]


def test_folium_map_renders_all_modes_and_handles_missing_layers(csv_df, layers):
    mapping = load_territory_mapping()
    pop_gdf, _, pop_meta = compute_province_indicator_table(
        csv_df, layers["provinces"], "population_density", mapping_df=mapping, selected_year=2024
    )
    corr_df, _ = compute_corridor_and_network_metrics(csv_df, selected_year=2025)

    for mode in VIZ_MODES:
        fmap = build_gis_map(
            layers=layers,
            viz_mode=mode,
            active_layers={
                "region": True,
                "provinces": True,
                "tramway_routes": True,
                "railway_routes": True,
                "highways": True,
            },
            provinces_indicator_gdf=pop_gdf,
            indicator_meta=pop_meta,
            corridor_metrics_df=corr_df,
        )
        html_out = fmap._repr_html_()
        assert "leaflet" in html_out.lower()

    # Gestion gracieuse d'un dictionnaire de couches vide
    empty_map = build_gis_map(layers={}, viz_mode=VIZ_MODES[0], active_layers={"region": True})
    assert "leaflet" in empty_map._repr_html_().lower()


def test_missing_layer_loader_returns_empty_gdf():
    missing = load_geojson_layer("non_existent_layer_key")
    assert isinstance(missing, gpd.GeoDataFrame)
    assert missing.empty
    avail = get_layer_availability()
    assert not avail.empty
