"""Read-only end-to-end checks for the production reconstruction workflows."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.reconstruction.audit import run_baseline_audit
from src.reconstruction.pipeline import build_candidate_dataset
from src.reconstruction.provenance import METADATA_COLUMNS, verify_original_dataset_immutability
from src.reconstruction.validation import run_all_validation_experiments


ROOT = Path(__file__).resolve().parents[1]
PRODUCTION_CSV = ROOT / "mobilite_casa_settat_final.csv"


def test_official_data_audit_validation_and_candidate_generation_are_read_only() -> None:
    integrity_before = verify_original_dataset_immutability(PRODUCTION_CSV)
    original = pd.read_csv(PRODUCTION_CSV, low_memory=False)
    original_snapshot = original.copy(deep=True)

    audit = run_baseline_audit(original, PRODUCTION_CSV)
    assert audit["shape"] == (6724, 48)
    assert audit["n_official"] == 462
    assert audit["key_duplicates"] == 0
    assert len(audit["indicator_summary"]) == 28
    assert len(audit["tcsp_checks"]) == 2
    assert audit["benchmark_series"]

    validation = run_all_validation_experiments(original, seed=42)
    results = validation["results_df"]
    assert results["family"].nunique() == 5
    assert {"gap_masking", "annual_disaggregation", "census_loo"} <= set(results["experiment_type"])
    assert validation["empirical_residuals"]
    assert results["n_eval"].gt(0).all()

    candidate = build_candidate_dataset(original, validation, seed=42)
    candidate_df = candidate["candidate_df"]
    assert candidate_df.shape == original.shape
    assert candidate_df.columns.tolist() == original.columns.tolist()
    assert candidate["preservation_check"]["passed"] is True
    assert candidate["preservation_check"]["official_rows_count"] == 462
    assert candidate["metadata_df"].columns.tolist() == METADATA_COLUMNS
    assert not candidate["metadata_df"].empty
    assert not candidate["change_log_df"].empty
    assert candidate["physical_candidate"]["all_passed"] is True
    pd.testing.assert_frame_equal(original, original_snapshot)

    integrity_after = verify_original_dataset_immutability(PRODUCTION_CSV)
    assert integrity_before["immutable"] is True
    assert integrity_after["immutable"] is True
    assert integrity_after["actual_sha256"] == integrity_before["actual_sha256"]
