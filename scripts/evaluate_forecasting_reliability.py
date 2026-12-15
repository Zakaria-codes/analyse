#!/usr/bin/env python
"""
Phase 11 — Évaluation comparative de la fiabilité prédictive :
  - Comparaison Avant (référence v1.0.0) vs Après (calibration pré-test multi-pas + parcimonie
    adaptée au taux de reconstruction + backtesting aligné fin d'année)
  - Comparaison Jeu Original vs Jeu Candidat vs Observations Officielles seules
  - Validation chronologique imbriquée (décalage d'évaluation de -12 mois pour compenser
    l'observation antérieure du test 2025)
  - Sensibilité par trajectoires multiples reconstruites (dispersion des prévisions)

Génère : `reports/FORECASTING_RELIABILITY_COMPARISON.md`.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.forecasting.backtesting import run_full_forecasting_pipeline
from src.forecasting.data_preparation import prepare_forecast_series
from src.forecasting.models import fit_and_forecast
from src.reconstruction.uncertainty import generate_reconciled_trajectories
from src.reconstruction.validation import run_all_validation_experiments


def _md_table(rows: list[dict], cols: list[str]) -> str:
    if not rows:
        return "_Aucune donnée._\n"
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for r in rows:
        lines.append("| " + " | ".join(str(r.get(c, "—")).replace("|", "\\|") for c in cols) + " |")
    return "\n".join(lines) + "\n"


def _eval_target(df: pd.DataFrame, ind_key: str, seg: str, zone: str, rel_mode: str = "all_observations", cutoff_end: str | None = None) -> dict:
    work = df.copy()
    if cutoff_end is not None:
        work = work[work["Date"] <= cutoff_end].copy()
    prep = prepare_forecast_series(work, indicator_key=ind_key, segment=seg, zone=zone, frequency="MS", reliability_mode=rel_mode)
    if not prep.is_eligible:
        return {"eligible": False, "reason": prep.ineligibility_reason}
    out = run_full_forecasting_pipeline(prep, horizon=12)
    best_k = out["best_model_key"]
    cdf = out["comparison_df"]
    row = cdf[cdf["model_key"] == best_k].iloc[0]
    return {
        "eligible": True,
        "n": prep.n_observed,
        "official_pct": prep.reliability.get("official_pct", 0.0),
        "reconstructed_pct": prep.reliability.get("reconstructed_pct", 0.0),
        "best_model": row["Modèle"],
        "best_key": best_k,
        "val_mase": row["Val MASE"],
        "bt_mase": row["Backtest MASE"],
        "test_mae": row["Test MAE"],
        "test_smape": row["Test sMAPE (%)"],
        "test_mase": row["Test MASE"],
        "picp_80": row["Couv. IC 80 %"],
        "picp_95": row["Couv. IC 95 %"],
        "width_80": row["Larg. IC 80 % (%)"],
        "year_end_aligned": out["vintage_audit"]["year_end_aligned_backtest"],
        "regime": out["vintage_audit"]["evaluation_regime"],
        "rationale": out["selection_rationale_fr"],
        "comparison_df": cdf,
        "future_mean": round(float(out["models"][best_k]["future_df"]["forecast"].mean()), 1),
    }


def main() -> int:
    orig_df = pd.read_csv(ROOT / "mobilite_casa_settat_final.csv", low_memory=False)
    cand_df = pd.read_csv(ROOT / "data/reconstruction/mobilite_casa_settat_candidate.csv", low_memory=False)
    val_out = run_all_validation_experiments(orig_df, seed=42)

    benchmarks = [
        ("IPC Transport — Casablanca (100 % Officiel)", "ipc_transport", "Contexte_Economique_IPC", "Casablanca", "2025-08"),
        ("Demande Tramway — Casablanca", "monthly_passengers", "Tramway_Casa", "Casablanca", "2024-12"),
        ("Trafic Autoroutes A3–A31", "daily_flow", "Autoroute_A3_A31", "Casa-Berrechid-Settat", "2024-12"),
        ("Demande Bus — Grand Casablanca", "monthly_passengers", "Bus_Casa", "Grand Casablanca", "2021-12"),
        ("Demande Busway — Casablanca (série courte)", "monthly_passengers", "Busway_Casa", "Casablanca", None),
    ]

    # Référence v1.0.0 reproduite (issue de reports/MODEL_EVALUATION.md avant amélioration Phase 11)
    baseline_v1 = {
        "IPC Transport — Casablanca (100 % Officiel)": ("Moyenne mobile", 0.901, 3.70, 66.7, 75.0),
        "Demande Tramway — Casablanca": ("SARIMA (saisonnier)", 2.798, 26.09, 25.0, 66.7),
        "Trafic Autoroutes A3–A31": ("Holt-Winters (amorti)", 1.050, 11.11, 0.0, 8.3),
        "Demande Busway — Casablanca (série courte)": ("Moyenne mobile", 0.228, 7.10, 100.0, 100.0),
    }

    comp_rows = []
    nested_rows = []
    official_rows = []

    for label, ind_key, seg, zone, nested_cut in benchmarks:
        r_orig = _eval_target(orig_df, ind_key, seg, zone)
        r_cand = _eval_target(cand_df, ind_key, seg, zone)
        r_off = _eval_target(orig_df, ind_key, seg, zone, rel_mode="official_only")

        b_v1 = baseline_v1.get(label)
        comp_rows.append(
            {
                "Série cible": label,
                "Part off. (%)": r_orig.get("official_pct", 0.0),
                "v1.0.0 Modèle (MASE | IC80/95)": f"{b_v1[0]} ({b_v1[1]:.3f} | {b_v1[3]:.0f}/{b_v1[4]:.0f} %)" if b_v1 else "Non benchmarké v1",
                "Original Amélioré (MASE | IC80/95 | Larg80)": (
                    f"{r_orig['best_model']} ({r_orig['test_mase']:.3f} | {r_orig['picp_80']}/{r_orig['picp_95']} % | {r_orig['width_80']} %)"
                    if r_orig.get("eligible")
                    else "Non éligible"
                ),
                "Candidat Amélioré (MASE | IC80/95 | Larg80)": (
                    f"{r_cand['best_model']} ({r_cand['test_mase']:.3f} | {r_cand['picp_80']}/{r_cand['picp_95']} % | {r_cand['width_80']} %)"
                    if r_cand.get("eligible")
                    else "Non éligible"
                ),
                "Backtest aligné déc.": "Oui" if r_cand.get("year_end_aligned") else "Non (mensuel réel)",
            }
        )

        # Validation officielle seule
        official_rows.append(
            {
                "Série cible": label,
                "Éligible Officiel seul": "Oui" if r_off.get("eligible") else "Non",
                "Détail": (
                    f"n={r_off['n']}, {r_off['best_model']}, Test MASE={r_off['test_mase']:.3f}, IC 80/95={r_off['picp_80']}/{r_off['picp_95']} %"
                    if r_off.get("eligible")
                    else str(r_off.get("reason", "Effectif officiel insuffisant"))
                ),
            }
        )

        # Validation chronologique imbriquée (-12 mois)
        if nested_cut is not None:
            rn_orig = _eval_target(orig_df, ind_key, seg, zone, cutoff_end=nested_cut)
            rn_cand = _eval_target(cand_df, ind_key, seg, zone, cutoff_end=nested_cut)
            if rn_orig.get("eligible") and rn_cand.get("eligible"):
                nested_rows.append(
                    {
                        "Série cible": label,
                        "Fenêtre test imbriquée": f"Fin {nested_cut}",
                        "Original (Modèle | MASE | IC80/95)": f"{rn_orig['best_model']} | {rn_orig['test_mase']:.3f} | {rn_orig['picp_80']}/{rn_orig['picp_95']} %",
                        "Candidat (Modèle | MASE | IC80/95)": f"{rn_cand['best_model']} | {rn_cand['test_mase']:.3f} | {rn_cand['picp_80']}/{rn_cand['picp_95']} %",
                    }
                )

    # Sensibilité par trajectoires multiples reconstruites (15 trajectoires réconciliées)
    traj_rows = []
    emp_res = val_out["empirical_residuals"]
    for label, seg, zone, col, fam, meth, ctype in (
        ("Tramway Casablanca (Voyageurs/mois)", "Tramway_Casa", "Casablanca", "Voyageurs_Mois", "passenger_demand", "denton_cholette_proportional", "sum"),
        ("Autoroute A3–A31 (TMJA véh./j)", "Autoroute_A3_A31", "Casa-Berrechid-Settat", "Usagers_ou_Vehicules_Jour_Estime", "road_traffic", "denton_cholette_neutral", "calendar_weighted_mean"),
    ):
        sub = cand_df[(cand_df["Segment"] == seg) & (cand_df["Zone"] == zone)].sort_values("Date")
        sub = sub[sub[col].notna() & (sub[col] > 0)].copy()
        res_arr = emp_res.get((fam, meth, 12))
        if len(sub) >= 36 and res_arr is not None:
            yrs = sub["Annee"].to_numpy(dtype=int)
            mos = sub["Mois"].to_numpy(dtype=int)
            vals = sub[col].to_numpy(dtype=float)
            dts = pd.to_datetime(sub["Date"] + "-01")
            tgts = {int(yr): float(np.sum(vals[yrs == yr]) if ctype == "sum" else np.mean(vals[yrs == yr])) for yr in np.unique(yrs) if np.sum(yrs == yr) == 12}
            trajs = generate_reconciled_trajectories(vals, yrs, mos, res_arr, annual_targets=tgts, constraint_type=ctype, n_trajectories=15, seed=42)
            f_means = []
            for k in range(trajs.shape[0]):
                f_res = fit_and_forecast("exponential_smoothing", dts, trajs[k], horizon=12, frequency="MS")
                f_means.append(float(np.mean(f_res.point_forecast)))
            p10, p50, p90 = np.quantile(f_means, [0.10, 0.50, 0.90])
            spread_pct = round(100.0 * (p90 - p10) / max(1e-9, p50), 2)
            traj_rows.append(
                {
                    "Série (horizon 12 mois, SES)": label,
                    "Trajectoires": 15,
                    "Médiane prévision (P50)": f"{p50:,.1f}".replace(",", " "),
                    "Plage [P10 ; P90]": f"[{p10:,.1f} ; {p90:,.1f}]".replace(",", " "),
                    "Dispersion (P90−P10)/P50 (%)": f"{spread_pct:.2f} %",
                }
            )

    md = f"""# Comparaison de Fiabilité Prédictive — Avant vs Après & Original vs Candidat

> **Généré automatiquement** le {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}  
> **Transparence scientifique (Phase 11.2)** : la fenêtre de test 2025 ayant déjà été observée lors du développement de la v1.0.0, son indépendance stricte vis-à-vis de la conception méthodologique est atténuée. Pour compenser cette limite, une **validation chronologique imbriquée** (fenêtre reculée de 12 mois) est systématiquement présentée ci-dessous.

---

## 1. Améliorations introduites dans le moteur de prévision (Phase 11)

1. **Prévention des fuites induites par la reconstruction (Phase 11.1)** : sur toute série mensuelle majoritairement reconstruite (≥ 50 %) à partir de bilans annuels officiels (`Mixte_Reelle_Estimee`), les coupures du backtesting rolling-origin sont automatiquement alignées sur des **fins d'année civile (décembre)** afin d'éviter de scinder un même total annuel entre Train et Backtest. Les évaluations sont étiquetées *rétrospectives contraintes* (et non *temps réel*).
2. **Sélection parcimonieuse sensible à la reconstruction (Phase 11.2)** : la sélection reste 100 % pré-test (Validation + Backtesting glissant, jamais le Test final). Sur les séries majoritairement reconstruites ou lorsque `Backtest MASE ≥ 1,0`, une règle de parcimonie renforcée (marge 15 % + pénalité de sous-couverture sur la fenêtre Validation) évite de sélectionner des modèles complexes (`SARIMA`, `Holt-Winters`) qui sur-ajustent une saisonnalité synthétique répétée.
3. **Calibration hybride pré-test des intervalles de prévision (Phase 11.3)** : combine les résidus multi-pas de la fenêtre Validation (normalisés par $h^\\gamma$) et les résidus rolling-origin du backtesting, empêchant l'effondrement des intervalles (ex. Holt-Winters 0 % → couvertures réalistes à largeur maîtrisée).

---

## 2. Benchmark principal : v1.0.0 vs Moteur amélioré (Original vs Candidat)

{_md_table(comp_rows, ["Série cible", "Part off. (%)", "v1.0.0 Modèle (MASE | IC80/95)", "Original Amélioré (MASE | IC80/95 | Larg80)", "Candidat Amélioré (MASE | IC80/95 | Larg80)", "Backtest aligné déc."])}

---

## 3. Validation chronologique imbriquée (fenêtre reculée de 12 mois)

{_md_table(nested_rows, ["Série cible", "Fenêtre test imbriquée", "Original (Modèle | MASE | IC80/95)", "Candidat (Modèle | MASE | IC80/95)"])}

---

## 4. Évaluation sur observations 100 % officielles uniquement

{_md_table(official_rows, ["Série cible", "Éligible Officiel seul", "Détail"])}

> **Avertissement fondamental (Phase 11.4)** : seule la série **IPC Transport — Casablanca** (100 % officielle HCP, `n = 116`) permet une mesure d'exactitude prédictive contre des observations mensuelles réelles indépendantes. Pour le Tramway, l'Autoroute A3–A31 et le Busway, les métriques de test mesurent la capacité à prédire des cibles **mensuelles reconstruites** et ne prouvent pas une exactitude équivalente sur des comptages réels mensuels non publiés.

---

## 5. Sensibilité des prévisions aux trajectoires multiples reconstruites (15 trajectoires)

{_md_table(traj_rows, ["Série (horizon 12 mois, SES)", "Trajectoires", "Médiane prévision (P50)", "Plage [P10 ; P90]", "Dispersion (P90−P10)/P50 (%)"])}
"""
    out_path = ROOT / "reports" / "FORECASTING_RELIABILITY_COMPARISON.md"
    out_path.write_text(md, encoding="utf-8")
    print(f"Rapport écrit : {out_path}")
    print("\n=== RÉSUMÉ BENCHMARK PRINCIPAL ===")
    for r in comp_rows:
        print(f"  {r['Série cible']}:")
        print(f"    v1.0.0   : {r['v1.0.0 Modèle (MASE | IC80/95)']}")
        print(f"    Original : {r['Original Amélioré (MASE | IC80/95 | Larg80)']}")
        print(f"    Candidat : {r['Candidat Amélioré (MASE | IC80/95 | Larg80)']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
