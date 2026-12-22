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

from ui.data_context import FAMILIES_ORDER, PROVENANCE_FILTER_LABELS, STATUS_LABELS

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


def _safe_year_bounds(df: pd.DataFrame) -> tuple[int, int] | None:
    """Extrait des bornes d'années valides sans lever d'exception sur un CSV vide ou invalide (MI-055)."""
    if df is None or df.empty or "Annee" not in df.columns:
        return None
    years = pd.to_numeric(df["Annee"], errors="coerce").dropna()
    if years.empty:
        return None
    return int(years.min()), int(years.max())


def get_period_presets(min_year: int, max_year: int) -> dict[str, tuple[int, int]]:
    def _clamp(lo: int, hi: int) -> tuple[int, int]:
        c_lo = max(min_year, min(lo, max_year))
        c_hi = max(c_lo, min(hi, max_year))
        return (c_lo, c_hi)

    presets: dict[str, tuple[int, int]] = {
        f"Toute la base ({min_year}–{max_year})": (min_year, max_year),
    }
    if min_year < max_year:
        presets[f"Ère TCSP & mobilité moderne (2012–{max_year})"] = _clamp(2012, max_year)
        presets[f"Période récente & multimodalité (2019–{max_year})"] = _clamp(2019, max_year)
        presets["Focus quinquennal (2021–2025)"] = _clamp(2021, 2025)
        presets["Historique long terme (1960–2011)"] = _clamp(1960, 2011)
    return presets


_FILTER_FIELDS = (
    "period_preset",
    "year_range",
    "families",
    "modes",
    "zones",
    "statuses",
    "months",
    "exclude_national",
)


def _persist_key(field: str) -> str:
    """Clé persistante indépendante du cycle de vie des widgets Streamlit (MI-059)."""
    return f"_gf_{field}"


def _widget_key(field: str) -> str:
    return f"mi_{field}"


def init_filter_state(df: pd.DataFrame) -> None:
    """Initialise les clés persistantes de filtres globaux dans st.session_state (MI-055, MI-059)."""
    bounds = _safe_year_bounds(df)
    if bounds is None:
        return
    min_y, max_y = bounds
    presets = get_period_presets(min_y, max_y)
    default_preset = next(iter(presets.keys()))

    defaults: dict[str, Any] = {
        "period_preset": default_preset,
        "year_range": (min_y, max_y),
        "families": [],
        "modes": [],
        "zones": [],
        "statuses": [],
        "months": [],
        "exclude_national": False,
    }
    for field, default_val in defaults.items():
        pkey = _persist_key(field)
        wkey = _widget_key(field)
        if pkey not in st.session_state:
            # Si un appelant externe/test a déjà initialisé mi_*, l'adopter dans _gf_*
            st.session_state[pkey] = st.session_state.get(wkey, default_val)

    # Borner year_range aux limites courantes du dataset (MI-055)
    cur_yr = st.session_state.get(_persist_key("year_range"), (min_y, max_y))
    if isinstance(cur_yr, (tuple, list)) and len(cur_yr) == 2:
        y0 = max(min_y, min(int(cur_yr[0]), max_y))
        y1 = max(y0, min(int(cur_yr[1]), max_y))
        st.session_state[_persist_key("year_range")] = (y0, y1)
    else:
        st.session_state[_persist_key("year_range")] = (min_y, max_y)

    if st.session_state.get(_persist_key("period_preset")) not in presets:
        st.session_state[_persist_key("period_preset")] = default_preset


def reset_global_filters(df: pd.DataFrame) -> None:
    """Réinitialise tous les filtres globaux (persistants et widgets) aux valeurs complètes du dataset."""
    bounds = _safe_year_bounds(df)
    if bounds is None:
        return
    min_y, max_y = bounds
    presets = get_period_presets(min_y, max_y)
    default_preset = next(iter(presets.keys()))
    values = {
        "period_preset": default_preset,
        "year_range": (min_y, max_y),
        "families": [],
        "modes": [],
        "zones": [],
        "statuses": [],
        "months": [],
        "exclude_national": False,
    }
    for field, val in values.items():
        st.session_state[_persist_key(field)] = val
        st.session_state[_widget_key(field)] = val


def _sync_widget_to_persist(field: str) -> None:
    wkey = _widget_key(field)
    if wkey in st.session_state:
        st.session_state[_persist_key(field)] = st.session_state[wkey]


def _on_preset_change(presets: dict[str, tuple[int, int]]) -> None:
    chosen = st.session_state.get(_widget_key("period_preset"))
    if chosen in presets:
        st.session_state[_persist_key("period_preset")] = chosen
        st.session_state[_persist_key("year_range")] = presets[chosen]
        st.session_state[_widget_key("year_range")] = presets[chosen]


def _read_filter_value(field: str, fallback: Any) -> Any:
    pkey = _persist_key(field)
    wkey = _widget_key(field)
    if pkey in st.session_state:
        return st.session_state[pkey]
    return st.session_state.get(wkey, fallback)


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
    Applique les filtres globaux (issus de l'état persistant `_gf_*` ou passés explicitement).
    """
    if df is None or df.empty:
        return pd.DataFrame() if df is None else df.copy()

    yr = year_range if year_range is not None else _read_filter_value("year_range", None)
    fams = families if families is not None else _read_filter_value("families", [])
    mds = modes if modes is not None else _read_filter_value("modes", [])
    zns = zones if zones is not None else _read_filter_value("zones", [])
    sts = statuses if statuses is not None else _read_filter_value("statuses", [])
    mths = months if months is not None else _read_filter_value("months", [])
    excl_nat = exclude_national if exclude_national is not None else _read_filter_value("exclude_national", False)

    out = df.copy()
    if yr is not None and "Annee" in out.columns:
        out = out[out["Annee"].between(yr[0], yr[1])]
    if fams and "Famille" in out.columns:
        out = out[out["Famille"].isin(fams)]
    if mds and "Mode" in out.columns:
        out = out[out["Mode"].isin(mds)]
    if zns and "Zone" in out.columns:
        out = out[out["Zone"].isin(zns)]
    if sts and "Statut_Label" in out.columns:
        out = out[out["Statut_Label"].isin(sts)]
    if mths and "Mois" in out.columns:
        out = out[out["Mois"].isin(mths)]
    if excl_nat and "Est_Benchmark_National" in out.columns:
        out = out[~out["Est_Benchmark_National"]]
    return out


def render_sidebar_global_filters(df: pd.DataFrame, show_filters: bool = True) -> pd.DataFrame:
    """Affiche les filtres globaux persistants dans la sidebar sous la navigation (MI-055, MI-059)."""
    bounds = _safe_year_bounds(df)
    if bounds is None:
        st.sidebar.warning("Aucune année exploitable dans le jeu de données.")
        return pd.DataFrame() if df is None else df.iloc[0:0].copy()

    init_filter_state(df)
    min_y, max_y = bounds

    if not show_filters:
        st.sidebar.divider()
        st.sidebar.markdown(
            f"""
            <div class="mi-sidebar-local-note">
                <strong>Filtres locaux actifs</strong><br/>
                Cette page dispose de ses propres paramètres dédiés et n'utilise pas les filtres globaux de la barre latérale.
            </div>
            <div class="mi-sidebar-stats-box">
                <div class="mi-sidebar-stats-val">{len(df):,}</div>
                <div class="mi-sidebar-stats-sub">observations consolidées · {min_y}–{max_y}</div>
            </div>
            """.replace(",", " "),
            unsafe_allow_html=True,
        )
        return apply_global_filters(df)

    # Réhydrater les clés widgets depuis l'état persistant _gf_* (survit au passage par pages sans filtres, MI-059)
    for field in _FILTER_FIELDS:
        wkey = _widget_key(field)
        pkey = _persist_key(field)
        if wkey not in st.session_state and pkey in st.session_state:
            st.session_state[wkey] = st.session_state[pkey]

    st.sidebar.divider()
    st.sidebar.markdown('<div class="mi-sidebar-section-label">Filtres globaux</div>', unsafe_allow_html=True)

    presets = get_period_presets(min_y, max_y)
    if st.session_state.get("mi_period_preset") not in presets:
        st.session_state["mi_period_preset"] = next(iter(presets.keys()))
    st.sidebar.selectbox(
        "Période rapide",
        options=list(presets.keys()),
        key="mi_period_preset",
        on_change=_on_preset_change,
        args=(presets,),
    )

    # MI-055 : éviter StreamlitInvalidMinMaxError si min_y == max_y (jeu de données mono-année)
    if min_y < max_y:
        cur_w_yr = st.session_state.get("mi_year_range", (min_y, max_y))
        y0 = max(min_y, min(int(cur_w_yr[0]), max_y))
        y1 = max(y0, min(int(cur_w_yr[1]), max_y))
        st.session_state["mi_year_range"] = (y0, y1)
        st.sidebar.slider(
            "Plage d'années",
            min_value=min_y,
            max_value=max_y,
            key="mi_year_range",
            on_change=_sync_widget_to_persist,
            args=("year_range",),
        )
        st.session_state[_persist_key("year_range")] = st.session_state["mi_year_range"]
    else:
        st.session_state[_persist_key("year_range")] = (min_y, max_y)
        st.sidebar.caption(f"Année unique disponible : **{min_y}**")

    families_available = [f for f in FAMILIES_ORDER if f in df["Famille"].unique()]
    st.session_state["mi_families"] = [f for f in st.session_state.get("mi_families", []) if f in families_available]
    st.sidebar.multiselect(
        "Famille analytique",
        options=families_available,
        placeholder=f"Toutes ({len(families_available)})",
        key="mi_families",
        on_change=_sync_widget_to_persist,
        args=("families",),
    )
    st.session_state[_persist_key("families")] = list(st.session_state["mi_families"])

    scope_modes = df[df["Famille"].isin(st.session_state["mi_families"])] if st.session_state["mi_families"] else df
    modes_available = sorted(scope_modes["Mode"].dropna().unique().tolist())
    st.session_state["mi_modes"] = [m for m in st.session_state.get("mi_modes", []) if m in modes_available]
    st.sidebar.multiselect(
        "Mode / Segment",
        options=modes_available,
        placeholder=f"Tous ({len(modes_available)})",
        key="mi_modes",
        on_change=_sync_widget_to_persist,
        args=("modes",),
    )
    st.session_state[_persist_key("modes")] = list(st.session_state["mi_modes"])

    scope_zones = scope_modes[scope_modes["Mode"].isin(st.session_state["mi_modes"])] if st.session_state["mi_modes"] else scope_modes
    zones_available = sorted(scope_zones["Zone"].dropna().astype(str).unique().tolist())
    st.session_state["mi_zones"] = [z for z in st.session_state.get("mi_zones", []) if z in zones_available]
    st.sidebar.multiselect(
        "Territoire / Zone",
        options=zones_available,
        placeholder=f"Toutes ({len(zones_available)})",
        key="mi_zones",
        on_change=_sync_widget_to_persist,
        args=("zones",),
    )
    st.session_state[_persist_key("zones")] = list(st.session_state["mi_zones"])

    ordered_prov_labels = list(dict.fromkeys([*PROVENANCE_FILTER_LABELS.values(), *STATUS_LABELS.values()]))
    present_labels = set(df["Statut_Label"].dropna().unique())
    statuses_available = [s for s in ordered_prov_labels if s in present_labels]
    for extra_lbl in sorted(present_labels - set(statuses_available)):
        statuses_available.append(extra_lbl)
    st.session_state["mi_statuses"] = [s for s in st.session_state.get("mi_statuses", []) if s in statuses_available]
    st.sidebar.multiselect(
        "Fiabilité des données",
        options=statuses_available,
        placeholder=f"Tous ({len(statuses_available)})",
        key="mi_statuses",
        on_change=_sync_widget_to_persist,
        args=("statuses",),
    )
    st.session_state[_persist_key("statuses")] = list(st.session_state["mi_statuses"])

    st.sidebar.checkbox(
        "Exclure les benchmarks nationaux (ONCF / ADM)",
        key="mi_exclude_national",
        on_change=_sync_widget_to_persist,
        args=("exclude_national",),
        help="Contrôle unique : désactive Train National ONCF et Autoroutes Nationales ADM sur toutes les pages filtrées.",
    )
    st.session_state[_persist_key("exclude_national")] = bool(st.session_state["mi_exclude_national"])

    with st.sidebar.expander("Options calendrier (mois)", expanded=False):
        months_avail = sorted(df["Mois"].dropna().astype(int).unique().tolist()) if "Mois" in df.columns else []
        st.session_state["mi_months"] = [m for m in st.session_state.get("mi_months", []) if m in months_avail]
        st.multiselect(
            "Mois",
            options=months_avail,
            format_func=lambda m: MONTH_LABELS.get(m, str(m)),
            placeholder="12 mois",
            key="mi_months",
            on_change=_sync_widget_to_persist,
            args=("months",),
        )
        st.session_state[_persist_key("months")] = list(st.session_state["mi_months"])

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
    bounds = _safe_year_bounds(df)
    if bounds is None:
        return ["Années : non disponibles"]
    min_y, max_y = bounds
    yr = _read_filter_value("year_range", (min_y, max_y))
    parts = [f"Années : {yr[0]}–{yr[1]}"]
    fams = _read_filter_value("families", [])
    if fams:
        parts.append(f"Familles : {len(fams)}")
    m_list = _read_filter_value("modes", [])
    if m_list:
        parts.append("Modes : " + (", ".join(m_list[:2]) + ("…" if len(m_list) > 2 else "")))
    z_list = _read_filter_value("zones", [])
    if z_list:
        parts.append("Territoires : " + (", ".join(z_list[:2]) + ("…" if len(z_list) > 2 else "")))
    sts = _read_filter_value("statuses", [])
    if sts:
        parts.append(f"Statuts : {len(sts)}")
    mths = _read_filter_value("months", [])
    if mths:
        parts.append(f"Mois : {len(mths)}")
    if _read_filter_value("exclude_national", False):
        parts.append("Hors benchmarks nationaux")
    return parts


def has_active_filters(df: pd.DataFrame) -> bool:
    """Indique si au moins un filtre global diffère de l'état par défaut (base complète)."""
    bounds = _safe_year_bounds(df)
    if bounds is None:
        return False
    min_y, max_y = bounds
    yr = _read_filter_value("year_range", (min_y, max_y))
    if yr is not None and tuple(yr) != (min_y, max_y):
        return True
    for field in ("families", "modes", "zones", "statuses", "months"):
        if _read_filter_value(field, []):
            return True
    if _read_filter_value("exclude_national", False):
        return True
    return False


def render_active_filters_bar(df: pd.DataFrame, filtered_df: pd.DataFrame) -> None:
    """Affiche un bandeau léger résumant les filtres globaux uniquement lorsqu'un filtre est actif."""
    if not has_active_filters(df):
        return
    summary_items = get_active_filter_summary(df)
    pills = " · ".join(f"<span>{html.escape(item)}</span>" for item in summary_items)
    st.html(
        f"""
        <div class="mi-active-filters">
            <strong>Filtres actifs :</strong> {pills}
            &nbsp;|&nbsp; <strong>{len(filtered_df):,}</strong> obs. retenues
        </div>
        """.replace(",", " ")
    )
