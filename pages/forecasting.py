"""07 — Prévisions et scénarios (modèles statistiques validés chronologiquement)."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.forecasting.backtesting import run_full_forecasting_pipeline
from src.forecasting.data_preparation import (
    FORECAST_TARGET_CATALOG,
    MODEL_TIERS,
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
# Les séries obsolètes (Accidents 2013, Bus 2022, Immatriculations 2023), trop courtes (Busway 22 m)
# ou purement interpolées (Population 98,5 %) restent consultables en historique dans les pages 03–05.
UI_FORECAST_SERIES_ORDER: tuple[str, ...] = (
    "ipc_transport_casa",
    "ipc_fuel_casa",
    "tramway_passengers",
    "highway_a3_traffic",
    "permanent_posts_traffic",
    "tnr_passengers",
    "tramway_saturation",
)

# Modèles statistiques éprouvés (suppression de RF, GBDT NumPy et SARIMAX sans gain démontré)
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


def _get_ui_catalog() -> list[dict[str, Any]]:
    by_id = {item["id"]: dict(item) for item in FORECAST_TARGET_CATALOG}
    curated: list[dict[str, Any]] = []
    for sid in UI_FORECAST_SERIES_ORDER:
        if sid in by_id:
            spec = by_id[sid]
            if sid == "ipc_transport_casa":
                spec["label_fr"] = "IPC Transport — Casablanca (100 % Officiel · Qualifié)"
            elif sid == "tnr_passengers":
                spec["label_fr"] = "Demande Train TNR Casa–Settat (série modélisée)"
            curated.append(spec)
    return curated


@st.cache_data(show_spinner=False, max_entries=6)
def _cached_audit_catalog(df: pd.DataFrame, reliability_mode: str) -> pd.DataFrame:
    full_audit = audit_forecastable_series(df, reliability_mode=reliability_mode)
    if full_audit.empty or "id" not in full_audit.columns:
        return full_audit
    return full_audit[full_audit["id"].isin(UI_FORECAST_SERIES_ORDER)].reset_index(drop=True)


@st.cache_data(show_spinner=False, max_entries=12)
def _cached_pipeline(
    df: pd.DataFrame,
    indicator_key: str,
    segment: str | None,
    zone: str | None,
    frequency: str,
    reliability_mode: str,
    horizon: int,
    allow_non_negative: bool,
) -> dict[str, Any]:
    prepared = prepare_forecast_series(
        df,
        indicator_key=indicator_key,
        segment=segment,
        zone=zone,
        frequency=frequency,
        reliability_mode=reliability_mode,
    )
    if not prepared.is_eligible:
        return {"success": False, "prepared": prepared, "message": prepared.ineligibility_reason}

    allowed = UI_MODELS_MONTHLY if frequency == "MS" else UI_MODELS_ANNUAL
    selected_m = [m for m in allowed if m in prepared.eligible_models]
    if not selected_m:
        selected_m = [m for m in prepared.eligible_models if m in (set(UI_MODELS_MONTHLY) | set(UI_MODELS_ANNUAL))]
    return run_full_forecasting_pipeline(
        prepared,
        horizon=horizon,
        selected_models=selected_m,
        allow_non_negative=allow_non_negative,
    )


@st.cache_data(show_spinner=False, max_entries=12)
def _cached_sensitivity(
    df: pd.DataFrame,
    indicator_key: str,
    segment: str | None,
    zone: str | None,
    model_key: str,
    horizon: int,
    frequency: str,
    hyperparams_items: tuple[tuple[str, Any], ...],
) -> tuple[pd.DataFrame, str]:
    hp = dict(hyperparams_items)
    return compute_forecast_reliability_sensitivity(
        df,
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
            "Projections chronologiques sans fuite temporelle sur 5 familles statistiques éprouvées "
            "(Naïf, Naïf saisonnier, Moyenne mobile, Lissage exponentiel, Holt-Winters, SARIMA/ARIMA), "
            "évaluées par backtesting à origine glissante et jeu de test final intact."
        ),
        show_active_filters=False,
        require_non_empty=False,
    )
    if ctx is None:
        return
    df_full, _ = ctx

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
            horizon_opts = [3, 6, 12, 24, 60] if freq == "MS" else [1, 2, 3, 5]
            horizon = st.selectbox(
                "Horizon",
                options=horizon_opts,
                format_func=lambda h: f"{h} mois" if freq == "MS" else f"{h} an(s)",
                index=2,
                key="fc_horizon_val",
            )
        with c5:
            st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
            st.form_submit_button("Actualiser", type="primary", use_container_width=True)

    target_spec = catalog_by_id[target_id]

    with st.spinner("Calcul des prévisions et du backtesting chronologique..."):
        pipe = _cached_pipeline(
            df_full,
            indicator_key=target_spec["indicator_key"],
            segment=target_spec["segment"],
            zone=target_spec["zone"],
            frequency=freq,
            reliability_mode=rel_mode,
            horizon=int(horizon),
            allow_non_negative=bool(target_spec["allow_non_negative"]),
        )

    prepared = pipe["prepared"]

    # ── 3 onglets synthétiques ───────────────────────────────────────────────
    tab_main, tab_bench, tab_rel = st.tabs(
        [
            "Prévision & Projection 2030",
            "Benchmark & Backtesting",
            "Fiabilité, Sensibilité & Limites",
        ]
    )

    if not pipe.get("success"):
        with tab_main:
            empty_state(
                f"Série non éligible ({target_spec['label_fr']})",
                sanitize_ui_text(pipe.get("message", "Historique insuffisant pour ce mode de fiabilité.")),
            )
            st.caption("Conseil : sélectionnez le mode « Toutes les observations » ou une série 100 % officielle (IPC Transport / Carburants).")
        for t in (tab_bench, tab_rel):
            with t:
                empty_state(
                    "Prévision non exécutée sur cette sélection",
                    "Élargissez le mode de fiabilité ou choisissez une autre série cible.",
                )
        page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)
        return

    comp_df: pd.DataFrame = pipe["comparison_df"]
    best_key: str = pipe["best_model_key"]
    split_meta: dict[str, Any] = pipe["split_meta"]
    hist_df: pd.DataFrame = prepared.series_df
    model_options = list(pipe["models"].keys())
    default_idx = model_options.index(best_key) if best_key in model_options else 0
    qual = pipe.get("qualification", {})
    vintage_audit = pipe.get("vintage_audit", {})
    official_pct = float(prepared.reliability.get("official_pct", 0.0))
    rec_pct_series = float(vintage_audit.get("reconstructed_pct", 0.0))

    # =========================================================================
    # ONGLET 1 : PRÉVISION & PROJECTION 2030
    # =========================================================================
    with tab_main:
        # Un SEUL bandeau synthétique de statut (au lieu de 7 bandeaux empilés)
        if qual.get("is_operationally_qualified", False):
            callout_box(
                "Série officielle qualifiée hors échantillon",
                (
                    f"Part officielle directe : {official_pct:.1f} % · Modèle retenu en validation chronologique : "
                    f"{pipe['models'][best_key]['model_label']} · Le jeu de test final est resté strictement intact jusqu'à l'évaluation."
                ),
                warning=False,
            )
        else:
            unmet = " · ".join(qual.get("unmet_criteria", []))
            status_lbl = qual.get("operational_status", "Scénario exploratoire (non qualifié)")
            callout_box(
                f"{status_lbl} — {official_pct:.1f} % officiel ({rec_pct_series:.1f} % reconstruit)",
                (
                    f"{unmet + '. ' if unmet else ''}"
                    "Les projections ci-dessous constituent des scénarios conditionnels et non des garanties opérationnelles."
                ),
                warning=True,
            )

        sel_m = st.selectbox(
            "Modèle affiché",
            options=model_options,
            index=default_idx,
            format_func=lambda k: f"{MODEL_LABELS_FR.get(k, k)}" + (" ★ (Retenu en Validation)" if k == best_key else ""),
            key=f"fc_interactive_model_{target_id}_{freq}_{rel_mode}",
        )
        art = pipe["models"][sel_m]
        t_met = art["test_metrics"]
        fut_sel = art["future_df"].copy()

        last_hist_val = float(hist_df["value"].iloc[-1])
        last_hist_dt = pd.Timestamp(hist_df["date"].iloc[-1]).strftime("%Y-%m")
        end_fc_val = float(fut_sel["forecast"].iloc[-1])
        end_fc_dt = pd.Timestamp(fut_sel["date"].iloc[-1]).strftime("%Y-%m")
        delta_pct = ((end_fc_val - last_hist_val) / abs(last_hist_val) * 100.0) if abs(last_hist_val) > 1e-9 else None

        sel_row_cmp = comp_df[comp_df["model_key"] == sel_m]
        ratio_naive_te = (
            float(sel_row_cmp["Ratio MAE vs Naïf (Test)"].iloc[0])
            if (not sel_row_cmp.empty and "Ratio MAE vs Naïf (Test)" in sel_row_cmp.columns and pd.notna(sel_row_cmp["Ratio MAE vs Naïf (Test)"].iloc[0]))
            else None
        )
        ratio_unit = (
            "< 1 = bat Naïf (Test)"
            if (ratio_naive_te is not None and ratio_naive_te < 1.0)
            else ("≥ 1 = ne bat pas Naïf" if ratio_naive_te is not None else "N/A")
        )
        n_te_val = int(split_meta["n_test"])

        kpi_row(
            [
                {
                    "label": "Modèle affiché",
                    "value": art["model_label"],
                    "period": f"{len(model_options)} modèles évalués · orig. {prepared.observed_through}",
                    "reliability": f"n = {prepared.n_observed} obs. ({prepared.first_forecast_period}→)",
                    "tone": "teal",
                },
                {
                    "label": "Ratio MAE vs Naïf (Test)",
                    "value": format_number(ratio_naive_te, 3) if ratio_naive_te is not None else "—",
                    "unit": ratio_unit,
                    "period": f"MASE Test : {format_number(t_met['mase'], 3)} (n = {n_te_val})",
                    "tone": "success" if (ratio_naive_te is not None and ratio_naive_te < 1.0) else "amber",
                },
                {
                    "label": "Test sMAPE",
                    "value": format_number(t_met["smape"], 1),
                    "unit": "%",
                    "period": f"MAE : {_fmt_kpi_val(t_met['mae'], prepared.unit)} ({split_meta['test_start']}→{split_meta['test_end']})",
                    "tone": "default",
                },
                {
                    "label": f"Couv. IC 95 % (n={n_te_val})",
                    "value": format_number(t_met["picp_95"], 1),
                    "unit": "%",
                    "period": f"IC 80 % : {format_number(t_met['picp_80'], 1)} % (bandes heuristiques)",
                    "tone": "teal" if (t_met["picp_95"] is not None and t_met["picp_95"] >= 80.0) else "amber",
                },
                {
                    "label": f"Fin d'horizon ({end_fc_dt})",
                    "value": _fmt_kpi_val(end_fc_val, prepared.unit),
                    "unit": prepared.unit,
                    "delta": f"{delta_pct:+.1f} % vs {last_hist_dt}" if delta_pct is not None else None,
                    "delta_tone": "pos" if (delta_pct or 0) > 0 else ("neg" if (delta_pct or 0) < 0 else "neu"),
                    "period": f"Part officielle : {official_pct:.1f} %",
                    "tone": "default",
                },
            ]
        )

        # Graphique principal pleine hauteur, lisible dès l'ouverture
        fig_main = plot_forecast_trajectory(
            hist_df=hist_df,
            test_df=art["test_df"],
            future_df=fut_sel,
            split_meta=split_meta,
            title=f"Prévision ({horizon} {'mois' if freq == 'MS' else 'an(s)'}) — {target_spec['label_fr']}",
            unit=prepared.unit,
            model_label=art["model_label"],
            subtitle=f"Dernière obs. : {last_hist_dt} · Officiel : {official_pct:.1f} % · Bandes heuristiques IC 80 % / 95 %",
            val_df=art.get("val_df"),
        )
        render_plotly(fig_main, key=f"fc_plot_main_{target_id}_{sel_m}_{freq}_{rel_mode}_{horizon}")

        if prepared.warnings or (freq == "MS" and horizon > prepared.n_observed * 0.5):
            with st.expander("Notes de préparation et d'horizon", expanded=False):
                if freq == "MS" and horizon > prepared.n_observed * 0.5:
                    st.warning(
                        f"L'horizon demandé ({horizon} mois) dépasse 50 % de l'historique ({prepared.n_observed} mois) : "
                        "les bandes d'incertitude s'élargissent fortement."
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

        # Projection annuelle 2030 (si justifiée)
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
                title=f"Trajectoire annuelle jusqu'en 2030 ({pipe['best_model_label']}) — {prepared.indicator_label}",
                unit=ann_unit_lbl,
            )
            render_plotly(fig_2030, key=f"fc_plot_2030_{target_id}_{freq}_{rel_mode}")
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
    # ONGLET 2 : BENCHMARK & BACKTESTING
    # =========================================================================
    with tab_bench:
        section_header(
            "Comparaison des modèles statistiques (Validation & Test final intact)",
            (
                f"Train : {split_meta['train_start']} → {split_meta['train_end']} (n={split_meta['n_train']}) · "
                f"Validation : {split_meta['val_start']} → {split_meta['val_end']} (n={split_meta['n_val']}) · "
                f"Test intact : {split_meta['test_start']} → {split_meta['test_end']} (n={split_meta['n_test']})."
            ),
        )
        fig_cmp = plot_model_comparison_ratio_naive(comp_df, best_model_key=best_key)
        render_plotly(fig_cmp, key=f"fc_plot_ratio_{target_id}_{freq}_{rel_mode}")

        # Tableau synthétique à 7 colonnes clés (zéro scroll horizontal)
        key_cols = [
            c
            for c in (
                "Modèle",
                "Famille",
                "Ratio MAE vs Naïf (Test)",
                "Test sMAPE (%)",
                "Test MAE",
                "Val MASE",
                "Couv. IC 95 %",
            )
            if c in comp_df.columns
        ]
        disp_comp = comp_df[key_cols].copy()
        render_dataframe(styled_table(disp_comp))
        export_csv_button(
            comp_df.drop(columns=["model_key"], errors="ignore"),
            f"comparaison_modeles_{target_id}.csv",
            "Exporter le benchmark complet (CSV)",
            key="fc_export_comp",
        )

        # Backtesting rolling-origin & résidus Test
        section_header("Backtesting à origine glissante & erreurs sur le jeu Test")
        bt_model = st.selectbox(
            "Modèle inspecté en backtesting",
            options=model_options,
            index=default_idx,
            format_func=lambda k: MODEL_LABELS_FR.get(k, k),
            key=f"fc_bt_model_{target_id}_{freq}_{rel_mode}",
        )
        bt_art = pipe["models"][bt_model]
        bt_data = bt_art["backtest"]

        c_bt1, c_bt2 = st.columns([1.3, 1.0], gap="medium")
        with c_bt1:
            fig_bt = plot_backtest_trajectories(
                hist_df=hist_df,
                bt_preds_df=bt_data["predictions_df"],
                model_label=bt_art["model_label"],
                unit=prepared.unit,
            )
            render_plotly(fig_bt, key=f"fc_plot_bt_{target_id}_{bt_model}_{freq}_{rel_mode}")
        with c_bt2:
            fig_res = plot_test_residuals(bt_art["test_df"], bt_art["model_label"], prepared.unit)
            render_plotly(fig_res, key=f"fc_plot_res_{target_id}_{bt_model}_{freq}_{rel_mode}")

        if not bt_data["folds_df"].empty:
            with st.expander("Détail des fenêtres de backtesting (folds) & export CSV", expanded=False):
                render_dataframe(styled_table(bt_data["folds_df"]))
                export_csv_button(
                    bt_data["folds_df"],
                    f"backtesting_folds_{target_id}_{bt_model}.csv",
                    "Exporter les folds (CSV)",
                    key="fc_export_bt",
                )
        else:
            st.info("Historique insuffisant pour découper plusieurs fenêtres de backtesting.")

    # =========================================================================
    # ONGLET 3 : FIABILITÉ, SENSIBILITÉ & LIMITES
    # =========================================================================
    with tab_rel:
        best_art = pipe["models"][best_key]
        t_met_b = best_art["test_metrics"]
        fut_b = best_art["future_df"]
        last_val = float(hist_df["value"].iloc[-1])
        end_val = float(fut_b["forecast"].iloc[-1])
        lo95_end = float(fut_b["lower_95"].iloc[-1])
        hi95_end = float(fut_b["upper_95"].iloc[-1])
        chg = ((end_val - last_val) / abs(last_val) * 100.0) if abs(last_val) > 1e-9 else 0.0

        section_header(
            "Interprétation décisionnelle & limites de fiabilité",
            "Lecture fondée exclusivement sur les performances hors échantillon mesurées.",
        )

        direction = "haussière" if chg > 2.0 else ("baissière" if chg < -2.0 else "quasi stable")
        insight_card(
            category="Trajectoire projetée",
            title=f"Tendance {direction} ({chg:+.1f} % à horizon {horizon} {'mois' if freq == 'MS' else 'an(s)'})",
            body=(
                f"Le modèle « {best_art['model_label']} » projette une évolution de {_fmt_kpi_val(last_val, prepared.unit)} "
                f"à {_fmt_kpi_val(end_val, prepared.unit)} {prepared.unit}, dans une fourchette indicative à 95 % "
                f"[{_fmt_kpi_val(lo95_end, prepared.unit)} ; {_fmt_kpi_val(hi95_end, prepared.unit)}]."
            ),
            meta=f"Série : {target_spec['label_fr']} · Historique : {prepared.reliability.get('period_str', '—')}",
            tone="teal",
        )

        best_row_cmp = comp_df[comp_df["model_key"] == best_key]
        mae_ratio_b = (
            float(best_row_cmp["Ratio MAE vs Naïf (Test)"].iloc[0])
            if (not best_row_cmp.empty and "Ratio MAE vs Naïf (Test)" in best_row_cmp.columns and pd.notna(best_row_cmp["Ratio MAE vs Naïf (Test)"].iloc[0]))
            else None
        )
        if mae_ratio_b is not None and mae_ratio_b < 1.0:
            perf_body = (
                f"Sur le jeu Test intact ({split_meta['test_start']} → {split_meta['test_end']}, n = {split_meta['n_test']}), "
                f"le modèle bat la persistance naïve (Ratio MAE = {mae_ratio_b:.3f}, sMAPE = {format_number(t_met_b['smape'], 1)} %)."
            )
            perf_tone = "teal"
        else:
            ratio_txt = f"Ratio MAE = {mae_ratio_b:.3f} (≥ 1,00)" if mae_ratio_b is not None else "comparaison indisponible"
            perf_body = (
                f"Sur le jeu Test intact ({split_meta['test_start']} → {split_meta['test_end']}, n = {split_meta['n_test']}), "
                f"le modèle n'améliore pas la persistance naïve ({ratio_txt} ; sMAPE = {format_number(t_met_b['smape'], 1)} %) : "
                "interpréter la projection avec prudence."
            )
            perf_tone = "amber"
        insight_card(
            category="Validité hors échantillon",
            title="Performance face au modèle Naïf",
            body=perf_body,
            meta=pipe["selection_rationale_fr"],
            tone=perf_tone,
        )

        insight_card(
            category="Gouvernance & limites",
            title="Qualité des données sources & chocs exogènes",
            body=(
                f"Part officielle directe : {official_pct:.1f} % (part reconstruite/mixte : {rec_pct_series:.1f} %). "
                f"Régime d'évaluation : {vintage_audit.get('evaluation_regime', '—')}. "
                "Les modèles statistiques ne prédisent pas les futures ouvertures de lignes, réformes tarifaires ou chocs macroéconomiques."
            ),
            meta="Bandes 80 % / 95 % heuristiques calibrées sur résidus hors échantillon (sans propager l'erreur latente de reconstruction).",
            tone="error" if official_pct < 30.0 else "navy",
        )

        section_header(
            "Sensibilité aux 3 modes de fiabilité des données",
            "Compare la prévision du modèle retenu sur origine commune en incluant ou excluant les données reconstruites.",
        )
        if st.checkbox("Lancer l'analyse de sensibilité aux 3 modes de fiabilité", value=False, key="fc_load_sensitivity"):
            hp_items = tuple(sorted((k, str(v) if isinstance(v, (list, dict)) else v) for k, v in best_art["hyperparams"].items()))
            sens_df, sens_summary = _cached_sensitivity(
                df_full,
                indicator_key=target_spec["indicator_key"],
                segment=target_spec["segment"],
                zone=target_spec["zone"],
                model_key=best_key,
                horizon=int(horizon),
                frequency=freq,
                hyperparams_items=hp_items,
            )
            callout_box("Diagnostic de sensibilité", sens_summary, warning=True)
            render_dataframe(styled_table(sens_df))
            export_csv_button(sens_df, f"sensibilite_prevision_{target_id}.csv", "Exporter la sensibilité (CSV)", key="fc_export_sens")

        with st.expander("Audit d'éligibilité des 7 séries du catalogue", expanded=False):
            if st.checkbox("Afficher le tableau d'éligibilité", value=False, key="fc_load_catalog_audit"):
                audit_tbl = _cached_audit_catalog(df_full, reliability_mode=rel_mode)
                render_dataframe(styled_table(audit_tbl))

        methodological_note(
            "Protocole technique sans fuite temporelle",
            (
                "- **Séparation chronologique stricte** : Train (estimation) / Validation (choix des hyperparamètres et du modèle) / Test final intact.\n"
                "- **Backtesting à origine glissante** : 4 fenêtres expansives avec calibration imbriquée.\n"
                "- **Parcimonie scientifique** : seuls 5 modèles statistiques éprouvés sont retenus ; les modèles complexes (RF, GBDT, SARIMAX) sans gain hors échantillon démontré face au Naïf ont été écartés.\n"
                "- **Intervalles 80 % / 95 %** : calibrés sur les résidus pré-test figés avec élargissement croissant selon l'horizon."
            ),
        )

    source_caption(
        ", ".join(prepared.reliability.get("sources", [])[:3]) or "mobilite_casa_settat_final.csv",
        "Projections statistiques conditionnelles — ne constituent pas une garantie de réalisation future.",
    )
    page_footer(int(df_full["Annee"].min()), int(df_full["Annee"].max()), df_full=df_full)


render_page()
