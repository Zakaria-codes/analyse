"""
Thème Plotly centralisé & utilitaires numériques — Mobility Insights Casablanca–Settat.

Garantit une charte visuelle homogène pour tous les graphiques de l'application :
typographie DM Sans, couleurs sémantiques constantes par mode, grilles discrètes,
légendes lisibles, annotations de sources et hauteurs responsives.
"""

from __future__ import annotations

import textwrap
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.indicator_registry import DISJOINT_ADDITIVE_SEGMENTS
from src.provenance import is_pre_service_structural_zero_mask
from src.time_series_analysis import compute_day_weighted_rate
from ui.data_context import TRANSPORT_SEGMENTS
from ui.theme import COLORS, PALETTE_CATEGORICAL, TYPOGRAPHY

px.defaults.color_discrete_sequence = PALETTE_CATEGORICAL


def _supports_stretch_width() -> bool:
    """
    AUD-005 : `width="stretch"` n'est supporté sur dataframe/plotly_chart/button qu'à partir de
    Streamlit 1.50+. Sur Streamlit 1.36–1.49, `st.dataframe(..., width="stretch")` lève TypeError
    car `width` attend un int, et `st.button` n'accepte pas `width`.
    """
    try:
        parts = [int(p) for p in str(getattr(st, "__version__", "0.0")).split(".")[:2]]
        return tuple(parts) >= (1, 50)
    except (ValueError, TypeError):
        return False


def stretch_width_kwargs() -> dict[str, Any]:
    """Retourne les kwargs compatibles Streamlit 1.36+ pour étirer un widget sur la largeur du conteneur."""
    if _supports_stretch_width():
        return {"width": "stretch"}
    return {"use_container_width": True}


_PLOT_HAS_WIDTH = _supports_stretch_width()
_DF_HAS_WIDTH = _supports_stretch_width()

PLOTLY_CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": [
        "lasso2d",
        "select2d",
        "autoScale2d",
        "pan2d",
        "zoomIn2d",
        "zoomOut2d",
    ],
}


def render_plotly(fig: go.Figure, **kwargs: Any) -> None:
    kwargs.setdefault("config", PLOTLY_CONFIG)
    kwargs.pop("use_container_width", None)
    if _supports_stretch_width():
        st.plotly_chart(fig, width="stretch", **kwargs)
    else:
        st.plotly_chart(fig, use_container_width=True, **kwargs)


def render_dataframe(dataframe: Any, hide_index: bool = True, **kwargs: Any) -> None:
    kwargs.pop("use_container_width", None)
    if _supports_stretch_width():
        st.dataframe(dataframe, width="stretch", hide_index=hide_index, **kwargs)
    else:
        st.dataframe(dataframe, use_container_width=True, hide_index=hide_index, **kwargs)


def styled_table(dataframe: pd.DataFrame, max_cells: int = 12000):
    """Applique un formatage typographique uniforme aux DataFrames Pandas sans afficher 'None'."""
    if dataframe is None or dataframe.empty:
        return dataframe
    work = dataframe.copy()
    # Remplacer les valeurs manquantes ou non finies par "—" (zéro 'None', 'NaN', 'inf')
    import numpy as np

    for col in work.columns:
        if pd.api.types.is_float_dtype(work[col]):
            work[col] = work[col].replace([np.inf, -np.inf], np.nan)
        elif not pd.api.types.is_numeric_dtype(work[col]) and not pd.api.types.is_datetime64_any_dtype(work[col]):
            work[col] = work[col].where(work[col].notna(), "—")
            work[col] = work[col].replace({"None": "—", "nan": "—", "NaN": "—", "inf": "—", "-inf": "—", "Infinity": "—", "": "—"})

    if work.shape[0] * work.shape[1] > max_cells:
        return work

    year_like_cols = {
        "Annee",
        "Année",
        "Mois",
        "Première année active",
        "Dernière année active",
        "Mois actifs",
        "Mois communs",
        "Mois historiques actifs",
        "Zones",
    }
    fmt_map: dict[str, Any] = {}
    for col in work.columns:
        if pd.api.types.is_float_dtype(work[col]):
            fmt_map[col] = lambda v: "—" if pd.isna(v) else f"{v:,.2f}".replace(",", " ")
        elif pd.api.types.is_integer_dtype(work[col]) and col not in year_like_cols:
            fmt_map[col] = lambda v: "—" if pd.isna(v) else f"{int(v):,}".replace(",", " ")
    try:
        return work.style.format(fmt_map, na_rep="—")
    except Exception:
        return work


def positive_mean(series: pd.Series) -> float | None:
    values = pd.to_numeric(series, errors="coerce").dropna()
    values = values[values > 0]
    return float(values.mean()) if not values.empty else None


def positive_sum(series: pd.Series) -> float | None:
    values = pd.to_numeric(series, errors="coerce").dropna()
    values = values[values > 0]
    return float(values.sum()) if not values.empty else None


def safe_pct_change(first: float | None, last: float | None) -> float | None:
    if first is None or last is None or first == 0:
        return None
    return ((last - first) / first) * 100.0


def format_number(value: float | int | None, decimals: int = 1) -> str:
    import numpy as np

    if value is None or pd.isna(value):
        return "—"
    fval = float(value)
    if not np.isfinite(fval):
        return "—"
    return f"{fval:,.{decimals}f}".replace(",", " ")


def format_compact_number(value: float | int | None, decimals: int = 2, signed: bool = False) -> str:
    """Formate les grands nombres en k / M / Md pour éviter toute troncature dans les cartes KPI."""
    import numpy as np

    if value is None or pd.isna(value):
        return "—"
    v = float(value)
    if not np.isfinite(v):
        return "—"
    sign = "+" if (signed and v > 0) else ("−" if v < 0 else "")
    av = abs(v)
    if av >= 1e9:
        return f"{sign}{av / 1e9:.{decimals}f} Md"
    if av >= 1e6:
        return f"{sign}{av / 1e6:.{decimals}f} M"
    if av >= 1e4:
        return f"{sign}{av / 1e3:.1f} k"
    return f"{sign}{av:,.{decimals}f}".replace(",", " ")


def build_series_column(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Évite les traits verticaux lorsqu'un même segment couvre plusieurs zones à la même date."""
    out = dataframe.copy()
    zone_counts = out.groupby("Mode")["Zone"].nunique()
    multi_zone_modes = set(zone_counts[zone_counts > 1].index)
    out["Serie"] = out.apply(
        lambda r: f"{r['Mode']} — {r['Zone']}" if r["Mode"] in multi_zone_modes else r["Mode"],
        axis=1,
    )
    return out


def apply_plotly_theme(
    fig: go.Figure,
    height: int = 410,
    subtitle: str = "",
    source_note: str = "",
) -> go.Figure:
    """Applique le thème institutionnel centralisé à toute figure Plotly sans modifier les données."""
    trace_types = {getattr(t, "type", "") for t in fig.data}
    is_pie = "pie" in trace_types
    is_bar = "bar" in trace_types and not is_pie
    n_traces = len(fig.data)
    show_legend = fig.layout.showlegend is not False

    raw_title = ""
    if fig.layout.title and fig.layout.title.text:
        raw_title = str(fig.layout.title.text)

    # Retour à la ligne équilibré des titres/sous-titres (évite l'écrasement vertical desktop et le débordement mobile)
    title_lines = 1
    if raw_title and "<br>" not in raw_title and not raw_title.startswith("<b>"):
        wrapped = textwrap.wrap(raw_title, width=68, break_long_words=False, break_on_hyphens=False)
        title_lines = max(1, len(wrapped))
        wrapped_html = "<br>".join(wrapped)
        if subtitle:
            sub_wrapped = "<br>".join(textwrap.wrap(subtitle, width=82, break_long_words=False))
            full_title = f"<b>{wrapped_html}</b><br><span style='font-size:11px;color:{COLORS['muted']};'>{sub_wrapped}</span>"
            title_lines += sub_wrapped.count("<br>") + 1
        else:
            full_title = f"<b>{wrapped_html}</b>"
    elif subtitle and raw_title and "<br>" not in raw_title:
        sub_wrapped = "<br>".join(textwrap.wrap(subtitle, width=82, break_long_words=False))
        full_title = f"<b>{raw_title}</b><br><span style='font-size:11px;color:{COLORS['muted']};'>{sub_wrapped}</span>"
        title_lines = 2 + sub_wrapped.count("<br>")
    elif subtitle and not raw_title:
        sub_wrapped = "<br>".join(textwrap.wrap(subtitle, width=82, break_long_words=False))
        full_title = f"<span style='font-size:11px;color:{COLORS['muted']};'>{sub_wrapped}</span>"
        title_lines = 1 + sub_wrapped.count("<br>")
    elif raw_title and not raw_title.startswith("<b>"):
        full_title = f"<b>{raw_title}</b>"
        title_lines = raw_title.count("<br>") + 1
    else:
        full_title = raw_title
        title_lines = max(1, raw_title.count("<br>") + 1) if raw_title else 1

    legend_bottom_margin = 56
    if show_legend and not is_pie and n_traces > 1:
        legend_bottom_margin = 104 if n_traces <= 6 else 138
    if source_note:
        legend_bottom_margin += 22

    top_margin = max(56, 36 + title_lines * 20)
    legend_y = -0.30 if (is_bar or n_traces >= 5) else -0.26
    fig.update_layout(
        template="plotly_white",
        autosize=True,
        title=dict(
            text=full_title,
            x=0.0,
            xanchor="left",
            y=0.97,
            yanchor="top",
            pad=dict(t=4, l=4),
            font=dict(family=TYPOGRAPHY["font_family"], size=13.5, color=COLORS["navy"]),
        ),
        font=dict(family=TYPOGRAPHY["font_family"], size=TYPOGRAPHY["axis_title_size"], color=COLORS["ink"]),
        paper_bgcolor=COLORS["surface"],
        plot_bgcolor=COLORS["surface"],
        height=height,
        margin=dict(l=54, r=20, t=top_margin, b=legend_bottom_margin),
        hoverlabel=dict(
            bgcolor=COLORS["navy"],
            bordercolor=COLORS["navy"],
            font=dict(family=TYPOGRAPHY["font_family"], size=12, color="#FFFFFF"),
        ),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=legend_y,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(255,255,255,0)",
            font=dict(size=TYPOGRAPHY["legend_size"], color=COLORS["ink"]),
            title_text="",
        ),
    )

    if not is_pie:
        fig.update_xaxes(
            showgrid=True,
            gridcolor=COLORS["grid"],
            linecolor=COLORS["border_strong"],
            tickfont=dict(size=TYPOGRAPHY["tick_size"], color=COLORS["muted"]),
            title_font=dict(size=TYPOGRAPHY["axis_title_size"], color=COLORS["navy"]),
            zeroline=False,
        )
        fig.update_yaxes(
            showgrid=True,
            gridcolor=COLORS["grid"],
            linecolor=COLORS["border_strong"],
            tickfont=dict(size=TYPOGRAPHY["tick_size"], color=COLORS["muted"]),
            title_font=dict(size=TYPOGRAPHY["axis_title_size"], color=COLORS["navy"]),
            zeroline=False,
        )

    if source_note:
        fig.add_annotation(
            text=source_note,
            xref="paper",
            yref="paper",
            x=0.0,
            y=-0.30 if (show_legend and n_traces > 1) else -0.18,
            xanchor="left",
            yanchor="top",
            showarrow=False,
            font=dict(size=10.5, color=COLORS["muted"]),
        )

    return fig


# Alias de compatibilité avec Section 09 GIS
def style_figure(fig: go.Figure, height: int = 410) -> go.Figure:
    return apply_plotly_theme(fig, height=height)


def compute_transport_comparison(
    filtered_df: pd.DataFrame,
    include_benchmarks: bool = False,
    exclude_composite: bool = True,
) -> pd.DataFrame:
    """
    Calcule le tableau comparatif multimodal avec période active réelle (hors zéros pré-ouverture),
    exclusion par défaut du segment agrégé TCSP_Casa_Combine (anti-double comptage) et agrégation
    par date pour les segments collectifs multi-zones.
    """
    import numpy as np

    source = filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)].copy()
    if exclude_composite:
        source = source[source["Segment"] != "TCSP_Casa_Combine"]
    if not include_benchmarks:
        source = source[~source["Est_Benchmark_National"]]
    if source.empty:
        return pd.DataFrame()

    rows = []
    for mode in sorted(source["Mode"].dropna().unique()):
        part = source[source["Mode"] == mode]
        # Période réellement active (au moins un indicateur opérationnel > 0)
        op_cols = [
            c
            for c in (
                "Usagers_ou_Vehicules_Jour_Estime",
                "Voyageurs_Mois",
                "Taux_Saturation_Pct",
                "Temps_Trajet_Moyen_Min",
                "Nombre_Vehicules_Flotte",
            )
            if c in part.columns
        ]
        active_mask = pd.Series(False, index=part.index)
        for c in op_cols:
            active_mask = active_mask | (pd.to_numeric(part[c], errors="coerce").fillna(0) > 0)
        pre_zero_mask = is_pre_service_structural_zero_mask(part)
        active_mask = active_mask & (~pre_zero_mask)

        if not active_mask.any():
            y_min, y_max = int(part["Annee"].min()), int(part["Annee"].max())
            period_str = f"Pré-ouverture ({y_min})" if y_min == y_max else f"Pré-ouverture ({y_min}–{y_max})"
            rows.append(
                {
                    "Mode de transport": mode,
                    "Période active": period_str,
                    "Mois actifs": 0,
                    "Zones": int(part["Zone"].dropna().nunique()) if "Zone" in part.columns else 1,
                    "Flux jour moyen": np.nan,
                    "Voyageurs / mois moyen": np.nan,
                    "Indice Base 100 moyen": np.nan,
                    "Temps moyen (min)": np.nan,
                    "Saturation moyenne (%)": np.nan,
                    "Réseau moyen (km)": np.nan,
                    "Flotte moyenne": np.nan,
                    "Tarif moyen (MAD)": np.nan,
                }
            )
            continue

        active_part = part[active_mask]
        n_active_months = int(active_part["Date"].dropna().nunique()) if "Date" in active_part.columns else int(len(active_part))
        n_zones = int(active_part["Zone"].dropna().nunique()) if "Zone" in active_part.columns else 1
        segs_part = set(active_part["Segment"].dropna().astype(str).unique()) if "Segment" in active_part.columns else set()
        is_additive_multi_zone = bool(segs_part) and segs_part.issubset(DISJOINT_ADDITIVE_SEGMENTS) and n_zones > 1

        voy_pos = active_part[pd.to_numeric(active_part["Voyageurs_Mois"], errors="coerce") > 0]
        if not voy_pos.empty and n_zones > 1 and "Date" in voy_pos.columns:
            voy_monthly_mean = float(voy_pos.groupby("Date")["Voyageurs_Mois"].sum().mean())
        else:
            voy_monthly_mean = positive_mean(active_part["Voyageurs_Mois"])

        flux_daily_mean = compute_day_weighted_rate(
            active_part,
            "Usagers_ou_Vehicules_Jour_Estime",
            date_col="Date",
            additive_multi_zone=is_additive_multi_zone or (n_zones > 1 and not voy_pos.empty),
            positive_only=True,
        )

        def _opt_pos_mean(col_name: str, frame: pd.DataFrame = part) -> float:
            val = positive_mean(frame[col_name]) if col_name in frame.columns else None
            return float(val) if val is not None else np.nan

        y_min, y_max = int(active_part["Annee"].min()), int(active_part["Annee"].max())
        period_str = f"{y_min}" if y_min == y_max else f"{y_min}–{y_max}"
        rows.append(
            {
                "Mode de transport": mode,
                "Période active": period_str,
                "Mois actifs": n_active_months,
                "Zones": n_zones,
                "Flux jour moyen": float(flux_daily_mean) if flux_daily_mean is not None else np.nan,
                "Voyageurs / mois moyen": float(voy_monthly_mean) if voy_monthly_mean is not None else np.nan,
                "Indice Base 100 moyen": _opt_pos_mean("Indice_Frequentation_Base100"),
                "Temps moyen (min)": _opt_pos_mean("Temps_Trajet_Moyen_Min"),
                "Saturation moyenne (%)": _opt_pos_mean("Taux_Saturation_Pct"),
                "Réseau moyen (km)": _opt_pos_mean("Reseau_Km_Reel"),
                "Flotte moyenne": _opt_pos_mean("Nombre_Vehicules_Flotte"),
                "Tarif moyen (MAD)": _opt_pos_mean("Tarif_Moyen_MAD"),
            }
        )
    return pd.DataFrame(rows)


def compute_full_year_variations(
    filtered_df: pd.DataFrame,
    include_benchmarks: bool = False,
) -> pd.DataFrame:
    """
    Calcule les variations historiques uniquement entre années pleines (12 mois actifs) pour éviter
    des pourcentages artificiels liés à une année de lancement partielle (ex. déc. 2012 Tramway).
    """
    import numpy as np

    src = filtered_df[
        filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)
        & (filtered_df["Segment"] != "TCSP_Casa_Combine")
    ].copy()
    if not include_benchmarks:
        src = src[~src["Est_Benchmark_National"]]
    if src.empty:
        return pd.DataFrame()

    def _full_year_span_chg(frame: pd.DataFrame, col: str) -> tuple[str, float]:
        if col not in frame.columns:
            return "—", np.nan
        pos = frame[pd.to_numeric(frame[col], errors="coerce") > 0].copy()
        if pos.empty:
            return "—", np.nan
        by_y = pos.groupby("Annee").agg(val=(col, "mean"), n_m=("Mois", "nunique")).sort_index()
        full_y = by_y[by_y["n_m"] >= 12]
        if len(full_y) < 2:
            return "—", np.nan
        # Si la série est strictement constante (ex. temps de trajet de référence), le signaler
        if np.isclose(float(full_y["val"].min()), float(full_y["val"].max())):
            return f"{int(full_y.index[0])}–{int(full_y.index[-1])} (constant)", 0.0
        chg = safe_pct_change(float(full_y["val"].iloc[0]), float(full_y["val"].iloc[-1]))
        return f"{int(full_y.index[0])}–{int(full_y.index[-1])}", (float(chg) if chg is not None else np.nan)

    rows = []
    for mode in sorted(src["Mode"].dropna().unique()):
        mdata = src[src["Mode"] == mode]
        span_f, cf = _full_year_span_chg(mdata, "Usagers_ou_Vehicules_Jour_Estime")
        span_s, cs = _full_year_span_chg(mdata, "Taux_Saturation_Pct")
        span_t, ct = _full_year_span_chg(mdata, "Temps_Trajet_Moyen_Min")
        if any(pd.notna(v) for v in (cf, cs, ct)):
            rows.append(
                {
                    "Réseau": mode,
                    "Années pleines (flux)": span_f,
                    "Variation flux journalier (%)": cf,
                    "Années pleines (saturation)": span_s,
                    "Variation saturation (%)": cs,
                    "Années pleines (temps)": span_t,
                    "Variation temps moyen (%)": ct,
                }
            )
    return pd.DataFrame(rows)


def compute_common_window_saturation(filtered_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    AUD-017 : calcule le classement de saturation des réseaux régionaux sur la FENÊTRE D'EXPOSITION
    COMMUNE (intersection exacte des mois actifs partagés par tous les réseaux disposant d'un taux de saturation),
    afin d'éviter les inversions de priorité dues à des historiques de longueurs inégales.
    """
    if filtered_df.empty or "Taux_Saturation_Pct" not in filtered_df.columns:
        return pd.DataFrame(), {"has_common_window": False}

    src = filtered_df[
        filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)
        & (~filtered_df["Est_Benchmark_National"])
        & (filtered_df["Segment"] != "TCSP_Casa_Combine")
    ].copy()
    src["_sat"] = pd.to_numeric(src["Taux_Saturation_Pct"], errors="coerce")
    src = src[src["_sat"] > 0].dropna(subset=["Date", "_sat"])
    if src.empty:
        return pd.DataFrame(), {"has_common_window": False}

    modes = sorted(src["Mode"].dropna().unique().tolist())
    if len(modes) == 1:
        uniq_dates = sorted(src["Date"].dropna().unique().tolist())
        return pd.DataFrame(), {
            "has_common_window": False,
            "n_common_months": int(len(uniq_dates)),
            "single_mode_only": True,
            "single_mode_name": modes[0],
            "window_start": pd.Timestamp(uniq_dates[0]).strftime("%Y-%m") if uniq_dates else "—",
            "window_end": pd.Timestamp(uniq_dates[-1]).strftime("%Y-%m") if uniq_dates else "—",
        }
    if len(modes) < 2:
        return pd.DataFrame(), {"has_common_window": False, "n_common_months": 0}

    date_sets = [set(src.loc[src["Mode"] == m, "Date"].dropna().tolist()) for m in modes]
    common_dates = sorted(set.intersection(*date_sets)) if date_sets else []
    if len(common_dates) < 1:
        return pd.DataFrame(), {"has_common_window": False, "n_common_months": 0}

    sub_common = src[src["Date"].isin(common_dates)].copy()
    rows = []
    for m in modes:
        m_all = src[src["Mode"] == m]
        m_com = sub_common[sub_common["Mode"] == m]
        rows.append(
            {
                "Mode de transport": m,
                "Saturation fenêtre commune (%)": round(float(m_com["_sat"].mean()), 3),
                "Mois communs": int(m_com["Date"].nunique()),
                "Saturation historique complète (%)": round(float(m_all["_sat"].mean()), 3),
                "Mois historiques actifs": int(m_all["Date"].nunique()),
                "Période historique": f"{m_all['Date'].min().strftime('%Y-%m')} → {m_all['Date'].max().strftime('%Y-%m')}",
            }
        )
    out_df = pd.DataFrame(rows).sort_values("Saturation fenêtre commune (%)", ascending=False).reset_index(drop=True)
    meta = {
        "has_common_window": True,
        "window_start": pd.Timestamp(common_dates[0]).strftime("%Y-%m"),
        "window_end": pd.Timestamp(common_dates[-1]).strftime("%Y-%m"),
        "n_common_months": int(len(common_dates)),
        "is_short_window": len(common_dates) < 3,
    }
    return out_df, meta
