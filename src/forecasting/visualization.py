"""
Visualisations Plotly standardisées pour le module de prévision — Mobility Insights.

Réutilise le thème Plotly centralisé (`ui/chart_theme.py`) et la palette institutionnelle
(`ui/theme.py`) pour une cohérence visuelle parfaite avec toute la plateforme.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go

from ui.chart_theme import apply_plotly_theme
from ui.theme import COLORS, PALETTE_CATEGORICAL


def plot_forecast_trajectory(
    hist_df: pd.DataFrame,
    test_df: pd.DataFrame,
    future_df: pd.DataFrame,
    split_meta: dict[str, Any],
    title: str,
    unit: str,
    model_label: str,
    subtitle: str = "",
    val_df: pd.DataFrame | None = None,
) -> go.Figure:
    """
    Affiche clairement séparés :
      - Historique Train + Validation (ligne pleine Navy)
      - Période Test intacte observée (ligne pleine Steel)
      - Prédictions sur Test (pointillés Amber)
      - Prévisions futures (pointillés Teal) + bandes transparentes IC 80 % et IC 95 %.
    """
    fig = go.Figure()

    val_end_dt = pd.Timestamp(split_meta["val_end"] + "-01")
    hist_tv = hist_df[hist_df["date"] <= val_end_dt]
    # MI-053 : dissocier strictement la dernière date de Validation de la première date de Test (>)
    hist_te = hist_df[hist_df["date"] > val_end_dt]

    # 1. Historique Train + Validation
    fig.add_trace(
        go.Scatter(
            x=hist_tv["date"],
            y=hist_tv["value"],
            mode="lines",
            name="Historique (Train & Validation)",
            line=dict(color=COLORS["navy"], width=2.2),
            hovertemplate=f"%{{x|%Y-%m}}<br>Historique : %{{y:,.1f}} {unit}<extra></extra>",
        )
    )

    # Connecteur visuel discret sans info-bulle entre la fin de Validation et le début du Test
    if not hist_tv.empty and not hist_te.empty:
        fig.add_trace(
            go.Scatter(
                x=[hist_tv["date"].iloc[-1], hist_te["date"].iloc[0]],
                y=[hist_tv["value"].iloc[-1], hist_te["value"].iloc[0]],
                mode="lines",
                showlegend=False,
                hoverinfo="skip",
                line=dict(color=COLORS["steel"], width=1.6, dash="dot"),
            )
        )

    # 2. Historique Test intact (dates strictement post-validation)
    if not hist_te.empty:
        fig.add_trace(
            go.Scatter(
                x=hist_te["date"],
                y=hist_te["value"],
                mode="lines+markers",
                name="Série retenue (Test final intact)",
                line=dict(color=COLORS["steel"], width=2.2),
                marker=dict(size=5),
                hovertemplate=f"%{{x|%Y-%m}}<br>Test (observé/reconstruit) : %{{y:,.1f}} {unit}<extra></extra>",
            )
        )

    # 2b. Prédictions sur la période Validation (tuning)
    if val_df is not None and not val_df.empty:
        fig.add_trace(
            go.Scatter(
                x=val_df["date"],
                y=val_df["predicted"],
                mode="lines",
                name=f"Prédiction Validation ({model_label})",
                line=dict(color=COLORS["plum"], width=1.8, dash="dot"),
                hovertemplate=f"%{{x|%Y-%m}}<br>Prédit (Validation) : %{{y:,.1f}} {unit}<extra></extra>",
            )
        )

    # 3. Prédictions sur la période Test
    if not test_df.empty:
        fig.add_trace(
            go.Scatter(
                x=test_df["date"],
                y=test_df["predicted"],
                mode="lines+markers",
                name=f"Prédiction Test ({model_label})",
                line=dict(color=COLORS["amber"], width=2.0, dash="dash"),
                marker=dict(size=5, symbol="diamond"),
                hovertemplate=f"%{{x|%Y-%m}}<br>Prédit (Test) : %{{y:,.1f}} {unit}<extra></extra>",
            )
        )

    # 4. Intervalles de prévision futurs 95 % et 80 %
    if not future_df.empty:
        fig.add_trace(
            go.Scatter(
                x=pd.concat([future_df["date"], future_df["date"][::-1]]),
                y=pd.concat([future_df["upper_95"], future_df["lower_95"][::-1]]),
                fill="toself",
                fillcolor="rgba(15, 118, 110, 0.12)",
                line=dict(color="rgba(255,255,255,0)"),
                hoverinfo="skip",
                name="Intervalle de prévision 95 %",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=pd.concat([future_df["date"], future_df["date"][::-1]]),
                y=pd.concat([future_df["upper_80"], future_df["lower_80"][::-1]]),
                fill="toself",
                fillcolor="rgba(15, 118, 110, 0.24)",
                line=dict(color="rgba(255,255,255,0)"),
                hoverinfo="skip",
                name="Intervalle de prévision 80 %",
            )
        )
        # Relier visuellement le dernier point historique au 1er point futur
        last_pt_date = hist_df["date"].iloc[-1]
        last_pt_val = hist_df["value"].iloc[-1]
        fut_x = pd.concat([pd.Series([last_pt_date]), future_df["date"]], ignore_index=True)
        fut_y = pd.concat([pd.Series([last_pt_val]), future_df["forecast"]], ignore_index=True)
        fig.add_trace(
            go.Scatter(
                x=fut_x,
                y=fut_y,
                mode="lines+markers",
                name=f"Prévision future ({model_label})",
                line=dict(color=COLORS["teal"], width=2.6, dash="dash"),
                marker=dict(size=5),
                hovertemplate=f"%{{x|%Y-%m}}<br>Prévision : %{{y:,.1f}} {unit}<extra></extra>",
            )
        )

        # Ligne verticale de démarcation fin d'historique
        fig.add_vline(
            x=last_pt_date,
            line_dash="dot",
            line_color=COLORS["coral"],
            line_width=1.6,
        )

    fig.update_layout(title=title)
    fig.update_xaxes(title_text="Date")
    fig.update_yaxes(title_text=unit)
    return apply_plotly_theme(fig, height=460, subtitle=subtitle)


def plot_model_comparison_ratio_naive(comparison_df: pd.DataFrame, best_model_key: str) -> go.Figure:
    """Barres horizontales comparant le Ratio MAE vs Naïf sur Test (< 1 = bat la persistance)."""
    col_ratio = "Ratio MAE vs Naïf (Test)"
    if col_ratio not in comparison_df.columns or comparison_df[col_ratio].dropna().empty:
        return plot_model_comparison_mase(comparison_df, best_model_key=best_model_key)

    df_plot = comparison_df.dropna(subset=[col_ratio]).sort_values(col_ratio, ascending=False).copy()
    fig = go.Figure()
    colors_bar = [
        COLORS["teal"] if k == best_model_key else (COLORS["steel"] if float(v) < 1.0 else COLORS["amber"])
        for k, v in zip(df_plot["model_key"], df_plot[col_ratio])
    ]
    fig.add_trace(
        go.Bar(
            y=df_plot["Modèle"],
            x=df_plot[col_ratio],
            orientation="h",
            name="Ratio MAE vs Naïf (Test intact)",
            marker_color=colors_bar,
            text=df_plot[col_ratio].map(lambda v: f"{v:.3f}"),
            textposition="outside",
            textfont=dict(color=COLORS["navy"], size=11.5),
            cliponaxis=False,
        )
    )
    fig.add_vline(
        x=1.0,
        line_dash="dash",
        line_color=COLORS["coral"],
        annotation_text="Référence Naïf = 1,00 (< 1 = gain réel)",
        annotation_position="top right",
        annotation=dict(bgcolor="rgba(255,255,255,0.92)", borderpad=3, font=dict(size=11, color=COLORS["coral"])),
    )
    xmax = float(df_plot[col_ratio].max()) if not df_plot.empty else 1.2
    fig.update_xaxes(
        title_text="Ratio MAE Test / MAE Naïf (< 1,00 = bat la persistance hors échantillon)",
        range=[0, max(1.25, xmax * 1.18)],
    )
    fig.update_layout(
        showlegend=False,
        title="Performance hors échantillon : Ratio MAE vs Naïf (jeu Test intact)",
    )
    return apply_plotly_theme(fig, height=max(320, 44 * len(df_plot) + 110))


def plot_model_comparison_mase(comparison_df: pd.DataFrame, best_model_key: str) -> go.Figure:
    """Barres horizontales comparant Validation MASE et Test MASE avec seuil naïf = 1,0."""
    df_plot = comparison_df.dropna(subset=["Val MASE"]).sort_values("Val MASE", ascending=False).copy()
    fig = go.Figure()
    if df_plot.empty:
        return apply_plotly_theme(fig, height=340)

    colors_val = [COLORS["teal"] if k == best_model_key else COLORS["steel"] for k in df_plot["model_key"]]
    fig.add_trace(
        go.Bar(
            y=df_plot["Modèle"],
            x=df_plot["Val MASE"],
            orientation="h",
            name="Validation MASE (sélection)",
            marker_color=colors_val,
            text=df_plot["Val MASE"].map(lambda v: f"{v:.2f}"),
            textposition="outside",
        )
    )
    if df_plot["Test MASE"].notna().any():
        fig.add_trace(
            go.Bar(
                y=df_plot["Modèle"],
                x=df_plot["Test MASE"],
                orientation="h",
                name="Test final intact MASE",
                marker_color=COLORS["amber"],
                opacity=0.80,
                text=df_plot["Test MASE"].map(lambda v: f"{v:.2f}" if pd.notna(v) else ""),
                textposition="outside",
            )
        )
    fig.add_vline(
        x=1.0,
        line_dash="dash",
        line_color=COLORS["coral"],
        annotation_text="Échelle intra-entraînement (MASE = 1,0)",
        annotation_position="bottom right",
        annotation=dict(bgcolor="rgba(255,255,255,0.92)", borderpad=3, font=dict(size=11, color=COLORS["coral"])),
    )
    fig.update_layout(barmode="group", title="Comparaison des modèles (MASE : échelle intra-entraînement — plus faible = meilleur)")
    fig.update_xaxes(title_text="MASE (dénominateur = erreur naïve en entraînement ; voir Ratio MAE Test vs Naïf)")
    return apply_plotly_theme(fig, height=max(360, 42 * len(df_plot) + 120))


def plot_backtest_trajectories(
    hist_df: pd.DataFrame,
    bt_preds_df: pd.DataFrame,
    model_label: str,
    unit: str,
) -> go.Figure:
    """Visualise les trajectoires multi-origines du backtesting rolling-origin sur l'historique."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=hist_df["date"],
            y=hist_df["value"],
            mode="lines",
            name="Série observée",
            line=dict(color=COLORS["navy"], width=2.0),
        )
    )
    if not bt_preds_df.empty:
        for idx, (fold_name, g) in enumerate(bt_preds_df.groupby("fold")):
            fig.add_trace(
                go.Scatter(
                    x=g["date"],
                    y=g["predicted"],
                    mode="lines+markers",
                    name=str(fold_name),
                    line=dict(color=PALETTE_CATEGORICAL[idx % len(PALETTE_CATEGORICAL)], width=2.0, dash="dash"),
                    marker=dict(size=5),
                )
            )
    fig.update_layout(title=f"Backtesting à origine glissante — {model_label}")
    fig.update_xaxes(title_text="Date")
    fig.update_yaxes(title_text=unit)
    return apply_plotly_theme(fig, height=400, subtitle="Évaluation hors échantillon sur fenêtres chronologiques expansives")


def plot_annual_2030_bars(proj_df: pd.DataFrame, title: str, unit: str) -> go.Figure:
    """Affiche les totaux/moyennes annuels historiques et projections conditionnelles jusqu'en 2030."""
    fig = go.Figure()
    if proj_df.empty:
        return apply_plotly_theme(fig, height=360)

    hist = proj_df[proj_df["Statut"] == "Historique"]
    proj = proj_df[proj_df["Statut"] != "Historique"]

    if not hist.empty:
        fig.add_trace(
            go.Bar(
                x=hist["Année"],
                y=hist["Valeur annuelle"],
                name="Historique annuel",
                marker_color=COLORS["navy"],
                hovertemplate="Année %{x}<br>Historique : %{y:,.1f} " + unit + "<extra></extra>",
            )
        )
    if not proj.empty:
        fig.add_trace(
            go.Bar(
                x=proj["Année"],
                y=proj["Valeur annuelle"],
                name="Projection conditionnelle (jusqu'en 2030)",
                marker_color=COLORS["teal"],
                error_y=dict(
                    type="data",
                    symmetric=False,
                    array=(proj["IC 95 % haut"] - proj["Valeur annuelle"]).to_numpy(),
                    arrayminus=(proj["Valeur annuelle"] - proj["IC 95 % bas"]).to_numpy(),
                    color=COLORS["amber"],
                    thickness=1.8,
                ),
                hovertemplate="Année %{x}<br>Projection : %{y:,.1f} " + unit + "<extra></extra>",
            )
        )

    fig.update_layout(title=title)
    fig.update_xaxes(title_text="Année", dtick=1)
    fig.update_yaxes(title_text=unit)
    return apply_plotly_theme(fig, height=400, subtitle="Barres d'erreur : intervalle d'incertitude à 95 % (trajectoire conditionnelle)")


def plot_test_residuals(test_df: pd.DataFrame, model_label: str, unit: str) -> go.Figure:
    """Affiche les erreurs de prévision (Observé − Prédit) sur la période Test intacte."""
    fig = go.Figure()
    if test_df.empty:
        return apply_plotly_theme(fig, height=320)

    colors = [COLORS["teal"] if r >= 0 else COLORS["coral"] for r in test_df["residual"]]
    fig.add_trace(
        go.Bar(
            x=test_df["date"],
            y=test_df["residual"],
            marker_color=colors,
            name="Résidu (Observé − Prédit)",
            hovertemplate="%{x|%Y-%m}<br>Erreur : %{y:+,.1f} " + unit + "<extra></extra>",
        )
    )
    fig.add_hline(y=0.0, line_dash="dot", line_color=COLORS["navy"])
    fig.update_layout(title=f"Erreurs hors échantillon sur le jeu Test intact — {model_label}", showlegend=False)
    fig.update_xaxes(title_text="Date (Test)")
    fig.update_yaxes(title_text=f"Erreur ({unit})")
    return apply_plotly_theme(fig, height=340)


def plot_performance_by_horizon(
    horizon_summary_df: pd.DataFrame,
    viewed_model_key: str,
    viewed_model_label: str,
    frequency: str = "MS",
) -> go.Figure:
    """
    Compare le Ratio MAE vs Naïf (non arrondi agrégé) sur chaque horizon évalué indépendamment
    (3, 6, 12, 24, 60 mois ou 1, 2, 3, 5 ans) en distinguant :
      - Le modèle fixe consulté par l'utilisateur
      - La procédure de sélection automatique (modèle variable par origine).
    """
    fig = go.Figure()
    if horizon_summary_df is None or horizon_summary_df.empty:
        return apply_plotly_theme(fig, height=360)

    unit_h = "mois" if frequency == "MS" else "an(s)"
    all_h = sorted(horizon_summary_df["Horizon"].dropna().astype(int).unique().tolist())
    x_labels = [f"{h} {unit_h}" for h in all_h]

    # Trace 1 : Modèle fixe consulté
    fixed_sub = horizon_summary_df[
        (horizon_summary_df["model_key"] == viewed_model_key)
        & (horizon_summary_df["Type_Evaluation"] == "Modèle fixe")
    ].copy()
    if not fixed_sub.empty:
        fx_map = {int(r["Horizon"]): r for _, r in fixed_sub.iterrows()}
        y_fx = [float(fx_map[h]["Ratio MAE vs Naïf"]) if (h in fx_map and pd.notna(fx_map[h]["Ratio MAE vs Naïf"])) else None for h in all_h]
        txt_fx = [
            f"{y:.3f} ({int(fx_map[h]['Fenêtres évaluées'])}f)" if (y is not None and h in fx_map) else "N/A"
            for h, y in zip(all_h, y_fx)
        ]
        fig.add_trace(
            go.Scatter(
                x=x_labels,
                y=y_fx,
                mode="lines+markers+text",
                name=f"Modèle fixe : {viewed_model_label}",
                text=txt_fx,
                textposition="top center",
                textfont=dict(size=11, color=COLORS["teal"]),
                line=dict(color=COLORS["teal"], width=2.6),
                marker=dict(size=9, symbol="circle"),
                connectgaps=False,
            )
        )

    # Trace 2 : Procédure de sélection automatique
    auto_sub = horizon_summary_df[horizon_summary_df["model_key"] == "auto_selection"].copy()
    if not auto_sub.empty:
        au_map = {int(r["Horizon"]): r for _, r in auto_sub.iterrows()}
        y_au = [float(au_map[h]["Ratio MAE vs Naïf"]) if (h in au_map and pd.notna(au_map[h]["Ratio MAE vs Naïf"])) else None for h in all_h]
        txt_au = [
            f"{y:.3f}" if y is not None else ""
            for y in y_au
        ]
        fig.add_trace(
            go.Scatter(
                x=x_labels,
                y=y_au,
                mode="lines+markers+text",
                name="Procédure de sélection automatique",
                text=txt_au,
                textposition="bottom center",
                textfont=dict(size=10.5, color=COLORS["amber"]),
                line=dict(color=COLORS["amber"], width=2.2, dash="dash"),
                marker=dict(size=8, symbol="diamond"),
                connectgaps=False,
            )
        )

    fig.add_hline(
        y=1.0,
        line_dash="dot",
        line_color=COLORS["coral"],
        annotation_text="Référence Naïf = 1,00 (< 1 = gain hors échantillon)",
        annotation_position="top right",
        annotation=dict(bgcolor="rgba(255,255,255,0.92)", borderpad=3, font=dict(size=10.5, color=COLORS["coral"])),
    )
    fig.update_layout(
        title=f"Performance multi-origines par horizon ({'mensuel' if frequency == 'MS' else 'annuel'})",
    )
    fig.update_xaxes(title_text="Horizon évalué indépendamment")
    fig.update_yaxes(title_text="Ratio MAE agrégé vs Naïf (< 1 = meilleur)")
    return apply_plotly_theme(
        fig,
        height=390,
        subtitle="Chaque horizon H est évalué sur ses propres origines glissantes (aucun transfert depuis 12 mois)",
    )


def plot_multi_period_model_comparison(
    per_model_summary_df: pd.DataFrame,
    viewed_model_key: str,
    best_model_key: str,
    horizon: int,
    frequency: str = "MS",
) -> go.Figure:
    """
    Compare tous les modèles fixes ET la procédure de sélection automatique sur les mêmes
    fenêtres rolling-origin à l'horizon exact `horizon`.
    """
    fig = go.Figure()
    if per_model_summary_df is None or per_model_summary_df.empty or "Ratio MAE vs Naïf" not in per_model_summary_df.columns:
        return apply_plotly_theme(fig, height=340)

    df_plot = per_model_summary_df.dropna(subset=["Ratio MAE vs Naïf"]).sort_values("Ratio MAE vs Naïf", ascending=False).copy()
    if df_plot.empty:
        return apply_plotly_theme(fig, height=340)

    colors_bar: list[str] = []
    labels_y: list[str] = []
    for _, row in df_plot.iterrows():
        mk = str(row["model_key"])
        val = float(row["Ratio MAE vs Naïf"])
        lbl = str(row["Modèle"])
        if mk == "auto_selection":
            colors_bar.append(COLORS["plum"])
            labels_y.append("★ " + lbl)
        elif mk == viewed_model_key:
            colors_bar.append(COLORS["teal"])
            labels_y.append(lbl + (" (consulté · retenu)" if mk == best_model_key else " (consulté)"))
        elif val < 1.0:
            colors_bar.append(COLORS["steel"])
            labels_y.append(lbl)
        else:
            colors_bar.append(COLORS["amber"])
            labels_y.append(lbl)

    fig.add_trace(
        go.Bar(
            y=labels_y,
            x=df_plot["Ratio MAE vs Naïf"],
            orientation="h",
            marker_color=colors_bar,
            text=[
                f"{float(r['Ratio MAE vs Naïf']):.3f} ({r['Victoires vs Naïf']})"
                for _, r in df_plot.iterrows()
            ],
            textposition="outside",
            textfont=dict(color=COLORS["navy"], size=11),
            cliponaxis=False,
        )
    )
    fig.add_vline(
        x=1.0,
        line_dash="dash",
        line_color=COLORS["coral"],
        annotation_text="Naïf = 1,00",
        annotation_position="top right",
        annotation=dict(bgcolor="rgba(255,255,255,0.92)", borderpad=3, font=dict(size=10.5, color=COLORS["coral"])),
    )
    xmax = float(df_plot["Ratio MAE vs Naïf"].max())
    unit_h = "mois" if frequency == "MS" else "an(s)"
    fig.update_xaxes(
        title_text="Ratio MAE agrégé vs Naïf (erreurs absolues non arrondies sur dates identiques)",
        range=[0, max(1.25, xmax * 1.24)],
    )
    fig.update_layout(
        showlegend=False,
        title=f"Modèles fixes vs Sélection automatique — Horizon {horizon} {unit_h}",
    )
    return apply_plotly_theme(fig, height=max(330, 44 * len(df_plot) + 115))
