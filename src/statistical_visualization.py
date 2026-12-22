"""
Bibliothèque de visualisations statistiques Plotly — Mobility Insights Casablanca–Settat.

Respecte strictement la charte visuelle institutionnelle (Navy #132F3E, Teal #0F766E,
Amber #C97A1D, Coral #C2553E, Emerald #2E8B57, Steel Blue #236B8E, fond blanc épuré).
Chaque graphique inclut : titre clair, unité de mesure, labels d'axes, légende pertinente
et infobulle interactive lisible.
"""

from __future__ import annotations

import textwrap
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats
from scipy.cluster.hierarchy import dendrogram

STAT_COLORS = {
    "navy": "#132F3E",
    "navy_soft": "#1B4154",
    "teal": "#0F766E",
    "emerald": "#2E8B57",
    "steel": "#236B8E",
    "amber": "#C97A1D",
    "coral": "#C2553E",
    "slate": "#64748B",
    "grid": "#E6EFECE0",
    "surface": "#FFFFFF",
    "canvas": "#F4F7F6",
    "border": "#D6E2DF",
}

PALETTE_SEQ = [
    "#0F766E",
    "#236B8E",
    "#C97A1D",
    "#132F3E",
    "#2E8B57",
    "#C2553E",
    "#64748B",
    "#7C3AED",
]


def _apply_stat_layout(
    fig: go.Figure,
    title: str,
    subtitle: str = "",
    xaxis_title: str = "",
    yaxis_title: str = "",
    height: int = 420,
    showlegend: bool = True,
) -> go.Figure:
    title_wrapped = (
        "<br>".join(textwrap.wrap(str(title), width=68, break_long_words=False, break_on_hyphens=False))
        if title and "<br>" not in str(title)
        else str(title)
    )
    title_lines = max(1, title_wrapped.count("<br>") + 1) if title_wrapped else 0
    if subtitle:
        sub_wrapped = (
            "<br>".join(textwrap.wrap(str(subtitle), width=82, break_long_words=False))
            if "<br>" not in str(subtitle)
            else str(subtitle)
        )
        title_lines += sub_wrapped.count("<br>") + 1
        full_title = f"<b>{title_wrapped}</b><br><span style='font-size:11px;color:#526571;'>{sub_wrapped}</span>"
    else:
        full_title = f"<b>{title_wrapped}</b>"
    top_margin = max(56, 36 + title_lines * 20)
    bottom_margin = 92 if showlegend else 56
    fig.update_layout(
        autosize=True,
        title=dict(text=full_title, x=0.0, xanchor="left", y=0.98, yanchor="top", font=dict(size=13.5, color=STAT_COLORS["navy"])),
        paper_bgcolor=STAT_COLORS["surface"],
        plot_bgcolor=STAT_COLORS["surface"],
        font=dict(family="DM Sans, Inter, Segoe UI, sans-serif", size=12, color=STAT_COLORS["navy"]),
        height=height,
        margin=dict(l=60, r=20, t=top_margin, b=bottom_margin),
        hovermode="closest",
        showlegend=showlegend,
        legend=dict(orientation="h", yanchor="top", y=-0.24, xanchor="left", x=0.0, font=dict(size=11)),
    )
    fig.update_xaxes(
        title_text=xaxis_title,
        showgrid=True,
        gridcolor="#EBF1EF",
        linecolor="#CBD5E1",
        zeroline=False,
    )
    fig.update_yaxes(
        title_text=yaxis_title,
        showgrid=True,
        gridcolor="#EBF1EF",
        linecolor="#CBD5E1",
        zeroline=False,
    )
    return fig


def plot_histogram_kde(
    values: pd.Series,
    kde_df: pd.DataFrame,
    summary: dict[str, Any],
    label: str,
    unit: str,
    subtitle: str = "",
) -> go.Figure:
    fig = go.Figure()
    arr = pd.Series(values, dtype="float64").dropna()
    fig.add_trace(
        go.Histogram(
            x=arr,
            histnorm="probability density",
            name="Densité empirique",
            marker_color=STAT_COLORS["teal"],
            opacity=0.72,
            nbinsx=min(35, max(8, int(np.sqrt(len(arr)) * 1.5))),
            hovertemplate=f"{label}: %{{x:,.2f}} {unit}<br>Densité: %{{y:.4g}}<extra></extra>",
        )
    )
    if not kde_df.empty:
        fig.add_trace(
            go.Scatter(
                x=kde_df["x"],
                y=kde_df["density"],
                mode="lines",
                name="Densité KDE (noyau gaussien)",
                line=dict(color=STAT_COLORS["navy"], width=2.4),
            )
        )
    if summary.get("mean") is not None:
        fig.add_vline(
            x=summary["mean"],
            line_dash="solid",
            line_color=STAT_COLORS["coral"],
            annotation_text=f"Moyenne : {summary['mean']:,.2f}",
            annotation_position="top right",
        )
    if summary.get("median") is not None:
        fig.add_vline(
            x=summary["median"],
            line_dash="dash",
            line_color=STAT_COLORS["amber"],
            annotation_text=f"Médiane : {summary['median']:,.2f}",
            annotation_position="top left",
        )
    return _apply_stat_layout(
        fig,
        title=f"Distribution et densité — {label}",
        subtitle=subtitle,
        xaxis_title=f"{label} ({unit})",
        yaxis_title="Densité de probabilité",
        height=400,
    )


def plot_ecdf_chart(ecdf_df: pd.DataFrame, label: str, unit: str, subtitle: str = "") -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=ecdf_df["x"],
            y=ecdf_df["ecdf"] * 100.0,
            mode="lines",
            line=dict(color=STAT_COLORS["steel"], width=2.4, shape="hv"),
            name="ECDF",
            hovertemplate=f"{label}: %{{x:,.2f}} {unit}<br>Fréquence cumulée: %{{y:.1f}} %<extra></extra>",
        )
    )
    for q in [25, 50, 75]:
        fig.add_hline(y=q, line_dash="dot", line_color="#94A3B8", opacity=0.7)
    return _apply_stat_layout(
        fig,
        title=f"Fonction de répartition empirique (ECDF) — {label}",
        subtitle=subtitle,
        xaxis_title=f"{label} ({unit})",
        yaxis_title="Part cumulée des observations (%)",
        height=380,
        showlegend=False,
    )


def plot_group_distribution(
    clean_df: pd.DataFrame,
    group_col: str,
    label: str,
    unit: str,
    chart_type: str = "box",
    subtitle: str = "",
) -> go.Figure:
    work = clean_df.dropna(subset=["_value", group_col]).copy()
    work[group_col] = work[group_col].astype(str)
    # Limiter à 14 groupes pour garder le graphique lisible
    top_groups = work[group_col].value_counts().head(14).index.tolist()
    work = work[work[group_col].isin(top_groups)]

    if chart_type == "violin":
        fig = px.violin(
            work,
            x=group_col,
            y="_value",
            color=group_col,
            box=True,
            points="outliers",
            color_discrete_sequence=PALETTE_SEQ,
        )
        title = f"Violin plots comparatifs — {label}"
    else:
        fig = px.box(
            work,
            x=group_col,
            y="_value",
            color=group_col,
            points="outliers",
            color_discrete_sequence=PALETTE_SEQ,
        )
        title = f"Boîtes à moustaches comparatives — {label}"

    fig.update_traces(hovertemplate=f"%{{x}}<br>{label}: %{{y:,.2f}} {unit}<extra></extra>")
    return _apply_stat_layout(
        fig,
        title=title,
        subtitle=subtitle,
        xaxis_title=group_col,
        yaxis_title=f"{label} ({unit})",
        height=420,
        showlegend=False,
    )


def plot_quantiles_chart(summary: dict[str, Any], label: str, unit: str) -> go.Figure:
    qs = [("P5", summary["p5"]), ("P10", summary["p10"]), ("Q1 (P25)", summary["p25"]), ("Médiane (P50)", summary["p50"]), ("Q3 (P75)", summary["p75"]), ("P90", summary["p90"]), ("P95", summary["p95"])]
    qs = [(k, v) for k, v in qs if v is not None]
    fig = go.Figure(
        go.Bar(
            x=[k for k, _ in qs],
            y=[v for _, v in qs],
            marker_color=[STAT_COLORS["steel"], STAT_COLORS["steel"], STAT_COLORS["teal"], STAT_COLORS["navy"], STAT_COLORS["teal"], STAT_COLORS["amber"], STAT_COLORS["coral"]][: len(qs)],
            text=[f"{v:,.2f}" for _, v in qs],
            textposition="outside",
            hovertemplate=f"%{{x}} : %{{y:,.2f}} {unit}<extra></extra>",
        )
    )
    return _apply_stat_layout(
        fig,
        title=f"Profil des quantiles (P5 à P95) — {label}",
        xaxis_title="Percentile / Quantile",
        yaxis_title=f"{label} ({unit})",
        height=370,
        showlegend=False,
    )


def plot_correlation_heatmap(
    corr_matrix: pd.DataFrame,
    label_map: dict[str, str],
    method_label: str,
    subtitle: str = "",
) -> go.Figure:
    labels = [label_map.get(c, c) for c in corr_matrix.columns]
    z = corr_matrix.to_numpy(dtype=float)
    text = [[f"{val:.2f}" if np.isfinite(val) else "—" for val in row] for row in z]
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=labels,
            y=labels,
            zmin=-1.0,
            zmax=1.0,
            colorscale=[[0.0, "#C2553E"], [0.5, "#F8FAFC"], [1.0, "#0F766E"]],
            text=text,
            texttemplate="%{text}",
            textfont=dict(size=11),
            hovertemplate="X: %{x}<br>Y: %{y}<br>r = %{z:.3f}<extra></extra>",
        )
    )
    return _apply_stat_layout(
        fig,
        title=f"Matrice de corrélation ({method_label})",
        subtitle=subtitle,
        height=max(420, 58 * len(labels) + 120),
        showlegend=False,
    )


def plot_scatter_with_trendline(
    panel_df: pd.DataFrame,
    col_x: str,
    col_y: str,
    label_x: str,
    label_y: str,
    unit_x: str,
    unit_y: str,
    subtitle: str = "",
) -> go.Figure:
    sub = panel_df[[c for c in ["_date", col_x, col_y] if c in panel_df.columns]].dropna(subset=[col_x, col_y]).copy()
    fig = go.Figure()
    hover_date = sub["_date"].dt.strftime("%Y-%m") if "_date" in sub.columns else [f"Obs {i + 1}" for i in range(len(sub))]
    fig.add_trace(
        go.Scatter(
            x=sub[col_x],
            y=sub[col_y],
            mode="markers",
            name="Observations alignées",
            marker=dict(color=STAT_COLORS["teal"], size=8, opacity=0.78, line=dict(width=0.8, color="#FFFFFF")),
            customdata=hover_date,
            hovertemplate=f"Date: %{{customdata}}<br>{label_x}: %{{x:,.2f}} {unit_x}<br>{label_y}: %{{y:,.2f}} {unit_y}<extra></extra>",
        )
    )
    if len(sub) >= 3 and not np.isclose(sub[col_x].std(), 0.0):
        x_arr = sub[col_x].to_numpy(dtype=float)
        y_arr = sub[col_y].to_numpy(dtype=float)
        slope, intercept = np.polyfit(x_arr, y_arr, 1)
        x_line = np.linspace(float(x_arr.min()), float(x_arr.max()), 60)
        fig.add_trace(
            go.Scatter(
                x=x_line,
                y=intercept + slope * x_line,
                mode="lines",
                name="Tendance linéaire (MCO)",
                line=dict(color=STAT_COLORS["coral"], width=2.2, dash="dash"),
            )
        )
    return _apply_stat_layout(
        fig,
        title=f"Nuage de points — {label_x} vs {label_y}",
        subtitle=subtitle,
        xaxis_title=f"{label_x} ({unit_x})",
        yaxis_title=f"{label_y} ({unit_y})",
        height=410,
    )


def plot_lag_correlation_bars(lag_df: pd.DataFrame, label_x: str, label_y: str) -> go.Figure:
    fig = go.Figure()
    colors = [
        STAT_COLORS["teal"] if (np.isfinite(r) and abs(r) > b) else "#94A3B8"
        for r, b in zip(lag_df["r"], lag_df["ci_bound"])
    ]
    fig.add_trace(
        go.Bar(
            x=lag_df["lag"],
            y=lag_df["r"],
            marker_color=colors,
            name="Corrélation croisée",
            hovertemplate="Lag: %{x} mois<br>r = %{y:.3f}<extra></extra>",
        )
    )
    if not lag_df.empty:
        bound = float(lag_df["ci_bound"].median())
        fig.add_hline(y=bound, line_dash="dash", line_color=STAT_COLORS["amber"])
        fig.add_hline(y=-bound, line_dash="dash", line_color=STAT_COLORS["amber"])
    return _apply_stat_layout(
        fig,
        title=f"Corrélation croisée décalée — {label_x} → {label_y}",
        subtitle="Lag k > 0 : X(t − k) précède Y(t) de k périodes (calculée sur variations premières)",
        xaxis_title="Décalage (lags)",
        yaxis_title="Coefficient r",
        height=370,
        showlegend=False,
    )


def plot_time_series_with_ma(
    enriched_df: pd.DataFrame,
    label: str,
    unit: str,
    breaks_df: pd.DataFrame | None = None,
    subtitle: str = "",
) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=enriched_df["date"],
            y=enriched_df["value"],
            mode="lines+markers",
            name="Série observée",
            line=dict(color=STAT_COLORS["navy"], width=2.0),
            marker=dict(size=4),
            hovertemplate=f"%{{x|%Y-%m}}<br>{label}: %{{y:,.2f}} {unit}<extra></extra>",
        )
    )
    if "ma_3" in enriched_df.columns and enriched_df["ma_3"].notna().any():
        fig.add_trace(go.Scatter(x=enriched_df["date"], y=enriched_df["ma_3"], mode="lines", name="MM 3 périodes", line=dict(color=STAT_COLORS["steel"], width=1.6, dash="dot")))
    if "ma_12" in enriched_df.columns and enriched_df["ma_12"].notna().any():
        fig.add_trace(go.Scatter(x=enriched_df["date"], y=enriched_df["ma_12"], mode="lines", name="MM 12 mois", line=dict(color=STAT_COLORS["amber"], width=2.4)))

    if breaks_df is not None and not breaks_df.empty:
        b_dates = pd.to_datetime(breaks_df["Date"] + "-01", errors="coerce")
        fig.add_trace(
            go.Scatter(
                x=b_dates,
                y=breaks_df["Valeur"],
                mode="markers",
                name="Rupture structurelle (|Z| ≥ seuil)",
                marker=dict(color=STAT_COLORS["coral"], size=10, symbol="diamond", line=dict(width=1.2, color="#FFFFFF")),
                customdata=breaks_df["Événement vérifié"],
                hovertemplate="%{x|%Y-%m}<br>Rupture: %{y:,.2f}<br>Événement: %{customdata}<extra></extra>",
            )
        )
    return _apply_stat_layout(
        fig,
        title=f"Évolution temporelle et moyennes mobiles — {label}",
        subtitle=subtitle,
        xaxis_title="Date",
        yaxis_title=f"{label} ({unit})",
        height=430,
    )


def plot_decomposition_panels(comp_df: pd.DataFrame, method: str, label: str, unit: str) -> go.Figure:
    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        subplot_titles=("Série originale", "Tendance", "Saisonnalité", "Résidus"),
    )
    fig.add_trace(go.Scatter(x=comp_df["date"], y=comp_df["observed"], line=dict(color=STAT_COLORS["navy"], width=1.8), name="Originale"), row=1, col=1)
    fig.add_trace(go.Scatter(x=comp_df["date"], y=comp_df["trend"], line=dict(color=STAT_COLORS["teal"], width=2.2), name="Tendance"), row=2, col=1)
    fig.add_trace(go.Scatter(x=comp_df["date"], y=comp_df["seasonal"], line=dict(color=STAT_COLORS["amber"], width=1.8), name="Saisonnalité"), row=3, col=1)
    fig.add_trace(go.Bar(x=comp_df["date"], y=comp_df["resid"], marker_color=STAT_COLORS["coral"], opacity=0.75, name="Résidus"), row=4, col=1)
    return _apply_stat_layout(
        fig,
        title=f"Décomposition {method.upper()} — {label} ({unit})",
        height=640,
        showlegend=False,
    )


def plot_acf_pacf_chart(acf_table: pd.DataFrame, label: str) -> go.Figure:
    fig = make_subplots(rows=1, cols=2, subplot_titles=("Autocorrélation (ACF)", "Autocorrélation partielle (PACF)"))
    sub = acf_table[acf_table["lag"] > 0]
    bound = float(sub["ci_bound"].iloc[0]) if not sub.empty else 0.0
    fig.add_trace(go.Bar(x=sub["lag"], y=sub["acf"], marker_color=STAT_COLORS["teal"], name="ACF"), row=1, col=1)
    fig.add_trace(go.Bar(x=sub["lag"], y=sub["pacf"], marker_color=STAT_COLORS["steel"], name="PACF"), row=1, col=2)
    for col_idx in (1, 2):
        fig.add_hline(y=bound, line_dash="dash", line_color=STAT_COLORS["amber"], row=1, col=col_idx)
        fig.add_hline(y=-bound, line_dash="dash", line_color=STAT_COLORS["amber"], row=1, col=col_idx)
    return _apply_stat_layout(
        fig,
        title=f"Corrélogrammes ACF / PACF — {label}",
        subtitle="Bandes pointillées : intervalle de confiance à 95 % sous bruit blanc",
        height=380,
        showlegend=False,
    )


def plot_year_month_heatmap(pivot_df: pd.DataFrame, label: str, unit: str, subtitle: str = "") -> go.Figure:
    fig = go.Figure(
        go.Heatmap(
            z=pivot_df.to_numpy(dtype=float),
            x=pivot_df.columns.tolist(),
            y=[str(y) for y in pivot_df.index.tolist()],
            colorscale="Tealgrn",
            hovertemplate="Année: %{y}<br>Mois: %{x}<br>Valeur: %{z:,.2f} " + unit + "<extra></extra>",
        )
    )
    return _apply_stat_layout(
        fig,
        title=f"Heatmap Année × Mois — {label}",
        subtitle=subtitle,
        xaxis_title="Mois",
        yaxis_title="Année",
        height=max(360, min(680, 26 * len(pivot_df) + 120)),
        showlegend=False,
    )


def plot_seasonal_profile_chart(
    profile_df: pd.DataFrame,
    official_df: pd.DataFrame,
    reconstructed_df: pd.DataFrame,
    label: str,
    subtitle: str = "",
) -> go.Figure:
    fig = go.Figure()
    if not profile_df.empty:
        fig.add_trace(
            go.Scatter(
                x=profile_df["Mois"],
                y=profile_df["Indice saisonnier (Base 100)"],
                mode="lines+markers",
                name="Profil global (Base 100)",
                line=dict(color=STAT_COLORS["navy"], width=2.6),
                marker=dict(size=7),
            )
        )
    if not official_df.empty:
        fig.add_trace(
            go.Scatter(
                x=official_df["Mois"],
                y=official_df["Indice saisonnier (Base 100)"],
                mode="lines+markers",
                name="Officiel direct uniquement",
                line=dict(color=STAT_COLORS["emerald"], width=2.2),
            )
        )
    if not reconstructed_df.empty:
        fig.add_trace(
            go.Scatter(
                x=reconstructed_df["Mois"],
                y=reconstructed_df["Indice saisonnier (Base 100)"],
                mode="lines+markers",
                name="Reconstruit / estimé",
                line=dict(color=STAT_COLORS["amber"], width=2.0, dash="dash"),
            )
        )
    fig.add_hline(y=100.0, line_dash="dot", line_color="#64748B")
    return _apply_stat_layout(
        fig,
        title=f"Indices saisonniers mensuels (Base 100) — {label}",
        subtitle=subtitle,
        xaxis_title="Mois",
        yaxis_title="Indice saisonnier (100 = moyenne)",
        height=400,
    )


def plot_regression_diagnostics(pred_df: pd.DataFrame, target_label: str, unit: str) -> tuple[go.Figure, go.Figure]:
    # 1. Observé vs Prédit (Train & Test chronologique)
    fig1 = go.Figure()
    for split_name, color in [("Train", STAT_COLORS["teal"]), ("Test (chronologique)", STAT_COLORS["coral"])]:
        sub = pred_df[pred_df["split"] == split_name]
        fig1.add_trace(
            go.Scatter(
                x=sub["observed"],
                y=sub["fitted"],
                mode="markers",
                name=split_name,
                marker=dict(color=color, size=8, opacity=0.8),
                hovertemplate=f"{split_name}<br>Observé: %{{x:,.2f}} {unit}<br>Prédit: %{{y:,.2f}} {unit}<extra></extra>",
            )
        )
    lo = float(min(pred_df["observed"].min(), pred_df["fitted"].min()))
    hi = float(max(pred_df["observed"].max(), pred_df["fitted"].max()))
    fig1.add_trace(go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", name="Ajustement parfait (y = x)", line=dict(color=STAT_COLORS["navy"], dash="dash")))
    fig1 = _apply_stat_layout(
        fig1,
        title=f"Observé vs Prédit — {target_label}",
        subtitle="Séparation chronologique stricte Train / Test",
        xaxis_title=f"Valeurs observées ({unit})",
        yaxis_title=f"Valeurs prédites ({unit})",
        height=390,
    )

    # 2. Résidus vs Prédit + Q-Q Plot (espacement horizontal augmenté pour éviter la collision des titres)
    fig2 = make_subplots(
        rows=1,
        cols=2,
        horizontal_spacing=0.14,
        subplot_titles=("Résidus vs Prédit", "Q–Q Plot (résidus std.)"),
    )
    train_sub = pred_df[pred_df["split"] == "Train"]
    fig2.add_trace(
        go.Scatter(x=train_sub["fitted"], y=train_sub["residual"], mode="markers", marker=dict(color=STAT_COLORS["steel"], size=7), name="Résidus Train"),
        row=1,
        col=1,
    )
    fig2.add_hline(y=0.0, line_dash="dash", line_color=STAT_COLORS["coral"], row=1, col=1)

    std_r = np.sort(train_sub["std_residual"].dropna().to_numpy(dtype=float))
    if len(std_r) >= 3:
        probs = (np.arange(1, len(std_r) + 1) - 0.5) / len(std_r)
        theo_q = stats.norm.ppf(probs)
        fig2.add_trace(go.Scatter(x=theo_q, y=std_r, mode="markers", marker=dict(color=STAT_COLORS["teal"], size=7), name="Quantiles"), row=1, col=2)
        q_lo, q_hi = float(theo_q.min()), float(theo_q.max())
        fig2.add_trace(go.Scatter(x=[q_lo, q_hi], y=[q_lo, q_hi], mode="lines", line=dict(color=STAT_COLORS["coral"], dash="dash"), name="Droite normale"), row=1, col=2)

    fig2 = _apply_stat_layout(fig2, title="Diagnostics des résidus (échantillon d'entraînement)", height=390, showlegend=False)
    return fig1, fig2


def plot_pca_scree_and_biplot(pca_res: dict[str, Any]) -> tuple[go.Figure, go.Figure]:
    scree = pca_res["scree_df"]
    fig_scree = go.Figure()
    fig_scree.add_trace(go.Bar(x=scree["Composante"], y=scree["Variance expliquée (%)"], name="Variance expliquée (%)", marker_color=STAT_COLORS["teal"]))
    fig_scree.add_trace(go.Scatter(x=scree["Composante"], y=scree["Variance cumulée (%)"], mode="lines+markers", name="Variance cumulée (%)", line=dict(color=STAT_COLORS["amber"], width=2.4)))
    fig_scree = _apply_stat_layout(fig_scree, title="Éboulis des valeurs propres (Scree Plot ACP)", xaxis_title="Composante principale", yaxis_title="Part de variance (%)", height=380)

    scores = pca_res["scores_df"]
    loadings = pca_res["loadings_df"]
    fig_bi = go.Figure()
    if "CP1" in scores.columns and "CP2" in scores.columns:
        fig_bi.add_trace(
            go.Scatter(
                x=scores["CP1"],
                y=scores["CP2"],
                mode="markers+text" if len(scores) <= 20 else "markers",
                text=scores["Label"] if len(scores) <= 20 else None,
                textposition="top center",
                marker=dict(color=STAT_COLORS["navy"], size=9, opacity=0.85),
                name="Observations",
                customdata=scores["Label"],
                hovertemplate="%{customdata}<br>CP1: %{x:.2f}<br>CP2: %{y:.2f}<extra></extra>",
            )
        )
        scale_vec = max(float(scores["CP1"].abs().max()), float(scores["CP2"].abs().max()), 1.0) * 0.78
        for _, row in loadings.iterrows():
            vx, vy = float(row["CP1"]) * scale_vec, float(row["CP2"]) * scale_vec
            fig_bi.add_trace(
                go.Scatter(
                    x=[0.0, vx],
                    y=[0.0, vy],
                    mode="lines+text",
                    text=["", str(row["Variable"])[:28]],
                    textposition="top center",
                    line=dict(color=STAT_COLORS["coral"], width=1.8),
                    textfont=dict(size=10, color=STAT_COLORS["coral"]),
                    showlegend=False,
                    hoverinfo="skip",
                )
            )
    var1 = float(scree["Variance expliquée (%)"].iloc[0]) if len(scree) >= 1 else 0.0
    var2 = float(scree["Variance expliquée (%)"].iloc[1]) if len(scree) >= 2 else 0.0
    fig_bi = _apply_stat_layout(
        fig_bi,
        title="Biplot ACP (Plan factoriel CP1 × CP2)",
        subtitle=f"Variance cumulée CP1 + CP2 : {pca_res['var_pc1_pc2_pct']:.1f} %",
        xaxis_title=f"CP1 ({var1:.1f} %)",
        yaxis_title=f"CP2 ({var2:.1f} %)",
        height=440,
        showlegend=False,
    )
    return fig_scree, fig_bi


def plot_dendrogram_plotly(linkage_matrix: np.ndarray, labels: list[str]) -> go.Figure:
    """Convertit un dendrogramme SciPy (Ward) en graphique Plotly interactif sans Matplotlib."""
    ddata = dendrogram(linkage_matrix, labels=labels, no_plot=True)
    fig = go.Figure()
    for xs, ys in zip(ddata["icoord"], ddata["dcoord"]):
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                line=dict(color=STAT_COLORS["navy"], width=2.0),
                hoverinfo="skip",
                showlegend=False,
            )
        )
    tick_vals = [5 + 10 * i for i in range(len(ddata["ivl"]))]
    fig.update_xaxes(tickmode="array", tickvals=tick_vals, ticktext=ddata["ivl"])
    return _apply_stat_layout(
        fig,
        title="Dendrogramme hiérarchique territorial (méthode de Ward)",
        subtitle="Distance euclidienne sur indicateurs provinciaux standardisés",
        xaxis_title="Territoires canoniques",
        yaxis_title="Distance de regroupement (Ward)",
        height=390,
        showlegend=False,
    )
