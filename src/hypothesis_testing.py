"""
Moteur de statistiques inférentielles et tests d'hypothèses — Mobility Insights Casablanca–Settat.

Implémente avec vérification automatique des hypothèses statistiques :
  - Normalité : Shapiro–Wilk
  - Homogénéité des variances : Levene
  - Comparaison de 2 groupes : t-test indépendant (Student), t-test de Welch, Mann–Whitney U,
    t-test apparié, Wilcoxon signed-rank
  - Comparaison de k >= 3 groupes : ANOVA à un facteur, Kruskal–Wallis
  - Indépendance catégorielle : Khi-deux (Chi-square) + V de Cramér
  - Tailles d'effet : Cohen's d, Hedges' g, corrélation rang-bisériale, Êta-carré (η²), Epsilon-carré (ε²)
  - Garde-fous : distinction significativité statistique vs importance pratique, autocorrélation
    temporelle et non-causalité des comparaisons avant/après.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


def _clean_array(values: pd.Series | np.ndarray) -> np.ndarray:
    s = pd.Series(values, dtype="float64").replace([np.inf, -np.inf], np.nan).dropna()
    return s.to_numpy(dtype=float)


def check_normality_shapiro(values: pd.Series | np.ndarray, alpha: float = 0.05) -> dict[str, Any]:
    """Teste la normalité via Shapiro–Wilk (avec garde-fous pour n < 3, n > 5000 et variance nulle)."""
    arr = _clean_array(values)
    n = int(len(arr))
    if n < 3:
        return {"n": n, "stat": None, "p_value": None, "is_normal": False, "note": "n < 3 : test de normalité impossible."}
    if np.isclose(np.std(arr, ddof=1), 0.0):
        return {"n": n, "stat": None, "p_value": None, "is_normal": False, "note": "Série constante (variance nulle)."}

    sample = arr
    note = ""
    if n > 5000:
        rng = np.random.default_rng(42)
        sample = rng.choice(arr, size=5000, replace=False)
        note = "Sous-échantillon reproductible de 5 000 observations utilisé (limite Shapiro–Wilk)."

    stat, p = stats.shapiro(sample)
    return {
        "n": n,
        "stat": float(stat),
        "p_value": float(p),
        "is_normal": bool(p >= alpha),
        "note": note or ("Compatible avec une loi normale." if p >= alpha else "Écart significatif à la normalité."),
    }


def check_homogeneity_levene(*groups: np.ndarray, alpha: float = 0.05) -> dict[str, Any]:
    """Teste l'égalité des variances entre groupes via le test de Levene (centré sur la médiane)."""
    cleaned = [_clean_array(g) for g in groups]
    cleaned = [g for g in cleaned if len(g) >= 2]
    if len(cleaned) < 2:
        return {"stat": None, "p_value": None, "equal_variances": False, "note": "Moins de 2 groupes valides."}
    if all(np.isclose(np.std(g, ddof=1), 0.0) for g in cleaned):
        return {"stat": None, "p_value": None, "equal_variances": True, "note": "Variances nulles dans tous les groupes."}

    stat, p = stats.levene(*cleaned, center="median")
    return {
        "stat": float(stat),
        "p_value": float(p),
        "equal_variances": bool(p >= alpha),
        "note": "Variances compatibles (homoscédasticité)." if p >= alpha else "Variances significativement différentes (hétéroscédasticité).",
    }


def _effect_size_label_d(d: float | None) -> str:
    if d is None or np.isnan(d):
        return "Non calculable"
    a = abs(d)
    if a >= 0.80:
        return "Fort"
    if a >= 0.50:
        return "Modéré"
    if a >= 0.20:
        return "Faible"
    return "Négligeable"


def _effect_size_label_rank(r: float | None) -> str:
    if r is None or np.isnan(r):
        return "Non calculable"
    magnitude = abs(r)
    if magnitude >= 0.50:
        return "Fort"
    if magnitude >= 0.30:
        return "Modéré"
    if magnitude >= 0.10:
        return "Faible"
    return "Négligeable"


def _effect_size_label_eta(eta2: float | None) -> str:
    if eta2 is None or np.isnan(eta2):
        return "Non calculable"
    if eta2 >= 0.14:
        return "Fort"
    if eta2 >= 0.06:
        return "Modéré"
    if eta2 >= 0.01:
        return "Faible"
    return "Négligeable"


def _compute_paired_effect_sizes(differences: np.ndarray, test_code: str) -> dict[str, Any]:
    """Return a paired standardized mean effect or a signed-rank effect."""
    n = len(differences)
    base = {
        "cohens_d": None,
        "hedges_g": None,
        "rank_biserial_r": None,
        "magnitude_fr": "Non calculable",
        "primary_effect_size": None,
        "primary_effect_name": "Taille d'effet",
        "primary_effect_magnitude": "Non calculable",
    }

    if test_code == "paired_t":
        sd = float(np.std(differences, ddof=1)) if n > 1 else 0.0
        if sd <= 1e-12:
            return base
        cohens_dz = float(np.mean(differences) / sd)
        correction = 1.0 - 3.0 / (4.0 * n - 5.0) if n > 2 else 1.0
        hedges_gz = cohens_dz * correction
        magnitude = _effect_size_label_d(hedges_gz)
        return {
            **base,
            "cohens_dz": cohens_dz,
            "hedges_g_z": hedges_gz,
            "magnitude_fr": magnitude,
            "primary_effect_size": hedges_gz,
            "primary_effect_name": "Hedges' gᶻ (apparié)",
            "primary_effect_magnitude": magnitude,
        }

    nonzero = differences[differences != 0]
    if len(nonzero):
        ranks = stats.rankdata(np.abs(nonzero))
        rank_biserial = float(
            (np.sum(ranks[nonzero > 0]) - np.sum(ranks[nonzero < 0])) / np.sum(ranks)
        )
        magnitude = _effect_size_label_rank(rank_biserial)
        return {
            **base,
            "rank_biserial_r": rank_biserial,
            "rank_biserial_magnitude_fr": magnitude,
            "magnitude_fr": magnitude,
            "primary_effect_size": rank_biserial,
            "primary_effect_name": "Corrélation rang-bisériale (appariée)",
            "primary_effect_magnitude": magnitude,
        }
    return base


def compute_effect_sizes_two_sample(g1: np.ndarray, g2: np.ndarray, u_stat: float | None = None) -> dict[str, Any]:
    """Calcule Cohen's d, Hedges' g et la corrélation rang-bisériale r_rb."""
    n1, n2 = len(g1), len(g2)
    if n1 < 2 or n2 < 2:
        return {"cohens_d": None, "hedges_g": None, "rank_biserial_r": None, "magnitude_fr": "Non calculable"}

    s1_sq = float(np.var(g1, ddof=1))
    s2_sq = float(np.var(g2, ddof=1))
    pooled_var = ((n1 - 1) * s1_sq + (n2 - 1) * s2_sq) / max(1, (n1 + n2 - 2))
    pooled_sd = np.sqrt(pooled_var)

    diff_mean = float(np.mean(g1) - np.mean(g2))
    if pooled_sd > 1e-12:
        cohens_d = diff_mean / pooled_sd
        j_corr = 1.0 - (3.0 / max(1.0, 4.0 * (n1 + n2) - 9.0))
        hedges_g = cohens_d * j_corr
    else:
        cohens_d = None
        hedges_g = None

    rank_biserial = None
    if u_stat is not None and n1 > 0 and n2 > 0:
        rank_biserial = float((2.0 * u_stat) / (n1 * n2) - 1.0)

    return {
        "cohens_d": float(cohens_d) if cohens_d is not None else None,
        "hedges_g": float(hedges_g) if hedges_g is not None else None,
        "rank_biserial_r": rank_biserial,
        "rank_biserial_magnitude_fr": _effect_size_label_rank(rank_biserial),
        "magnitude_fr": _effect_size_label_d(hedges_g if hedges_g is not None else cohens_d),
    }


def compare_two_groups(
    group_a: pd.Series | np.ndarray,
    group_b: pd.Series | np.ndarray,
    label_a: str = "Groupe A",
    label_b: str = "Groupe B",
    paired: bool = False,
    test_override: str = "auto",
    alpha: float = 0.05,
    is_time_series: bool = False,
    is_reconstructed: bool = False,
    unit: str = "",
) -> dict[str, Any]:
    """
    Compare deux échantillons avec vérification automatique des hypothèses, sélection du test optimal,
    calcul de la taille d'effet, IC et interprétation rigoureuse en français.
    """
    if paired:
        # MI-036 : aligner conjointement les observations appariées (par index si Series, sinon positionnel)
        # et retirer ensemble toute paire incomplète avant tout calcul
        if isinstance(group_a, pd.Series) and isinstance(group_b, pd.Series):
            aligned_df = pd.concat(
                [
                    pd.to_numeric(group_a, errors="coerce").replace([np.inf, -np.inf], np.nan).rename("a"),
                    pd.to_numeric(group_b, errors="coerce").replace([np.inf, -np.inf], np.nan).rename("b"),
                ],
                axis=1,
                join="inner",
            ).dropna()
            a = aligned_df["a"].to_numpy(dtype=float)
            b = aligned_df["b"].to_numpy(dtype=float)
        else:
            sa = pd.to_numeric(pd.Series(list(group_a)), errors="coerce").replace([np.inf, -np.inf], np.nan)
            sb = pd.to_numeric(pd.Series(list(group_b)), errors="coerce").replace([np.inf, -np.inf], np.nan)
            if len(sa) != len(sb):
                return {
                    "success": False,
                    "message": f"Séries appariées de longueurs différentes ({len(sa)} vs {len(sb)}) : fournissez des Series indexées par clé ou de même longueur.",
                }
            joint_mask = sa.notna() & sb.notna()
            a = sa.loc[joint_mask].to_numpy(dtype=float)
            b = sb.loc[joint_mask].to_numpy(dtype=float)
    else:
        a = _clean_array(group_a)
        b = _clean_array(group_b)

    if len(a) < 3 or len(b) < 3:
        return {
            "success": False,
            "message": f"Effectif insuffisant pour un test statistique ({label_a} : n={len(a)}, {label_b} : n={len(b)} ; minimum 3 par groupe).",
        }

    if np.isclose(np.std(a, ddof=1), 0.0) and np.isclose(np.std(b, ddof=1), 0.0) and np.isclose(np.mean(a), np.mean(b)):
        return {
            "success": False,
            "message": "Les deux groupes sont constants et identiques (aucune variabilité à tester).",
        }

    # Vérification des hypothèses
    if paired:
        diffs = a - b
        norm_a = check_normality_shapiro(diffs, alpha=alpha)
        norm_b = None
        levene = {"stat": None, "p_value": None, "equal_variances": True, "note": "Non requis (échantillons appariés)."}
        recommended = "paired_t" if norm_a["is_normal"] else "wilcoxon"
    else:
        norm_a = check_normality_shapiro(a, alpha=alpha)
        norm_b = check_normality_shapiro(b, alpha=alpha)
        levene = check_homogeneity_levene(a, b, alpha=alpha)
        if norm_a["is_normal"] and norm_b["is_normal"]:
            recommended = "student_t" if levene["equal_variances"] else "welch_t"
        else:
            recommended = "mann_whitney"

    chosen = recommended if test_override == "auto" else test_override
    paired_tests = {"paired_t", "wilcoxon"}
    independent_tests = {"student_t", "welch_t", "mann_whitney"}
    if chosen not in paired_tests | independent_tests:
        return {"success": False, "message": f"Test inconnu : {chosen}"}
    if paired != (chosen in paired_tests):
        return {
            "success": False,
            "message": "Le test sélectionné ne correspond pas au plan apparié ou indépendant des données.",
        }

    test_name_map = {
        "student_t": "Test t de Student (échantillons indépendants, variances égales)",
        "welch_t": "Test t de Welch (échantillons indépendants, variances inégales)",
        "mann_whitney": "Test U de Mann–Whitney (non paramétrique)",
        "paired_t": "Test t apparié de Student",
        "wilcoxon": "Test des rangs signés de Wilcoxon (apparié, non paramétrique)",
    }

    u_stat_val = None
    ci_low, ci_high = None, None
    diff_mean = float(np.mean(a) - np.mean(b))
    diff_median = float(np.median(a) - np.median(b))

    if chosen == "student_t":
        stat, p_val = stats.ttest_ind(a, b, equal_var=True)
        se = np.sqrt(((len(a) - 1) * np.var(a, ddof=1) + (len(b) - 1) * np.var(b, ddof=1)) / (len(a) + len(b) - 2) * (1 / len(a) + 1 / len(b)))
        t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df=len(a) + len(b) - 2))
        ci_low, ci_high = float(diff_mean - t_crit * se), float(diff_mean + t_crit * se)
    elif chosen == "welch_t":
        stat, p_val = stats.ttest_ind(a, b, equal_var=False)
        v1, v2 = np.var(a, ddof=1) / len(a), np.var(b, ddof=1) / len(b)
        se = np.sqrt(v1 + v2)
        dof = (v1 + v2) ** 2 / max(1e-12, (v1 ** 2) / (len(a) - 1) + (v2 ** 2) / (len(b) - 1))
        t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df=dof))
        ci_low, ci_high = float(diff_mean - t_crit * se), float(diff_mean + t_crit * se)
    elif chosen == "mann_whitney":
        stat, p_val = stats.mannwhitneyu(a, b, alternative="two-sided")
        u_stat_val = float(stat)
        # IC bootstrap sur la différence de médianes
        rng = np.random.default_rng(42)
        boots = [
            float(np.median(rng.choice(a, size=len(a), replace=True)) - np.median(rng.choice(b, size=len(b), replace=True)))
            for _ in range(400)
        ]
        ci_low, ci_high = float(np.percentile(boots, 100 * alpha / 2)), float(np.percentile(boots, 100 * (1 - alpha / 2)))
    elif chosen == "paired_t":
        stat, p_val = stats.ttest_rel(a, b)
        diffs = a - b
        se = np.std(diffs, ddof=1) / np.sqrt(len(diffs))
        t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df=len(diffs) - 1))
        ci_low, ci_high = float(np.mean(diffs) - t_crit * se), float(np.mean(diffs) + t_crit * se)
    elif chosen == "wilcoxon":
        diffs = a - b
        if np.allclose(diffs, 0.0):
            return {"success": False, "message": "Toutes les différences appariées sont nulles : test de Wilcoxon sans objet."}
        stat, p_val = stats.wilcoxon(diffs, alternative="two-sided")
        rng = np.random.default_rng(42)
        boots = [float(np.median(rng.choice(diffs, size=len(diffs), replace=True))) for _ in range(400)]
        ci_low, ci_high = float(np.percentile(boots, 100 * alpha / 2)), float(np.percentile(boots, 100 * (1 - alpha / 2)))
    else:
        return {"success": False, "message": f"Test inconnu : {chosen}"}

    if paired:
        eff = _compute_paired_effect_sizes(a - b, chosen)
    else:
        eff = compute_effect_sizes_two_sample(a, b, u_stat=u_stat_val)
        if chosen == "mann_whitney":
            eff["primary_effect_size"] = eff["rank_biserial_r"]
            eff["primary_effect_name"] = "Corrélation rang-bisériale"
            eff["primary_effect_magnitude"] = eff["rank_biserial_magnitude_fr"]
        else:
            eff["primary_effect_size"] = eff["hedges_g"]
            eff["primary_effect_name"] = "Hedges' g"
            eff["primary_effect_magnitude"] = eff["magnitude_fr"]
    p_val = float(p_val)
    stat = float(stat)
    nominal_reject_h0 = bool(p_val < alpha)
    p_value_valid = not (is_time_series or is_reconstructed)
    reject_h0 = nominal_reject_h0 if p_value_valid else None

    h0 = (
        f"H0 : Aucune différence de distribution/moyenne entre « {label_a} » et « {label_b} »."
        if not paired
        else f"H0 : La différence appariée moyenne/médiane entre « {label_a} » et « {label_b} » est nulle."
    )
    h1 = f"H1 : Il existe une différence statistiquement détectable entre « {label_a} » et « {label_b} »."

    warnings_list: list[str] = []
    if is_time_series:
        warnings_list.append(
            "Observations temporelles dépendantes (autocorrélation) : les tests classiques supposent l'indépendance "
            "et peuvent sous-estimer les p-values. Une différence avant/après ne prouve pas un effet causal."
        )
    if is_reconstructed:
        warnings_list.append(
            "Sous-ensemble contenant des observations reconstruites/estimées : la significativité statistique doit être interprétée à titre indicatif."
        )

    unit_str = f" {unit}" if unit else ""
    if not p_value_valid:
        reasons = []
        if is_time_series:
            reasons.append("dépendance temporelle possible")
        if is_reconstructed:
            reasons.append("données reconstruites ou estimées")
        interp = (
            f"Comparaison descriptive : écart de {diff_mean:+,.2f}{unit_str} en moyenne "
            f"({diff_median:+,.2f}{unit_str} en médiane). La p-value nominale (p = {p_val:.4g}) "
            f"n'est pas une base confirmatoire en raison de {', '.join(reasons)}; "
            "aucune décision de rejet de H0 n'est fournie."
        )
    elif reject_h0:
        interp = (
            f"Au seuil α = {alpha:.2f}, le {test_name_map[chosen]} rejette H0 (p = {p_val:.4g}). "
            f"L'écart observé est de {diff_mean:+,.2f}{unit_str} en moyenne ({diff_median:+,.2f}{unit_str} en médiane) "
            f"avec une taille d'effet classée « {eff['magnitude_fr']} ». "
            "Attention : p < α n'implique pas automatiquement une importance opérationnelle majeure ni une relation causale."
        )
    else:
        interp = (
            f"Au seuil α = {alpha:.2f}, le {test_name_map[chosen]} ne permet pas de rejeter H0 (p = {p_val:.4g}). "
            f"Les données disponibles (n₁ = {len(a)}, n₂ = {len(b)}) ne mettent pas en évidence de différence statistiquement concluante."
        )

    return {
        "success": True,
        "test_code": chosen,
        "recommended_code": recommended,
        "test_name_fr": test_name_map[chosen],
        "h0": h0,
        "h1": h1,
        "statistic": stat,
        "p_value": p_val,
        "alpha": alpha,
        "reject_h0": reject_h0,
        "nominal_reject_h0": nominal_reject_h0,
        "p_value_valid": p_value_valid,
        "n_a": int(len(a)),
        "n_b": int(len(b)),
        "mean_a": float(np.mean(a)),
        "mean_b": float(np.mean(b)),
        "median_a": float(np.median(a)),
        "median_b": float(np.median(b)),
        "diff_mean": diff_mean,
        "diff_median": diff_median,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "effect_sizes": eff,
        "assumptions": {
            "normality_a": norm_a,
            "normality_b": norm_b,
            "levene": levene,
        },
        "warnings": warnings_list,
        "interpretation_fr": interp,
    }


def compare_multiple_groups(
    groups_dict: dict[str, pd.Series | np.ndarray],
    test_override: str = "auto",
    alpha: float = 0.05,
    is_time_series: bool = False,
    is_reconstructed: bool = False,
) -> dict[str, Any]:
    """Compare k >= 3 groupes via ANOVA à un facteur ou test de Kruskal–Wallis avec taille d'effet."""
    cleaned: dict[str, np.ndarray] = {}
    for k, vals in groups_dict.items():
        arr = _clean_array(vals)
        if len(arr) >= 3:
            cleaned[str(k)] = arr

    if len(cleaned) < 3:
        return {
            "success": False,
            "message": f"Moins de 3 groupes disposant d'au moins 3 observations (trouvés : {len(cleaned)}).",
        }

    norm_checks = {k: check_normality_shapiro(v, alpha=alpha) for k, v in cleaned.items()}
    levene = check_homogeneity_levene(*cleaned.values(), alpha=alpha)
    all_normal = all(nc["is_normal"] for nc in norm_checks.values())
    recommended = "anova" if (all_normal and levene["equal_variances"]) else "kruskal"
    chosen = recommended if test_override == "auto" else test_override

    arrays = list(cleaned.values())
    all_vals = np.concatenate(arrays)
    n_total = len(all_vals)
    k_groups = len(arrays)

    # MI-037 : refuser les échantillons dégénérés (variance combinée nulle ou identiques) au lieu de retourner NaN
    if np.isclose(np.std(all_vals, ddof=1), 0.0):
        return {
            "success": False,
            "message": "Toutes les observations des groupes sont constantes et identiques (variance combinée nulle) : test multi-groupes non défini.",
        }

    if chosen == "anova":
        stat, p_val = stats.f_oneway(*arrays)
        grand_mean = float(np.mean(all_vals))
        ss_between = sum(len(g) * (float(np.mean(g)) - grand_mean) ** 2 for g in arrays)
        ss_total = float(np.sum((all_vals - grand_mean) ** 2))
        eta2 = float(ss_between / ss_total) if ss_total > 0 else 0.0
        eff_name = "Êta-carré (η²)"
        eff_val = eta2
        test_name = "ANOVA à un facteur (paramétrique)"
    elif chosen == "kruskal":
        stat, p_val = stats.kruskal(*arrays)
        # Epsilon-carré pour Kruskal-Wallis : H / (n - 1)
        eps2 = float(max(0.0, (stat - k_groups + 1) / max(1, n_total - k_groups)))
        eff_name = "Epsilon-carré (ε²)"
        eff_val = eps2
        test_name = "Test de Kruskal–Wallis (non paramétrique)"
    else:
        return {"success": False, "message": f"Test multi-groupes non reconnu : {chosen}"}

    p_val = float(p_val)
    stat = float(stat)
    if not (np.isfinite(stat) and np.isfinite(p_val)):
        return {
            "success": False,
            "message": f"Le {test_name} est numériquement indéfini (statistique ou p-value non finie, ex. groupes constants).",
        }
    nominal_reject_h0 = bool(p_val < alpha)
    p_value_valid = not (is_time_series or is_reconstructed)
    reject_h0 = nominal_reject_h0 if p_value_valid else None
    magnitude = _effect_size_label_eta(eff_val)

    warnings_list: list[str] = []
    if is_time_series:
        warnings_list.append("Groupes constitués de séries chronologiques : l'autocorrélation peut gonfler la statistique de test.")
    if is_reconstructed:
        warnings_list.append("Présence d'observations reconstruites : interpréter la p-value avec prudence.")

    group_summary = pd.DataFrame(
        [
            {
                "Groupe": k,
                "n": int(len(v)),
                "Moyenne": round(float(np.mean(v)), 2),
                "Médiane": round(float(np.median(v)), 2),
                "Écart-type": round(float(np.std(v, ddof=1)), 2),
                "Normalité (Shapiro p)": round(norm_checks[k]["p_value"], 4) if norm_checks[k]["p_value"] is not None else None,
            }
            for k, v in cleaned.items()
        ]
    )

    if p_value_valid:
        interp = (
            f"Le {test_name} sur {k_groups} groupes (N = {n_total}) donne stat = {stat:.3f}, p = {p_val:.4g} "
            f"({'rejet de H0' if reject_h0 else 'non-rejet de H0'} au seuil α = {alpha:.2f}). "
            f"Taille d'effet {eff_name} = {eff_val:.3f} (effet « {magnitude} »)."
        )
    else:
        interp = (
            f"Comparaison descriptive de {k_groups} groupes (N = {n_total}) : {test_name}, "
            f"stat = {stat:.3f}, p nominale = {p_val:.4g}. Les données sont dépendantes dans le temps "
            "ou partiellement reconstruites; aucune décision confirmatoire sur H0 n'est fournie. "
            f"Taille d'effet descriptive {eff_name} = {eff_val:.3f}."
        )

    return {
        "success": True,
        "test_code": chosen,
        "recommended_code": recommended,
        "test_name_fr": test_name,
        "h0": f"H0 : Les {k_groups} groupes proviennent de distributions de même position centrale.",
        "h1": f"H1 : Au moins un des {k_groups} groupes diffère significativement des autres.",
        "statistic": stat,
        "p_value": p_val,
        "alpha": alpha,
        "reject_h0": reject_h0,
        "nominal_reject_h0": nominal_reject_h0,
        "p_value_valid": p_value_valid,
        "n_total": n_total,
        "k_groups": k_groups,
        "effect_size_name": eff_name,
        "effect_size_value": eff_val,
        "effect_magnitude_fr": magnitude,
        "assumptions": {"normality": norm_checks, "levene": levene},
        "group_summary": group_summary,
        "warnings": warnings_list,
        "interpretation_fr": interp,
    }


def run_chi_square_independence(
    df: pd.DataFrame,
    col_a: str,
    col_b: str,
    alpha: float = 0.05,
    is_repeated_panel: bool = False,
) -> dict[str, Any]:
    """Teste l'indépendance entre deux variables catégorielles (Khi-deux + V de Cramér)."""
    if df.empty or col_a not in df.columns or col_b not in df.columns:
        return {"success": False, "message": "Colonnes catégorielles indisponibles."}

    sub = df[[col_a, col_b]].dropna()
    if len(sub) < 10:
        return {"success": False, "message": "Effectif insuffisant (< 10) pour un test du Khi-deux."}

    ct = pd.crosstab(sub[col_a].astype(str), sub[col_b].astype(str))
    if ct.shape[0] < 2 or ct.shape[1] < 2:
        return {"success": False, "message": "Chaque variable doit posséder au moins 2 modalités distinctes."}

    chi2, p_val, dof, expected = stats.chi2_contingency(ct)
    n = int(ct.to_numpy().sum())
    min_dim = min(ct.shape[0] - 1, ct.shape[1] - 1)
    cramers_v = float(np.sqrt(chi2 / max(1, n * min_dim))) if min_dim > 0 else 0.0
    pct_low_exp = float((expected < 5).mean() * 100.0)

    warnings_list = []
    if float(expected.min()) < 1.0 or pct_low_exp > 20.0:
        warnings_list.append(
            f"Effectif théorique minimal = {float(expected.min()):.2f}; {pct_low_exp:.1f} % des cellules sont < 5. "
            "L'approximation du Khi-deux peut être imprécise (aucune cellule < 1 et au plus 20 % sous 5 sont recommandés)."
        )

    nominal_reject_h0 = bool(p_val < alpha)
    p_value_valid = not is_repeated_panel
    reject_h0 = nominal_reject_h0 if p_value_valid else None
    if is_repeated_panel:
        warnings_list.append(
            "Observations issues d'un panel répété : le Khi-deux standard suppose des lignes indépendantes; "
            "la p-value est nominale et aucune décision confirmatoire n'est fournie."
        )
        interp = (
            f"Association descriptive entre « {col_a} » et « {col_b} » (N = {n}, ddl = {dof}) : "
            f"χ² = {chi2:.2f}, p nominale = {p_val:.4g}; l'indépendance des lignes n'étant pas garantie, "
            f"aucune décision confirmatoire n'est fournie. V de Cramér = {cramers_v:.3f}."
        )
    else:
        interp = (
            f"Test d'indépendance du Khi-deux entre « {col_a} » et « {col_b} » (N = {n}, ddl = {dof}) : "
            f"χ² = {chi2:.2f}, p = {p_val:.4g} ({'association statistiquement détectée' if reject_h0 else 'pas de preuve contre l’indépendance'}). "
            f"Intensité de l'association : V de Cramér = {cramers_v:.3f}."
        )

    return {
        "success": True,
        "test_name_fr": "Test d'indépendance du Khi-deux (χ²)",
        "h0": f"H0 : Les variables catégorielles « {col_a} » et « {col_b} » sont indépendantes.",
        "h1": f"H1 : Il existe une association entre « {col_a} » et « {col_b} ».",
        "statistic": float(chi2),
        "p_value": float(p_val),
        "dof": int(dof),
        "alpha": alpha,
        "reject_h0": reject_h0,
        "nominal_reject_h0": nominal_reject_h0,
        "p_value_valid": p_value_valid,
        "n_total": n,
        "cramers_v": cramers_v,
        "pct_expected_below_5": round(pct_low_exp, 1),
        "contingency_table": ct,
        "warnings": warnings_list,
        "interpretation_fr": interp,
    }
