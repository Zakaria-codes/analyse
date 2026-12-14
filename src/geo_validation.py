"""
Validation rigoureuse des données géographiques, des géométries et des jointures CSV <-> GeoJSON.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import geopandas as gpd
import pandas as pd

from src.geo_loader import LAYER_PATHS, WGS84_CRS, load_all_layers, load_territory_mapping

# Emprise de contrôle vérifiée autour de la région Casablanca–Settat (avec marge)
REGION_MIN_LAT, REGION_MAX_LAT = 31.80, 34.50
REGION_MIN_LON, REGION_MAX_LON = -9.40, -6.00


@dataclass
class LayerValidationResult:
    layer_key: str
    exists: bool
    feature_count: int = 0
    crs_valid: bool = False
    invalid_geometries: int = 0
    empty_geometries: int = 0
    out_of_bounds_geometries: int = 0
    duplicate_ids: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return (
            self.exists
            and self.feature_count > 0
            and self.crs_valid
            and self.invalid_geometries == 0
            and self.empty_geometries == 0
            and self.out_of_bounds_geometries == 0
            and self.duplicate_ids == 0
        )


def validate_layer(layer_key: str, gdf: gpd.GeoDataFrame) -> LayerValidationResult:
    """Valide une couche GeoDataFrame : CRS WGS84, validité géométrique, emprise et identifiants."""
    if gdf is None or gdf.empty:
        return LayerValidationResult(
            layer_key=layer_key,
            exists=False,
            warnings=[f"Couche '{layer_key}' absente ou vide."],
        )

    warnings: list[str] = []
    crs_valid = gdf.crs is not None and str(gdf.crs).upper() == WGS84_CRS
    if not crs_valid:
        warnings.append(f"CRS attendu {WGS84_CRS}, trouvé {gdf.crs}.")

    empty_count = int(gdf.geometry.isna().sum() + gdf.geometry.is_empty.sum())
    non_empty = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]
    invalid_count = int((~non_empty.geometry.is_valid).sum())

    # Contrôle de l'emprise géographique en WGS84
    bounds = non_empty.geometry.bounds
    oob_mask = (
        (bounds["minx"] < REGION_MIN_LON)
        | (bounds["maxx"] > REGION_MAX_LON)
        | (bounds["miny"] < REGION_MIN_LAT)
        | (bounds["maxy"] > REGION_MAX_LAT)
    )
    oob_count = int(oob_mask.sum())
    if oob_count > 0:
        warnings.append(f"{oob_count} entité(s) hors emprise Casablanca–Settat.")

    # Contrôle d'unicité des identifiants primaires quand présents
    id_candidates = ["territory_id", "municipality_id", "osm_id", "line_code"]
    dup_count = 0
    for id_col in id_candidates:
        if id_col in gdf.columns and id_col != "line_code":
            dup_count = int(gdf[id_col].dropna().duplicated().sum())
            if dup_count > 0:
                warnings.append(f"{dup_count} doublon(s) sur la colonne '{id_col}'.")
            break

    return LayerValidationResult(
        layer_key=layer_key,
        exists=True,
        feature_count=int(len(gdf)),
        crs_valid=crs_valid,
        invalid_geometries=invalid_count,
        empty_geometries=empty_count,
        out_of_bounds_geometries=oob_count,
        duplicate_ids=dup_count,
        warnings=warnings,
    )


def validate_all_layers(base_dir: str | None = None) -> dict[str, LayerValidationResult]:
    layers = load_all_layers(list(LAYER_PATHS.keys()), base_dir=base_dir)
    return {k: validate_layer(k, gdf) for k, gdf in layers.items()}


def validate_csv_geo_join(
    df: pd.DataFrame,
    provinces_gdf: gpd.GeoDataFrame,
    mapping_df: pd.DataFrame | None = None,
    base_dir: str | None = None,
) -> dict[str, Any]:
    """Vérifie la qualité de la jointure entre mobilite_casa_settat_final.csv et provinces.geojson."""
    if mapping_df is None or mapping_df.empty:
        mapping_df = load_territory_mapping(base_dir=base_dir)

    csv_zones = set(df["Zone"].dropna().astype(str).str.strip().unique()) if "Zone" in df.columns else set()
    mapped_zones = set(mapping_df["csv_zone"].dropna().astype(str).str.strip().unique()) if not mapping_df.empty else set()
    unmapped_csv_zones = sorted(csv_zones - mapped_zones)

    geo_province_ids = (
        set(provinces_gdf["territory_id"].dropna().astype(str).unique())
        if (provinces_gdf is not None and not provinces_gdf.empty and "territory_id" in provinces_gdf.columns)
        else set()
    )
    mapped_prov_ids = (
        set(
            mapping_df[mapping_df["is_province_mappable"]]["territory_id"]
            .dropna()
            .astype(str)
            .unique()
        )
        if not mapping_df.empty
        else set()
    )

    matched_provinces = sorted(geo_province_ids & mapped_prov_ids)
    missing_geo_provinces = sorted(mapped_prov_ids - geo_province_ids)

    return {
        "total_csv_zones": len(csv_zones),
        "mapped_csv_zones": len(csv_zones & mapped_zones),
        "unmapped_csv_zones": unmapped_csv_zones,
        "geo_provinces_count": len(geo_province_ids),
        "matched_provinces_count": len(matched_provinces),
        "matched_provinces": matched_provinces,
        "missing_geo_provinces": missing_geo_provinces,
        "coverage_pct": round((len(csv_zones & mapped_zones) / len(csv_zones) * 100.0), 1)
        if csv_zones
        else 0.0,
    }
