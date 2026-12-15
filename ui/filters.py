"""
Système unifié de filtres globaux (persistants via st.session_state) et contextuels.

Garantit :
  - Persistance des filtres globaux compatibles entre pages multipages
  - Séparation visuelle nette entre navigation et filtres dans la barre latérale
  - Presets rapides, bouton de réinitialisation et résumé compact des filtres actifs
  - Exactitude identique des calculs pour toute sélection donnée.
"""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import streamlit as st

from ui.data_context import FAMILIES_ORDER, STATUS_LABELS

MONTH_LABELS = {
    1: "Janvier",
    2: "Février",
    3: "Mars",
    4: "Avril",
    5: "Mai",
    6: "Juin",
    7: "Juillet",
    8: "Août",
    9: "Septembre",
    10: "Octobre",
    11: "Novembre",
    12: "Décembre",
}


def get_period_presets(min_year: int, max_year: int) -> dict[str, tuple[int, int]]:
    return {
        f"Toute la base ({min_year}–{max_year})": (min_year, max_year),
        f"Ère TCSP & mobilité moderne (2012–{max_year})": (max(2012, min_year), max_year),
        f"Période récente & multimodalité (2019–{max_year})": (max(2019, min_year), max_year),
        "Focus quinquennal (2021–2025)": (max(2021, min_year), min(2025, max_year)),
        "Historique long terme (1960–2011)": (min_year, min(2011, max_year)),
    }


def init_filter_state(df: pd.DataFrame) -> None:
    """Initialise les clés de filtres globaux dans st.session_state une seule fois."""
    min_y = int(df["Annee"].dropna().min())
    max_y = int(df["Annee"].dropna().max())
    presets = get_period_presets(min_y, max_y)
    default_preset = next(iter(presets.keys()))

    defaults: dict[str, Any] = {
        "mi_period_preset": default_preset,
        "mi_year_range": (min_y, max_y),
        "mi_families": [],
        "mi_modes": [],
        "mi_zones": [],
        "mi_statuses": [],
        "mi_months": [],
        "mi_exclude_national": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def reset_global_filters(df: pd.DataFrame) -> None:
    """Réinitialise tous les filtres globaux aux valeurs complètes du dataset."""
    min_y = int(df["Annee"].dropna().min())
    max_y = int(df["Annee"].dropna().max())
    presets = get_period_presets(min_y, max_y)
    st.session_state["mi_period_preset"] = next(iter(presets.keys()))
    st.session_state["mi_year_range"] = (min_y, max_y)
    st.session_state["mi_families"] = []
    st.session_state["mi_modes"] = []
    st.session_state["mi_zones"] = []
    st.session_state["mi_statuses"] = []
    st.session_state["mi_months"] = []
    st.session_state["mi_exclude_national"] = False


def _on_preset_change(presets: dict[str, tuple[int, int]]) -> None:
    chosen = st.session_state.get("mi_period_preset")
    if chosen in presets:
        st.session_state["mi_year_range"] = presets[chosen]


def apply_global_filters(
    df: pd.DataFrame,
    year_range: tuple[int, int] | None = None,
    families: list[str] | None = None,
    modes: list[str] | None = None,
    zones: list[str] | None = None,
    statuses: list[str] | None = None,
    months: list[int] | None = None,
    exclude_national: bool | None = None,
) -> pd.DataFrame:
    """
    Applique les filtres globaux (issus de session_state ou passés explicitement pour les tests).
    Reproduit fidèlement la logique analytique originale.
    """
    yr = year_range if year_range is not None else st.session_state.get("mi_year_range")
    fams = families if families is not None else st.session_state.get("mi_families", [])
    mds = modes if modes is not None else st.session_state.get("mi_modes", [])
    zns = zones if zones is not None else st.session_state.get("mi_zones", [])
    sts = statuses if statuses is not None else st.session_state.get("mi_statuses", [])
    mths = months if months is not None else st.session_state.get("mi_months", [])
    excl_nat = exclude_national if exclude_national is not None else st.session_state.get("mi_exclude_national", False)

    out = df.copy()
    if yr is not None:
        out = out[out["Annee"].between(yr[0], yr[1])]
    if fams:
        out = out[out["Famille"].isin(fams)]
    if mds:
        out = out[out["Mode"].isin(mds)]
    if zns:
        out = out[out["Zone"].isin(zns)]
    if sts:
        out = out[out["Statut_Label"].isin(sts)]
    if mths and "Mois" in out.columns:
        out = out[out["Mois"].isin(mths)]
    if excl_nat and "Est_Benchmark_National" in out.columns:
        out = out[~out["Est_Benchmark_National"]]
    return out


def render_sidebar_global_filters(df: pd.DataFrame, show_filters: bool = True) -> pd.DataFrame:
    """Affiche les filtres globaux persistants dans la sidebar sous la navigation."""
    init_filter_state(df)
    min_y = int(df["Annee"].dropna().min())
    max_y = int(df["Annee"].dropna().max())

    if not show_filters:
        st.sidebar.divider()
        st.sidebar.markdown(
            f"""
            <div class="mi-sidebar-stats-box">
                <div class="mi-sidebar-stats-val">{len(df):,}</div>
                <div class="mi-sidebar-stats-sub">observations consolidées · {min_y}–{max_y}</div>
            </div>
            """.replace(",", " "),
            unsafe_allow_html=True,
        )
        return apply_global_filters(df)

    st.sidebar.divider()
    st.sidebar.markdown('<div class="mi-sidebar-section-label">Filtres globaux</div>', unsafe_allow_html=True)

    presets = get_period_presets(min_y, max_y)
    st.sidebar.selectbox(
        "Période rapide",
        options=list(presets.keys()),
        key="mi_period_preset",
        on_change=_on_preset_change,
        args=(presets,),
    )

    st.sidebar.slider(
        "Plage d'années",
        min_value=min_y,
        max_value=max_y,
        key="mi_year_range",
    )

    families_available = [f for f in FAMILIES_ORDER if f in df["Famille"].unique()]
    st.sidebar.multiselect(
        "Famille analytique",
        options=families_available,
        placeholder=f"Toutes ({len(families_available)})",
        key="mi_families",
    )

    scope_modes = df[df["Famille"].isin(st.session_state["mi_families"])] if st.session_state["mi_families"] else df
    modes_available = sorted(scope_modes["Mode"].dropna().unique().tolist())
    # Nettoyer d'anciennes sélections si la famille a changé
    st.session_state["mi_modes"] = [m for m in st.session_state["mi_modes"] if m in modes_available]
    st.sidebar.multiselect(
        "Mode / Segment",
        options=modes_available,
        placeholder=f"Tous ({len(modes_available)})",
        key="mi_modes",
    )

    scope_zones = scope_modes[scope_modes["Mode"].isin(st.session_state["mi_modes"])] if st.session_state["mi_modes"] else scope_modes
    zones_available = sorted(scope_zones["Zone"].dropna().astype(str).unique().tolist())
    st.session_state["mi_zones"] = [z for z in st.session_state["mi_zones"] if z in zones_available]
    st.sidebar.multiselect(
        "Territoire / Zone",
        options=zones_available,
        placeholder=f"Toutes ({len(zones_available)})",
        key="mi_zones",
    )

    statuses_available = [s for s in STATUS_LABELS.values() if s in df["Statut_Label"].unique()]
    st.sidebar.multiselect(
        "Fiabilité des données",
        options=statuses_available,
        placeholder=f"Tous ({len(statuses_available)})",
        key="mi_statuses",
    )

    with st.sidebar.expander("Options calendrier & cadrage", expanded=False):
        months_avail = sorted(df["Mois"].dropna().astype(int).unique().tolist()) if "Mois" in df.columns else []
        st.multiselect(
            "Mois",
            options=months_avail,
            format_func=lambda m: MONTH_LABELS.get(m, str(m)),
            placeholder="12 mois",
            key="mi_months",
        )
        st.checkbox(
            "Exclure les benchmarks nationaux (Maroc)",
            key="mi_exclude_national",
        )

    st.sidebar.button(
        "Réinitialiser les filtres",
        key="mi_reset_btn",
        on_click=reset_global_filters,
        args=(df,),
    )

    filtered = apply_global_filters(df)
    st.sidebar.markdown(
        f"""
        <div class="mi-sidebar-stats-box">
            <div class="mi-sidebar-stats-val">{len(filtered):,} / {len(df):,}</div>
            <div class="mi-sidebar-stats-sub">
                {int(filtered['Annee'].nunique()) if not filtered.empty else 0} an(s) ·
                {int(filtered['Mode'].nunique()) if not filtered.empty else 0} segment(s) ·
                {int(filtered['Zone'].nunique()) if not filtered.empty else 0} zone(s)
            </div>
        </div>
        """.replace(",", " "),
        unsafe_allow_html=True,
    )
    return filtered


def get_active_filter_summary(df: pd.DataFrame) -> list[str]:
    """Construit une liste concise des filtres globaux actuellement actifs."""
    min_y = int(df["Annee"].dropna().min())
    max_y = int(df["Annee"].dropna().max())
    yr = st.session_state.get("mi_year_range", (min_y, max_y))
    parts = [f"Années : {yr[0]}–{yr[1]}"]
    if st.session_state.get("mi_families"):
        parts.append(f"Familles : {len(st.session_state['mi_families'])}")
    if st.session_state.get("mi_modes"):
        m_list = st.session_state["mi_modes"]
        parts.append("Modes : " + (", ".join(m_list[:2]) + ("…" if len(m_list) > 2 else "")))
    if st.session_state.get("mi_zones"):
        z_list = st.session_state["mi_zones"]
        parts.append("Territoires : " + (", ".join(z_list[:2]) + ("…" if len(z_list) > 2 else "")))
    if st.session_state.get("mi_statuses"):
        parts.append(f"Statuts : {len(st.session_state['mi_statuses'])}")
    if st.session_state.get("mi_months"):
        parts.append(f"Mois : {len(st.session_state['mi_months'])}")
    if st.session_state.get("mi_exclude_national"):
        parts.append("Hors benchmarks nationaux")
    return parts


def render_active_filters_bar(df: pd.DataFrame, filtered_df: pd.DataFrame) -> None:
    """Affiche un bandeau léger résumant les filtres globaux appliqués à la page courante."""
    summary_items = get_active_filter_summary(df)
    pills = " · ".join(f"<span>{html.escape(item)}</span>" for item in summary_items)
    st.html(
        f"""
        <div class="mi-active-filters">
            <strong>Périmètre actif :</strong> {pills}
            &nbsp;|&nbsp; <strong>{len(filtered_df):,}</strong> obs. retenues
        </div>
        """.replace(",", " ")
    )
