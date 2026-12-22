

from __future__ import annotations

from pathlib import Path

import streamlit as st

from ui.data_context import DATA_FILE, load_mobility_dataset
from ui.filters import render_sidebar_global_filters
from ui.navigation import build_navigation_map, get_page_spec_by_url
from ui.theme import inject_global_styles

LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo_sidebar.svg"

st.set_page_config(
    page_title="Mobility Insights | Casablanca–Settat",
    page_icon=":material/commute:",
    layout="wide",
    initial_sidebar_state="auto",
)

inject_global_styles()

if not DATA_FILE.exists():
    st.error(
        f"Fichier CSV introuvable : placez `{DATA_FILE.name}` dans le répertoire racine de l'application."
    )
    st.stop()

try:
    df_full = load_mobility_dataset(str(DATA_FILE))
except Exception as error:
    st.error(f"Impossible de charger le dataset principal : {error}")
    st.stop()

valid_years = df_full["Annee"].dropna() if (not df_full.empty and "Annee" in df_full.columns) else None
if df_full.empty or valid_years is None or valid_years.empty:
    st.warning("Le fichier de données chargé ne contient aucune observation temporelle exploitable.")
    st.stop()

min_y = int(valid_years.min())
max_y = int(valid_years.max())
year_span_label = f"{min_y}" if min_y == max_y else f"{min_y}–{max_y}"

# Identité institutionnelle en haut de la barre latérale via st.logo() (au-dessus de la navigation)
if LOGO_PATH.exists():
    try:
        st.logo(str(LOGO_PATH), size="large")
    except TypeError:
        st.logo(str(LOGO_PATH))

# Navigation groupée par catégories métier (8 pages fonctionnelles 01 à 08, 100 % visibles)
nav_map = build_navigation_map()
active_page = st.navigation(nav_map, position="sidebar")

active_spec = get_page_spec_by_url(active_page.url_path)

# Filtres globaux persistants affichés uniquement sur les pages concernées
filtered_df = render_sidebar_global_filters(
    df_full,
    show_filters=active_spec.uses_global_filters,
)

# Partage en session pour exécution paresseuse de la seule page sélectionnée
st.session_state["_mi_full_df"] = df_full
st.session_state["_mi_filtered_df"] = filtered_df

# AUD-048 : rendre visibles à l'utilisateur toutes quarantaines, coercitions textuelles et valeurs non finies
val_report = df_full.attrs.get("validation_report", {})
if isinstance(val_report, dict):
    has_ingestion_issues = any(
        int(val_report.get(k, 0) or 0) > 0
        for k in (
            "quarantined_invalid_date",
            "quarantined_null_key",
            "coerced_invalid_numeric_cells",
            "non_finite_numeric_cells",
            "overflow_numeric_cells",
            "non_canonical_day_dates",
        )
    )
    missing_opt = val_report.get("missing_optional_columns", []) or []
    if has_ingestion_issues or missing_opt:
        summary_parts = []
        if val_report.get("quarantined_invalid_date", 0):
            summary_parts.append(f"dates invalides écartées : {val_report['quarantined_invalid_date']}")
        if val_report.get("quarantined_null_key", 0):
            summary_parts.append(f"clés nulles écartées : {val_report['quarantined_null_key']}")
        if val_report.get("coerced_invalid_numeric_cells", 0):
            summary_parts.append(f"valeurs non numériques neutralisées : {val_report['coerced_invalid_numeric_cells']}")
        if val_report.get("non_finite_numeric_cells", 0):
            summary_parts.append(f"infinités neutralisées : {val_report['non_finite_numeric_cells']}")
        if val_report.get("overflow_numeric_cells", 0):
            summary_parts.append(f"débordements (>1e15) neutralisés : {val_report['overflow_numeric_cells']}")
        if missing_opt:
            summary_parts.append(f"colonnes optionnelles absentes : {len(missing_opt)}")
        detail_lines = " ".join(val_report.get("warnings", []))
        st.warning(
            "Contrôle d'intégrité à l'ingestion — "
            + " · ".join(summary_parts)
            + (f". {detail_lines}" if detail_lines else "")
        )

active_page.run()
