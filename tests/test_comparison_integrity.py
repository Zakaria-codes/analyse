"""Regression tests ensuring the comparison report verifies the production CSV hash."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.reconstruction.comparison import _check_unvalidated_metadata, compare_original_vs_candidate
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


def test_unvalidated_metadata_requires_explicit_preservation_or_derived_reason() -> None:
    metadata = pd.DataFrame(
        [
            {
                "Original_Value": 100.0,
                "Reconstructed_Value": 100.0,
                "Original_Status": "Interpolee",
                "Candidate_Status": "Interpolee",
                "Validation_Status": "Non validée — valeur originale conservée",
                "Change_Reason": "Conservée à l'identique",
            },
            {
                "Original_Value": 200.0,
                "Reconstructed_Value": 220.0,
                "Original_Status": "Mixte_Reelle_Estimee",
                "Candidate_Status": "Mixte_Reelle_Estimee",
                "Validation_Status": "Non validée — ajustement dérivé cohérent",
                "Change_Reason": "Ajustement dérivé cohérent avec le flux primaire réconcilié",
            },
        ]
    )

    assert _check_unvalidated_metadata(metadata) is True


def test_unvalidated_metadata_rejects_unjustified_value_changes() -> None:
    metadata = pd.DataFrame(
        [
            {
                "Original_Value": 100.0,
                "Reconstructed_Value": 110.0,
                "Original_Status": "Interpolee",
                "Candidate_Status": "Interpolee",
                "Validation_Status": "Non validée — valeur originale conservée",
                "Change_Reason": "Aucune justification",
            }
        ]
    )

    assert _check_unvalidated_metadata(metadata) is False


def test_unvalidated_metadata_rejects_status_promotion() -> None:
    metadata = pd.DataFrame(
        [
            {
                "Original_Value": 100.0,
                "Reconstructed_Value": 100.0,
                "Original_Status": "Interpolee",
                "Candidate_Status": "Reelle_Officielle",
                "Validation_Status": "Non validée — valeur originale conservée",
                "Change_Reason": "Conservée à l'identique",
            }
        ]
    )

    assert _check_unvalidated_metadata(metadata) is False
