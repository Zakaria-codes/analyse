"""
Architecture consolidée de navigation multipage — Mobility Insights Casablanca–Settat.

Organise l'application en exactement 8 pages fonctionnelles réparties en 4 catégories métier
via `st.navigation` et `st.Page` (100 % visibles au-dessus du pli dans la barre latérale,
sans bouton « View more », sans doublon entre pages).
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


# Architecture cible : exactement 8 pages fonctionnelles numérotées de 01 à 08 (4 catégories)
ACTIVE_PAGES: tuple[PageSpec, ...] = (
    # ── PILOTAGE & DÉCISION ──────────────────────────────────────────────────
    PageSpec(
        code="01",
        category="PILOTAGE & DÉCISION",
        title="01 — Synthèse & Recommandations",
        nav_label="01 — Synthèse & décisions",
        script_path="pages/strategic_dashboard.py",
        url_path="tableau-de-bord",
        icon=":material/dashboard:",
        uses_global_filters=True,
        is_default=True,
    ),
    PageSpec(
        code="02",
        category="PILOTAGE & DÉCISION",
        title="02 — Cartographie territoriale (SIG)",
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
        title="03 — Réseaux de transport",
        nav_label="03 — Réseaux de transport",
        script_path="pages/temporal_dynamics.py",
        url_path="reseaux-transport",
        icon=":material/timeline:",
        uses_global_filters=True,
    ),
    PageSpec(
        code="04",
        category="ANALYSE DES MOBILITÉS",
        title="04 — Motorisation, routes & sécurité",
        nav_label="04 — Parc, routes & sécurité",
        script_path="pages/road_safety.py",
        url_path="parc-routes-securite",
        icon=":material/directions_car:",
        uses_global_filters=True,
    ),
    PageSpec(
        code="05",
        category="ANALYSE DES MOBILITÉS",
        title="05 — Contexte démographique & économique",
        nav_label="05 — Démographie & économie",
        script_path="pages/economic_context.py",
        url_path="contexte-demographique-economique",
        icon=":material/public:",
        uses_global_filters=True,
    ),
    # ── DATA SCIENCE & PRÉVISION ─────────────────────────────────────────────
    PageSpec(
        code="06",
        category="DATA SCIENCE & PRÉVISION",
        title="06 — Analyse statistique ciblée",
        nav_label="06 — Analyse statistique",
        script_path="pages/statistical_intelligence.py",
        url_path="analyse-statistique",
        icon=":material/query_stats:",
        uses_global_filters=False,
    ),
    PageSpec(
        code="07",
        category="DATA SCIENCE & PRÉVISION",
        title="07 — Prévisions et scénarios",
        nav_label="07 — Prévisions & scénarios",
        script_path="pages/forecasting.py",
        url_path="previsions-mobilite",
        icon=":material/auto_graph:",
        uses_global_filters=False,
    ),
    # ── DONNÉES & MÉTHODOLOGIE ───────────────────────────────────────────────
    PageSpec(
        code="08",
        category="DONNÉES & MÉTHODOLOGIE",
        title="08 — Données, qualité & sources",
        nav_label="08 — Données & sources",
        script_path="pages/data_explorer.py",
        url_path="donnees-methodologie",
        icon=":material/verified:",
        uses_global_filters=True,
    ),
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
