"""
Module Streamlit autonome — Analyse statistique avancée et intelligence des mobilités.

Point d'entrée public :
    render_statistical_intelligence_section(df: pd.DataFrame) -> None

Organisé en 10 onglets analytiques rigoureux :
  1. Synthèse statistique
  2. Distributions et variabilité
  3. Corrélations et dépendances
  4. Séries temporelles
  5. Saisonnalité
  6. Tests d'hypothèses
  7. Régression et facteurs explicatifs
  8. Analyse multivariée
  9. Fiabilité et incertitude
 10. Conclusions statistiques
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.correlation_analysis import (
    PRECONFIGURED_RESEARCH_PAIRS,
    build_aligned_indicator_panel,
    compute_correlation_matrix,
    compute_lagged_cross_correlation,
    compute_partial_correlation,
    compute_raw_vs_detrended_correlation,
)
from src.descriptive_statistics import (
    compute_ecdf,
    compute_group_comparison,
    compute_indicator_descriptive_profile,
    compute_kde_curve,
)
from src.hypothesis_testing import (
    compare_multiple_groups,
    compare_two_groups,
    run_chi_square_independence,
)
from src.indicator_registry import (
    INDICATOR_REGISTRY,
    RELIABILITY_MODES,
    extract_clean_indicator_frame,
    get_indicator_spec,
    registry_as_dataframe,
)
from src.multivariate_analysis import (
    PROVINCIAL_INDICATORS,
    build_provincial_multivariate_table,
    run_pca_analysis,
    run_territorial_clustering,
)
from src.regression_analysis import run_explanatory_regression
from src.seasonality_analysis import (
    MONTH_NAMES_FR,
    compare_seasonality_across_modes,
    compare_seasonality_across_periods,
    compute_seasonality_profile,
)
from src.statistical_insights import (
    generate_automated_statistical_insights,
    insights_to_dataframe,
)
from src.statistical_reliability import (
    compare_reliability_modes_sensitivity,
    moving_block_bootstrap_ci,
)
from src.statistical_validation import (
    check_indicator_pair_validity,
    run_full_statistical_audit,
)
from src.statistical_visualization import (
    PALETTE_SEQ,
    STAT_COLORS,
    plot_acf_pacf_chart,
    plot_correlation_heatmap,
    plot_decomposition_panels,
    plot_dendrogram_plotly,
    plot_ecdf_chart,
    plot_group_distribution,
    plot_histogram_kde,
    plot_lag_correlation_bars,
    plot_pca_scree_and_biplot,
    plot_quantiles_chart,
    plot_regression_diagnostics,
    plot_scatter_with_trendline,
    plot_seasonal_profile_chart,
    plot_time_series_with_ma,
    plot_year_month_heatmap,
)
from src.time_series_analysis import (
    compute_acf_pacf,
    compute_decomposition,
    compute_stationarity_tests,
    compute_time_series_metrics,
    detect_structural_breaks,
    prepare_regular_time_series,
)
from ui.chart_theme import apply_plotly_theme, render_dataframe, render_plotly
from ui.data_context import INTERNAL_HELPER_COLS

PLOTLY_CONFIG = {"displaylogo": False, "responsive": True}


def _render_plot(fig: go.Figure) -> None:
    render_plotly(fig, config=PLOTLY_CONFIG)


def _render_df(frame: pd.DataFrame, hide_index: bool = True) -> None:
    render_dataframe(frame, hide_index=hide_index)


_INTERNAL_APP_HELPER_COLS = INTERNAL_HELPER_COLS


@st.cache_data(show_spinner=False, max_entries=4)
def _cached_audit(df: pd.DataFrame) -> dict[str, Any]:
    raw_cols = [c for c in df.columns if c not in _INTERNAL_APP_HELPER_COLS]
    return run_full_statistical_audit(df[raw_cols])


@st.cache_data(show_spinner=False, max_entries=8)
def _cached_insights(
    df: pd.DataFrame,
    reliability_mode: str,
    year_range: tuple[int, int],
) -> list[Any]:
    return generate_automated_statistical_insights(df, reliability_mode=reliability_mode, year_range=year_range)


def _fmt_num(val: float | None, decimals: int = 2, suffix: str = "") -> str:
    if val is None or (isinstance(val, float) and not np.isfinite(val)):
        return "—"
    return f"{val:,.{decimals}f}{suffix}".replace(",", " ")


def _csv_download(df_out: pd.DataFrame, filename: str, label: str = "Exporter en CSV", key: str = "") -> None:
    if df_out is None or df_out.empty:
        return
    csv_bytes = df_out.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label=label,
        data=csv_bytes,
        file_name=filename,
        mime="text/csv",
        key=key or f"dl_{filename}",
    )


def _render_reliability_strip(rel: dict[str, Any], extra_note: str = "") -> None:
    """Affiche une bande synthétique de traçabilité et de fiabilité au-dessus des résultats."""
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Effectif valide (n)", f"{rel.get('n_valid', 0):,}".replace(",", " "))
    c2.metric("Part officielle directe", f"{rel.get('official_pct', 0.0):.1f} %")
    c3.metric("Part mixte / reconstruite", f"{rel.get('mixed_pct', 0.0) + rel.get('interpolated_pct', 0.0) + rel.get('estimated_pct', 0.0):.1f} %")
    c4.metric("Période couverte", rel.get("period_str", "—"))
    sources_txt = ", ".join(rel.get("sources", [])[:3]) or "Non renseignée"
    note_line = f"**Sources :** {sources_txt} · **Territoires :** {rel.get('n_territories', 0)} · **Segments :** {rel.get('n_segments', 0)}"
    if extra_note:
        note_line += f" · {extra_note}"
    st.caption(note_line)


def render_statistical_intelligence_section(df: pd.DataFrame, show_banner: bool = True) -> None:
    """
    Affiche la section complète « Analyse statistique avancée et intelligence des mobilités »
    en 10 onglets autonomes, réutilisables et connectés au dataset original sans le modifier.
    """
    if show_banner:
        st.markdown(
            """
            <div style="background:linear-gradient(135deg,#132F3E 0%,#1B4154 100%);
                    padding:1.25rem 1.5rem;border-radius:12px;margin-bottom:1rem;color:#FFFFFF;">
            <div style="font-size:0.78rem;letter-spacing:0.08em;text-transform:uppercase;color:#9CE3DA;font-weight:600;">
                Intelligence statistique &amp; aide à la décision scientifique
            </div>
            <div style="margin:0.25rem 0 0.4rem 0;color:#FFFFFF;font-size:1.52rem;font-weight:700;line-height:1.25;">
                Analyse statistique avancée et intelligence des mobilités
            </div>
            <p style="margin:0;color:#DCE8EE;font-size:0.92rem;line-height:1.45;">
                Moteur statistique rigoureux sur
                <span style="background:rgba(255,255,255,0.14);color:#E6F7F5;padding:0.1rem 0.4rem;border-radius:4px;font-family:monospace;font-size:0.86rem;">mobilite_casa_settat_final.csv</span>
                (1960–2026) : statistiques descriptives, corrélations brutes vs détrendées, séries temporelles, saisonnalité,
                tests d'hypothèses, régressions validées chronologiquement, ACP/clustering territorial et analyse de fiabilité.
            </p>
        </div>
            """,
            unsafe_allow_html=True,
        )

    if df is None or df.empty:
        st.error("Le dataset principal est vide ou introuvable.")
        return

    # ── Barre de filtres dynamiques transverses ──────────────────────────────
    years_all = pd.to_numeric(df["Annee"], errors="coerce").dropna().astype(int)
    min_y, max_y = int(years_all.min()), int(years_all.max())

    indicator_keys = list(INDICATOR_REGISTRY.keys())
    ind_labels = {k: f"{v.label_fr} ({v.unit})" for k, v in INDICATOR_REGISTRY.items()}

    with st.container(border=True):
        st.markdown("##### Paramètres statistiques et périmètre d'analyse")
        f1, f2, f3, f4 = st.columns([2.2, 1.5, 1.3, 1.1])
        with f1:
            selected_indicator = st.selectbox(
                "Indicateur principal",
                options=indicator_keys,
                format_func=lambda k: ind_labels[k],
                index=indicator_keys.index("monthly_passengers"),
                key="stat_main_indicator",
            )
        with f2:
            reliability_mode = st.selectbox(
                "Mode de fiabilité des données",
                options=list(RELIABILITY_MODES.keys()),
                format_func=lambda k: RELIABILITY_MODES[k]["label_fr"],
                index=2,
                key="stat_rel_mode",
            )
        with f3:
            corr_method = st.selectbox(
                "Méthode de corrélation",
                options=["spearman", "pearson", "kendall"],
                format_func=lambda m: {"pearson": "Pearson (linéaire)", "spearman": "Spearman (rangs)", "kendall": "Kendall (τ)"}[m],
                index=0,
                key="stat_corr_method",
            )
        with f4:
            alpha = st.selectbox(
                "Seuil α",
                options=[0.01, 0.05, 0.10],
                format_func=lambda a: f"α = {a:.2f}",
                index=1,
                key="stat_alpha",
            )

        spec = get_indicator_spec(selected_indicator)
        native_df = extract_clean_indicator_frame(
            df, indicator_key=selected_indicator, reliability_mode=reliability_mode, exclude_national=True, exclude_composite=True
        )
        avail_segments = sorted(native_df["Segment"].dropna().unique().tolist()) if not native_df.empty else list(spec.native_segments)
        avail_zones = sorted(native_df["Zone"].dropna().unique().tolist()) if not native_df.empty else []

        g1, g2, g3, g4 = st.columns([1.8, 1.4, 1.5, 1.3])
        with g1:
            # AUD-050 : éviter StreamlitInvalidMinMaxError lorsqu'une seule année est présente (min_y == max_y)
            if min_y >= max_y:
                year_range = (min_y, max_y)
                st.text_input("Année disponible (unique)", value=str(min_y), disabled=True, key="stat_year_single")
                st.caption("Une seule année disponible dans cet extrait : le curseur multi-annuel est désactivé.")
            else:
                default_start = max(min_y, min(2000, max_y))
                if default_start >= max_y:
                    default_start = min_y
                year_range = st.slider(
                    "Plage d'années",
                    min_value=min_y,
                    max_value=max_y,
                    value=(default_start, max_y),
                    key="stat_year_range",
                )
        with g2:
            selected_segments = st.multiselect(
                "Mode / Segment (natif)",
                options=avail_segments,
                default=avail_segments[:1] if len(avail_segments) > 1 and selected_indicator in ("monthly_passengers", "saturation_rate", "daily_flow") else avail_segments,
                key="stat_segments",
            )
        with g3:
            selected_zones = st.multiselect(
                "Zone géographique (optionnel)",
                options=avail_zones,
                default=[],
                key="stat_zones",
            )
        with g4:
            selected_months = st.multiselect(
                "Mois (optionnel)",
                options=list(range(1, 13)),
                format_func=lambda m: MONTH_NAMES_FR[m],
                default=[],
                key="stat_months",
            )

    # Extraction nettoyée principale pour l'indicateur actif
    profile_bundle = compute_indicator_descriptive_profile(
        df,
        indicator_key=selected_indicator,
        reliability_mode=reliability_mode,
        segments=selected_segments or None,
        zones=selected_zones or None,
        year_range=year_range,
        months=selected_months or None,
        confidence_level=1.0 - alpha,
    )
    clean_df = profile_bundle["data"]
    summary = profile_bundle["summary"]
    reliability = profile_bundle["reliability"]
    unit_conflict = bool(profile_bundle.get("unit_conflict", False))
    homogeneous_subgroups = profile_bundle.get("homogeneous_subgroups", [])

    def _unit_for_frequency(ind_spec, freq_code: str) -> str:
        """AUD-029 : adapte l'unité affichée à la fréquence d'agrégation (mensuelle vs annuelle)."""
        if freq_code != "YS":
            return ind_spec.unit
        if ind_spec.valid_aggregation == "sum":
            u = ind_spec.unit
            if "/mois" in u:
                return u.replace("/mois", "/an")
            if "mensuel" in u.lower():
                return u.replace("mensuels", "annuels").replace("mensuelles", "annuelles")
            return f"{u} / an"
        if ind_spec.valid_aggregation == "last":
            return f"{ind_spec.unit} (fin d'année)"
        return ind_spec.unit

    eff_zone_filter = selected_zones[0] if len(selected_zones) == 1 else None
    eff_months_filter = selected_months or None
    scope_desc = (
        f"Années : **{year_range[0]}–{year_range[1]}** · Mode : **{RELIABILITY_MODES[reliability_mode]['short_label']}** · "
        f"Segments : **{', '.join(selected_segments) if selected_segments else 'Tous natifs'}** · "
        f"Zones : **{', '.join(selected_zones) if selected_zones else 'Toutes'}** · "
        f"Mois : **{', '.join(MONTH_NAMES_FR[m] for m in selected_months) if selected_months else 'Tous (1–12)'}**"
    )


    # ── Navigation hiérarchisée en 5 pôles thématiques (exécution paresseuse) ──
    STAT_POLES = [
        "Exploration statistique",
        "Relations et dépendances",
        "Analyse temporelle",
        "Inférence et modélisation",
        "Fiabilité et conclusions",
    ]
    active_pole = st.radio(
        "Pôle d'analyse statistique",
        options=STAT_POLES,
        horizontal=True,
        key="stat_active_pole",
    )

    if active_pole == "Exploration statistique":
        t_a, t_b = st.tabs(["1. Synthèse statistique", "2. Distributions & variabilité"])
        with t_a:
            st.subheader("Synthèse statistique du jeu de données et de l'indicateur sélectionné")
            audit = _cached_audit(df)

            k1, k2, k3, k4, k5 = st.columns(5)
            k1.metric("Observations totales", f"{audit['n_rows']:,}".replace(",", " "))
            k2.metric("Variables / Segments", f"{audit['n_cols']} col. / {audit['n_segments']} seg.")
            k3.metric("Doublons / Infinis", f"{audit['key_duplicates']} / {audit['infinite_values_total']}")
            k4.metric("Couverture historique", f"{audit['year_min']}–{audit['year_max']}")
            k5.metric("Part officielle directe", f"{audit['overall_seasonality_audit']['official_direct_pct']:.1f} %")

            st.markdown(f"#### Indicateur actif : {spec.label_fr} (`{spec.column}`)")
            st.info(
                f"**Nature :** {spec.stock_or_flow.capitalize()} · **Unité :** {spec.unit} · "
                f"**Agrégation valide :** `{spec.valid_aggregation}` · **Granularité :** {spec.geographic_granularity} / {spec.temporal_granularity}\n\n"
                f"**Limites documentées :** {spec.statistical_limitations}"
            )
            _render_reliability_strip(reliability)

            if unit_conflict or bool(profile_bundle.get("geographic_overlap_detected", False)):
                if unit_conflict:
                    st.error(
                        "**Conflit d'unités physiques détecté (AUD-003) :** la sélection mélange des flux en "
                        "`voyageurs/jour` et en `véhicules/jour`. Aucune moyenne ni intervalle de confiance global "
                        "n'est calculé sur cet agrégat hétérogène ; consultez les sous-groupes homogènes ci-dessous."
                    )
                else:
                    st.error(
                        "**Chevauchement hiérarchique parent/enfant détecté (AUD-019) :** la sélection explicite "
                        "mélange des territoires emboîtés (ex. Région + Préfecture/Province). Aucun agrégat global "
                        "n'est calculé ; comparez les territoires séparément ci-dessous."
                    )
                for note in summary.get("notes", []):
                    st.warning(note)
                if homogeneous_subgroups:
                    sg_rows = [
                        {
                            "Sous-groupe homogène": sg["label"],
                            "Unité": sg["unit"],
                            "n": sg["n"],
                            "Moyenne": _fmt_num(sg["summary"].get("mean")),
                            "Médiane": _fmt_num(sg["summary"].get("median")),
                            "Écart-type": _fmt_num(sg["summary"].get("std")),
                            "IQR": _fmt_num(sg["summary"].get("iqr")),
                        }
                        for sg in homogeneous_subgroups
                    ]
                    _render_df(pd.DataFrame(sg_rows), hide_index=True)
            elif summary["n_valid"] == 0:
                st.warning("Aucune observation valide pour cet indicateur avec les filtres sélectionnés. Élargissez la plage d'années ou le mode de fiabilité.")
            else:
                m1, m2, m3, m4, m5, m6 = st.columns(6)
                m1.metric("Moyenne", _fmt_num(summary["mean"]), help=f"Unité : {spec.unit}")
                m2.metric("Médiane", _fmt_num(summary["median"]))
                m3.metric("Écart-type", _fmt_num(summary["std"]))
                m4.metric("CV (%)", _fmt_num(summary["cv_pct"], 1, " %"))
                m5.metric("IQR (Q3 − Q1)", _fmt_num(summary["iqr"]))
                m6.metric("Asymétrie / Kurt.", f"{_fmt_num(summary['skewness'], 2)} / {_fmt_num(summary['excess_kurtosis'], 2)}")

                if summary["ci_low"] is not None:
                    ci_txt = f"IC {int((1 - alpha) * 100)} % paramétrique de la moyenne : **[{_fmt_num(summary['ci_low'])} ; {_fmt_num(summary['ci_high'])}]** ({spec.unit})."
                    if summary["block_boot_ci_low"] is not None:
                        ci_txt += f" · IC Block Bootstrap (autocorrélation) : **[{_fmt_num(summary['block_boot_ci_low'])} ; {_fmt_num(summary['block_boot_ci_high'])}]**."
                    st.caption(ci_txt)
                for note in summary.get("notes", []):
                    st.warning(note)

            with st.expander("Registre centralisé des indicateurs et garde-fous anti-double comptage", expanded=False):
                reg_df = registry_as_dataframe()
                _render_df(reg_df, hide_index=True)
                _csv_download(reg_df, "registre_indicateurs_mobilite.csv", "Exporter le registre (CSV)", key="dl_reg")

            with st.expander("Audit de complétude par segment & colonnes macro diffusées", expanded=False):
                _render_df(audit["segment_completeness"], hide_index=True)
                st.markdown("**Colonnes macroéconomiques/démographiques recopiées hors segment natif (neutralisées par le registre) :**")
                _render_df(audit["broadcast_macro"], hide_index=True)

        with t_b:
            st.subheader(f"Distributions et variabilité — {spec.label_fr}")
            _render_reliability_strip(reliability)

            if unit_conflict:
                st.warning(
                    "Distributions globales bloquées (AUD-003) : sélectionnez soit des segments de transport collectif "
                    "(voyageurs/jour), soit des segments routiers (véhicules/jour) pour éviter de mélanger deux unités."
                )
            elif clean_df.empty or summary["n_valid"] < 2:
                st.warning("Données insuffisantes (< 2 observations) pour afficher les distributions.")
            else:
                d_col1, d_col2 = st.columns(2)
                with d_col1:
                    kde_df = compute_kde_curve(clean_df["_value"])
                    fig_hist = plot_histogram_kde(
                        clean_df["_value"],
                        kde_df,
                        summary,
                        label=spec.label_fr,
                        unit=spec.unit,
                        subtitle=f"n = {summary['n_valid']} | Officiel : {reliability['official_pct']:.1f} % | Période : {reliability['period_str']}",
                    )
                    _render_plot(fig_hist)
                with d_col2:
                    ecdf_df = compute_ecdf(clean_df["_value"])
                    fig_ecdf = plot_ecdf_chart(
                        ecdf_df,
                        label=spec.label_fr,
                        unit=spec.unit,
                        subtitle=f"Médiane : {_fmt_num(summary['median'])} {spec.unit} | MAD : {_fmt_num(summary['mad'])}",
                    )
                    _render_plot(fig_ecdf)

                fig_q = plot_quantiles_chart(summary, label=spec.label_fr, unit=spec.unit)
                _render_plot(fig_q)

                st.markdown("#### Comparaison des distributions par dimension")
                c_dim1, c_dim2 = st.columns([2, 1])
                with c_dim1:
                    group_dim = st.selectbox(
                        "Dimension de comparaison",
                        options=["Segment", "canonical_name", "Zone", "Periode_Historique", "Annee", "Mois", "Statut_Donnee"],
                        format_func=lambda g: {
                            "Segment": "Mode de transport / Segment",
                            "canonical_name": "Province / Préfecture canonique",
                            "Zone": "Zone géographique brute",
                            "Periode_Historique": "Période historique",
                            "Annee": "Année",
                            "Mois": "Mois",
                            "Statut_Donnee": "Statut de fiabilité",
                        }[g],
                        key="stat_dist_groupby",
                    )
                with c_dim2:
                    dist_chart_type = st.radio("Type de graphique", ["box", "violin"], format_func=lambda t: "Boxplot" if t == "box" else "Violin plot", horizontal=True, key="stat_dist_type")

                comp_df = compute_group_comparison(clean_df, selected_indicator, group_by=group_dim, confidence_level=1.0 - alpha)
                if not comp_df.empty:
                    plot_df = clean_df.copy()
                    if group_dim == "Periode_Historique":
                        from src.descriptive_statistics import assign_historical_period
                        plot_df["Periode_Historique"] = assign_historical_period(plot_df["Annee"])
                    fig_grp = plot_group_distribution(
                        plot_df,
                        group_col=group_dim,
                        label=spec.label_fr,
                        unit=spec.unit,
                        chart_type=dist_chart_type,
                        subtitle=f"Unité : {spec.unit} | Hors double comptage TCSP / national",
                    )
                    _render_plot(fig_grp)
                    _render_df(comp_df, hide_index=True)
                    _csv_download(comp_df, f"stats_descriptives_{selected_indicator}_{group_dim}.csv", "Exporter le tableau comparatif (CSV)", key="dl_desc_grp")


    elif active_pole == "Relations et dépendances":
        t_a, t_b = st.tabs(["3. Corrélations & dépendances", "8. Analyse multivariée (ACP & Clustering)"])
        with t_a:
            st.subheader("Analyse des corrélations et dépendances (Brut vs Détrendé)")
            st.caption(
                "Chaque indicateur est extrait exclusivement sur son **segment natif** afin d'éliminer les biais liés aux colonnes macro diffusées. "
                "**Rappel : corrélation n'implique jamais causalité.**"
            )

            # Paires préconfigurées de recherche mobilité
            preset_labels = {p["id"]: p["label_fr"] for p in PRECONFIGURED_RESEARCH_PAIRS}
            col_p1, col_p2 = st.columns([2.2, 1.2])
            with col_p1:
                preset_id = st.selectbox(
                    "Relation mobilité préconfigurée à explorer",
                    options=list(preset_labels.keys()),
                    format_func=lambda pid: preset_labels[pid],
                    key="stat_corr_preset",
                )
            preset = next(p for p in PRECONFIGURED_RESEARCH_PAIRS if p["id"] == preset_id)
            with col_p2:
                seg_corr_opt = st.selectbox(
                    "Segment transport (si applicable)",
                    options=["(Automatique)", "Tramway_Casa", "Busway_Casa", "Bus_Casa", "Taxi_Casa", "TNR_Casa_Settat", "Autoroute_A3_A31", "Trafic_Routier_Postes_Permanents"],
                    index=0,
                    key="stat_corr_seg",
                )
            eff_seg = preset.get("default_segment_y") if seg_corr_opt == "(Automatique)" else seg_corr_opt

            kx, ky = preset["key_x"], preset["key_y"]
            sx, sy = get_indicator_spec(kx), get_indicator_spec(ky)
            compat = check_indicator_pair_validity(kx, ky)
            for w in compat.warnings:
                st.warning(w)

            panel_pair, meta_pair = build_aligned_indicator_panel(
                df,
                indicator_keys=[kx, ky],
                reliability_mode=reliability_mode,
                segment_filter=eff_seg,
                zone_filter=eff_zone_filter,
                year_range=year_range,
                months=eff_months_filter,
            )
            st.caption(
                f"Périmètre effectif (AUD-023) — {scope_desc} · Segment paire : **{eff_seg or 'Tous natifs'}**"
                + (" · Note : multi-zones (> 1) non appliqué à l'alignement par paire." if len(selected_zones) > 1 else "")
            )
            for w in meta_pair.get("warnings", []):
                st.info(w)

            if panel_pair.empty or kx not in panel_pair.columns or ky not in panel_pair.columns:
                st.warning("Aucun chevauchement temporel ou territorial suffisant pour cette paire avec les filtres actifs.")
            else:
                cmp = compute_raw_vs_detrended_correlation(
                    panel_pair,
                    kx,
                    ky,
                    method=corr_method,
                    alpha=alpha,
                    is_reconstructed=meta_pair.get("is_heavily_reconstructed", True),
                )
                raw_r, det_r = cmp["raw"], cmp["detrended"]
                part_r = compute_partial_correlation(panel_pair, kx, ky, control_cols=["_time_idx"], method=corr_method, alpha=alpha)
                for pw in part_r.get("warnings", []):
                    st.caption(f"Note corrélation partielle : {pw}")

                cc1, cc2, cc3, cc4 = st.columns(4)
                cc1.metric(f"r brut ({corr_method.capitalize()})", _fmt_num(raw_r["r"], 3), help=f"n = {raw_r['n']}")
                within_r = cmp.get("within_territory")
                if within_r and within_r.get("r") is not None:
                    cc2.metric("r intra-territoire / Δ1", f"{_fmt_num(within_r['r'], 3)} / {_fmt_num(det_r['r'], 3)}", help="Centré par territoire (effets fixes) / Variations premières Δ1 (AUD-024)")
                else:
                    cc2.metric("r différencié (Δ1)", _fmt_num(det_r["r"], 3), help="Corrélation sur variations premières par territoire (MI-031)")
                cc3.metric(f"r partiel ({part_r.get('method', corr_method)})", _fmt_num(part_r.get("r"), 3), help="Corrélation après contrôle de la tendance temporelle")
                cc4.metric("n aligné / Part off.", f"{raw_r['n']} / {meta_pair['official_pct_mean']:.0f} %")

                for rw in raw_r.get("warnings", []):
                    st.warning(rw)

                if cmp["spurious_trend_risk"]:
                    st.error(
                        "**Alerte corrélation fallacieuse probable :** la forte corrélation brute disparaît ou s'inverse après différenciation première. "
                        "Elle reflète probablement une tendance temporelle commune plutôt qu'une co-variation directe."
                    )
                elif raw_r["r"] is not None:
                    p_txt = (
                        f"p = {raw_r['p_value']:.4g}"
                        if (raw_r["p_value"] is not None and raw_r.get("p_value_valid"))
                        else f"p nominale iid = {raw_r['p_value']:.4g} (non valide — descriptif uniquement, AUD-024)"
                        if raw_r["p_value"] is not None
                        else "p non calculable"
                    )
                    st.success(
                        f"**Interprétation :** Association **{raw_r['strength_fr'].lower()}** en niveau (r = {raw_r['r']:+.3f}, {p_txt}, n = {raw_r['n']}) "
                        f"et r = {_fmt_num(det_r['r'], 3)} en variations premières. Maille d'alignement : {meta_pair['alignment_grain']}."
                    )

                sc1, sc2 = st.columns(2)
                with sc1:
                    fig_sc = plot_scatter_with_trendline(
                        panel_pair, kx, ky, sx.label_fr, sy.label_fr, sx.unit, sy.unit,
                        subtitle=f"{meta_pair['alignment_grain']} | {meta_pair['period_start']} → {meta_pair['period_end']}",
                    )
                    _render_plot(fig_sc)
                with sc2:
                    lag_df = compute_lagged_cross_correlation(
                        panel_pair[kx],
                        panel_pair[ky],
                        max_lag=12,
                        use_diff=True,
                        dates=panel_pair["_date"] if "_date" in panel_pair.columns else None,
                        territories=panel_pair["territory_id"] if "territory_id" in panel_pair.columns else None,
                    )
                    if not lag_df.empty:
                        fig_lag = plot_lag_correlation_bars(lag_df, sx.label_fr, sy.label_fr)
                        _render_plot(fig_lag)
                    else:
                        st.info("Série alignée trop courte (< 8 périodes) pour la corrélation croisée décalée.")

            st.markdown("#### Matrice de corrélation multi-indicateurs & correction FDR (Benjamini–Hochberg)")
            default_mat_keys = ["monthly_passengers", "saturation_rate", "ipc_transport", "ipc_fuel", "unemployment_rate", "daily_flow", "new_registrations"]
            mat_keys = st.multiselect(
                "Indicateurs à inclure dans la matrice",
                options=indicator_keys,
                default=default_mat_keys,
                format_func=lambda k: INDICATOR_REGISTRY[k].label_fr,
                key="stat_corr_mat_keys",
            )
            if len(mat_keys) >= 2:
                mat_panel, mat_meta = build_aligned_indicator_panel(
                    df,
                    indicator_keys=mat_keys,
                    reliability_mode=reliability_mode,
                    segment_filter=eff_seg,
                    zone_filter=eff_zone_filter,
                    year_range=year_range,
                    months=eff_months_filter,
                )
                mat_res = compute_correlation_matrix(
                    mat_panel,
                    mat_keys,
                    method=corr_method,
                    alpha=alpha,
                    apply_fdr=True,
                    is_reconstructed=mat_meta.get("is_heavily_reconstructed", True),
                )
                if not mat_res["corr_matrix"].empty:
                    lbl_map = {k: INDICATOR_REGISTRY[k].label_fr for k in mat_keys}
                    fig_hm = plot_correlation_heatmap(
                        mat_res["corr_matrix"],
                        lbl_map,
                        method_label=corr_method.capitalize(),
                        subtitle=f"Alignement : {mat_meta['alignment_grain']} | Part officielle moyenne : {mat_meta['official_pct_mean']:.1f} %",
                    )
                    _render_plot(fig_hm)
                    _render_df(mat_res["ranked_pairs"], hide_index=True)
                    _csv_download(mat_res["ranked_pairs"], f"correlations_fdr_{corr_method}.csv", "Exporter les corrélations (CSV)", key="dl_corr_mat")

        with t_b:
            st.subheader("Analyse multivariée : ACP (PCA) et typologie territoriale")
            mv_scope = st.radio(
                "Périmètre d'analyse multivariée",
                options=["provincial", "temporal"],
                format_func=lambda x: "Profils territoriaux (9 provinces/préfectures canoniques — sans répétition mensuelle)" if x == "provincial" else "Co-évolution temporelle (mois alignés — macro + mobilité)",
                horizontal=True,
                key="stat_mv_scope",
            )

            if mv_scope == "provincial":
                prov_df, prov_warns = build_provincial_multivariate_table(df, indicator_keys=PROVINCIAL_INDICATORS, reliability_mode=reliability_mode, year_range=year_range)
                for w in prov_warns:
                    st.info(w)
                if prov_df.empty or len(prov_df) < 4:
                    st.warning("Couverture provinciale insuffisante avec le filtre de fiabilité/années actif (essayez le mode « Toutes les observations » ou élargissez les années).")
                else:
                    feat_cols = [c for c in prov_df.columns if c not in ("territory_id", "canonical_name")]
                    pca_res = run_pca_analysis(prov_df, feat_cols, label_col="canonical_name")
                    if pca_res["success"]:
                        for w in pca_res["warnings"]:
                            st.warning(w)
                        p1, p2 = st.columns(2)
                        fig_scree, fig_bi = plot_pca_scree_and_biplot(pca_res)
                        with p1:
                            _render_plot(fig_scree)
                        with p2:
                            _render_plot(fig_bi)
                        st.markdown("#### Loadings (contributions des variables aux axes principaux)")
                        _render_df(pca_res["loadings_df"], hide_index=True)

                    st.markdown("#### Clustering exploratoire des provinces (K-Means & Classification Hiérarchique)")
                    cl1, cl2 = st.columns(2)
                    with cl1:
                        cl_method = st.radio("Algorithme", ["kmeans", "hierarchical"], format_func=lambda m: "K-Means" if m == "kmeans" else "Hiérarchique (Ward)", horizontal=True, key="stat_cl_m")
                    with cl2:
                        max_k = max(2, min(5, len(prov_df) - 1))
                        if max_k <= 2:
                            n_cl = 2
                            st.caption("Nombre de clusters fixé à k = 2 (effectif provincial réduit).")
                        else:
                            n_cl = st.slider("Nombre de clusters (k)", min_value=2, max_value=max_k, value=min(3, max_k), key="stat_cl_k")

                    cl_res = run_territorial_clustering(prov_df, feat_cols, label_col="canonical_name", n_clusters=n_cl, method=cl_method)
                    if cl_res["success"]:
                        for w in cl_res["warnings"]:
                            st.info(w)
                        st.metric("Score de silhouette", _fmt_num(cl_res["silhouette_score"], 3), help="Plus proche de 1 = clusters mieux séparés")
                        _render_df(cl_res["cluster_profiles"], hide_index=True)
                        _csv_download(cl_res["assigned_df"], "clustering_territorial_provinces.csv", "Exporter les clusters (CSV)", key="dl_clusters")
                        if cl_method == "hierarchical":
                            fig_den = plot_dendrogram_plotly(cl_res["linkage_matrix"], cl_res["entity_labels"])
                            _render_plot(fig_den)
                    else:
                        st.warning(cl_res["message"])
            else:
                temp_keys = st.multiselect(
                    "Variables pour l'ACP temporelle",
                    options=["monthly_passengers", "saturation_rate", "ipc_transport", "ipc_fuel", "unemployment_rate", "daily_flow", "new_registrations"],
                    default=["monthly_passengers", "ipc_transport", "ipc_fuel", "unemployment_rate"],
                    format_func=lambda k: INDICATOR_REGISTRY[k].label_fr,
                    key="stat_mv_tkeys",
                )
                if len(temp_keys) >= 2:
                    t_panel, t_meta = build_aligned_indicator_panel(df, temp_keys, reliability_mode=reliability_mode, segment_filter="Tramway_Casa", year_range=year_range)
                    t_panel_lbl = t_panel.copy()
                    if "_date" in t_panel_lbl.columns:
                        t_panel_lbl["Mois"] = t_panel_lbl["_date"].dt.strftime("%Y-%m")
                    rename_map = {k: INDICATOR_REGISTRY[k].label_fr for k in temp_keys if k in t_panel_lbl.columns}
                    t_panel_lbl = t_panel_lbl.rename(columns=rename_map)
                    pca_t = run_pca_analysis(t_panel_lbl, list(rename_map.values()), label_col="Mois")
                    if pca_t["success"]:
                        fig_s, fig_b = plot_pca_scree_and_biplot(pca_t)
                        c1, c2 = st.columns(2)
                        with c1:
                            _render_plot(fig_s)
                        with c2:
                            _render_plot(fig_b)
                        _render_df(pca_t["loadings_df"], hide_index=True)
                    else:
                        st.warning(pca_t["message"])


    elif active_pole == "Analyse temporelle":
        t_a, t_b = st.tabs(["4. Séries temporelles", "5. Saisonnalité"])
        with t_a:
            st.subheader(f"Analyse avancée des séries temporelles — {spec.label_fr}")
            ts_c1, ts_c2, ts_c3 = st.columns(3)
            with ts_c1:
                freq = st.radio("Fréquence temporelle", ["MS", "YS"], format_func=lambda f: "Mensuelle" if f == "MS" else "Annuelle", horizontal=True, key="stat_ts_freq")
            with ts_c2:
                decomp_method = st.selectbox("Décomposition saisonnière", ["stl", "additive", "multiplicative"], format_func=lambda m: {"stl": "STL (robuste)", "additive": "Additive", "multiplicative": "Multiplicative"}[m], key="stat_ts_decomp")
            with ts_c3:
                z_break = st.slider("Seuil de rupture (|Z|)", min_value=1.8, max_value=4.0, value=2.5, step=0.1, key="stat_ts_zbreak")

            prep = prepare_regular_time_series(clean_df, selected_indicator, frequency=freq)
            _render_reliability_strip(prep["reliability"], extra_note=f"Complétude temporelle : {prep['completeness_pct']} % (agrégation : {prep.get('agg_rule', '—')})")
            for w in prep["warnings"]:
                st.warning(w)

            if prep["n_observed"] < 4:
                st.warning("Moins de 4 périodes observées : analyse temporelle avancée non pertinente.")
            else:
                freq_unit = _unit_for_frequency(spec, freq)
                ts_met = compute_time_series_metrics(prep["series_df"], frequency=freq)
                edf = ts_met["enriched_df"]
                kpis = ts_met["kpis"]
                breaks_df = detect_structural_breaks(prep["series_df"], z_threshold=z_break)

                if kpis.get("perimeter_break_note"):
                    st.warning(kpis["perimeter_break_note"])

                t1, t2, t3, t4, t5 = st.columns(5)
                t1.metric("CAGR annualisé", _fmt_num(kpis["cagr_pct"], 2, " %"))
                t2.metric("Variation cumulée", _fmt_num(kpis["total_change_pct"], 1, " %"))
                t3.metric("Pente tendance (/an)", _fmt_num(kpis["trend_slope_per_year"], 2))
                t4.metric("Volatilité historique", _fmt_num(kpis["historical_volatility_pct"], 1, " %"))
                t5.metric("Pic observé", f"{_fmt_num(kpis['peak_value'], 1)} ({kpis['peak_date'] or '—'})")

                fig_ts = plot_time_series_with_ma(
                    edf,
                    label=spec.label_fr,
                    unit=freq_unit,
                    breaks_df=breaks_df,
                    subtitle=f"Unité : {freq_unit} | R² tendance linéaire : {_fmt_num(kpis['trend_r2'], 3)} | Creux : {_fmt_num(kpis['trough_value'], 1)} ({kpis['trough_date'] or '—'})",
                )
                _render_plot(fig_ts)

                # Variations MoM / YoY & Base 100
                v_col1, v_col2 = st.columns(2)
                with v_col1:
                    fig_yoy = go.Figure()
                    if freq == "MS" and edf["mom_pct"].notna().any():
                        fig_yoy.add_trace(go.Bar(x=edf["date"], y=edf["mom_pct"], name="MoM (%)", marker_color=STAT_COLORS["steel"], opacity=0.55))
                    if edf["yoy_pct"].notna().any():
                        fig_yoy.add_trace(go.Scatter(x=edf["date"], y=edf["yoy_pct"], mode="lines", name="YoY (%)", line=dict(color=STAT_COLORS["coral"], width=2.2)))
                    fig_yoy.add_hline(y=0.0, line_dash="dot", line_color="#64748B")
                    fig_yoy.update_layout(title="Variations MoM et YoY (%)")
                    _render_plot(apply_plotly_theme(fig_yoy, height=350))
                with v_col2:
                    fig_b100 = go.Figure()
                    fig_b100.add_trace(go.Scatter(x=edf["date"], y=edf["base_100"], mode="lines", name="Indice Base 100", line=dict(color=STAT_COLORS["teal"], width=2.2)))
                    fig_b100.add_hline(y=100.0, line_dash="dot", line_color="#64748B")
                    fig_b100.update_layout(title="Indice Base 100 (début de période = 100)")
                    _render_plot(apply_plotly_theme(fig_b100, height=350))

                # Décomposition saisonnière (uniquement mensuelle)
                if freq == "MS":
                    dec = compute_decomposition(
                        prep["series_df"],
                        method=decomp_method,
                        period=12,
                        is_reconstructed=prep["seasonality_audit"]["has_reconstructed_seasonality"],
                    )
                    if dec["success"]:
                        for w in dec["warnings"]:
                            st.warning(w)
                        if dec["trend_strength"] is not None:
                            st.caption(f"Force de tendance : **{dec['trend_strength']:.3f}** · Force saisonnière : **{dec['seasonal_strength']:.3f}** (indice 0–1).")
                        fig_dec = plot_decomposition_panels(dec["components_df"], decomp_method, spec.label_fr, spec.unit)
                        _render_plot(fig_dec)
                    else:
                        st.info(dec["message"])

                # ACF / PACF & Stationnarité ADF/KPSS sur bloc contigu (MI-073, MI-077)
                indexed_val = edf.set_index("date")["value"] if "date" in edf.columns else edf["value"]
                acf_res = compute_acf_pacf(indexed_val, max_lags=24 if freq == "MS" else 8)
                if acf_res["success"]:
                    _render_plot(plot_acf_pacf_chart(acf_res["table"], spec.label_fr))
                    if acf_res.get("gap_info", {}).get("had_gaps"):
                        st.caption(acf_res["message"])
                else:
                    st.info(acf_res["message"])

                stat_res = compute_stationarity_tests(indexed_val, alpha=alpha)
                if stat_res["success"]:
                    st.markdown("#### Tests de stationnarité (ADF & KPSS)")
                    st_tbl = pd.DataFrame(
                        [
                            {
                                "Série": "En niveau",
                                "n": stat_res["level"]["n"],
                                "ADF stat": round(stat_res["level"]["adf_stat"], 3) if stat_res["level"]["adf_stat"] is not None else None,
                                "ADF p-value": round(stat_res["level"]["adf_p"], 4) if stat_res["level"]["adf_p"] is not None else None,
                                "KPSS stat": round(stat_res["level"]["kpss_stat"], 3) if stat_res["level"]["kpss_stat"] is not None else None,
                                "KPSS p-value": round(stat_res["level"]["kpss_p"], 4) if stat_res["level"]["kpss_p"] is not None else None,
                                "Diagnostic": stat_res["level"]["conclusion_fr"],
                            },
                            {
                                "Série": "Différence première (Δ1)",
                                "n": stat_res["first_diff"]["n"],
                                "ADF stat": round(stat_res["first_diff"]["adf_stat"], 3) if stat_res["first_diff"]["adf_stat"] is not None else None,
                                "ADF p-value": round(stat_res["first_diff"]["adf_p"], 4) if stat_res["first_diff"]["adf_p"] is not None else None,
                                "KPSS stat": round(stat_res["first_diff"]["kpss_stat"], 3) if stat_res["first_diff"]["kpss_stat"] is not None else None,
                                "KPSS p-value": round(stat_res["first_diff"]["kpss_p"], 4) if stat_res["first_diff"]["kpss_p"] is not None else None,
                                "Diagnostic": stat_res["first_diff"]["conclusion_fr"],
                            },
                        ]
                    )
                    _render_df(st_tbl, hide_index=True)

                if not breaks_df.empty:
                    st.markdown("#### Ruptures structurelles détectées")
                    _render_df(breaks_df, hide_index=True)

                _csv_download(edf, f"serie_temporelle_{selected_indicator}_{freq}.csv", "Exporter la série enrichie (CSV)", key="dl_ts_series")

        with t_b:
            st.subheader(f"Intelligence saisonnière — {spec.label_fr}")
            seas = compute_seasonality_profile(clean_df, selected_indicator)
            for w in seas["warnings"]:
                st.warning(w)

            if not seas["success"]:
                st.info("Série insuffisante ou non mensuelle pour établir un profil saisonnier.")
            else:
                s1, s2, s3, s4 = st.columns(4)
                s1.metric("Mois de pointe", seas["peak_month"] or "—")
                s2.metric("Mois creux", seas["trough_month"] or "—")
                s3.metric("Amplitude saisonnière", _fmt_num(seas["seasonal_amplitude_pts"], 1, " pts"))
                s4.metric("Obs. officielles directes", f"{seas['n_official_direct']} / {seas['n_official_direct'] + seas['n_reconstructed']}")

                fig_ym = plot_year_month_heatmap(
                    seas["year_month_matrix"],
                    label=spec.label_fr,
                    unit=spec.unit,
                    subtitle=f"Part mensuelle officielle directe : {seas['seasonality_audit']['official_direct_pct']:.1f} %",
                )
                _render_plot(fig_ym)

                fig_sp = plot_seasonal_profile_chart(
                    seas["monthly_profile"],
                    seas["official_profile"],
                    seas["reconstructed_profile"],
                    label=spec.label_fr,
                    subtitle="Séparation explicite des mois officiels directs vs mois reconstruits/désagrégés",
                )
                _render_plot(fig_sp)

                per_cmp = compare_seasonality_across_periods(clean_df, selected_indicator)
                if not per_cmp.empty:
                    fig_per = px.line(
                        per_cmp,
                        x="Mois",
                        y="Indice saisonnier (Base 100)",
                        color="Période",
                        markers=True,
                        color_discrete_sequence=[STAT_COLORS["navy"], STAT_COLORS["teal"]],
                        title=f"Comparaison des profils saisonniers entre périodes historiques — {spec.label_fr}",
                    )
                    fig_per.add_hline(y=100.0, line_dash="dot", line_color="#64748B")
                    _render_plot(apply_plotly_theme(fig_per, height=380))

                _render_df(seas["monthly_profile"], hide_index=True)
                _csv_download(seas["monthly_profile"], f"saisonnalite_{selected_indicator}.csv", "Exporter le profil saisonnier (CSV)", key="dl_seas")

            st.markdown("#### Comparaison intermodale des indices saisonniers (Base 100)")
            long_modes, sum_modes = compare_seasonality_across_modes(df, reliability_mode=reliability_mode, year_range=year_range)
            if not long_modes.empty:
                fig_mm = px.line(
                    long_modes,
                    x="Mois",
                    y="Indice saisonnier (Base 100)",
                    color="Mode",
                    markers=True,
                    color_discrete_sequence=PALETTE_SEQ,
                    title="Profils saisonniers comparés par mode de transport (Base 100 = moyenne du mode)",
                )
                fig_mm.add_hline(y=100.0, line_dash="dot", line_color="#64748B")
                _render_plot(apply_plotly_theme(fig_mm, height=420))
                _render_df(sum_modes, hide_index=True)


    elif active_pole == "Inférence et modélisation":
        t_a, t_b = st.tabs(["6. Tests d'hypothèses", "7. Régression & facteurs explicatifs"])
        with t_a:
            st.subheader("Statistiques inférentielles et tests d'hypothèses")
            st.caption(
                "Vérification automatique de la normalité (Shapiro–Wilk) et de l'homogénéité des variances (Levene) avant recommandation du test. "
                "**Attention : p < α ne garantit pas une importance pratique et ne démontre aucune causalité.**"
            )

            test_mode = st.radio(
                "Type de comparaison inférentielle",
                options=["two_periods", "two_groups", "multi_groups", "chi_square"],
                format_func=lambda m: {
                    "two_periods": "Comparer deux périodes historiques (ex. avant / après)",
                    "two_groups": "Comparer deux segments / zones",
                    "multi_groups": "Comparer k ≥ 3 groupes (ANOVA / Kruskal–Wallis)",
                    "chi_square": "Test d'indépendance catégorielle (Khi-deux)",
                }[m],
                horizontal=True,
                key="stat_ht_mode",
            )

            if test_mode == "two_periods":
                if clean_df.empty or clean_df["Annee"].nunique() < 2:
                    st.warning("Au moins 2 années distinctes sont nécessaires pour comparer deux périodes.")
                else:
                    yrs = sorted(clean_df["Annee"].dropna().astype(int).unique().tolist())
                    mid_y = yrs[len(yrs) // 2]
                    hp1, hp2, hp3 = st.columns([1.4, 1.4, 1.2])
                    with hp1:
                        if yrs[0] >= yrs[-2]:
                            split_y = yrs[0]
                            st.caption(f"Année de coupure unique : {split_y}")
                        else:
                            split_y = st.slider("Année de coupure (Période 1 ≤ année < Période 2)", min_value=yrs[0], max_value=yrs[-2], value=min(mid_y, yrs[-2]), key="stat_ht_split")
                    with hp2:
                        override = st.selectbox("Sélection du test", ["auto", "student_t", "welch_t", "mann_whitney"], format_func=lambda x: {"auto": "Automatique (recommandé)", "student_t": "t de Student", "welch_t": "t de Welch", "mann_whitney": "Mann–Whitney U"}[x], key="stat_ht_ov1")
                    with hp3:
                        st.caption(f"P1 : {yrs[0]}–{split_y} · P2 : {split_y + 1}–{yrs[-1]}")

                    g1 = clean_df[clean_df["Annee"] <= split_y]["_value"]
                    g2 = clean_df[clean_df["Annee"] > split_y]["_value"]
                    res_ht = compare_two_groups(
                        g1, g2,
                        label_a=f"{yrs[0]}–{split_y}",
                        label_b=f"{split_y + 1}–{yrs[-1]}",
                        test_override=override,
                        alpha=alpha,
                        is_time_series=True,
                        is_reconstructed=reliability["official_pct"] < 50.0,
                        unit=spec.unit,
                    )
                    _render_two_group_test_result(res_ht, spec.unit)

            elif test_mode == "two_groups":
                grp_col = st.selectbox("Variable de regroupement", ["Segment", "canonical_name", "Statut_Donnee"], key="stat_ht_gcol")
                modalities = sorted(clean_df[grp_col].dropna().astype(str).unique().tolist()) if not clean_df.empty else []
                if len(modalities) < 2:
                    st.warning(f"Moins de 2 modalités disponibles pour `{grp_col}` dans la sélection actuelle (élargissez les filtres de segments/zones).")
                else:
                    tg1, tg2, tg3 = st.columns(3)
                    with tg1:
                        m_a = st.selectbox("Groupe A", modalities, index=0, key="stat_ht_ma")
                    with tg2:
                        m_b = st.selectbox("Groupe B", modalities, index=1, key="stat_ht_mb")
                    with tg3:
                        override2 = st.selectbox("Test", ["auto", "student_t", "welch_t", "mann_whitney"], key="stat_ht_ov2")
                    if m_a == m_b:
                        st.warning("Sélectionnez deux groupes distincts.")
                    else:
                        ga = clean_df[clean_df[grp_col].astype(str) == m_a]["_value"]
                        gb = clean_df[clean_df[grp_col].astype(str) == m_b]["_value"]
                        res_ht2 = compare_two_groups(
                            ga, gb, label_a=m_a, label_b=m_b, test_override=override2, alpha=alpha,
                            is_time_series=True, is_reconstructed=reliability["official_pct"] < 50.0, unit=spec.unit,
                        )
                        _render_two_group_test_result(res_ht2, spec.unit)

            elif test_mode == "multi_groups":
                mg_col = st.selectbox("Dimension multi-groupes (k ≥ 3)", ["Segment", "canonical_name", "Mois", "Statut_Donnee"], key="stat_ht_mgcol")
                ov_mg = st.selectbox("Méthode", ["auto", "anova", "kruskal"], format_func=lambda x: {"auto": "Automatique (recommandé)", "anova": "ANOVA à un facteur", "kruskal": "Kruskal–Wallis"}[x], key="stat_ht_ovmg")
                groups_map = {str(k): g["_value"] for k, g in clean_df.groupby(mg_col)} if not clean_df.empty else {}
                res_mg = compare_multiple_groups(groups_map, test_override=ov_mg, alpha=alpha, is_time_series=True, is_reconstructed=reliability["official_pct"] < 50.0)
                if not res_mg["success"]:
                    st.warning(res_mg["message"])
                else:
                    for w in res_mg["warnings"]:
                        st.warning(w)
                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("Test retenu", res_mg["test_code"].upper())
                    c2.metric("Statistique", f"{res_mg['statistic']:.3f}")
                    c3.metric("p-value", f"{res_mg['p_value']:.4g}")
                    c4.metric(res_mg["effect_size_name"], f"{res_mg['effect_size_value']:.3f} ({res_mg['effect_magnitude_fr']})")
                    st.info(f"**{res_mg['h0']}**\n\n{res_mg['interpretation_fr']}")
                    _render_df(res_mg["group_summary"], hide_index=True)
                    _csv_download(res_mg["group_summary"], f"test_multi_groupes_{selected_indicator}.csv", "Exporter le résumé (CSV)", key="dl_ht_mg")

            else:
                cat_cols = [c for c in ["Segment", "Statut_Donnee", "Zone", "Type_Transport"] if c in df.columns]
                x_c1, x_c2 = st.columns(2)
                with x_c1:
                    ca = st.selectbox("Variable catégorielle A", cat_cols, index=0, key="stat_chi_a")
                with x_c2:
                    cb = st.selectbox("Variable catégorielle B", cat_cols, index=min(1, len(cat_cols) - 1), key="stat_chi_b")
                if ca == cb:
                    st.warning("Choisissez deux variables catégorielles distinctes.")
                else:
                    chi_res = run_chi_square_independence(df, ca, cb, alpha=alpha)
                    if not chi_res["success"]:
                        st.warning(chi_res["message"])
                    else:
                        for w in chi_res["warnings"]:
                            st.warning(w)
                        k1, k2, k3, k4 = st.columns(4)
                        k1.metric("Statistique χ²", f"{chi_res['statistic']:.2f}")
                        k2.metric("p-value", f"{chi_res['p_value']:.4g}")
                        k3.metric("Degrés de liberté", str(chi_res["dof"]))
                        k4.metric("V de Cramér", f"{chi_res['cramers_v']:.3f}")
                        st.info(chi_res["interpretation_fr"])
                        _render_df(chi_res["contingency_table"], hide_index=False)

        with t_b:
            st.subheader("Régression explicative et diagnostics (validation chronologique stricte)")
            st.caption(
                "Validation chronologique sans mélange aléatoire (80 % passé → Train, 20 % récent → Test) afin d'éviter tout data leakage. "
                "Les associations explicatives ne constituent pas une démonstration causale."
            )

            r1, r2, r3, r4 = st.columns([1.5, 2.0, 1.3, 1.0])
            with r1:
                reg_target = st.selectbox(
                    "Variable dépendante (Y)",
                    options=["monthly_passengers", "daily_flow", "saturation_rate", "accidents", "new_registrations"],
                    format_func=lambda k: INDICATOR_REGISTRY[k].label_fr,
                    key="stat_reg_target",
                )
            with r2:
                candidate_x = [k for k in ["ipc_transport", "ipc_fuel", "unemployment_rate", "activity_rate", "population", "network_length", "fleet_size", "average_fare", "frequency", "new_registrations"] if k != reg_target]
                reg_features = st.multiselect(
                    "Variables explicatives (X)",
                    options=candidate_x,
                    default=[k for k in ["ipc_fuel", "unemployment_rate"] if k in candidate_x],
                    format_func=lambda k: INDICATOR_REGISTRY[k].label_fr,
                    key="stat_reg_features",
                )
            with r3:
                reg_model = st.selectbox(
                    "Modèle",
                    options=["ols", "robust", "ridge", "lasso", "polynomial"],
                    format_func=lambda m: {"ols": "MCO (Linéaire simple/multiple)", "robust": "Robuste (Huber RLM)", "ridge": "Régularisée (Ridge)", "lasso": "Régularisée (Lasso)", "polynomial": "Polynomiale (1 prédicteur)"}[m],
                    key="stat_reg_model",
                )
            with r4:
                reg_seg = st.selectbox(
                    "Segment Y",
                    options=["Tramway_Casa", "Bus_Casa", "TNR_Casa_Settat", "Autoroute_A3_A31", "Trafic_Routier_Postes_Permanents", "(Tous natifs)"],
                    index=0,
                    key="stat_reg_seg",
                )

            if not reg_features:
                st.info("Sélectionnez au moins une variable explicative (X) pour lancer l'estimation.")
            else:
                reg_panel, reg_meta = build_aligned_indicator_panel(
                    df,
                    indicator_keys=[reg_target] + reg_features,
                    reliability_mode=reliability_mode,
                    segment_filter=None if reg_seg == "(Tous natifs)" else reg_seg,
                    zone_filter=eff_zone_filter,
                    year_range=year_range,
                    months=eff_months_filter,
                )
                st.caption(f"Périmètre effectif régression (AUD-023) — {scope_desc} · Segment Y : **{reg_seg}**")
                reg_res = run_explanatory_regression(
                    reg_panel,
                    target_col=reg_target,
                    feature_cols=reg_features,
                    model_type=reg_model,
                    poly_degree=2,
                    train_ratio=0.8,
                    alpha=alpha,
                    is_reconstructed=reg_meta.get("is_heavily_reconstructed", True),
                )
                if not reg_res["success"]:
                    st.warning(reg_res["message"])
                else:
                    met = reg_res["metrics"]
                    diag = reg_res["diagnostics"]
                    m1, m2, m3 = st.columns(3)
                    m1.metric("R² (Train)", _fmt_num(met["r2_train"], 3))
                    m2.metric("R² ajusté", _fmt_num(met["adj_r2_train"], 3))
                    m3.metric("VIF max", _fmt_num(diag["max_vif"], 2))
                    m4, m5, m6 = st.columns(3)
                    m4.metric("RMSE Train", _fmt_num(met["rmse_train"], 2))
                    m5.metric("RMSE Test chrono.", _fmt_num(met["rmse_test"], 2))
                    m6.metric("Durbin–Watson", _fmt_num(diag["durbin_watson"], 2))

                    for w in reg_res["warnings"]:
                        st.warning(w)

                    coef_disp = reg_res["coefficients"].copy()
                    coef_disp["Variable"] = coef_disp["Variable"].apply(lambda c: INDICATOR_REGISTRY[c].label_fr if c in INDICATOR_REGISTRY else c)
                    st.markdown("#### Coefficients estimés, intervalles de confiance et multicolinéarité (VIF)")
                    _render_df(coef_disp, hide_index=True)
                    _csv_download(coef_disp, f"regression_{reg_model}_{reg_target}.csv", "Exporter les coefficients (CSV)", key="dl_reg_coef")

                    target_spec = get_indicator_spec(reg_target)
                    fig_ovf, fig_res = plot_regression_diagnostics(reg_res["predictions_df"], target_spec.label_fr, target_spec.unit)
                    rc1, rc2 = st.columns(2)
                    with rc1:
                        _render_plot(fig_ovf)
                    with rc2:
                        _render_plot(fig_res)


    elif active_pole == "Fiabilité et conclusions":
        t_a, t_b = st.tabs(["9. Fiabilité & incertitude", "10. Conclusions statistiques"])
        with t_a:
            st.subheader(f"Fiabilité statistique, couverture et analyse de sensibilité — {spec.label_fr}")
            sens_df, sens_diag = compare_reliability_modes_sensitivity(
                df,
                indicator_key=selected_indicator,
                segments=selected_segments or None,
                zones=selected_zones or None,
                year_range=year_range,
            )
            if sens_diag["is_sensitive"] is True:
                st.error(sens_diag["verdict_fr"])
            elif sens_diag["is_sensitive"] is False:
                st.success(sens_diag["verdict_fr"])
            else:
                st.info(sens_diag["verdict_fr"])

            _render_df(sens_df, hide_index=True)
            _csv_download(sens_df, f"sensibilite_fiabilite_{selected_indicator}.csv", "Exporter l'analyse de sensibilité (CSV)", key="dl_sens")

            # Répartition visuelle des statuts de données sur l'indicateur sélectionné (toutes obs.)
            full_ind_df = extract_clean_indicator_frame(
                df, indicator_key=selected_indicator, reliability_mode="all_observations",
                segments=selected_segments or None, zones=selected_zones or None, year_range=year_range,
            )
            if not full_ind_df.empty:
                status_col = "_cell_status" if "_cell_status" in full_ind_df.columns else "Statut_Donnee"
                st_counts = full_ind_df[status_col].value_counts().reset_index()
                st_counts.columns = ["Statut effectif", "Observations"]
                fig_st = px.bar(
                    st_counts,
                    x="Statut effectif",
                    y="Observations",
                    color="Statut effectif",
                    color_discrete_sequence=PALETTE_SEQ,
                    title=f"Ventilation par statut effectif (cellule) — {spec.label_fr}",
                )
                fig_st.update_layout(showlegend=False)
                _render_plot(apply_plotly_theme(fig_st, height=380))

                # Block Bootstrap sur la moyenne / médiane (MI-079 : clusters de dates pour panels multi-territoires)
                bb = moving_block_bootstrap_ci(
                    full_ind_df["_value"],
                    statistic_fn=np.mean,
                    block_length=4,
                    n_boot=500,
                    confidence=1.0 - alpha,
                    dates=full_ind_df["_date"] if "_date" in full_ind_df.columns else None,
                    groups=full_ind_df["territory_id"] if "territory_id" in full_ind_df.columns else None,
                )
                if bb.get("valid"):
                    st.info(
                        f"**Intervalle de confiance Moving Block Bootstrap ({int((1 - alpha) * 100)} %, blocs de {bb['block_length']} obs.) :** "
                        f"estimation = **{_fmt_num(bb['estimate'])} {spec.unit}** · IC = **[{_fmt_num(bb['ci_low'])} ; {_fmt_num(bb['ci_high'])}]**.\n\n"
                        f"_{bb['note']}_"
                    )

        with t_b:
            st.subheader("Conclusions statistiques automatisées (fondées sur les calculs réels)")
            st.caption(
                "Chaque constat ci-dessous est généré dynamiquement à partir des métriques calculées sur le périmètre sélectionné, "
                "avec mention systématique de la période, du périmètre et des limites de fiabilité."
            )
            st.caption(
                f"Périmètre effectif des conclusions automatisées (AUD-023) : années **{year_range[0]}–{year_range[1]}**, "
                f"mode **{RELIABILITY_MODES[reliability_mode]['short_label']}** (synthèse transversale multi-indicateurs ; "
                "les filtres mono-segment/mono-mois du panneau supérieur ne s'appliquent pas aux constats globaux)."
            )
            insights = _cached_insights(df, reliability_mode=reliability_mode, year_range=year_range)
            if not insights:
                st.warning("Aucun constat statistique robuste n'a pu être généré sur ce périmètre restreint. Élargissez la plage temporelle ou le mode de fiabilité.")
            else:
                for ins in insights:
                    border_col = STAT_COLORS["coral"] if ins.severity == "warning" else (STAT_COLORS["teal"] if ins.severity == "highlight" else STAT_COLORS["steel"])
                    st.markdown(
                        f"""
                        <div style="background:#FFFFFF;border:1px solid #D6E2DF;border-left:4px solid {border_col};
                                    border-radius:8px;padding:0.9rem 1.1rem;margin-bottom:0.75rem;">
                            <div style="font-size:0.75rem;text-transform:uppercase;letter-spacing:0.06em;color:{border_col};font-weight:700;">
                                {ins.category}
                            </div>
                            <div style="font-size:1.02rem;font-weight:700;color:#132F3E;margin:0.15rem 0 0.35rem 0;">
                                {ins.title}
                            </div>
                            <div style="font-size:0.91rem;color:#243B47;line-height:1.45;">
                                {ins.finding_fr}
                            </div>
                            <div style="font-size:0.79rem;color:#5A6F7B;margin-top:0.45rem;">
                                <strong>Indicateur :</strong> {ins.indicator} &nbsp;|&nbsp;
                                <strong>Périmètre :</strong> {ins.scope} &nbsp;|&nbsp;
                                <strong>Période :</strong> {ins.period}<br/>
                                <strong>Fiabilité &amp; limites :</strong> {ins.reliability_note}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                ins_df = insights_to_dataframe(insights)
                _csv_download(ins_df, "conclusions_statistiques_mobilite.csv", "Exporter toutes les conclusions (CSV)", key="dl_insights")



def _render_two_group_test_result(res: dict[str, Any], unit: str) -> None:
    if not res.get("success"):
        st.warning(res.get("message", "Test non réalisable."))
        return

    for w in res.get("warnings", []):
        st.warning(w)

    eff = res["effect_sizes"]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Test sélectionné", res["test_code"].replace("_", " ").upper())
    c2.metric("Statistique", f"{res['statistic']:.3f}")
    c3.metric("p-value", f"{res['p_value']:.4g}")
    c4.metric("Écart de moyennes", f"{res['diff_mean']:+,.2f} {unit}")
    c5.metric("Hedges' g (effet)", f"{_fmt_num(eff['hedges_g'], 3)} ({eff['magnitude_fr']})")

    st.info(f"**{res['h0']}**\n\n**{res['h1']}**\n\n{res['interpretation_fr']}")

    if res["ci_low"] is not None:
        st.caption(
            f"IC {int((1 - res['alpha']) * 100)} % sur l'écart : **[{res['ci_low']:+,.2f} ; {res['ci_high']:+,.2f}]** {unit} · "
            f"n₁ = {res['n_a']} (moy. {res['mean_a']:,.2f}, méd. {res['median_a']:,.2f}) · "
            f"n₂ = {res['n_b']} (moy. {res['mean_b']:,.2f}, méd. {res['median_b']:,.2f})."
        )

    with st.expander("Vérification des hypothèses statistiques (Shapiro–Wilk & Levene)", expanded=False):
        a_info = res["assumptions"]
        rows = []
        if a_info.get("normality_a"):
            rows.append({"Hypothèse": "Normalité Groupe A (Shapiro–Wilk)", "p-value": a_info["normality_a"]["p_value"], "Diagnostic": a_info["normality_a"]["note"]})
        if a_info.get("normality_b"):
            rows.append({"Hypothèse": "Normalité Groupe B (Shapiro–Wilk)", "p-value": a_info["normality_b"]["p_value"], "Diagnostic": a_info["normality_b"]["note"]})
        if a_info.get("levene"):
            rows.append({"Hypothèse": "Homogénéité des variances (Levene)", "p-value": a_info["levene"]["p_value"], "Diagnostic": a_info["levene"]["note"]})
        _render_df(pd.DataFrame(rows), hide_index=True)
