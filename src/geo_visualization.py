"""
Moteur cartographique interactif Folium & graphiques complémentaires Plotly — Section 09.

Respecte strictement la charte visuelle Mobility Insights :
  - Tramway T1 : #0F766E | T2 : #2563EB | T3 : #D97706 | T4 : #7C3AED
  - Busway BW1 : #16A34A | BW2 : #0891B2
  - Ferroviaire : #334155 | Autoroutes : #DC2626 | Limites administratives : #64748B
"""

from __future__ import annotations

import html
import json
from typing import Any

import branca.colormap as cm
import folium
from folium.plugins import Fullscreen, MarkerCluster, Search
import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.express as px

# Palette géographique normalisée (couleurs de visualisation, non chartes opérateurs)
GEO_COLORS = {
    "T1": "#0F766E",
    "T2": "#2563EB",
    "T3": "#D97706",
    "T4": "#7C3AED",
    "BW1": "#16A34A",
    "BW2": "#0891B2",
    "railway": "#334155",
    "highway": "#DC2626",
    "major_road": "#94A3B8",
    "boundary": "#64748B",
    "municipality": "#94A3B8",
    "buffer": "#0F766E",
    "navy": "#132F3E",
    "ink": "#1E3A47",
    "muted": "#4B646D",
    "surface": "#FFFFFF",
    "border": "#D6E2DF",
}

BASEMAPS = {
    "Clair (Esri Light Gray)": {
        "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        "attr": "Tiles © Esri — Esri, HERE, Garmin, © OpenStreetMap contributors",
        "is_dark": False,
    },
    "Rue standard (OpenStreetMap)": {
        "tiles": "OpenStreetMap",
        "attr": "© OpenStreetMap contributors (ODbL)",
        "is_dark": False,
    },
    "Sombre (Esri Dark Gray)": {
        "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        "attr": "Tiles © Esri — Esri, HERE, Garmin, © OpenStreetMap contributors",
        "is_dark": True,
    },
    "Satellite (Esri World Imagery)": {
        "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "attr": "Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics",
        "is_dark": True,
    },
    "Fond vectoriel local (hors ligne)": {
        "tiles": None,
        "attr": "Couches vectorielles locales © OpenStreetMap contributors (ODbL)",
        "is_dark": False,
    },
}

VIZ_MODES = [
    "Carte des infrastructures",
    "Choroplèthe territoriale",
    "Carte de la demande de mobilité",
    "Carte de saturation",
    "Carte de sécurité routière",
    "Carte démographique",
    "Carte multimodale",
]

DEFAULT_CENTER = (33.32, -7.62)
DEFAULT_ZOOM = 9


def _fmt_num(val: Any, decimals: int = 1) -> str:
    if val is None or pd.isna(val):
        return "—"
    try:
        fval = float(val)
        return f"{fval:,.{decimals}f}".replace(",", " ")
    except (TypeError, ValueError):
        return str(val)


def _fmt_date(val: Any) -> str:
    if val is None or pd.isna(val):
        return "—"
    return str(val)[:10]


def _saturation_color(pct: float | None) -> str:
    if pct is None or pd.isna(pct):
        return "#64748B"
    if pct < 60:
        return "#16A34A"
    if pct < 75:
        return "#D97706"
    if pct < 85:
        return "#EA580C"
    return "#DC2626"


def _popup_box(title: str, subtitle: str, rows: list[tuple[str, str]], footer: str | None = None) -> str:
    rows_html = "".join(
        f"""
        <tr>
          <td style="padding:3px 8px 3px 0;color:#4B646D;font-weight:600;white-space:nowrap;">{html.escape(k)}</td>
          <td style="padding:3px 0;color:#132F3E;font-weight:700;text-align:right;">{html.escape(str(v))}</td>
        </tr>
        """
        for k, v in rows
    )
    footer_html = (
        f'<div style="margin-top:7px;padding-top:6px;border-top:1px solid #E2EAE8;'
        f'font-size:11px;color:#4B646D;line-height:1.35;">{html.escape(footer)}</div>'
        if footer
        else ""
    )
    return f"""
    <div style="font-family:'DM Sans',Arial,sans-serif;min-width:225px;max-width:300px;color:#1E3A47;">
      <div style="font-size:13.5px;font-weight:800;color:#132F3E;margin-bottom:2px;">{html.escape(title)}</div>
      <div style="font-size:11.5px;color:#0F766E;font-weight:600;margin-bottom:7px;">{html.escape(subtitle)}</div>
      <table style="width:100%;border-collapse:collapse;font-size:12px;">{rows_html}</table>
      {footer_html}
    </div>
    """


def _gdf_to_geojson_dict(gdf: gpd.GeoDataFrame, cols: list[str] | None = None) -> dict[str, Any]:
    sub = gdf.copy()
    if cols:
        keep = [c for c in cols if c in sub.columns]
        if "geometry" not in keep:
            keep.append("geometry")
        sub = sub[keep]
    # Assurer la sérialisation JSON propre (pas de NaN/Timestamp)
    for col in sub.columns:
        if col == "geometry":
            continue
        if pd.api.types.is_datetime64_any_dtype(sub[col]):
            sub[col] = sub[col].astype(str)
        else:
            sub[col] = sub[col].apply(lambda x: None if pd.isna(x) else x)
    return json.loads(sub.to_json())


def build_legend_html(
    viz_mode: str,
    active_layers: dict[str, bool],
    layers: dict[str, gpd.GeoDataFrame] | None = None,
    is_dark: bool = False,
) -> str:
    bg = "rgba(19, 47, 62, 0.94)" if is_dark else "rgba(255, 255, 255, 0.96)"
    fg = "#F1F7F6" if is_dark else "#132F3E"
    muted = "#C2D8D5" if is_dark else "#4B646D"
    border = "rgba(255,255,255,0.2)" if is_dark else "#D6E2DF"

    items: list[str] = []

    def _line_item(color: str, label: str, dashed: bool = False) -> str:
        style = f"border-top:3px {'dashed' if dashed else 'solid'} {color};"
        return (
            f'<div style="display:flex;align-items:center;gap:7px;margin:2px 0;">'
            f'<span style="display:inline-block;width:16px;height:0;flex-shrink:0;{style}"></span>'
            f'<span style="font-size:11px;color:{fg};line-height:1.3;">{html.escape(label)}</span></div>'
        )

    def _dot_item(color: str, label: str) -> str:
        return (
            f'<div style="display:flex;align-items:center;gap:7px;margin:2px 0;">'
            f'<span style="display:inline-block;width:9px;height:9px;border-radius:50%;flex-shrink:0;'
            f'background:{color};border:1.5px solid #FFFFFF;box-shadow:0 0 0 1px {color};"></span>'
            f'<span style="font-size:11px;color:{fg};line-height:1.3;">{html.escape(label)}</span></div>'
        )

    # N'afficher dans la légende que les lignes effectivement actives pour l'année filtrée
    tram_codes = []
    if active_layers.get("tramway_routes") and layers is not None:
        tr = layers.get("tramway_routes")
        if tr is not None and not tr.empty and "line_code" in tr.columns:
            tram_codes = sorted(tr["line_code"].dropna().astype(str).unique().tolist())
    for tc in tram_codes:
        items.append(_line_item(GEO_COLORS.get(tc, GEO_COLORS["T1"]), f"Tramway {tc}"))

    bw_codes = []
    if active_layers.get("busway_routes") and layers is not None:
        bw = layers.get("busway_routes")
        if bw is not None and not bw.empty and "line_code" in bw.columns:
            bw_codes = sorted(bw["line_code"].dropna().astype(str).unique().tolist())
    for bc in bw_codes:
        items.append(_line_item(GEO_COLORS.get(bc, GEO_COLORS["BW1"]), f"Busway {bc}"))

    if active_layers.get("railway_routes") and (layers is None or (layers.get("railway_routes") is not None and not layers["railway_routes"].empty)):
        items.append(_line_item(GEO_COLORS["railway"], "Ferroviaire ONCF", dashed=True))
    if active_layers.get("highways") and (layers is None or (layers.get("highways") is not None and not layers["highways"].empty)):
        items.append(_line_item(GEO_COLORS["highway"], "Autoroutes ADM"))
    if active_layers.get("major_roads") and (layers is None or (layers.get("major_roads") is not None and not layers["major_roads"].empty)):
        items.append(_line_item(GEO_COLORS["major_road"], "Routes nat. / rég."))
    if active_layers.get("provinces") or active_layers.get("region"):
        items.append(_line_item(GEO_COLORS["boundary"], "Limites admin.", dashed=True))
    if active_layers.get("railway_stations") and (layers is None or (layers.get("railway_stations") is not None and not layers["railway_stations"].empty)):
        items.append(_dot_item(GEO_COLORS["railway"], "Gares ONCF"))
    if active_layers.get("buffers"):
        items.append(_dot_item(GEO_COLORS["buffer"], "Tampon vol d'oiseau"))

    if viz_mode == "Carte de saturation":
        items.append(f'<div style="margin-top:5px;font-size:10.5px;font-weight:700;color:{muted};">Échelle saturation</div>')
        items.append(_dot_item("#16A34A", "< 60 % (Fluide)"))
        items.append(_dot_item("#D97706", "60–75 % (Modérée)"))
        items.append(_dot_item("#EA580C", "75–85 % (Élevée)"))
        items.append(_dot_item("#DC2626", "≥ 85 % (Critique)"))

    if not items:
        return ""

    return f"""
    <style>
      .mi-gis-legend {{
        position: fixed;
        bottom: 56px;
        left: 12px;
        z-index: 999;
        background: {bg};
        border: 1px solid {border};
        border-radius: 10px;
        padding: 7px 11px;
        box-shadow: 0 4px 14px rgba(19, 47, 62, 0.16);
        font-family: 'DM Sans', Arial, sans-serif;
        max-width: 210px;
        max-height: 230px;
        overflow-y: auto;
      }}
      .mi-gis-legend summary {{
        cursor: pointer;
        list-style: none;
        font-size: 10.5px;
        font-weight: 800;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        color: {muted};
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 6px;
      }}
      .mi-gis-legend summary::-webkit-details-marker {{ display: none; }}
      .mi-gis-legend-body {{ margin-top: 5px; }}
      .legend.leaflet-control {{
        background: rgba(255, 255, 255, 0.94) !important;
        padding: 5px 9px !important;
        border-radius: 8px !important;
        border: 1px solid #D6E2DF !important;
        box-shadow: 0 2px 8px rgba(19, 47, 62, 0.12) !important;
        margin-right: 52px !important;
      }}
      @media (max-width: 520px) {{
        .mi-gis-legend {{
          bottom: 58px;
          left: 8px;
          max-width: 165px;
          max-height: 150px;
          padding: 5px 8px;
        }}
        .legend.leaflet-control {{
          margin-right: 8px !important;
          transform: scale(0.86);
          transform-origin: top right;
        }}
      }}
    </style>
    <details class="mi-gis-legend" open>
      <summary><span>Légende</span><span>▾</span></summary>
      <div class="mi-gis-legend-body">{''.join(items)}</div>
    </details>
    """


def build_gis_map(
    layers: dict[str, gpd.GeoDataFrame],
    viz_mode: str,
    active_layers: dict[str, bool],
    basemap_name: str = "Clair (Esri Light Gray)",
    provinces_indicator_gdf: gpd.GeoDataFrame | None = None,
    indicator_meta: dict[str, Any] | None = None,
    corridor_metrics_df: pd.DataFrame | None = None,
    buffer_gdf: gpd.GeoDataFrame | None = None,
    selected_province_id: str | None = None,
    selected_municipality_id: str | None = None,
    use_clustering: bool = True,
    center: tuple[float, float] = DEFAULT_CENTER,
    zoom: int = DEFAULT_ZOOM,
    auto_fit_bounds: bool = False,
) -> folium.Map:
    """Construit la carte interactive Folium complète avec toutes les couches vérifiées."""
    bm = BASEMAPS.get(basemap_name, BASEMAPS["Clair (Esri Light Gray)"])
    map_kwargs: dict[str, Any] = {
        "location": list(center),
        "zoom_start": zoom,
        "tiles": bm["tiles"],
        "control_scale": True,
        "prefer_canvas": True,
    }
    if bm["tiles"] is not None:
        map_kwargs["attr"] = bm["attr"]
    m = folium.Map(**map_kwargs)

    # Gestion gracieuse hors ligne : capture les échecs de tuiles distantes sans exception JS non gérée
    # et affiche un bandeau discret indiquant que les couches GeoJSON locales restent actives.
    offline_guard_html = """
    <style>
      .leaflet-container { background: #EEF4F3 !important; }
      #mi-offline-tile-banner {
        display: none;
        position: fixed;
        top: 10px;
        left: 50%;
        transform: translateX(-50%);
        z-index: 1200;
        background: rgba(19, 47, 62, 0.92);
        color: #F4F7F6;
        padding: 5px 12px;
        border-radius: 999px;
        font-family: 'DM Sans', Arial, sans-serif;
        font-size: 11px;
        font-weight: 600;
        box-shadow: 0 2px 8px rgba(0,0,0,0.18);
        pointer-events: none;
      }
    </style>
    <div id="mi-offline-tile-banner">Mode hors ligne : fond de carte externe indisponible (couches vectorielles locales actives)</div>
    <script>
      (function() {
        var shown = false;
        function showOfflineNotice() {
          if (shown) return;
          shown = true;
          var el = document.getElementById('mi-offline-tile-banner');
          if (el) el.style.display = 'block';
        }
        window.addEventListener('error', function(ev) {
          if (ev && ev.target && (ev.target.tagName === 'IMG' || ev.target.tagName === 'LINK' || ev.target.tagName === 'SCRIPT')) {
            showOfflineNotice();
            if (typeof ev.preventDefault === 'function') ev.preventDefault();
          }
        }, true);
        window.addEventListener('load', function() {
          if (typeof L === 'undefined') { showOfflineNotice(); return; }
          try {
            Object.keys(window).forEach(function(k) {
              var obj = window[k];
              if (obj && typeof obj.on === 'function' && typeof obj.eachLayer === 'function') {
                obj.eachLayer(function(layer) {
                  if (layer && typeof layer.on === 'function') {
                    layer.on('tileerror', function() { showOfflineNotice(); });
                  }
                });
              }
            });
          } catch (e) {}
        });
      })();
    </script>
    """
    m.get_root().html.add_child(folium.Element(offline_guard_html))

    Fullscreen(
        position="topright",
        title="Plein écran",
        title_cancel="Quitter le plein écran",
        force_separate_button=True,
    ).add_to(m)

    # ------------------------------------------------------------------
    # 1. LIMITE RÉGIONALE
    # ------------------------------------------------------------------
    region_gdf = layers.get("region")
    if active_layers.get("region") and region_gdf is not None and not region_gdf.empty:
        fg_reg = folium.FeatureGroup(name="Limite régionale Casablanca–Settat", show=True)
        folium.GeoJson(
            _gdf_to_geojson_dict(region_gdf, ["name_fr", "iso_code", "area_km2"]),
            style_function=lambda _: {
                "fillColor": "transparent",
                "color": GEO_COLORS["navy"],
                "weight": 2.6,
                "dashArray": "6 4",
                "fillOpacity": 0.0,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["name_fr", "iso_code", "area_km2"],
                aliases=["Région :", "Code ISO :", "Surface (km²) :"],
                sticky=False,
            ),
        ).add_to(fg_reg)
        fg_reg.add_to(m)

    # ------------------------------------------------------------------
    # 2. PROVINCES / PRÉFECTURES (Choroplèthe OU Contours administratifs)
    # ------------------------------------------------------------------
    provinces_gdf = provinces_indicator_gdf if (provinces_indicator_gdf is not None and not provinces_indicator_gdf.empty) else layers.get("provinces")
    is_choropleth_mode = viz_mode in {"Choroplèthe territoriale", "Carte de sécurité routière", "Carte démographique"}
    provinces_search_layer = None

    if provinces_gdf is not None and not provinces_gdf.empty and (active_layers.get("provinces") or is_choropleth_mode):
        fg_prov = folium.FeatureGroup(name="Préfectures & Provinces (9)", show=True)
        has_values = is_choropleth_mode and ("value" in provinces_gdf.columns) and provinces_gdf["value"].notna().any()

        colormap = None
        if has_values:
            vmin = float(provinces_gdf["value"].dropna().min())
            vmax = float(provinces_gdf["value"].dropna().max())
            if vmax <= vmin:
                vmax = vmin + 1.0
            if viz_mode == "Carte de sécurité routière":
                palette = ["#FEF3C7", "#F59E0B", "#EA580C", "#B91C1C"]
            elif viz_mode == "Carte démographique":
                palette = ["#E6F4F1", "#5BB5A6", "#0F766E", "#132F3E"]
            else:
                palette = ["#E6F4F1", "#64B6AC", "#0F766E", "#132F3E"]
            colormap = cm.LinearColormap(
                colors=palette,
                vmin=vmin,
                vmax=vmax,
                max_labels=3,
            )
            colormap.width = 275
            unit = (indicator_meta or {}).get("unit", "")
            lbl = (indicator_meta or {}).get("indicator_label", "Indicateur")
            colormap.caption = f"{lbl} ({unit})" if unit else lbl
            colormap.add_to(m)

        # Préparer colonnes formatées pour infobulles propres
        p_disp = provinces_gdf.copy()
        unit = (indicator_meta or {}).get("unit", "")
        p_disp["value_fmt"] = p_disp["value"].apply(lambda v: f"{_fmt_num(v, 1)} {unit}".strip()) if "value" in p_disp.columns else "—"
        p_disp["area_fmt"] = p_disp["area_km2"].apply(lambda v: f"{_fmt_num(v, 1)} km²") if "area_km2" in p_disp.columns else "—"

        def _prov_style(feature):
            props = feature["properties"]
            tid = props.get("territory_id")
            is_sel = selected_province_id is not None and tid == selected_province_id
            val = props.get("value")
            if colormap is not None and val is not None:
                fill_c = colormap(float(val))
                fill_op = 0.72 if is_sel else 0.56
            else:
                fill_c = "#0F766E" if is_sel else "#64748B"
                fill_op = 0.16 if is_sel else 0.05
            return {
                "fillColor": fill_c,
                "color": "#132F3E" if is_sel else GEO_COLORS["boundary"],
                "weight": 2.8 if is_sel else 1.4,
                "fillOpacity": fill_op,
            }

        tooltip_fields = ["short_name", "territory_type", "area_fmt"]
        tooltip_aliases = ["Territoire :", "Statut administratif :", "Surface :"]
        if has_values:
            tooltip_fields.extend(["value_fmt", "period_used", "dominant_status"])
            tooltip_aliases.extend([
                f"{(indicator_meta or {}).get('indicator_label', 'Valeur')} :",
                "Période :",
                "Fiabilité :",
            ])

        gj_prov = folium.GeoJson(
            _gdf_to_geojson_dict(
                p_disp,
                [
                    "territory_id",
                    "short_name",
                    "name_fr",
                    "territory_type",
                    "area_km2",
                    "area_fmt",
                    "value",
                    "value_fmt",
                    "period_used",
                    "dominant_status",
                    "obs_count",
                    "source_ref",
                ],
            ),
            style_function=_prov_style,
            highlight_function=lambda _: {"weight": 3.0, "color": "#0F766E", "fillOpacity": 0.68 if has_values else 0.18},
            tooltip=folium.GeoJsonTooltip(
                fields=tooltip_fields,
                aliases=tooltip_aliases,
                sticky=True,
                style="font-family:'DM Sans',Arial,sans-serif;font-size:12px;border-radius:8px;padding:6px 9px;",
            ),
        )
        # Popups détaillés au clic sur chaque province
        for _, prow in p_disp.iterrows():
            pop_rows = [
                ("Type", prow.get("territory_type", "Territoire")),
                ("Surface (UTM 29N)", prow.get("area_fmt", "—")),
            ]
            if has_values:
                pop_rows.extend(
                    [
                        ((indicator_meta or {}).get("indicator_label", "Indicateur"), prow.get("value_fmt", "—")),
                        ("Période", prow.get("period_used", "—")),
                        ("Observations", str(prow.get("obs_count", 0))),
                        ("Fiabilité", prow.get("dominant_status", "—")),
                    ]
                )
            centroid = prow.geometry.representative_point()
            if viz_mode == "Carte de sécurité routière" and pd.notna(prow.get("value")):
                # Symbole proportionnel complémentaire au centroïde (jamais de heatmap non géolocalisée)
                vmax_s = float(p_disp["value"].dropna().max()) or 1.0
                rad = 7 + 16 * np.sqrt(float(prow["value"]) / vmax_s)
                folium.CircleMarker(
                    location=[centroid.y, centroid.x],
                    radius=float(rad),
                    color="#991B1B",
                    weight=1.5,
                    fill=True,
                    fill_color="#DC2626",
                    fill_opacity=0.65,
                    popup=folium.Popup(
                        _popup_box(
                            prow["short_name"],
                            "Sécurité routière (statistique provinciale)",
                            pop_rows,
                            footer=f"Source : {prow.get('source_ref', 'NARSA / MTL / HCP')}",
                        ),
                        max_width=320,
                    ),
                    tooltip=f"{prow['short_name']} : {prow['value_fmt']}",
                ).add_to(fg_prov)

        gj_prov.add_to(fg_prov)
        fg_prov.add_to(m)
        provinces_search_layer = gj_prov

    # ------------------------------------------------------------------
    # 3. COMMUNES / MUNICIPALITÉS (couche optionnelle)
    # ------------------------------------------------------------------
    muni_gdf = layers.get("municipalities")
    if active_layers.get("municipalities") and muni_gdf is not None and not muni_gdf.empty:
        fg_muni = folium.FeatureGroup(name="Communes / Municipalités", show=True)
        m_view = muni_gdf
        if selected_province_id and "province_id" in m_view.columns:
            sub_m = m_view[m_view["province_id"] == selected_province_id]
            if not sub_m.empty:
                m_view = sub_m

        def _muni_style(feature):
            mid = feature["properties"].get("municipality_id")
            is_sel = selected_municipality_id is not None and mid == selected_municipality_id
            return {
                "fillColor": "#0F766E" if is_sel else "transparent",
                "color": "#0F766E" if is_sel else GEO_COLORS["municipality"],
                "weight": 2.2 if is_sel else 0.9,
                "dashArray": "" if is_sel else "3 3",
                "fillOpacity": 0.22 if is_sel else 0.0,
            }

        folium.GeoJson(
            _gdf_to_geojson_dict(m_view, ["municipality_id", "name_fr", "province_name", "area_km2"]),
            style_function=_muni_style,
            tooltip=folium.GeoJsonTooltip(
                fields=["name_fr", "province_name", "area_km2"],
                aliases=["Commune :", "Province / Préfecture :", "Surface (km²) :"],
                sticky=False,
            ),
        ).add_to(fg_muni)
        fg_muni.add_to(m)

    # ------------------------------------------------------------------
    # 4. BUFFERS D'ACCESSIBILITÉ (400 m / 500 m / 800 m — vol d'oiseau)
    # ------------------------------------------------------------------
    if active_layers.get("buffers") and buffer_gdf is not None and not buffer_gdf.empty:
        fg_buf = folium.FeatureGroup(name="Zones tampons d'accessibilité (vol d'oiseau)", show=True)
        folium.GeoJson(
            _gdf_to_geojson_dict(buffer_gdf, ["label", "covered_area_km2"]),
            style_function=lambda _: {
                "fillColor": GEO_COLORS["buffer"],
                "color": "#0F766E",
                "weight": 1.4,
                "fillOpacity": 0.20,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["label", "covered_area_km2"],
                aliases=["Zone tampon :", "Surface couverte (km²) :"],
            ),
        ).add_to(fg_buf)
        fg_buf.add_to(m)

    # ------------------------------------------------------------------
    # 5. ROUTES NATIONALES & RÉGIONALES
    # ------------------------------------------------------------------
    major_roads = layers.get("major_roads")
    if active_layers.get("major_roads") and major_roads is not None and not major_roads.empty:
        fg_rd = folium.FeatureGroup(name="Routes nationales & régionales", show=True)
        folium.GeoJson(
            _gdf_to_geojson_dict(major_roads, ["name", "road_category", "length_km"]),
            style_function=lambda f: {
                "color": "#64748B" if f["properties"].get("road_category") == "Route Nationale" else "#94A3B8",
                "weight": 2.0 if f["properties"].get("road_category") == "Route Nationale" else 1.4,
                "opacity": 0.72,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["name", "road_category", "length_km"],
                aliases=["Axe :", "Catégorie :", "Linéaire OSM (km) :"],
            ),
        ).add_to(fg_rd)
        fg_rd.add_to(m)

    # Préparer dictionnaire de saturation par segment pour le mode "Carte de saturation"
    sat_by_seg: dict[str, float] = {}
    if corridor_metrics_df is not None and not corridor_metrics_df.empty:
        for _, r in corridor_metrics_df.iterrows():
            if pd.notna(r.get("Saturation moyenne (%)")):
                sat_by_seg[str(r["Segment"])] = float(r["Saturation moyenne (%)"])

    # ------------------------------------------------------------------
    # 6. AUTOROUTES (A3, A31, A1, A5) & ÉCHANGEURS / PÉAGES
    # ------------------------------------------------------------------
    highways = layers.get("highways")
    if active_layers.get("highways") and highways is not None and not highways.empty:
        fg_hw = folium.FeatureGroup(name="Autoroutes ADM (A3, A31, A1, A5)", show=True)
        for _, row in highways.iterrows():
            code = str(row.get("line_code", "Autoroute"))
            seg = str(row.get("segment", "Autoroute_A3_A31"))
            color = (
                _saturation_color(sat_by_seg.get("Autoroute_A3_A31"))
                if (viz_mode == "Carte de saturation" and code in {"A3", "A31"})
                else GEO_COLORS["highway"]
            )
            weight = 4.2 if code in {"A3", "A31"} else 2.8
            opening_raw = _fmt_date(row.get("opening_date"))
            is_verified_hw = code in {"A3", "A31"}
            opening_label = "Ouverture vérifiée" if is_verified_hw else "Ouverture (repère OSM)"
            opening_val = opening_raw if is_verified_hw else f"{opening_raw} (non historisé)"
            pop_rows = [
                ("Axe", str(row.get("name", code))),
                ("Opérateur", str(row.get("operator", "Autoroutes du Maroc (ADM)"))),
                (opening_label, opening_val),
                ("Linéaire OSM (MA-06)", f"{_fmt_num(row.get('length_km'), 1)} km"),
            ]
            if code in {"A3", "A31"} and "Autoroute_A3_A31" in sat_by_seg:
                pop_rows.append(("Saturation corridor A3–A31", f"{sat_by_seg['Autoroute_A3_A31']:.1f} %"))
            gj = folium.GeoJson(
                _gdf_to_geojson_dict(gpd.GeoDataFrame([row], crs="EPSG:4326"), ["name", "line_code", "length_km"]),
                style_function=lambda _, c=color, w=weight: {"color": c, "weight": w, "opacity": 0.90},
                tooltip=f"{row.get('name', code)} ({_fmt_num(row.get('length_km'), 1)} km OSM)",
            )
            folium.Popup(
                _popup_box(str(row.get("name", code)), "Infrastructure autoroutière", pop_rows, footer="Source géométrie : OpenStreetMap (ODbL)"),
                max_width=310,
            ).add_to(gj)
            gj.add_to(fg_hw)
        fg_hw.add_to(m)

    hw_nodes = layers.get("highway_nodes")
    if active_layers.get("highway_nodes") and hw_nodes is not None and not hw_nodes.empty:
        fg_hwn = folium.FeatureGroup(name="Échangeurs & péages autoroutiers", show=False)
        target_container = MarkerCluster(name="Échangeurs & péages").add_to(fg_hwn) if use_clustering else fg_hwn
        for _, row in hw_nodes.iterrows():
            pt = row.geometry
            is_toll = "péage" in str(row.get("node_type", "")).lower()
            folium.CircleMarker(
                location=[pt.y, pt.x],
                radius=5.5 if is_toll else 4.5,
                color="#991B1B",
                weight=1.5,
                fill=True,
                fill_color="#F59E0B" if is_toll else "#DC2626",
                fill_opacity=0.9,
                tooltip=f"{row.get('node_type', 'Nœud')} : {row.get('node_name', '—')}",
                popup=folium.Popup(
                    _popup_box(
                        str(row.get("node_name", "Nœud autoroutier")),
                        str(row.get("node_type", "Infrastructure routière")),
                        [("Province", str(row.get("province_name") or "Casablanca–Settat")), ("OSM ID", str(row.get("osm_id", "—")))],
                        footer="Source : OpenStreetMap (ODbL)",
                    ),
                    max_width=280,
                ),
            ).add_to(target_container)
        fg_hwn.add_to(m)

    # ------------------------------------------------------------------
    # 7. RÉSEAU FERROVIAIRE ONCF & GARES
    # ------------------------------------------------------------------
    rail_routes = layers.get("railway_routes")
    if active_layers.get("railway_routes") and rail_routes is not None and not rail_routes.empty:
        fg_rail = folium.FeatureGroup(name="Réseau ferroviaire ONCF", show=True)
        rail_color = (
            _saturation_color(sat_by_seg.get("TNR_Casa_Settat"))
            if viz_mode == "Carte de saturation"
            else GEO_COLORS["railway"]
        )
        folium.GeoJson(
            _gdf_to_geojson_dict(rail_routes, ["name", "operator", "length_km"]),
            style_function=lambda _, c=rail_color: {
                "color": c,
                "weight": 3.4,
                "dashArray": "8 4",
                "opacity": 0.92,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["name", "length_km"],
                aliases=["Ligne ferroviaire (état OSM actuel) :", "Longueur OSM (km) :"],
            ),
        ).add_to(fg_rail)
        fg_rail.add_to(m)

    rail_stations = layers.get("railway_stations")
    if active_layers.get("railway_stations") and rail_stations is not None and not rail_stations.empty:
        fg_rst = folium.FeatureGroup(name="Gares ferroviaires ONCF", show=True)
        for _, row in rail_stations.iterrows():
            pt = row.geometry
            folium.CircleMarker(
                location=[pt.y, pt.x],
                radius=6.5,
                color="#FFFFFF",
                weight=2.0,
                fill=True,
                fill_color=GEO_COLORS["railway"],
                fill_opacity=0.95,
                tooltip=f"Gare ONCF : {row.get('station_name', '—')}",
                popup=folium.Popup(
                    _popup_box(
                        str(row.get("station_name", "Gare ONCF")),
                        str(row.get("station_type", "Gare ferroviaire ONCF")),
                        [
                            ("Opérateur", str(row.get("operator", "ONCF"))),
                            ("Territoire", str(row.get("province_name") or "Casablanca–Settat")),
                            ("Coordonnées", f"{pt.y:.4f}, {pt.x:.4f}"),
                        ],
                        footer="Source localisation : OpenStreetMap (ODbL) — aucune statistique régionale affectée à la gare.",
                    ),
                    max_width=300,
                ),
            ).add_to(fg_rst)
        fg_rst.add_to(m)

    # ------------------------------------------------------------------
    # 8. TRAMWAY (T1, T2, T3, T4) & BUSWAY (BW1, BW2)
    # ------------------------------------------------------------------
    tram_routes = layers.get("tramway_routes")
    if active_layers.get("tramway_routes") and tram_routes is not None and not tram_routes.empty:
        fg_tr = folium.FeatureGroup(name="Tramway de Casablanca (T1–T4)", show=True)
        for _, row in tram_routes.iterrows():
            code = str(row.get("line_code", "T1"))
            color = (
                _saturation_color(sat_by_seg.get("Tramway_Casa"))
                if viz_mode == "Carte de saturation"
                else GEO_COLORS.get(code, GEO_COLORS["T1"])
            )
            pop_rows = [
                ("Ligne", str(row.get("name", code))),
                ("Opérateur", str(row.get("operator", "Casa Transports / RATP Dev Casablanca"))),
                ("Mise en service vérifiée", _fmt_date(row.get("opening_date"))),
                ("Linéaire tracé OSM", f"{_fmt_num(row.get('length_km'), 1)} km"),
            ]
            if "Tramway_Casa" in sat_by_seg:
                pop_rows.append(("Saturation réseau Tramway", f"{sat_by_seg['Tramway_Casa']:.1f} %"))
            gj = folium.GeoJson(
                _gdf_to_geojson_dict(gpd.GeoDataFrame([row], crs="EPSG:4326"), ["name", "line_code", "opening_date", "length_km"]),
                style_function=lambda _, c=color: {"color": c, "weight": 4.5, "opacity": 0.95},
                tooltip=f"{row.get('name', code)} — Ouverture : {_fmt_date(row.get('opening_date'))}",
            )
            folium.Popup(
                _popup_box(str(row.get("name", code)), "Réseau Tramway de Casablanca", pop_rows, footer="Géométrie actuelle OSM (ODbL) · Filtrée par date d'ouverture officielle."),
                max_width=310,
            ).add_to(gj)
            gj.add_to(fg_tr)
        fg_tr.add_to(m)

    busway_routes = layers.get("busway_routes")
    if active_layers.get("busway_routes") and busway_routes is not None and not busway_routes.empty:
        fg_bw = folium.FeatureGroup(name="Busway de Casablanca (BW1–BW2)", show=True)
        for _, row in busway_routes.iterrows():
            code = str(row.get("line_code", "BW1"))
            color = (
                _saturation_color(sat_by_seg.get("Busway_Casa"))
                if viz_mode == "Carte de saturation"
                else GEO_COLORS.get(code, GEO_COLORS["BW1"])
            )
            pop_rows = [
                ("Ligne", str(row.get("name", code))),
                ("Opérateur", str(row.get("operator", "Casa Transports / RATP Dev Casablanca"))),
                ("Mise en service vérifiée", _fmt_date(row.get("opening_date"))),
                ("Linéaire tracé OSM", f"{_fmt_num(row.get('length_km'), 1)} km"),
            ]
            if "Busway_Casa" in sat_by_seg:
                pop_rows.append(("Saturation réseau Busway", f"{sat_by_seg['Busway_Casa']:.1f} %"))
            gj = folium.GeoJson(
                _gdf_to_geojson_dict(gpd.GeoDataFrame([row], crs="EPSG:4326"), ["name", "line_code", "opening_date", "length_km"]),
                style_function=lambda _, c=color: {"color": c, "weight": 4.2, "opacity": 0.95},
                tooltip=f"{row.get('name', code)} — Ouverture : {_fmt_date(row.get('opening_date'))}",
            )
            folium.Popup(
                _popup_box(str(row.get("name", code)), "Réseau Busway (BHNS)", pop_rows, footer="Géométrie actuelle OSM (ODbL) · Filtrée par date d'ouverture officielle."),
                max_width=310,
            ).add_to(gj)
            gj.add_to(fg_bw)
        fg_bw.add_to(m)

    # Stations Tramway
    tram_st = layers.get("tramway_stations")
    if active_layers.get("tramway_stations") and tram_st is not None and not tram_st.empty:
        fg_tst = folium.FeatureGroup(name="Stations Tramway", show=True)
        container = MarkerCluster(name="Stations Tramway").add_to(fg_tst) if use_clustering else fg_tst
        for _, row in tram_st.iterrows():
            pt = row.geometry
            lines_txt = str(row.get("lines", "T1–T4"))
            first_code = lines_txt.split(",")[0].strip()
            scolor = GEO_COLORS.get(first_code, GEO_COLORS["T1"])
            folium.CircleMarker(
                location=[pt.y, pt.x],
                radius=5.0,
                color="#FFFFFF",
                weight=1.5,
                fill=True,
                fill_color=scolor,
                fill_opacity=0.95,
                tooltip=f"Station Tramway : {row.get('station_name', '—')} ({lines_txt})",
                popup=folium.Popup(
                    _popup_box(
                        str(row.get("station_name", "Station Tramway")),
                        f"Tramway de Casablanca · {lines_txt}",
                        [
                            ("Ligne(s)", lines_txt),
                            ("Territoire", str(row.get("province_name") or "Casablanca")),
                            ("Coordonnées", f"{pt.y:.5f}, {pt.x:.5f}"),
                        ],
                        footer="Source localisation : OpenStreetMap (ODbL).",
                    ),
                    max_width=290,
                ),
            ).add_to(container)
        fg_tst.add_to(m)

    # Stations Busway
    bus_st = layers.get("busway_stations")
    if active_layers.get("busway_stations") and bus_st is not None and not bus_st.empty:
        fg_bst = folium.FeatureGroup(name="Stations Busway", show=True)
        container = MarkerCluster(name="Stations Busway").add_to(fg_bst) if use_clustering else fg_bst
        for _, row in bus_st.iterrows():
            pt = row.geometry
            lines_txt = str(row.get("lines", "BW1–BW2"))
            first_code = lines_txt.split(",")[0].strip()
            scolor = GEO_COLORS.get(first_code, GEO_COLORS["BW1"])
            folium.CircleMarker(
                location=[pt.y, pt.x],
                radius=5.0,
                color="#FFFFFF",
                weight=1.5,
                fill=True,
                fill_color=scolor,
                fill_opacity=0.95,
                tooltip=f"Station Busway : {row.get('station_name', '—')} ({lines_txt})",
                popup=folium.Popup(
                    _popup_box(
                        str(row.get("station_name", "Station Busway")),
                        f"Casabusway · {lines_txt}",
                        [
                            ("Ligne(s)", lines_txt),
                            ("Territoire", str(row.get("province_name") or "Casablanca")),
                            ("Coordonnées", f"{pt.y:.5f}, {pt.x:.5f}"),
                        ],
                        footer="Source localisation : OpenStreetMap (ODbL).",
                    ),
                    max_width=290,
                ),
            ).add_to(container)
        fg_bst.add_to(m)

    # ------------------------------------------------------------------
    # 9. MODE DEMANDE DE MOBILITÉ (Symboles proportionnels au niveau exact)
    # ------------------------------------------------------------------
    if viz_mode == "Carte de la demande de mobilité" and corridor_metrics_df is not None and not corridor_metrics_df.empty:
        fg_dem = folium.FeatureGroup(name="Demande de mobilité (symboles proportionnels)", show=True)
        # Ancres vérifiées calculées depuis les centroïdes des polygones OSM chargés (jamais inventées)
        anchor_coords: dict[str, tuple[float, float]] = {}
        if provinces_gdf is not None and not provinces_gdf.empty:
            for _, pr in provinces_gdf.iterrows():
                pt = pr.geometry.representative_point()
                anchor_coords[pr["territory_id"]] = (pt.y, pt.x)

        seg_anchor_map = {
            "Tramway_Casa": ("casablanca", (0.012, -0.015), GEO_COLORS["T1"]),
            "Busway_Casa": ("casablanca", (-0.018, -0.025), GEO_COLORS["BW1"]),
            "Bus_Casa": ("casablanca", (0.008, 0.020), "#236B8E"),
            "TNR_Casa_Settat": ("berrechid", (0.020, -0.025), GEO_COLORS["railway"]),
            "Autoroute_A3_A31": ("berrechid", (-0.020, 0.025), GEO_COLORS["highway"]),
            "Trafic_Routier_Postes_Permanents": ("mediouna", (0.0, 0.0), "#C97A1D"),
        }

        flux_vals = corridor_metrics_df["Flux journalier moyen"].dropna()
        vmax_f = float(flux_vals.max()) if not flux_vals.empty else 1.0
        for _, r in corridor_metrics_df.iterrows():
            seg = str(r["Segment"])
            val = r.get("Flux journalier moyen")
            if pd.isna(val) or val <= 0:
                continue
            if seg == "Train_Regional_ONCF":
                z = str(r["Zone"]).lower()
                tid = "settat" if "settat" in z else ("benslimane" if "slimane" in z else "casablanca")
                base_pt = anchor_coords.get(tid)
                offset = (0.0, 0.0)
                col = "#7C3AED"
            elif seg in seg_anchor_map:
                tid, offset, col = seg_anchor_map[seg]
                base_pt = anchor_coords.get(tid)
            else:
                continue
            if base_pt is None:
                continue
            lat, lon = base_pt[0] + offset[0], base_pt[1] + offset[1]
            radius = 9.0 + 19.0 * np.sqrt(float(val) / vmax_f)
            rows_p = [
                ("Zone / Corridor", str(r["Zone"])),
                ("Flux journalier moyen", f"{_fmt_num(val, 0)} {r['Unité flux']}"),
                ("Voyageurs / mois", _fmt_num(r.get("Voyageurs / mois moyen"), 0)),
                ("Saturation moyenne", f"{_fmt_num(r.get('Saturation moyenne (%)'), 1)} %" if pd.notna(r.get("Saturation moyenne (%)")) else "—"),
                ("Temps trajet moyen", f"{_fmt_num(r.get('Temps moyen (min)'), 1)} min" if pd.notna(r.get("Temps moyen (min)")) else "—"),
                ("Fiabilité", str(r.get("Statut dominant", "—"))),
            ]
            folium.CircleMarker(
                location=[lat, lon],
                radius=float(radius),
                color="#FFFFFF",
                weight=2.0,
                fill=True,
                fill_color=col,
                fill_opacity=0.78,
                tooltip=f"{r['Réseau']} ({r['Zone']}) : {_fmt_num(val, 0)} {r['Unité flux']}",
                popup=folium.Popup(
                    _popup_box(str(r["Réseau"]), "Demande au niveau réseau / corridor", rows_p, footer=f"Source : {r.get('Source', '—')}"),
                    max_width=320,
                ),
            ).add_to(fg_dem)
        fg_dem.add_to(m)

    # ------------------------------------------------------------------
    # 10. RECHERCHE GÉOGRAPHIQUE, CONTRÔLE DES COUCHES & LÉGENDE
    # ------------------------------------------------------------------
    if provinces_search_layer is not None:
        Search(
            layer=provinces_search_layer,
            geom_type="Polygon",
            placeholder="Rechercher une province ou préfecture...",
            collapsed=True,
            search_label="short_name",
            position="topleft",
        ).add_to(m)

    folium.LayerControl(position="topright", collapsed=True).add_to(m)

    legend_html = build_legend_html(viz_mode, active_layers, layers=layers, is_dark=bm["is_dark"])
    if legend_html:
        m.get_root().html.add_child(folium.Element(legend_html))

    # Zoom automatique sur la province ou la commune sélectionnée si demandé
    if auto_fit_bounds:
        target_geom = None
        if selected_municipality_id and muni_gdf is not None and not muni_gdf.empty:
            sub = muni_gdf[muni_gdf["municipality_id"] == selected_municipality_id]
            if not sub.empty:
                target_geom = sub.geometry.iloc[0]
        elif selected_province_id and provinces_gdf is not None and not provinces_gdf.empty:
            sub = provinces_gdf[provinces_gdf["territory_id"] == selected_province_id]
            if not sub.empty:
                target_geom = sub.geometry.iloc[0]
        elif region_gdf is not None and not region_gdf.empty:
            target_geom = region_gdf.geometry.iloc[0]

        if target_geom is not None and not target_geom.is_empty:
            minx, miny, maxx, maxy = target_geom.bounds
            m.fit_bounds([[miny, minx], [maxy, maxx]], padding=(22, 22))

    return m


def build_territory_ranking_chart(ranking_df: pd.DataFrame, value_col: str, title: str):
    """Construit un graphique en barres horizontales classant les territoires avec formatage lisible."""
    plot_df = ranking_df.sort_values(value_col, ascending=True).copy()
    xmax = float(plot_df[value_col].dropna().max()) if not plot_df.empty else 0.0
    if xmax >= 1000.0:
        labels_txt = plot_df[value_col].map(lambda v: f"{v:,.0f}".replace(",", " ") if pd.notna(v) else "")
    else:
        labels_txt = plot_df[value_col].map(lambda v: f"{v:,.1f}".replace(",", " ") if pd.notna(v) else "")

    fig = px.bar(
        plot_df,
        x=value_col,
        y="Territoire",
        orientation="h",
        text=labels_txt,
        color_discrete_sequence=["#0F766E"],
        title=title,
    )
    fig.update_layout(showlegend=False)
    fig.update_traces(
        textposition="outside",
        textfont=dict(color=GEO_COLORS["navy"], size=11),
        cliponaxis=False,
        marker_line_width=0,
    )
    if xmax > 0:
        fig.update_xaxes(range=[0, xmax * 1.28])
    return fig


def build_infrastructure_distribution_chart(spatial_summary: dict[str, Any]):
    """Graphique de répartition des linéaires de voies OSM (aller-retour) par mode de transport."""
    dist_df = pd.DataFrame(
        [
            {"Mode": "Tramway (T1–T4)", "Linéaire voies OSM (km)": spatial_summary.get("km_tramway", 0.0), "Couleur": GEO_COLORS["T1"]},
            {"Mode": "Busway (BW1–BW2)", "Linéaire voies OSM (km)": spatial_summary.get("km_busway", 0.0), "Couleur": GEO_COLORS["BW1"]},
            {"Mode": "Ferroviaire ONCF", "Linéaire voies OSM (km)": spatial_summary.get("km_railway", 0.0), "Couleur": GEO_COLORS["railway"]},
            {"Mode": "Autoroutes ADM", "Linéaire voies OSM (km)": spatial_summary.get("km_highways", 0.0), "Couleur": GEO_COLORS["highway"]},
        ]
    )
    color_map = dict(zip(dist_df["Mode"], dist_df["Couleur"]))
    fig = px.bar(
        dist_df,
        x="Mode",
        y="Linéaire voies OSM (km)",
        color="Mode",
        color_discrete_map=color_map,
        text=dist_df["Linéaire voies OSM (km)"].map(lambda v: f"{v:.1f} km"),
        title="Linéaires de voies cartographiées OSM (aller-retour, km)",
    )
    fig.update_traces(textposition="outside", textfont=dict(color=GEO_COLORS["navy"], size=11), cliponaxis=False)
    ymax = float(dist_df["Linéaire voies OSM (km)"].max()) if not dist_df.empty else 100.0
    fig.update_yaxes(range=[0, max(10.0, ymax * 1.18)])
    fig.update_layout(showlegend=False)
    return fig


def _extract_xy_segments(gdf: gpd.GeoDataFrame) -> tuple[list[float | None], list[float | None]]:
    """Extrait les coordonnées (lon, lat) séparées par None pour tracé Plotly vectoriel hors ligne."""
    xs: list[float | None] = []
    ys: list[float | None] = []
    if gdf is None or gdf.empty:
        return xs, ys
    for geom in gdf.geometry:
        if geom is None or geom.is_empty:
            continue
        gtype = geom.geom_type
        if gtype == "Polygon":
            cx, cy = geom.exterior.xy
            xs.extend(list(cx) + [None])
            ys.extend(list(cy) + [None])
        elif gtype == "MultiPolygon":
            for poly in geom.geoms:
                cx, cy = poly.exterior.xy
                xs.extend(list(cx) + [None])
                ys.extend(list(cy) + [None])
        elif gtype == "LineString":
            cx, cy = geom.xy
            xs.extend(list(cx) + [None])
            ys.extend(list(cy) + [None])
        elif gtype == "MultiLineString":
            for ls in geom.geoms:
                cx, cy = ls.xy
                xs.extend(list(cx) + [None])
                ys.extend(list(cy) + [None])
    return xs, ys


def build_offline_vector_plotly_map(
    layers: dict[str, gpd.GeoDataFrame],
    active_layers: dict[str, bool],
    provinces_indicator_gdf: gpd.GeoDataFrame | None = None,
    title: str = "Carte vectorielle locale hors ligne — Casablanca–Settat (WGS84)",
):
    """
    Construit une carte vectorielle 100 % locale (Plotly embarqué, zéro requête CDN/tuiles externe)
    afin de garantir un fonctionnement SIG dégradé compréhensible et interactif hors ligne.
    """
    import plotly.graph_objects as go

    fig = go.Figure()

    prov_gdf = provinces_indicator_gdf if (provinces_indicator_gdf is not None and not provinces_indicator_gdf.empty) else layers.get("provinces")
    if prov_gdf is not None and not prov_gdf.empty:
        pxs, pys = _extract_xy_segments(prov_gdf)
        fig.add_trace(
            go.Scatter(
                x=pxs,
                y=pys,
                mode="lines",
                fill="toself",
                fillcolor="rgba(226, 237, 235, 0.45)",
                line=dict(color="#132F3E", width=1.2),
                name="Provinces / Préfectures (9)",
                hoverinfo="skip",
            )
        )
        # Étiquettes de centroïdes provinciaux
        name_col = "canonical_name" if "canonical_name" in prov_gdf.columns else ("name" if "name" in prov_gdf.columns else None)
        if name_col:
            c_lon, c_lat, c_txt = [], [], []
            for _, row in prov_gdf.iterrows():
                if row.geometry is not None and not row.geometry.is_empty:
                    pt = row.geometry.representative_point()
                    c_lon.append(float(pt.x))
                    c_lat.append(float(pt.y))
                    c_txt.append(str(row[name_col]))
            fig.add_trace(
                go.Scatter(
                    x=c_lon,
                    y=c_lat,
                    mode="text",
                    text=c_txt,
                    textfont=dict(size=10, color="#132F3E"),
                    name="Territoires",
                    showlegend=False,
                    hoverinfo="text",
                )
            )

    line_specs = [
        ("highways", "highways", "Autoroutes ADM (A3/A31)", GEO_COLORS["highway"], 2.0),
        ("railway", "railway_routes", "Réseau ferroviaire ONCF", GEO_COLORS["railway"], 2.0),
        ("tramway", "tramway_routes", "Tramway (T1–T4)", GEO_COLORS["T1"], 2.6),
        ("busway", "busway_routes", "Busway (BW1–BW2)", GEO_COLORS["BW1"], 2.4),
    ]
    for toggle, lkey, lbl, color, width in line_specs:
        if not active_layers.get(toggle, True):
            continue
        gdf = layers.get(lkey)
        if gdf is not None and not gdf.empty:
            lxs, lys = _extract_xy_segments(gdf)
            if lxs:
                fig.add_trace(
                    go.Scatter(
                        x=lxs,
                        y=lys,
                        mode="lines",
                        line=dict(color=color, width=width),
                        name=lbl,
                    )
                )

    pt_specs = [
        ("railway", "railway_stations", "Gares ONCF (OSM)", GEO_COLORS["railway"], 7),
        ("tramway", "tramway_stations", "Points d'arrêt Tramway (OSM)", GEO_COLORS["T1"], 5),
        ("busway", "busway_stations", "Points/quais Busway (OSM)", GEO_COLORS["BW1"], 5),
    ]
    for toggle, lkey, lbl, color, msize in pt_specs:
        if not active_layers.get(toggle, True):
            continue
        gdf = layers.get(lkey)
        if gdf is not None and not gdf.empty:
            pts = gdf[gdf.geometry.notna() & (~gdf.geometry.is_empty)]
            if not pts.empty:
                fig.add_trace(
                    go.Scatter(
                        x=[float(g.centroid.x) for g in pts.geometry],
                        y=[float(g.centroid.y) for g in pts.geometry],
                        mode="markers",
                        marker=dict(size=msize, color=color, line=dict(color="#FFFFFF", width=0.6)),
                        text=pts["name"].fillna(lbl).astype(str).tolist() if "name" in pts.columns else [lbl] * len(pts),
                        hovertemplate="%{text}<extra>" + lbl + "</extra>",
                        name=lbl,
                    )
                )

    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#132F3E")),
        height=560,
        margin=dict(l=12, r=12, t=44, b=16),
        plot_bgcolor="#F4F7F6",
        paper_bgcolor="#FFFFFF",
        xaxis=dict(title="Longitude (°E)", showgrid=True, gridcolor="#DCE6E4", zeroline=False),
        yaxis=dict(title="Latitude (°N)", showgrid=True, gridcolor="#DCE6E4", scaleanchor="x", scaleratio=1.18, zeroline=False),
        legend=dict(orientation="h", yanchor="top", y=-0.12, xanchor="left", x=0),
    )
    return fig
