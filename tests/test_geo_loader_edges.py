from __future__ import annotations

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point

from src import geo_loader


def _layer_file(root, key: str):
    return root / geo_loader.LAYER_PATHS[key].relative_to(geo_loader.BASE_DIR)


def test_geojson_loader_reports_missing_invalid_empty_and_unknown_layers(
    monkeypatch, tmp_path
) -> None:
    missing = geo_loader.load_geojson_layer("provinces", str(tmp_path))
    assert missing.empty
    assert missing.attrs["load_status"] == "missing"
    unknown = geo_loader.load_geojson_layer("not-a-layer", str(tmp_path))
    assert unknown.attrs["load_status"] == "unknown_key"

    invalid_path = _layer_file(tmp_path, "provinces")
    invalid_path.parent.mkdir(parents=True)
    invalid_path.write_text("invalid", encoding="utf-8")
    monkeypatch.setattr(
        geo_loader.gpd,
        "read_file",
        lambda _path: (_ for _ in ()).throw(OSError("fixture read failure")),
    )
    invalid = geo_loader.load_geojson_layer("provinces", str(tmp_path))
    assert invalid.empty
    assert invalid.attrs["load_status"] == "invalid"
    assert invalid.attrs["load_error"] == "fixture read failure"

    empty_path = _layer_file(tmp_path, "municipalities")
    empty_path.parent.mkdir(parents=True, exist_ok=True)
    empty_path.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(
        geo_loader.gpd,
        "read_file",
        lambda _path: gpd.GeoDataFrame(geometry=[], crs="EPSG:4326"),
    )
    empty = geo_loader.load_geojson_layer("municipalities", str(tmp_path))
    assert empty.empty
    assert empty.attrs["load_status"] == "empty"


def test_geojson_loader_assigns_or_reprojects_crs(monkeypatch, tmp_path) -> None:
    for key in ("region", "provinces"):
        path = _layer_file(tmp_path, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture", encoding="utf-8")

    responses = {
        str(_layer_file(tmp_path, "region").resolve()): gpd.GeoDataFrame(
            {"name": ["no CRS"]}, geometry=[Point(1.0, 1.0)]
        ),
        str(_layer_file(tmp_path, "provinces").resolve()): gpd.GeoDataFrame(
            {"name": ["projected"]},
            geometry=[Point(1000.0, 1000.0)],
            crs="EPSG:3857",
        ),
    }
    monkeypatch.setattr(geo_loader.gpd, "read_file", lambda path: responses[str(path)])

    assigned = geo_loader.load_geojson_layer("region", str(tmp_path))
    reprojected = geo_loader.load_geojson_layer("provinces", str(tmp_path))

    assert str(assigned.crs) == "EPSG:4326"
    assert assigned.attrs["load_status"] == "ok"
    assert str(reprojected.crs) == "EPSG:4326"
    assert reprojected.geometry.iloc[0].x != pytest.approx(1000.0)


def test_geo_sources_and_mapping_loaders_handle_missing_and_malformed_files(tmp_path) -> None:
    assert geo_loader.load_geo_sources(str(tmp_path)) == {}
    missing_mapping = geo_loader.load_territory_mapping(str(tmp_path))
    assert missing_mapping.empty
    assert "csv_zone" in missing_mapping.columns

    geo_dir = tmp_path / "data" / "geographic"
    geo_dir.mkdir(parents=True)
    (geo_dir / "sources.json").write_text("{invalid", encoding="utf-8")
    sources = geo_loader.load_geo_sources(str(tmp_path))
    assert "JSON" in sources["_load_error"] or "Expecting" in sources["_load_error"]

    mapping_file = geo_dir / "territory_mapping.csv"
    pd.DataFrame(
        {
            "csv_zone": ["Casablanca"],
            "is_province_mappable": ["True"],
            "is_national_benchmark": ["False"],
        }
    ).to_csv(mapping_file, index=False)
    mapping = geo_loader.load_territory_mapping(str(tmp_path))
    assert mapping["is_province_mappable"].tolist() == [True]
    assert mapping["is_national_benchmark"].tolist() == [False]


def test_layer_availability_includes_missing_layers(tmp_path) -> None:
    availability = geo_loader.get_layer_availability(str(tmp_path))
    assert len(availability) == len(geo_loader.LAYER_PATHS)
    assert set(availability["Disponible"]) == {"Non"}
    assert (availability["Entités"] == 0).all()
