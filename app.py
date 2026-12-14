# ============================================================
# MOBILITY INSIGHTS — CASABLANCA–SETTAT
# Application Streamlit | Dataset complète : 1960–2026 (16 segments · 48 variables)
# ============================================================

from pathlib import Path
import html
import inspect

import pandas as pd
import streamlit as st
import plotly.express as px


# ============================================================
# 1. CONFIGURATION & NOMENCLATURES
# ============================================================

st.set_page_config(
    page_title="MOBILITY INSIGHTS | Casablanca–Settat",
    page_icon="🚆",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "mobilite_casa_settat_final.csv"

# Compatibilité descendante et ascendante Streamlit (width="stretch" vs use_container_width)
_PLOT_HAS_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters
_DF_HAS_WIDTH = "width" in inspect.signature(st.dataframe).parameters

# Libellés lisibles des 16 segments de la nouvelle dataset
MODE_NAMES = {
    "Tramway_Casa": "Tramway de Casablanca",
    "Busway_Casa": "Busway de Casablanca",
    "TCSP_Casa_Combine": "TCSP Combiné (Tramway + Busway)",
    "Bus_Casa": "Bus Urbain (M'dina Bus / Casabus)",
    "Taxi_Casa": "Taxis de Casablanca",
    "TNR_Casa_Settat": "Train TNR Casa–Settat",
    "Train_Regional_ONCF": "Train Régional ONCF (Gares)",
    "Autoroute_A3_A31": "Autoroutes A3–A31",
    "Trafic_Routier_Postes_Permanents": "Trafic Routier Régional (Postes)",
    "Train_National_ONCF": "Train National ONCF (Benchmark)",
    "Autoroutes_National_ADM": "Autoroutes Nationales ADM (Benchmark)",
    "Parc_Automobile": "Parc Automobile & Immatriculations",
    "Reseau_Routier_Terrestre": "Réseau Routier Classé",
    "Securite_Routiere": "Sécurité Routière",
    "Contexte_Demographique": "Contexte Démographique (RGPH)",
    "Contexte_Economique_IPC": "Contexte Économique & IPC",
}

# Regroupement analytique des 16 segments en 4 grandes familles
SEGMENT_FAMILIES = {
    "Tramway_Casa": "Mobilité & Réseaux Régionaux",
    "Busway_Casa": "Mobilité & Réseaux Régionaux",
    "TCSP_Casa_Combine": "Mobilité & Réseaux Régionaux",
    "Bus_Casa": "Mobilité & Réseaux Régionaux",
    "Taxi_Casa": "Mobilité & Réseaux Régionaux",
    "TNR_Casa_Settat": "Mobilité & Réseaux Régionaux",
    "Train_Regional_ONCF": "Mobilité & Réseaux Régionaux",
    "Autoroute_A3_A31": "Mobilité & Réseaux Régionaux",
    "Trafic_Routier_Postes_Permanents": "Mobilité & Réseaux Régionaux",
    "Train_National_ONCF": "Benchmarks Nationaux (Maroc)",
    "Autoroutes_National_ADM": "Benchmarks Nationaux (Maroc)",
    "Parc_Automobile": "Parc Auto, Routes & Sécurité",
    "Reseau_Routier_Terrestre": "Parc Auto, Routes & Sécurité",
    "Securite_Routiere": "Parc Auto, Routes & Sécurité",
    "Contexte_Demographique": "Contexte Démo & Économique",
    "Contexte_Economique_IPC": "Contexte Démo & Économique",
}

# Segments correspondant aux réseaux de transport et flux de déplacement
TRANSPORT_SEGMENTS = {
    "Tramway_Casa",
    "Busway_Casa",
    "TCSP_Casa_Combine",
    "Bus_Casa",
    "Taxi_Casa",
    "TNR_Casa_Settat",
    "Train_Regional_ONCF",
    "Autoroute_A3_A31",
    "Trafic_Routier_Postes_Permanents",
    "Train_National_ONCF",
    "Autoroutes_National_ADM",
}

NATIONAL_BENCHMARK_SEGMENTS = {
    "Train_National_ONCF",
    "Autoroutes_National_ADM",
}

NATIONAL_ZONES = {
    "Maroc (National)",
    "Morocco (National)",
    "Maroc (Réseau Routier National)",
}

MODE_TRANSPORT_LABELS = {
    "tramway": "Tramway",
    "busway": "Busway (BHNS)",
    "multimodal_tcsp": "TCSP Multimodal",
    "bus": "Autobus Urbain",
    "taxi": "Taxis (Petits & Grands)",
    "rail": "Ferroviaire (ONCF)",
    "highway": "Autoroutes",
    "road_traffic": "Comptages Routiers",
    "road_vehicles": "Parc Automobile",
    "road_infrastructure": "Infrastructure Routière",
    "road_safety": "Sécurité Routière",
    "demographics": "Démographie (RGPH)",
    "transport_economy": "Économie & IPC Transport",
}

STATUS_LABELS = {
    "Reelle_Officielle": "Réelle officielle",
    "Calculee_Donnees_Reelles": "Calculée sur données réelles",
    "Mixte_Reelle_Estimee": "Mixte (bilan réel + désagrégation)",
    "Interpolee": "Interpolée (intercensitaire / série)",
    "Estimee_Modele": "Estimée par modèle calibré",
}

OBS_TYPE_LABELS = {
    "Observation_Reelle": "Observation réelle directe",
    "Serie_Mensuelle_Reconstruite": "Série mensuelle reconstruite",
    "Contexte_Demographique": "Contexte démographique",
    "Contexte_Economique": "Contexte économique",
}

# Design tokens centralisés (palette harmonisée & contrastes WCAG AA/AAA)
THEME = {
    "navy": "#132F3E",
    "navy_soft": "#1B4154",
    "teal": "#0F766E",
    "teal_hover": "#0B5C56",
    "teal_soft": "#E6F4F1",
    "emerald": "#2E8B57",
    "steel": "#236B8E",
    "amber": "#C97A1D",
    "amber_soft": "#FDF5EA",
    "amber_border": "#EED2AE",
    "coral": "#C2553E",
    "plum": "#6D5499",
    "slate": "#5B6F7D",
    "slate_light": "#7D919E",
    "ink": "#1E3A47",
    "muted": "#4B646D",
    "border": "#D6E2DF",
    "border_strong": "#B8CCC7",
    "canvas": "#F4F7F6",
    "surface": "#FFFFFF",
    "surface_subtle": "#F8FBFA",
    "sidebar_bg": "#132F3E",
    "sidebar_surface": "rgba(255, 255, 255, 0.08)",
    "sidebar_border": "rgba(255, 255, 255, 0.16)",
    "sidebar_text": "#F1F7F6",
    "sidebar_muted": "#C2D8D5",
    "grid": "#E6EEEC",
}

MODE_COLORS = {
    "Tramway de Casablanca": THEME["teal"],
    "Busway de Casablanca": THEME["emerald"],
    "TCSP Combiné (Tramway + Busway)": "#0B534D",
    "Bus Urbain (M'dina Bus / Casabus)": THEME["steel"],
    "Taxis de Casablanca": "#B87D14",
    "Train TNR Casa–Settat": THEME["amber"],
    "Train Régional ONCF (Gares)": "#A85E1B",
    "Autoroutes A3–A31": THEME["coral"],
    "Trafic Routier Régional (Postes)": "#9B4431",
    "Train National ONCF (Benchmark)": THEME["slate"],
    "Autoroutes Nationales ADM (Benchmark)": THEME["slate_light"],
    "Parc Automobile & Immatriculations": "#2D5A82",
    "Réseau Routier Classé": "#4E6A82",
    "Sécurité Routière": "#B93D28",
    "Contexte Démographique (RGPH)": "#26633D",
    "Contexte Économique & IPC": THEME["plum"],
}

STATUS_COLORS = {
    "Réelle officielle": THEME["teal"],
    "Calculée sur données réelles": THEME["emerald"],
    "Mixte (bilan réel + désagrégation)": THEME["steel"],
    "Interpolée (intercensitaire / série)": THEME["amber"],
    "Estimée par modèle calibré": THEME["coral"],
    "Non renseigné": THEME["slate_light"],
}

PALETTE = [
    THEME["teal"],
    THEME["emerald"],
    THEME["amber"],
    THEME["coral"],
    THEME["navy"],
    THEME["steel"],
    THEME["plum"],
    "#B93D28",
    "#B87D14",
    "#2D5A82",
]
PLOT_TEMPLATE = "plotly_white"
px.defaults.color_discrete_sequence = PALETTE

NUMERIC_COLUMNS = [
    "Annee",
    "Mois",
    "Reseau_Km_Reel",
    "Usagers_ou_Vehicules_Jour_Estime",
    "Indice_Frequentation_Base100",
    "Temps_Trajet_Moyen_Min",
    "Taux_Saturation_Pct",
    "Tarif_Moyen_MAD",
    "Voyageurs_Mois",
    "Variation_Mensuelle_Pct",
    "Variation_Annuelle_Pct",
    "Nombre_Lignes",
    "Nombre_Stations",
    "Nombre_Vehicules_Flotte",
    "Routes_Revetues_Km",
    "Frequence_Passage_Heure",
    "Recettes_Transport_MDH",
    "IPC_Transport_Base2017",
    "IPC_Carburants_Base2017",
    "PIB_Regional_MDH",
    "Taux_Chomage_Pct",
    "Taux_Activite_Pct",
    "Population_Totale",
    "Population_Urbaine",
    "Taux_Urbanisation_Pct",
    "Nombre_Menages",
    "Parc_Automobile_Total",
    "Immatriculations_Nouvelles",
    "Nombre_Taxis",
    "Nombre_Accidents",
    "Nombre_Deces",
    "Nombre_Blesses_Graves",
    "Nombre_Blesses_Legers",
]


# ============================================================
# 2. DESIGN CSS
# ============================================================
st.markdown(
    f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');

:root {{
  /* Couleurs — Design Tokens */
  --navy: {THEME["navy"]};
  --navy-soft: {THEME["navy_soft"]};
  --teal: {THEME["teal"]};
  --teal-hover: {THEME["teal_hover"]};
  --teal-soft: {THEME["teal_soft"]};
  --emerald: {THEME["emerald"]};
  --amber: {THEME["amber"]};
  --amber-soft: {THEME["amber_soft"]};
  --amber-border: {THEME["amber_border"]};
  --coral: {THEME["coral"]};
  --ink: {THEME["ink"]};
  --muted: {THEME["muted"]};
  --border: {THEME["border"]};
  --border-strong: {THEME["border_strong"]};
  --canvas: {THEME["canvas"]};
  --surface: {THEME["surface"]};
  --surface-subtle: {THEME["surface_subtle"]};
  --sidebar-bg: {THEME["sidebar_bg"]};
  --sidebar-surface: {THEME["sidebar_surface"]};
  --sidebar-border: {THEME["sidebar_border"]};
  --sidebar-text: {THEME["sidebar_text"]};
  --sidebar-muted: {THEME["sidebar_muted"]};

  /* Formes, Rayons, Ombres & Transitions */
  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 14px;
  --radius-pill: 9999px;
  --shadow-sm: 0 2px 8px rgba(19, 47, 62, 0.045);
  --shadow-md: 0 6px 20px rgba(19, 47, 62, 0.08);
  --shadow-hero: 0 10px 28px rgba(19, 47, 62, 0.14);
  --transition: 180ms cubic-bezier(0.2, 0.8, 0.2, 1);
}}

/* GENERAL & TYPOGRAPHIE */
html, body, [class*="css"] {{
  font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
}}

.stApp {{
  background: var(--canvas) !important;
  color: var(--ink) !important;
}}

header[data-testid="stHeader"] {{
  background: rgba(244, 247, 246, 0.9) !important;
  backdrop-filter: blur(8px);
}}

.block-container {{
  max-width: 1460px;
  padding: 1.85rem 2.25rem 3.5rem;
}}

[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] li,
[data-testid="stAppViewContainer"] label,
[data-testid="stMarkdownContainer"],
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stText"],
.stMarkdown, .stText {{
  color: var(--ink);
  font-size: 0.95rem;
  line-height: 1.6;
}}

[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p,
.stCaption,
.small-muted {{
  color: var(--muted) !important;
  font-size: 0.875rem !important;
  line-height: 1.55 !important;
}}

.small-muted {{
  margin-top: -0.2rem;
  margin-bottom: 1.1rem;
}}

/* HIÉRARCHIE DES TITRES */
h1, h2, h3, h4, h5, h6,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4 {{
  color: var(--navy) !important;
  letter-spacing: -0.02em;
}}

h2, [data-testid="stMarkdownContainer"] h2 {{
  font-size: 1.38rem !important;
  font-weight: 750 !important;
  line-height: 1.3 !important;
  border-left: 4px solid var(--teal);
  padding-left: 14px;
  margin-top: 0.45rem !important;
  margin-bottom: 0.5rem !important;
}}

h3, [data-testid="stMarkdownContainer"] h3 {{
  font-size: 1.08rem !important;
  font-weight: 700 !important;
  margin-top: 1.15rem !important;
  margin-bottom: 0.55rem !important;
}}

h4, [data-testid="stMarkdownContainer"] h4 {{
  font-size: 0.98rem !important;
  font-weight: 700 !important;
  margin-top: 0.45rem !important;
  margin-bottom: 0.45rem !important;
}}

/* HERO BANNER */
.hero-banner {{
  background: linear-gradient(125deg, var(--navy) 0%, var(--navy-soft) 100%);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-bottom: 4px solid var(--teal);
  border-radius: var(--radius-lg);
  padding: 2rem 2.25rem;
  color: #FFFFFF;
  margin-bottom: 1.1rem;
  box-shadow: var(--shadow-hero);
}}

.hero-eyebrow {{
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.15em;
  text-transform: uppercase;
  color: #9EE0D5;
  margin-bottom: 0.6rem;
}}

.hero-title {{
  font-size: clamp(1.85rem, 3.2vw, 2.6rem);
  font-weight: 800;
  line-height: 1.12;
  letter-spacing: -0.03em;
  color: #FFFFFF;
  margin: 0 0 0.7rem 0;
}}

.hero-title span {{
  color: #7ED6C8;
}}

.hero-banner .hero-subtitle {{
  font-size: 0.97rem !important;
  color: #DFEFEC !important;
  max-width: 780px;
  line-height: 1.65 !important;
  margin: 0 !important;
}}

.hero-badges {{
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 1.3rem;
}}

.hero-badge {{
  display: inline-flex;
  align-items: center;
  background: rgba(255, 255, 255, 0.11);
  border: 1px solid rgba(255, 255, 255, 0.2);
  padding: 0.35rem 0.85rem;
  border-radius: var(--radius-pill);
  font-size: 0.78rem;
  font-weight: 600;
  color: #F4FAF9;
  letter-spacing: 0.01em;
}}

.lead-intro {{
  color: var(--muted);
  font-size: 0.94rem;
  line-height: 1.6;
  margin: 0 0 0.35rem 0;
}}

/* SIDEBAR */
section[data-testid="stSidebar"] {{
  background: var(--sidebar-bg) !important;
  border-right: 1px solid rgba(255, 255, 255, 0.08);
}}

section[data-testid="stSidebar"] > div:first-child {{
  padding-top: 1.25rem;
}}

section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] *,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] [data-testid="stThumbValue"],
section[data-testid="stSidebar"] [data-testid="stTickBarMin"],
section[data-testid="stSidebar"] [data-testid="stTickBarMax"] {{
  color: var(--sidebar-text) !important;
}}

section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2 {{
  color: #FFFFFF !important;
  border-left: 3px solid #7ED6C8;
  padding-left: 10px;
  font-size: 1.12rem !important;
  margin-top: 0 !important;
}}

section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {{
  color: #9EE0D5 !important;
  font-size: 0.78rem !important;
  font-weight: 700 !important;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin-top: 0.25rem !important;
  margin-bottom: 0.55rem !important;
}}

section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
section[data-testid="stSidebar"] .stCaption {{
  color: var(--sidebar-muted) !important;
  font-size: 0.81rem !important;
}}

section[data-testid="stSidebar"] hr {{
  border-color: var(--sidebar-border) !important;
  margin: 0.95rem 0 !important;
}}

/* Sidebar Expander */
section[data-testid="stSidebar"] div[data-testid="stExpander"] {{
  background: var(--sidebar-surface) !important;
  border: 1px solid var(--sidebar-border) !important;
  border-radius: var(--radius-md) !important;
  box-shadow: none !important;
}}

section[data-testid="stSidebar"] div[data-testid="stExpander"] summary,
section[data-testid="stSidebar"] div[data-testid="stExpander"] summary *,
section[data-testid="stSidebar"] div[data-testid="stExpander"] label,
section[data-testid="stSidebar"] div[data-testid="stExpander"] p {{
  color: var(--sidebar-text) !important;
}}

section[data-testid="stSidebar"] div[data-testid="stExpander"] summary svg {{
  fill: var(--sidebar-text) !important;
  color: var(--sidebar-text) !important;
}}

/* Sidebar Metric Card */
section[data-testid="stSidebar"] div[data-testid="stMetric"] {{
  background: var(--sidebar-surface) !important;
  border: 1px solid var(--sidebar-border) !important;
  border-radius: var(--radius-md) !important;
  padding: 0.95rem 1.05rem 0.95rem 1.2rem !important;
  min-height: auto !important;
  box-shadow: none !important;
}}

section[data-testid="stSidebar"] div[data-testid="stMetric"]:hover {{
  transform: none !important;
  box-shadow: none !important;
  border-color: rgba(158, 224, 213, 0.38) !important;
}}

section[data-testid="stSidebar"] div[data-testid="stMetric"]:after {{
  background: #7ED6C8 !important;
}}

section[data-testid="stSidebar"] [data-testid="stMetricLabel"],
section[data-testid="stSidebar"] [data-testid="stMetricLabel"] * {{
  color: var(--sidebar-muted) !important;
  font-size: 0.8rem !important;
  font-weight: 600 !important;
}}

section[data-testid="stSidebar"] [data-testid="stMetricValue"],
section[data-testid="stSidebar"] [data-testid="stMetricValue"] * {{
  color: #FFFFFF !important;
  font-size: 1.65rem !important;
  font-weight: 800 !important;
}}

/* Sidebar Inputs (surface blanche nette, texte foncé lisible) */
section[data-testid="stSidebar"] [data-baseweb="select"] input,
section[data-testid="stSidebar"] [data-baseweb="select"] span,
section[data-testid="stSidebar"] [data-baseweb="select"] div,
section[data-testid="stSidebar"] [data-baseweb="input"] input,
section[data-testid="stSidebar"] [data-testid="stDateInput"] input {{
  color: var(--ink) !important;
}}

section[data-testid="stSidebar"] [data-testid="stDateInput"] input {{
  font-size: 0.8rem !important;
  padding-left: 0.5rem !important;
  padding-right: 0.35rem !important;
}}

section[data-testid="stSidebar"] [data-baseweb="select"] svg,
section[data-testid="stSidebar"] [data-testid="stDateInput"] svg {{
  fill: var(--muted) !important;
  color: var(--muted) !important;
}}

/* POPOVERS & MENUS DÉROULANTS */
[data-baseweb="popover"] {{
  border-radius: var(--radius-md) !important;
  box-shadow: var(--shadow-md) !important;
}}

[data-baseweb="popover"] [role="option"],
[data-baseweb="popover"] [role="option"] * {{
  color: var(--ink) !important;
  background: var(--surface) !important;
}}

[data-baseweb="popover"] [role="option"]:hover,
[data-baseweb="popover"] [role="option"]:hover *,
[data-baseweb="popover"] [role="option"][aria-selected="true"],
[data-baseweb="popover"] [role="option"][aria-selected="true"] * {{
  background: var(--teal-soft) !important;
  color: var(--navy) !important;
}}

/* CARTES KPI */
div[data-testid="stMetric"] {{
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 124px;
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--radius-lg) !important;
  padding: 1.05rem 1.15rem 1.05rem 1.3rem !important;
  box-shadow: var(--shadow-sm);
  overflow: hidden;
  transition: border-color var(--transition), box-shadow var(--transition), transform var(--transition);
}}

div[data-testid="stMetric"]:hover {{
  border-color: var(--border-strong) !important;
  box-shadow: var(--shadow-md);
  transform: translateY(-1px);
}}

div[data-testid="stMetric"]:after {{
  content: "";
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 4px;
  background: var(--teal);
}}

[data-testid="stMetricLabel"],
[data-testid="stMetricLabel"] *,
[data-testid="stMetricLabel"] p,
[data-testid="stMetricLabel"] div {{
  color: var(--muted) !important;
  font-size: 0.8rem !important;
  font-weight: 600 !important;
  line-height: 1.32 !important;
  white-space: normal !important;
  overflow: visible !important;
  text-overflow: unset !important;
  max-width: 100% !important;
}}

[data-testid="stMetricValue"],
[data-testid="stMetricValue"] * {{
  color: var(--navy) !important;
  font-size: clamp(1.1rem, 1.48vw, 1.58rem) !important;
  font-weight: 800 !important;
  font-variant-numeric: tabular-nums;
  line-height: 1.2 !important;
  white-space: normal !important;
  overflow-wrap: break-word;
}}

/* CONTENEURS GRAPHIQUES */
div[data-testid="stPlotlyChart"] {{
  background: var(--surface) !important;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 12px 14px 8px;
  box-shadow: var(--shadow-sm);
  overflow: hidden;
  transition: border-color var(--transition), box-shadow var(--transition);
}}

div[data-testid="stPlotlyChart"]:hover {{
  border-color: var(--border-strong);
  box-shadow: var(--shadow-md);
}}

/* TABLEAUX */
div[data-testid="stDataFrame"],
div[data-testid="stTable"] {{
  background: var(--surface) !important;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  overflow: hidden;
}}

/* CHAMPS DE SAISIE & FILTRES */
[data-baseweb="select"] *,
[data-baseweb="input"] *,
[data-baseweb="textarea"] *,
[data-testid="stDateInput"] *,
[data-testid="stMultiSelect"] * {{
  color: var(--ink);
}}

input, textarea {{
  color: var(--ink) !important;
  background: var(--surface) !important;
}}

div[data-baseweb="select"] > div,
div[data-baseweb="input"] > div {{
  background: var(--surface) !important;
  border: 1px solid var(--border-strong) !important;
  border-radius: var(--radius-md) !important;
  min-height: 40px;
  transition: border-color var(--transition), box-shadow var(--transition);
}}

div[data-baseweb="select"] > div:focus-within,
div[data-baseweb="input"] > div:focus-within {{
  border-color: var(--teal) !important;
  box-shadow: 0 0 0 3px rgba(15, 118, 110, 0.16) !important;
}}

.stMultiSelect [data-baseweb="tag"] {{
  background: var(--teal-soft) !important;
  border: 1px solid #C4E2DC !important;
  border-radius: var(--radius-sm) !important;
  padding: 0 6px !important;
}}

.stMultiSelect [data-baseweb="tag"] * {{
  color: var(--navy) !important;
  font-size: 0.79rem !important;
  font-weight: 600 !important;
}}

/* RADIO & CHECKBOXES (CONTENU PRINCIPAL) */
[data-testid="stAppViewContainer"] div[data-testid="stRadio"] > div[role="radiogroup"] {{
  gap: 0.75rem;
}}

[data-testid="stAppViewContainer"] div[data-testid="stRadio"] label,
[data-testid="stAppViewContainer"] div[data-testid="stCheckbox"] label {{
  font-size: 0.91rem !important;
  font-weight: 500;
  color: var(--ink) !important;
}}

/* BOUTONS (contraste WCAG AA garanti, états hover/focus/active/disabled) */
.stDownloadButton button,
.stButton button {{
  background: var(--teal) !important;
  color: #FFFFFF !important;
  border: 1px solid transparent !important;
  border-radius: var(--radius-md) !important;
  font-weight: 650 !important;
  font-size: 0.9rem !important;
  min-height: 42px;
  padding: 0.55rem 1.15rem !important;
  box-shadow: var(--shadow-sm);
  transition: background-color var(--transition), box-shadow var(--transition), transform var(--transition);
}}

.stDownloadButton button *,
.stButton button * {{
  color: #FFFFFF !important;
}}

.stDownloadButton button:hover,
.stButton button:hover {{
  background: var(--teal-hover) !important;
  box-shadow: var(--shadow-md);
  transform: translateY(-1px);
}}

.stDownloadButton button:active,
.stButton button:active {{
  background: var(--navy) !important;
  transform: translateY(0);
}}

.stDownloadButton button:focus-visible,
.stButton button:focus-visible {{
  outline: 2px solid var(--navy) !important;
  outline-offset: 2px !important;
}}

.stDownloadButton button:disabled,
.stButton button:disabled {{
  opacity: 0.55 !important;
  cursor: not-allowed !important;
  transform: none !important;
  box-shadow: none !important;
}}

/* FILE UPLOADER */
section[data-testid="stFileUploaderDropzone"] {{
  background: var(--surface-subtle) !important;
  border: 1.5px dashed var(--border-strong) !important;
  border-radius: var(--radius-md) !important;
  transition: border-color var(--transition), background-color var(--transition);
}}

section[data-testid="stFileUploaderDropzone"]:hover {{
  border-color: var(--teal) !important;
  background: var(--teal-soft) !important;
}}

/* ALERTES */
div[data-testid="stAlert"] {{
  border-radius: var(--radius-md) !important;
  border: 1px solid var(--border);
  padding: 0.9rem 1.1rem !important;
  box-shadow: none;
}}

div[data-testid="stAlert"] *,
div[data-testid="stAlert"] p {{
  color: var(--ink) !important;
  font-size: 0.92rem !important;
  line-height: 1.55 !important;
}}

/* EXPANDERS (CONTENU PRINCIPAL) */
div[data-testid="stExpander"] {{
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--radius-lg) !important;
  box-shadow: var(--shadow-sm);
  overflow: hidden;
  transition: border-color var(--transition), box-shadow var(--transition);
}}

div[data-testid="stExpander"]:hover {{
  border-color: var(--border-strong) !important;
}}

div[data-testid="stExpander"] summary {{
  padding: 0.85rem 1.15rem !important;
}}

div[data-testid="stExpander"] summary,
div[data-testid="stExpander"] summary * {{
  color: var(--navy) !important;
  font-weight: 650 !important;
  font-size: 0.94rem !important;
}}

div[data-testid="stExpander"] summary:focus-visible {{
  outline: 2px solid var(--teal);
  outline-offset: -2px;
  border-radius: var(--radius-lg);
}}

/* ONGLETS (TABS) */
div[data-baseweb="tab-list"] {{
  gap: 0.3rem;
  border-bottom: 1px solid var(--border);
  margin-bottom: 0.9rem;
}}

button[data-baseweb="tab"] {{
  color: var(--muted) !important;
  font-weight: 650 !important;
  font-size: 0.9rem !important;
  padding: 0.6rem 0.95rem !important;
  border-radius: var(--radius-md) var(--radius-md) 0 0 !important;
  transition: color var(--transition), background-color var(--transition);
}}

button[data-baseweb="tab"]:hover {{
  color: var(--navy) !important;
  background: var(--teal-soft) !important;
}}

button[data-baseweb="tab"][aria-selected="true"] {{
  color: var(--teal) !important;
  border-bottom-color: var(--teal) !important;
}}

button[data-baseweb="tab"]:focus-visible {{
  outline: 2px solid var(--teal) !important;
  outline-offset: -2px !important;
}}

/* CARTES DE SYNTHÈSE & CALLOUTS */
.insight-card {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-top: 3px solid var(--teal);
  border-radius: var(--radius-lg);
  padding: 1.2rem 1.3rem;
  min-height: 158px;
  box-shadow: var(--shadow-sm);
  transition: border-color var(--transition), box-shadow var(--transition);
}}

.insight-card:hover {{
  border-color: var(--border-strong);
  box-shadow: var(--shadow-md);
}}

.insight-card-title {{
  color: var(--navy);
  font-size: 0.98rem;
  font-weight: 700;
  margin: 0 0 0.85rem 0;
  display: flex;
  align-items: center;
  gap: 0.45rem;
}}

.insight-row {{
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  padding: 0.45rem 0;
  border-top: 1px solid var(--border);
  font-size: 0.9rem;
}}

.insight-row:first-of-type {{
  border-top: 0;
  padding-top: 0;
}}

.insight-label {{
  color: var(--muted);
  font-size: 0.81rem;
  font-weight: 600;
}}

.insight-value {{
  color: var(--navy);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}}

.insight-empty {{
  color: var(--muted);
  font-size: 0.88rem;
  margin: 0;
}}

.callout-card {{
  background: var(--amber-soft);
  border: 1px solid var(--amber-border);
  border-left: 4px solid var(--amber);
  border-radius: var(--radius-md);
  padding: 1rem 1.25rem;
  color: var(--ink);
  margin-top: 1rem;
  margin-bottom: 0.5rem;
  font-size: 0.92rem;
  line-height: 1.6;
}}

.callout-card strong {{
  display: block;
  color: var(--navy);
  font-weight: 700;
  margin-bottom: 0.25rem;
}}

/* SÉPARATEURS */
hr {{
  border: 0;
  border-top: 1px solid var(--border);
  margin: 1.75rem 0 1.35rem;
}}

/* MÉTHODOLOGIE */
.methodology-section {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 4px solid var(--teal);
  border-radius: var(--radius-md);
  padding: 1.25rem 1.5rem;
  color: var(--ink) !important;
}}

.methodology-section p,
.methodology-section li,
.methodology-section ul {{
  color: var(--ink) !important;
  font-size: 0.93rem;
  line-height: 1.65;
}}

.methodology-section strong,
.methodology-section h3 {{
  color: var(--navy) !important;
  font-weight: 700 !important;
}}

.methodology-section h3 {{
  font-size: 1.05rem !important;
  margin: 0 0 0.85rem 0 !important;
}}

.methodology-section li {{
  margin-bottom: 0.45rem;
}}

.methodology-section ul {{
  padding-left: 1.35rem;
  margin-top: 0.35rem;
  margin-bottom: 0.85rem;
}}

/* PIED DE PAGE */
.footer {{
  text-align: center;
  color: var(--muted) !important;
  font-size: 0.84rem;
  line-height: 1.7;
  padding: 1.25rem 0 0.5rem;
}}

.footer-title {{
  color: var(--navy);
  font-weight: 750;
  letter-spacing: 0.04em;
  font-size: 0.88rem;
  margin-bottom: 0.3rem;
}}

/* RESPONSIVE DESIGN (TABLETTE & MOBILE) */
@media (max-width: 1024px) {{
  .block-container {{
    padding: 1.5rem 1.35rem 2.75rem;
  }}
  .hero-banner {{
    padding: 1.55rem 1.65rem;
  }}
  div[data-testid="stMetric"] {{
    min-height: 104px;
    padding: 0.95rem 1rem 0.95rem 1.15rem !important;
  }}
  .insight-card {{
    min-height: auto;
  }}
}}

@media (max-width: 640px) {{
  .block-container {{
    padding: 1.15rem 0.95rem 2.25rem;
  }}
  .hero-banner {{
    padding: 1.25rem 1.15rem;
    border-radius: var(--radius-md);
  }}
  .hero-banner .hero-subtitle {{
    font-size: 0.9rem !important;
  }}
  [data-testid="stAppViewContainer"] div[data-testid="stCheckbox"] label,
  [data-testid="stAppViewContainer"] div[data-testid="stCheckbox"] label *,
  [data-testid="stAppViewContainer"] div[data-testid="stRadio"] label,
  [data-testid="stAppViewContainer"] div[data-testid="stRadio"] label * {{
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: unset !important;
    line-height: 1.4 !important;
  }}
  h2, [data-testid="stMarkdownContainer"] h2 {{
    font-size: 1.18rem !important;
    padding-left: 10px;
  }}
  div[data-testid="stMetric"] {{
    min-height: 90px;
    border-radius: var(--radius-md) !important;
  }}
  div[data-testid="stPlotlyChart"] {{
    padding: 8px 6px 4px;
    border-radius: var(--radius-md);
  }}
  div[data-baseweb="tab-list"] {{
    overflow-x: auto;
    flex-wrap: nowrap;
  }}
  button[data-baseweb="tab"] {{
    white-space: nowrap;
    padding: 0.5rem 0.75rem !important;
    font-size: 0.84rem !important;
  }}
}}
</style>
""",
    unsafe_allow_html=True,
)


# ============================================================
# 3. CHARGEMENT ET PRÉPARATION DES DONNÉES
# ============================================================


@st.cache_data
def load_data(file_path: str) -> pd.DataFrame:
    data = pd.read_csv(file_path, encoding="utf-8-sig", low_memory=False)

    if "Date" in data.columns:
        raw_dates = data["Date"].astype(str).str.strip()
        parsed_ym = pd.to_datetime(raw_dates, format="%Y-%m", errors="coerce")
        if parsed_ym.isna().any():
            fallback = pd.to_datetime(raw_dates, errors="coerce")
            parsed_ym = parsed_ym.fillna(fallback)
        data["Date"] = parsed_ym

    for column in NUMERIC_COLUMNS:
        if column in data.columns:
            data[column] = pd.to_numeric(data[column], errors="coerce")

    if "Trimestre" in data.columns:
        trimestre_num = pd.to_numeric(data["Trimestre"], errors="coerce")
        trimestre_text = (
            data["Trimestre"].astype(str).str.extract(r"([1-4])", expand=False)
        )
        data["Trimestre"] = trimestre_num.fillna(
            pd.to_numeric(trimestre_text, errors="coerce")
        )

    if "Mois" not in data.columns and "Date" in data.columns and data["Date"].notna().any():
        data["Mois"] = data["Date"].dt.month

    if "Trimestre" not in data.columns and "Date" in data.columns and data["Date"].notna().any():
        data["Trimestre"] = data["Date"].dt.quarter

    # Colonnes enrichies d'affichage et de structuration analytique
    data["Segment"] = data["Segment"].astype(str).str.strip()
    data["Zone"] = data["Zone"].astype(str).str.strip()

    data["Mode"] = data["Segment"].map(MODE_NAMES).fillna(data["Segment"])
    data["Famille"] = (
        data["Segment"]
        .map(SEGMENT_FAMILIES)
        .fillna("Autres séries")
    )

    if "Mode_Transport" in data.columns:
        data["Mode_Transport_Label"] = (
            data["Mode_Transport"]
            .astype(str)
            .str.strip()
            .map(MODE_TRANSPORT_LABELS)
            .fillna(data["Mode_Transport"].astype(str))
        )
    else:
        data["Mode_Transport_Label"] = data["Mode"]

    if "Statut_Donnee" not in data.columns:
        data["Statut_Donnee"] = "Non renseigné"
    data["Statut_Label"] = (
        data["Statut_Donnee"]
        .fillna("Non renseigné")
        .astype(str)
        .str.strip()
        .map(STATUS_LABELS)
        .fillna(data["Statut_Donnee"].fillna("Non renseigné").astype(str))
    )

    if "Type_Observation" not in data.columns:
        data["Type_Observation"] = "Non renseigné"
    data["Type_Observation_Label"] = (
        data["Type_Observation"]
        .fillna("Non renseigné")
        .astype(str)
        .str.strip()
        .map(OBS_TYPE_LABELS)
        .fillna(data["Type_Observation"].fillna("Non renseigné").astype(str))
    )

    if "Source_Reference" not in data.columns:
        data["Source_Reference"] = "Non renseignée"

    if "Methode_Estimation" not in data.columns:
        data["Methode_Estimation"] = "Non renseignée"

    data["Est_Benchmark_National"] = (
        data["Segment"].isin(NATIONAL_BENCHMARK_SEGMENTS)
        | data["Zone"].isin(NATIONAL_ZONES)
    )

    return data


if not DATA_FILE.exists():
    st.error(
        "Fichier CSV introuvable. Placez le fichier "
        f"'{DATA_FILE.name}' dans le même dossier que app.py."
    )
    st.stop()

try:
    df = load_data(str(DATA_FILE))
except Exception as error:
    st.error(f"Impossible de lire le fichier CSV : {error}")
    st.stop()

required_columns = [
    "Date",
    "Annee",
    "Segment",
    "Zone",
    "Statut_Donnee",
]

missing_columns = [c for c in required_columns if c not in df.columns]
if missing_columns:
    st.error("Colonnes indispensables absentes : " + ", ".join(missing_columns))
    st.stop()


# ============================================================
# 4. FONCTIONS UTILITAIRES
# ============================================================


_PLOTLY_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": [
        "lasso2d",
        "select2d",
        "autoScale2d",
        "pan2d",
        "zoomIn2d",
        "zoomOut2d",
    ],
}


def render_plotly(fig, **kwargs):
    kwargs.setdefault("config", _PLOTLY_CONFIG)
    if _PLOT_HAS_WIDTH:
        st.plotly_chart(fig, width="stretch", **kwargs)
    else:
        st.plotly_chart(fig, use_container_width=True, **kwargs)


def render_dataframe(dataframe, hide_index=True, **kwargs):
    if _DF_HAS_WIDTH:
        st.dataframe(dataframe, width="stretch", hide_index=hide_index, **kwargs)
    else:
        st.dataframe(dataframe, use_container_width=True, hide_index=hide_index, **kwargs)


def positive_mean(series):
    values = pd.to_numeric(series, errors="coerce").dropna()
    values = values[values > 0]
    return float(values.mean()) if not values.empty else None


def positive_sum(series):
    values = pd.to_numeric(series, errors="coerce").dropna()
    values = values[values > 0]
    return float(values.sum()) if not values.empty else None


def safe_pct_change(first, last):
    if first is None or last is None or first == 0:
        return None
    return ((last - first) / first) * 100


def format_number(value, decimals=1):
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


def style_figure(fig, height=400):
    """Applique une base visuelle harmonisée (palette, axes, légendes, marges) sans altérer les données."""
    trace_types = {getattr(t, "type", "") for t in fig.data}
    is_pie = "pie" in trace_types
    is_bar = "bar" in trace_types and not is_pie
    n_traces = len(fig.data)
    show_legend = fig.layout.showlegend is not False

    if is_pie:
        legend_cfg = dict(
            orientation="h",
            yanchor="top",
            y=-0.06,
            xanchor="center",
            x=0.5,
            title_text="",
            font=dict(size=11.5, color=THEME["ink"]),
            bgcolor="rgba(255,255,255,0)",
            borderwidth=0,
        )
        top_margin, bottom_margin, left_margin, right_margin = 58, 78, 20, 20
    elif not show_legend:
        legend_cfg = dict()
        top_margin, bottom_margin, left_margin, right_margin = 60, 68, 56, 46
    elif n_traces <= 3:
        legend_cfg = dict(
            orientation="h",
            yanchor="bottom",
            y=1.04,
            xanchor="left",
            x=0,
            title_text="",
            font=dict(size=11.5, color=THEME["ink"]),
            bgcolor="rgba(255,255,255,0)",
            borderwidth=0,
            itemwidth=32,
        )
        top_margin, bottom_margin, left_margin, right_margin = 86, 56, 56, 36
    elif n_traces <= 6:
        legend_cfg = dict(
            orientation="h",
            yanchor="top",
            y=-0.24,
            xanchor="left",
            x=0,
            title_text="",
            font=dict(size=10.8, color=THEME["ink"]),
            bgcolor="rgba(255,255,255,0)",
            borderwidth=0,
            itemwidth=30,
        )
        top_margin, bottom_margin, left_margin, right_margin = 58, 165, 56, 36
    else:
        legend_cfg = dict(
            orientation="h",
            yanchor="top",
            y=-0.34,
            xanchor="left",
            x=0,
            title_text="",
            font=dict(size=10.5, color=THEME["ink"]),
            bgcolor="rgba(255,255,255,0)",
            borderwidth=0,
            itemwidth=30,
        )
        top_margin, bottom_margin, left_margin, right_margin = 58, 215, 56, 36

    hover_mode = (
        "x unified"
        if (not is_pie and not is_bar and 1 <= n_traces <= 6)
        else "closest"
    )

    fig.update_layout(
        template=PLOT_TEMPLATE,
        height=height,
        colorway=PALETTE,
        paper_bgcolor=THEME["surface"],
        plot_bgcolor=THEME["surface"],
        margin=dict(l=left_margin, r=right_margin, t=top_margin, b=bottom_margin),
        font=dict(
            family="DM Sans, -apple-system, BlinkMacSystemFont, Arial, sans-serif",
            size=12,
            color=THEME["ink"],
        ),
        title=dict(
            x=0,
            xanchor="left",
            y=0.97,
            yanchor="top",
            font=dict(
                family="DM Sans, -apple-system, BlinkMacSystemFont, Arial, sans-serif",
                size=15,
                color=THEME["navy"],
            ),
        ),
        legend=legend_cfg,
        hovermode=hover_mode,
        hoverlabel=dict(
            bgcolor=THEME["surface"],
            bordercolor=THEME["border_strong"],
            font=dict(
                family="DM Sans, -apple-system, BlinkMacSystemFont, Arial, sans-serif",
                color=THEME["navy"],
                size=12,
            ),
        ),
    )

    if not is_pie:
        fig.update_xaxes(
            showgrid=True,
            gridcolor=THEME["grid"],
            gridwidth=1,
            zeroline=False,
            showline=True,
            linecolor=THEME["border_strong"],
            tickfont=dict(color=THEME["muted"], size=11),
            title_font=dict(color=THEME["navy"], size=12),
            title_standoff=10,
            automargin=True,
        )
        fig.update_yaxes(
            showgrid=True,
            gridcolor=THEME["grid"],
            gridwidth=1,
            zeroline=False,
            showline=True,
            linecolor=THEME["border_strong"],
            tickfont=dict(color=THEME["muted"], size=11),
            title_font=dict(color=THEME["navy"], size=12),
            title_standoff=8,
            automargin=True,
        )

        # Axe des années toujours entier (évite les graduations 2024.5 sur courtes périodes)
        x_title = getattr(fig.layout.xaxis.title, "text", None)
        if x_title == "Année":
            x_vals = []
            for trace in fig.data:
                if getattr(trace, "x", None) is not None:
                    for v in trace.x:
                        try:
                            x_vals.append(float(v))
                        except (TypeError, ValueError):
                            pass
            x_axis_updates = dict(tickformat="d")
            if x_vals and (max(x_vals) - min(x_vals)) <= 16:
                x_axis_updates["dtick"] = 1
            fig.update_xaxes(**x_axis_updates)

    if is_bar:
        fig.update_layout(bargap=0.36)
        fig.update_traces(
            textposition="outside",
            cliponaxis=False,
            marker_line_width=0,
            textfont=dict(color=THEME["navy"], size=11.5),
        )
        x_labels = []
        y_vals = []
        for trace in fig.data:
            if getattr(trace, "x", None) is not None:
                x_labels.extend(str(v) for v in trace.x)
            if getattr(trace, "y", None) is not None:
                for v in trace.y:
                    try:
                        fv = float(v)
                        if pd.notna(fv):
                            y_vals.append(fv)
                    except (TypeError, ValueError):
                        pass
        if len(x_labels) >= 4 or any(len(lbl) > 14 for lbl in x_labels):
            fig.update_xaxes(tickangle=-18, automargin=True)
        if y_vals and max(y_vals) > 0 and min(y_vals) >= 0:
            fig.update_yaxes(range=[0, max(y_vals) * 1.18])
        else:
            fig.update_yaxes(rangemode="tozero")
    elif not is_pie:
        for trace in fig.data:
            if getattr(trace, "type", "") in {"scatter", "scattergl"}:
                trace.line.width = 2.3
                if trace.mode and "markers" in trace.mode:
                    trace.marker.size = 6
                    trace.marker.line = dict(width=1, color=THEME["surface"])

    fig.update_annotations(font=dict(color=THEME["navy"], size=11.5))
    return fig


def section_intro(text: str):
    st.markdown(
        f'<p class="small-muted">{html.escape(text)}</p>',
        unsafe_allow_html=True,
    )


def styled_table(dataframe: pd.DataFrame, max_cells: int = 12000):
    """Prépare un tableau synthétique propre avec formatage numérique lisible pour st.dataframe."""
    if dataframe is None or dataframe.empty:
        return dataframe
    if dataframe.shape[0] * dataframe.shape[1] > max_cells:
        return dataframe

    fmt_map = {}
    for col in dataframe.columns:
        col_lower = str(col).lower()
        is_year_col = ("annee" in col_lower) or ("année" in col_lower)
        if pd.api.types.is_float_dtype(dataframe[col]):
            non_null = dataframe[col].dropna()
            if is_year_col:
                fmt_map[col] = lambda v: "—" if pd.isna(v) else f"{int(round(v))}"
            elif not non_null.empty and (non_null % 1 == 0).all():
                fmt_map[col] = (
                    lambda v: "—" if pd.isna(v) else f"{v:,.0f}".replace(",", " ")
                )
            else:
                fmt_map[col] = (
                    lambda v: "—" if pd.isna(v) else f"{v:,.2f}".replace(",", " ")
                )
        elif pd.api.types.is_integer_dtype(dataframe[col]) and not is_year_col:
            fmt_map[col] = (
                lambda v: "—" if pd.isna(v) else f"{v:,}".replace(",", " ")
            )

    return dataframe.style.format(fmt_map, na_rep="—")


# ============================================================
# 5. EN-TÊTE DYNAMIQUE
# ============================================================

min_year_all = int(df["Annee"].dropna().min())
max_year_all = int(df["Annee"].dropna().max())
total_segments_all = int(df["Segment"].nunique())
total_obs_all = len(df)
total_obs_all_fmt = f"{total_obs_all:,}".replace(",", " ")

st.html(
    f"""
<div class="hero-banner">
  <div class="hero-eyebrow">
    CASABLANCA – SETTAT · OBSERVATOIRE MULTIMODAL &amp; TERRITORIAL
  </div>
  <div class="hero-title">
    MOBILITY <span>INSIGHTS</span>
  </div>
  <p class="hero-subtitle">
    Explorer les flux de transport collectif et routier, la motorisation, la sécurité routière,
    le contexte démographique et l'économie des transports dans la région Casablanca–Settat.
  </p>
  <div class="hero-badges">
    <span class="hero-badge">{min_year_all}–{max_year_all}</span>
    <span class="hero-badge">{total_segments_all} segments &amp; séries</span>
    <span class="hero-badge">{total_obs_all_fmt} observations mensuelles</span>
    <span class="hero-badge">48 variables consolidées</span>
  </div>
</div>
"""
)
st.markdown(
    '<p class="lead-intro">'
    "Plateforme interactive consolidée pour analyser les réseaux de mobilité urbaine et interurbaine, "
    "le parc automobile, l'accidentalité, la démographie provinciale et la traçabilité des sources."
    "</p>",
    unsafe_allow_html=True,
)


# ============================================================
# 6. FILTRES LATÉRAUX ERGONOMIQUES
# ============================================================

st.sidebar.markdown("## MOBILITY INSIGHTS")
st.sidebar.caption(f"CASABLANCA – SETTAT ({min_year_all}–{max_year_all})")
st.sidebar.divider()
st.sidebar.markdown("### Filtres d'analyse")

preset_periods = {
    f"Toute la base ({min_year_all}–{max_year_all})": (min_year_all, max_year_all),
    f"Ère TCSP & mobilité moderne (2012–{max_year_all})": (max(2012, min_year_all), max_year_all),
    f"Période récente & multimodalité (2019–{max_year_all})": (max(2019, min_year_all), max_year_all),
    "Focus quinquennal (2021–2025)": (max(2021, min_year_all), min(2025, max_year_all)),
    "Historique long terme (1960–2011)": (min_year_all, min(2011, max_year_all)),
}

selected_preset = st.sidebar.selectbox(
    "Période rapide",
    options=list(preset_periods.keys()),
    index=0,
    key="filter_period_preset",
)
default_start_y, default_end_y = preset_periods[selected_preset]

year_range = st.sidebar.slider(
    "Plage d'années",
    min_value=min_year_all,
    max_value=max_year_all,
    value=(default_start_y, default_end_y),
)

families_order = [
    "Mobilité & Réseaux Régionaux",
    "Benchmarks Nationaux (Maroc)",
    "Parc Auto, Routes & Sécurité",
    "Contexte Démo & Économique",
]
families_available = [f for f in families_order if f in df["Famille"].unique()]

selected_families = st.sidebar.multiselect(
    "Famille de séries",
    options=families_available,
    default=[],
    placeholder=f"Toutes les familles ({len(families_available)})",
    key="filter_families",
)

scope_for_options = (
    df[df["Famille"].isin(selected_families)] if selected_families else df
)

modes_available = sorted(scope_for_options["Mode"].dropna().unique().tolist())
selected_modes = st.sidebar.multiselect(
    "Segment / Réseau",
    options=modes_available,
    default=[],
    placeholder=f"Tous les segments ({len(modes_available)})",
    key="filter_modes",
)

scope_after_modes = (
    scope_for_options[scope_for_options["Mode"].isin(selected_modes)]
    if selected_modes
    else scope_for_options
)

zones_available = sorted(
    scope_after_modes["Zone"].dropna().astype(str).unique().tolist()
)
selected_zones = st.sidebar.multiselect(
    "Zone géographique",
    options=zones_available,
    default=[],
    placeholder=f"Toutes les zones ({len(zones_available)})",
    key="filter_zones",
)

statuses_available = [
    s for s in STATUS_LABELS.values() if s in df["Statut_Label"].unique()
] + sorted(
    [s for s in df["Statut_Label"].dropna().unique() if s not in STATUS_LABELS.values()]
)

selected_statuses = st.sidebar.multiselect(
    "Statut des données",
    options=statuses_available,
    default=[],
    placeholder=f"Tous les statuts ({len(statuses_available)})",
    key="filter_status",
)

month_labels = {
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

months_available = (
    sorted(df["Mois"].dropna().astype(int).unique().tolist())
    if "Mois" in df.columns
    else []
)
quarters_available = (
    sorted(df["Trimestre"].dropna().astype(int).unique().tolist())
    if "Trimestre" in df.columns
    else []
)
obs_types_available = sorted(
    df["Type_Observation_Label"].dropna().astype(str).unique().tolist()
)
mode_transport_available = sorted(
    scope_for_options["Mode_Transport_Label"].dropna().astype(str).unique().tolist()
)

use_date_filter = False
date_range = None
valid_dates = df["Date"].dropna()

with st.sidebar.expander("Filtres avancés & calendrier", expanded=False):
    selected_mode_transports = st.multiselect(
        "Catégorie modale",
        options=mode_transport_available,
        default=[],
        placeholder="Toutes les catégories",
        key="filter_mode_transport",
    )

    selected_obs_types = st.multiselect(
        "Type d'observation",
        options=obs_types_available,
        default=[],
        placeholder="Tous les types",
        key="filter_obs_types",
    )

    selected_months = (
        st.multiselect(
            "Mois",
            options=months_available,
            default=[],
            format_func=lambda x: month_labels.get(x, str(x)),
            placeholder="12 mois",
            key="filter_months",
        )
        if months_available
        else []
    )

    selected_quarters = (
        st.multiselect(
            "Trimestre",
            options=quarters_available,
            default=[],
            format_func=lambda x: f"T{x}",
            placeholder="T1 à T4",
            key="filter_quarters",
        )
        if quarters_available
        else []
    )

    exclude_national_global = st.checkbox(
        "Exclure les benchmarks nationaux (Maroc)",
        value=False,
        key="exclude_national_global",
    )

    if not valid_dates.empty:
        use_date_filter = st.checkbox(
            "Activer une plage de dates exactes",
            value=False,
            key="activate_date_filter",
        )
        date_range = st.date_input(
            "Du ... au ...",
            value=(valid_dates.min().date(), valid_dates.max().date()),
            min_value=valid_dates.min().date(),
            max_value=valid_dates.max().date(),
            key="custom_date_range",
        )

st.sidebar.caption("Astuce : un champ vide conserve toutes les modalités disponibles.")

# Application progressive des filtres
filtered_df = df[
    df["Annee"].between(year_range[0], year_range[1])
].copy()

if selected_families:
    filtered_df = filtered_df[filtered_df["Famille"].isin(selected_families)]

if selected_modes:
    filtered_df = filtered_df[filtered_df["Mode"].isin(selected_modes)]

if selected_mode_transports:
    filtered_df = filtered_df[
        filtered_df["Mode_Transport_Label"].isin(selected_mode_transports)
    ]

if selected_zones:
    filtered_df = filtered_df[filtered_df["Zone"].isin(selected_zones)]

if selected_statuses:
    filtered_df = filtered_df[filtered_df["Statut_Label"].isin(selected_statuses)]

if selected_obs_types:
    filtered_df = filtered_df[
        filtered_df["Type_Observation_Label"].isin(selected_obs_types)
    ]

if selected_months and "Mois" in filtered_df.columns:
    filtered_df = filtered_df[filtered_df["Mois"].isin(selected_months)]

if selected_quarters and "Trimestre" in filtered_df.columns:
    filtered_df = filtered_df[filtered_df["Trimestre"].isin(selected_quarters)]

if exclude_national_global:
    filtered_df = filtered_df[~filtered_df["Est_Benchmark_National"]]

if (
    use_date_filter
    and isinstance(date_range, (tuple, list))
    and len(date_range) == 2
):
    start_date, end_date = date_range
    filtered_df = filtered_df[
        filtered_df["Date"].dt.date.between(start_date, end_date)
    ]

st.sidebar.divider()
st.sidebar.markdown("### Sélection actuelle")
st.sidebar.metric(
    "Observations sélectionnées",
    f"{len(filtered_df):,}".replace(",", " "),
)
st.sidebar.caption(
    f"{filtered_df['Annee'].nunique()} année(s) · "
    f"{filtered_df['Mode'].nunique()} segment(s) · "
    f"{filtered_df['Zone'].nunique()} zone(s)"
)
st.sidebar.caption(f"Projet d'analyse de données · {min_year_all}–{max_year_all}")

if filtered_df.empty:
    st.warning(
        "Aucune observation ne correspond à cette combinaison de filtres. "
        "Élargissez la plage d'années ou réinitialisez certains filtres latéraux."
    )
    st.stop()


# ============================================================
# 7. TABLEAU DE BORD STRATÉGIQUE (01)
# ============================================================

st.divider()
st.header("01 — Tableau de bord stratégique")
section_intro(
    "Vue synthétique du périmètre filtré, de la consolidation des sources "
    "et des jalons d'infrastructure vérifiés."
)

total_obs = len(filtered_df)
number_segments = int(filtered_df["Segment"].nunique())
number_transport_active = int(
    filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)]["Segment"].nunique()
)
number_zones = int(filtered_df["Zone"].nunique())
sel_min_y = int(filtered_df["Annee"].min())
sel_max_y = int(filtered_df["Annee"].max())
number_years = int(filtered_df["Annee"].nunique())

status_raw = filtered_df["Statut_Donnee"].fillna("").astype(str).str.strip()
direct_real_count = int(
    status_raw.isin(["Reelle_Officielle", "Calculee_Donnees_Reelles"]).sum()
)
anchored_mixed_count = int((status_raw == "Mixte_Reelle_Estimee").sum())
interp_model_count = int(status_raw.isin(["Interpolee", "Estimee_Modele"]).sum())

anchored_or_real_pct = (
    (direct_real_count + anchored_mixed_count) / total_obs * 100
    if total_obs
    else 0.0
)
direct_real_pct = (direct_real_count / total_obs * 100) if total_obs else 0.0

events_df = pd.DataFrame()
if "Evenement_Reel_Verifie" in filtered_df.columns:
    events_mask = (
        filtered_df["Evenement_Reel_Verifie"].notna()
        & (filtered_df["Evenement_Reel_Verifie"].astype(str).str.strip() != "")
    )
    events_df = (
        filtered_df[events_mask][
            ["Date", "Annee", "Mode", "Zone", "Evenement_Reel_Verifie", "Source_Reference"]
        ]
        .sort_values("Date")
        .copy()
    )

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Observations", f"{total_obs:,}".replace(",", " "))
k2.metric(
    "Segments actifs",
    f"{number_segments}",
    help=f"Dont {number_transport_active} segment(s) de réseaux/flux de transport.",
)
k3.metric("Période couverte", f"{sel_min_y}–{sel_max_y} ({number_years} ans)")
k4.metric("Zones territoriales", f"{number_zones}")
k5.metric(
    "Ancrage bilans & réel",
    f"{anchored_or_real_pct:.1f}%",
    help=(
        f"Observations directes/calculées : {direct_real_count} ({direct_real_pct:.1f}%) · "
        f"Mixtes sur bilans officiels : {anchored_mixed_count} · "
        f"Interpolées / Modélisées : {interp_model_count}."
    ),
)

st.info(
    "Précaution méthodologique : la base consolide des réseaux urbains (Tramway, Busway, Bus, Taxis), "
    "des corridors régionaux (TNR, Autoroutes A3–A31, Postes routiers), des référentiels nationaux (ONCF, ADM) "
    "ainsi que des séries territoriales (Parc auto, Sécurité routière, RGPH, IPC). Les volumes d'usagers et "
    "de véhicules ne sont jamais additionnés en un total unique."
)

if not events_df.empty:
    with st.expander(
        f"📌 Consulter les {len(events_df)} jalons historiques et événements vérifiés dans la sélection"
    ):
        events_display = events_df.copy()
        events_display["Mois-Année"] = events_display["Date"].dt.strftime("%Y-%m")
        events_display = events_display[
            ["Mois-Année", "Mode", "Zone", "Evenement_Reel_Verifie", "Source_Reference"]
        ].rename(
            columns={
                "Mode": "Segment / Réseau",
                "Evenement_Reel_Verifie": "Événement réel vérifié",
                "Source_Reference": "Source",
            }
        )
        render_dataframe(styled_table(events_display))


# ============================================================
# 8. DYNAMIQUE TEMPORELLE DES DÉPLACEMENTS & DE L'OFFRE (02)
# ============================================================

st.divider()
st.header("02 — Dynamique temporelle des déplacements et de l'offre")
section_intro(
    "Évolution mensuelle de la fréquentation, de l'indice Base 100, des performances d'exploitation "
    "(temps de trajet, saturation) et de la capacité des réseaux."
)

ctrl_c1, ctrl_c2 = st.columns(2)
with ctrl_c1:
    include_benchmarks_ts = st.checkbox(
        "Inclure les benchmarks nationaux (Train National ONCF & Autoroutes ADM)",
        value=False,
        key="ts_include_benchmarks",
    )
with ctrl_c2:
    exclude_zero_preopening = st.checkbox(
        "Masquer les mois antérieurs à la mise en service (valeurs = 0)",
        value=True,
        key="ts_exclude_zeros",
    )

transport_plot_df = (
    filtered_df[filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)]
    .dropna(subset=["Date"])
    .sort_values("Date")
    .copy()
)

if not include_benchmarks_ts:
    transport_plot_df = transport_plot_df[~transport_plot_df["Est_Benchmark_National"]]

if transport_plot_df.empty:
    st.info(
        "Aucune série de réseau de transport n'est active dans les filtres actuels "
        "(activez par exemple la famille « Mobilité & Réseaux Régionaux »)."
    )
else:
    tab_flux, tab_mois, tab_idx, tab_time, tab_sat, tab_supply = st.tabs(
        [
            "Flux journaliers",
            "Voyageurs mensuels",
            "Indice Base 100",
            "Temps de trajet",
            "Taux de saturation",
            "Offre, Flotte & Tarifs",
        ]
    )

    with tab_flux:
        col_name = "Usagers_ou_Vehicules_Jour_Estime"
        data = transport_plot_df.dropna(subset=[col_name]).copy()
        if exclude_zero_preopening:
            data = data[data[col_name] > 0]

        if data.empty:
            st.info("Aucune donnée de flux journalier disponible pour cette sélection.")
        else:
            data = build_series_column(data)
            use_mode_color = data["Serie"].equals(data["Mode"])
            fig = px.line(
                data,
                x="Date",
                y=col_name,
                color="Mode" if use_mode_color else "Serie",
                color_discrete_map=MODE_COLORS if use_mode_color else None,
                hover_data=["Zone", "Statut_Label", "Source_Reference"],
                labels={
                    "Date": "Date",
                    col_name: "Usagers ou véhicules / jour",
                    "Mode": "Réseau",
                    "Serie": "Réseau — Zone",
                },
                title="Évolution mensuelle des flux journaliers estimés",
            )
            render_plotly(style_figure(fig, 480))
        st.caption(
            "Note : les réseaux collectifs (Tramway, Busway, Bus, TNR) expriment des voyageurs/jour, "
            "tandis que les axes routiers (Autoroutes A3–A31, Postes permanents) expriment des véhicules/jour (TMJA). "
            "Le segment « TCSP Combiné » agrège Tramway + Busway sur 2024–2025."
        )

    with tab_mois:
        col_name = "Voyageurs_Mois"
        data = transport_plot_df.dropna(subset=[col_name]).copy()
        if exclude_zero_preopening:
            data = data[data[col_name] > 0]

        if data.empty:
            st.info("Aucune donnée de voyageurs mensuels disponible pour cette sélection.")
        else:
            data = build_series_column(data)
            use_mode_color = data["Serie"].equals(data["Mode"])
            fig = px.line(
                data,
                x="Date",
                y=col_name,
                color="Mode" if use_mode_color else "Serie",
                color_discrete_map=MODE_COLORS if use_mode_color else None,
                hover_data=["Zone", "Statut_Label"],
                labels={
                    "Date": "Date",
                    col_name: "Voyageurs / mois",
                    "Mode": "Réseau",
                    "Serie": "Réseau — Zone",
                },
                title="Évolution du volume mensuel de voyageurs (transports collectifs)",
            )
            render_plotly(style_figure(fig, 480))

    with tab_idx:
        col_name = "Indice_Frequentation_Base100"
        data = transport_plot_df.dropna(subset=[col_name]).copy()
        if exclude_zero_preopening:
            data = data[data[col_name] > 0]

        if data.empty:
            st.info("Aucun indice de fréquentation Base 100 disponible pour cette sélection.")
        else:
            data = build_series_column(data)
            use_mode_color = data["Serie"].equals(data["Mode"])
            fig = px.line(
                data,
                x="Date",
                y=col_name,
                color="Mode" if use_mode_color else "Serie",
                color_discrete_map=MODE_COLORS if use_mode_color else None,
                hover_data=["Zone", "Statut_Label"],
                labels={
                    "Date": "Date",
                    col_name: "Indice (Base 100)",
                    "Mode": "Réseau",
                    "Serie": "Réseau — Zone",
                },
                title="Dynamique comparée sur indice normalisé (Base 100)",
            )
            fig.add_hline(
                y=100,
                line_dash="dot",
                line_color=THEME["muted"],
                annotation_text="Référence Base 100",
                annotation_position="top left",
                annotation=dict(
                    bgcolor="rgba(255, 255, 255, 0.9)",
                    borderpad=3,
                    font=dict(color=THEME["muted"], size=11),
                ),
            )
            render_plotly(style_figure(fig, 470))
        st.caption(
            "L'indice Base 100 neutralise l'hétérogénéité des unités (voyageurs vs véhicules) "
            "et permet de comparer directement la résilience post-Covid et l'essor des réseaux."
        )

    with tab_time:
        col_name = "Temps_Trajet_Moyen_Min"
        data = transport_plot_df.dropna(subset=[col_name]).copy()
        data = data[data[col_name] > 0]

        if data.empty:
            st.info(
                "Aucune donnée de temps moyen de trajet renseignée pour cette sélection "
                "(disponible sur Tramway, Busway, Train TNR Casa–Settat et Autoroutes A3–A31)."
            )
        else:
            fig = px.line(
                data,
                x="Date",
                y=col_name,
                color="Mode",
                markers=True,
                color_discrete_map=MODE_COLORS,
                hover_data=["Zone", "Capacite_Infra"],
                labels={
                    "Date": "Date",
                    col_name: "Temps moyen (minutes)",
                    "Mode": "Réseau",
                },
                title="Évolution mensuelle du temps moyen de trajet",
            )
            render_plotly(style_figure(fig, 410))

    with tab_sat:
        col_name = "Taux_Saturation_Pct"
        data = transport_plot_df.dropna(subset=[col_name]).copy()
        data = data[data[col_name] > 0]

        if data.empty:
            st.info(
                "Aucune donnée de saturation renseignée pour cette sélection "
                "(disponible sur Tramway, Busway, Train TNR Casa–Settat et Autoroutes A3–A31)."
            )
        else:
            fig = px.line(
                data,
                x="Date",
                y=col_name,
                color="Mode",
                markers=True,
                color_discrete_map=MODE_COLORS,
                hover_data=["Zone", "Capacite_Infra"],
                labels={
                    "Date": "Date",
                    col_name: "Taux de saturation (%)",
                    "Mode": "Réseau",
                },
                title="Évolution mensuelle du taux de saturation",
            )
            render_plotly(style_figure(fig, 410))

    with tab_supply:
        supply_metrics = {
            "Linéaire réseau exploité (km)": "Reseau_Km_Reel",
            "Flotte en exploitation (véhicules / rames / taxis)": "Nombre_Vehicules_Flotte",
            "Nombre de stations": "Nombre_Stations",
            "Nombre de lignes": "Nombre_Lignes",
            "Fréquence de passage (véh. ou trains / heure)": "Frequence_Passage_Heure",
            "Tarif moyen (MAD)": "Tarif_Moyen_MAD",
            "Recettes de transport (MDH)": "Recettes_Transport_MDH",
        }
        available_supply = {
            label: col
            for label, col in supply_metrics.items()
            if col in transport_plot_df.columns
            and transport_plot_df[col].dropna().gt(0).any()
        }

        if not available_supply:
            st.info("Aucun indicateur d'offre ou de tarification disponible pour cette sélection.")
        else:
            chosen_supply_label = st.selectbox(
                "Indicateur d'offre ou d'exploitation à visualiser",
                options=list(available_supply.keys()),
                key="supply_metric_select",
            )
            supply_col = available_supply[chosen_supply_label]
            s_data = transport_plot_df.dropna(subset=[supply_col]).copy()
            s_data = s_data[s_data[supply_col] > 0]
            s_data = build_series_column(s_data)
            use_mode_color = s_data["Serie"].equals(s_data["Mode"])

            fig = px.line(
                s_data,
                x="Date",
                y=supply_col,
                color="Mode" if use_mode_color else "Serie",
                markers=False,
                color_discrete_map=MODE_COLORS if use_mode_color else None,
                hover_data=["Zone", "Capacite_Infra"],
                labels={
                    "Date": "Date",
                    supply_col: chosen_supply_label,
                    "Mode": "Réseau",
                    "Serie": "Réseau — Zone",
                },
                title=f"Évolution de l'offre : {chosen_supply_label}",
            )
            render_plotly(style_figure(fig, 410))


# ============================================================
# 9. COMPARAISON DE LA PERFORMANCE DES RÉSEAUX (03)
# ============================================================

st.divider()
st.header("03 — Analyse comparative de la performance des réseaux")
section_intro(
    "Comparaison des indicateurs moyens des réseaux de transport actifs dans la sélection. "
    "Les valeurs nulles (pré-mise en service) et manquantes sont exclues des moyennes."
)

transport_comp_source = filtered_df[
    filtered_df["Segment"].isin(TRANSPORT_SEGMENTS)
].copy()
if not include_benchmarks_ts:
    transport_comp_source = transport_comp_source[
        ~transport_comp_source["Est_Benchmark_National"]
    ]

comparison_rows = []
for mode in sorted(transport_comp_source["Mode"].dropna().unique()):
    part = transport_comp_source[transport_comp_source["Mode"] == mode]
    comparison_rows.append(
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

comparison_df = pd.DataFrame(comparison_rows)

if comparison_df.empty:
    st.info("Aucun réseau de transport actif pour établir le comparatif.")
else:
    c1, c2 = st.columns(2)

    with c1:
        sub_time = comparison_df.dropna(subset=["Temps moyen (min)"])
        if not sub_time.empty:
            fig = px.bar(
                sub_time,
                x="Mode de transport",
                y="Temps moyen (min)",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text_auto=".1f",
                title="Temps moyen de trajet par réseau (min)",
            )
            fig.update_layout(showlegend=False)
            fig.update_traces(textfont=dict(color="#173B4D", size=12))
            render_plotly(style_figure(fig))
        else:
            sub_idx = comparison_df.dropna(subset=["Indice Base 100 moyen"])
            if not sub_idx.empty:
                fig = px.bar(
                    sub_idx,
                    x="Mode de transport",
                    y="Indice Base 100 moyen",
                    color="Mode de transport",
                    color_discrete_map=MODE_COLORS,
                    text_auto=".1f",
                    title="Indice moyen de fréquentation (Base 100)",
                )
                fig.update_layout(showlegend=False)
                render_plotly(style_figure(fig))
            else:
                st.info("Temps moyen de trajet non renseigné sur ce sous-ensemble.")

    with c2:
        sub_sat = comparison_df.dropna(subset=["Saturation moyenne (%)"])
        if not sub_sat.empty:
            fig = px.bar(
                sub_sat,
                x="Mode de transport",
                y="Saturation moyenne (%)",
                color="Mode de transport",
                color_discrete_map=MODE_COLORS,
                text_auto=".1f",
                title="Saturation moyenne par réseau (%)",
            )
            fig.update_layout(showlegend=False)
            fig.update_traces(textfont=dict(color="#173B4D", size=12))
            render_plotly(style_figure(fig))
        else:
            sub_km = comparison_df.dropna(subset=["Réseau moyen (km)"])
            if not sub_km.empty:
                fig = px.bar(
                    sub_km,
                    x="Mode de transport",
                    y="Réseau moyen (km)",
                    color="Mode de transport",
                    color_discrete_map=MODE_COLORS,
                    text_auto=".1f",
                    title="Linéaire moyen de réseau (km)",
                )
                fig.update_layout(showlegend=False)
                render_plotly(style_figure(fig))
            else:
                st.info("Taux de saturation non renseigné sur ce sous-ensemble.")

    st.subheader("Tableau comparatif multimodal")
    render_dataframe(styled_table(comparison_df.round(2)))
    st.caption(
        "Les flux journaliers mesurent des voyageurs/jour pour les transports collectifs et des véhicules/jour "
        "pour les corridors routiers. Les colonnes non applicables à un mode apparaissent vides."
    )


# ============================================================
# 10. TENDANCES ET TRAJECTOIRES ANNUELLES (04)
# ============================================================

st.divider()
st.header("04 — Tendances et trajectoires annuelles")
section_intro(
    "Agrégation annuelle des indicateurs de mobilité pour dégager les tendances structurelles."
)

annual_base = transport_comp_source[transport_comp_source["Annee"].notna()].copy()

if annual_base.empty:
    st.info("Aucune série de transport sélectionnée pour l'agrégation annuelle.")
else:
    annual_idx = (
        annual_base[annual_base["Indice_Frequentation_Base100"] > 0]
        .groupby(["Annee", "Mode"], as_index=False)["Indice_Frequentation_Base100"]
        .mean()
    )
    annual_voy = (
        annual_base[annual_base["Voyageurs_Mois"] > 0]
        .groupby(["Annee", "Mode"], as_index=False)["Voyageurs_Mois"]
        .sum()
        .rename(columns={"Voyageurs_Mois": "Voyageurs_Annuels"})
    )
    annual_time = (
        annual_base[annual_base["Temps_Trajet_Moyen_Min"] > 0]
        .groupby(["Annee", "Mode"], as_index=False)["Temps_Trajet_Moyen_Min"]
        .mean()
    )
    annual_sat = (
        annual_base[annual_base["Taux_Saturation_Pct"] > 0]
        .groupby(["Annee", "Mode"], as_index=False)["Taux_Saturation_Pct"]
        .mean()
    )

    atab1, atab2 = st.tabs(
        ["Fréquentation annuelle & Indice Base 100", "Temps de trajet & Saturation annuels"]
    )

    with atab1:
        ac1, ac2 = st.columns(2)
        with ac1:
            if not annual_idx.empty:
                fig = px.line(
                    annual_idx,
                    x="Annee",
                    y="Indice_Frequentation_Base100",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={
                        "Annee": "Année",
                        "Indice_Frequentation_Base100": "Indice moyen (Base 100)",
                        "Mode": "Réseau",
                    },
                    title="Indice annuel moyen de fréquentation (Base 100)",
                )
                render_plotly(style_figure(fig, 475))
            else:
                st.info("Indice Base 100 non disponible sur la sélection.")

        with ac2:
            if not annual_voy.empty:
                fig = px.line(
                    annual_voy,
                    x="Annee",
                    y="Voyageurs_Annuels",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={
                        "Annee": "Année",
                        "Voyageurs_Annuels": "Voyageurs cumulés / an",
                        "Mode": "Réseau",
                    },
                    title="Volume annuel cumulé de voyageurs par réseau collectif",
                )
                render_plotly(style_figure(fig, 475))
            else:
                st.info("Volumes mensuels de voyageurs non disponibles sur la sélection.")

    with atab2:
        ac3, ac4 = st.columns(2)
        with ac3:
            if not annual_time.empty:
                fig = px.line(
                    annual_time,
                    x="Annee",
                    y="Temps_Trajet_Moyen_Min",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={
                        "Annee": "Année",
                        "Temps_Trajet_Moyen_Min": "Minutes",
                        "Mode": "Réseau",
                    },
                    title="Temps moyen annuel par réseau",
                )
                render_plotly(style_figure(fig, 435))
            else:
                st.info("Aucune donnée annuelle de temps de trajet disponible.")

        with ac4:
            if not annual_sat.empty:
                fig = px.line(
                    annual_sat,
                    x="Annee",
                    y="Taux_Saturation_Pct",
                    color="Mode",
                    markers=True,
                    color_discrete_map=MODE_COLORS,
                    labels={
                        "Annee": "Année",
                        "Taux_Saturation_Pct": "Saturation (%)",
                        "Mode": "Réseau",
                    },
                    title="Saturation annuelle moyenne par réseau",
                )
                render_plotly(style_figure(fig, 435))
            else:
                st.info("Aucune donnée annuelle de saturation disponible.")

    with st.expander("Consulter les tableaux annuels agrégés"):
        if not annual_voy.empty:
            st.markdown("**Voyageurs annuels cumulés**")
            render_dataframe(styled_table(annual_voy.round(0)))
        if not annual_time.empty:
            st.markdown("**Temps moyen annuel (min)**")
            render_dataframe(styled_table(annual_time.round(2)))
        if not annual_sat.empty:
            st.markdown("**Saturation annuelle moyenne (%)**")
            render_dataframe(styled_table(annual_sat.round(2)))


# ============================================================
# 11. MOTORISATION, RÉSEAU ROUTIER & SÉCURITÉ ROUTIÈRE (05)
# ============================================================

st.divider()
st.header("05 — Parc automobile, réseau routier et sécurité routière")
section_intro(
    "Analyse territoriale de la motorisation (parc, immatriculations, taxis), "
    "du réseau routier classé et de l'accidentalité routière dans la région Casablanca–Settat."
)

tab_parc, tab_secu, tab_routes = st.tabs(
    [
        "🚗 Parc automobile, Immatriculations & Taxis",
        "🚨 Sécurité routière (Accidents & Victimes)",
        "🛣️ Infrastructure routière classée",
    ]
)

with tab_parc:
    parc_df = filtered_df[filtered_df["Segment"] == "Parc_Automobile"].copy()
    taxi_df = filtered_df[filtered_df["Segment"] == "Taxi_Casa"].copy()

    if parc_df.empty and taxi_df.empty:
        st.info(
            "Aucune observation des segments « Parc Automobile & Immatriculations » ou « Taxis » "
            "dans la sélection actuelle."
        )
    else:
        if not parc_df.empty:
            aggregate_parc_zones = {"Casablanca-Settat", "Grand Casablanca"}
            national_parc_zones = {"Morocco (National)", "Maroc (National)"}

            parc_scale = st.radio(
                "Échelle territoriale pour les immatriculations & le parc automobile",
                options=[
                    "Détail provincial & préfectoral (hors totaux agrégés)",
                    "Totaux régionaux (Casablanca–Settat / Grand Casablanca)",
                    "Benchmark national (Maroc)",
                ],
                horizontal=True,
                key="parc_scale_radio",
            )

            if parc_scale.startswith("Détail"):
                p_view = parc_df[
                    ~parc_df["Zone"].isin(aggregate_parc_zones | national_parc_zones)
                ]
            elif parc_scale.startswith("Totaux"):
                p_view = parc_df[parc_df["Zone"].isin(aggregate_parc_zones)]
            else:
                p_view = parc_df[parc_df["Zone"].isin(national_parc_zones)]

            pc1, pc2 = st.columns(2)
            with pc1:
                imm_data = p_view.dropna(subset=["Immatriculations_Nouvelles"]).sort_values("Date")
                if not imm_data.empty:
                    fig = px.line(
                        imm_data,
                        x="Date",
                        y="Immatriculations_Nouvelles",
                        color="Zone",
                        labels={
                            "Date": "Date",
                            "Immatriculations_Nouvelles": "Nouvelles immatriculations / mois",
                            "Zone": "Territoire",
                        },
                        title="Évolution mensuelle des immatriculations nouvelles",
                    )
                    render_plotly(style_figure(fig, 500))
                else:
                    st.info("Pas de série d'immatriculations pour cette échelle sur la période.")

            with pc2:
                stock_data = p_view.dropna(subset=["Parc_Automobile_Total"]).sort_values("Date")
                if not stock_data.empty:
                    fig = px.line(
                        stock_data,
                        x="Date",
                        y="Parc_Automobile_Total",
                        color="Zone",
                        labels={
                            "Date": "Date",
                            "Parc_Automobile_Total": "Véhicules en circulation",
                            "Zone": "Territoire",
                        },
                        title="Évolution du stock de parc automobile",
                    )
                    render_plotly(style_figure(fig, 500))
                elif not imm_data.empty:
                    imm_by_zone = (
                        imm_data.groupby("Zone", as_index=False)["Immatriculations_Nouvelles"]
                        .mean()
                        .sort_values("Immatriculations_Nouvelles", ascending=False)
                    )
                    fig = px.bar(
                        imm_by_zone,
                        x="Zone",
                        y="Immatriculations_Nouvelles",
                        color="Zone",
                        text_auto=".0f",
                        labels={
                            "Zone": "Territoire",
                            "Immatriculations_Nouvelles": "Moyenne mensuelle",
                        },
                        title="Immatriculations mensuelles moyennes par territoire",
                    )
                    fig.update_layout(showlegend=False)
                    render_plotly(style_figure(fig, 500))

        if not taxi_df.empty:
            t_data = taxi_df.dropna(subset=["Nombre_Taxis"]).sort_values("Date")
            if not t_data.empty:
                fig = px.line(
                    t_data,
                    x="Date",
                    y="Nombre_Taxis",
                    color="Zone",
                    markers=True,
                    labels={
                        "Date": "Date",
                        "Nombre_Taxis": "Flotte de taxis (petits + grands)",
                        "Zone": "Périmètre",
                    },
                    title="Évolution de la flotte de taxis à Casablanca (2003–2014)",
                )
                render_plotly(style_figure(fig, 360))

with tab_secu:
    secu_df = filtered_df[filtered_df["Segment"] == "Securite_Routiere"].copy()
    if secu_df.empty:
        st.info(
            "Aucune observation du segment « Sécurité Routière » (couverture 2007–2020) "
            "dans la sélection actuelle."
        )
    else:
        regional_secu_zones = {
            "Casablanca-Settat",
            "Grand Casablanca",
            "Casablanca - Médiouna - Nouaceur",
        }
        sc_ctrl1, sc_ctrl2 = st.columns([1.3, 1])
        with sc_ctrl1:
            secu_scale = st.radio(
                "Périmètre géographique",
                options=[
                    "Provinces & Préfectures détaillées",
                    "Agrégats régionaux (Casablanca–Settat / Grand Casa)",
                ],
                horizontal=True,
                key="secu_scale_radio",
            )
        with sc_ctrl2:
            secu_metric_map = {
                "Accidents corporels": "Nombre_Accidents",
                "Décès": "Nombre_Deces",
                "Blessés graves": "Nombre_Blesses_Graves",
                "Blessés légers": "Nombre_Blesses_Legers",
            }
            secu_label = st.selectbox(
                "Indicateur d'accidentalité",
                options=list(secu_metric_map.keys()),
                key="secu_metric_select",
            )
            secu_col = secu_metric_map[secu_label]

        s_view = (
            secu_df[~secu_df["Zone"].isin(regional_secu_zones)]
            if secu_scale.startswith("Provinces")
            else secu_df[secu_df["Zone"].isin(regional_secu_zones)]
        )
        s_view = s_view.dropna(subset=[secu_col]).sort_values("Date")

        if s_view.empty:
            st.info("Aucune donnée pour cet indicateur et ce périmètre sur la période filtrée.")
        else:
            sc1, sc2 = st.columns([1.25, 1])
            with sc1:
                fig = px.line(
                    s_view,
                    x="Date",
                    y=secu_col,
                    color="Zone",
                    labels={"Date": "Date", secu_col: f"{secu_label} / mois", "Zone": "Zone"},
                    title=f"Évolution mensuelle : {secu_label}",
                )
                render_plotly(style_figure(fig, 480))
            with sc2:
                zone_totals = (
                    s_view.groupby("Zone", as_index=False)[secu_col]
                    .mean()
                    .sort_values(secu_col, ascending=False)
                )
                fig = px.bar(
                    zone_totals,
                    x="Zone",
                    y=secu_col,
                    color="Zone",
                    text_auto=".1f",
                    labels={"Zone": "Territoire", secu_col: "Moyenne mensuelle"},
                    title=f"Moyenne mensuelle par territoire ({secu_label})",
                )
                fig.update_layout(showlegend=False)
                render_plotly(style_figure(fig, 480))

with tab_routes:
    routes_df = filtered_df[filtered_df["Segment"] == "Reseau_Routier_Terrestre"].copy()
    if routes_df.empty:
        st.info(
            "Aucune observation du segment « Réseau Routier Classé » (couverture 2017–2024) "
            "dans la sélection actuelle."
        )
    else:
        prov_routes = routes_df[
            ~routes_df["Zone"].isin({"Casablanca-Settat", "Maroc (Réseau Routier National)"})
        ]
        reg_nat_routes = routes_df[
            routes_df["Zone"].isin({"Casablanca-Settat", "Maroc (Réseau Routier National)"})
        ]

        rc1, rc2 = st.columns(2)
        with rc1:
            if not prov_routes.empty:
                prov_agg = (
                    prov_routes.groupby("Zone", as_index=False)["Reseau_Km_Reel"]
                    .mean()
                    .sort_values("Reseau_Km_Reel", ascending=False)
                )
                fig = px.bar(
                    prov_agg,
                    x="Zone",
                    y="Reseau_Km_Reel",
                    color="Zone",
                    text_auto=".0f",
                    labels={"Zone": "Province / Préfecture", "Reseau_Km_Reel": "Kilomètres classés"},
                    title="Réseau routier classé par province / préfecture (km)",
                )
                fig.update_layout(showlegend=False)
                render_plotly(style_figure(fig, 400))
            else:
                st.info("Détail provincial routier disponible sur l'année de référence 2020.")

        with rc2:
            if not reg_nat_routes.empty:
                rn_sorted = reg_nat_routes.sort_values("Date")
                fig = px.line(
                    rn_sorted,
                    x="Date",
                    y="Reseau_Km_Reel",
                    color="Zone",
                    markers=True,
                    labels={"Date": "Date", "Reseau_Km_Reel": "Linéaire routier (km)", "Zone": "Périmètre"},
                    title="Linéaire routier classé : Région Casa–Settat vs National",
                )
                render_plotly(style_figure(fig, 400))


# ============================================================
# 12. CONTEXTE DÉMOGRAPHIQUE & MACRO-ÉCONOMIQUE (06)
# ============================================================

st.divider()
st.header("06 — Contexte démographique et économie des transports")
section_intro(
    "Dynamiques de peuplement (RGPH 1960–2024) et évolution de l'Indice des Prix à la Consommation "
    "du transport et des carburants (HCP 2017–2026)."
)

tab_demo, tab_eco = st.tabs(
    [
        "👥 Démographie, Urbanisation & Ménages (RGPH)",
        "⛽ IPC Transport, Carburants & Indicateurs Macro",
    ]
)

with tab_demo:
    demo_df = filtered_df[filtered_df["Segment"] == "Contexte_Demographique"].copy()
    if demo_df.empty:
        st.info(
            "Aucune observation du segment « Contexte Démographique (RGPH) » dans la sélection actuelle."
        )
    else:
        demo_metrics = {
            "Population totale": "Population_Totale",
            "Nombre de ménages": "Nombre_Menages",
            "Population urbaine": "Population_Urbaine",
            "Taux d'urbanisation (%)": "Taux_Urbanisation_Pct",
        }
        avail_demo = {
            k: v for k, v in demo_metrics.items() if demo_df[v].notna().any()
        }
        chosen_demo_label = st.selectbox(
            "Indicateur démographique",
            options=list(avail_demo.keys()),
            key="demo_metric_select",
        )
        demo_col = avail_demo[chosen_demo_label]
        d_plot = demo_df.dropna(subset=[demo_col]).sort_values("Date")

        fig = px.line(
            d_plot,
            x="Date",
            y=demo_col,
            color="Zone",
            labels={"Date": "Date", demo_col: chosen_demo_label, "Zone": "Territoire"},
            title=f"Trajectoire démographique : {chosen_demo_label}",
        )
        render_plotly(style_figure(fig, 490))
        st.caption(
            "Note : « Grand Casablanca » retrace la série historique métropolitaine (1960–2014), "
            "tandis que les préfectures et provinces détaillent le découpage régional Casablanca–Settat jusqu'en 2024."
        )

with tab_eco:
    eco_df = filtered_df[filtered_df["Segment"] == "Contexte_Economique_IPC"].copy()
    # Si le segment dédié est filtré, on peut aussi lire les colonnes IPC rattachées aux autres segments
    macro_source = eco_df if not eco_df.empty else filtered_df

    ipc_data = macro_source.dropna(
        subset=["IPC_Transport_Base2017", "IPC_Carburants_Base2017"], how="all"
    ).sort_values("Date")

    if ipc_data.empty:
        st.info("Aucune donnée d'IPC Transport ou Carburants disponible sur la période sélectionnée.")
    else:
        if not eco_df.empty:
            ec1, ec2 = st.columns(2)
            with ec1:
                fig = px.line(
                    eco_df.sort_values("Date"),
                    x="Date",
                    y="IPC_Transport_Base2017",
                    color="Zone",
                    labels={
                        "Date": "Date",
                        "IPC_Transport_Base2017": "IPC Transport (Base 100 = 2017)",
                        "Zone": "Ville",
                    },
                    title="Indice des Prix à la Consommation — Transport (Base 2017)",
                )
                fig.add_hline(y=100, line_dash="dot", line_color=THEME["muted"])
                render_plotly(style_figure(fig, 390))

            with ec2:
                fig = px.line(
                    eco_df.sort_values("Date"),
                    x="Date",
                    y="IPC_Carburants_Base2017",
                    color="Zone",
                    labels={
                        "Date": "Date",
                        "IPC_Carburants_Base2017": "IPC Carburants (Base 100 = 2017)",
                        "Zone": "Ville",
                    },
                    title="Indice des Prix à la Consommation — Carburants (Base 2017)",
                )
                fig.add_hline(y=100, line_dash="dot", line_color=THEME["muted"])
                render_plotly(style_figure(fig, 390))
        else:
            annual_macro = (
                ipc_data.groupby("Annee", as_index=False)[
                    ["IPC_Transport_Base2017", "IPC_Carburants_Base2017", "Taux_Chomage_Pct"]
                ]
                .mean()
            )
            fig = px.line(
                annual_macro,
                x="Annee",
                y=["IPC_Transport_Base2017", "IPC_Carburants_Base2017"],
                markers=True,
                labels={"value": "Indice Base 2017", "Annee": "Année", "variable": "Indice"},
                title="Évolution annuelle moyenne des indices IPC Transport & Carburants",
            )
            render_plotly(style_figure(fig, 390))

        macro_summary_cols = [
            c
            for c in [
                "IPC_Transport_Base2017",
                "IPC_Carburants_Base2017",
                "Taux_Chomage_Pct",
                "Taux_Activite_Pct",
                "PIB_Regional_MDH",
            ]
            if c in macro_source.columns and macro_source[c].notna().any()
        ]
        if macro_summary_cols:
            mc_cols = st.columns(len(macro_summary_cols))
            macro_labels = {
                "IPC_Transport_Base2017": "IPC Transport moyen",
                "IPC_Carburants_Base2017": "IPC Carburants moyen",
                "Taux_Chomage_Pct": "Taux de chômage moyen (%)",
                "Taux_Activite_Pct": "Taux d'activité moyen (%)",
                "PIB_Regional_MDH": "Poids / Indice PIB régional",
            }
            for idx, mcol in enumerate(macro_summary_cols):
                mc_cols[idx].metric(
                    macro_labels.get(mcol, mcol),
                    format_number(positive_mean(macro_source[mcol]), 1),
                )


# ============================================================
# 13. SYNTHÈSE ANALYTIQUE ET PRINCIPAUX CONSTATS (07)
# ============================================================

st.divider()
st.header("07 — Synthèse analytique et principaux constats")
section_intro(
    "Constats descriptifs calculés automatiquement à partir des observations actuellement filtrées."
)

ins1, ins2, ins3 = st.columns(3)

with ins1:
    valid_time = (
        comparison_df.dropna(subset=["Temps moyen (min)"])
        if not comparison_df.empty
        else pd.DataFrame()
    )
    if not valid_time.empty:
        high = valid_time.loc[valid_time["Temps moyen (min)"].idxmax()]
        low = valid_time.loc[valid_time["Temps moyen (min)"].idxmin()]
        st.html(
            f"""
            <div class="insight-card">
              <div class="insight-card-title">⏱️ Temps de trajet</div>
              <div class="insight-row">
                <span class="insight-label">Plus long</span>
                <span class="insight-value">{html.escape(str(high['Mode de transport']))} ({high['Temps moyen (min)']:.1f} min)</span>
              </div>
              <div class="insight-row">
                <span class="insight-label">Plus court</span>
                <span class="insight-value">{html.escape(str(low['Mode de transport']))} ({low['Temps moyen (min)']:.1f} min)</span>
              </div>
            </div>
            """
        )
    else:
        st.html(
            """
            <div class="insight-card">
              <div class="insight-card-title">⏱️ Temps de trajet</div>
              <p class="insight-empty">Aucun réseau avec temps de trajet dans la sélection.</p>
            </div>
            """
        )

with ins2:
    valid_sat = (
        comparison_df.dropna(subset=["Saturation moyenne (%)"])
        if not comparison_df.empty
        else pd.DataFrame()
    )
    if not valid_sat.empty:
        high = valid_sat.loc[valid_sat["Saturation moyenne (%)"].idxmax()]
        low = valid_sat.loc[valid_sat["Saturation moyenne (%)"].idxmin()]
        st.html(
            f"""
            <div class="insight-card">
              <div class="insight-card-title">📊 Saturation des réseaux</div>
              <div class="insight-row">
                <span class="insight-label">Plus élevée</span>
                <span class="insight-value">{html.escape(str(high['Mode de transport']))} ({high['Saturation moyenne (%)']:.1f} %)</span>
              </div>
              <div class="insight-row">
                <span class="insight-label">Plus modérée</span>
                <span class="insight-value">{html.escape(str(low['Mode de transport']))} ({low['Saturation moyenne (%)']:.1f} %)</span>
              </div>
            </div>
            """
        )
    else:
        st.html(
            """
            <div class="insight-card">
              <div class="insight-card-title">📊 Saturation des réseaux</div>
              <p class="insight-empty">Aucun réseau avec taux de saturation dans la sélection.</p>
            </div>
            """
        )

with ins3:
    valid_idx = (
        comparison_df.dropna(subset=["Indice Base 100 moyen"])
        if not comparison_df.empty
        else pd.DataFrame()
    )
    if not valid_idx.empty:
        high = valid_idx.loc[valid_idx["Indice Base 100 moyen"].idxmax()]
        low = valid_idx.loc[valid_idx["Indice Base 100 moyen"].idxmin()]
        st.html(
            f"""
            <div class="insight-card">
              <div class="insight-card-title">📈 Dynamique Base 100</div>
              <div class="insight-row">
                <span class="insight-label">Indice moyen max</span>
                <span class="insight-value">{html.escape(str(high['Mode de transport']))} ({high['Indice Base 100 moyen']:.1f})</span>
              </div>
              <div class="insight-row">
                <span class="insight-label">Indice moyen min</span>
                <span class="insight-value">{html.escape(str(low['Mode de transport']))} ({low['Indice Base 100 moyen']:.1f})</span>
              </div>
            </div>
            """
        )
    else:
        st.html(
            """
            <div class="insight-card">
              <div class="insight-card-title">📈 Dynamique Base 100</div>
              <p class="insight-empty">Aucun indice Base 100 disponible dans la sélection.</p>
            </div>
            """
        )

st.html(
    """
<div class="callout-card">
  <strong>Précaution d'interprétation</strong>
  Les écarts entre réseaux reflètent leur vocation (urbaine dense vs corridor interurbain de 65–95 km),
  leur capacité unitaire et leur date de mise en service. Une moyenne agrégée sur plusieurs décennies
  doit toujours être lue au regard de la période active de chaque segment.
</div>
"""
)

st.subheader("Évolution entre la première et la dernière année active de chaque réseau")

change_rows = []
for mode in sorted(transport_comp_source["Mode"].dropna().unique()):
    mode_data = transport_comp_source[transport_comp_source["Mode"] == mode].copy()

    def _first_last_change(col):
        s = (
            mode_data[mode_data[col] > 0]
            .groupby("Annee")[col]
            .mean()
            .dropna()
            .sort_index()
        )
        if len(s) >= 2:
            return (
                int(s.index[0]),
                int(s.index[-1]),
                safe_pct_change(float(s.iloc[0]), float(s.iloc[-1])),
            )
        return None, None, None

    y0_f, y1_f, chg_flux = _first_last_change("Usagers_ou_Vehicules_Jour_Estime")
    y0_t, y1_t, chg_time = _first_last_change("Temps_Trajet_Moyen_Min")
    y0_s, y1_s, chg_sat = _first_last_change("Taux_Saturation_Pct")

    first_y = next((y for y in [y0_f, y0_t, y0_s] if y is not None), None)
    last_y = next((y for y in [y1_f, y1_t, y1_s] if y is not None), None)

    if first_y is not None and last_y is not None:
        change_rows.append(
            {
                "Réseau": mode,
                "Première année active": first_y,
                "Dernière année active": last_y,
                "Variation du flux journalier (%)": chg_flux,
                "Variation du temps moyen (%)": chg_time,
                "Variation de la saturation (%)": chg_sat,
            }
        )

if change_rows:
    change_df = pd.DataFrame(change_rows)
    render_dataframe(styled_table(change_df.round(2)))
    st.caption(
        "Variations calculées entre la première et la dernière année disposant de valeurs strictement positives "
        "dans la sélection courante."
    )
else:
    st.caption(
        "Sélectionnez au moins deux années actives sur un réseau de transport pour calculer les variations."
    )


# ============================================================
# 14. QUALITÉ, MÉTHODES ET TRAÇABILITÉ DES DONNÉES (08)
# ============================================================

st.divider()
st.header("08 — Fiabilité, traçabilité et qualité des données")
section_intro(
    "Examen du statut des observations, des méthodes de reconstruction statistique, "
    "de la complétude des variables et des sources officielles."
)

q1, q2 = st.columns([1.1, 1])

status_data = (
    filtered_df["Statut_Label"]
    .fillna("Non renseigné")
    .replace("", "Non renseigné")
    .value_counts()
    .rename_axis("Statut")
    .reset_index(name="Nombre")
)
status_total = status_data["Nombre"].sum()
status_data["Pourcentage"] = (
    status_data["Nombre"] / status_total * 100 if status_total else 0
)

with q1:
    fig = px.pie(
        status_data,
        names="Statut",
        values="Nombre",
        hole=0.56,
        color="Statut",
        color_discrete_map=STATUS_COLORS,
        title="Répartition des observations par statut de donnée",
    )
    fig.update_traces(
        textposition="auto",
        textinfo="percent",
        insidetextfont=dict(color="#FFFFFF", size=12),
        outsidetextfont=dict(color=THEME["navy"], size=12),
        marker=dict(line=dict(color=THEME["surface"], width=2)),
        hovertemplate="<b>%{label}</b><br>Observations : %{value}<br>Part : %{percent}<extra></extra>",
    )
    render_plotly(style_figure(fig, 430))

with q2:
    st.markdown("#### Répartition par statut")
    render_dataframe(
        status_data.style.format({"Pourcentage": "{:.2f}%"}),
    )

    m_c1, m_c2 = st.columns(2)
    source_count = (
        filtered_df["Source_Reference"].dropna().nunique()
        if "Source_Reference" in filtered_df.columns
        else 0
    )
    method_count = (
        filtered_df["Methode_Estimation"].dropna().nunique()
        if "Methode_Estimation" in filtered_df.columns
        else 0
    )
    m_c1.metric("Sources distinctes", source_count)
    m_c2.metric("Méthodes statistiques", method_count)

    obs_breakdown = (
        filtered_df["Type_Observation_Label"]
        .value_counts()
        .rename_axis("Type d'observation")
        .reset_index(name="Observations")
    )
    render_dataframe(styled_table(obs_breakdown))

st.subheader("Contrôle de couverture des principaux indicateurs")

quality_columns_map = {
    "Flux journalier (Usagers_ou_Vehicules_Jour_Estime)": "Usagers_ou_Vehicules_Jour_Estime",
    "Voyageurs mensuels (Voyageurs_Mois)": "Voyageurs_Mois",
    "Indice Base 100 (Indice_Frequentation_Base100)": "Indice_Frequentation_Base100",
    "Temps de trajet moyen (Temps_Trajet_Moyen_Min)": "Temps_Trajet_Moyen_Min",
    "Taux de saturation (Taux_Saturation_Pct)": "Taux_Saturation_Pct",
    "Linéaire réseau (Reseau_Km_Reel)": "Reseau_Km_Reel",
    "Tarif moyen (Tarif_Moyen_MAD)": "Tarif_Moyen_MAD",
    "Population totale (Population_Totale)": "Population_Totale",
    "Immatriculations nouvelles (Immatriculations_Nouvelles)": "Immatriculations_Nouvelles",
    "Parc automobile total (Parc_Automobile_Total)": "Parc_Automobile_Total",
    "Accidents corporels (Nombre_Accidents)": "Nombre_Accidents",
    "IPC Transport Base 2017 (IPC_Transport_Base2017)": "IPC_Transport_Base2017",
}

quality_rows = []
for label, col in quality_columns_map.items():
    if col in filtered_df.columns:
        values = pd.to_numeric(filtered_df[col], errors="coerce")
        non_null = int(values.notna().sum())
        quality_rows.append(
            {
                "Indicateur": label,
                "Valeurs renseignées": non_null,
                "Couverture (%)": round(non_null / len(filtered_df) * 100, 1)
                if len(filtered_df)
                else 0.0,
                "Valeurs positives (> 0)": int((values > 0).sum()),
                "Valeurs égales à zéro": int((values == 0).sum()),
                "Non applicable / manquant": int(values.isna().sum()),
            }
        )

quality_df = pd.DataFrame(quality_rows)
render_dataframe(styled_table(quality_df))
st.caption(
    "Note : dans une base multi-segments consolidée, une valeur non renseignée correspond généralement "
    "à un indicateur non applicable au segment concerné (ex. pas de taux de saturation sur une série démographique RGPH)."
)

st.subheader("Sources officielles de données")
section_intro(
    "Inventaire complet des 18 sources officielles consolidées dans la base de données "
    "(segments couverts, périodes et volumes d'observations)."
)

official_sources_df = pd.DataFrame(
    [
        ("HCP RGPH / Archives Démographiques", "Contexte_Demographique", "1960-01 → 2024-12", 2568),
        ("NARSA / METL / DRET / Archives Historiques", "Parc_Automobile", "1965-01 → 2023-12", 2052),
        ("MTL / NARSA Bilans Provinciaux", "Securite_Routiere", "2016-01 → 2020-12", 384),
        ("Casa Transports / RATP Dev Casablanca", "Tramway_Casa, Busway_Casa, TCSP_Casa_Combine", "2012-01 → 2025-12", 252),
        ("MEE / HCP Annuaires Statistiques", "Reseau_Routier_Terrestre", "2017-01 → 2024-12", 240),
        ("HCP Base de Données Statistiques (IPC Base 2017)", "Contexte_Economique_IPC", "2017-01 → 2026-08", 232),
        ("M'dina Bus / Cour des Comptes", "Bus_Casa", "2006-01 → 2018-12", 132),
        ("Wilaya / Ministère de l'Intérieur / HCP", "Taxi_Casa", "2003-01 → 2014-12", 120),
        ("MEE/DGR Recensement Circulation Routière & ADM", "Autoroute_A3_A31", "2017-01 → 2025-12", 108),
        ("ADM Rapports Financiers", "Autoroutes_National_ADM", "2019-01 → 2025-12", 84),
        ("ONCF / AMMC Rapports annuels", "Train_National_ONCF", "2019-01 → 2025-12", 84),
        ("ONCF / AMMC Rapports annuels (modèle corridor TNR)", "TNR_Casa_Settat", "2019-01 → 2025-12", 84),
        ("Gendarmerie Royale / HCP", "Securite_Routiere", "2007-01 → 2013-12", 84),
        ("MEE/DGR Postes Permanents de Comptage", "Trafic_Routier_Postes_Permanents", "2018-01 → 2024-12", 84),
        ("RATC / ECI Al Baida / HCP", "Bus_Casa", "1997-01 → 2003-12", 84),
        ("Casabus Alsa / ECI Al Baida / HCP", "Bus_Casa", "2019-01 → 2022-12", 48),
        ("M'dina Bus / ECI Al Baida / HCP", "Bus_Casa", "2004-01 → 2009-12", 48),
        ("ONCF / HCP Annuaire Statistique Régional 2023", "Train_Regional_ONCF", "2023-01 → 2023-12", 36),
    ],
    columns=[
        "Source officielle (Source_Reference)",
        "Segments couverts",
        "Période",
        "Lignes",
    ],
)

render_dataframe(styled_table(official_sources_df), height=668)
st.caption(
    f"Total consolidé : {len(official_sources_df)} sources officielles · "
    f"{int(official_sources_df['Lignes'].sum()):,} observations mensuelles.".replace(",", " ")
)

st.subheader("Référentiel des sources et méthodes d'estimation")
source_cols = [
    c
    for c in [
        "Famille",
        "Mode",
        "Statut_Label",
        "Methode_Estimation",
        "Source_Reference",
    ]
    if c in filtered_df.columns
]
sources_df = (
    filtered_df[source_cols]
    .drop_duplicates()
    .sort_values(source_cols)
    .rename(
        columns={
            "Mode": "Segment / Réseau",
            "Statut_Label": "Statut",
            "Methode_Estimation": "Méthode d'estimation / construction",
            "Source_Reference": "Source de référence",
        }
    )
    if source_cols
    else pd.DataFrame()
)
render_dataframe(styled_table(sources_df))


# ============================================================
# 15. ESPACES RÉSERVÉS AUX CONTRIBUTIONS DU GROUPE (09)
# ============================================================

st.divider()
st.header("09 — Cartographie territoriale et contributions du groupe")
section_intro(
    "Espaces prévus pour intégrer les productions complémentaires des membres du projet."
)

with st.expander("🗺️ Cartographie des infrastructures"):
    st.info(
        "Espace réservé à la carte interactive. "
        "À intégrer ici : code de la carte, coordonnées géographiques "
        "et données validées par le membre responsable."
    )

with st.expander("📈 Analyses complémentaires"):
    st.info(
        "Espace réservé aux analyses complémentaires : graphiques, "
        "résultats statistiques, modélisations économétriques et conclusions "
        "transmis par les autres membres."
    )

with st.expander("📚 Sources complémentaires et documentation du groupe"):
    st.markdown("#### Documents du projet")
    st.markdown(
        """
    - Rapports et analyses des membres.
    - Sources officielles et références statistiques (HCP, Casa Transports, ONCF, ADM, NARSA, MEE/DGR).
    - Documentation technique et méthodologique.
    - Présentations et livrables finaux.
    """
    )

    st.markdown("#### Ajouter des documents")
    uploaded_files = st.file_uploader(
        "Importer des documents (PDF, Word, PowerPoint, Excel)",
        type=["pdf", "docx", "pptx", "xlsx"],
        accept_multiple_files=True,
        key="group_documents",
    )

    if uploaded_files:
        st.success(f"{len(uploaded_files)} document(s) importé(s).")
        for idx, file in enumerate(uploaded_files):
            st.write(f"📄 {file.name}")
            st.download_button(
                label=f"Télécharger {file.name}",
                data=file.getvalue(),
                file_name=file.name,
                key=f"download_{idx}_{file.name}",
            )

    st.caption(
        "Les fichiers importés sont disponibles pendant la session en cours. "
        "Pour les conserver durablement, un stockage externe ou serveur devra être configuré."
    )


# ============================================================
# 16. EXPLORATION ET EXPORTATION DES DONNÉES (10)
# ============================================================

st.divider()
st.header("10 — Exploration et exportation des données")
section_intro(
    "Consultez la table d'observations correspondant aux filtres actifs "
    "et exportez l'intégralité du sous-ensemble sélectionné en CSV."
)

internal_helper_cols = {
    "Mode",
    "Famille",
    "Mode_Transport_Label",
    "Statut_Label",
    "Type_Observation_Label",
    "Est_Benchmark_National",
}
export_columns = [c for c in filtered_df.columns if c not in internal_helper_cols]

with st.expander("Afficher un aperçu interactif des données filtrées"):
    selected_preview_cols = st.multiselect(
        "Colonnes à afficher dans le tableau (vide = toutes les colonnes du CSV)",
        options=export_columns,
        default=[],
        placeholder=f"Toutes les colonnes ({len(export_columns)})",
        key="preview_cols_select",
    )
    cols_to_show = selected_preview_cols if selected_preview_cols else export_columns
    preview_df = filtered_df[cols_to_show].copy()
    if "Date" in preview_df.columns:
        preview_df["Date"] = preview_df["Date"].dt.strftime("%Y-%m")
    render_dataframe(preview_df)

export_df = filtered_df[export_columns].copy()
if "Date" in export_df.columns:
    export_df["Date"] = export_df["Date"].dt.strftime("%Y-%m")

csv_bytes = export_df.to_csv(index=False).encode("utf-8-sig")

st.download_button(
    label=f"⬇️ Télécharger les {len(export_df):,} observations filtrées (CSV)".replace(",", " "),
    data=csv_bytes,
    file_name="mobilite_casa_settat_donnees_filtrees.csv",
    mime="text/csv",
)


# ============================================================
# 17. CADRE MÉTHODOLOGIQUE (11)
# ============================================================

st.divider()
st.header("11 — Cadre méthodologique et périmètre de l'étude")

with st.expander("Méthodologie et précautions d'interprétation"):
    st.html(
        f"""
    <div class="methodology-section">
        <h3>Méthodologie et architecture de la base consolidée</h3>

        <p>
            <strong>Périmètre géographique :</strong>
            Région Casablanca–Settat (préfectures, provinces, corridors métropolitains) et référentiels nationaux de cadrage.
        </p>

        <p>
            <strong>Période couverte :</strong>
            {min_year_all}–{max_year_all} ({total_obs_all_fmt} observations mensuelles · 48 variables).
        </p>

        <p><strong>Familles de segments étudiées (16 segments) :</strong></p>
        <ul>
            <li><strong>Mobilité &amp; Réseaux Régionaux :</strong> Tramway de Casablanca (T1–T4), Busway (BW1–BW2), TCSP Combiné, Bus Urbain (M'dina Bus / Casabus Alsa), Taxis, Train TNR Casa–Berrechid–Settat, Train Régional ONCF (gares provinciales), Autoroutes A3–A31, Postes permanents de comptage routier.</li>
            <li><strong>Benchmarks Nationaux :</strong> Train National ONCF et Autoroutes Nationales ADM (séries de cadrage à ne pas additionner aux flux locaux).</li>
            <li><strong>Parc, Infrastructure &amp; Sécurité :</strong> Parc automobile et immatriculations nouvelles, Réseau routier classé, Sécurité routière (accidents, décès, blessés).</li>
            <li><strong>Contexte Démo &amp; Économique :</strong> Démographie intercensitaire RGPH (1960–2024) et Indices des Prix à la Consommation Transport &amp; Carburants (HCP Base 2017, jusqu'en 2026).</li>
        </ul>

        <p><strong>Précautions d'analyse :</strong></p>
        <ul>
            <li><strong>Non-additivité :</strong> Ne jamais sommer les flux de voyageurs et de véhicules, ni sommer les séries provinciales avec leur total régional (« Casablanca–Settat », « Grand Casablanca ») ou avec « TCSP Combiné ».</li>
            <li><strong>Statuts différenciés :</strong> La base distingue explicitement les observations directes (RGPH, IPC HCP, comptages mensuels), les désagrégations mensuelles conservant les totaux annuels officiels, les interpolations PCHIP et les estimations modélisées.</li>
            <li><strong>Mois pré-ouverture :</strong> Les valeurs nulles antérieures à la mise en service d'une infrastructure (ex. Tramway avant déc. 2012, Busway avant mars 2024) sont exclues du calcul des moyennes d'exploitation.</li>
        </ul>
    </div>
    """
    )


# ============================================================
# 18. PIED DE PAGE
# ============================================================

st.divider()
st.html(
    f"""
<div class="footer">
    <div class="footer-title">MOBILITY INSIGHTS — CASABLANCA–SETTAT</div>
    <div>Projet d'analyse de données · Base consolidée {min_year_all}–{max_year_all} (16 segments · 48 indicateurs)</div>
    <div>Développé avec Python, Streamlit, Pandas et Plotly</div>
</div>
"""
)
