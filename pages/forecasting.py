"""07 — Prévisions et scénarios (validation multi-horizons, par modèle et sans fuite temporelle)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from src.forecasting.backtesting import (
    ANNUAL_HORIZONS,
    IPC_REFERENCE_CUTOFFS_12M,
    MONTHLY_HORIZONS,
    QUALIFICATION_THRESHOLDS,
    evaluate_model_qualification,
    run_full_forecasting_pipeline,
    run_horizon_rolling_origin_evaluation,
    run_multi_horizon_evaluation,
    run_multi_period_backtest_evaluation,
)
from src.forecasting.data_preparation import (
    FORECAST_TARGET_CATALOG,
    audit_forecastable_series,
    prepare_forecast_series,
)
from src.forecasting.models import MODEL_LABELS_FR
from src.forecasting.uncertainty import compute_forecast_reliability_sensitivity
from src.forecasting.visualization import (
    plot_annual_2030_bars,
    plot_backtest_trajectories,
    plot_forecast_trajectory,
    plot_model_comparison_ratio_naive,
    plot_multi_period_model_comparison,
    plot_performance_by_horizon,
    plot_test_residuals,
)
from src.indicator_registry import RELIABILITY_MODES, get_indicator_spec
from ui.chart_theme import (
    format_compact_number,
    format_number,
    render_dataframe,
    render_plotly,
    styled_table,
)
from ui.components import (
    callout_box,
    empty_state,
    export_csv_button,
    insight_card,
    kpi_row,
    methodological_note,
    page_footer,
    sanitize_ui_text,
    section_header,
    source_caption,
)
from ui.layouts import render_standard_page_shell

# Catalogue UI épuré : 7 séries actuelles et défendables (défaut = IPC Transport 100 % Officiel)
# Aucun statut « Qualifié » codé en dur : toute qualification est calculée dynamiquement.
UI_FORECAST_SERIES_ORDER: tuple[str, ...] = (
    "ipc_transport_casa",
    "ipc_fuel_casa",
    "tramway_passengers",
    "highway_a3_traffic",
    "permanent_posts_traffic",
    "tnr_passengers",
    "tramway_saturation",
)

# Modèles statistiques éprouvés évalués séparément sur chaque horizon
UI_MODELS_MONTHLY: tuple[str, ...] = (
    "naive",
    "seasonal_naive",
    "moving_average",
    "exponential_smoothing",
    "holt_winters",
    "sarima",
)
UI_MODELS_ANNUAL: tuple[str, ...] = (
    "naive",
    "moving_average",
    "exponential_smoothing",
    "holt_winters",
    "arima",
)

# Libellés concis (lisibles sur mobile 390 px) SANS aucun statut codé en dur
UI_SERIES_LABELS_FR: dict[str, str] = {
    "ipc_transport_casa": "IPC Transport — Casablanca (HCP)",
    "ipc_fuel_casa": "IPC Carburants — Casablanca (HCP)",
    "tramway_passengers": "Tramway — Voyageurs/mois (Casablanca)",
    "highway_a3_traffic": "Autoroutes A3–A31 — Trafic (véh./j)",
    "permanent_posts_traffic": "Postes permanents — Trafic (véh./j)",
    "tnr_passengers": "Train TNR Casa–Settat (série modélisée)",
    "tramway_saturation": "Tramway — Saturation (%)",
}

# Conservation explicite des 4 fenêtres historiques IPC de référence (août 2023, 2024, 2025, 2026)
IPC_MULTI_PERIOD_CUTOFFS: tuple[str, ...] = IPC_REFERENCE_CUTOFFS_12M


def _get_ui_catalog() -> list[dict[str, Any]]:
    by_id = {item["id"]: dict(item) for item in FORECAST_TARGET_CATALOG}
    curated: list[dict[str, Any]] = []
    for sid in UI_FORECAST_SERIES_ORDER:
        if sid in by_id:
            spec = by_id[sid]
            if sid in UI_SERIES_LABELS_FR:
                spec["label_fr"] = UI_SERIES_LABELS_FR[sid]
            curated.append(spec)
    return curated


def _df_fingerprint(df: pd.DataFrame) -> str:
    fp = str(df.attrs.get("content_fingerprint", ""))
    if fp:
        return fp
    return f"{len(df)}:{len(df.columns)}"


@st.cache_data(show_spinner=False, max_entries=16)
def _cached_pipeline(
    _df: pd.DataFrame,
    content_fp: str,
    indicator_key: str,
    segment: str | None,
    zone: str | None,
    frequency: str,
    reliability_mode: str,
    horizon: int,
    selected_models: tuple[str, ...],
    allow_non_negative: bool,
) -> dict[str, Any]:
    _ = content_fp
    prepared = prepare_forecast_series(
        _df,
        indicator_key=indicator_key,
        segment=segment,
        zone=zone,
        frequency=frequency,
        reliability_mode=reliability_mode,
    )
    if not prepared.is_eligible:
        return {"success": False, "prepared": prepared, "message": prepared.ineligibility_reason}

    sel_m = [m for m in selected_models if m in prepared.eligible_models]
    if not sel_m:
        sel_m = [m for m in prepared.eligible_models if m in (set(UI_MODELS_MONTHLY) | set(UI_MODELS_ANNUAL))]
    return run_full_forecasting_pipeline(
        prepared,
        horizon=horizon,
        selected_models=sel_m,
        allow_non_negative=allow_non_negative,
    )


@st.cache_data(show_spinner=False, max_entries=24)
def _cached_horizon_eval(
    _df: pd.DataFrame,
    content_fp: str,
    indicator_key: str,
    segment: str | None,
    zone: str | None,
    frequency: str,
    reliability_mode: str,
    horizon: int,
    selected_models: tuple[str, ...],
    allow_non_negative: bool,
) -> dict[str, Any]:
    """Validation rolling-origin indépendante pour l'horizon EXACT `horizon` et chaque modèle fixe + auto."""
    _ = content_fp
    prepared = prepare_forecast_series(
        _df,
        indicator_key=indicator_key,
        segment=segment,
        zone=zone,
        frequency=frequency,
        reliability_mode=reliability_mode,
    )
    return run_horizon_rolling_origin_evaluation(
        prepared=prepared,
        horizon=int(horizon),
        selected_models=list(selected_models),
        allow_overlap=False,
        allow_non_negative=allow_non_negative,
    )


@st.cache_data(show_spinner=False, max_entries=12)
def _cached_multi_horizon_eval(
    _df: pd.DataFrame,
    content_fp: str,
    indicator_key: str,
    segment: str | None,
    zone: str | None,
    frequency: str,
    reliability_mode: str,
    selected_models: tuple[str, ...],
    allow_non_negative: bool,
) -> dict[str, Any]:
    """Benchmark complet multi-horizons (3/6/12/24/60 mois ou 1/2/3/5 ans) par modèle et procédure auto."""
    _ = content_fp
    prepared = prepare_forecast_series(
        _df,
        indicator_key=indicator_key,
        segment=segment,
        zone=zone,
        frequency=frequency,
        reliability_mode=reliability_mode,
    )
    return run_multi_horizon_evaluation(
        prepared=prepared,
        selected_models=list(selected_models),
        horizons=MONTHLY_HORIZONS if frequency == "MS" else ANNUAL_HORIZONS,
        allow_overlap=False,
        allow_non_negative=allow_non_negative,
    )


@st.cache_data(show_spinner=False, max_entries=16)
def _cached_ipc_reference_eval(
    _df: pd.DataFrame,
    content_fp: str,
    indicator_key: str,
    segment: str | None,
    zone: str | None,
    frequency: str,
    reliability_mode: str,
    horizon: int,
    cutoffs: tuple[str, ...],
    selected_models: tuple[str, ...],
    allow_non_negative: bool,
) -> dict[str, Any]:
    """Protocole historique de référence IPC (août 2023, 2024, 2025, 2026) à l'horizon exact `horizon`."""
    _ = content_fp
    return run_multi_period_backtest_evaluation(
        df=_df,
        indicator_key=indicator_key,
        segment=segment,
        zone=zone,
        selected_models=list(selected_models),
        cutoffs=list(cutoffs),
        horizon=int(horizon),
        frequency=frequency,
        reliability_mode=reliability_mode,
        allow_non_negative=allow_non_negative,
    )


@st.cache_data(show_spinner=False, max_entries=6)
def _cached_audit_catalog(_df: pd.DataFrame, content_fp: str, reliability_mode: str) -> pd.DataFrame:
    _ = content_fp
    full_audit = audit_forecastable_series(_df, reliability_mode=reliability_mode)
    if full_audit.empty or "id" not in full_audit.columns:
        return full_audit
    return full_audit[full_audit["id"].isin(UI_FORECAST_SERIES_ORDER)].reset_index(drop=True)


@st.cache_data(show_spinner=False, max_entries=16)
def _cached_sensitivity(
    _df: pd.DataFrame,
    content_fp: str,
    indicator_key: str,
    segment: str | None,
    zone: str | None,
    model_key: str,
    horizon: int,
    frequency: str,
    hyperparams_items: tuple[tuple[str, Any], ...],
) -> tuple[pd.DataFrame, str]:
    _ = content_fp
    hp = dict(hyperparams_items)
    return compute_forecast_reliability_sensitivity(
        _df,
        indicator_key=indicator_key,
        segment=segment,
        zone=zone,
        model_key=model_key,
        horizon=horizon,
        frequency=frequency,
        hyperparams=hp,
    )


def _fmt_kpi_val(val: float | None, unit: str) -> str:
    if val is None or pd.isna(val):
        return "—"
    if abs(float(val)) >= 100_000:
        return format_compact_number(val, decimals=2)
    return format_number(val, 1)


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="DATA SCIENCE & PRÉVISION",
        title="07 — Prévisions et scénarios",
        objective=(
            "Validation chronologique indépendante par horizon (3/6/12/24/60 mois · 1/2/3/5 ans) et par modèle "
            "(modèles fixes vs procédure de sélection automatique), avec intervalles conformes pré-test et qualification dynamique."
        ),
        show_active_filters=False,
        require_non_empty=False,
    )
    if ctx is None:
        return
    df_full, _ = ctx
    content_fp = _df_fingerprint(df_full)

    ui_catalog = _get_ui_catalog()
    catalog_by_id = {item["id"]: item for item in ui_catalog}

    # ── Panneau de configuration compact ─────────────────────────────────────
    with st.form("fc_config_form", border=True):
        c1, c2, c3, c4, c5 = st.columns([2.5, 0.95, 1.45, 0.95, 1.0])
        with c1:
            target_id = st.selectbox(
                "Série cible à prévoir",
                options=list(catalog_by_id.keys()),
                format_func=lambda tid: catalog_by_id[tid]["label_fr"],
                index=0,
                key="fc_target_id",
            )
        with c2:
            freq = st.selectbox(
                "Fréquence",
                options=["MS", "YS"],
                format_func=lambda f: "Mensuelle" if f == "MS" else "Annuelle",
                index=0,
                key="fc_freq",
            )
        with c3:
            rel_mode = st.selectbox(
                "Mode de fiabilité",
                options=list(RELIABILITY_MODES.keys()),
                format_func=lambda k: RELIABILITY_MODES[k]["short_label"],
                index=2,
                key="fc_rel_mode",
            )
        with c4:
            horizon_opts = list(MONTHLY_HORIZONS) if freq == "MS" else list(ANNUAL_HORIZONS)
            default_h_idx = 2 if len(horizon_opts) > 2 else 0
            horizon = st.selectbox(
                "Horizon",
                options=horizon_opts,
                format_func=lambda h: f"{h} mois" if freq == "MS" else f"{h} an(s)",
                index=default_h_idx,
                key=f"fc_horizon_val_{freq}",
            )
        with c5:
            st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
            st.form_submit_button("Actualiser", type="primary", use_container_width=True)

    target_spec = catalog_by_id[target_id]
    allowed_models = UI_MODELS_MONTHLY if freq == "MS" else UI_MODELS_ANNUAL
    unit_h = "mois" if freq == "MS" else "an(s)"

    with st.spinner("Calcul des prévisions, du backtesting par horizon et des intervalles conformes..."):
        pipe = _cached_pipeline(
            df_full,
            content_fp=content_fp,
            indicator_key=target_spec["indicator_key"],
            segment=target_spec["segment"],
            zone=target_spec["zone"],
            frequency=freq,
            reliability_mode=rel_mode,
            horizon=int(horizon),
            selected_models=allowed_models,
            allow_non_negative=bool(target_spec["allow_non_negative"]),
        )
        horizon_eval = (
            _cached_horizon_eval(
                df_full,
                content_fp=content_fp,
                indicator_key=target_spec["indicator_key"],
                segment=target_spec["segment"],
                zone=target_spec["zone"],
                frequency=freq,
                reliability_mode=rel_mode,
                horizon=int(horizon),
                selected_models=allowed_models,
                allow_non_negative=bool(target_spec["allow_non_negative"]),
            )
            if pipe.get("success")
            else None
        )

    prepared = pipe["prepared"]

    if not pipe.get("success"):
        empty_state(
            f"Série non éligible ({target_spec['label_fr']})",
            sanitize_ui_text(pipe.get("message", "Historique insuffisant pour ce mode de fiabilité.")),
        )
        st.caption(
            "Conseil : sélectionnez le mode « Toutes les observations » ou une série déclarée officielle directe (IPC Transport / Carburants)."
        )
        page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)
        return

    comp_df: pd.DataFrame = pipe["comparison_df"]
    best_key: str = pipe["best_model_key"]
    split_meta: dict[str, Any] = pipe["split_meta"]
    hist_df: pd.DataFrame = prepared.series_df
    model_options = list(pipe["models"].keys())
    default_idx = model_options.index(best_key) if best_key in model_options else 0
    vintage_audit = pipe.get("vintage_audit", {})
    official_pct = float(prepared.reliability.get("official_pct", 0.0))
    rec_pct_series = float(vintage_audit.get("reconstructed_pct", 0.0))

    # Sélecteur du modèle consulté AU-DESSUS des 3 onglets pour synchroniser toutes les vues (Phase 4 & Phase 9)
    sel_m = st.selectbox(
        "Modèle consulté (toutes les métriques, intervalles et la qualification s'actualisent pour ce modèle fixe et cet horizon)",
        options=model_options,
        index=default_idx,
        format_func=lambda k: f"{MODEL_LABELS_FR.get(k, k)}" + (" ★ (Retenu en Validation)" if k == best_key else ""),
        key=f"fc_interactive_model_{target_id}_{freq}_{rel_mode}_{horizon}",
    )

    # ── 3 onglets synthétiques ───────────────────────────────────────────────
    tab_main, tab_bench, tab_rel = st.tabs(
        [
            "Prévision & Projection 2030",
            "Benchmark multi-horizons & Backtesting",
            "Intervalles, Fiabilité & Limites",
        ]
    )
    art = pipe["models"][sel_m]
    t_met = art["test_metrics"]
    iv_meta_sel = art.get("interval_meta", {})
    fut_sel = art["future_df"].copy()

    # Métriques propres au modèle fixe consulté `sel_m` ET à la procédure auto sur l'horizon EXACT `horizon`
    fixed_h_stats = (horizon_eval or {}).get("per_model_metrics", {}).get(sel_m, {})
    auto_h_stats = (horizon_eval or {}).get("auto_selection_summary", {})
    h_evaluated = int((horizon_eval or {}).get("horizon_evaluated", 0))
    n_win_h = int((horizon_eval or {}).get("n_windows", 0))
    n_pts_h = int(fixed_h_stats.get("n_eval_points", 0))

    # Qualification dynamique STRICTEMENT propre à (Série, Modèle consulté sel_m, Fréquence, Horizon, Fiabilité, Origine)
    qual_sel = evaluate_model_qualification(
        prepared=prepared,
        model_key=sel_m,
        model_artifact=art,
        comparison_df=comp_df,
        horizon=int(horizon),
        n_test=int(split_meta["n_test"]),
        reconstructed_pct=rec_pct_series,
        horizon_eval=horizon_eval,
        evaluation_role="fixed_model",
    )
    qual_auto = evaluate_model_qualification(
        prepared=prepared,
        model_key=best_key,
        model_artifact=pipe["models"][best_key],
        comparison_df=comp_df,
        horizon=int(horizon),
        n_test=int(split_meta["n_test"]),
        reconstructed_pct=rec_pct_series,
        horizon_eval=horizon_eval,
        evaluation_role="auto_selection",
    )

    # =========================================================================
    # ONGLET 1 : PRÉVISION & PROJECTION 2030
    # =========================================================================
    with tab_main:
        today_dt = pd.Timestamp(date.today())
        last_obs_ts = pd.Timestamp(hist_df["date"].iloc[-1])
        age_vs_today_m = max(0, (today_dt.year - last_obs_ts.year) * 12 + (today_dt.month - last_obs_ts.month))
        role_lbl = (
            f"Modèle fixe consulté & retenu en validation ({art['model_label']})"
            if sel_m == best_key
            else f"Modèle fixe consulté ({art['model_label']} ; retenu en validation : {pipe['models'][best_key]['model_label']})"
        )
        status_lbl = qual_sel["operational_status"]
        detail_parts = [
            f"Base d'évaluation : {qual_sel.get('evaluation_basis', '—')}",
            f"Horizon demandé : {horizon} {unit_h} · Horizon évalué : {h_evaluated} {unit_h}",
        ]
        if qual_sel.get("unmet_criteria"):
            detail_parts.append("Motifs bloquants : " + " · ".join(qual_sel["unmet_criteria"]))
        if qual_sel.get("reserves"):
            detail_parts.append("Réserves : " + " · ".join(qual_sel["reserves"]))
        detail_parts.append(
            f"Dernière obs. : {prepared.observed_through} · Date d'origine production : {prepared.observed_through} "
            f"(écart vs {today_dt.strftime('%Y-%m')} : {age_vs_today_m} mois) · Reconstruit : {rec_pct_series:.1f} %"
        )
        callout_box(
            f"{status_lbl} — {role_lbl}",
            " · ".join(detail_parts) + ".",
            warning=not (status_lbl == "Prévision évaluée avec résultats robustes"),
        )

        last_hist_val = float(hist_df["value"].iloc[-1])
        last_hist_dt = pd.Timestamp(hist_df["date"].iloc[-1]).strftime("%Y-%m")
        end_fc_val = float(fut_sel["forecast"].iloc[-1])
        end_fc_dt = pd.Timestamp(fut_sel["date"].iloc[-1]).strftime("%Y-%m")
        delta_pct = ((end_fc_val - last_hist_val) / abs(last_hist_val) * 100.0) if abs(last_hist_val) > 1e-9 else None

        ratio_h_fixed = fixed_h_stats.get("agg_ratio_naive")
        ratio_h_snaive = fixed_h_stats.get("agg_ratio_snaive")
        ratio_h_auto = auto_h_stats.get("agg_ratio_naive")
        picp95_h = fixed_h_stats.get("picp_95", t_met.get("picp_95"))
        picp80_h = fixed_h_stats.get("picp_80", t_met.get("picp_80"))
        n_cov_h = n_pts_h if fixed_h_stats else int(split_meta["n_test"])
        mae_disp = fixed_h_stats.get("agg_mae", t_met.get("mae"))
        smape_disp = fixed_h_stats.get("agg_smape", t_met.get("smape"))
        bias_disp = fixed_h_stats.get("agg_bias", t_met.get("bias"))

        ratio_unit = (
            "< 1 = bat Naïf"
            if (ratio_h_fixed is not None and ratio_h_fixed < 1.0)
            else ("≥ 1 = ne bat pas Naïf" if ratio_h_fixed is not None else "Non évaluable")
        )

        kpi_row(
            [
                {
                    "label": "Modèle fixe consulté",
                    "value": art["model_label"],
                    "period": f"Retenu en val. : {pipe['models'][best_key]['model_label']} · fin {prepared.observed_through}",
                    "reliability": f"Horizon évalué : {h_evaluated}/{horizon} {unit_h} · {n_win_h} fenêtre(s) ({n_pts_h} pts)",
                    "tone": "teal",
                },
                {
                    "label": f"Ratio vs Naïf (H={horizon} {unit_h})",
                    "value": format_number(ratio_h_fixed, 3) if ratio_h_fixed is not None else "—",
                    "unit": ratio_unit,
                    "period": (
                        f"Naïf sais. : {format_number(ratio_h_snaive, 3)} · Auto : {format_number(ratio_h_auto, 3)}"
                        if ratio_h_snaive is not None
                        else f"Procédure auto : {format_number(ratio_h_auto, 3)} · Victoires : {fixed_h_stats.get('n_beats_naive', 0)}/{n_win_h}"
                    ),
                    "tone": "success" if (ratio_h_fixed is not None and ratio_h_fixed < 1.0) else "amber",
                },
                {
                    "label": f"Erreur H={horizon} (sMAPE / Biais)",
                    "value": format_number(smape_disp, 1),
                    "unit": "%",
                    "period": f"MAE : {_fmt_kpi_val(mae_disp, prepared.unit)} · Biais : {_fmt_kpi_val(bias_disp, prepared.unit)}",
                    "tone": "default",
                },
                {
                    "label": f"Couv. IC 95 % (n={n_cov_h})",
                    "value": format_number(picp95_h, 1),
                    "unit": "%",
                    "period": f"IC 80 % : {format_number(picp80_h, 1)} % · n_cal : {iv_meta_sel.get('calibration_sample_size', 0)}",
                    "tone": "teal" if (picp95_h is not None and picp95_h >= 85.0) else "amber",
                },
                {
                    "label": f"Fin d'horizon ({end_fc_dt})",
                    "value": _fmt_kpi_val(end_fc_val, prepared.unit),
                    "unit": prepared.unit,
                    "delta": f"{delta_pct:+.1f} % vs {last_hist_dt}" if delta_pct is not None else None,
                    "delta_tone": "pos" if (delta_pct or 0) > 0 else ("neg" if (delta_pct or 0) < 0 else "neu"),
                    "period": f"Direct : {official_pct:.1f} % · Reconstruit : {rec_pct_series:.1f} %",
                    "tone": "default",
                },
            ]
        )

        # Graphique principal pleine hauteur
        fig_main = plot_forecast_trajectory(
            hist_df=hist_df,
            test_df=art["test_df"],
            future_df=fut_sel,
            split_meta=split_meta,
            title=f"Prévision ({horizon} {unit_h}) — {target_spec['label_fr']}",
            unit=prepared.unit,
            model_label=art["model_label"],
            subtitle=(
                f"Dernière obs. : {last_hist_dt} · Reconstruit : {rec_pct_series:.1f} % · "
                f"{iv_meta_sel.get('calibration_basis', 'Intervalles pré-test')}"
            ),
            val_df=art.get("val_df"),
        )
        render_plotly(fig_main, key=f"fc_plot_main_{target_id}_{sel_m}_{freq}_{rel_mode}_{horizon}")

        if prepared.warnings or (freq == "MS" and horizon > prepared.n_observed * 0.5) or n_win_h < int((horizon_eval or {}).get("min_windows_required", 2)):
            with st.expander("Notes de préparation, horizon et limites d'évaluation", expanded=False):
                if horizon_eval and horizon_eval.get("insufficiency_reason"):
                    st.warning(sanitize_ui_text(horizon_eval["insufficiency_reason"]))
                if freq == "MS" and horizon > prepared.n_observed * 0.5:
                    st.warning(
                        f"L'horizon demandé ({horizon} mois) dépasse 50 % de l'historique ({prepared.n_observed} mois) : "
                        "l'extrapolation devient fortement incertaine."
                    )
                for w in prepared.warnings:
                    st.info(sanitize_ui_text(w))

        with st.expander("Consulter et exporter le tableau détaillé des prévisions futures", expanded=False):
            disp_fut = fut_sel.copy()
            disp_fut["Date"] = disp_fut["date"].dt.strftime("%Y-%m")
            disp_fut = disp_fut[["Date", "forecast", "lower_80", "upper_80", "lower_95", "upper_95"]].rename(
                columns={
                    "forecast": f"Prévision ({prepared.unit})",
                    "lower_80": "IC 80 % bas",
                    "upper_80": "IC 80 % haut",
                    "lower_95": "IC 95 % bas",
                    "upper_95": "IC 95 % haut",
                }
            )
            render_dataframe(styled_table(disp_fut.round(2)))
            export_csv_button(
                disp_fut.round(2),
                f"previsions_{target_id}_{sel_m}_{horizon}{'m' if freq == 'MS' else 'y'}.csv",
                "Exporter les prévisions futures (CSV)",
                key="fc_export_csv",
            )

        # Projection annuelle 2030 (toujours clairement qualifiée comme scénario conditionnel)
        proj_2030 = pipe["projection_2030_df"]
        section_header(
            "Projection annuelle conditionnelle jusqu'en 2030",
            sanitize_ui_text(prepared.projection_2030_reason),
        )
        if prepared.projection_2030_justified and not proj_2030.empty:
            _sp_2030 = get_indicator_spec(prepared.indicator_key)
            if _sp_2030.stock_or_flow == "flux" and _sp_2030.valid_aggregation == "mean":
                ann_unit_lbl = f"{_sp_2030.unit} (TMJA pondéré)"
            elif _sp_2030.stock_or_flow == "flux" and _sp_2030.valid_aggregation == "sum":
                ann_unit_lbl = _sp_2030.unit.replace("/mois", "/an")
            elif _sp_2030.stock_or_flow == "stock":
                ann_unit_lbl = f"{_sp_2030.unit} (fin d'année)"
            else:
                ann_unit_lbl = f"{_sp_2030.unit} (moyenne annuelle)"
            fig_2030 = plot_annual_2030_bars(
                proj_2030,
                title=f"Trajectoire annuelle conditionnelle jusqu'en 2030 ({pipe['best_model_label']}) — {prepared.indicator_label}",
                unit=ann_unit_lbl,
            )
            render_plotly(fig_2030, key=f"fc_plot_2030_{target_id}_{freq}_{rel_mode}")
            proj_years = proj_2030[proj_2030["Statut"].astype(str).str.contains("Projection", case=False)]
            extrap_span = f"{len(proj_years)} an(s)" if not proj_years.empty else "0 an"
            st.caption(
                f"**Statut 2030 : Scénario exploratoire conditionnel (jamais qualifié automatiquement)** · "
                f"Dernière obs. : {prepared.observed_through} · Durée extrapolée : {extrap_span} · "
                f"Modèle : {pipe['best_model_label']} · Reconstruit : {rec_pct_series:.1f} % · "
                "Intervalles heuristiques (ρ = 0,70 sur résidus mensuels) : ne tiennent pas compte des ruptures futures."
            )
            with st.expander("Tableau annuel 2030 & export CSV", expanded=False):
                render_dataframe(styled_table(proj_2030))
                export_csv_button(
                    proj_2030,
                    f"projection_annuelle_2030_{target_id}.csv",
                    "Exporter la projection 2030 (CSV)",
                    key="fc_export_2030",
                )
        else:
            callout_box("Projection 2030 non générée", prepared.projection_2030_reason, warning=True)

    # =========================================================================
    # ONGLET 2 : BENCHMARK MULTI-HORIZONS & BACKTESTING
    # =========================================================================
    with tab_bench:
        section_header(
            f"A. Modèles fixes vs B. Procédure automatique — Horizon exact {horizon} {unit_h}",
            (
                f"Origines glissantes disjointes ({n_win_h} fenêtre(s), {n_pts_h} pts évalués, chevauchement "
                f"{(horizon_eval or {}).get('overlap_pct', 0.0):.1f} %, {len((horizon_eval or {}).get('seasons_covered', []))} saison(s) de départ). "
                "Chaque modèle est entraîné, réglé et évalué indépendamment sans fuite future."
            ),
        )

        if horizon_eval and not horizon_eval["per_model_summary_df"].empty:
            pm_df = horizon_eval["per_model_summary_df"]
            fig_mp_models = plot_multi_period_model_comparison(
                pm_df,
                viewed_model_key=sel_m,
                best_model_key=best_key,
                horizon=int(horizon),
                frequency=freq,
            )
            render_plotly(fig_mp_models, key=f"fc_plot_mp_models_{target_id}_{sel_m}_{freq}_{rel_mode}_{horizon}")

            # Résumé explicite des 3 rôles (A: Modèle fixe consulté, B: Procédure auto, C: Holdout)
            callout_box(
                f"Distinction Modèle fixe vs Procédure automatique (H = {horizon} {unit_h})",
                (
                    f"• Modèle fixe consulté ({art['model_label']}) : Ratio vs Naïf = {format_number(ratio_h_fixed, 3)} "
                    f"(victoires {fixed_h_stats.get('n_beats_naive', 0)}/{n_win_h}, IC 95 % = {format_number(picp95_h, 1)} %, statut : {qual_sel['operational_status']}). "
                    f"• Procédure de sélection automatique : Ratio vs Naïf = {format_number(ratio_h_auto, 3)} "
                    f"(victoires {auto_h_stats.get('n_beats_naive', 0)}/{n_win_h}, statut : {qual_auto['operational_status']})."
                ),
                warning=bool(ratio_h_fixed is None or ratio_h_fixed >= 1.0),
            )

            pm_disp = pm_df.drop(columns=["model_key"], errors="ignore")
            render_dataframe(styled_table(pm_disp))
            export_csv_button(
                pm_disp,
                f"benchmark_modeles_horizon_{target_id}_{horizon}{'m' if freq == 'MS' else 'y'}.csv",
                f"Exporter le benchmark par modèle (H={horizon} {unit_h}, CSV)",
                key="fc_export_pm_h",
            )

            with st.expander(
                f"Détail des {len(horizon_eval['windows_by_model_df'])} évaluations (origine × modèle) & export CSV",
                expanded=False,
            ):
                w_disp = horizon_eval["windows_by_model_df"].drop(columns=["model_key"], errors="ignore")
                render_dataframe(styled_table(w_disp), height=360)
                export_csv_button(
                    w_disp,
                    f"backtest_multi_origines_{target_id}_{horizon}{'m' if freq == 'MS' else 'y'}.csv",
                    "Exporter le détail des fenêtres (CSV)",
                    key="fc_export_win_h",
                )
        else:
            callout_box(
                f"Horizon {horizon} {unit_h} non évaluable sur plusieurs origines",
                (horizon_eval or {}).get("insufficiency_reason", "Historique insuffisant pour cet horizon."),
                warning=True,
            )

        # Comparaison graphique par horizon (3, 6, 12, 24, 60 mois ou 1, 2, 3, 5 ans)
        section_header(
            "Comparaison des performances par horizon (évaluation indépendante de chaque H)",
            "Vérifie que les erreurs évoluent selon l'horizon réellement évalué, sans jamais réutiliser l'évaluation 12 mois.",
        )
        mh_eval = _cached_multi_horizon_eval(
            df_full,
            content_fp=content_fp,
            indicator_key=target_spec["indicator_key"],
            segment=target_spec["segment"],
            zone=target_spec["zone"],
            frequency=freq,
            reliability_mode=rel_mode,
            selected_models=allowed_models,
            allow_non_negative=bool(target_spec["allow_non_negative"]),
        )
        mh_df = mh_eval["horizon_summary_df"]
        if not mh_df.empty:
            fig_by_h = plot_performance_by_horizon(
                mh_df,
                viewed_model_key=sel_m,
                viewed_model_label=art["model_label"],
                frequency=freq,
            )
            render_plotly(fig_by_h, key=f"fc_plot_by_h_{target_id}_{sel_m}_{freq}_{rel_mode}")

            # Tableau filtré sur le modèle consulté + la procédure auto pour tous les horizons
            mh_focus = mh_df[mh_df["model_key"].isin([sel_m, "auto_selection", "none"])].drop(
                columns=["model_key"], errors="ignore"
            )
            render_dataframe(styled_table(mh_focus))
            export_csv_button(
                mh_df.drop(columns=["model_key"], errors="ignore"),
                f"benchmark_multi_horizons_{target_id}_{freq}.csv",
                "Exporter le benchmark complet multi-horizons (CSV)",
                key="fc_export_mh_all",
            )

        # Protocole historique de référence IPC (4 fenêtres disjointes août 2023–2026, reproductibilité Phase 10)
        if freq == "MS" and target_id in ("ipc_transport_casa", "ipc_fuel_casa") and int(horizon) <= 12:
            with st.expander(
                f"Protocole historique de référence IPC (4 fenêtres août 2023–2026 à H = {horizon} mois)",
                expanded=False,
            ):
                mp_ref = _cached_ipc_reference_eval(
                    df_full,
                    content_fp=content_fp,
                    indicator_key=target_spec["indicator_key"],
                    segment=target_spec["segment"],
                    zone=target_spec["zone"],
                    frequency=freq,
                    reliability_mode=rel_mode,
                    horizon=int(horizon),
                    cutoffs=IPC_MULTI_PERIOD_CUTOFFS,
                    selected_models=allowed_models,
                    allow_non_negative=bool(target_spec["allow_non_negative"]),
                )
                if not mp_ref["windows_df"].empty:
                    st.caption(
                        f"Reproductibilité d'audit sur les 4 coupures historiques (août 2023, 2024, 2025, 2026) — "
                        f"Tranche exacte des {mp_ref['horizon_evaluated']} premiers mois : "
                        f"Procédure auto = **{format_number(mp_ref['aggregate_ratio_naive'], 3)}** vs Naïf "
                        f"({mp_ref['n_beats_naive']}/{mp_ref['n_windows']} victoires)."
                    )
                    render_dataframe(styled_table(mp_ref["windows_df"].drop(columns=["model_key"], errors="ignore")))
                    st.markdown("**Décomposition par modèle fixe sur les 4 fenêtres de référence :**")
                    render_dataframe(styled_table(mp_ref["per_model_summary_df"].drop(columns=["model_key"], errors="ignore")))
                    export_csv_button(
                        mp_ref["per_model_summary_df"].drop(columns=["model_key"], errors="ignore"),
                        f"reference_4fenetres_ipc_{target_id}_{horizon}m.csv",
                        "Exporter le protocole 4 fenêtres IPC (CSV)",
                        key="fc_export_mp_ref",
                    )

        # Holdout dernière fenêtre & trajectoires de backtesting interne du modèle consulté
        section_header(
            f"Holdout dernière fenêtre & résidus — {art['model_label']}",
            (
                f"Train : {split_meta['train_start']} → {split_meta['train_end']} (n={split_meta['n_train']}) · "
                f"Validation : {split_meta['val_start']} → {split_meta['val_end']} (n={split_meta['n_val']}) · "
                f"Test intact : {split_meta['test_start']} → {split_meta['test_end']} (n={split_meta['n_test']})."
            ),
        )
        fig_cmp_holdout = plot_model_comparison_ratio_naive(comp_df, best_model_key=best_key)
        render_plotly(fig_cmp_holdout, key=f"fc_plot_ratio_{target_id}_{freq}_{rel_mode}")

        bt_data = art["backtest"]
        c_bt1, c_bt2 = st.columns([1.3, 1.0], gap="medium")
        with c_bt1:
            fig_bt = plot_backtest_trajectories(
                hist_df=hist_df,
                bt_preds_df=bt_data["predictions_df"],
                model_label=art["model_label"],
                unit=prepared.unit,
            )
            render_plotly(fig_bt, key=f"fc_plot_bt_{target_id}_{sel_m}_{freq}_{rel_mode}")
        with c_bt2:
            fig_res = plot_test_residuals(art["test_df"], art["model_label"], prepared.unit)
            render_plotly(fig_res, key=f"fc_plot_res_{target_id}_{sel_m}_{freq}_{rel_mode}")

        with st.expander("Tableau complet Holdout dernière fenêtre & export CSV", expanded=False):
            disp_comp = comp_df.drop(columns=["model_key"], errors="ignore")
            render_dataframe(styled_table(disp_comp))
            export_csv_button(
                disp_comp,
                f"comparaison_holdout_{target_id}_{freq}.csv",
                "Exporter le benchmark holdout (CSV)",
                key="fc_export_comp",
            )

    # =========================================================================
    # ONGLET 3 : INTERVALLES, FIABILITÉ & LIMITES (SYNCHRONISÉ SUR `sel_m` !)
    # =========================================================================
    with tab_rel:
        last_val = float(hist_df["value"].iloc[-1])
        end_val = float(fut_sel["forecast"].iloc[-1])
        lo95_end = float(fut_sel["lower_95"].iloc[-1])
        hi95_end = float(fut_sel["upper_95"].iloc[-1])
        chg = ((end_val - last_val) / abs(last_val) * 100.0) if abs(last_val) > 1e-9 else 0.0

        section_header(
            f"Validation des intervalles de prévision — {art['model_label']} (H = {horizon} {unit_h})",
            "Distinction explicite entre niveau nominal, couverture observée, taille de calibration pré-test, méthode et limites.",
        )

        if horizon_eval and not horizon_eval["interval_validation_df"].empty:
            iv_df = horizon_eval["interval_validation_df"].drop(columns=["model_key"], errors="ignore")
            render_dataframe(styled_table(iv_df))
            export_csv_button(
                iv_df,
                f"validation_intervalles_{target_id}_{horizon}{'m' if freq == 'MS' else 'y'}.csv",
                "Exporter la validation des intervalles (CSV)",
                key="fc_export_iv",
            )
        else:
            st.info(
                f"Calibration holdout ({art['model_label']}) : {iv_meta_sel.get('method_95', '—')} · "
                f"n_cal = {iv_meta_sel.get('calibration_sample_size', 0)} · n_eval = {iv_meta_sel.get('evaluation_sample_size', 0)} · "
                f"PICP 80/95 = {format_number(t_met.get('picp_80'), 1)} % / {format_number(t_met.get('picp_95'), 1)} %."
            )

        if iv_meta_sel.get("validity_limits"):
            callout_box(
                f"Limites de validité des intervalles ({art['model_label']})",
                iv_meta_sel["validity_limits"],
                warning=not bool(iv_meta_sel.get("is_empirically_calibrated_95", False)) or rec_pct_series >= 50.0,
            )

        section_header(
            f"Interprétation décisionnelle & limites — {art['model_label']}",
            "Actualisée dynamiquement selon le modèle consulté, l'horizon et les résultats multi-origines.",
        )
        direction = "haussière" if chg > 2.0 else ("baissière" if chg < -2.0 else "quasi stable")
        insight_card(
            category="Trajectoire projetée (modèle consulté)",
            title=f"Tendance {direction} ({chg:+.1f} % à horizon {horizon} {unit_h})",
            body=(
                f"Le modèle fixe « {art['model_label']} » projette une évolution de {_fmt_kpi_val(last_val, prepared.unit)} "
                f"à {_fmt_kpi_val(end_val, prepared.unit)} {prepared.unit}, dans une fourchette à 95 % "
                f"[{_fmt_kpi_val(lo95_end, prepared.unit)} ; {_fmt_kpi_val(hi95_end, prepared.unit)}]."
            ),
            meta=f"Série : {target_spec['label_fr']} · Statut : {qual_sel['operational_status']}",
            tone="teal",
        )

        if ratio_h_fixed is not None and ratio_h_fixed < 1.0:
            perf_body = (
                f"Sur {n_win_h} fenêtre(s) rolling-origin à horizon {horizon} {unit_h} ({n_pts_h} pts), "
                f"le modèle fixe « {art['model_label']} » bat la persistance naïve (Ratio MAE = {ratio_h_fixed:.3f}, "
                f"victoires {fixed_h_stats.get('n_beats_naive', 0)}/{n_win_h}, sMAPE = {format_number(smape_disp, 1)} %)."
            )
            perf_tone = "teal"
        else:
            ratio_txt = f"Ratio MAE = {ratio_h_fixed:.3f} (≥ 1,00)" if ratio_h_fixed is not None else "horizon non évaluable"
            perf_body = (
                f"Sur l'horizon {horizon} {unit_h} ({n_win_h} fenêtre(s), {n_pts_h} pts), "
                f"le modèle fixe « {art['model_label']} » ne surpasse pas la persistance naïve ({ratio_txt}) : "
                "si le modèle naïf reste le meilleur, cette conclusion est assumée explicitement."
            )
            perf_tone = "amber"

        insight_card(
            category="Validité hors échantillon (modèle consulté)",
            title=f"Performance face aux références naïves (H = {horizon} {unit_h})",
            body=perf_body,
            meta=f"Sélection auto en validation : {pipe['selection_rationale_fr']}",
            tone=perf_tone,
        )

        insight_card(
            category="Gouvernance & limites scientifiques",
            title="Données reconstruites, millésimes & chocs exogènes",
            body=(
                f"Part officielle directe : {official_pct:.1f} % (reconstruite/mixte : {rec_pct_series:.1f} %). "
                f"Régime : {vintage_audit.get('evaluation_regime', '—')}. "
                "Absence de millésimes as-of historiques pour les séries désagrégées : les résultats sur séries reconstruites "
                "constituent des scénarios rétrospectifs conditionnels et ne prédisent pas les ruptures exogènes futures."
            ),
            meta=iv_meta_sel.get("calibration_basis", "Bandes calibrées pré-test"),
            tone="error" if official_pct < 30.0 else "navy",
        )

        section_header(
            f"Sensibilité aux 3 modes de fiabilité ({art['model_label']})",
            "Compare la prévision du modèle consulté sur une origine calendaire commune en incluant ou excluant les données reconstruites.",
        )
        if st.checkbox("Lancer l'analyse de sensibilité aux 3 modes de fiabilité", value=False, key="fc_load_sensitivity"):
            hp_items = tuple(sorted((k, str(v) if isinstance(v, (list, dict)) else v) for k, v in art["hyperparams"].items()))
            sens_df, sens_summary = _cached_sensitivity(
                df_full,
                content_fp=content_fp,
                indicator_key=target_spec["indicator_key"],
                segment=target_spec["segment"],
                zone=target_spec["zone"],
                model_key=sel_m,
                horizon=int(horizon),
                frequency=freq,
                hyperparams_items=hp_items,
            )
            callout_box("Diagnostic de sensibilité", sens_summary, warning=True)
            render_dataframe(styled_table(sens_df))
            export_csv_button(sens_df, f"sensibilite_prevision_{target_id}_{sel_m}.csv", "Exporter la sensibilité (CSV)", key="fc_export_sens")

        with st.expander("Audit d'éligibilité des 7 séries du catalogue", expanded=False):
            if st.checkbox("Afficher le tableau d'éligibilité", value=False, key="fc_load_catalog_audit"):
                audit_tbl = _cached_audit_catalog(df_full, content_fp=content_fp, reliability_mode=rel_mode)
                render_dataframe(styled_table(audit_tbl))

        th = QUALIFICATION_THRESHOLDS
        methodological_note(
            "Protocole technique sans fuite temporelle & seuils de qualification",
            (
                f"- **Validation indépendante par horizon** : mensuel `{MONTHLY_HORIZONS}` mois, annuel `{ANNUAL_HORIZONS}` ans ; aucun transfert depuis 12 mois.\n"
                f"- **Distinction Modèle fixe vs Sélection automatique** : chaque modèle fixe est évalué sur toutes ses origines éligibles, séparément de la procédure automatique.\n"
                f"- **Zéro fuite temporelle** : coupes strictes `<= origine`, tuning sur validation interne antérieure, exogènes projetés causalement, calibration conforme strictement pré-test.\n"
                f"- **Ratios agrégés exacts** : calculés sur les erreurs absolues non arrondies sur dates strictement identiques (dénominateur nul → `None`).\n"
                f"- **Seuils de qualification documentés** : `n_test ≥ {th['min_test_obs_ms']}` (MS) / `{th['min_test_obs_ys']}` (YS) · "
                f"fenêtres ≥ `{th['min_windows_ms_short']}` (H ≤ 12) / `{th['min_windows_ms_long']}` (H ≥ 24) · "
                f"reconstruit `< {th['max_reconstructed_pct']:.0f} %` · retard `≤ {th['max_reporting_lag_months']} mois` · "
                f"ratio Naïf `< {th['reserve_max_ratio_naive']:.2f}` (`< {th['robust_max_ratio_naive']:.2f}` robuste) · "
                f"IC 95 % `≥ {th['min_picp95_admissible']:.0f} %` (`≥ {th['min_picp95_robust']:.0f} %` robuste) · "
                f"dispersion inter-fenêtres `≤ {th['max_ratio_std_robust']:.2f}`."
            ),
        )

    source_caption(
        ", ".join(prepared.reliability.get("sources", [])[:3]) or "mobilite_casa_settat_final.csv",
        "Projections statistiques conditionnelles — ne constituent pas une garantie de réalisation future.",
    )
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)


def _should_auto_render() -> bool:
    try:
        from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx
    except Exception:
        try:
            from streamlit.runtime.scriptrunner import get_script_run_ctx
        except Exception:
            return True
    return get_script_run_ctx() is not None


if _should_auto_render():
    render_page()
