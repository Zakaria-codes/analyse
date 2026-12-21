"""Regression tests ensuring the comparison report verifies the production CSV hash."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.reconstruction.comparison import compare_original_vs_candidate
from src.reconstruction.provenance import ORIGINAL_CSV_SHA256

ROOT = Path(__file__).resolve().parents[1]
PRODUCTION_CSV = ROOT / "mobilite_casa_settat_final.csv"


@pytest.fixture(scope="module")
def production_df() -> pd.DataFrame:
    return pd.read_csv(PRODUCTION_CSV, low_memory=False)


def _compare_same_dataset(df: pd.DataFrame, **kwargs):
    metadata = pd.DataFrame(columns=["Uncertainty_Lower", "Original_Status"])
    change_log = pd.DataFrame(columns=["Indicator"])
    validation = {"results_df": pd.DataFrame()}
    return compare_original_vs_candidate(df, df.copy(), metadata, change_log, validation, **kwargs)


def _integrity_criterion(result: dict) -> bool:
    return next(ok for name, ok in result["criteria"] if name.startswith("2."))


def test_comparison_does_not_assume_csv_integrity_without_hash_verification(production_df) -> None:
    result = _compare_same_dataset(production_df)

    assert result["original_file_check"]["immutable"] is False
    assert _integrity_criterion(result) is False


def test_comparison_passes_csv_integrity_only_after_matching_sha256(production_df) -> None:
    result = _compare_same_dataset(
        production_df,
        original_csv_path=PRODUCTION_CSV,
        expected_original_sha256=ORIGINAL_CSV_SHA256,
    )

    assert result["original_file_check"]["immutable"] is True
    assert _integrity_criterion(result) is True
