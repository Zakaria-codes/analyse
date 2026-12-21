"""Behavior tests for shared filters, page layout, navigation, and theme."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pandas as pd

import ui.filters as filters
import ui.layouts as layouts
import ui.navigation as navigation
import ui.theme as theme


def _mobility_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Annee": [2020, 2020, 2021, 2021, 2022],
            "Famille": [
                "Mobilité & Réseaux Régionaux",
                "Mobilité & Réseaux Régionaux",
                "Parc Auto, Routes & Sécurité",
                "Parc Auto, Routes & Sécurité",
                "Mobilité & Réseaux Régionaux",
            ],
            "Mode": ["Tramway", "Busway", "Road", "Road", "Train"],
            "Zone": ["Casa", "Casa", "Settat", "Berrechid", "Settat"],
            "Statut_Label": [
                "Réelle officielle",
                "Mixte (bilan réel + désagrégation)",
                "Réelle officielle",
                "Estimée par modèle",
                "Réelle officielle",
            ],
            "Statut_Donnee": [
                "Reelle_Officielle",
                "Mixte_Reelle_Estimee",
                "Reelle_Officielle",
                "Estimee_Modele",
                "Reelle_Officielle",
            ],
            "Mois": [1, 2, 3, 4, 3],
            "Est_Benchmark_National": [False, False, False, False, True],
            "value": [10, 20, 30, 40, 50],
        }
    )


class _Sidebar:
    def __init__(self, state: dict[str, object], click_button: bool = False) -> None:
        self.state = state
        self.click_button = click_button
        self.calls: list[tuple[str, str, object]] = []

    def divider(self) -> None:
        self.calls.append(("divider", "", None))

    def markdown(self, body: str, **kwargs: object) -> None:
        self.calls.append(("markdown", "", body))

    def warning(self, body: str) -> None:
        self.calls.append(("warning", "", body))

    def caption(self, body: str) -> None:
        self.calls.append(("caption", "", body))

    def selectbox(self, label: str, options: list[object], *, key: str, **kwargs: object) -> object:
        self.calls.append(("selectbox", label, list(options)))
        return self.state[key]

    def slider(self, label: str, *, key: str, **kwargs: object) -> object:
        self.calls.append(("slider", label, kwargs))
        return self.state[key]

    def multiselect(self, label: str, *, options: list[object], key: str, **kwargs: object) -> list[object]:
        self.calls.append(("multiselect", label, list(options)))
        return self.state[key]

    def checkbox(self, label: str, *, key: str, **kwargs: object) -> bool:
        self.calls.append(("checkbox", label, self.state[key]))
        return bool(self.state[key])

    def button(self, label: str, *, on_click=None, args=(), **kwargs: object) -> bool:
        self.calls.append(("button", label, None))
        if self.click_button and on_click is not None:
            on_click(*args)
            return True
        return False

    def expander(self, *args: object, **kwargs: object) -> "_Sidebar":
        return self

    def __enter__(self) -> "_Sidebar":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def _install_filter_ui(monkeypatch, state: dict[str, object], click_button: bool = False) -> _Sidebar:
    sidebar = _Sidebar(state, click_button=click_button)
    monkeypatch.setattr(filters.st, "session_state", state)
    monkeypatch.setattr(filters.st, "sidebar", sidebar)
    monkeypatch.setattr(filters.st, "multiselect", sidebar.multiselect)
    monkeypatch.setattr(filters.st, "checkbox", sidebar.checkbox)
    return sidebar


def test_sidebar_filters_restore_dependent_state_and_apply_calendar_filters(monkeypatch) -> None:
    frame = _mobility_frame()
    state: dict[str, object] = {
        "_gf_year_range": (2021, 2022),
        "_gf_families": ["Parc Auto, Routes & Sécurité"],
        "_gf_modes": ["Road"],
        "_gf_zones": ["Settat"],
        "_gf_statuses": ["Réelle officielle"],
        "_gf_months": [3],
        "_gf_exclude_national": True,
    }
    sidebar = _install_filter_ui(monkeypatch, state)
    monkeypatch.setattr(filters.st, "html", lambda body: None)

    result = filters.render_sidebar_global_filters(frame)

    assert result["value"].tolist() == [30]
    assert state["mi_families"] == ["Parc Auto, Routes & Sécurité"]
    assert state["mi_modes"] == ["Road"]
    assert state["mi_zones"] == ["Settat"]
    assert state["mi_months"] == [3]
    assert state["_gf_year_range"] == (2021, 2022)
    assert ("multiselect", "Mode / Segment", ["Road"]) in sidebar.calls
    assert ("multiselect", "Territoire / Zone", ["Berrechid", "Settat"]) in sidebar.calls
    assert ("multiselect", "Mois", [1, 2, 3, 4]) in sidebar.calls


def test_sidebar_handles_invalid_and_single_year_datasets(monkeypatch) -> None:
    invalid_sidebar = _install_filter_ui(monkeypatch, {})
    invalid = filters.render_sidebar_global_filters(pd.DataFrame({"Annee": ["x", None]}))
    assert invalid.empty
    assert any(call[0] == "warning" for call in invalid_sidebar.calls)

    state: dict[str, object] = {}
    sidebar = _install_filter_ui(monkeypatch, state)
    monkeypatch.setattr(filters.st, "html", lambda body: None)
    frame = _mobility_frame().query("Annee == 2022")

    result = filters.render_sidebar_global_filters(frame)

    assert result["value"].tolist() == [50]
    assert not any(call[0] == "slider" for call in sidebar.calls)
    assert any("Année unique disponible : **2022**" in str(call[2]) for call in sidebar.calls)


def test_sidebar_without_filters_shows_stats_and_returns_persisted_selection(monkeypatch) -> None:
    frame = _mobility_frame()
    state: dict[str, object] = {"_gf_year_range": (2021, 2022), "_gf_exclude_national": True}
    sidebar = _install_filter_ui(monkeypatch, state)

    result = filters.render_sidebar_global_filters(frame, show_filters=False)

    assert result["value"].tolist() == [30, 40]
    assert any(call[0] == "markdown" and "observations consolidées" in str(call[2]) for call in sidebar.calls)
    assert not any(call[0] in {"selectbox", "multiselect", "slider"} for call in sidebar.calls)


def test_sidebar_reset_button_restores_complete_dataset(monkeypatch) -> None:
    frame = _mobility_frame()
    state: dict[str, object] = {"_gf_modes": ["not present"], "_gf_year_range": (2021, 2022)}
    sidebar = _install_filter_ui(monkeypatch, state, click_button=True)
    monkeypatch.setattr(filters.st, "html", lambda body: None)

    result = filters.render_sidebar_global_filters(frame)

    assert len(result) == len(frame)
    assert state["_gf_year_range"] == (2020, 2022)
    assert state["_gf_modes"] == []
    assert state["mi_modes"] == []
    assert state["_gf_exclude_national"] is False
    assert any(call[0] == "button" and call[1] == "Réinitialiser les filtres" for call in sidebar.calls)


def test_active_filter_bar_escapes_summary_and_reports_filtered_count(monkeypatch) -> None:
    frame = _mobility_frame()
    state: dict[str, object] = {"_gf_modes": ["<script>alert(1)</script>"]}
    monkeypatch.setattr(filters.st, "session_state", state)
    rendered: list[str] = []
    monkeypatch.setattr(filters.st, "html", rendered.append)

    filters.render_active_filters_bar(frame, frame.iloc[:2])

    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered[0]
    assert "<script>" not in rendered[0]
    assert "<strong>2</strong> obs. retenues" in rendered[0]


def test_shared_frames_reuses_session_data_and_loads_fallback(monkeypatch) -> None:
    full, filtered = _mobility_frame(), _mobility_frame().iloc[:2]
    monkeypatch.setattr(layouts.st, "session_state", {"_mi_full_df": full, "_mi_filtered_df": filtered})
    reused_full, reused_filtered = layouts.get_shared_frames()
    assert reused_full is full
    assert reused_filtered is filtered

    state: dict[str, object] = {}
    calls: list[str] = []
    monkeypatch.setattr(layouts.st, "session_state", state)
    monkeypatch.setattr(layouts, "load_mobility_dataset", lambda: calls.append("load") or full)
    monkeypatch.setattr(layouts, "init_filter_state", lambda df: calls.append("init"))
    monkeypatch.setattr(layouts, "apply_global_filters", lambda df: df.iloc[:3])

    loaded_full, loaded_filtered = layouts.get_shared_frames()

    assert calls == ["load", "init"]
    assert loaded_full is full
    assert len(loaded_filtered) == 3


def test_standard_page_shell_renders_header_filters_and_empty_state(monkeypatch) -> None:
    full = _mobility_frame()
    filtered = full.iloc[:0]
    monkeypatch.setattr(layouts, "get_shared_frames", lambda: (full, filtered))
    calls: list[tuple[str, object]] = []
    monkeypatch.setattr(layouts, "page_header", lambda **kwargs: calls.append(("header", kwargs)))
    monkeypatch.setattr(layouts, "render_active_filters_bar", lambda a, b: calls.append(("filters", len(b))))
    monkeypatch.setattr(layouts, "empty_state", lambda *args: calls.append(("empty", args)))
    monkeypatch.setattr(layouts, "page_footer", lambda: calls.append(("footer", None)))

    result = layouts.render_standard_page_shell("Category", "Title", "Objective")

    assert result is None
    assert [name for name, _ in calls] == ["header", "filters", "empty", "footer"]
    assert calls[0][1]["period_str"] == "—"
    assert calls[0][1]["n_obs"] == 0

    calls.clear()
    monkeypatch.setattr(layouts, "get_shared_frames", lambda: (full, full))
    success = layouts.render_standard_page_shell(
        "Category", "Title", "Objective", show_active_filters=False, require_non_empty=False
    )
    assert success == (full, full)
    assert [name for name, _ in calls] == ["header"]
    assert calls[0][1]["n_obs"] == len(full)


def test_navigation_has_fourteen_valid_pages_and_falls_back_to_default(monkeypatch) -> None:
    pages = navigation.ACTIVE_PAGES
    assert len(pages) == 14
    assert len({page.url_path for page in pages}) == 14
    assert all((Path(__file__).resolve().parents[1] / page.script_path).is_file() for page in pages)
    assert [p for p in pages if p.is_default] == [pages[0]]
    assert navigation.get_page_spec_by_url(pages[4].url_path) is pages[4]
    assert navigation.get_page_spec_by_url("/unknown") is pages[0]

    captured: list[tuple[str, dict[str, object]]] = []
    monkeypatch.setattr(
        navigation.st,
        "Page",
        lambda path, **kwargs: captured.append((path, kwargs)) or SimpleNamespace(**kwargs),
    )
    grouped = navigation.build_navigation_map()

    assert list(grouped) == list(dict.fromkeys(page.category for page in pages))
    assert sum(map(len, grouped.values())) == 14
    assert [path for path, _ in captured] == [page.script_path for page in pages]
    assert captured[0][1]["default"] is True
    assert all(not kwargs["default"] for _, kwargs in captured[1:])


def test_theme_injects_css_and_tolerates_missing_stylesheet(monkeypatch, tmp_path: Path) -> None:
    css_file = tmp_path / "styles.css"
    css_file.write_text(".theme-test { color: #123456; }", encoding="utf-8")
    monkeypatch.setattr(theme, "STYLES_PATH", css_file)
    rendered: list[tuple[str, dict[str, object]]] = []
    monkeypatch.setattr(theme.st, "markdown", lambda body, **kwargs: rendered.append((body, kwargs)))

    theme.inject_global_styles()

    assert rendered == [("<style>.theme-test { color: #123456; }</style>", {"unsafe_allow_html": True})]
    css_file.unlink()
    rendered.clear()
    theme.inject_global_styles()
    assert rendered == []
    assert theme._read_css_file(str(css_file), 0, 0) == ""
