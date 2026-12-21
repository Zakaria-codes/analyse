"""
Extracteur local haute performance depuis l'extrait officiel OpenStreetMap Maroc (Geofabrik, ODbL 1.0).

Permet de collecter toutes les couches de transport vérifiées de la région Casablanca–Settat
sans solliciter les quotas de l'API Overpass :
  - Busway de Casablanca (BW1–BW2) : tracés & stations
  - Réseau ferroviaire ONCF : voies principales/régionales & gares
  - Autoroutes ADM (A3, A31, A1, A5) : tracés, échangeurs & gares de péage
  - Routes nationales & régionales structurantes (N*, R*)
  - Génération de data/geographic/territory_mapping.csv et data/geographic/sources.json

Usage recommandé (depuis la racine du dépôt) :
  python -m scripts.extract_from_geofabrik
  python scripts/extract_from_geofabrik.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# AUD-059 : garantir la résolution du package `scripts` même lors d'un appel direct sans PYTHONPATH
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import LineString, MultiLineString
from shapely.ops import linemerge, unary_union

try:
    import truststore

    truststore.inject_into_ssl()
except Exception:
    pass

from scripts.collect_geographic_data import (
    BASE_DIR,
    BOUNDARIES_DIR,
    CASA_METRO_BBOX,
    GEO_DIR,
    LINE_OPENING_DATES,
    METRIC_CRS,
    TRANSPORT_DIR,
    WGS84_CRS,
    attach_province,
    build_territory_mapping,
    compute_metric_length_km,
    deduplicate_points,
    save_geojson,
    strip_accents,
)

GEOFABRIK_URL = "https://download.geofabrik.de/africa/morocco-latest.osm.pbf"
PBF_CACHE_PATH = Path(tempfile.gettempdir()) / "morocco-latest.osm.pbf"


def parse_hstore(other_tags: Any) -> dict[str, str]:
    """Parse la chaîne hstore GDAL OSM (`"key"=>"value","key2"=>"value2"`)."""
    if not isinstance(other_tags, str) or not other_tags:
        return {}
    return dict(re.findall(r'"([^"]+)"=>"([^"]*)"', other_tags))


def download_geofabrik_pbf() -> Path:
    if PBF_CACHE_PATH.exists() and PBF_CACHE_PATH.stat().st_size > 150_000_000:
        print(f"  [Geofabrik] Utilisation du cache local : {PBF_CACHE_PATH} ({PBF_CACHE_PATH.stat().st_size / 1048576:.1f} Mo)", flush=True)
        return PBF_CACHE_PATH

    tmp_path = PBF_CACHE_PATH.with_suffix(".part")
    existing = tmp_path.stat().st_size if tmp_path.exists() else 0
    headers = {"User-Agent": "MobilityInsightsCasaSettat/1.0 (Academic GIS; ODbL)"}
    if existing > 0:
        headers["Range"] = f"bytes={existing}-"
        print(f"  [Geofabrik] Reprise du téléchargement depuis {existing / 1048576:.1f} Mo...", flush=True)
    else:
        print(f"  [Geofabrik] Téléchargement de {GEOFABRIK_URL}...", flush=True)

    with requests.get(GEOFABRIK_URL, stream=True, timeout=60, headers=headers) as resp:
        if resp.status_code == 416 and existing > 150_000_000:
            tmp_path.replace(PBF_CACHE_PATH)
            return PBF_CACHE_PATH
        resp.raise_for_status()
        mode = "ab" if resp.status_code == 206 else "wb"
        downloaded = existing if resp.status_code == 206 else 0
        total = downloaded + int(resp.headers.get("Content-Length", 0))
        with open(tmp_path, mode) as fh:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    fh.write(chunk)
                    downloaded += len(chunk)
                    if total and (downloaded % (25 * 1024 * 1024) < 1024 * 1024):
                        print(f"    -> {downloaded / 1048576:.1f} / {total / 1048576:.1f} Mo", flush=True)
        tmp_path.replace(PBF_CACHE_PATH)
    print(f"  [Geofabrik] Téléchargement terminé : {PBF_CACHE_PATH.stat().st_size / 1048576:.1f} Mo", flush=True)
    return PBF_CACHE_PATH


def _clean_multiline(geom, clip_geom):
    if geom is None or geom.is_empty:
        return None
    clipped = geom.intersection(clip_geom)
    if clipped.is_empty:
        return None
    if isinstance(clipped, (LineString, MultiLineString)):
        return clipped
    lns = [g for g in getattr(clipped, "geoms", []) if isinstance(g, (LineString, MultiLineString))]
    return unary_union(lns) if lns else None


def extract_all_transport_layers(pbf_path: Path, region_gdf: gpd.GeoDataFrame, provinces_gdf: gpd.GeoDataFrame) -> dict[str, Any]:
    region_geom = region_gdf.geometry.iloc[0]
    minx, miny, maxx, maxy = region_gdf.total_bounds
    bbox_tuple = (float(minx), float(miny), float(maxx), float(maxy))
    casa_s, casa_w, casa_n, casa_e = CASA_METRO_BBOX
    meta: dict[str, Any] = {}

    # ------------------------------------------------------------------
    # 1. RELATIONS MULTILINESTRINGS (Busway BW1 / BW2)
    # ------------------------------------------------------------------
    print("\n=== 1. EXTRACTION RELATIONS BUSWAY (multilinestrings) ===", flush=True)
    ml_gdf = gpd.read_file(pbf_path, layer="multilinestrings", bbox=(casa_w, casa_s, casa_e, casa_n), engine="pyogrio")
    bw_geoms: dict[str, list[Any]] = {}
    for _, row in ml_gdf.iterrows():
        tags = parse_hstore(row.get("other_tags"))
        name_val = str(row.get("name") or tags.get("name:fr") or tags.get("name") or "")
        ref_val = str(tags.get("ref", "")).upper()
        net_val = str(tags.get("network", ""))
        route_val = str(tags.get("route", ""))
        txt = f"{ref_val} {name_val} {net_val}".upper()
        if route_val == "bus" and ("BUSWAY" in txt or "CASABUSWAY" in txt or re.search(r"\bBW[12]\b", txt)):
            m = re.search(r"\b(BW[12]|B[12])\b", txt)
            code = f"BW{m.group(1)[-1]}" if m else ("BW1" if "1" in txt else ("BW2" if "2" in txt else None))
            if code and row.geometry is not None and not row.geometry.is_empty:
                bw_geoms.setdefault(code, []).append(row.geometry)

    # ------------------------------------------------------------------
    # 2. VOIES LINÉAIRES (lines) : Rail ONCF, Autoroutes, Routes majeures, Couloirs Busway
    # ------------------------------------------------------------------
    print("=== 2. EXTRACTION VOIES LINÉAIRES (lines) ===", flush=True)
    lines_gdf = gpd.read_file(
        pbf_path,
        layer="lines",
        bbox=bbox_tuple,
        where="highway IN ('motorway','trunk','primary','busway') OR railway = 'rail'",
        engine="pyogrio",
    )
    print(f"  -> {len(lines_gdf)} tronçons filtrés dans l'emprise MA-06", flush=True)

    rail_groups: dict[str, list[LineString]] = {}
    hw_groups: dict[str, list[LineString]] = {}
    rd_groups: dict[tuple[str, str], list[LineString]] = {}
    busway_ways: list[LineString] = []

    for _, row in lines_gdf.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty or not geom.intersects(region_geom):
            continue
        hw = str(row.get("highway") or "")
        tags = parse_hstore(row.get("other_tags"))
        name = str(row.get("name") or tags.get("name:fr") or tags.get("name") or "").strip()
        ref = str(tags.get("ref") or "").strip().upper()

        # Couloirs dédiés Busway
        if hw == "busway" and geom.bounds[1] >= casa_s and geom.bounds[3] <= casa_n and geom.bounds[0] >= casa_w and geom.bounds[2] <= casa_e:
            busway_ways.append(geom)

        # Voies ferrées ONCF (hors voies de garage / triage)
        if str(row.get("railway") or "") == "rail":
            if tags.get("service") in {"yard", "siding", "spur", "crossover"}:
                continue
            rkey = name or ref or "Réseau ferroviaire ONCF (Casablanca–Settat)"
            rail_groups.setdefault(rkey, []).append(geom)

        # Autoroutes ADM (A3, A31, A1, A5)
        if hw == "motorway":
            m = re.search(r"\b(A\d{1,2})\b", f"{ref} {name.upper()}")
            code = m.group(1) if m else (ref or name or "Autoroute (ADM)")
            hw_groups.setdefault(code, []).append(geom)

        # Routes nationales & régionales structurantes
        if hw in {"trunk", "primary"} and (ref or hw == "trunk"):
            if ref.startswith("N") or hw == "trunk":
                cat = "Route Nationale"
            elif ref.startswith("R"):
                cat = "Route Régionale"
            else:
                cat = "Axe Principal"
            label = ref or name or cat
            rd_groups.setdefault((label, cat), []).append(geom)

    # Sauvegarde Busway routes (relations BW1/BW2 en priorité, sinon couloirs highway=busway)
    bw_rows = []
    if bw_geoms:
        for code in sorted(bw_geoms.keys()):
            merged = unary_union(bw_geoms[code])
            if isinstance(merged, (LineString, MultiLineString)) and not merged.is_empty:
                ometa = LINE_OPENING_DATES.get(code, {})
                bw_rows.append(
                    {
                        "line_code": code,
                        "name": f"Busway {code}",
                        "mode": "Busway",
                        "segment": "Busway_Casa",
                        "operator": ometa.get("operator", "Casa Transports / RATP Dev Casablanca"),
                        "opening_date": ometa.get("opening_date", "2024-03-01"),
                        "opening_year": 2024,
                        "network_status": "Réseau actuel (OSM)",
                        "geometry": merged,
                    }
                )
    elif busway_ways:
        merged_bw = linemerge(busway_ways)
        if not merged_bw.is_empty:
            bw_rows.append(
                {
                    "line_code": "BW1",
                    "name": "Casabusway (BW1–BW2 · couloirs dédiés)",
                    "mode": "Busway",
                    "segment": "Busway_Casa",
                    "operator": "Casa Transports / RATP Dev Casablanca",
                    "opening_date": "2024-03-01",
                    "opening_year": 2024,
                    "network_status": "Réseau actuel (OSM)",
                    "geometry": merged_bw,
                }
            )

    if bw_rows:
        bw_gdf = gpd.GeoDataFrame(bw_rows, crs=WGS84_CRS)
        bw_gdf["length_km"] = compute_metric_length_km(bw_gdf)
        bw_gdf = attach_province(bw_gdf, provinces_gdf)
        meta["busway_routes"] = {
            **save_geojson(bw_gdf, TRANSPORT_DIR / "busway_routes.geojson"),
            "source": "Geofabrik Morocco OSM PBF (ODbL)",
            "lines": sorted(bw_gdf["line_code"].tolist()),
        }
        print(f"  -> Tracés Busway sauvegardés : {len(bw_gdf)} ({sorted(bw_gdf['line_code'].tolist())})", flush=True)

    # Sauvegarde Ferroviaire ONCF routes
    rail_rows = []
    for name, lns in sorted(rail_groups.items()):
        clipped = _clean_multiline(linemerge(lns), region_geom)
        if clipped is None:
            continue
        rail_rows.append(
            {
                "line_code": "ONCF",
                "name": name,
                "mode": "Ferroviaire",
                "segment": "Reseau_Ferroviaire_ONCF_OSM",
                "operator": "ONCF",
                "opening_date": None,
                "opening_year": None,
                "opening_date_verified": False,
                "network_status": "Instantané statique OSM (date d'ouverture non documentée)",
                "geometry": clipped,
            }
        )
    if rail_rows:
        rail_gdf = gpd.GeoDataFrame(rail_rows, crs=WGS84_CRS)
        rail_gdf["length_km"] = compute_metric_length_km(rail_gdf)
        rail_gdf = attach_province(rail_gdf, provinces_gdf)
        meta["railway_routes"] = {
            **save_geojson(rail_gdf, TRANSPORT_DIR / "railway_routes.geojson", simplify_tol=0.0003),
            "source": "Geofabrik Morocco OSM PBF (ODbL)",
        }
        print(f"  -> Voies ferroviaires ONCF : {len(rail_gdf)} tronçons groupés", flush=True)

    # Sauvegarde Autoroutes ADM
    hw_rows = []
    for ref, lns in sorted(hw_groups.items()):
        clipped = _clean_multiline(linemerge(lns), region_geom)
        if clipped is None:
            continue
        ometa = LINE_OPENING_DATES.get(ref, {})
        has_verified_hw = bool(ometa)
        hw_rows.append(
            {
                "line_code": ref,
                "name": f"Autoroute {ref}" if re.match(r"^A\d+$", ref) else ref,
                "mode": "Autoroute",
                "segment": "Autoroute_A3_A31" if ref in {"A3", "A31"} else "Reseau_Routier_Terrestre",
                "operator": "Autoroutes du Maroc (ADM)",
                "opening_date": ometa.get("opening_date") if has_verified_hw else None,
                "opening_year": int(ometa["opening_year"]) if has_verified_hw else None,
                "opening_date_verified": has_verified_hw,
                "network_status": "Réseau actuel (OSM)" if has_verified_hw else "Instantané statique OSM (date non documentée)",
                "geometry": clipped,
            }
        )
    if hw_rows:
        hw_gdf = gpd.GeoDataFrame(hw_rows, crs=WGS84_CRS)
        hw_gdf["length_km"] = compute_metric_length_km(hw_gdf)
        hw_gdf = attach_province(hw_gdf, provinces_gdf)
        meta["highways"] = {
            **save_geojson(hw_gdf, TRANSPORT_DIR / "highways.geojson", simplify_tol=0.0003),
            "source": "Geofabrik Morocco OSM PBF (ODbL)",
            "refs": sorted(hw_gdf["line_code"].tolist()),
        }
        print(f"  -> Autoroutes sauvegardées : {len(hw_gdf)} ({sorted(hw_gdf['line_code'].tolist())})", flush=True)

    # Sauvegarde Routes Nationales & Régionales
    rd_rows = []
    for (label, cat), lns in sorted(rd_groups.items()):
        clipped = _clean_multiline(linemerge(lns), region_geom)
        if clipped is None:
            continue
        rd_rows.append(
            {
                "line_code": label,
                "name": f"{cat} {label}" if not label.startswith(cat) else label,
                "road_category": cat,
                "mode": "Route structurante",
                "segment": "Reseau_Routier_Terrestre",
                "opening_year": None,
                "opening_date_verified": False,
                "network_status": "Instantané statique OSM (date d'ouverture non documentée)",
                "geometry": clipped,
            }
        )
    if rd_rows:
        rd_gdf = gpd.GeoDataFrame(rd_rows, crs=WGS84_CRS)
        rd_gdf["length_km"] = compute_metric_length_km(rd_gdf)
        rd_gdf = attach_province(rd_gdf, provinces_gdf)
        meta["major_roads"] = {
            **save_geojson(rd_gdf, TRANSPORT_DIR / "major_roads.geojson", simplify_tol=0.0006),
            "source": "Geofabrik Morocco OSM PBF (ODbL)",
        }
        print(f"  -> Routes nationales & régionales : {len(rd_gdf)} axes", flush=True)

    # ------------------------------------------------------------------
    # 3. POINTS : Gares ONCF, Stations Busway, Échangeurs & Péages
    # ------------------------------------------------------------------
    print("=== 3. EXTRACTION POINTS (gares ONCF, stations Busway, échangeurs/péages) ===", flush=True)
    pts_gdf = gpd.read_file(
        pbf_path,
        layer="points",
        bbox=bbox_tuple,
        where=(
            "highway IN ('motorway_junction','bus_stop') "
            "OR barrier = 'toll_booth' "
            "OR other_tags LIKE '%\"railway\"=>\"station\"%' "
            "OR other_tags LIKE '%\"railway\"=>\"halt\"%' "
            "OR other_tags LIKE '%Busway%' "
            "OR other_tags LIKE '%Casabusway%'"
        ),
        engine="pyogrio",
    )
    print(f"  -> {len(pts_gdf)} points candidats extraits", flush=True)

    rail_st_rows = []
    busway_st_rows = []
    hw_node_rows = []

    bw_geom_union = unary_union(bw_gdf.to_crs(METRIC_CRS).geometry.tolist()) if bw_rows else None

    for _, row in pts_gdf.iterrows():
        pt = row.geometry
        if pt is None or pt.is_empty or not pt.within(region_geom):
            continue
        tags = parse_hstore(row.get("other_tags"))
        name = str(row.get("name") or tags.get("name:fr") or tags.get("name") or "").strip()
        hw = str(row.get("highway") or "")
        barrier = str(row.get("barrier") or "")
        rail = str(tags.get("railway") or "")
        osm_id = int(row.get("osm_id")) if pd.notna(row.get("osm_id")) else 0

        if rail in {"station", "halt"} and name:
            if tags.get("tram") == "yes" or "tram" in strip_accents(name):
                continue
            rail_st_rows.append(
                {
                    "station_name": name,
                    "station_type": "Gare ONCF" if rail == "station" else "Halte ferroviaire",
                    "mode": "Ferroviaire",
                    "segment": "Reseau_Ferroviaire_ONCF_OSM",
                    "operator": tags.get("operator", "ONCF"),
                    "opening_year": None,
                    "opening_date_verified": False,
                    "osm_id": osm_id,
                    "geometry": pt,
                }
            )
        elif hw == "motorway_junction" or barrier == "toll_booth":
            is_toll = barrier == "toll_booth"
            hw_node_rows.append(
                {
                    "node_name": name or tags.get("ref") or ("Gare de péage" if is_toll else "Échangeur autoroutier"),
                    "node_type": "Gare de péage" if is_toll else "Échangeur autoroutier",
                    "mode": "Autoroute",
                    "segment": "Reseau_Autoroutier_ADM_OSM",
                    "opening_year": None,
                    "opening_date_verified": False,
                    "osm_id": osm_id,
                    "geometry": pt,
                }
            )
        elif hw == "bus_stop" and name and (casa_s <= pt.y <= casa_n and casa_w <= pt.x <= casa_e):
            txt = f"{name} {tags.get('network','')} {tags.get('operator','')} {tags.get('ref','')}".upper()
            is_bw_tag = ("BUSWAY" in txt) or ("CASABUSWAY" in txt) or bool(re.search(r"\bBW[12]\b", txt))
            if is_bw_tag:
                m = re.search(r"\b(BW[12])\b", txt)
                line_c = m.group(1) if m else "BW1–BW2"
                busway_st_rows.append(
                    {
                        "station_name": name,
                        "mode": "Busway",
                        "segment": "Busway_Casa",
                        "lines": line_c,
                        "opening_year": 2024,
                        "osm_id": osm_id,
                        "geometry": pt,
                    }
                )

    # Compléter les stations Busway par proximité spatiale (< 45 m) des tracés BW1/BW2 vérifiés
    if bw_geom_union is not None and not pts_gdf.empty:
        casa_stops = pts_gdf[
            (pts_gdf["highway"] == "bus_stop")
            & pts_gdf["name"].notna()
            & (pts_gdf.geometry.y >= casa_s)
            & (pts_gdf.geometry.y <= casa_n)
            & (pts_gdf.geometry.x >= casa_w)
            & (pts_gdf.geometry.x <= casa_e)
        ].copy()
        if not casa_stops.empty:
            cs_m = casa_stops.to_crs(METRIC_CRS)
            bw_proj = bw_gdf.to_crs(METRIC_CRS)
            for idx, r_m in cs_m.iterrows():
                if r_m.geometry.distance(bw_geom_union) <= 35.0:
                    orig = casa_stops.loc[idx]
                    nm = str(orig["name"]).strip()
                    near_codes = [
                        bw_proj.loc[bidx, "line_code"]
                        for bidx, brow in bw_proj.iterrows()
                        if r_m.geometry.distance(brow.geometry) <= 35.0
                    ]
                    busway_st_rows.append(
                        {
                            "station_name": nm,
                            "mode": "Busway",
                            "segment": "Busway_Casa",
                            "lines": ", ".join(sorted(set(near_codes))) or "BW1–BW2",
                            "opening_year": 2024,
                            "osm_id": int(orig["osm_id"]) if pd.notna(orig.get("osm_id")) else 0,
                            "geometry": orig.geometry,
                        }
                    )

    if rail_st_rows:
        rst_gdf = deduplicate_points(gpd.GeoDataFrame(rail_st_rows, crs=WGS84_CRS), "station_name", tol_m=300.0)
        rst_gdf = attach_province(rst_gdf, provinces_gdf)
        meta["railway_stations"] = {
            **save_geojson(rst_gdf, TRANSPORT_DIR / "railway_stations.geojson"),
            "source": "Geofabrik Morocco OSM PBF (ODbL)",
        }
        print(f"  -> Gares ferroviaires ONCF : {len(rst_gdf)}", flush=True)

    if busway_st_rows:
        bst_gdf = deduplicate_points(gpd.GeoDataFrame(busway_st_rows, crs=WGS84_CRS), "station_name", extra_col="lines", tol_m=180.0)
        bst_gdf = attach_province(bst_gdf, provinces_gdf)
        meta["busway_stations"] = {
            **save_geojson(bst_gdf, TRANSPORT_DIR / "busway_stations.geojson"),
            "source": "Geofabrik Morocco OSM PBF (ODbL)",
        }
        print(f"  -> Stations Busway dédupliquées : {len(bst_gdf)}", flush=True)

    if hw_node_rows:
        hwn_gdf = deduplicate_points(gpd.GeoDataFrame(hw_node_rows, crs=WGS84_CRS), "node_name", tol_m=350.0)
        hwn_gdf = attach_province(hwn_gdf, provinces_gdf)
        meta["highway_nodes"] = {
            **save_geojson(hwn_gdf, TRANSPORT_DIR / "highway_nodes.geojson"),
            "source": "Geofabrik Morocco OSM PBF (ODbL)",
        }
        print(f"  -> Échangeurs & péages : {len(hwn_gdf)}", flush=True)

    return meta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extraction locale OSM Geofabrik Maroc pour la région Casablanca–Settat (AUD-059)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Vérifie les imports, les chemins de limites locales et la configuration sans téléchargement ni écriture.",
    )
    args = parser.parse_args(argv)

    reg_path = BOUNDARIES_DIR / "region.geojson"
    prov_path = BOUNDARIES_DIR / "provinces.geojson"
    if args.dry_run:
        print(
            f"[DRY-RUN] Imports OK · BASE_DIR={BASE_DIR} · "
            f"region.geojson={'OK' if reg_path.exists() else 'ABSENT'} · "
            f"provinces.geojson={'OK' if prov_path.exists() else 'ABSENT'} · "
            f"url={GEOFABRIK_URL}"
        )
        return 0

    region_gdf = gpd.read_file(reg_path)
    provinces_gdf = gpd.read_file(prov_path)

    pbf_path = download_geofabrik_pbf()
    t_meta = extract_all_transport_layers(pbf_path, region_gdf, provinces_gdf)
    mapping_meta = build_territory_mapping()

    def _desc(path: Path) -> dict[str, Any]:
        g = gpd.read_file(path)
        return {
            "file": str(path.relative_to(BASE_DIR)).replace("\\", "/"),
            "feature_count": int(len(g)),
            "geometry_types": sorted(g.geometry.geom_type.unique().tolist()) if not g.empty else [],
            "crs": str(g.crs or WGS84_CRS),
            "file_size_kb": round(path.stat().st_size / 1024.0, 1),
        }

    layers_registry: dict[str, Any] = {}
    for k, p in [
        ("region", BOUNDARIES_DIR / "region.geojson"),
        ("provinces", BOUNDARIES_DIR / "provinces.geojson"),
        ("municipalities", BOUNDARIES_DIR / "municipalities.geojson"),
        ("tramway_routes", TRANSPORT_DIR / "tramway_routes.geojson"),
        ("tramway_stations", TRANSPORT_DIR / "tramway_stations.geojson"),
    ]:
        if p.exists():
            layers_registry[k] = {**_desc(p), "source": "OpenStreetMap via Overpass API (ODbL)"}
    layers_registry.update(t_meta)

    registry = {
        "project": "Mobility Insights — Casablanca–Settat",
        "collected_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "crs_output": WGS84_CRS,
        "crs_metric_calculations": METRIC_CRS,
        "primary_source": {
            "name": "OpenStreetMap contributors (Overpass API & Geofabrik Morocco Extract)",
            "url": "https://www.openstreetmap.org/copyright",
            "geofabrik_url": GEOFABRIK_URL,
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
        "layers": layers_registry,
        "territory_mapping": mapping_meta,
    }

    sources_path = GEO_DIR / "sources.json"
    with open(sources_path, "w", encoding="utf-8") as fh:
        json.dump(registry, fh, ensure_ascii=False, indent=2)

    print(f"\n=== EXTRACTION GEOFABRIK TERMINÉE : {sources_path} ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
