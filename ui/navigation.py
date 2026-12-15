"""
Architecture de navigation multipage — Mobility Insights Casablanca–Settat.

Organise l'application en 5 catégories métier via `st.navigation` et `st.Page`.
Les modules futurs (09 Prévisions, 10 Détection des anomalies, 11 Simulation de scénarios)
sont réservés en interne dans `RESERVED_FUTURE_MODULES` et ne sont jamais exposés en pages vides.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import streamlit as st


@dataclass(frozen=True)
class PageSpec:
    code: str
    category: str
    title: str
    nav_label: str
    script_path: str
    url_path: str
    icon: str
    uses_global_filters: bool = True
    is_default: bool = False


# Architecture complète des 13 pages fonctionnelles actives
ACTIVE_PAGES: tuple[PageSpec, ...] = (
    # ── PILOTAGE STRATÉGIQUE ─────────────────────────────────────────────────
    PageSpec(
        code="01",
        category="PILOTAGE STRATÉGIQUE",
        title="01 — Tableau de bord stratégique",
        nav_label="01 — Tableau de bord",
        script_path="pages/strategic_dashboard.py",
        url_path="tableau-de-bord",
        icon=":material/dashboard:",
        uses_global_filters=True,
        is_default=True,
    ),
    PageSpec(
        code="02",
        category="PILOTAGE STRATÉGIQUE",
        title="02 — Cartographie territoriale",
        nav_label="02 — Cartographie SIG",
        script_path="pages/territorial_analysis.py",
        url_path="cartographie-territoriale",
        icon=":material/map:",
        uses_global_filters=False,
    ),
    # ── ANALYSE DES MOBILITÉS ────────────────────────────────────────────────
    PageSpec(
        code="03",
        category="ANALYSE DES MOBILITÉS",
        title="03 — Dynamique temporelle des déplacements",
        nav_label="03 — Dynamique temporelle",
        script_path="pages/temporal_dynamics.py",
        url_path="dynamique-temporelle",
        icon=":material/timeline:",
        uses_global_filters=True,
    ),
    PageSpec(
        code="04",
        category="ANALYSE DES MOBILITÉS",
        title="04 — Performance comparative des réseaux",
        nav_label="04 — Performance réseaux",
        script_path="pages/network_performance.py",
        url_path="performance-reseaux",
        icon=":material/bar_chart:",
        uses_global_filters=True,
    ),
    PageSpec(
        code="05",
        category="ANALYSE DES MOBILITÉS",
        title="05 — Tendances et trajectoires historiques",
        nav_label="05 — Trajectoires annuelles",
        script_path="pages/historical_trends.py",
        url_path="trajectoires-historiques",
        icon=":material/trending_up:",
        uses_global_filters=True,
    ),
    PageSpec(
        code="06",
        category="ANALYSE DES MOBILITÉS",
        title="06 — Parc automobile, réseau routier et sécurité routière",
        nav_label="06 — Parc, routes & sécurité",
        script_path="pages/road_safety.py",
        url_path="parc-routes-securite",
        icon=":material/directions_car:",
        uses_global_filters=True,
    ),
    PageSpec(
        code="07",
        category="ANALYSE DES MOBILITÉS",
        title="07 — Contexte démographique et économique",
        nav_label="07 — Démographie & économie",
        script_path="pages/economic_context.py",
        url_path="contexte-demographique-economique",
        icon=":material/public:",
        uses_global_filters=True,
    ),
    # ── DATA SCIENCE & INTELLIGENCE PRÉDICTIVE ───────────────────────────────
    PageSpec(
        code="08",
        category="DATA SCIENCE & INTELLIGENCE PRÉDICTIVE",
        title="08 — Analyse statistique avancée",
        nav_label="08 — Analyse statistique",
        script_path="pages/statistical_intelligence.py",
        url_path="analyse-statistique",
        icon=":material/query_stats:",
        uses_global_filters=False,
    ),
    PageSpec(
        code="09",
        category="DATA SCIENCE & INTELLIGENCE PRÉDICTIVE",
        title="09 — Prévisions et intelligence prédictive",
        nav_label="09 — Prévisions & ML",
        script_path="pages/forecasting.py",
        url_path="previsions-mobilite",
        icon=":material/auto_graph:",
        uses_global_filters=False,
    ),
    # ── AIDE À LA DÉCISION ───────────────────────────────────────────────────
    PageSpec(
        code="12",
        category="AIDE À LA DÉCISION",
        title="12 — Synthèse analytique et recommandations",
        nav_label="12 — Synthèse & constats",
        script_path="pages/analytical_summary.py",
        url_path="synthese-recommandations",
        icon=":material/insights:",
        uses_global_filters=True,
    ),
    # ── DONNÉES & TRANSPARENCE ───────────────────────────────────────────────
    PageSpec(
        code="13",
        category="DONNÉES & TRANSPARENCE",
        title="13 — Fiabilité et traçabilité des données",
        nav_label="13 — Fiabilité & qualité",
        script_path="pages/data_quality.py",
        url_path="fiabilite-qualite",
        icon=":material/verified:",
        uses_global_filters=True,
    ),
    PageSpec(
        code="14",
        category="DONNÉES & TRANSPARENCE",
        title="14 — Exploration et exportation",
        nav_label="14 — Explorateur & export",
        script_path="pages/data_explorer.py",
        url_path="exploration-export",
        icon=":material/table_view:",
        uses_global_filters=True,
    ),
    PageSpec(
        code="15",
        category="DONNÉES & TRANSPARENCE",
        title="15 — Méthodologie et sources",
        nav_label="15 — Méthodologie & sources",
        script_path="pages/methodology.py",
        url_path="methodologie-sources",
        icon=":material/menu_book:",
        uses_global_filters=False,
    ),
    PageSpec(
        code="16",
        category="DONNÉES & TRANSPARENCE",
        title="16 — À propos et contributions du groupe",
        nav_label="16 — À propos & groupe",
        script_path="pages/about.py",
        url_path="a-propos-groupe",
        icon=":material/groups:",
        uses_global_filters=False,
    ),
)

# Modules futurs réservés en interne (NON exposés dans st.navigation tant qu'ils ne sont pas implémentés)
RESERVED_FUTURE_MODULES: tuple[dict[str, str], ...] = (
    {
        "code": "10",
        "category": "DATA SCIENCE & INTELLIGENCE PRÉDICTIVE",
        "title": "10 — Détection des anomalies",
        "planned_script": "pages/anomaly_detection.py",
        "status": "reserved",
    },
    {
        "code": "11",
        "category": "DATA SCIENCE & INTELLIGENCE PRÉDICTIVE",
        "title": "11 — Simulation de scénarios",
        "planned_script": "pages/scenario_simulator.py",
        "status": "reserved",
    },
)

PAGES_BY_URL: dict[str, PageSpec] = {p.url_path: p for p in ACTIVE_PAGES}


def build_navigation_map() -> dict[str, list[Any]]:
    """Construit le dictionnaire groupé `{catégorie: [st.Page, ...]}` pour `st.navigation`."""
    grouped: dict[str, list[Any]] = {}
    for spec in ACTIVE_PAGES:
        page_obj = st.Page(
            spec.script_path,
            title=spec.nav_label,
            icon=spec.icon,
            url_path=spec.url_path,
            default=spec.is_default,
        )
        grouped.setdefault(spec.category, []).append(page_obj)
    return grouped


def get_page_spec_by_url(url_path: str) -> PageSpec:
    return PAGES_BY_URL.get(url_path, ACTIVE_PAGES[0])
