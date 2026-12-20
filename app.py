

from __future__ import annotations

import streamlit as st

from ui.data_context import DATA_FILE, load_mobility_dataset
from ui.filters import render_sidebar_global_filters
from ui.navigation import build_navigation_map, get_page_spec_by_url
from ui.theme import inject_global_styles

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

# Identité institutionnelle compacte en haut de la barre latérale
st.sidebar.markdown(
    f"""
    <div class="mi-sidebar-brand">
        <div class="mi-sidebar-brand-title">MOBILITY <span>INSIGHTS</span></div>
        <div class="mi-sidebar-brand-sub">Casablanca–Settat · {year_span_label}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Navigation groupée par catégories métier (14 pages fonctionnelles 01 à 14)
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

active_page.run()
