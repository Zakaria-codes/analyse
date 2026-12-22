"""
Bibliothèque de composants UI réutilisables — Mobility Insights Casablanca–Settat.

Fournit des composants standardisés et accessibles :
  - page_header (fil d'Ariane, titre, objectif analytique, badges contexte)
  - section_header / section_intro
  - kpi_row / kpi_card (libellé, valeur, unité, période, fiabilité, variation valide)
  - insight_card
  - reliability_banner
  - methodological_note / callout
  - source_caption
  - empty_state
  - export_csv_button
  - page_footer
"""

from __future__ import annotations

import html
import re
from typing import Any

import pandas as pd
import streamlit as st

_AUDIT_TAG_RE = re.compile(
    r"\s*(?:\((?:AUD|MI)-\d{3}(?:\s*[,;/–-]\s*(?:AUD|MI)-\d{3})*\)|(?:AUD|MI)-\d{3}\s*[:—-]\s*)"
)


def sanitize_ui_text(text: str) -> str:
    """Retire les identifiants internes de tickets d'audit (AUD-xxx / MI-xxx) des textes affichés à l'utilisateur."""
    if not text:
        return ""
    cleaned = _AUDIT_TAG_RE.sub(" ", str(text))
    cleaned = re.sub(r"\s+([,.;:?!])", r"\1", cleaned)
    cleaned = re.sub(r"  +", " ", cleaned)
    return cleaned.strip()


def page_header(
    category: str,
    title: str,
    objective: str,
    period_str: str | None = None,
    n_obs: int | None = None,
    official_anchored_pct: float | None = None,
    extra_chips: list[tuple[str, str]] | None = None,
) -> None:
    """Affiche un en-tête de page institutionnel uniforme avec fil d'Ariane et contexte."""
    chips_html = []
    if period_str:
        chips_html.append(f'<span class="mi-chip mi-chip-teal">Période : {html.escape(period_str)}</span>')
    if n_obs is not None:
        obs_fmt = f"{n_obs:,}".replace(",", " ")
        chips_html.append(f'<span class="mi-chip">{obs_fmt} observations</span>')
    if official_anchored_pct is not None:
        tone_cls = "mi-chip-teal" if official_anchored_pct >= 60.0 else "mi-chip-amber"
        chips_html.append(f'<span class="mi-chip {tone_cls}">Directes + bilans désagrégés : {official_anchored_pct:.1f} %</span>')
    for chip_text, chip_cls in extra_chips or []:
        chips_html.append(f'<span class="mi-chip {html.escape(chip_cls)}">{html.escape(chip_text)}</span>')

    chips_block = f'<div class="mi-context-chips">{"".join(chips_html)}</div>' if chips_html else ""
    st.html(
        f"""
        <div class="mi-page-header">
            <div class="mi-breadcrumb">{html.escape(category)} <span class="sep">/</span> {html.escape(title)}</div>
            <h1 class="mi-page-title">{html.escape(title)}</h1>
            <p class="mi-page-objective">{html.escape(objective)}</p>
            {chips_block}
        </div>
        """
    )


def section_header(title: str, subtitle: str = "") -> None:
    """Affiche un titre de sous-section hiérarchisé sémantiquement (<h2>, AUD-055)."""
    sub_html = f'<p class="mi-section-sub">{html.escape(subtitle)}</p>' if subtitle else ""
    st.html(
        f"""
        <div class="mi-section-header">
            <h2 class="mi-section-title">{html.escape(title)}</h2>
            {sub_html}
        </div>
        """
    )


def section_intro(text: str) -> None:
    """Compatibilité avec les modules existants (ex. Section 09 SIG)."""
    st.markdown(f'<p class="mi-section-sub" style="margin-bottom:0.75rem;">{html.escape(text)}</p>', unsafe_allow_html=True)


def kpi_row(items: list[dict[str, Any]]) -> None:
    """
    Affiche une grille uniforme de cartes KPI responsives.
    Chaque élément supporte : label, value, unit, period, reliability, delta, delta_tone, tone.
    """
    if not items:
        return
    cards = []
    for it in items:
        tone = str(it.get("tone", "default"))
        tone_cls = f"tone-{tone}" if tone in ("teal", "amber", "success", "error") else ""
        label = html.escape(str(it.get("label", "")))
        value = html.escape(str(it.get("value", "—")))
        unit = html.escape(str(it.get("unit", "")))
        unit_html = f'<span class="mi-kpi-unit">{unit}</span>' if unit else ""

        delta_html = ""
        delta = it.get("delta")
        if delta is not None and str(delta).strip() != "":
            d_tone = str(it.get("delta_tone", "neu"))
            delta_html = f'<div class="mi-kpi-delta {html.escape(d_tone)}">{html.escape(str(delta))}</div>'

        meta_parts = []
        if it.get("period"):
            meta_parts.append(html.escape(str(it["period"])))
        if it.get("reliability"):
            meta_parts.append(html.escape(str(it["reliability"])))
        meta_html = f'<div class="mi-kpi-meta">{" · ".join(meta_parts)}</div>' if meta_parts else ""

        cards.append(
            f"""
            <div class="mi-kpi-card {tone_cls}">
                <div>
                    <div class="mi-kpi-label">{label}</div>
                    <div class="mi-kpi-value-row">
                        <span class="mi-kpi-value">{value}</span>
                        {unit_html}
                    </div>
                    {delta_html}
                </div>
                {meta_html}
            </div>
            """
        )

    st.html(f'<div class="mi-kpi-grid">{"".join(cards)}</div>')


def insight_card(
    title: str,
    body: str,
    category: str = "",
    meta: str = "",
    tone: str = "teal",
) -> None:
    """Carte de constat analytique sobre et structurée."""
    tone_cls = f"tone-{tone}" if tone in ("amber", "error", "navy") else ""
    cat_html = f'<div class="mi-insight-cat">{html.escape(sanitize_ui_text(category))}</div>' if category else ""
    meta_html = f'<div class="mi-insight-meta">{html.escape(sanitize_ui_text(meta))}</div>' if meta else ""
    st.html(
        f"""
        <div class="mi-insight-card {tone_cls}">
            {cat_html}
            <div class="mi-insight-title">{html.escape(sanitize_ui_text(title))}</div>
            <div class="mi-insight-body">{html.escape(sanitize_ui_text(body))}</div>
            {meta_html}
        </div>
        """
    )


def recommendation_card(
    priority: str,
    axis: str,
    finding: str,
    action: str,
    scope: str,
    indicator_period: str,
    limits: str,
) -> None:
    """Carte structurée et lisible pour une recommandation prioritaire (remplace les tableaux tronqués)."""
    is_high = priority.lower().startswith("élev") or priority.lower().startswith("elev")
    badge_cls = "high" if is_high else "mod"
    tone_cls = "tone-amber" if is_high else "tone-teal"
    st.html(
        f"""
        <div class="mi-rec-card {tone_cls}">
            <div class="mi-rec-header">
                <span class="mi-rec-badge {badge_cls}">Priorité {html.escape(sanitize_ui_text(priority))}</span>
                <span class="mi-rec-axis">{html.escape(sanitize_ui_text(axis))}</span>
            </div>
            <div class="mi-rec-finding">{html.escape(sanitize_ui_text(finding))}</div>
            <div class="mi-rec-action"><strong>Action recommandée :</strong> {html.escape(sanitize_ui_text(action))}</div>
            <div class="mi-rec-meta">
                <span><strong>Périmètre :</strong> {html.escape(sanitize_ui_text(scope))}</span>
                <span>·</span>
                <span><strong>Indicateur :</strong> {html.escape(sanitize_ui_text(indicator_period))}</span>
            </div>
            <div class="mi-rec-limits"><strong>Fiabilité &amp; limites :</strong> {html.escape(sanitize_ui_text(limits))}</div>
        </div>
        """
    )


def callout_box(title: str, text: str, warning: bool = False) -> None:
    cls = "mi-callout mi-callout-warn" if warning else "mi-callout"
    st.html(
        f'<div class="{cls}"><strong>{html.escape(sanitize_ui_text(title))} :</strong> '
        f"{html.escape(sanitize_ui_text(text))}</div>"
    )


def reliability_banner(df_subset: pd.DataFrame, extra_note: str = "") -> dict[str, float | int]:
    """Affiche un bandeau accessible résumant la composition de fiabilité (hors zéros pré-ouverture confondus)."""
    from src.provenance import compute_provenance_breakdown

    if df_subset is None or df_subset.empty:
        return {
            "official_pct": 0.0,
            "mixed_pct": 0.0,
            "estimated_pct": 0.0,
            "anchored_pct": 0.0,
            "direct_verified_n": 0,
            "rows_with_verified_cells": 0,
            "verified_cells_n": 0,
            "direct_declared_n": 0,
            "calculated_n": 0,
            "structural_zero_n": 0,
            "active_rows": 0,
        }

    pb = compute_provenance_breakdown(df_subset)
    n = pb["total_rows"]
    active_n = pb["active_rows"]
    direct_ver_n = pb["direct_verified_n"]
    verified_cells_n = int(pb.get("verified_cells_n", 0))
    direct_dec_n = pb["direct_declared_n"]
    calc_n = pb["calculated_n"]
    struct_z_n = pb["structural_zero_n"]
    mix_n = pb["mixed_n"]
    interp_n = pb["interpolated_n"]
    mod_n = pb["modeled_n"]

    denom = max(1, active_n) if active_n > 0 else max(1, n)
    off_pct = float((direct_ver_n + direct_dec_n + calc_n) / denom * 100.0) if active_n > 0 else 0.0
    mix_pct = float(mix_n / denom * 100.0) if active_n > 0 else 0.0
    est_pct = float((interp_n + mod_n) / denom * 100.0) if active_n > 0 else 0.0
    anchored_pct = off_pct + mix_pct

    n_sources = int(df_subset["Source_Reference"].dropna().nunique()) if "Source_Reference" in df_subset.columns else 0
    note_txt = f" · {html.escape(extra_note)}" if extra_note else ""
    pills = [
        f'<span class="mi-rel-pill official">Déclarées directes / calculées (actives) : {off_pct:.1f} %</span>',
        f'<span class="mi-rel-pill mixed">Mixtes (bilans désagrégés) : {mix_pct:.1f} %</span>',
        f'<span class="mi-rel-pill estimated">Interpolées ({interp_n}) / modélisées ({mod_n}) : {est_pct:.1f} %</span>',
    ]
    if direct_ver_n > 0:
        pills.insert(
            0,
            f'<span class="mi-rel-pill official">Primaires vérifiées : {direct_ver_n} ligne(s) ({verified_cells_n} cell.)</span>',
        )
    if struct_z_n > 0:
        pills.append(
            f'<span class="mi-rel-pill estimated">Lignes pré-ouverture (exploitation nulle) : {struct_z_n}</span>'
        )

    st.html(
        f"""
        <div class="mi-reliability-bar">
            <div class="mi-rel-pills">
                {"".join(pills)}
            </div>
            <div><strong>{n:,}</strong> obs. ({active_n:,} actives) · <strong>{n_sources}</strong> source(s){note_txt}</div>
        </div>
        """.replace(",", " ")
    )
    return {
        "official_pct": round(off_pct, 1),
        "mixed_pct": round(mix_pct, 1),
        "estimated_pct": round(est_pct, 1),
        "anchored_pct": round(anchored_pct, 1),
        "direct_verified_n": direct_ver_n,
        "rows_with_verified_cells": direct_ver_n,
        "verified_cells_n": verified_cells_n,
        "direct_declared_n": direct_dec_n,
        "calculated_n": calc_n,
        "structural_zero_n": struct_z_n,
        "active_rows": active_n,
    }


def methodological_note(title: str, body_markdown: str, expanded: bool = False) -> None:
    """Encart pliable pour les précisions méthodologiques sans encombrer les résultats clés."""
    with st.expander(title, expanded=expanded):
        st.markdown(body_markdown)


def source_caption(sources: str, limitations: str = "") -> None:
    text = f"**Sources :** {sources}"
    if limitations:
        text += f" · **Limites :** {limitations}"
    st.caption(text)


def empty_state(title: str, guidance: str) -> None:
    """État vide uniforme et actionnable lorsque les filtres ne retournent aucune observation."""
    st.html(
        f"""
        <div class="mi-empty-state">
            <div class="mi-empty-title">{html.escape(title)}</div>
            <p class="mi-empty-desc">{html.escape(guidance)}</p>
        </div>
        """
    )


def export_csv_button(
    df_out: pd.DataFrame,
    filename: str,
    label: str = "Exporter les données (CSV)",
    key: str = "",
) -> None:
    if df_out is None or df_out.empty:
        return
    csv_bytes = df_out.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label=label,
        data=csv_bytes,
        file_name=filename,
        mime="text/csv",
        key=key or f"export_{filename}",
    )


def page_footer(min_year: int = 1960, max_year: int = 2026, df_full: pd.DataFrame | None = None) -> None:
    src_df = df_full if df_full is not None else st.session_state.get("_mi_full_df")
    if isinstance(src_df, pd.DataFrame) and not src_df.empty:
        from ui.data_context import INTERNAL_HELPER_COLS

        n_seg = int(src_df["Segment"].nunique()) if "Segment" in src_df.columns else 16
        n_vars = len([c for c in src_df.columns if c not in INTERNAL_HELPER_COLS])
        n_src = int(src_df["Source_Reference"].dropna().nunique()) if "Source_Reference" in src_df.columns else 18
        meta_line = f"Base consolidée {min_year}–{max_year} · {n_seg} segments · {n_vars} variables · {n_src} sources consolidées"
    else:
        meta_line = f"Base consolidée {min_year}–{max_year} · 16 segments · 48 variables · 18 sources consolidées"
    st.html(
        f"""
        <div class="mi-footer">
            <div><strong>MOBILITY INSIGHTS — CASABLANCA–SETTAT</strong> · Plateforme d'intelligence territoriale &amp; statistique</div>
            <div>{html.escape(meta_line)}</div>
        </div>
        """
    )
