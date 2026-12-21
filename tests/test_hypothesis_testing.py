"""Tests automatisés pour les statistiques inférentielles et les tests d'hypothèses."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.hypothesis_testing import (
    check_homogeneity_levene,
    check_normality_shapiro,
    compare_two_groups,
    compare_multiple_groups,
    compute_effect_sizes_two_sample,
    run_chi_square_independence,
)


def test_auto_selection_student_welch_mann_whitney() -> None:
    rng = np.random.default_rng(10)
    # Deux lois normales de même variance -> Student t
    a = rng.normal(100, 10, size=60)
    b = rng.normal(115, 10, size=60)
    res_eq = compare_two_groups(a, b, "G1", "G2", alpha=0.05)
    assert res_eq["success"] is True
    assert res_eq["test_code"] in ("student_t", "welch_t")
    assert res_eq["reject_h0"] is True
    assert abs(res_eq["effect_sizes"]["cohens_d"]) > 0.8

    # Deux lois normales à variances très inégales -> Welch t
    c = rng.normal(100, 2, size=60)
    d = rng.normal(105, 35, size=60)
    res_uneq = compare_two_groups(c, d, "G1", "G2", alpha=0.05)
    assert res_uneq["success"] is True
    assert res_uneq["assumptions"]["levene"]["equal_variances"] is False
    assert res_uneq["test_code"] == "welch_t"

    # Loi fortement asymétrique (exponentielle) -> Mann-Whitney U
    e = rng.exponential(scale=10.0, size=60)
    f = rng.exponential(scale=30.0, size=60)
    res_np = compare_two_groups(e, f, "E1", "E2", alpha=0.05)
    assert res_np["success"] is True
    assert res_np["test_code"] == "mann_whitney"
    assert res_np["reject_h0"] is True


def test_paired_tests_and_insufficient_samples() -> None:
    rng = np.random.default_rng(21)
    before = rng.normal(50, 5, size=35)
    after = before + rng.normal(4.0, 1.5, size=35)
    res = compare_two_groups(after, before, "Après", "Avant", paired=True, is_time_series=True)
    assert res["success"] is True
    assert res["test_code"] in ("paired_t", "wilcoxon")
    assert res["reject_h0"] is True
    assert any("causal" in w.lower() for w in res["warnings"])

    tiny = compare_two_groups([1.0, 2.0], [3.0, 4.0])
    assert tiny["success"] is False


def test_multi_group_anova_and_kruskal() -> None:
    rng = np.random.default_rng(33)
    groups = {
        "A": rng.normal(10, 2, size=40),
        "B": rng.normal(14, 2, size=40),
        "C": rng.normal(18, 2, size=40),
    }
    res = compare_multiple_groups(groups, alpha=0.05)
    assert res["success"] is True
    assert res["reject_h0"] is True
    assert res["effect_size_value"] > 0.4


def test_chi_square_independence() -> None:
    df = pd.DataFrame(
        {
            "cat_a": ["A"] * 50 + ["B"] * 50,
            "cat_b": (["Oui"] * 45 + ["Non"] * 5) + (["Oui"] * 5 + ["Non"] * 45),
        }
    )
    res = run_chi_square_independence(df, "cat_a", "cat_b")
    assert res["success"] is True
    assert res["reject_h0"] is True
    assert res["cramers_v"] > 0.7


def test_hypothesis_helpers_and_invalid_comparison_paths() -> None:
    assert check_normality_shapiro([1.0, 2.0])["is_normal"] is False
    assert check_normality_shapiro([3.0, 3.0, 3.0])["note"].startswith("Série constante")
    large = check_normality_shapiro(np.arange(5001, dtype=float))
    assert large["n"] == 5001
    assert "Sous-échantillon reproductible" in large["note"]

    assert check_homogeneity_levene([1.0], [2.0])["equal_variances"] is False
    assert check_homogeneity_levene([2.0] * 4, [3.0] * 4)["equal_variances"] is True
    assert compute_effect_sizes_two_sample(np.array([1.0]), np.array([2.0]))["magnitude_fr"] == "Non calculable"
    assert compute_effect_sizes_two_sample(
        np.array([1.0, 1.0]), np.array([1.0, 1.0])
    )["cohens_d"] is None

    mismatched = compare_two_groups(
        pd.Series([1.0, 2.0, 3.0], index=[1, 2, 3]),
        pd.Series([2.0, 3.0, 4.0], index=[4, 5, 6]),
        paired=True,
    )
    assert mismatched["success"] is False

    nonconstant = np.array([1.0, 2.0, 4.0, 7.0])
    zero_difference = compare_two_groups(
        nonconstant,
        nonconstant,
        paired=True,
        test_override="wilcoxon",
    )
    assert zero_difference == {
        "success": False,
        "message": "Toutes les différences appariées sont nulles : test de Wilcoxon sans objet.",
    }

    unknown = compare_two_groups(
        np.array([1.0, 2.0, 5.0, 9.0]),
        np.array([2.0, 4.0, 6.0, 8.0]),
        test_override="not-a-test",
    )
    assert unknown == {"success": False, "message": "Test inconnu : not-a-test"}


def test_multiple_group_and_chi_square_failure_and_warning_paths() -> None:
    assert compare_multiple_groups({"A": [1, 2], "B": [2, 3], "C": [3, 4]})["success"] is False
    identical = compare_multiple_groups(
        {"A": [1, 1, 1], "B": [1, 1, 1], "C": [1, 1, 1]}
    )
    assert identical["success"] is False
    unknown = compare_multiple_groups(
        {"A": [1, 2, 3], "B": [4, 5, 6], "C": [7, 8, 9]},
        test_override="not-a-test",
    )
    assert unknown == {"success": False, "message": "Test multi-groupes non reconnu : not-a-test"}

    assert run_chi_square_independence(pd.DataFrame(), "a", "b")["success"] is False
    assert run_chi_square_independence(
        pd.DataFrame({"a": ["x"] * 9, "b": ["y"] * 9}), "a", "b"
    )["success"] is False
    assert run_chi_square_independence(
        pd.DataFrame({"a": ["x"] * 12, "b": ["y", "z"] * 6}), "a", "b"
    )["success"] is False

    sparse = pd.DataFrame(
        {"a": ["x"] * 16 + ["x", "y"], "b": ["u"] * 16 + ["v", "u"]}
    )
    result = run_chi_square_independence(sparse, "a", "b")
    assert result["success"] is True
    assert result["warnings"]
