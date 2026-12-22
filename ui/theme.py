"""
Design System centralisé — Mobility Insights Casablanca–Settat.

Centralise tous les tokens visuels (couleurs, modes de transport, statuts de fiabilité,
palettes séquentielles/divergentes/catégorielles, typographie, espacements et rayons)
et injecte la feuille de style `assets/styles.css`.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parents[1]
STYLES_PATH = BASE_DIR / "assets" / "styles.css"

COLORS = {
    "navy": "#173748",
    "navy_soft": "#254D60",
    "teal": "#246A83",
    "teal_hover": "#1D566B",
    "teal_soft": "#EAF3F6",
    "secondary": "#48A6A6",
    "secondary_soft": "#E8F4F3",
    "amber": "#D69E36",
    "amber_soft": "#FFF8E9",
    "amber_border": "#EED9A9",
    "canvas": "#F5F8FA",
    "surface": "#FFFFFF",
    "surface_subtle": "#F8FAFC",
    "ink": "#203643",
    "muted": "#536B78",
    "border": "#DEE7EC",
    "border_strong": "#C3D0D8",
    "error": "#C2553E",
    "coral": "#C2553E",
    "success": "#2F7D68",
    "emerald": "#2F7D68",
    "steel": "#6B7FA3",
    "plum": "#9A789A",
    "slate": "#607887",
    "slate_light": "#8295A1",
    "grid": "#E8EEF2",
}

# Alias de compatibilité ascendante avec les modules existants
THEME = COLORS

# Couleurs sémantiques constantes pour chaque mode / segment sur toute l'application
MODE_COLORS = {
    "Tramway de Casablanca": "#0F766E",
    "Busway de Casablanca": "#2E8B57",
    "TCSP Combiné (Tramway + Busway)": "#0B534D",
    "Bus Urbain (M'dina Bus / Casabus)": "#236B8E",
    "Taxis de Casablanca": "#B87D14",
    "Train TNR Casa–Settat": "#C97A1D",
    "Train Régional ONCF (Gares)": "#A85E1B",
    "Autoroutes A3–A31": "#C2553E",
    "Trafic Routier Régional (Postes)": "#9B4431",
    "Train National ONCF (Benchmark)": "#5B6F7D",
    "Autoroutes Nationales ADM (Benchmark)": "#7D919E",
    "Parc Automobile & Immatriculations": "#2D5A82",
    "Réseau Routier Classé": "#4E6A82",
    "Sécurité Routière": "#B93D28",
    "Contexte Démographique (RGPH)": "#26633D",
    "Contexte Économique & IPC": "#6D5499",
}

STATUS_COLORS = {
    "Réelle officielle": "#0F766E",
    "Calculée sur données réelles": "#2E8B57",
    "Mixte (bilan réel + désagrégation)": "#236B8E",
    "Interpolée (intercensitaire / série)": "#C97A1D",
    "Estimée par modèle calibré": "#C2553E",
    "Non renseigné": "#7D919E",
}

PALETTE_CATEGORICAL = [
    "#246A83",
    "#48A6A6",
    "#D69E36",
    "#6B7FA3",
    "#9A789A",
    "#2F7D68",
    "#C2553E",
    "#173748",
    "#B7791F",
    "#49657A",
]

PALETTE_SEQUENTIAL = ["#E7F4F2", "#99D5CE", "#43A89E", "#0F766E", "#132F3E"]
PALETTE_DIVERGING = [[0.0, "#C2553E"], [0.5, "#F8FAFC"], [1.0, "#0F766E"]]

TYPOGRAPHY = {
    "font_family": "DM Sans, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif",
    "title_size": 15,
    "axis_title_size": 12,
    "tick_size": 11,
    "legend_size": 11,
}

SPACING = {"xs": 4, "sm": 8, "md": 16, "lg": 24, "xl": 32}
RADIUS = {"sm": 6, "md": 10, "lg": 12}


@st.cache_data(show_spinner=False, max_entries=2)
def _read_css_file(path_str: str, mtime_ns: int, size_bytes: int) -> str:
    _ = (mtime_ns, size_bytes)
    p = Path(path_str)
    return p.read_text(encoding="utf-8") if p.exists() else ""


def inject_global_styles() -> None:
    """Injecte une seule fois la feuille de style centralisée (invalidation auto si modifiée, MI-058)."""
    if not STYLES_PATH.exists():
        return
    st_info = STYLES_PATH.stat()
    css = _read_css_file(str(STYLES_PATH), st_info.st_mtime_ns, st_info.st_size)
    if css:
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
