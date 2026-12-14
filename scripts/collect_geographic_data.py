"""
Collecteur de données géographiques vérifiées — Mobility Insights (Casablanca–Settat).

Collecte via l'API Overpass d'OpenStreetMap (licence ODbL) :
  - Limites administratives : Région Casablanca–Settat (MA-06), 9 provinces/préfectures, communes.
  - Transports collectifs urbains : Tramway (T1–T4) et Busway (BW1–BW2) — tracés & stations.
  - Réseau ferroviaire ONCF : voies principales/régionales et gares vérifiées.
  - Réseau routier structurant : Autoroutes (A3, A31, A1, A5), échangeurs/péages et routes nationales/régionales.

Sorties :
  - GeoJSON valides en WGS84 (EPSG:4326) dans data/geographic/boundaries/ et data/geographic/transport/
  - Registre de provenance dans data/geographic/sources.json
  - Table de correspondance canonique CSV <-> GeoJSON dans data/geographic/territory_mapping.csv

Usage :
  python scripts/collect_geographic_data.py
"""

from __future__ import annotations

import json
import math
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon
from shapely.ops import linemerge, polygonize, unary_union
from shapely.validation import make_valid

try:
    import truststore

    truststore.inject_into_ssl()
except Exception:
    pass


BASE_DIR = Path(__file__).resolve().parent.parent
GEO_DIR = BASE_DIR / "data" / "geographic"
BOUNDARIES_DIR = GEO_DIR / "boundaries"
TRANSPORT_DIR = GEO_DIR / "transport"
CSV_FILE = BASE_DIR / "mobilite_casa_settat_final.csv"

WGS84_CRS = "EPSG:4326"
METRIC_CRS = "EPSG:32629"  # UTM Zone 29N (Maroc atlantique / Casablanca–Settat)

# Boîte englobante couvrant toute la région Casablanca–Settat (S, W, N, E)
REGION_BBOX = (32.25, -8.80, 34.05, -6.50)
CASA_METRO_BBOX = (33.42, -7.80, 33.68, -7.42)

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
]

USER_AGENT = "MobilityInsightsCasaSettat/1.0 (Academic GIS Research; OpenStreetMap ODbL)"

# Métadonnées vérifiées des 9 préfectures et provinces de la région Casablanca–Settat
PROVINCE_CANONICAL_META = {
    "casablanca": {
        "name_fr": "Préfecture de Casablanca",
        "short_name": "Casablanca",
        "type": "Préfecture",
        "keywords": ["casablanca", "الدار البيضاء"],
    },
    "mohammedia": {
        "name_fr": "Préfecture de Mohammedia",
        "short_name": "Mohammedia",
        "type": "Préfecture",
        "keywords": ["mohammedia", "mohammadia", "المحمدية"],
    },
    "el_jadida": {
        "name_fr": "Province d'El Jadida",
        "short_name": "El Jadida",
        "type": "Province",
        "keywords": ["el jadida", "el-jadida", "الجديدة"],
    },
    "settat": {
        "name_fr": "Province de Settat",
        "short_name": "Settat",
        "type": "Province",
        "keywords": ["settat", "سطات"],
    },
    "berrechid": {
        "name_fr": "Province de Berrechid",
        "short_name": "Berrechid",
        "type": "Province",
        "keywords": ["berrechid", "برشيد"],
    },
    "benslimane": {
        "name_fr": "Province de Benslimane",
        "short_name": "Benslimane",
        "type": "Province",
        "keywords": ["benslimane", "ben slimane", "بن سليمان"],
    },
    "nouaceur": {
        "name_fr": "Province de Nouaceur",
        "short_name": "Nouaceur",
        "type": "Province",
        "keywords": ["nouaceur", "النواصر"],
    },
    "mediouna": {
        "name_fr": "Province de Médiouna",
        "short_name": "Médiouna",
        "type": "Province",
        "keywords": ["mediouna", "médiouna", "مديونة"],
    },
    "sidi_bennour": {
        "name_fr": "Province de Sidi Bennour",
        "short_name": "Sidi Bennour",
        "type": "Province",
        "keywords": ["sidi bennour", "sidi-bennour", "سيدي بنور"],
    },
}

# Dates d'ouverture officielles vérifiées (utilisées pour ne jamais afficher une ligne avant sa mise en service)
LINE_OPENING_DATES = {
    "T1": {"opening_date": "2012-12-12", "opening_year": 2012, "operator": "Casa Transports / RATP Dev Casablanca"},
    "T2": {"opening_date": "2019-01-23", "opening_year": 2019, "operator": "Casa Transports / RATP Dev Casablanca"},
    "T3": {"opening_date": "2024-09-23", "opening_year": 2024, "operator": "Casa Transports / RATP Dev Casablanca"},
    "T4": {"opening_date": "2024-09-23", "opening_year": 2024, "operator": "Casa Transports / RATP Dev Casablanca"},
    "BW1": {"opening_date": "2024-03-01", "opening_year": 2024, "operator": "Casa Transports / RATP Dev Casablanca"},
    "BW2": {"opening_date": "2024-03-01", "opening_year": 2024, "operator": "Casa Transports / RATP Dev Casablanca"},
    "A3": {"opening_date": "2001-01-01", "opening_year": 2001, "operator": "Autoroutes du Maroc (ADM)"},
    "A31": {"opening_date": "2025-11-27", "opening_year": 2025, "operator": "Autoroutes du Maroc (ADM)"},
    "A1": {"opening_date": "1987-01-01", "opening_year": 1987, "operator": "Autoroutes du Maroc (ADM)"},
    "A5": {"opening_date": "2004-01-01", "opening_year": 2004, "operator": "Autoroutes du Maroc (ADM)"},
}


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower().strip()


def overpass_query(query: str, label: str, pause_sec: float = 1.5) -> tuple[dict[str, Any], str]:
    """Exécute une requête Overpass API avec rotation de miroirs et backoff exponentiel."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
    last_error = None
    for attempt in range(3):
        for endpoint in OVERPASS_ENDPOINTS:
            try:
                print(f"  [{label}] Requête vers {endpoint} (essai {attempt + 1})...", flush=True)
                resp = requests.post(
                    endpoint,
                    data={"data": query},
                    headers=headers,
                    timeout=35,
                )
                if resp.status_code == 200:
                    payload = resp.json()
                    if "elements" in payload:
                        print(f"  [{label}] OK ({len(payload['elements'])} éléments)", flush=True)
                        time.sleep(pause_sec)
                        return payload, endpoint
                last_error = f"HTTP {resp.status_code}: {resp.text[:120]}"
                print(f"    -> {last_error}", flush=True)
            except Exception as exc:
                last_error = str(exc)
                print(f"    -> Erreur: {last_error[:120]}", flush=True)
            time.sleep(1.0)
        time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"Échec Overpass pour [{label}] après plusieurs essais : {last_error}")


def relation_to_polygon(rel: dict[str, Any]) -> Polygon | MultiPolygon | None:
    """Reconstruit un polygone / multipolygone valide depuis une relation OSM (`out geom;`)."""
    outer_lines: list[LineString] = []
    inner_lines: list[LineString] = []
    for member in rel.get("members", []):
        if member.get("type") != "way":
            continue
        geom = member.get("geometry", [])
        if len(geom) < 2:
            continue
        coords = [(pt["lon"], pt["lat"]) for pt in geom if "lon" in pt and "lat" in pt]
        if len(coords) < 2:
            continue
        line = LineString(coords)
        role = member.get("role", "outer")
        if role == "inner":
            inner_lines.append(line)
        else:
            outer_lines.append(line)

    if not outer_lines:
        return None

    merged_outer = linemerge(outer_lines)
    outer_polys = list(polygonize(merged_outer))
    if not outer_polys:
        # Tentative directe sur des anneaux fermés
        for ln in outer_lines:
            if ln.is_ring and len(ln.coords) >= 4:
                outer_polys.append(Polygon(ln))
    if not outer_polys:
        return None

    geom_out = unary_union([make_valid(p) for p in outer_polys])
    if inner_lines:
        inner_polys = list(polygonize(linemerge(inner_lines)))
        if inner_polys:
            holes = unary_union([make_valid(p) for p in inner_polys])
            geom_out = make_valid(geom_out.difference(holes))

    if geom_out.is_empty:
        return None
    if isinstance(geom_out, (Polygon, MultiPolygon)):
        return geom_out
    # Extraire les composants polygonaux d'une GeometryCollection éventuelle
    polys = [g for g in getattr(geom_out, "geoms", []) if isinstance(g, (Polygon, MultiPolygon))]
    if not polys:
        return None
    return unary_union(polys)


def relation_to_multilinestring(rel: dict[str, Any]) -> LineString | MultiLineString | None:
    """Reconstruit la géométrie linéaire réelle d'une relation OSM (`out geom;`)."""
    lines: list[LineString] = []
    for member in rel.get("members", []):
        if member.get("type") != "way":
            continue
        role = member.get("role", "")
        if role in {"platform", "stop", "station", "stop_entry_only", "stop_exit_only"}:
            continue
        geom = member.get("geometry", [])
        coords = [(pt["lon"], pt["lat"]) for pt in geom if "lon" in pt and "lat" in pt]
        if len(coords) >= 2:
            lines.append(LineString(coords))
    if not lines:
        return None
    merged = linemerge(lines)
    if merged.is_empty:
        return None
    return merged


def match_province_id(tags: dict[str, Any]) -> str | None:
    candidates = " ".join(
        str(tags.get(k, ""))
        for k in ("name:fr", "name", "official_name", "official_name:fr", "alt_name", "name:ar")
    )
    norm = strip_accents(candidates)
    # Éviter de confondre la région "Casablanca-Settat" avec la préfecture de Casablanca
    if "casablanca-settat" in norm or "casablanca settat" in norm:
        return None
    for pid, meta in PROVINCE_CANONICAL_META.items():
        for kw in meta["keywords"]:
            if strip_accents(kw) in norm or kw in candidates:
                return pid
    return None


def compute_metric_area_km2(gdf: gpd.GeoDataFrame) -> pd.Series:
    return (gdf.to_crs(METRIC_CRS).geometry.area / 1_000_000.0).round(2)


def compute_metric_length_km(gdf: gpd.GeoDataFrame) -> pd.Series:
    return (gdf.to_crs(METRIC_CRS).geometry.length / 1_000.0).round(2)


def save_geojson(gdf: gpd.GeoDataFrame, path: Path, simplify_tol: float | None = None) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = gdf.copy()
    if out.crs is None:
        out = out.set_crs(WGS84_CRS)
    else:
        out = out.to_crs(WGS84_CRS)

    out["geometry"] = out["geometry"].apply(lambda g: make_valid(g) if g is not None else None)
    out = out[out["geometry"].notna() & ~out["geometry"].is_empty].copy()

    if simplify_tol is not None and not out.empty:
        out["geometry"] = out["geometry"].simplify(simplify_tol, preserve_topology=True)
        out["geometry"] = out["geometry"].apply(lambda g: make_valid(g) if g is not None else None)

    out.to_file(path, driver="GeoJSON")
    geom_types = sorted(out.geometry.geom_type.unique().tolist())
    return {
        "file": str(path.relative_to(BASE_DIR)).replace("\\", "/"),
        "feature_count": int(len(out)),
        "geometry_types": geom_types,
        "crs": WGS84_CRS,
        "file_size_kb": round(path.stat().st_size / 1024.0, 1),
    }


def collect_boundaries() -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame | None, dict[str, Any]]:
    print("\n=== 1. COLLECTE DES LIMITES ADMINISTRATIVES ===")
    sources_meta: dict[str, Any] = {}

    # 1A. Région Casablanca–Settat (ISO3166-2 = MA-06)
    q_region = """
    [out:json][timeout:60];
    relation["boundary"="administrative"]["ISO3166-2"="MA-06"];
    out geom;
    """
    payload_reg, ep_reg = overpass_query(q_region, "Région Casablanca-Settat")
    reg_rows = []
    for el in payload_reg.get("elements", []):
        if el.get("type") != "relation":
            continue
        poly = relation_to_polygon(el)
        if poly is None:
            continue
        tags = el.get("tags", {})
        reg_rows.append(
            {
                "territory_id": "casablanca_settat",
                "name_fr": tags.get("name:fr") or "Région Casablanca–Settat",
                "name_osm": tags.get("name", "Casablanca-Settat"),
                "iso_code": tags.get("ISO3166-2", "MA-06"),
                "admin_level": str(tags.get("admin_level", "4")),
                "osm_id": int(el["id"]),
                "geometry": poly,
            }
        )
    if not reg_rows:
        raise RuntimeError("Impossible de récupérer la limite de la région Casablanca–Settat (MA-06).")

    region_gdf = gpd.GeoDataFrame(reg_rows, crs=WGS84_CRS).drop_duplicates(subset=["territory_id"])
    region_gdf["area_km2"] = compute_metric_area_km2(region_gdf)
    reg_centroid = region_gdf.to_crs(METRIC_CRS).geometry.centroid.to_crs(WGS84_CRS)
    region_gdf["centroid_lon"] = reg_centroid.x.round(6)
    region_gdf["centroid_lat"] = reg_centroid.y.round(6)
    sources_meta["region"] = {
        **save_geojson(region_gdf, BOUNDARIES_DIR / "region.geojson", simplify_tol=0.0008),
        "endpoint": ep_reg,
        "osm_query": 'relation["boundary"="administrative"]["ISO3166-2"="MA-06"]',
    }
    print(f"  -> Région sauvegardée : {len(region_gdf)} polygone(s), {region_gdf['area_km2'].iloc[0]} km²")

    # 1B. 9 Préfectures et Provinces de Casablanca–Settat (admin_level=5 dans MA-06)
    q_prov = """
    [out:json][timeout:90];
    area["ISO3166-2"="MA-06"]->.reg;
    (
      relation["boundary"="administrative"]["admin_level"="5"](area.reg);
      relation["boundary"="administrative"]["admin_level"="6"](area.reg);
    );
    out geom;
    """
    payload_prov, ep_prov = overpass_query(q_prov, "Provinces et Préfectures MA-06")
    prov_rows = []
    region_geom = region_gdf.geometry.iloc[0]

    for el in payload_prov.get("elements", []):
        if el.get("type") != "relation":
            continue
        tags = el.get("tags", {})
        pid = match_province_id(tags)
        if pid is None:
            continue
        poly = relation_to_polygon(el)
        if poly is None:
            continue
        # Vérifier l'appartenance spatiale à la région (au moins 60% de l'aire à l'intérieur)
        inter_area = poly.intersection(region_geom).area
        if poly.area == 0 or (inter_area / poly.area) < 0.60:
            continue
        meta = PROVINCE_CANONICAL_META[pid]
        prov_rows.append(
            {
                "territory_id": pid,
                "name_fr": meta["name_fr"],
                "short_name": meta["short_name"],
                "territory_type": meta["type"],
                "name_osm": tags.get("name:fr") or tags.get("name", meta["name_fr"]),
                "admin_level": str(tags.get("admin_level", "5")),
                "osm_id": int(el["id"]),
                "geometry": poly,
            }
        )

    provinces_gdf = gpd.GeoDataFrame(prov_rows, crs=WGS84_CRS)
    if not provinces_gdf.empty:
        # En cas de doublons admin_level 5 vs 6, garder le niveau 5 prioritaire puis la plus grande aire
        provinces_gdf["_lvl_rank"] = provinces_gdf["admin_level"].map({"5": 0, "6": 1}).fillna(2)
        provinces_gdf["_area_tmp"] = compute_metric_area_km2(provinces_gdf)
        provinces_gdf = (
            provinces_gdf.sort_values(["territory_id", "_lvl_rank", "_area_tmp"], ascending=[True, True, False])
            .drop_duplicates(subset=["territory_id"], keep="first")
            .drop(columns=["_lvl_rank", "_area_tmp"])
            .reset_index(drop=True)
        )
        provinces_gdf["area_km2"] = compute_metric_area_km2(provinces_gdf)
        p_cent = provinces_gdf.to_crs(METRIC_CRS).geometry.centroid.to_crs(WGS84_CRS)
        provinces_gdf["centroid_lon"] = p_cent.x.round(6)
        provinces_gdf["centroid_lat"] = p_cent.y.round(6)

    sources_meta["provinces"] = {
        **save_geojson(provinces_gdf, BOUNDARIES_DIR / "provinces.geojson", simplify_tol=0.0005),
        "endpoint": ep_prov,
        "osm_query": 'relation["boundary"="administrative"]["admin_level"~"5|6"](area[ISO3166-2="MA-06"])',
        "provinces_found": sorted(provinces_gdf["territory_id"].tolist()),
    }
    print(f"  -> Provinces sauvegardées : {len(provinces_gdf)}/9 ({sorted(provinces_gdf['short_name'].tolist())})")

    # 1C. Communes / Municipalités (admin_level=8 dans MA-06)
    q_muni = """
    [out:json][timeout:90];
    area["ISO3166-2"="MA-06"]->.reg;
    relation["boundary"="administrative"]["admin_level"="8"](area.reg);
    out geom;
    """
    municipalities_gdf: gpd.GeoDataFrame | None = None
    try:
        payload_muni, ep_muni = overpass_query(q_muni, "Communes MA-06")
        muni_rows = []
        for el in payload_muni.get("elements", []):
            if el.get("type") != "relation":
                continue
            poly = relation_to_polygon(el)
            if poly is None:
                continue
            tags = el.get("tags", {})
            name_m = tags.get("name:fr") or tags.get("name") or f"Commune OSM {el['id']}"
            muni_rows.append(
                {
                    "municipality_id": f"osm_rel_{el['id']}",
                    "name_fr": name_m,
                    "name_osm": tags.get("name", name_m),
                    "admin_level": str(tags.get("admin_level", "8")),
                    "osm_id": int(el["id"]),
                    "geometry": poly,
                }
            )
        if muni_rows:
            municipalities_gdf = gpd.GeoDataFrame(muni_rows, crs=WGS84_CRS).drop_duplicates(subset=["osm_id"])
            municipalities_gdf["area_km2"] = compute_metric_area_km2(municipalities_gdf)
            # Rattachement à la province parente par centroïde
            m_cent = gpd.GeoDataFrame(
                municipalities_gdf[["municipality_id"]],
                geometry=municipalities_gdf.to_crs(METRIC_CRS).geometry.centroid.to_crs(WGS84_CRS),
                crs=WGS84_CRS,
            )
            joined = gpd.sjoin(
                m_cent,
                provinces_gdf[["territory_id", "short_name", "geometry"]],
                how="left",
                predicate="within",
            ).drop_duplicates(subset=["municipality_id"])
            municipalities_gdf = municipalities_gdf.merge(
                joined[["municipality_id", "territory_id", "short_name"]].rename(
                    columns={"territory_id": "province_id", "short_name": "province_name"}
                ),
                on="municipality_id",
                how="left",
            )
            # Conserver uniquement les communes situées dans MA-06
            municipalities_gdf = municipalities_gdf[municipalities_gdf["province_id"].notna()].reset_index(drop=True)
            if not municipalities_gdf.empty:
                sources_meta["municipalities"] = {
                    **save_geojson(municipalities_gdf, BOUNDARIES_DIR / "municipalities.geojson", simplify_tol=0.0005),
                    "endpoint": ep_muni,
                    "osm_query": 'relation["boundary"="administrative"]["admin_level"="8"](area[ISO3166-2="MA-06"])',
                }
                print(f"  -> Communes sauvegardées : {len(municipalities_gdf)}")
    except Exception as exc:
        print(f"  [AVERTISSEMENT] Communes non récupérées : {exc}")

    return region_gdf, provinces_gdf, municipalities_gdf, sources_meta


def extract_line_code(tags: dict[str, Any], kind: str) -> str | None:
    ref = str(tags.get("ref", "")).strip().upper()
    name = str(tags.get("name:fr") or tags.get("name") or "").strip().upper()
    text = f"{ref} {name}"
    if kind == "tram":
        m = re.search(r"\b(T[1-4])\b", text)
        return m.group(1) if m else None
    if kind == "busway":
        m = re.search(r"\b(BW[12]|B[12])\b", text)
        if m:
            code = m.group(1)
            return f"BW{code[-1]}"
        if "BUSWAY" in text or "CASABUSWAY" in text:
            if "1" in text:
                return "BW1"
            if "2" in text:
                return "BW2"
    return None


def deduplicate_points(gdf: gpd.GeoDataFrame, name_col: str, extra_col: str | None = None, tol_m: float = 180.0) -> gpd.GeoDataFrame:
    """Fusionne les quais / positions d'arrêt dupliqués d'une même station (< tol_m mètres)."""
    if gdf.empty:
        return gdf
    proj = gdf.to_crs(METRIC_CRS).copy()
    proj["_norm_name"] = proj[name_col].apply(strip_accents)
    kept_rows = []
    used = set()

    for idx, row in proj.iterrows():
        if idx in used:
            continue
        geom_i = row.geometry
        norm_i = row["_norm_name"]
        group_indices = [idx]
        for jdx, row_j in proj.iterrows():
            if jdx == idx or jdx in used:
                continue
            if row_j["_norm_name"] == norm_i and geom_i.distance(row_j.geometry) <= tol_m:
                group_indices.append(jdx)
        for g_idx in group_indices:
            used.add(g_idx)

        sub = gdf.loc[group_indices]
        # Centroïde moyen des quais de la même station
        mean_x = float(sub.geometry.x.mean())
        mean_y = float(sub.geometry.y.mean())
        best = sub.iloc[0].to_dict()
        best["geometry"] = Point(mean_x, mean_y)
        if extra_col and extra_col in sub.columns:
            vals = sorted({v.strip() for x in sub[extra_col].dropna().astype(str) for v in x.split(",") if v.strip()})
            best[extra_col] = ", ".join(vals)
        kept_rows.append(best)

    return gpd.GeoDataFrame(kept_rows, crs=WGS84_CRS).reset_index(drop=True)


def attach_province(gdf: gpd.GeoDataFrame, provinces_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    if gdf.empty or provinces_gdf.empty:
        return gdf
    pts = gdf.copy()
    geom_for_join = (
        pts.geometry
        if all(t == "Point" for t in pts.geometry.geom_type.unique())
        else pts.to_crs(METRIC_CRS).geometry.centroid.to_crs(WGS84_CRS)
    )
    tmp = gpd.GeoDataFrame({"_row_id": range(len(pts))}, geometry=geom_for_join, crs=WGS84_CRS)
    joined = gpd.sjoin(
        tmp,
        provinces_gdf[["territory_id", "short_name", "geometry"]],
        how="left",
        predicate="within",
    ).drop_duplicates(subset=["_row_id"])
    pts["province_id"] = joined["territory_id"].values
    pts["province_name"] = joined["short_name"].values
    return pts


def collect_tramway(provinces_gdf: gpd.GeoDataFrame) -> dict[str, Any]:
    print("\n=== 2. COLLECTE TRAMWAY DE CASABLANCA (T1–T4) ===")
    s, w, n, e = CASA_METRO_BBOX
    q_tram = f"""
    [out:json][timeout:60];
    (
      relation["route"="tram"]({s},{w},{n},{e});
      node["railway"="tram_stop"]({s},{w},{n},{e});
      node["tram"="yes"]["public_transport"="stop_position"]({s},{w},{n},{e});
    );
    out geom;
    """
    payload, ep = overpass_query(q_tram, "Tramway Casablanca")
    elements = payload.get("elements", [])

    line_geoms: dict[str, list[Any]] = {}
    line_names: dict[str, str] = {}
    station_rows: list[dict[str, Any]] = []
    node_lookup: dict[int, dict[str, Any]] = {
        el["id"]: el for el in elements if el.get("type") == "node"
    }
    station_lines_by_node: dict[int, set[str]] = {}

    for el in elements:
        if el.get("type") != "relation":
            continue
        tags = el.get("tags", {})
        code = extract_line_code(tags, "tram")
        if code is None:
            continue
        geom = relation_to_multilinestring(el)
        if geom is not None:
            line_geoms.setdefault(code, []).append(geom)
            line_names.setdefault(code, f"Tramway {code}")
        for m in el.get("members", []):
            if m.get("type") == "node" and m.get("role", "") in {"stop", "platform", "stop_entry_only", "stop_exit_only"}:
                nid = m.get("ref")
                if nid is not None:
                    station_lines_by_node.setdefault(nid, set()).add(code)
                    if nid not in node_lookup and "lat" in m and "lon" in m:
                        node_lookup[nid] = {"id": nid, "lat": m["lat"], "lon": m["lon"], "tags": {}}

    route_rows = []
    for code in sorted(line_geoms.keys()):
        merged = unary_union(line_geoms[code])
        if isinstance(merged, (LineString, MultiLineString)) and not merged.is_empty:
            ometa = LINE_OPENING_DATES.get(code, {})
            route_rows.append(
                {
                    "line_code": code,
                    "name": f"Tramway {code}",
                    "mode": "Tramway",
                    "segment": "Tramway_Casa",
                    "operator": ometa.get("operator", "Casa Transports / RATP Dev Casablanca"),
                    "opening_date": ometa.get("opening_date", "2012-12-12"),
                    "opening_year": int(ometa.get("opening_year", 2012)),
                    "network_status": "Réseau actuel (OSM)",
                    "geometry": merged,
                }
            )

    routes_gdf = gpd.GeoDataFrame(route_rows, crs=WGS84_CRS)
    if not routes_gdf.empty:
        # La géométrie OSM inclut souvent les 2 sens (aller + retour) : calculer la longueur tracé unifiée
        routes_gdf["length_km"] = compute_metric_length_km(routes_gdf)
        routes_gdf = attach_province(routes_gdf, provinces_gdf)

    # Stations de tramway
    for nid, el in node_lookup.items():
        tags = el.get("tags", {})
        if tags.get("railway") != "tram_stop" and not (
            tags.get("tram") == "yes" and tags.get("public_transport") == "stop_position"
        ):
            continue
        name = tags.get("name:fr") or tags.get("name")
        if not name:
            continue
        lines_set = set(station_lines_by_node.get(nid, set()))
        ref_tag = str(tags.get("ref", "")).upper()
        for tcode in ("T1", "T2", "T3", "T4"):
            if tcode in ref_tag:
                lines_set.add(tcode)
        station_rows.append(
            {
                "station_name": name.strip(),
                "mode": "Tramway",
                "segment": "Tramway_Casa",
                "lines": ", ".join(sorted(lines_set)) if lines_set else "Tramway",
                "osm_id": int(nid),
                "geometry": Point(float(el["lon"]), float(el["lat"])),
            }
        )

    stations_gdf = gpd.GeoDataFrame(station_rows, crs=WGS84_CRS)
    if not stations_gdf.empty:
        stations_gdf = deduplicate_points(stations_gdf, "station_name", extra_col="lines", tol_m=180.0)
        # Assigner la ligne la plus proche (< 120m) aux stations sans tag de ligne
        if not routes_gdf.empty:
            r_proj = routes_gdf.to_crs(METRIC_CRS)
            s_proj = stations_gdf.to_crs(METRIC_CRS)
            fixed_lines = []
            opening_years = []
            for idx, srow in s_proj.iterrows():
                cur = str(stations_gdf.loc[idx, "lines"])
                if cur == "Tramway":
                    near = [
                        r_proj.loc[ridx, "line_code"]
                        for ridx, rrow in r_proj.iterrows()
                        if srow.geometry.distance(rrow.geometry) <= 120.0
                    ]
                    cur = ", ".join(sorted(set(near))) if near else "T1–T4"
                fixed_lines.append(cur)
                codes = [c.strip() for c in cur.split(",") if c.strip() in LINE_OPENING_DATES]
                opening_years.append(
                    min((LINE_OPENING_DATES[c]["opening_year"] for c in codes), default=2012)
                )
            stations_gdf["lines"] = fixed_lines
            stations_gdf["opening_year"] = opening_years
        stations_gdf = attach_province(stations_gdf, provinces_gdf)

    meta: dict[str, Any] = {}
    if not routes_gdf.empty:
        meta["tramway_routes"] = {
            **save_geojson(routes_gdf, TRANSPORT_DIR / "tramway_routes.geojson"),
            "endpoint": ep,
            "lines": sorted(routes_gdf["line_code"].tolist()),
        }
        print(f"  -> Tracés Tramway : {len(routes_gdf)} lignes ({sorted(routes_gdf['line_code'].tolist())})")
    if not stations_gdf.empty:
        meta["tramway_stations"] = {
            **save_geojson(stations_gdf, TRANSPORT_DIR / "tramway_stations.geojson"),
            "endpoint": ep,
        }
        print(f"  -> Stations Tramway dédupliquées : {len(stations_gdf)}")
    return meta


def collect_busway(provinces_gdf: gpd.GeoDataFrame) -> dict[str, Any]:
    print("\n=== 3. COLLECTE BUSWAY DE CASABLANCA (BW1–BW2) ===", flush=True)
    s, w, n, e = CASA_METRO_BBOX
    # Requête légère et strictement indexée pour BW1 / BW2
    q_bw = f"""
    [out:json][timeout:25];
    (
      relation["route"="bus"]["ref"~"^(BW1|BW2)$",i]({s},{w},{n},{e});
      relation["route"="bus"]["network"~"Casabusway",i]({s},{w},{n},{e});
      way["highway"="busway"]({s},{w},{n},{e});
    );
    out geom;
    """
    payload, ep = overpass_query(q_bw, "Busway Casablanca")
    elements = payload.get("elements", [])

    line_geoms: dict[str, list[Any]] = {}
    station_rows: list[dict[str, Any]] = []
    seen_stop_ids: set[int] = set()

    for el in elements:
        if el.get("type") == "relation":
            tags = el.get("tags", {})
            code = extract_line_code(tags, "busway")
            if code is None:
                continue
            geom = relation_to_multilinestring(el)
            if geom is not None:
                line_geoms.setdefault(code, []).append(geom)
            # Récupérer les nœuds stop/platform directement dans les membres
            for m in el.get("members", []):
                if m.get("type") == "node" and "lat" in m and "lon" in m:
                    role = m.get("role", "")
                    if "stop" in role or "platform" in role:
                        nid = int(m["ref"])
                        seen_stop_ids.add(nid)
                        station_rows.append(
                            {
                                "station_name": "",
                                "mode": "Busway",
                                "segment": "Busway_Casa",
                                "lines": code,
                                "opening_year": 2024,
                                "osm_id": nid,
                                "geometry": Point(float(m["lon"]), float(m["lat"])),
                            }
                        )

    # Récupérer les noms exacts des nœuds stops des relations Busway
    if seen_stop_ids:
        ids_csv = ",".join(str(i) for i in sorted(seen_stop_ids))
        q_nodes = f"[out:json][timeout:45]; node(id:{ids_csv}); out body;"
        try:
            npayload, _ = overpass_query(q_nodes, "Noms stations Busway", pause_sec=1.5)
            name_by_id = {
                int(nd["id"]): (nd.get("tags", {}).get("name:fr") or nd.get("tags", {}).get("name") or "")
                for nd in npayload.get("elements", [])
                if nd.get("type") == "node"
            }
            for sr in station_rows:
                sr["station_name"] = name_by_id.get(sr["osm_id"], "").strip()
        except Exception as exc:
            print(f"  [AVERTISSEMENT] Enrichissement noms stations Busway : {exc}")

    # Ajouter également les nœuds directement tagués Busway/Casabusway
    for el in elements:
        if el.get("type") != "node":
            continue
        tags = el.get("tags", {})
        name = (tags.get("name:fr") or tags.get("name") or "").strip()
        if not name:
            continue
        code = extract_line_code(tags, "busway") or "BW1–BW2"
        station_rows.append(
            {
                "station_name": name,
                "mode": "Busway",
                "segment": "Busway_Casa",
                "lines": code,
                "opening_year": 2024,
                "osm_id": int(el["id"]),
                "geometry": Point(float(el["lon"]), float(el["lat"])),
            }
        )

    route_rows = []
    for code in sorted(line_geoms.keys()):
        merged = unary_union(line_geoms[code])
        if isinstance(merged, (LineString, MultiLineString)) and not merged.is_empty:
            ometa = LINE_OPENING_DATES.get(code, {})
            route_rows.append(
                {
                    "line_code": code,
                    "name": f"Busway {code}",
                    "mode": "Busway",
                    "segment": "Busway_Casa",
                    "operator": ometa.get("operator", "Casa Transports / RATP Dev Casablanca"),
                    "opening_date": ometa.get("opening_date", "2024-03-01"),
                    "opening_year": int(ometa.get("opening_year", 2024)),
                    "network_status": "Réseau actuel (OSM)",
                    "geometry": merged,
                }
            )

    routes_gdf = gpd.GeoDataFrame(route_rows, crs=WGS84_CRS)
    if not routes_gdf.empty:
        routes_gdf["length_km"] = compute_metric_length_km(routes_gdf)
        routes_gdf = attach_province(routes_gdf, provinces_gdf)

    station_rows = [r for r in station_rows if r["station_name"]]
    stations_gdf = gpd.GeoDataFrame(station_rows, crs=WGS84_CRS)
    if not stations_gdf.empty:
        stations_gdf = deduplicate_points(stations_gdf, "station_name", extra_col="lines", tol_m=180.0)
        stations_gdf = attach_province(stations_gdf, provinces_gdf)

    meta: dict[str, Any] = {}
    if not routes_gdf.empty:
        meta["busway_routes"] = {
            **save_geojson(routes_gdf, TRANSPORT_DIR / "busway_routes.geojson"),
            "endpoint": ep,
            "lines": sorted(routes_gdf["line_code"].tolist()),
        }
        print(f"  -> Tracés Busway : {len(routes_gdf)} lignes ({sorted(routes_gdf['line_code'].tolist())})")
    else:
        print("  -> [INFO] Aucun tracé Busway complet trouvé dans OSM")
    if not stations_gdf.empty:
        meta["busway_stations"] = {
            **save_geojson(stations_gdf, TRANSPORT_DIR / "busway_stations.geojson"),
            "endpoint": ep,
        }
        print(f"  -> Stations Busway dédupliquées : {len(stations_gdf)}")
    return meta


def collect_railways(region_gdf: gpd.GeoDataFrame, provinces_gdf: gpd.GeoDataFrame) -> dict[str, Any]:
    print("\n=== 4. COLLECTE RÉSEAU FERROVIAIRE ONCF ===", flush=True)
    minx, miny, maxx, maxy = region_gdf.total_bounds
    q_rail = f"""
    [out:json][timeout:35];
    (
      way["railway"="rail"]["usage"~"main|branch"]({miny:.3f},{minx:.3f},{maxy:.3f},{maxx:.3f});
      node["railway"~"station|halt"]({miny:.3f},{minx:.3f},{maxy:.3f},{maxx:.3f});
      way["railway"="station"]({miny:.3f},{minx:.3f},{maxy:.3f},{maxx:.3f});
    );
    out geom;
    """
    payload, ep = overpass_query(q_rail, "Réseau ferroviaire ONCF MA-06")
    elements = payload.get("elements", [])
    region_geom = region_gdf.geometry.iloc[0]

    track_groups: dict[str, list[LineString]] = {}
    station_rows: list[dict[str, Any]] = []

    for el in elements:
        tags = el.get("tags", {})
        el_type = el.get("type")

        if el_type == "way" and tags.get("railway") == "rail":
            if tags.get("service") in {"yard", "siding", "spur", "crossover"}:
                continue
            coords = [(pt["lon"], pt["lat"]) for pt in el.get("geometry", []) if "lon" in pt and "lat" in pt]
            if len(coords) < 2:
                continue
            ln = LineString(coords)
            if not ln.intersects(region_geom):
                continue
            key = tags.get("name:fr") or tags.get("name") or tags.get("ref") or "Réseau ferroviaire ONCF (Casablanca–Settat)"
            track_groups.setdefault(key, []).append(ln)

        elif tags.get("railway") in {"station", "halt"}:
            name = (tags.get("name:fr") or tags.get("name") or "").strip()
            if not name:
                continue
            # Exclure d'éventuelles stations tramway mal taguées railway=station
            if tags.get("tram") == "yes" or "tram" in strip_accents(name):
                continue
            if el_type == "node" and "lat" in el and "lon" in el:
                pt = Point(float(el["lon"]), float(el["lat"]))
            elif el_type == "way":
                coords = [(pt["lon"], pt["lat"]) for pt in el.get("geometry", []) if "lon" in pt and "lat" in pt]
                if len(coords) < 3:
                    continue
                pt = Polygon(coords).centroid if coords[0] == coords[-1] else LineString(coords).centroid
            else:
                continue
            if not pt.within(region_geom):
                continue
            station_rows.append(
                {
                    "station_name": name,
                    "station_type": "Gare ONCF" if tags.get("railway") == "station" else "Halte ferroviaire",
                    "mode": "Ferroviaire",
                    "segment": "TNR_Casa_Settat",
                    "operator": tags.get("operator", "ONCF"),
                    "opening_year": 1960,
                    "osm_id": int(el["id"]),
                    "geometry": pt,
                }
            )

    route_rows = []
    for name, lines in track_groups.items():
        merged = linemerge(lines)
        if merged.is_empty:
            continue
        clipped = merged.intersection(region_geom)
        if clipped.is_empty:
            continue
        if not isinstance(clipped, (LineString, MultiLineString)):
            lns = [g for g in getattr(clipped, "geoms", []) if isinstance(g, (LineString, MultiLineString))]
            if not lns:
                continue
            clipped = unary_union(lns)
        route_rows.append(
            {
                "line_code": "ONCF",
                "name": name,
                "mode": "Ferroviaire",
                "segment": "TNR_Casa_Settat",
                "operator": "ONCF",
                "opening_date": "1960-01-01",
                "opening_year": 1960,
                "network_status": "Réseau actuel (OSM)",
                "geometry": clipped,
            }
        )

    routes_gdf = gpd.GeoDataFrame(route_rows, crs=WGS84_CRS)
    if not routes_gdf.empty:
        routes_gdf["length_km"] = compute_metric_length_km(routes_gdf)
        routes_gdf = attach_province(routes_gdf, provinces_gdf)

    stations_gdf = gpd.GeoDataFrame(station_rows, crs=WGS84_CRS)
    if not stations_gdf.empty:
        stations_gdf = deduplicate_points(stations_gdf, "station_name", tol_m=300.0)
        stations_gdf = attach_province(stations_gdf, provinces_gdf)

    meta: dict[str, Any] = {}
    if not routes_gdf.empty:
        meta["railway_routes"] = {
            **save_geojson(routes_gdf, TRANSPORT_DIR / "railway_routes.geojson", simplify_tol=0.0003),
            "endpoint": ep,
        }
        print(f"  -> Voies ferroviaires ONCF : {len(routes_gdf)} tronçons groupés")
    if not stations_gdf.empty:
        meta["railway_stations"] = {
            **save_geojson(stations_gdf, TRANSPORT_DIR / "railway_stations.geojson"),
            "endpoint": ep,
        }
        print(f"  -> Gares ferroviaires vérifiées : {len(stations_gdf)}")
    return meta


def normalize_highway_ref(tags: dict[str, Any]) -> str:
    ref = str(tags.get("ref", "")).strip().upper()
    name = str(tags.get("name:fr") or tags.get("name") or "").strip()
    m = re.search(r"\b(A\d{1,2})\b", f"{ref} {name.upper()}")
    if m:
        return m.group(1)
    if ref:
        return ref
    return name or "Autoroute (ADM)"


def collect_roads(region_gdf: gpd.GeoDataFrame, provinces_gdf: gpd.GeoDataFrame) -> dict[str, Any]:
    print("\n=== 5. COLLECTE AUTOROUTES (A3, A31, A1, A5) & ROUTES MAJEURES ===", flush=True)
    region_geom = region_gdf.geometry.iloc[0]
    minx, miny, maxx, maxy = region_gdf.total_bounds
    meta: dict[str, Any] = {}

    # 5A. Autoroutes + échangeurs & gares de péage
    q_hw = f"""
    [out:json][timeout:35];
    (
      way["highway"="motorway"]({miny:.3f},{minx:.3f},{maxy:.3f},{maxx:.3f});
      node["highway"="motorway_junction"]({miny:.3f},{minx:.3f},{maxy:.3f},{maxx:.3f});
      node["barrier"="toll_booth"]({miny:.3f},{minx:.3f},{maxy:.3f},{maxx:.3f});
    );
    out geom;
    """
    payload_hw, ep_hw = overpass_query(q_hw, "Autoroutes ADM MA-06")
    hw_groups: dict[str, list[LineString]] = {}
    hw_nodes: list[dict[str, Any]] = []

    for el in payload_hw.get("elements", []):
        tags = el.get("tags", {})
        if el.get("type") == "way" and tags.get("highway") == "motorway":
            coords = [(pt["lon"], pt["lat"]) for pt in el.get("geometry", []) if "lon" in pt and "lat" in pt]
            if len(coords) < 2:
                continue
            ln = LineString(coords)
            if not ln.intersects(region_geom):
                continue
            ref = normalize_highway_ref(tags)
            hw_groups.setdefault(ref, []).append(ln)
        elif el.get("type") == "node" and "lat" in el and "lon" in el:
            pt = Point(float(el["lon"]), float(el["lat"]))
            if not pt.within(region_geom):
                continue
            is_toll = tags.get("barrier") == "toll_booth"
            name = (tags.get("name:fr") or tags.get("name") or tags.get("ref") or ("Gare de péage" if is_toll else "Échangeur autoroutier")).strip()
            hw_nodes.append(
                {
                    "node_name": name,
                    "node_type": "Gare de péage" if is_toll else "Échangeur autoroutier",
                    "mode": "Autoroute",
                    "segment": "Autoroute_A3_A31",
                    "opening_year": 2001,
                    "osm_id": int(el["id"]),
                    "geometry": pt,
                }
            )

    hw_rows = []
    for ref, lines in sorted(hw_groups.items()):
        merged = linemerge(lines).intersection(region_geom)
        if merged.is_empty:
            continue
        if not isinstance(merged, (LineString, MultiLineString)):
            lns = [g for g in getattr(merged, "geoms", []) if isinstance(g, (LineString, MultiLineString))]
            if not lns:
                continue
            merged = unary_union(lns)
        ometa = LINE_OPENING_DATES.get(ref, {})
        hw_rows.append(
            {
                "line_code": ref,
                "name": f"Autoroute {ref}" if re.match(r"^A\d+$", ref) else ref,
                "mode": "Autoroute",
                "segment": "Autoroute_A3_A31" if ref in {"A3", "A31"} else "Reseau_Routier_Terrestre",
                "operator": "Autoroutes du Maroc (ADM)",
                "opening_date": ometa.get("opening_date", "2001-01-01"),
                "opening_year": int(ometa.get("opening_year", 2001)),
                "network_status": "Réseau actuel (OSM)",
                "geometry": merged,
            }
        )

    hw_gdf = gpd.GeoDataFrame(hw_rows, crs=WGS84_CRS)
    if not hw_gdf.empty:
        hw_gdf["length_km"] = compute_metric_length_km(hw_gdf)
        hw_gdf = attach_province(hw_gdf, provinces_gdf)
        meta["highways"] = {
            **save_geojson(hw_gdf, TRANSPORT_DIR / "highways.geojson", simplify_tol=0.0003),
            "endpoint": ep_hw,
            "refs": sorted(hw_gdf["line_code"].tolist()),
        }
        print(f"  -> Autoroutes sauvegardées : {len(hw_gdf)} axes ({sorted(hw_gdf['line_code'].tolist())})")

    if hw_nodes:
        nodes_gdf = gpd.GeoDataFrame(hw_nodes, crs=WGS84_CRS)
        nodes_gdf = deduplicate_points(nodes_gdf, "node_name", tol_m=350.0)
        nodes_gdf = attach_province(nodes_gdf, provinces_gdf)
        meta["highway_nodes"] = {
            **save_geojson(nodes_gdf, TRANSPORT_DIR / "highway_nodes.geojson"),
            "endpoint": ep_hw,
        }
        print(f"  -> Échangeurs & péages sauvegardés : {len(nodes_gdf)}")

    # 5B. Routes nationales et régionales structurantes (trunk & primary avec ref)
    q_roads = f"""
    [out:json][timeout:35];
    (
      way["highway"="trunk"]({miny:.3f},{minx:.3f},{maxy:.3f},{maxx:.3f});
      way["highway"="primary"]["ref"]({miny:.3f},{minx:.3f},{maxy:.3f},{maxx:.3f});
    );
    out geom;
    """
    try:
        payload_rd, ep_rd = overpass_query(q_roads, "Routes nationales & régionales MA-06")
        rd_groups: dict[tuple[str, str], list[LineString]] = {}
        for el in payload_rd.get("elements", []):
            if el.get("type") != "way":
                continue
            tags = el.get("tags", {})
            coords = [(pt["lon"], pt["lat"]) for pt in el.get("geometry", []) if "lon" in pt and "lat" in pt]
            if len(coords) < 2:
                continue
            ln = LineString(coords)
            if not ln.intersects(region_geom):
                continue
            ref = str(tags.get("ref", "")).strip().upper()
            hw_cls = tags.get("highway", "primary")
            if ref.startswith("N") or hw_cls == "trunk":
                road_cat = "Route Nationale"
            elif ref.startswith("R"):
                road_cat = "Route Régionale"
            else:
                road_cat = "Axe Principal"
            label = ref or tags.get("name:fr") or tags.get("name") or road_cat
            rd_groups.setdefault((label, road_cat), []).append(ln)

        rd_rows = []
        for (label, road_cat), lines in sorted(rd_groups.items()):
            merged = linemerge(lines).intersection(region_geom)
            if merged.is_empty:
                continue
            if not isinstance(merged, (LineString, MultiLineString)):
                lns = [g for g in getattr(merged, "geoms", []) if isinstance(g, (LineString, MultiLineString))]
                if not lns:
                    continue
                merged = unary_union(lns)
            rd_rows.append(
                {
                    "line_code": label,
                    "name": f"{road_cat} {label}" if not label.startswith(road_cat) else label,
                    "road_category": road_cat,
                    "mode": "Route structurante",
                    "segment": "Reseau_Routier_Terrestre",
                    "opening_year": 1960,
                    "network_status": "Réseau actuel (OSM)",
                    "geometry": merged,
                }
            )
        if rd_rows:
            rd_gdf = gpd.GeoDataFrame(rd_rows, crs=WGS84_CRS)
            rd_gdf["length_km"] = compute_metric_length_km(rd_gdf)
            rd_gdf = attach_province(rd_gdf, provinces_gdf)
            meta["major_roads"] = {
                **save_geojson(rd_gdf, TRANSPORT_DIR / "major_roads.geojson", simplify_tol=0.0006),
                "endpoint": ep_rd,
            }
            print(f"  -> Routes nationales & régionales : {len(rd_gdf)} axes")
    except Exception as exc:
        print(f"  [AVERTISSEMENT] Routes majeures non récupérées : {exc}")

    return meta


def build_territory_mapping() -> dict[str, Any]:
    """Construit la table canonique reliant les 33 valeurs Zone du CSV aux entités GeoJSON."""
    print("\n=== 6. CONSTRUCTION DE territory_mapping.csv ===")
    df = pd.read_csv(CSV_FILE, encoding="utf-8-sig", low_memory=False)
    zones = sorted(df["Zone"].dropna().astype(str).str.strip().unique().tolist())

    explicit_map = {
        "Casablanca": ("casablanca", "Préfecture de Casablanca", "Province/Préfecture", True, False),
        "Préfecture de Casablanca": ("casablanca", "Préfecture de Casablanca", "Province/Préfecture", True, False),
        "Casablanca - Est": ("casablanca", "Préfecture de Casablanca", "Sous-zone Casablanca", False, False),
        "Casablanca - Nord": ("casablanca", "Préfecture de Casablanca", "Sous-zone Casablanca", False, False),
        "Casablanca - Sud": ("casablanca", "Préfecture de Casablanca", "Sous-zone Casablanca", False, False),
        "Casablanca - Sidi Bernoussi": ("casablanca", "Préfecture de Casablanca", "Sous-zone Casablanca", False, False),
        "Mohammedia": ("mohammedia", "Préfecture de Mohammedia", "Province/Préfecture", True, False),
        "Préfecture de Mohammadia": ("mohammedia", "Préfecture de Mohammedia", "Province/Préfecture", True, False),
        "El Jadida": ("el_jadida", "Province d'El Jadida", "Province/Préfecture", True, False),
        "Province d'El Jadida": ("el_jadida", "Province d'El Jadida", "Province/Préfecture", True, False),
        "Settat": ("settat", "Province de Settat", "Province/Préfecture", True, False),
        "Province Settat": ("settat", "Province de Settat", "Province/Préfecture", True, False),
        "Province de Settat": ("settat", "Province de Settat", "Province/Préfecture", True, False),
        "Berrechid": ("berrechid", "Province de Berrechid", "Province/Préfecture", True, False),
        "Province de Berrechid": ("berrechid", "Province de Berrechid", "Province/Préfecture", True, False),
        "Benslimane": ("benslimane", "Province de Benslimane", "Province/Préfecture", True, False),
        "Province Ben Slimane": ("benslimane", "Province de Benslimane", "Province/Préfecture", True, False),
        "Province de Benslimane": ("benslimane", "Province de Benslimane", "Province/Préfecture", True, False),
        "Nouaceur": ("nouaceur", "Province de Nouaceur", "Province/Préfecture", True, False),
        "Province de Nouaceur": ("nouaceur", "Province de Nouaceur", "Province/Préfecture", True, False),
        "Médiouna": ("mediouna", "Province de Médiouna", "Province/Préfecture", True, False),
        "Province de Médiouna": ("mediouna", "Province de Médiouna", "Province/Préfecture", True, False),
        "Sidi Bennour": ("sidi_bennour", "Province de Sidi Bennour", "Province/Préfecture", True, False),
        "Province de Sidi Bennour": ("sidi_bennour", "Province de Sidi Bennour", "Province/Préfecture", True, False),
        "Casablanca-Settat": ("casablanca_settat", "Région Casablanca–Settat", "Région (Agrégat)", False, False),
        "Region Casablanca-Settat": ("casablanca_settat", "Région Casablanca–Settat", "Région (Agrégat)", False, False),
        "Grand Casablanca": ("grand_casablanca", "Grand Casablanca (Ancienne région)", "Agrégat métropolitain historique", False, False),
        "Wilaya Grand Casablanca": ("grand_casablanca", "Grand Casablanca (Ancienne région)", "Agrégat métropolitain historique", False, False),
        "Casablanca - Médiouna - Nouaceur": ("casa_mediouna_nouaceur", "Agrégat Casablanca–Médiouna–Nouaceur", "Agrégat inter-provincial", False, False),
        "Casa-Berrechid-Settat": ("corridor_casa_berrechid_settat", "Corridor Casa–Berrechid–Settat", "Corridor interurbain", False, False),
        "Maroc (National)": ("maroc_national", "Maroc (National)", "National (Benchmark)", False, True),
        "Morocco (National)": ("maroc_national", "Maroc (National)", "National (Benchmark)", False, True),
        "Maroc (Réseau Routier National)": ("maroc_national", "Maroc (National)", "National (Benchmark)", False, True),
    }

    rows = []
    for z in zones:
        tid, canon_name, geo_level, is_prov_choropleth, is_national = explicit_map.get(
            z, (strip_accents(z).replace(" ", "_"), z, "Non classé", False, False)
        )
        segs = sorted(df[df["Zone"].astype(str).str.strip() == z]["Segment"].unique().tolist())
        rows.append(
            {
                "csv_zone": z,
                "territory_id": tid,
                "canonical_name": canon_name,
                "geographic_level": geo_level,
                "is_province_mappable": is_prov_choropleth,
                "is_national_benchmark": is_national,
                "segments_in_csv": "; ".join(segs),
                "row_count_in_csv": int((df["Zone"].astype(str).str.strip() == z).sum()),
            }
        )

    mapping_df = pd.DataFrame(rows)
    mapping_path = GEO_DIR / "territory_mapping.csv"
    mapping_path.parent.mkdir(parents=True, exist_ok=True)
    mapping_df.to_csv(mapping_path, index=False, encoding="utf-8-sig")
    print(f"  -> territory_mapping.csv sauvegardé : {len(mapping_df)} zones CSV mappées")
    return {
        "file": str(mapping_path.relative_to(BASE_DIR)).replace("\\", "/"),
        "mapped_csv_zones": int(len(mapping_df)),
        "province_mappable_zones": int(mapping_df["is_province_mappable"].sum()),
    }


def _describe_existing(path: Path) -> dict[str, Any]:
    gdf = gpd.read_file(path)
    return {
        "file": str(path.relative_to(BASE_DIR)).replace("\\", "/"),
        "feature_count": int(len(gdf)),
        "geometry_types": sorted(gdf.geometry.geom_type.unique().tolist()) if not gdf.empty else [],
        "crs": str(gdf.crs or WGS84_CRS),
        "file_size_kb": round(path.stat().st_size / 1024.0, 1),
    }


def main() -> None:
    resume = "--resume" in sys.argv
    GEO_DIR.mkdir(parents=True, exist_ok=True)
    BOUNDARIES_DIR.mkdir(parents=True, exist_ok=True)
    TRANSPORT_DIR.mkdir(parents=True, exist_ok=True)

    collected_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    registry: dict[str, Any] = {
        "project": "Mobility Insights — Casablanca–Settat",
        "collected_at_utc": collected_at,
        "crs_output": WGS84_CRS,
        "crs_metric_calculations": METRIC_CRS,
        "primary_source": {
            "name": "OpenStreetMap contributors via Overpass API",
            "url": "https://www.openstreetmap.org/copyright",
            "api_url": "https://overpass-api.de/api/interpreter",
            "license": "Open Database License (ODbL) 1.0",
            "attribution": "© OpenStreetMap contributors (ODbL)",
        },
        "operational_metadata_sources": [
            {
                "operator": "Casa Transports SA / RATP Dev Casablanca",
                "scope": "Dates de mise en service officielles Tramway T1–T4 et Busway BW1–BW2",
                "url": "https://www.casatramway.ma/",
            },
            {
                "operator": "ONCF (Office National des Chemins de Fer)",
                "scope": "Réseau ferroviaire régional et corridor TNR Casa–Settat",
                "url": "https://www.oncf.ma/",
            },
            {
                "operator": "Autoroutes du Maroc (ADM)",
                "scope": "Autoroutes A3, A31 (Tit Mellil–Berrechid, 27 nov. 2025), A1, A5",
                "url": "https://www.adm.co.ma/",
            },
        ],
        "limitations": [
            "Les géométries de transport extraites d'OpenStreetMap reflètent l'état actuel du réseau cartographié par la communauté OSM, et non des géométries historiques millésimées année par année.",
            "Le filtrage temporel masque automatiquement toute ligne de transport collectif ou autoroute avant sa date d'ouverture officielle vérifiée.",
            "Les longueurs kilométriques OSM correspondent à la somme des axes/voies cartographiés (incluant parfois les deux sens de circulation séparés) et peuvent différer des linéaires commerciaux officiels.",
            "Les zones tampons d'accessibilité (400 m, 500 m, 800 m) représentent des distances euclidiennes à vol d'oiseau calculées en projection métrique UTM 29N (EPSG:32629), et non des isochrones piétons réels.",
        ],
        "layers": {},
    }

    if resume and (BOUNDARIES_DIR / "region.geojson").exists() and (BOUNDARIES_DIR / "provinces.geojson").exists():
        print("=== 1. REPRISE DES LIMITES ADMINISTRATIVES EXISTANTES ===", flush=True)
        region_gdf = gpd.read_file(BOUNDARIES_DIR / "region.geojson")
        provinces_gdf = gpd.read_file(BOUNDARIES_DIR / "provinces.geojson")
        registry["layers"]["region"] = _describe_existing(BOUNDARIES_DIR / "region.geojson")
        registry["layers"]["provinces"] = _describe_existing(BOUNDARIES_DIR / "provinces.geojson")
        if (BOUNDARIES_DIR / "municipalities.geojson").exists():
            registry["layers"]["municipalities"] = _describe_existing(BOUNDARIES_DIR / "municipalities.geojson")
    else:
        region_gdf, provinces_gdf, _, b_meta = collect_boundaries()
        registry["layers"].update(b_meta)

    if resume and (TRANSPORT_DIR / "tramway_routes.geojson").exists() and (TRANSPORT_DIR / "tramway_stations.geojson").exists():
        print("=== 2. REPRISE DES COUCHES TRAMWAY EXISTANTES ===", flush=True)
        registry["layers"]["tramway_routes"] = _describe_existing(TRANSPORT_DIR / "tramway_routes.geojson")
        registry["layers"]["tramway_stations"] = _describe_existing(TRANSPORT_DIR / "tramway_stations.geojson")
    else:
        registry["layers"].update(collect_tramway(provinces_gdf))

    if resume and (TRANSPORT_DIR / "busway_routes.geojson").exists():
        print("=== 3. REPRISE DES COUCHES BUSWAY EXISTANTES ===", flush=True)
        registry["layers"]["busway_routes"] = _describe_existing(TRANSPORT_DIR / "busway_routes.geojson")
        if (TRANSPORT_DIR / "busway_stations.geojson").exists():
            registry["layers"]["busway_stations"] = _describe_existing(TRANSPORT_DIR / "busway_stations.geojson")
    else:
        try:
            registry["layers"].update(collect_busway(provinces_gdf))
        except Exception as exc:
            print(f"  [AVERTISSEMENT] Collecte Busway échouée : {exc}", flush=True)

    if resume and (TRANSPORT_DIR / "railway_routes.geojson").exists() and (TRANSPORT_DIR / "railway_stations.geojson").exists():
        print("=== 4. REPRISE DES COUCHES FERROVIAIRES EXISTANTES ===", flush=True)
        registry["layers"]["railway_routes"] = _describe_existing(TRANSPORT_DIR / "railway_routes.geojson")
        registry["layers"]["railway_stations"] = _describe_existing(TRANSPORT_DIR / "railway_stations.geojson")
    else:
        try:
            registry["layers"].update(collect_railways(region_gdf, provinces_gdf))
        except Exception as exc:
            print(f"  [AVERTISSEMENT] Collecte Ferroviaire échouée : {exc}", flush=True)

    if resume and (TRANSPORT_DIR / "highways.geojson").exists():
        print("=== 5. REPRISE DES COUCHES ROUTIÈRES EXISTANTES ===", flush=True)
        registry["layers"]["highways"] = _describe_existing(TRANSPORT_DIR / "highways.geojson")
        for extra in ("highway_nodes", "major_roads"):
            p = TRANSPORT_DIR / f"{extra}.geojson"
            if p.exists():
                registry["layers"][extra] = _describe_existing(p)
    else:
        try:
            registry["layers"].update(collect_roads(region_gdf, provinces_gdf))
        except Exception as exc:
            print(f"  [AVERTISSEMENT] Collecte Routière échouée : {exc}", flush=True)

    registry["territory_mapping"] = build_territory_mapping()

    sources_path = GEO_DIR / "sources.json"
    with open(sources_path, "w", encoding="utf-8") as fh:
        json.dump(registry, fh, ensure_ascii=False, indent=2)

    print(f"\n=== COLLECTE TERMINÉE : {sources_path} ===", flush=True)


if __name__ == "__main__":
    main()
