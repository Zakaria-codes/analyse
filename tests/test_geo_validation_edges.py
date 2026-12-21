from __future__ import annotations

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, Polygon

from src import geo_validation


def test_validate_layer_reports_missing_crs_geometry_extent_and_duplicate_ids() -> None:
    missing = geo_validation.validate_layer("missing", None)
    assert missing.exists is False
    assert missing.is_valid is False
    assert missing.warnings == ["Couche 'missing' absente ou vide."]

    empty = geo_validation.validate_layer(
        "empty", gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
    )
    assert empty.feature_count == 0

    invalid_polygon = Polygon(
        [(-7.6, 33.2), (-7.5, 33.3), (-7.6, 33.3), (-7.5, 33.2), (-7.6, 33.2)]
    )
    layer = gpd.GeoDataFrame(
        {
            "osm_id": ["duplicate", "duplicate", "outside", "invalid", "empty"],
        },
        geometry=[
            Point(-7.6, 33.3),
            Point(-7.61, 33.31),
            Point(-10.0, 33.3),
            invalid_polygon,
            None,
        ],
        crs="EPSG:3857",
    )
    result = geo_validation.validate_layer("sample", layer)

    assert result.exists is True
    assert result.crs_valid is False
    assert result.invalid_geometries == 1
    assert result.empty_geometries == 1
    assert result.out_of_bounds_geometries == 1
    assert result.duplicate_ids == 1
    assert not result.is_valid
    assert len(result.warnings) == 3


def test_csv_geo_join_empty_inputs_have_zero_coverage(monkeypatch) -> None:
    monkeypatch.setattr(
        geo_validation,
        "load_territory_mapping",
        lambda **_kwargs: pd.DataFrame(),
    )

    result = geo_validation.validate_csv_geo_join(pd.DataFrame(), None)

    assert result == {
        "total_csv_zones": 0,
        "mapped_csv_zones": 0,
        "unmapped_csv_zones": [],
        "geo_provinces_count": 0,
        "matched_provinces_count": 0,
        "matched_provinces": [],
        "missing_geo_provinces": [],
        "coverage_pct": 0.0,
    }
