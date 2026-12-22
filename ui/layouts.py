"""Helpers de mise en page partagés entre les pages multipages."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ui.components import empty_state, page_footer, page_header
from ui.data_context import load_mobility_dataset
from ui.filters import apply_global_filters, init_filter_state, render_active_filters_bar


def get_shared_frames() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Récupère `(df_full, filtered_df)` préparés par `app.py` (ou les charge à la demande)."""
    df_full = st.session_state.get("_mi_full_df")
    if df_full is None:
        df_full = load_mobility_dataset()
        init_filter_state(df_full)
    filtered_df = st.session_state.get("_mi_filtered_df")
    if filtered_df is None:
        filtered_df = apply_global_filters(df_full)
    return df_full, filtered_df


def compute_header_stats(frame: pd.DataFrame) -> dict[str, object]:
    if frame is None or frame.empty:
        return {"period_str": "—", "n_obs": 0, "anchored_pct": 0.0}
    min_y = int(frame["Annee"].dropna().min())
    max_y = int(frame["Annee"].dropna().max())
    st_raw = frame["Statut_Donnee"].fillna("").astype(str).str.strip()
    anchored = float(
        st_raw.isin(["Reelle_Officielle", "Calculee_Donnees_Reelles", "Mixte_Reelle_Estimee"]).mean() * 100.0
    )
    return {
        "period_str": f"{min_y}–{max_y}",
        "n_obs": int(len(frame)),
        "anchored_pct": round(anchored, 1),
    }


def render_standard_page_shell(
    category: str,
    title: str,
    objective: str,
    show_active_filters: bool = True,
    require_non_empty: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """
    Affiche l'en-tête standardisé + barre des filtres actifs et vérifie l'état vide.
    Retourne `(df_full, filtered_df)` ou `None` si l'état vide doit interrompre la page.
    """
    df_full, filtered_df = get_shared_frames()
    stats = compute_header_stats(filtered_df if show_active_filters else df_full)
    page_header(
        category=category,
        title=title,
        objective=objective,
        period_str=str(stats["period_str"]),
        n_obs=int(stats["n_obs"]),
        official_anchored_pct=None,
    )
    if show_active_filters:
        render_active_filters_bar(df_full, filtered_df)
    if require_non_empty and filtered_df.empty:
        empty_state(
            "Aucune observation pour cette combinaison de filtres",
            "Élargissez la plage d'années ou cliquez sur « Réinitialiser les filtres » dans la barre latérale.",
        )
        page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)
        return None
    return df_full, filtered_df
