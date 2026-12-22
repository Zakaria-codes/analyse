"""
Tests Streamlit AppTest sur les 8 pages consolidées et les cas limites critiques
(colonnes optionnelles absentes, jeu mono-année, absence de codes internes).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from ui.navigation import ACTIVE_PAGES

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("page_spec", ACTIVE_PAGES, ids=[p.url_path for p in ACTIVE_PAGES])
def test_all_8_pages_render_without_exception_via_apptest(page_spec) -> None:
    """Chaque page consolidée (01 à 08) se rend sans exception via Streamlit AppTest."""
    script_path = ROOT / page_spec.script_path
    at = AppTest.from_file(str(script_path), default_timeout=45)
    at.run()
    assert not at.exception, f"Exception sur {page_spec.script_path}: {at.exception}"


def test_aud049_missing_optional_column_does_not_crash_page_01() -> None:
    """AUD-049 : retirer Indice_Frequentation_Base100 ne doit pas lever de KeyError sur la page 01."""
    from ui.data_context import load_mobility_dataset

    df_full = load_mobility_dataset().drop(columns=["Indice_Frequentation_Base100"], errors="ignore")
    at = AppTest.from_file(str(ROOT / "pages" / "strategic_dashboard.py"), default_timeout=30)
    at.session_state["_mi_full_df"] = df_full
    at.session_state["_mi_filtered_df"] = df_full
    at.run()
    assert not at.exception, f"KeyError inattendu sur Page 01 : {at.exception}"
    assert any("Indice_Frequentation_Base100" in w.value for w in at.warning)


def test_aud050_single_year_dataset_does_not_crash_page_06_stats_and_page_08_explorer() -> None:
    """AUD-050 : un extrait mono-année (2025 uniquement) ne doit pas lever StreamlitInvalidMinMaxError sur les pages 06 et 08."""
    from ui.data_context import load_mobility_dataset

    df_2025 = load_mobility_dataset()
    df_2025 = df_2025[df_2025["Annee"] == 2025].head(12).copy()
    assert df_2025["Annee"].nunique() == 1

    for page_script in ("statistical_intelligence.py", "data_explorer.py"):
        at = AppTest.from_file(str(ROOT / "pages" / page_script), default_timeout=30)
        at.session_state["_mi_full_df"] = df_2025
        at.session_state["_mi_filtered_df"] = df_2025
        at.run()
        assert not at.exception, f"Crash mono-année sur {page_script} : {at.exception}"

        # Cas extrême : 1 seule ligne 2025
        df_1row = df_2025.head(1).copy()
        at1 = AppTest.from_file(str(ROOT / "pages" / page_script), default_timeout=30)
        at1.session_state["_mi_full_df"] = df_1row
        at1.session_state["_mi_filtered_df"] = df_1row
        at1.run()
        assert not at1.exception, f"Crash 1-ligne sur {page_script} : {at1.exception}"
