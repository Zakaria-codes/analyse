"""Tests automatisés pour la régression explicative, validation chronologique et diagnostics."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.regression_analysis import run_explanatory_regression


def test_ols_exact_recovery_and_chronological_split() -> None:
    rng = np.random.default_rng(101)
    n = 100
    dates = pd.date_range("2016-01-01", periods=n, freq="MS")
    x1 = rng.normal(10, 3, size=n)
    x2 = rng.normal(50, 8, size=n)
    y = 5.0 + 2.5 * x1 - 0.8 * x2 + rng.normal(0, 0.25, size=n)
    panel = pd.DataFrame({"_date": dates, "y": y, "x1": x1, "x2": x2})

    res = run_explanatory_regression(panel, target_col="y", feature_cols=["x1", "x2"], model_type="ols", train_ratio=0.8)
    assert res["success"] is True
    assert res["n_train"] == 80
    assert res["n_test"] == 20
    # Vérification stricte de l'ordre chronologique (aucun data leakage)
    pred = res["predictions_df"]
    max_train_date = pred[pred["split"] == "Train"]["date"].max()
    min_test_date = pred[pred["split"] == "Test (chronologique)"]["date"].min()
    assert max_train_date < min_test_date

    coef_map = dict(zip(res["coefficients"]["Variable"], res["coefficients"]["Coefficient"]))
    assert coef_map["x1"] == pytest.approx(2.5, abs=0.1)
    assert coef_map["x2"] == pytest.approx(-0.8, abs=0.1)
    assert res["metrics"]["r2_train"] > 0.98
    assert res["metrics"]["r2_test"] > 0.98
    assert res["metrics"]["adj_r2_train"] is not None
    assert res["diagnostics"]["max_vif"] < 2.0


def test_multicollinearity_vif_and_autocorrelation_diagnostics() -> None:
    rng = np.random.default_rng(55)
    n = 80
    dates = pd.date_range("2018-01-01", periods=n, freq="MS")
    x1 = rng.normal(0, 1, size=n)
    x2 = x1 + rng.normal(0, 0.02, size=n)  # quasi-colinéaire
    # Erreur AR(1) fortement autocorrélée
    eps = np.zeros(n)
    for t in range(1, n):
        eps[t] = 0.85 * eps[t - 1] + rng.normal(0, 0.5)
    y = 3.0 * x1 + eps
    panel = pd.DataFrame({"_date": dates, "y": y, "x1": x1, "x2": x2})

    res = run_explanatory_regression(panel, target_col="y", feature_cols=["x1", "x2"], model_type="ols")
    assert res["success"] is True
    assert res["diagnostics"]["max_vif"] > 10.0
    assert res["diagnostics"]["durbin_watson"] < 1.5
    assert any("multicolinéarité" in w.lower() for w in res["warnings"])
    assert any("autocorrélation" in w.lower() for w in res["warnings"])


def test_robust_ridge_lasso_and_polynomial_models() -> None:
    rng = np.random.default_rng(77)
    n = 60
    dates = pd.date_range("2019-01-01", periods=n, freq="MS")
    x = np.linspace(-3, 3, n)
    y = 2.0 + 1.5 * x + 0.8 * (x ** 2) + rng.normal(0, 0.3, size=n)
    panel = pd.DataFrame({"_date": dates, "y": y, "x": x, "x_const": np.ones(n)})

    for m in ("robust", "ridge", "lasso"):
        res = run_explanatory_regression(panel, "y", ["x", "x_const"], model_type=m)
        assert res["success"] is True
        assert res["metrics"]["adj_r2_train"] is None

    poly = run_explanatory_regression(panel, "y", ["x"], model_type="polynomial", poly_degree=2)
    assert poly["success"] is True
    assert poly["metrics"]["r2_train"] > 0.95
    assert poly["metrics"]["adj_r2_train"] is not None
