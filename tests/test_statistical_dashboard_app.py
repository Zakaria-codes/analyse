"""Streamlit integration coverage for the complete statistical dashboard."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_statistical_dashboard_renders_each_analysis_pole() -> None:
    page = Path(__file__).resolve().parents[1] / "pages" / "statistical_intelligence.py"
    app = AppTest.from_file(str(page), default_timeout=240).run()

    expected_headings = {
        "Exploration statistique": "Synthèse statistique du jeu de données",
        "Relations et dépendances": "Analyse des corrélations et dépendances",
        "Analyse temporelle": "Analyse avancée des séries temporelles",
        "Inférence et modélisation": "Statistiques inférentielles et tests d'hypothèses",
        "Fiabilité et conclusions": "Fiabilité statistique, couverture et analyse de sensibilité",
    }

    for pole, heading in expected_headings.items():
        if app.radio(key="stat_active_pole").value != pole:
            app.radio(key="stat_active_pole").set_value(pole)
            app.run()
        assert not app.exception, [exc.message for exc in app.exception]
        assert any(heading in item.value for item in app.subheader)
