"""
Traitement géospatial, jointure dataset CSV <-> GeoJSON et analyses territoriales (EPSG:32629).

Garanties scientifiques :
  - Jamais d'agrégation entre benchmarks nationaux et données régionales.
  - Jamais de double comptage entre TCSP_Casa_Combine et Tramway_Casa / Busway_Casa.
  - Jamais de double comptage entre agrégats régionaux et provinces/préfectures.
  - Jamais d'affectation d'une statistique régionale à une station individuelle.
  - Calculs métriques (surfaces, longueurs, densités, buffers 400m/500m/800m) en UTM 29N (EPSG:32629).
  - Filtrage temporel strict des lignes selon leur date d'ouverture officielle vérifiée.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.ops import unary_union

from src.geo_loader import METRIC_CRS, WGS84_CRS, load_territory_mapping
from src.time_series_analysis import compute_day_weighted_rate


def _compute_metric_area_km2(gdf: gpd.GeoDataFrame) -> pd.Series:
    """
    AUD-044 : calcule systématiquement les surfaces projetées pleine précision en UTM 29N (EPSG:32629)
    afin que les tableaux choroplèthes (densité de population) et l'analyse spatiale utilisent exactement
    la même définition géométrique de surface.
    """
    if gdf is None or gdf.empty or "geometry" not in gdf.columns:
        return pd.Series(dtype=float)
    proj = gdf.to_crs(METRIC_CRS) if gdf.crs is not None else gdf
    return proj.geometry.area / 1_000_000.0


@dataclass(frozen=True)
class GeoIndicatorSpec:
    key: str
    label: str
    column: str
    unit: str
    agg_mode: str  # "mean" | "sum" | "density"
    segments: tuple[str, ...]
    granularity: str  # "province" | "corridor_and_city"
    description: str
    is_stock: bool = False


GEO_INDICATORS: dict[str, GeoIndicatorSpec] = {
    "population": GeoIndicatorSpec(
        key="population",
        label="Population totale",
        column="Population_Totale",
        unit="hab.",
        agg_mode="mean",
        segments=("Contexte_Demographique",),
        granularity="province",
        description="Population résidente (RGPH / interpolations intercensitaires) par préfecture/province.",
        is_stock=True,
    ),
    "population_density": GeoIndicatorSpec(
        key="population_density",
        label="Densité de population",
        column="Population_Totale",
        unit="hab./km²",
        agg_mode="density",
        segments=("Contexte_Demographique",),
        granularity="province",
        description="Population rapportée à la surface projetée réelle (EPSG:32629) de chaque territoire.",
        is_stock=True,
    ),
    "immatriculations": GeoIndicatorSpec(
        key="immatriculations",
        label="Nouvelles immatriculations (mensuelles)",
        column="Immatriculations_Nouvelles",
        unit="véh./mois",
        agg_mode="mean",
        segments=("Parc_Automobile",),
        granularity="province",
        description="Flux mensuel moyen d'immatriculations neuves par province (sous-zones Casa consolidées sans double comptage).",
        is_stock=False,
    ),
    "accidents": GeoIndicatorSpec(
        key="accidents",
        label="Accidents corporels (mensuels)",
        column="Nombre_Accidents",
        unit="acc./mois",
        agg_mode="mean",
        segments=("Securite_Routiere",),
        granularity="province",
        description="Nombre moyen mensuel d'accidents corporels de la circulation par préfecture/province.",
        is_stock=False,
    ),
    "deces": GeoIndicatorSpec(
        key="deces",
        label="Décès routiers (mensuels)",
        column="Nombre_Deces",
        unit="décès/mois",
        agg_mode="mean",
        segments=("Securite_Routiere",),
        granularity="province",
        description="Nombre moyen mensuel de tués sur la route par préfecture/province.",
        is_stock=False,
    ),
    "blesses": GeoIndicatorSpec(
        key="blesses",
        label="Blessés routiers (graves + légers / mois)",
        column="_BLESSES_TOTAL",
        unit="blessés/mois",
        agg_mode="mean",
        segments=("Securite_Routiere",),
        granularity="province",
        description="Somme mensuelle moyenne des blessés graves et légers par préfecture/province.",
        is_stock=False,
    ),
    "reseau_routier_km": GeoIndicatorSpec(
        key="reseau_routier_km",
        label="Linéaire routier classé",
        column="Reseau_Km_Reel",
        unit="km",
        agg_mode="mean",
        segments=("Reseau_Routier_Terrestre",),
        granularity="province",
        description="Longueur du réseau routier classé (nationales, régionales, provinciales) par province.",
        is_stock=True,
    ),
    "parc_auto": GeoIndicatorSpec(
        key="parc_auto",
        label="Parc automobile en circulation",
        column="Parc_Automobile_Total",
        unit="véhicules",
        agg_mode="mean",
        segments=("Parc_Automobile",),
        granularity="province",
        description="Stock total de véhicules en circulation (disponible sur Casablanca et Mohammedia).",
        is_stock=True,
    ),
    "voyageurs_mois": GeoIndicatorSpec(
        key="voyageurs_mois",
        label="Volume mensuel de voyageurs (TC)",
        column="Voyageurs_Mois",
        unit="voy./mois",
        agg_mode="mean",
        segments=("Tramway_Casa", "Busway_Casa", "TNR_Casa_Settat", "Train_Regional_ONCF"),
        granularity="corridor_and_city",
        description="Volume mensuel de voyageurs sur les réseaux collectifs (hors TCSP combiné pour éviter le double comptage).",
        is_stock=False,
    ),
    "demande_jour": GeoIndicatorSpec(
        key="demande_jour",
        label="Demande / Flux journaliers estimés",
        column="Usagers_ou_Vehicules_Jour_Estime",
        unit="usagers ou véh./j",
        agg_mode="mean",
        segments=("Tramway_Casa", "Busway_Casa", "TNR_Casa_Settat", "Autoroute_A3_A31", "Train_Regional_ONCF"),
        granularity="corridor_and_city",
        description="Flux journalier par réseau/corridor (voyageurs/j pour TC, véhicules/j pour A3–A31 — non additionnés).",
        is_stock=False,
    ),
    "saturation": GeoIndicatorSpec(
        key="saturation",
        label="Taux de saturation moyen",
        column="Taux_Saturation_Pct",
        unit="%",
        agg_mode="mean",
        segments=("Tramway_Casa", "Busway_Casa", "TNR_Casa_Settat", "Autoroute_A3_A31"),
        granularity="corridor_and_city",
        description="Taux de saturation d'exploitation moyen sur les réseaux urbains (Casablanca) et corridors (Casa–Berrechid–Settat).",
        is_stock=False,
    ),
    "temps_trajet": GeoIndicatorSpec(
        key="temps_trajet",
        label="Temps moyen de trajet",
        column="Temps_Trajet_Moyen_Min",
        unit="min",
        agg_mode="mean",
        segments=("Tramway_Casa", "Busway_Casa", "TNR_Casa_Settat", "Autoroute_A3_A31"),
        granularity="corridor_and_city",
        description="Temps de trajet moyen par réseau/corridor (Casablanca & Casa–Berrechid–Settat).",
        is_stock=False,
    ),
    "flotte_vehicules": GeoIndicatorSpec(
        key="flotte_vehicules",
        label="Flotte en exploitation (TC & Taxis)",
        column="Nombre_Vehicules_Flotte",
        unit="véhicules / rames",
        agg_mode="mean",
        segments=("Tramway_Casa", "Busway_Casa", "Taxi_Casa"),
        granularity="corridor_and_city",
        description="Nombre de rames, bus articulés ou taxis en exploitation sur le périmètre de Casablanca.",
        is_stock=True,
    ),
}

# Sous-zones de Casablanca dans Parc_Automobile pouvant être sommées proprement par date pour reconstituer Casablanca
CASABLANCA_PARC_SUBZONES = {
    "Casablanca - Est",
    "Casablanca - Nord",
    "Casablanca - Sud",
    "Casablanca - Sidi Bernoussi",
}


def attach_canonical_territory(
    df: pd.DataFrame,
    mapping_df: pd.DataFrame | None = None,
    base_dir: str | None = None,
) -> pd.DataFrame:
    """Enrichit une copie du DataFrame CSV avec territory_id et geographic_level sans altérer la source."""
    if mapping_df is None or mapping_df.empty:
        mapping_df = load_territory_mapping(base_dir=base_dir)
    out = df.copy()
    out["_zone_clean"] = out["Zone"].astype(str).str.strip()
    if mapping_df.empty:
        out["territory_id"] = out["_zone_clean"].str.lower()
        out["canonical_name"] = out["_zone_clean"]
        out["geographic_level"] = "Non classé"
        out["is_province_mappable"] = False
        out["is_national_benchmark"] = False
        return out.drop(columns=["_zone_clean"])

    m = mapping_df[
        [
            "csv_zone",
            "territory_id",
            "canonical_name",
            "geographic_level",
            "is_province_mappable",
            "is_national_benchmark",
        ]
    ].drop_duplicates(subset=["csv_zone"])
    out = out.merge(m, left_on="_zone_clean", right_on="csv_zone", how="left")
    out["is_province_mappable"] = out["is_province_mappable"].fillna(False).astype(bool)
    out["is_national_benchmark"] = out["is_national_benchmark"].fillna(False).astype(bool)
    return out.drop(columns=["_zone_clean", "csv_zone"], errors="ignore")


def filter_csv_for_geo(
    df: pd.DataFrame,
    selected_year: int | None = None,
    selected_month: int | None = None,
    selected_statuses: list[str] | None = None,
    selected_segments: list[str] | None = None,
) -> pd.DataFrame:
    """Filtre le DataFrame CSV selon l'année, le mois, le statut de fiabilité et les segments."""
    out = df.copy()
    if selected_year is not None and "Annee" in out.columns:
        out = out[out["Annee"] == int(selected_year)]
    if selected_month is not None and "Mois" in out.columns:
        out = out[out["Mois"] == int(selected_month)]
    if selected_statuses:
        col = "Statut_Label" if "Statut_Label" in out.columns else "Statut_Donnee"
        out = out[out[col].astype(str).isin(selected_statuses)]
    if selected_segments:
        out = out[out["Segment"].isin(selected_segments)]
    return out


# Dates officielles vérifiées de mise en service (YYYY-MM) pour filtrage mensuel strict (MI-021, AUD-043)
VERIFIED_OPENING_YM: dict[str, tuple[int, int]] = {
    "T1": (2012, 12),
    "T2": (2019, 1),
    "T3": (2024, 9),
    "T4": (2024, 9),
    "BW1": (2024, 3),
    "BW2": (2024, 3),
    "A3": (2001, 1),
    "A31": (2025, 11),
}


def filter_infrastructure_by_year(
    gdf: gpd.GeoDataFrame,
    selected_year: int | None,
    selected_month: int | None = None,
    include_undated_static: bool = True,
) -> gpd.GeoDataFrame:
    """
    Masque toute infrastructure disposant d'une date d'ouverture vérifiée (Tramway T1–T4, Busway BW1–BW2,
    Autoroutes A3/A31) avant sa mise en service (MI-021, AUD-043).
    Distingue explicitement les entités datées vérifiées des couches statiques OSM 2026 sans date
    d'ouverture individuelle prouvée (gares/voies ONCF, routes N/R, nœuds autoroutiers).
    """
    if gdf is None or gdf.empty:
        return gdf

    out = gdf.copy()
    verified_mask = pd.Series(False, index=out.index, dtype=bool)
    oy = pd.Series(np.nan, index=out.index, dtype=float)
    om = pd.Series(1, index=out.index, dtype=int)

    # 1. Identifier les entités aux dates d'ouverture vérifiées (T1–T4, BW1–BW2, A3, A31)
    for col_cand in ("line_code", "lines", "ref", "name_fr", "name"):
        if col_cand in out.columns:
            vals = out[col_cand].fillna("").astype(str).str.upper()
            # Ordre décroissant pour qu'une station multi-lignes (ex. T1 + T3) garde sa date la plus précoce (T1)
            for code, (vy, vm) in sorted(VERIFIED_OPENING_YM.items(), key=lambda kv: kv[1], reverse=True):
                hit = vals.str.contains(rf"\b{code}\b", regex=True)
                oy = oy.where(~hit, float(vy))
                om = om.where(~hit, vm)
                verified_mask = verified_mask | hit

    for net_col in ("network", "mode", "segment"):
        if net_col in out.columns:
            is_bw = out[net_col].fillna("").astype(str).str.contains("busway", case=False)
            oy = oy.where(~is_bw, 2024.0)
            om = om.where(~is_bw, 3)
            verified_mask = verified_mask | is_bw

    # Si le fichier contient explicitement une colonne `opening_date_verified`, la respecter
    if "opening_date_verified" in out.columns:
        explicit_v = out["opening_date_verified"].fillna(False).astype(bool)
        if explicit_v.any() and "opening_year" in out.columns:
            raw_oy = pd.to_numeric(out["opening_year"], errors="coerce")
            oy = oy.where(verified_mask, raw_oy.where(explicit_v))
            verified_mask = verified_mask | explicit_v
    elif "opening_year" in out.columns:
        # Pour d'éventuelles couches datées personnalisées (hors valeurs sentinelles statiques OSM 1960 / 2001 non A3)
        raw_oy = pd.to_numeric(out["opening_year"], errors="coerce")
        mode_s = out["mode"].fillna("").astype(str) if "mode" in out.columns else pd.Series("", index=out.index)
        is_undated_static_osm = (
            mode_s.isin({"Ferroviaire", "Route structurante"})
            | ((mode_s == "Autoroute") & (~verified_mask))
        )
        custom_dated = (~verified_mask) & (~is_undated_static_osm) & raw_oy.notna()
        oy = oy.where(~custom_dated, raw_oy)
        verified_mask = verified_mask | custom_dated

    if "opening_date" in out.columns:
        parsed_od = pd.to_datetime(out["opening_date"], errors="coerce")
        has_verified_od = parsed_od.notna() & verified_mask
        oy = oy.where(~has_verified_od, parsed_od.dt.year.astype(float))
        om = om.where(~has_verified_od, parsed_od.dt.month.fillna(1).astype(int))

    out["opening_date_verified"] = verified_mask
    out["temporal_layer_type"] = np.where(
        verified_mask,
        "Date d'ouverture vérifiée",
        "Instantané statique OSM 2026 (date d'ouverture non documentée)",
    )

    if selected_year is None:
        return out

    cutoff = (int(selected_year), int(selected_month) if selected_month is not None else 12)
    dated_ok = (~verified_mask) | (oy < cutoff[0]) | ((oy == cutoff[0]) & (om <= cutoff[1]))
    if not include_undated_static:
        keep_mask = verified_mask & dated_ok
    else:
        keep_mask = dated_ok
    return out.loc[keep_mask].copy()


def _summarize_reliability(series_status: pd.Series) -> tuple[str, float]:
    if series_status.empty:
        return "Non renseigné", 0.0
    s = series_status.fillna("Non renseigné").astype(str).str.strip()
    dominant = s.value_counts().index[0]
    real_or_mix = s.isin(
        [
            "Reelle_Officielle",
            "Calculee_Donnees_Reelles",
            "Mixte_Reelle_Estimee",
            "Réelle officielle",
            "Calculée sur données réelles",
            "Mixte (bilan réel + désagrégation)",
        ]
    ).mean() * 100.0
    return dominant, round(float(real_or_mix), 1)


def compute_province_indicator_table(
    df: pd.DataFrame,
    provinces_gdf: gpd.GeoDataFrame,
    indicator_key: str,
    mapping_df: pd.DataFrame | None = None,
    selected_year: int | None = None,
    selected_month: int | None = None,
    selected_statuses: list[str] | None = None,
    allow_year_fallback: bool = True,
) -> tuple[gpd.GeoDataFrame, pd.DataFrame, dict[str, Any]]:
    """
    Joint un indicateur provincial du CSV aux 9 polygones de provinces.geojson.
      - Préserve les zéros réels de sécurité routière (MI-019)
      - Respecte la date/le mois exact sans substituer une année future (MI-020)
      - Prend la dernière observation chronologique pour les stocks (MI-020).
    """
    spec = GEO_INDICATORS[indicator_key]
    base_gdf = provinces_gdf.copy()
    if base_gdf.empty:
        return base_gdf, pd.DataFrame(), {"error": "Couche provinces absente."}

    enriched = attach_canonical_territory(df, mapping_df=mapping_df)
    # Exclure impérativement les benchmarks nationaux
    enriched = enriched[~enriched["is_national_benchmark"]].copy()
    # Restreindre aux segments natifs de l'indicateur (évite le broadcast macro et le double comptage)
    enriched = enriched[enriched["Segment"].isin(spec.segments)].copy()

    # Préparer la colonne de valeur
    if spec.column == "_BLESSES_TOTAL":
        g_col = pd.to_numeric(enriched.get("Nombre_Blesses_Graves"), errors="coerce")
        l_col = pd.to_numeric(enriched.get("Nombre_Blesses_Legers"), errors="coerce")
        enriched["_val"] = g_col.fillna(0) + l_col.fillna(0)
        both_na = g_col.isna() & l_col.isna()
        enriched.loc[both_na, "_val"] = np.nan
    else:
        enriched["_val"] = pd.to_numeric(enriched.get(spec.column), errors="coerce")

    # MI-019 : ne conserver le filtre > 0 que pour les stocks/services où 0 signifie non opérationnel,
    # jamais pour la sécurité routière (0 décès/mois est une observation réelle valide !)
    safety_keys = {"accidents", "deces", "blesses", "blesses_graves"}
    if indicator_key in safety_keys:
        enriched = enriched[enriched["_val"].notna() & (enriched["_val"] >= 0)].copy()
    else:
        enriched = enriched[enriched["_val"].notna() & (enriched["_val"] > 0)].copy()

    if selected_statuses:
        col_st = "Statut_Label" if "Statut_Label" in enriched.columns else "Statut_Donnee"
        enriched = enriched[enriched[col_st].astype(str).isin(selected_statuses)].copy()

    # Filtrer uniquement le niveau provincial (jamais les totaux régionaux Casablanca-Settat / Grand Casablanca)
    if indicator_key == "immatriculations":
        # Pour Casablanca, sommer les 4 sous-zones par date si Casablanca direct n'existe pas sur la date
        prov_direct = enriched[enriched["is_province_mappable"]].copy()
        casa_subs = enriched[enriched["Zone"].isin(CASABLANCA_PARC_SUBZONES)].copy()
        if not casa_subs.empty:
            st_col = "Statut_Label" if "Statut_Label" in casa_subs.columns else "Statut_Donnee"
            casa_agg = (
                casa_subs.groupby(["Date", "Annee", "Mois"], as_index=False)
                .agg(
                    _val=("_val", "sum"),
                    _st=(st_col, "first"),
                    Source_Reference=("Source_Reference", "first"),
                )
            )
            casa_agg["territory_id"] = "casablanca"
            casa_agg["canonical_name"] = "Préfecture de Casablanca"
            casa_agg[st_col] = casa_agg["_st"]
            # Ne pas doubler les dates où Casablanca direct est déjà renseigné
            existing_casa_dates = set(prov_direct[prov_direct["territory_id"] == "casablanca"]["Date"].unique())
            casa_agg = casa_agg[~casa_agg["Date"].isin(existing_casa_dates)]
            prov_work = pd.concat(
                [
                    prov_direct[["Date", "Annee", "Mois", "territory_id", "canonical_name", "_val", st_col, "Source_Reference"]],
                    casa_agg[["Date", "Annee", "Mois", "territory_id", "canonical_name", "_val", st_col, "Source_Reference"]],
                ],
                ignore_index=True,
            )
        else:
            st_col = "Statut_Label" if "Statut_Label" in prov_direct.columns else "Statut_Donnee"
            prov_work = prov_direct[["Date", "Annee", "Mois", "territory_id", "canonical_name", "_val", st_col, "Source_Reference"]].copy()
    else:
        st_col = "Statut_Label" if "Statut_Label" in enriched.columns else "Statut_Donnee"
        prov_work = enriched[enriched["is_province_mappable"]].copy()
        if not prov_work.empty:
            prov_work = prov_work[["Date", "Annee", "Mois", "territory_id", "canonical_name", "_val", st_col, "Source_Reference"]].copy()

    available_years = sorted(prov_work["Annee"].dropna().astype(int).unique().tolist()) if not prov_work.empty else []
    used_year = selected_year
    fallback_note = None

    if selected_year is not None and not prov_work.empty:
        sub_y = prov_work[prov_work["Annee"] == int(selected_year)]
        if not sub_y.empty:
            prov_work = sub_y
        elif allow_year_fallback and available_years:
            # MI-020 : bascule autorisée uniquement vers le passé vérifié (<= selected_year), jamais vers le futur
            le_years = [y for y in available_years if y <= int(selected_year)]
            if le_years:
                used_year = max(le_years)
                prov_work = prov_work[prov_work["Annee"] == used_year]
                fallback_note = (
                    f"Indicateur « {spec.label} » non renseigné en {selected_year} : "
                    f"affichage de la dernière année antérieure vérifiée ({used_year})."
                )
            else:
                prov_work = prov_work.iloc[0:0]
                used_year = None
                fallback_note = (
                    f"Indicateur « {spec.label} » absent en {selected_year} "
                    f"(première année disponible : {min(available_years)} — aucune substitution future)."
                )
        else:
            prov_work = prov_work.iloc[0:0]
            used_year = None
            if available_years:
                fallback_note = (
                    f"Indicateur « {spec.label} » non renseigné en {selected_year} "
                    f"(années disponibles : {min(available_years)}–{max(available_years)})."
                )

    if selected_month is not None and not prov_work.empty:
        # MI-020 : respecter strictement le mois demandé sans revenir silencieusement à l'année complète
        prov_work = prov_work[prov_work["Mois"] == int(selected_month)]
        if prov_work.empty and fallback_note is None:
            fallback_note = f"Aucune observation pour le mois {selected_month:02d}/{used_year or selected_year}."

    agg_rows = []
    if not prov_work.empty:
        st_col = "Statut_Label" if "Statut_Label" in prov_work.columns else "Statut_Donnee"
        for tid, g in prov_work.groupby("territory_id"):
            g_sorted = g.sort_values("Date") if "Date" in g.columns else g
            # MI-020 : pour les stocks (population, parc auto, linéaire routier), utiliser la fin de période
            val = float(g_sorted["_val"].iloc[-1]) if spec.is_stock else float(g_sorted["_val"].mean())
            dom_status, real_pct = _summarize_reliability(g[st_col])
            sources = ", ".join(sorted(g["Source_Reference"].dropna().astype(str).unique().tolist()))
            agg_rows.append(
                {
                    "territory_id": tid,
                    "value": val,
                    "obs_count": int(len(g)),
                    "dominant_status": dom_status,
                    "real_or_mixed_pct": real_pct,
                    "period_used": f"{int(g['Annee'].min())}"
                    if g["Annee"].min() == g["Annee"].max()
                    else f"{int(g['Annee'].min())}–{int(g['Annee'].max())}",
                    "source_ref": sources,
                }
            )

    agg_df = pd.DataFrame(agg_rows)
    joined = base_gdf.merge(agg_df, on="territory_id", how="left") if not agg_df.empty else base_gdf.assign(
        value=np.nan,
        obs_count=0,
        dominant_status="Non disponible",
        real_or_mixed_pct=0.0,
        period_used="—",
        source_ref="—",
    )

    # AUD-044 : utiliser systématiquement la surface projetée UTM 29N pleine précision (cohérence exacte avec compute_spatial_analytics)
    if "geometry" in joined.columns and not joined.empty:
        joined["area_km2_exact"] = _compute_metric_area_km2(joined).to_numpy(dtype=float)
        joined["area_km2"] = joined["area_km2_exact"]

    if spec.agg_mode == "density" and "area_km2" in joined.columns:
        joined["raw_population"] = joined["value"]
        joined["value"] = np.where(
            joined["value"].notna() & (joined["area_km2"] > 0),
            joined["value"] / joined["area_km2"],
            np.nan,
        )

    joined["obs_count"] = joined["obs_count"].fillna(0).astype(int)
    joined["dominant_status"] = joined["dominant_status"].fillna("Non disponible")
    joined["real_or_mixed_pct"] = joined["real_or_mixed_pct"].fillna(0.0)
    joined["period_used"] = joined["period_used"].fillna("—")
    joined["source_ref"] = joined["source_ref"].fillna("—")

    valid_rows = joined[joined["value"].notna()].sort_values("value", ascending=False)
    ranking_df = pd.DataFrame(
        {
            "Territoire": valid_rows["short_name"].values,
            "Type": valid_rows["territory_type"].values if "territory_type" in valid_rows.columns else "—",
            f"{spec.label} ({spec.unit})": valid_rows["value"].round(2).values,
            "Surface (km²)": valid_rows["area_km2"].round(1).values if "area_km2" in valid_rows.columns else np.nan,
            "Période": valid_rows["period_used"].values,
            "Observations": valid_rows["obs_count"].values,
            "Statut dominant": valid_rows["dominant_status"].values,
        }
    )

    meta = {
        "indicator_label": spec.label,
        "unit": spec.unit,
        "granularity": spec.granularity,
        "description": spec.description,
        "covered_provinces": int(joined["value"].notna().sum()),
        "total_provinces": int(len(joined)),
        "available_years": available_years,
        "used_year": used_year,
        "fallback_note": fallback_note,
        "is_stock": spec.is_stock,
    }
    return joined, ranking_df, meta


def compute_corridor_and_network_metrics(
    df: pd.DataFrame,
    selected_year: int | None = None,
    selected_month: int | None = None,
    selected_statuses: list[str] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Calcule les indicateurs de demande, saturation, temps de trajet et flotte au niveau exact
    des réseaux/corridors (Casablanca pour Tramway/Busway/Taxis, Casa–Berrechid–Settat pour TNR & A3–A31,
    Provinces ONCF pour Train_Regional_ONCF).

    Exclut TCSP_Casa_Combine et les benchmarks nationaux pour empêcher tout double comptage.
    """
    target_segments = [
        "Tramway_Casa",
        "Busway_Casa",
        "Bus_Casa",
        "TNR_Casa_Settat",
        "Train_Regional_ONCF",
        "Autoroute_A3_A31",
        "Trafic_Routier_Postes_Permanents",
    ]
    sub = df[df["Segment"].isin(target_segments)].copy()
    if selected_statuses:
        st_col = "Statut_Label" if "Statut_Label" in sub.columns else "Statut_Donnee"
        sub = sub[sub[st_col].astype(str).isin(selected_statuses)].copy()

    avail_years = sorted(sub["Annee"].dropna().astype(int).unique().tolist()) if not sub.empty else []
    used_year = selected_year
    fallback_note = None
    if selected_year is not None and not sub.empty:
        sub_y = sub[sub["Annee"] == int(selected_year)]
        if not sub_y.empty:
            sub = sub_y
        elif avail_years:
            le_years = [y for y in avail_years if y <= int(selected_year)]
            if le_years:
                used_year = max(le_years)
                sub = sub[sub["Annee"] == used_year]
                fallback_note = f"Aucune donnée de réseau sur {selected_year} : affichage de la dernière année antérieure ({used_year})."
            else:
                # MI-020 : ne jamais substituer une année future lorsqu'aucune donnée antérieure n'existe
                used_year = None
                sub = sub.iloc[0:0]
                fallback_note = f"Aucune donnée de réseau disponible en {selected_year} ou antérieurement (première année : {min(avail_years)})."

    if selected_month is not None and not sub.empty:
        sub = sub[sub["Mois"] == int(selected_month)]
        if sub.empty and fallback_note is None:
            fallback_note = f"Aucune donnée de réseau disponible pour le mois {int(selected_month):02d} sur l'année {used_year or selected_year}."

    def _pos_mean(series: pd.Series) -> float | None:
        vals = pd.to_numeric(series, errors="coerce").dropna()
        vals = vals[vals > 0]
        return float(vals.mean()) if not vals.empty else None

    st_col = "Statut_Label" if "Statut_Label" in sub.columns else "Statut_Donnee"
    rows = []
    for (seg, zone), g in sub.groupby(["Segment", "Zone"]):
        # AUD-015 : pondération calendaire exacte (28/29/30/31 j) alignée sur Pages 04 et 08
        flux = compute_day_weighted_rate(g, "Usagers_ou_Vehicules_Jour_Estime", date_col="Date", positive_only=True)
        voy = _pos_mean(g["Voyageurs_Mois"])
        sat = _pos_mean(g["Taux_Saturation_Pct"])
        ttime = _pos_mean(g["Temps_Trajet_Moyen_Min"])
        if all(v is None for v in (flux, voy, sat, ttime)):
            continue
        dom_st, real_pct = _summarize_reliability(g[st_col])
        unit_flux = "véh./jour (TMJA)" if seg in {"Autoroute_A3_A31", "Trafic_Routier_Postes_Permanents"} else "voyageurs/jour"
        rows.append(
            {
                "Segment": seg,
                "Réseau": g["Mode"].iloc[0] if "Mode" in g.columns else seg,
                "Zone": zone,
                "Flux journalier moyen": flux,
                "Unité flux": unit_flux,
                "Voyageurs / mois moyen": voy,
                "Saturation moyenne (%)": sat,
                "Temps moyen (min)": ttime,
                "Observations": int(len(g)),
                "Statut dominant": dom_st,
                "Part réel / mixte (%)": real_pct,
                "Source": ", ".join(sorted(g["Source_Reference"].dropna().astype(str).unique().tolist())),
            }
        )

    out_df = pd.DataFrame(rows)
    if not out_df.empty:
        out_df = out_df.sort_values("Flux journalier moyen", ascending=False, na_position="last").reset_index(drop=True)
    return out_df, {"used_year": used_year, "fallback_note": fallback_note}


def compute_spatial_analytics(
    provinces_gdf: gpd.GeoDataFrame,
    layers: dict[str, gpd.GeoDataFrame],
    pop_joined_gdf: gpd.GeoDataFrame | None = None,
    selected_year: int | None = None,
    selected_month: int | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Calcule les indicateurs d'analyse spatiale en projection métrique UTM 29N (EPSG:32629) :
      - Nombre de stations par territoire (Tramway, Busway, Ferroviaire)
      - Densité de stations (stations / 100 km²)
      - Linéaire d'infrastructure cartographié par territoire et par mode (km)
      - Densité d'infrastructure (km / 100 km²)
      - Population par station (hab. / station — uniquement lorsque la population RGPH et ≥ 1 station existent)
    """
    if provinces_gdf is None or provinces_gdf.empty:
        return pd.DataFrame(), {}

    prov_m = provinces_gdf[["territory_id", "short_name", "territory_type", "geometry"]].to_crs(METRIC_CRS).copy()
    prov_m["area_km2"] = _compute_metric_area_km2(provinces_gdf).to_numpy(dtype=float)

    # Filtrer les couches par date d'ouverture vérifiée (année et mois si précisé)
    tram_st = filter_infrastructure_by_year(layers.get("tramway_stations"), selected_year, selected_month=selected_month)
    bus_st = filter_infrastructure_by_year(layers.get("busway_stations"), selected_year, selected_month=selected_month)
    rail_st = filter_infrastructure_by_year(layers.get("railway_stations"), selected_year, selected_month=selected_month)

    tram_rt = filter_infrastructure_by_year(layers.get("tramway_routes"), selected_year, selected_month=selected_month)
    bus_rt = filter_infrastructure_by_year(layers.get("busway_routes"), selected_year, selected_month=selected_month)
    rail_rt = filter_infrastructure_by_year(layers.get("railway_routes"), selected_year, selected_month=selected_month)
    hw_rt = filter_infrastructure_by_year(layers.get("highways"), selected_year, selected_month=selected_month)

    def _count_points_by_prov(pts_gdf: gpd.GeoDataFrame | None) -> dict[str, int]:
        if pts_gdf is None or pts_gdf.empty:
            return {}
        pm = pts_gdf.to_crs(METRIC_CRS)
        j = gpd.sjoin(pm[["geometry"]], prov_m[["territory_id", "geometry"]], how="inner", predicate="within")
        return j.groupby("territory_id").size().to_dict()

    def _length_km_by_prov(line_gdf: gpd.GeoDataFrame | None) -> dict[str, float]:
        if line_gdf is None or line_gdf.empty:
            return {}
        lm = line_gdf.to_crs(METRIC_CRS)
        union_line = unary_union(lm.geometry.tolist())
        out: dict[str, float] = {}
        for _, prow in prov_m.iterrows():
            inter = union_line.intersection(prow.geometry)
            if not inter.is_empty:
                out[prow["territory_id"]] = round(inter.length / 1_000.0, 2)
        return out

    c_tram = _count_points_by_prov(tram_st)
    c_bus = _count_points_by_prov(bus_st)
    c_rail = _count_points_by_prov(rail_st)

    l_tram = _length_km_by_prov(tram_rt)
    l_bus = _length_km_by_prov(bus_rt)
    l_rail = _length_km_by_prov(rail_rt)
    l_hw = _length_km_by_prov(hw_rt)

    pop_map: dict[str, float] = {}
    if pop_joined_gdf is not None and not pop_joined_gdf.empty and "value" in pop_joined_gdf.columns:
        pop_col = "raw_population" if "raw_population" in pop_joined_gdf.columns else "value"
        for _, r in pop_joined_gdf.iterrows():
            if pd.notna(r[pop_col]):
                pop_map[r["territory_id"]] = float(r[pop_col])

    rows = []
    for _, prow in prov_m.iterrows():
        tid = prow["territory_id"]
        area = float(prow["area_km2"])
        n_tram = int(c_tram.get(tid, 0))
        n_bus = int(c_bus.get(tid, 0))
        n_rail = int(c_rail.get(tid, 0))
        n_total_st = n_tram + n_bus + n_rail

        km_tram = float(l_tram.get(tid, 0.0))
        km_bus = float(l_bus.get(tid, 0.0))
        km_rail = float(l_rail.get(tid, 0.0))
        km_hw = float(l_hw.get(tid, 0.0))
        km_total = round(km_tram + km_bus + km_rail + km_hw, 2)

        st_density_100 = round((n_total_st / area) * 100.0, 2) if area > 0 else np.nan
        infra_density_100 = round((km_total / area) * 100.0, 2) if area > 0 else np.nan

        pop_val = pop_map.get(tid)
        pop_per_station = round(pop_val / n_total_st, 0) if (pop_val and n_total_st > 0) else np.nan

        rows.append(
            {
                "territory_id": tid,
                "Territoire": prow["short_name"],
                "Surface (km²)": round(area, 1),
                "Stations Tramway": n_tram,
                "Stations Busway": n_bus,
                "Gares ONCF": n_rail,
                "Total stations": n_total_st,
                "Densité stations (/100 km²)": st_density_100,
                "Tramway OSM (km)": km_tram,
                "Busway OSM (km)": km_bus,
                "Rail ONCF OSM (km)": km_rail,
                "Autoroutes OSM (km)": km_hw,
                "Total réseau structurant (km)": km_total,
                "Densité réseau (km/100 km²)": infra_density_100,
                "Population / station": pop_per_station,
            }
        )

    analytics_df = pd.DataFrame(rows).sort_values("Total stations", ascending=False).reset_index(drop=True)

    # Totaux régionaux globaux (sans double comptage par frontière grâce à unary_union)
    def _total_union_km(line_gdf: gpd.GeoDataFrame | None) -> float:
        if line_gdf is None or line_gdf.empty:
            return 0.0
        lm = line_gdf.to_crs(METRIC_CRS)
        return round(unary_union(lm.geometry.tolist()).length / 1_000.0, 1)

    summary = {
        "total_provinces": int(len(prov_m)),
        "total_tram_stations": int(len(tram_st)) if tram_st is not None else 0,
        "total_busway_stations": int(len(bus_st)) if bus_st is not None else 0,
        "total_rail_stations": int(len(rail_st)) if rail_st is not None else 0,
        "total_stations": (
            (int(len(tram_st)) if tram_st is not None else 0)
            + (int(len(bus_st)) if bus_st is not None else 0)
            + (int(len(rail_st)) if rail_st is not None else 0)
        ),
        "total_routes": (
            (int(len(tram_rt)) if tram_rt is not None else 0)
            + (int(len(bus_rt)) if bus_rt is not None else 0)
            + (int(len(rail_rt)) if rail_rt is not None else 0)
            + (int(len(hw_rt)) if hw_rt is not None else 0)
        ),
        "km_tramway": _total_union_km(tram_rt),
        "km_busway": _total_union_km(bus_rt),
        "km_railway": _total_union_km(rail_rt),
        "km_highways": _total_union_km(hw_rt),
    }
    summary["total_mapped_km"] = round(
        summary["km_tramway"] + summary["km_busway"] + summary["km_railway"] + summary["km_highways"],
        1,
    )
    return analytics_df, summary


def compute_accessibility_buffers(
    stations_gdfs: list[gpd.GeoDataFrame],
    radius_m: int = 500,
    provinces_gdf: gpd.GeoDataFrame | None = None,
) -> tuple[gpd.GeoDataFrame, dict[str, Any]]:
    """
    Calcule les zones tampons d'accessibilité (400 m, 500 m ou 800 m) en projection métrique UTM 29N
    (EPSG:32629), puis reprojette en WGS84 pour affichage Folium.

    Note méthodologique obligatoire : distance euclidienne à vol d'oiseau (non-réseau piéton).
    """
    valid = [g for g in stations_gdfs if g is not None and not g.empty]
    if not valid:
        return gpd.GeoDataFrame(geometry=[], crs=WGS84_CRS), {"covered_area_km2": 0.0, "station_count": 0}

    combined = pd.concat([g[["geometry"]] for g in valid], ignore_index=True)
    combined_gdf = gpd.GeoDataFrame(combined, crs=WGS84_CRS)
    proj = combined_gdf.to_crs(METRIC_CRS)

    buffered = proj.geometry.buffer(float(radius_m))
    merged = unary_union(buffered.tolist())
    covered_km2 = round(merged.area / 1_000_000.0, 2)

    casa_share_pct = None
    if provinces_gdf is not None and not provinces_gdf.empty:
        casa = provinces_gdf[provinces_gdf["territory_id"] == "casablanca"]
        if not casa.empty:
            casa_geom = casa.to_crs(METRIC_CRS).geometry.iloc[0]
            if casa_geom.area > 0:
                casa_share_pct = round(merged.intersection(casa_geom).area / casa_geom.area * 100.0, 1)

    buf_gdf = gpd.GeoDataFrame(
        [
            {
                "radius_m": int(radius_m),
                "label": f"Zone tampon {radius_m} m (vol d'oiseau)",
                "covered_area_km2": covered_km2,
                "geometry": merged,
            }
        ],
        crs=METRIC_CRS,
    ).to_crs(WGS84_CRS)
    buf_gdf["geometry"] = buf_gdf["geometry"].simplify(0.00015, preserve_topology=True)

    return buf_gdf, {
        "radius_m": int(radius_m),
        "station_count": int(len(combined_gdf)),
        "covered_area_km2": covered_km2,
        "casablanca_area_share_pct": casa_share_pct,
        "crs_used": METRIC_CRS,
        "disclaimer": (
            f"Approximation par distance euclidienne à vol d'oiseau ({radius_m} m, projection UTM 29N {METRIC_CRS}) — "
            "ne constitue pas une analyse d'isochrone sur réseau piéton réel."
        ),
    }
