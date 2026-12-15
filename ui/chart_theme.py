"""
Thème Plotly centralisé & utilitaires numériques — Mobility Insights Casablanca–Settat.

Garantit une charte visuelle homogène pour tous les graphiques de l'application :
typographie DM Sans, couleurs sémantiques constantes par mode, grilles discrètes,
légendes lisibles, annotations de sources et hauteurs responsives.
"""

from __future__ import annotations

import inspect
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ui.data_context import TRANSPORT_SEGMENTS
from ui.theme import COLORS, MODE_COLORS, PALETTE_CATEGORICAL, TYPOGRAPHY

px.defaults.color_discrete_sequence = PALETTE_CATEGORICAL

_PLOT_HAS_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters
_DF_HAS_WIDTH = "width" in inspect.signature(st.dataframe).parameters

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
    if _PLOT_HAS_WIDTH:
        st.plotly_chart(fig, width="stretch", **kwargs)
    else:
        st.plotly_chart(fig, use_container_width=True, **kwargs)


def render_dataframe(dataframe: Any, hide_index: bool = True, **kwargs: Any) -> None:
    if _DF_HAS_WIDTH:
        st.dataframe(dataframe, width="stretch", hide_index=hide_index, **kwargs)
    else:
        st.dataframe(dataframe, use_container_width=True, hide_index=hide_index, **kwargs)


def styled_table(dataframe: pd.DataFrame, max_cells: int = 12000):
    """Applique un formatage typographique uniforme aux DataFrames Pandas."""
    if dataframe is None or dataframe.empty:
        return dataframe
    if dataframe.shape[0] * dataframe.shape[1] > max_cells:
        return dataframe

    fmt_map: dict[str, str] = {}
    for col in dataframe.columns:
        if pd.api.types.is_float_dtype(dataframe[col]):
            fmt_map[col] = "{:,.2f}"
        elif pd.api.types.is_integer_dtype(dataframe[col]) and col not in ("Annee", "Année", "Mois", "Première année active", "Dernière année active"):
            fmt_map[col] = "{:,}"
    try:
        return dataframe.style.format(fmt_map, na_rep="—")
    except Exception:
        return dataframe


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
    if value is None or pd.isna(value):
        return "—"
    return f"{value:,.{decimals}f}".replace(",", " ")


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
    if subtitle and raw_title and "<br>" not in raw_title:
        full_title = f"<b>{raw_title}</b><br><span style='font-size:12px;color:{COLORS['muted']};'>{subtitle}</span>"
    elif raw_title and not raw_title.startswith("<b>"):
        full_title = f"<b>{raw_title}</b>"
    else:
        full_title = raw_title

    legend_bottom_margin = 48
    if show_legend and not is_pie and n_traces > 1:
        legend_bottom_margin = 76 if n_traces <= 6 else 108
    if source_note:
        legend_bottom_margin += 22

    top_margin = 68 if subtitle else 52
    fig.update_layout(
        template="plotly_white",
        title=dict(
            text=full_title,
            x=0.0,
            xanchor="left",
            font=dict(family=TYPOGRAPHY["font_family"], size=TYPOGRAPHY["title_size"], color=COLORS["navy"]),
        ),
        font=dict(family=TYPOGRAPHY["font_family"], size=TYPOGRAPHY["axis_title_size"], color=COLORS["ink"]),
        paper_bgcolor=COLORS["surface"],
        plot_bgcolor=COLORS["surface"],
        height=height,
        margin=dict(l=52, r=20, t=top_margin, b=legend_bottom_margin),
        hoverlabel=dict(
            bgcolor=COLORS["navy"],
            bordercolor=COLORS["navy"],
            font=dict(family=TYPOGRAPHY["font_family"], size=12, color="#FFFFFF"),
        ),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.18 if not is_bar else -0.24,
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
) -> pd.DataFrame:
    """Calcule le tableau comparatif multimodal en conservant exactement la logique métier validée."""
    source = filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)].copy()
    if not include_benchmarks:
        source = source[~source["Est_Benchmark_National"]]
    if source.empty:
        return pd.DataFrame()

    rows = []
    for mode in sorted(source["Mode"].dropna().unique()):
        part = source[source["Mode"] == mode]
        rows.append(
            {
                "Mode de transport": mode,
                "Période": f"{int(part['Annee'].min())}–{int(part['Annee'].max())}",
                "Flux jour moyen": positive_mean(part["Usagers_ou_Vehicules_Jour_Estime"]),
                "Voyageurs / mois moyen": positive_mean(part["Voyageurs_Mois"]),
                "Indice Base 100 moyen": positive_mean(part["Indice_Frequentation_Base100"]),
                "Temps moyen (min)": positive_mean(part["Temps_Trajet_Moyen_Min"]),
                "Saturation moyenne (%)": positive_mean(part["Taux_Saturation_Pct"]),
                "Réseau moyen (km)": positive_mean(part["Reseau_Km_Reel"]),
                "Flotte moyenne": positive_mean(part["Nombre_Vehicules_Flotte"]),
                "Tarif moyen (MAD)": positive_mean(part["Tarif_Moyen_MAD"]),
            }
        )
    return pd.DataFrame(rows)
