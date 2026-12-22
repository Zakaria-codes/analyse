"""
Module Streamlit autonome — Analyse statistique ciblée (4 onglets directs).

Point d'entrée public :
    render_statistical_intelligence_section(df: pd.DataFrame) -> None

Organisé en 4 modules analytiques directs :
  1. Profil, Distributions & Fiabilité
  2. Tendances, Ruptures & Saisonnalité
  3. Corrélations (Brut vs Δ1)
  4. Tests d'hypothèses & Régression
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
    analyze_extremes_and_tukey_anomalies,
    assign_historical_period,
    compute_ecdf,
    compute_group_comparison,
    compute_indicator_descriptive_profile,
    compute_kde_curve,
    format_extremes_and_tukey_summary_fr,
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
)
from src.regression_analysis import run_explanatory_regression
from src.seasonality_analysis import (
    MONTH_NAMES_FR,
    compare_seasonality_across_modes,
    compare_seasonality_across_periods,
    compute_seasonality_profile,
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
    plot_ecdf_chart,
    plot_group_distribution,
    plot_histogram_kde,
    plot_lag_correlation_bars,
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
from ui.chart_theme import (
    apply_plotly_theme,
    format_compact_number,
    render_dataframe,
    render_plotly,
    styled_table,
)
from ui.components import callout_box, kpi_row, sanitize_ui_text, section_header
from ui.data_context import INTERNAL_HELPER_COLS, MODE_NAMES

PLOTLY_CONFIG = {"displaylogo": False, "responsive": True}
_INTERNAL_APP_HELPER_COLS = INTERNAL_HELPER_COLS

# Exclure du sélecteur UI les 3 paires vides/constantes identifiées empiriquement
_BROKEN_PAIR_IDS = frozenset({"freq_vs_saturation", "urbanization_vs_vehicles", "registrations_vs_accidents"})
UI_RESEARCH_PAIRS = [p for p in PRECONFIGURED_RESEARCH_PAIRS if p["id"] not in _BROKEN_PAIR_IDS]


def _render_plot(fig: go.Figure, key: str | None = None) -> None:
    if key:
        render_plotly(fig, config=PLOTLY_CONFIG, key=key)
    else:
        render_plotly(fig, config=PLOTLY_CONFIG)


def _render_df(frame: pd.DataFrame, hide_index: bool = True) -> None:
    render_dataframe(styled_table(frame), hide_index=hide_index)


@st.cache_data(show_spinner=False, max_entries=4)
def _cached_audit(df: pd.DataFrame) -> dict[str, Any]:
    raw_cols = [c for c in df.columns if c not in _INTERNAL_APP_HELPER_COLS]
    return run_full_statistical_audit(df[raw_cols])


def _fmt_num(val: float | None, decimals: int = 2, suffix: str = "") -> str:
    if val is None or (isinstance(val, float) and not np.isfinite(val)):
        return "—"
    return f"{val:,.{decimals}f}{suffix}".replace(",", " ")


def _fmt_kpi(val: float | None, decimals: int = 2, suffix: str = "", signed: bool = False) -> str:
    if val is None or (isinstance(val, float) and not np.isfinite(val)):
        return "—"
    if abs(float(val)) >= 10_000:
        return f"{format_compact_number(val, decimals=decimals, signed=signed)}{suffix}"
    sign = "+" if (signed and float(val) > 0) else ""
    return f"{sign}{float(val):,.{decimals}f}{suffix}".replace(",", " ")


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
    """Bandeau synthétique de traçabilité via kpi_row (zéro troncature)."""
    rec_pct = rel.get("mixed_pct", 0.0) + rel.get("interpolated_pct", 0.0) + rel.get("estimated_pct", 0.0)
    kpi_row(
        [
            {
                "label": "Effectif valide",
                "value": f"{rel.get('n_valid', 0):,}".replace(",", " "),
                "unit": "obs.",
                "period": f"{rel.get('n_segments', 0)} segment(s) · {rel.get('n_territories', 0)} zone(s)",
                "tone": "teal",
            },
            {
                "label": "Part officielle directe",
                "value": f"{rel.get('official_pct', 0.0):.1f}",
                "unit": "%",
                "tone": "success" if rel.get("official_pct", 0.0) >= 50.0 else "amber",
            },
            {
                "label": "Mixte / reconstruite",
                "value": f"{rec_pct:.1f}",
                "unit": "%",
                "tone": "amber" if rec_pct >= 50.0 else "default",
            },
            {
                "label": "Période couverte",
                "value": str(rel.get("period_str", "—")),
                "period": extra_note or (", ".join(rel.get("sources", [])[:2]) or "Non renseignée"),
                "tone": "default",
            },
        ]
    )


def _unit_for_frequency(ind_spec: Any, freq_code: str) -> str:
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


def render_statistical_intelligence_section(df: pd.DataFrame, show_banner: bool = True) -> None:
    """Affiche le module statistique simplifié en 4 onglets directs."""
    if show_banner:
        st.markdown("### Analyse statistique ciblée")

    if df is None or df.empty:
        st.error("Le dataset principal est vide ou introuvable.")
        return

    years_all = pd.to_numeric(df["Annee"], errors="coerce").dropna().astype(int)
    if years_all.empty:
        st.warning("Aucune année exploitable dans le jeu de données.")
        return
    min_y, max_y = int(years_all.min()), int(years_all.max())

    indicator_keys = list(INDICATOR_REGISTRY.keys())
    ind_labels = {k: f"{v.label_fr} ({v.unit})" for k, v in INDICATOR_REGISTRY.items()}

    # ── Barre de paramètres locaux unifiés ───────────────────────────────────
    with st.container(border=True):
        st.markdown("##### Paramètres statistiques locaux")
        f1, f2, f3, f4 = st.columns([2.2, 1.5, 1.3, 1.0])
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
                "Mode de fiabilité",
                options=list(RELIABILITY_MODES.keys()),
                format_func=lambda k: RELIABILITY_MODES[k]["short_label"],
                index=2,
                key="stat_rel_mode",
            )
        with f3:
            corr_method = st.selectbox(
                "Corrélation",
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
            df,
            indicator_key=selected_indicator,
            reliability_mode=reliability_mode,
            exclude_national=True,
            exclude_composite=True,
        )
        avail_segments = sorted(native_df["Segment"].dropna().unique().tolist()) if not native_df.empty else list(spec.native_segments)
        avail_zones = sorted(native_df["Zone"].dropna().unique().tolist()) if not native_df.empty else []

        # Préférer Tramway_Casa par défaut (série continue débloquant STL dès l'ouverture)
        if len(avail_segments) > 1 and selected_indicator in ("monthly_passengers", "saturation_rate", "daily_flow"):
            default_segs = ["Tramway_Casa"] if "Tramway_Casa" in avail_segments else avail_segments[:1]
        else:
            default_segs = avail_segments

        g1, g2, g3, g4 = st.columns([1.8, 1.5, 1.5, 1.2])
        with g1:
            if min_y >= max_y:
                year_range = (min_y, max_y)
                st.text_input("Année disponible (unique)", value=str(min_y), disabled=True, key="stat_year_single")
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
                default=default_segs,
                format_func=lambda s: MODE_NAMES.get(s, s),
                placeholder="Tous les segments natifs",
                key="stat_segments",
            )
        with g3:
            selected_zones = st.multiselect(
                "Zone géographique",
                options=avail_zones,
                default=[],
                placeholder="Toutes les zones",
                key="stat_zones",
            )
        with g4:
            selected_months = st.multiselect(
                "Mois",
                options=list(range(1, 13)),
                format_func=lambda m: MONTH_NAMES_FR[m],
                default=[],
                placeholder="Tous (12 mois)",
                key="stat_months",
            )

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

    eff_zone_filter = selected_zones[0] if len(selected_zones) == 1 else None
    eff_months_filter = selected_months or None
    primary_seg_active = selected_segments[0] if len(selected_segments) == 1 else None

    # ── 4 MODULES À LA DEMANDE (chargement paresseux : seul le module actif construit ses graphiques Plotly) ──
    _STAT_MODULES = [
        "1. Profil, Distributions & Fiabilité",
        "2. Tendances, Ruptures & Saisonnalité",
        "3. Corrélations (Brut vs Δ1)",
        "4. Tests d'hypothèses & Régression",
    ]
    active_stat_module = st.radio(
        "Module d'analyse statistique",
        options=_STAT_MODULES,
        horizontal=True,
        key="stat_active_module",
        label_visibility="collapsed",
    )

    # =========================================================================
    # MODULE 1 : PROFIL, DISTRIBUTIONS & FIABILITÉ
    # =========================================================================
    if active_stat_module == _STAT_MODULES[0]:
        section_header(
            f"Profil statistique & distributions — {spec.label_fr}",
            f"Nature : {spec.stock_or_flow} · Unité : {spec.unit} · Agrégation valide : {spec.valid_aggregation}",
        )
        _render_reliability_strip(reliability)

        if unit_conflict or bool(profile_bundle.get("geographic_overlap_detected", False)):
            if unit_conflict:
                callout_box(
                    "Conflit d'unités physiques détecté",
                    "La sélection mélange des flux en voyageurs/jour et en véhicules/jour. Aucune moyenne globale n'est calculée ; consultez les sous-groupes homogènes ci-dessous.",
                    warning=True,
                )
            else:
                callout_box(
                    "Chevauchement hiérarchique parent/enfant détecté",
                    "La sélection mélange des territoires emboîtés (Région + Province). Comparez les territoires séparément.",
                    warning=True,
                )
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
            st.warning("Aucune observation valide pour cet indicateur avec ces filtres. Élargissez les années ou le mode de fiabilité.")
        else:
            kpi_row(
                [
                    {"label": "Moyenne", "value": _fmt_kpi(summary["mean"]), "unit": spec.unit, "tone": "teal"},
                    {"label": "Médiane", "value": _fmt_kpi(summary["median"]), "unit": spec.unit, "tone": "default"},
                    {"label": "Écart-type", "value": _fmt_kpi(summary["std"]), "unit": spec.unit, "tone": "default"},
                    {"label": "Coeff. variation (CV)", "value": _fmt_num(summary["cv_pct"], 1), "unit": "%", "tone": "amber" if (summary["cv_pct"] or 0) > 40 else "default"},
                    {"label": "IQR (Q3 − Q1)", "value": _fmt_kpi(summary["iqr"]), "unit": spec.unit, "tone": "default"},
                    {"label": "Asymétrie / Kurtosis", "value": f"{_fmt_num(summary['skewness'], 2)} / {_fmt_num(summary['excess_kurtosis'], 2)}", "tone": "default"},
                ]
            )

            if summary["ci_low"] is not None:
                ci_txt = f"IC {int((1 - alpha) * 100)} % paramétrique de la moyenne : **[{_fmt_kpi(summary['ci_low'])} ; {_fmt_kpi(summary['ci_high'])}]** {spec.unit}."
                if summary["block_boot_ci_low"] is not None:
                    ci_txt += f" · IC Moving Block Bootstrap (autocorrélation) : **[{_fmt_kpi(summary['block_boot_ci_low'])} ; {_fmt_kpi(summary['block_boot_ci_high'])}]**."
                st.caption(ci_txt)
            for note in summary.get("notes", []):
                st.info(sanitize_ui_text(note))

            # Extrêmes globaux & valeurs atypiques (méthode de Tukey 1,5 × IQR — même moteur que Page 01)
            ext_an = analyze_extremes_and_tukey_anomalies(
                clean_df,
                value_col="_value",
                date_col="_date",
                segment_col="Segment",
                zone_col="Zone",
                unit=spec.unit,
                indicator_label=spec.label_fr,
                segment_labels=MODE_NAMES,
                expected_total=(summary["n_valid"] + summary["n_missing"]) if summary.get("n_missing") else None,
            )
            ext_txt = format_extremes_and_tukey_summary_fr(
                ext_an,
                subject_label=spec.label_fr,
                mean_verb="atteint en moyenne",
            )
            callout_box(
                f"Extrêmes globaux & anomalies Tukey — {ext_txt['title']}",
                f"{ext_txt['finding_fr']} ({ext_txt['reliability_note']})",
                warning=bool(ext_an["n_total_anomalies"] > 0 or ext_an.get("is_mostly_non_direct")),
            )
            if not ext_an["classified_df"].empty:
                with st.expander(
                    f"Classification détaillée des {len(ext_an['classified_df'])} observations (extrêmes globaux & anomalies Tukey)",
                    expanded=False,
                ):
                    anom_only = ext_an["classified_df"][
                        ext_an["classified_df"]["Est_Minimum_Global"]
                        | ext_an["classified_df"]["Est_Maximum_Global"]
                        | ext_an["classified_df"]["Est_Atypique_Basse"]
                        | ext_an["classified_df"]["Est_Atypique_Haute"]
                    ]
                    _render_df(anom_only if not anom_only.empty else ext_an["classified_df"].head(30), hide_index=True)
                    _csv_download(
                        ext_an["classified_df"],
                        f"extremes_anomalies_tukey_{selected_indicator}.csv",
                        "Exporter la classification complète (CSV)",
                        key="dl_extremes_tukey",
                    )

            if summary["n_valid"] >= 2:
                c_dim1, c_dim2 = st.columns([2.0, 1.0])
                with c_dim1:
                    group_dim = st.selectbox(
                        "Dimension du comparatif boxplot / violin",
                        options=["Segment", "canonical_name", "Periode_Historique", "Annee", "Mois", "Statut_Donnee"],
                        format_func=lambda g: {
                            "Segment": "Tous les modes / segments natifs",
                            "canonical_name": "Province / Préfecture canonique",
                            "Periode_Historique": "Période historique",
                            "Annee": "Année",
                            "Mois": "Mois",
                            "Statut_Donnee": "Statut de fiabilité",
                        }[g],
                        key="stat_dist_groupby",
                    )
                with c_dim2:
                    dist_chart_type = st.radio(
                        "Type de distribution",
                        ["box", "violin"],
                        format_func=lambda t: "Boxplot" if t == "box" else "Violin plot",
                        horizontal=True,
                        key="stat_dist_type",
                    )

                # Pour comparer par Segment, utiliser tous les segments natifs (évite une boîte unique !)
                if group_dim == "Segment" and len(selected_segments) == 1 and len(avail_segments) > 1:
                    grp_bundle = compute_indicator_descriptive_profile(
                        df,
                        indicator_key=selected_indicator,
                        reliability_mode=reliability_mode,
                        segments=None,
                        zones=selected_zones or None,
                        year_range=year_range,
                        months=selected_months or None,
                        confidence_level=1.0 - alpha,
                    )
                    grp_source_df = grp_bundle["data"]
                else:
                    grp_source_df = clean_df

                d1, d2 = st.columns(2, gap="medium")
                with d1:
                    kde_df = compute_kde_curve(clean_df["_value"])
                    fig_hist = plot_histogram_kde(
                        clean_df["_value"],
                        kde_df,
                        summary,
                        label=spec.label_fr,
                        unit=spec.unit,
                        subtitle=f"n = {summary['n_valid']} · Officiel : {reliability['official_pct']:.1f} % · {reliability['period_str']}",
                    )
                    _render_plot(fig_hist, key="stat_plot_hist")
                with d2:
                    comp_df = compute_group_comparison(grp_source_df, selected_indicator, group_by=group_dim, confidence_level=1.0 - alpha)
                    if not comp_df.empty:
                        plot_df = grp_source_df.copy()
                        if group_dim == "Periode_Historique":
                            plot_df["Periode_Historique"] = assign_historical_period(plot_df["Annee"])
                        elif group_dim == "Segment":
                            plot_df["Segment"] = plot_df["Segment"].map(lambda s: MODE_NAMES.get(str(s), str(s)))
                            comp_df = comp_df.copy()
                            comp_df["Groupe"] = comp_df["Groupe"].map(lambda s: MODE_NAMES.get(str(s), str(s)))
                        fig_grp = plot_group_distribution(
                            plot_df,
                            group_col=group_dim,
                            label=spec.label_fr,
                            unit=spec.unit,
                            chart_type=dist_chart_type,
                            subtitle=f"Unité : {spec.unit} · Hors double comptage TCSP / national",
                        )
                        _render_plot(fig_grp, key="stat_plot_grp")
                    else:
                        st.info("Un seul groupe disponible sur cette dimension.")

                if not comp_df.empty:
                    with st.expander("Tableau comparatif détaillé par groupe & export CSV", expanded=False):
                        _render_df(comp_df, hide_index=True)
                        _csv_download(comp_df, f"stats_descriptives_{selected_indicator}_{group_dim}.csv", "Exporter (CSV)", key="dl_desc_grp")

                with st.expander("ECDF & profil complet des quantiles (P5 à P95)", expanded=False):
                    if st.checkbox(
                        "Construire les courbes ECDF et le profil des quantiles (chargement à la demande)",
                        value=False,
                        key="stat_show_ecdf_quant",
                    ):
                        q1, q2 = st.columns(2, gap="medium")
                        with q1:
                            _render_plot(plot_ecdf_chart(compute_ecdf(clean_df["_value"]), spec.label_fr, spec.unit), key="stat_plot_ecdf")
                        with q2:
                            _render_plot(plot_quantiles_chart(summary, spec.label_fr, spec.unit), key="stat_plot_quant")

        # Sensibilité aux 3 modes de fiabilité + Moving Block Bootstrap (ex-Onglet 9)
        section_header(
            "Sensibilité à la fiabilité des données & incertitude (Block Bootstrap)",
            "Vérifie l'impact de l'inclusion des données reconstruites/estimées sur la moyenne et la dispersion.",
        )
        sens_df, sens_diag = compare_reliability_modes_sensitivity(
            df,
            indicator_key=selected_indicator,
            segments=selected_segments or None,
            zones=selected_zones or None,
            year_range=year_range,
        )
        callout_box(
            "Verdict de sensibilité aux données reconstruites",
            sens_diag["verdict_fr"],
            warning=bool(sens_diag.get("is_sensitive") or not sens_diag.get("is_conclusive", True)),
        )
        _render_df(sens_df, hide_index=True)
        _csv_download(sens_df, f"sensibilite_fiabilite_{selected_indicator}.csv", "Exporter la sensibilité (CSV)", key="dl_sens")

        full_ind_df = extract_clean_indicator_frame(
            df,
            indicator_key=selected_indicator,
            reliability_mode="all_observations",
            segments=selected_segments or None,
            zones=selected_zones or None,
            year_range=year_range,
        )
        if not full_ind_df.empty and not unit_conflict:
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
                st.caption(
                    f"**Moving Block Bootstrap ({int((1 - alpha) * 100)} %, blocs de {bb['block_length']} obs.) :** "
                    f"estimation = **{_fmt_kpi(bb['estimate'])} {spec.unit}** · "
                    f"IC = **[{_fmt_kpi(bb['ci_low'])} ; {_fmt_kpi(bb['ci_high'])}]** — {sanitize_ui_text(bb['note'])}"
                )

    # =========================================================================
    # MODULE 2 : TENDANCES, RUPTURES & SAISONNALITÉ
    # =========================================================================
    elif active_stat_module == _STAT_MODULES[1]:
        section_header(f"Tendances, ruptures structurelles & saisonnalité — {spec.label_fr}")
        ts_c1, ts_c2, ts_c3 = st.columns(3)
        with ts_c1:
            freq = st.radio(
                "Fréquence",
                ["MS", "YS"],
                format_func=lambda f: "Mensuelle" if f == "MS" else "Annuelle",
                horizontal=True,
                key="stat_ts_freq",
            )
        with ts_c2:
            decomp_method = st.selectbox(
                "Décomposition saisonnière",
                ["stl", "additive", "multiplicative"],
                format_func=lambda m: {"stl": "STL (robuste)", "additive": "Additive", "multiplicative": "Multiplicative"}[m],
                key="stat_ts_decomp",
            )
        with ts_c3:
            z_break = st.slider("Seuil de rupture (|Z|)", min_value=1.8, max_value=4.0, value=2.5, step=0.1, key="stat_ts_zbreak")

        prep = prepare_regular_time_series(clean_df, selected_indicator, frequency=freq)
        for w in prep["warnings"]:
            st.warning(sanitize_ui_text(w))

        if prep["n_observed"] < 4:
            st.warning("Moins de 4 périodes observées : analyse temporelle non pertinente.")
        else:
            freq_unit = _unit_for_frequency(spec, freq)
            ts_met = compute_time_series_metrics(prep["series_df"], frequency=freq)
            edf = ts_met["enriched_df"]
            kpis = ts_met["kpis"]
            breaks_df = detect_structural_breaks(prep["series_df"], z_threshold=z_break)

            if kpis.get("perimeter_break_note"):
                st.warning(sanitize_ui_text(kpis["perimeter_break_note"]))

            peak_period_txt = str(kpis["peak_date"] or "—")
            if int(kpis.get("n_peak_ties", 1) or 1) > 1:
                peak_period_txt = f"{peak_period_txt} (ex æquo : {kpis['n_peak_ties']} dates)"
            trough_period_txt = str(kpis["trough_date"] or "—")
            if int(kpis.get("n_trough_ties", 1) or 1) > 1:
                trough_period_txt = f"{trough_period_txt} (ex æquo : {kpis['n_trough_ties']} dates)"

            kpi_row(
                [
                    {"label": "CAGR annualisé", "value": _fmt_num(kpis["cagr_pct"], 2), "unit": "%/an", "tone": "teal"},
                    {"label": "Variation cumulée", "value": _fmt_num(kpis["total_change_pct"], 1), "unit": "%", "tone": "default"},
                    {"label": "Pente tendance (/an)", "value": _fmt_kpi(kpis["trend_slope_per_year"]), "unit": freq_unit, "tone": "default"},
                    {"label": "Volatilité historique", "value": _fmt_num(kpis["historical_volatility_pct"], 1), "unit": "%", "tone": "amber"},
                    {"label": "Maximum global", "value": _fmt_kpi(kpis["peak_value"], 1), "period": peak_period_txt, "tone": "default"},
                ]
            )

            fig_ts = plot_time_series_with_ma(
                edf,
                label=spec.label_fr,
                unit=freq_unit,
                breaks_df=breaks_df,
                subtitle=f"R² tendance linéaire : {_fmt_num(kpis['trend_r2'], 3)} · Minimum global : {_fmt_kpi(kpis['trough_value'], 1)} ({trough_period_txt})",
            )
            _render_plot(fig_ts, key="stat_plot_ts_ma")

            if not breaks_df.empty:
                with st.expander(f"Ruptures structurelles détectées ({len(breaks_df)})", expanded=False):
                    _render_df(breaks_df, hide_index=True)

            # Décomposition STL & Saisonnalité (uniquement en mensuel)
            if freq == "MS":
                dec = compute_decomposition(
                    prep["series_df"],
                    method=decomp_method,
                    period=12,
                    is_reconstructed=prep["seasonality_audit"]["has_reconstructed_seasonality"],
                )
                if dec["success"]:
                    for w in dec["warnings"]:
                        st.caption(f"Note : {sanitize_ui_text(w)}")
                    if dec["trend_strength"] is not None:
                        st.caption(
                            f"Force de tendance : **{dec['trend_strength']:.3f}** · "
                            f"Force saisonnière : **{dec['seasonal_strength']:.3f}** (indice 0–1)."
                        )
                    _render_plot(
                        plot_decomposition_panels(dec["components_df"], decomp_method, spec.label_fr, spec.unit),
                        key="stat_plot_stl",
                    )
                else:
                    st.info(sanitize_ui_text(dec["message"]))

                seas = compute_seasonality_profile(clean_df, selected_indicator)
                if seas["success"]:
                    section_header(
                        "Saisonnalité mensuelle : Heatmap & Officiel vs Reconstruit",
                        f"Pointe : {seas['peak_month'] or '—'} · Creux : {seas['trough_month'] or '—'} · Amplitude : {_fmt_num(seas['seasonal_amplitude_pts'], 1)} pts Base 100",
                    )
                    s_c1, s_c2 = st.columns(2, gap="medium")
                    with s_c1:
                        _render_plot(
                            plot_year_month_heatmap(
                                seas["year_month_matrix"],
                                label=spec.label_fr,
                                unit=spec.unit,
                                subtitle=f"Part officielle directe : {seas['seasonality_audit']['official_direct_pct']:.1f} %",
                            ),
                            key="stat_plot_ym_hm",
                        )
                    with s_c2:
                        _render_plot(
                            plot_seasonal_profile_chart(
                                seas["monthly_profile"],
                                seas["official_profile"],
                                seas["reconstructed_profile"],
                                label=spec.label_fr,
                                subtitle="Distinction mois officiels directs vs mois reconstruits",
                            ),
                            key="stat_plot_seas_prof",
                        )

            # Diagnostics techniques (ACF/PACF, ADF/KPSS, MoM/YoY, Comparaison intermodale) en expander
            with st.expander("Diagnostics avancés : ACF/PACF, Tests ADF/KPSS, MoM/YoY & Comparaison intermodale", expanded=False):
                indexed_val = edf.set_index("date")["value"] if "date" in edf.columns else edf["value"]
                acf_res = compute_acf_pacf(indexed_val, max_lags=24 if freq == "MS" else 8)
                if acf_res["success"]:
                    _render_plot(plot_acf_pacf_chart(acf_res["table"], spec.label_fr), key="stat_plot_acf")
                else:
                    st.info(sanitize_ui_text(acf_res["message"]))

                stat_res = compute_stationarity_tests(indexed_val, alpha=alpha)
                if stat_res["success"]:
                    st.markdown("**Tests de stationnarité (ADF & KPSS)**")
                    st_tbl = pd.DataFrame(
                        [
                            {
                                "Série": "En niveau",
                                "n": stat_res["level"]["n"],
                                "ADF stat": round(stat_res["level"]["adf_stat"], 3) if stat_res["level"]["adf_stat"] is not None else np.nan,
                                "ADF p-value": round(stat_res["level"]["adf_p"], 4) if stat_res["level"]["adf_p"] is not None else np.nan,
                                "KPSS stat": round(stat_res["level"]["kpss_stat"], 3) if stat_res["level"]["kpss_stat"] is not None else np.nan,
                                "KPSS p-value": round(stat_res["level"]["kpss_p"], 4) if stat_res["level"]["kpss_p"] is not None else np.nan,
                                "Diagnostic": stat_res["level"]["conclusion_fr"],
                            },
                            {
                                "Série": "Différence première (Δ1)",
                                "n": stat_res["first_diff"]["n"],
                                "ADF stat": round(stat_res["first_diff"]["adf_stat"], 3) if stat_res["first_diff"]["adf_stat"] is not None else np.nan,
                                "ADF p-value": round(stat_res["first_diff"]["adf_p"], 4) if stat_res["first_diff"]["adf_p"] is not None else np.nan,
                                "KPSS stat": round(stat_res["first_diff"]["kpss_stat"], 3) if stat_res["first_diff"]["kpss_stat"] is not None else np.nan,
                                "KPSS p-value": round(stat_res["first_diff"]["kpss_p"], 4) if stat_res["first_diff"]["kpss_p"] is not None else np.nan,
                                "Diagnostic": stat_res["first_diff"]["conclusion_fr"],
                            },
                        ]
                    )
                    _render_df(st_tbl, hide_index=True)

                per_cmp = compare_seasonality_across_periods(clean_df, selected_indicator) if freq == "MS" else pd.DataFrame()
                if not per_cmp.empty:
                    fig_per = px.line(
                        per_cmp,
                        x="Mois",
                        y="Indice saisonnier (Base 100)",
                        color="Période",
                        markers=True,
                        color_discrete_sequence=[STAT_COLORS["navy"], STAT_COLORS["teal"]],
                        title=f"Profils saisonniers entre périodes — {spec.label_fr}",
                    )
                    fig_per.add_hline(y=100.0, line_dash="dot", line_color="#64748B")
                    _render_plot(apply_plotly_theme(fig_per, height=340), key="stat_plot_seas_per")

                long_modes, _ = compare_seasonality_across_modes(df, reliability_mode=reliability_mode, year_range=year_range)
                if not long_modes.empty:
                    fig_mm = px.line(
                        long_modes,
                        x="Mois",
                        y="Indice saisonnier (Base 100)",
                        color="Mode",
                        markers=True,
                        color_discrete_sequence=PALETTE_SEQ,
                        title="Comparaison intermodale des indices saisonniers (Base 100)",
                    )
                    fig_mm.add_hline(y=100.0, line_dash="dot", line_color="#64748B")
                    _render_plot(apply_plotly_theme(fig_mm, height=360), key="stat_plot_seas_mm")

                _csv_download(edf, f"serie_temporelle_{selected_indicator}_{freq}.csv", "Exporter la série enrichie (CSV)", key="dl_ts_series")

    # =========================================================================
    # MODULE 3 : CORRÉLATIONS (BRUT VS Δ1)
    # =========================================================================
    elif active_stat_module == _STAT_MODULES[2]:
        section_header(
            "Corrélations et détection des relations fallacieuses (Brut vs Δ1)",
            "Chaque indicateur est extrait exclusivement sur son segment natif. Corrélation n'implique jamais causalité.",
        )

        preset_labels = {p["id"]: p["label_fr"] for p in UI_RESEARCH_PAIRS}
        col_p1, col_p2 = st.columns([2.2, 1.2])
        with col_p1:
            preset_id = st.selectbox(
                "Relation mobilité à explorer",
                options=list(preset_labels.keys()),
                format_func=lambda pid: preset_labels[pid],
                key="stat_corr_preset",
            )
        preset = next(p for p in UI_RESEARCH_PAIRS if p["id"] == preset_id)
        with col_p2:
            seg_corr_opt = st.selectbox(
                "Segment transport (si applicable)",
                options=["(Automatique)", "Tramway_Casa", "Busway_Casa", "Bus_Casa", "Taxi_Casa", "TNR_Casa_Settat", "Autoroute_A3_A31", "Trafic_Routier_Postes_Permanents"],
                format_func=lambda s: s if s == "(Automatique)" else MODE_NAMES.get(s, s),
                index=0,
                key="stat_corr_seg",
            )
        eff_seg = preset.get("default_segment_y") if seg_corr_opt == "(Automatique)" else seg_corr_opt

        kx, ky = preset["key_x"], preset["key_y"]
        sx, sy = get_indicator_spec(kx), get_indicator_spec(ky)
        compat = check_indicator_pair_validity(kx, ky)
        for w in compat.warnings:
            st.warning(sanitize_ui_text(w))

        panel_pair, meta_pair = build_aligned_indicator_panel(
            df,
            indicator_keys=[kx, ky],
            reliability_mode=reliability_mode,
            segment_filter=eff_seg,
            zone_filter=eff_zone_filter,
            year_range=year_range,
            months=eff_months_filter,
        )

        if panel_pair.empty or kx not in panel_pair.columns or ky not in panel_pair.columns:
            st.warning("Aucun chevauchement temporel suffisant pour cette paire avec ces filtres.")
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
            within_r = cmp.get("within_territory")

            kpi_row(
                [
                    {
                        "label": f"r brut ({corr_method.capitalize()})",
                        "value": _fmt_num(raw_r["r"], 3),
                        "period": f"n = {raw_r['n']} ({meta_pair['alignment_grain']})",
                        "tone": "teal",
                    },
                    {
                        "label": "r différencié (Δ1)" if not (within_r and within_r.get("r") is not None) else "r intra-terr. / Δ1",
                        "value": _fmt_num(det_r["r"], 3) if not (within_r and within_r.get("r") is not None) else f"{_fmt_num(within_r['r'], 3)} / {_fmt_num(det_r['r'], 3)}",
                        "period": "Variations premières sans tendance",
                        "tone": "error" if cmp["spurious_trend_risk"] else "success",
                    },
                    {
                        "label": "r partiel (hors temps)",
                        "value": _fmt_num(part_r.get("r"), 3),
                        "period": "Après contrôle linéaire du temps",
                        "tone": "default",
                    },
                    {
                        "label": "Part directe paire",
                        "value": f"{meta_pair['official_pct_mean']:.0f}",
                        "unit": "%",
                        "period": meta_pair.get("paired_period_label") or f"{meta_pair.get('period_start', '—')} → {meta_pair.get('period_end', '—')}",
                        "tone": "success" if meta_pair["official_pct_mean"] >= 50.0 else "amber",
                    },
                ]
            )

            if cmp["spurious_trend_risk"]:
                callout_box(
                    "Corrélation tendancielle fallacieuse détectée",
                    (
                        f"L'association brute ({_fmt_num(raw_r['r'], 3)}) s'effondre ou s'inverse après différenciation première "
                        f"({_fmt_num(det_r['r'], 3)}). Elle reflète une tendance commune et non une relation directe."
                    ),
                    warning=True,
                )
            elif raw_r["r"] is not None:
                p_txt = (
                    f"p = {raw_r['p_value']:.4g}"
                    if (raw_r["p_value"] is not None and raw_r.get("p_value_valid"))
                    else "lecture descriptive (p-value iid non calibrée sur série dépendante/reconstruite)"
                )
                callout_box(
                    "Interprétation",
                    f"Association {raw_r['strength_fr'].lower()} en niveau (r = {raw_r['r']:+.3f}, {p_txt}) et r = {_fmt_num(det_r['r'], 3)} en Δ1.",
                    warning=False,
                )

            sc1, sc2 = st.columns(2, gap="medium")
            with sc1:
                fig_sc = plot_scatter_with_trendline(
                    panel_pair,
                    kx,
                    ky,
                    sx.label_fr,
                    sy.label_fr,
                    sx.unit,
                    sy.unit,
                    subtitle=f"{meta_pair['alignment_grain']} · {meta_pair['period_start']} → {meta_pair['period_end']}",
                )
                _render_plot(fig_sc, key="stat_plot_scatter")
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
                    _render_plot(plot_lag_correlation_bars(lag_df, sx.label_fr, sy.label_fr), key="stat_plot_lag")
                else:
                    st.info("Série alignée trop courte (< 8 périodes) pour la corrélation croisée décalée.")

        section_header(
            "Matrice de corrélation multi-indicateurs & correction FDR",
            "Sélection par défaut sans paires mécaniquement identiques (voyageurs/mois vs flux/jour exclus conjointement).",
        )
        default_mat_keys = ["monthly_passengers", "ipc_transport", "ipc_fuel", "unemployment_rate", "new_registrations"]
        mat_keys = st.multiselect(
            "Indicateurs de la matrice",
            options=indicator_keys,
            default=default_mat_keys,
            format_func=lambda k: INDICATOR_REGISTRY[k].label_fr,
            placeholder="Sélectionnez au moins 2 indicateurs",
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
                    subtitle=f"Alignement : {mat_meta['alignment_grain']} · Officiel moy. : {mat_meta['official_pct_mean']:.1f} %",
                )
                _render_plot(fig_hm, key="stat_plot_corr_hm")

                ranked_disp = mat_res["ranked_pairs"].copy()
                for c_key, c_lbl in (("key_x", "Indicateur X"), ("key_y", "Indicateur Y")):
                    if c_key in ranked_disp.columns:
                        ranked_disp[c_lbl] = ranked_disp[c_key].map(lambda k: lbl_map.get(k, k))
                        ranked_disp = ranked_disp.drop(columns=[c_key])
                front_cols = [c for c in ("Indicateur X", "Indicateur Y") if c in ranked_disp.columns]
                other_cols = [c for c in ranked_disp.columns if c not in front_cols]
                ranked_disp = ranked_disp[front_cols + other_cols]
                _render_df(ranked_disp, hide_index=True)
                _csv_download(ranked_disp, f"correlations_fdr_{corr_method}.csv", "Exporter les corrélations (CSV)", key="dl_corr_mat")

    # =========================================================================
    # MODULE 4 : TESTS D'HYPOTHÈSES & RÉGRESSION
    # =========================================================================
    elif active_stat_module == _STAT_MODULES[3]:
        section_header(
            "Tests de comparaison (Shapiro–Wilk, Levene & taille d'effet)",
            "Vérification automatique des hypothèses. En présence d'autocorrélation ou de données reconstruites, la lecture est strictement descriptive.",
        )

        test_mode = st.radio(
            "Type de comparaison",
            options=["two_periods", "two_groups", "multi_groups", "chi_square"],
            format_func=lambda m: {
                "two_periods": "Deux périodes historiques (P2 − P1)",
                "two_groups": "Deux segments / zones",
                "multi_groups": "k ≥ 3 groupes (ANOVA / Kruskal)",
                "chi_square": "Indépendance (Khi-deux)",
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
                hp1, hp2, hp3 = st.columns([1.5, 1.4, 1.1])
                with hp1:
                    if yrs[0] >= yrs[-2]:
                        split_y = yrs[0]
                        st.caption(f"Année de coupure unique : {split_y}")
                    else:
                        split_y = st.slider(
                            "Année de coupure (P1 ≤ année < P2)",
                            min_value=yrs[0],
                            max_value=yrs[-2],
                            value=min(mid_y, yrs[-2]),
                            key="stat_ht_split",
                        )
                with hp2:
                    override = st.selectbox(
                        "Test statistique",
                        ["auto", "student_t", "welch_t", "mann_whitney"],
                        format_func=lambda x: {
                            "auto": "Automatique (recommandé)",
                            "student_t": "t de Student",
                            "welch_t": "t de Welch",
                            "mann_whitney": "Mann–Whitney U",
                        }[x],
                        key="stat_ht_ov1",
                    )
                with hp3:
                    st.caption(f"**P1 (avant) :** {yrs[0]}–{split_y}\n\n**P2 (après) :** {split_y + 1}–{yrs[-1]}")

                g1_before = clean_df[clean_df["Annee"] <= split_y]["_value"]
                g2_after = clean_df[clean_df["Annee"] > split_y]["_value"]
                # CORRECTION SIGNE P0 : passer (P2, P1) afin que diff_mean = P2 - P1 (après − avant)
                res_ht = compare_two_groups(
                    g2_after,
                    g1_before,
                    label_a=f"P2 ({split_y + 1}–{yrs[-1]})",
                    label_b=f"P1 ({yrs[0]}–{split_y})",
                    test_override=override,
                    alpha=alpha,
                    is_time_series=True,
                    is_reconstructed=reliability["official_pct"] < 50.0,
                    unit=spec.unit,
                )
                _render_two_group_test_result(res_ht, spec.unit, diff_label="Écart (P2 − P1)")

        elif test_mode == "two_groups":
            grp_col = st.selectbox("Variable de regroupement", ["Segment", "canonical_name", "Statut_Donnee"], key="stat_ht_gcol")
            grp_df_src = native_df if (grp_col == "Segment" and len(selected_segments) == 1) else clean_df
            modalities = sorted(grp_df_src[grp_col].dropna().astype(str).unique().tolist()) if not grp_df_src.empty else []
            if len(modalities) < 2:
                st.warning(f"Moins de 2 modalités disponibles pour `{grp_col}` sur cette sélection.")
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
                    ga = grp_df_src[grp_df_src[grp_col].astype(str) == m_a]["_value"]
                    gb = grp_df_src[grp_df_src[grp_col].astype(str) == m_b]["_value"]
                    res_ht2 = compare_two_groups(
                        ga,
                        gb,
                        label_a=m_a,
                        label_b=m_b,
                        test_override=override2,
                        alpha=alpha,
                        is_time_series=True,
                        is_reconstructed=reliability["official_pct"] < 50.0,
                        unit=spec.unit,
                    )
                    _render_two_group_test_result(res_ht2, spec.unit, diff_label="Écart (A − B)")

        elif test_mode == "multi_groups":
            mg_col = st.selectbox("Dimension multi-groupes (k ≥ 3)", ["Segment", "canonical_name", "Mois", "Statut_Donnee"], key="stat_ht_mgcol")
            ov_mg = st.selectbox(
                "Méthode",
                ["auto", "anova", "kruskal"],
                format_func=lambda x: {"auto": "Automatique (recommandé)", "anova": "ANOVA à un facteur", "kruskal": "Kruskal–Wallis"}[x],
                key="stat_ht_ovmg",
            )
            mg_src = native_df if (mg_col == "Segment" and len(selected_segments) == 1) else clean_df
            groups_map = {str(k): g["_value"] for k, g in mg_src.groupby(mg_col)} if not mg_src.empty else {}
            res_mg = compare_multiple_groups(
                groups_map,
                test_override=ov_mg,
                alpha=alpha,
                is_time_series=True,
                is_reconstructed=reliability["official_pct"] < 50.0,
            )
            if not res_mg["success"]:
                st.warning(sanitize_ui_text(res_mg["message"]))
            else:
                for w in res_mg["warnings"]:
                    st.warning(sanitize_ui_text(w))
                p_valid_mg = bool(res_mg.get("p_value_valid", False))
                kpi_row(
                    [
                        {"label": "Test retenu", "value": res_mg["test_code"].upper(), "tone": "teal"},
                        {"label": "Statistique", "value": f"{res_mg['statistic']:.2f}", "tone": "default"},
                        {
                            "label": "p-value (iid)",
                            "value": f"{res_mg['p_value']:.4g}" if p_valid_mg else "Non valide",
                            "period": "Inférence valide" if p_valid_mg else f"p nom. = {res_mg['p_value']:.2e} (descriptif)",
                            "tone": "default" if p_valid_mg else "amber",
                        },
                        {
                            "label": res_mg["effect_size_name"],
                            "value": f"{res_mg['effect_size_value']:.3f}",
                            "period": res_mg["effect_magnitude_fr"],
                            "tone": "teal",
                        },
                    ]
                )
                callout_box(res_mg["h0"], res_mg["interpretation_fr"], warning=not p_valid_mg)
                _render_df(res_mg["group_summary"], hide_index=True)
                _csv_download(res_mg["group_summary"], f"test_multi_groupes_{selected_indicator}.csv", "Exporter (CSV)", key="dl_ht_mg")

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
                    st.warning(sanitize_ui_text(chi_res["message"]))
                else:
                    kpi_row(
                        [
                            {"label": "Statistique χ²", "value": f"{chi_res['statistic']:.2f}", "tone": "teal"},
                            {"label": "p-value", "value": f"{chi_res['p_value']:.4g}", "tone": "default"},
                            {"label": "Degrés de liberté", "value": str(chi_res["dof"]), "tone": "default"},
                            {"label": "V de Cramér", "value": f"{chi_res['cramers_v']:.3f}", "tone": "teal"},
                        ]
                    )
                    st.info(sanitize_ui_text(chi_res["interpretation_fr"]))
                    _render_df(chi_res["contingency_table"], hide_index=False)

        # ── Régression exploratoire chronologique (ex-Onglet 7, synchronisée) ──
        section_header(
            "Régression explicative exploratoire (validation chronologique 80/20)",
            "Séparation chronologique stricte sans fuite temporelle. Les associations ne constituent pas une preuve causale.",
        )

        reg_seg_options = [
            "Tramway_Casa",
            "Bus_Casa",
            "TNR_Casa_Settat",
            "Autoroute_A3_A31",
            "Trafic_Routier_Postes_Permanents",
            "(Tous natifs)",
        ]
        default_reg_seg_idx = reg_seg_options.index(primary_seg_active) if primary_seg_active in reg_seg_options else 0

        r1, r2, r3, r4 = st.columns([1.5, 2.0, 1.3, 1.1])
        with r1:
            reg_target = st.selectbox(
                "Variable cible (Y)",
                options=["monthly_passengers", "daily_flow", "saturation_rate", "accidents", "new_registrations"],
                format_func=lambda k: INDICATOR_REGISTRY[k].label_fr,
                key="stat_reg_target",
            )
        with r2:
            candidate_x = [
                k
                for k in ["ipc_transport", "ipc_fuel", "unemployment_rate", "activity_rate", "population", "network_length", "fleet_size", "average_fare", "frequency", "new_registrations"]
                if k != reg_target
            ]
            reg_features = st.multiselect(
                "Variables explicatives (X)",
                options=candidate_x,
                default=[k for k in ["ipc_fuel", "unemployment_rate"] if k in candidate_x],
                format_func=lambda k: INDICATOR_REGISTRY[k].label_fr,
                placeholder="Choisir 1 ou plusieurs prédicteurs",
                key="stat_reg_features",
            )
        with r3:
            reg_model = st.selectbox(
                "Modèle",
                options=["ols", "robust", "ridge"],
                format_func=lambda m: {
                    "ols": "MCO (Linéaire)",
                    "robust": "Robuste (Huber RLM)",
                    "ridge": "Régularisée (Ridge)",
                }[m],
                key="stat_reg_model",
            )
        with r4:
            reg_seg = st.selectbox(
                "Segment Y",
                options=reg_seg_options,
                format_func=lambda s: s if s == "(Tous natifs)" else MODE_NAMES.get(s, s),
                index=default_reg_seg_idx,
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
                st.warning(sanitize_ui_text(reg_res["message"]))
            else:
                met = reg_res["metrics"]
                diag = reg_res["diagnostics"]
                kpi_row(
                    [
                        {"label": "R² (Train)", "value": _fmt_num(met["r2_train"], 3), "period": f"R² ajusté : {_fmt_num(met['adj_r2_train'], 3)}", "tone": "teal"},
                        {"label": "RMSE Train", "value": _fmt_kpi(met["rmse_train"], 2), "tone": "default"},
                        {"label": "RMSE Test chrono.", "value": _fmt_kpi(met["rmse_test"], 2), "tone": "amber" if (met["rmse_test"] and met["rmse_train"] and met["rmse_test"] > 1.8 * met["rmse_train"]) else "default"},
                        {"label": "Durbin–Watson", "value": _fmt_num(diag["durbin_watson"], 2), "period": "≈ 2 = sans autocorr.", "tone": "amber" if (diag["durbin_watson"] is not None and diag["durbin_watson"] < 1.5) else "default"},
                        {"label": "VIF max", "value": _fmt_num(diag["max_vif"], 2), "period": "< 5 = colinéarité faible", "tone": "default"},
                    ]
                )

                if reg_res["warnings"]:
                    callout_box(
                        "Diagnostics & limites de la régression",
                        " · ".join(sanitize_ui_text(w) for w in reg_res["warnings"]),
                        warning=True,
                    )

                coef_disp = reg_res["coefficients"].copy()
                coef_disp["Variable"] = coef_disp["Variable"].apply(lambda c: INDICATOR_REGISTRY[c].label_fr if c in INDICATOR_REGISTRY else c)
                _render_df(coef_disp, hide_index=True)
                _csv_download(coef_disp, f"regression_{reg_model}_{reg_target}.csv", "Exporter les coefficients (CSV)", key="dl_reg_coef")

                target_spec = get_indicator_spec(reg_target)
                fig_ovf, fig_res = plot_regression_diagnostics(reg_res["predictions_df"], target_spec.label_fr, target_spec.unit)
                rc1, rc2 = st.columns(2, gap="medium")
                with rc1:
                    _render_plot(fig_ovf, key="stat_plot_reg_ovf")
                with rc2:
                    _render_plot(fig_res, key="stat_plot_reg_res")


def _render_two_group_test_result(res: dict[str, Any], unit: str, diff_label: str = "Écart de moyennes") -> None:
    if not res.get("success"):
        st.warning(sanitize_ui_text(res.get("message", "Test non réalisable.")))
        return

    eff = res["effect_sizes"]
    p_valid = bool(res.get("p_value_valid", False))

    kpi_row(
        [
            {"label": "Test retenu", "value": res["test_code"].replace("_", " ").title(), "tone": "teal"},
            {"label": "Statistique", "value": f"{res['statistic']:.2f}", "tone": "default"},
            {
                "label": "p-value (iid)",
                "value": f"{res['p_value']:.4g}" if p_valid else "Non valide",
                "period": "Inférence iid valide" if p_valid else f"p nom. = {res['p_value']:.2e} (descriptif seul)",
                "tone": "success" if p_valid else "amber",
            },
            {
                "label": diff_label,
                "value": _fmt_kpi(res["diff_mean"], 2, signed=True),
                "unit": unit,
                "tone": "teal" if res["diff_mean"] >= 0 else "error",
            },
            {
                "label": "Taille d'effet (Hedges' g)",
                "value": _fmt_num(eff["hedges_g"], 2),
                "period": eff["magnitude_fr"],
                "tone": "default",
            },
        ]
    )

    callout_box(
        f"{res['h0']}",
        sanitize_ui_text(res["interpretation_fr"]),
        warning=not p_valid,
    )

    if res["ci_low"] is not None:
        st.caption(
            f"IC {int((1 - res['alpha']) * 100)} % sur l'écart : **[{_fmt_kpi(res['ci_low'], 2, signed=True)} ; {_fmt_kpi(res['ci_high'], 2, signed=True)}]** {unit} · "
            f"A : n = {res['n_a']} (moy. {_fmt_kpi(res['mean_a'])}, méd. {_fmt_kpi(res['median_a'])}) · "
            f"B : n = {res['n_b']} (moy. {_fmt_kpi(res['mean_b'])}, méd. {_fmt_kpi(res['median_b'])})."
        )

    with st.expander("Vérification des hypothèses (Shapiro–Wilk & Levene)", expanded=False):
        a_info = res["assumptions"]
        rows = []
        if a_info.get("normality_a"):
            rows.append({"Hypothèse": "Normalité Groupe A (Shapiro–Wilk)", "p-value": a_info["normality_a"]["p_value"], "Diagnostic": a_info["normality_a"]["note"]})
        if a_info.get("normality_b"):
            rows.append({"Hypothèse": "Normalité Groupe B (Shapiro–Wilk)", "p-value": a_info["normality_b"]["p_value"], "Diagnostic": a_info["normality_b"]["note"]})
        if a_info.get("levene"):
            rows.append({"Hypothèse": "Homogénéité des variances (Levene)", "p-value": a_info["levene"]["p_value"], "Diagnostic": a_info["levene"]["note"]})
        _render_df(pd.DataFrame(rows), hide_index=True)
