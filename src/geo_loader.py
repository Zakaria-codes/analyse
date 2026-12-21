"""
Chargement et mise en cache locale des couches géographiques vérifiées (WGS84 EPSG:4326).

Ne réalise aucun appel API externe lors de l'exécution de Streamlit.
Gère gracieusement les fichiers absents ou incomplets.
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

logger = logging.getLogger(__name__)

try:
    import streamlit as st
except ImportError:  # Permet l'exécution hors Streamlit (scripts & tests Pytest)
    st = None


BASE_DIR = Path(__file__).resolve().parent.parent
GEO_DIR = BASE_DIR / "data" / "geographic"
BOUNDARIES_DIR = GEO_DIR / "boundaries"
TRANSPORT_DIR = GEO_DIR / "transport"

WGS84_CRS = "EPSG:4326"
METRIC_CRS = "EPSG:32629"  # UTM Zone 29N (Casablanca–Settat)

LAYER_PATHS: dict[str, Path] = {
    "region": BOUNDARIES_DIR / "region.geojson",
    "provinces": BOUNDARIES_DIR / "provinces.geojson",
    "municipalities": BOUNDARIES_DIR / "municipalities.geojson",
    "tramway_routes": TRANSPORT_DIR / "tramway_routes.geojson",
    "tramway_stations": TRANSPORT_DIR / "tramway_stations.geojson",
    "busway_routes": TRANSPORT_DIR / "busway_routes.geojson",
    "busway_stations": TRANSPORT_DIR / "busway_stations.geojson",
    "railway_routes": TRANSPORT_DIR / "railway_routes.geojson",
    "railway_stations": TRANSPORT_DIR / "railway_stations.geojson",
    "highways": TRANSPORT_DIR / "highways.geojson",
    "highway_nodes": TRANSPORT_DIR / "highway_nodes.geojson",
    "major_roads": TRANSPORT_DIR / "major_roads.geojson",
}

LAYER_LABELS: dict[str, str] = {
    "region": "Limite régionale Casablanca–Settat",
    "provinces": "Préfectures & Provinces (9)",
    "municipalities": "Communes / Municipalités",
    "tramway_routes": "Tracés Tramway (T1–T4)",
    "tramway_stations": "Stations Tramway",
    "busway_routes": "Tracés Busway (BW1–BW2)",
    "busway_stations": "Stations Busway",
    "railway_routes": "Réseau ferroviaire ONCF",
    "railway_stations": "Gares ferroviaires ONCF",
    "highways": "Autoroutes ADM (A3, A31, A1, A5)",
    "highway_nodes": "Échangeurs & péages autoroutiers",
    "major_roads": "Routes nationales & régionales",
}


def _cache_data_decorator(func):
    if st is not None:
        return st.cache_data(show_spinner=False, max_entries=24)(func)
    return func


def _path_fingerprint(path: Path) -> str:
    if not path.exists():
        return "missing"
    st_info = path.stat()
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return f"{st_info.st_size}:{st_info.st_mtime_ns}:{h.hexdigest()[:16]}"


def compute_geo_assets_fingerprint(base_dir: str | None = None) -> str:
    """
    AUD-046 : calcule une empreinte SHA-256 combinée de toutes les couches GeoJSON locales,
    de `territory_mapping.csv` et de `sources.json` afin d'invalider automatiquement tout cache
    spatial dès modification d'une seule géométrie ou table de correspondance.
    """
    root = Path(base_dir) if base_dir else BASE_DIR
    h = hashlib.sha256()
    for key in sorted(LAYER_PATHS.keys()):
        rel = LAYER_PATHS[key].relative_to(BASE_DIR)
        p = root / rel
        h.update(key.encode("utf-8"))
        h.update(_path_fingerprint(p).encode("utf-8"))
    for extra in (root / "data" / "geographic" / "territory_mapping.csv", root / "data" / "geographic" / "sources.json"):
        h.update(extra.name.encode("utf-8"))
        h.update(_path_fingerprint(extra).encode("utf-8"))
    return h.hexdigest()[:24]


@_cache_data_decorator
def _load_geojson_layer_cached(file_path_str: str, fingerprint: str) -> gpd.GeoDataFrame:
    _ = fingerprint
    file_path = Path(file_path_str)
    if not file_path.exists():
        empty = gpd.GeoDataFrame(geometry=[], crs=WGS84_CRS)
        empty.attrs["load_status"] = "missing"
        return empty

    try:
        gdf = gpd.read_file(file_path)
    except (OSError, ValueError, RuntimeError) as exc:
        logger.warning("Échec de lecture de la couche GeoJSON %s : %s", file_path, exc)
        empty = gpd.GeoDataFrame(geometry=[], crs=WGS84_CRS)
        empty.attrs["load_status"] = "invalid"
        empty.attrs["load_error"] = str(exc)
        return empty

    if gdf.empty:
        empty = gpd.GeoDataFrame(geometry=[], crs=WGS84_CRS)
        empty.attrs["load_status"] = "empty"
        return empty

    if gdf.crs is None:
        gdf = gdf.set_crs(WGS84_CRS)
    elif str(gdf.crs) != WGS84_CRS:
        gdf = gdf.to_crs(WGS84_CRS)

    gdf.attrs["load_status"] = "ok"
    return gdf


def load_geojson_layer(layer_key: str, base_dir: str | None = None) -> gpd.GeoDataFrame:
    """Charge une couche GeoJSON locale en WGS84 avec invalidation de cache par empreinte fichier (MI-058, MI-067)."""
    root = Path(base_dir) if base_dir else BASE_DIR
    rel_map = {k: v.relative_to(BASE_DIR) for k, v in LAYER_PATHS.items()}
    if layer_key not in rel_map:
        empty = gpd.GeoDataFrame(geometry=[], crs=WGS84_CRS)
        empty.attrs["load_status"] = "unknown_key"
        return empty

    file_path = root / rel_map[layer_key]
    return _load_geojson_layer_cached(str(file_path.resolve()), _path_fingerprint(file_path))


def load_all_layers(
    layer_keys: list[str] | None = None,
    base_dir: str | None = None,
) -> dict[str, gpd.GeoDataFrame]:
    """Charge à la demande un sous-ensemble (ou l'ensemble) des couches géographiques locales."""
    keys = layer_keys if layer_keys is not None else list(LAYER_PATHS.keys())
    return {k: load_geojson_layer(k, base_dir=base_dir) for k in keys}


@_cache_data_decorator
def _load_territory_mapping_cached(path_str: str, fingerprint: str) -> pd.DataFrame:
    _ = fingerprint
    mapping_path = Path(path_str)
    if not mapping_path.exists():
        return pd.DataFrame(
            columns=[
                "csv_zone",
                "territory_id",
                "canonical_name",
                "geographic_level",
                "is_province_mappable",
                "is_national_benchmark",
                "segments_in_csv",
                "row_count_in_csv",
            ]
        )
    df_map = pd.read_csv(mapping_path, encoding="utf-8-sig")
    if "is_province_mappable" in df_map.columns:
        df_map["is_province_mappable"] = df_map["is_province_mappable"].astype(bool)
    if "is_national_benchmark" in df_map.columns:
        df_map["is_national_benchmark"] = df_map["is_national_benchmark"].astype(bool)
    return df_map


def load_territory_mapping(base_dir: str | None = None) -> pd.DataFrame:
    """Charge la table canonique de correspondance CSV <-> GeoJSON (invalidation auto si modifiée)."""
    root = Path(base_dir) if base_dir else BASE_DIR
    mapping_path = root / "data" / "geographic" / "territory_mapping.csv"
    return _load_territory_mapping_cached(str(mapping_path.resolve()), _path_fingerprint(mapping_path))


@_cache_data_decorator
def _load_geo_sources_cached(path_str: str, fingerprint: str) -> dict[str, Any]:
    _ = fingerprint
    sources_path = Path(path_str)
    if not sources_path.exists():
        return {}
    try:
        with open(sources_path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        logger.warning("Échec de lecture du registre SIG %s : %s", sources_path, exc)
        return {"_load_error": str(exc)}


def load_geo_sources(base_dir: str | None = None) -> dict[str, Any]:
    """Charge le registre de provenance des sources géographiques (sources.json)."""
    root = Path(base_dir) if base_dir else BASE_DIR
    sources_path = root / "data" / "geographic" / "sources.json"
    return _load_geo_sources_cached(str(sources_path.resolve()), _path_fingerprint(sources_path))


def get_layer_availability(base_dir: str | None = None) -> pd.DataFrame:
    """Retourne un résumé tabulaire des couches géographiques présentes et disponibles localement."""
    root = Path(base_dir) if base_dir else BASE_DIR
    rows = []
    for key, default_path in LAYER_PATHS.items():
        path = root / default_path.relative_to(BASE_DIR)
        exists = path.exists()
        gdf = load_geojson_layer(key, base_dir=str(root)) if exists else gpd.GeoDataFrame()
        rows.append(
            {
                "Clé": key,
                "Couche géographique": LAYER_LABELS.get(key, key),
                "Disponible": "Oui" if (exists and not gdf.empty) else "Non",
                "Entités": int(len(gdf)) if not gdf.empty else 0,
                "Type géométrique": ", ".join(sorted(gdf.geometry.geom_type.unique().tolist()))
                if not gdf.empty
                else "—",
                "CRS": str(gdf.crs) if (not gdf.empty and gdf.crs) else "—",
                "Taille (Ko)": round(path.stat().st_size / 1024.0, 1) if exists else 0.0,
            }
        )
    return pd.DataFrame(rows)
