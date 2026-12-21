from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.reconstruction import comparison, pipeline, sensitivity


def test_full_pipeline_orchestrates_staging_outputs_without_touching_input(
    monkeypatch, tmp_path
) -> None:
    source_path = tmp_path / "input.csv"
    pd.DataFrame({"source_value": [1, 2]}).to_csv(source_path, index=False)
    original_bytes = source_path.read_bytes()
    output_dir = tmp_path / "staging"
    reports_dir = tmp_path / "reports"
    immutability_result = {
        "immutable": True,
        "expected_sha256": "a" * 64,
        "actual_sha256": "a" * 64,
    }

    monkeypatch.setattr(
        pipeline,
        "verify_original_dataset_immutability",
        lambda *_args, **_kwargs: dict(immutability_result),
    )
    monkeypatch.setattr(pipeline, "run_baseline_audit", lambda *_args: {"audit": "ok"})
    monkeypatch.setattr(
        pipeline,
        "write_baseline_audit_report",
        lambda _result, path: Path(path),
    )
    monkeypatch.setattr(
        pipeline,
        "run_all_validation_experiments",
        lambda *_args, **_kwargs: {"validation": "ok"},
    )
    monkeypatch.setattr(
        pipeline,
        "write_validation_report",
        lambda _result, report_path, csv_path: (Path(report_path), Path(csv_path)),
    )
    candidate_data = {
        "candidate_df": pd.DataFrame({"candidate_value": [3]}),
        "metadata_df": pd.DataFrame({"method": ["synthetic"]}),
        "change_log_df": pd.DataFrame({"change": ["one"]}),
    }
    monkeypatch.setattr(
        pipeline,
        "build_candidate_dataset",
        lambda *_args, **_kwargs: candidate_data,
    )
    monkeypatch.setattr(
        comparison,
        "compare_original_vs_candidate",
        lambda *_args, **_kwargs: {"comparison": "ok"},
    )
    monkeypatch.setattr(
        comparison,
        "write_comparison_report",
        lambda _result, path: Path(path),
    )
    monkeypatch.setattr(
        sensitivity,
        "run_statistical_sensitivity",
        lambda *_args, **_kwargs: {"sensitivity": "ok"},
    )
    monkeypatch.setattr(
        sensitivity,
        "write_sensitivity_report",
        lambda _result, path: Path(path),
    )

    result = pipeline.run_reconstruction_pipeline(
        original_csv=source_path,
        output_dir=output_dir,
        reports_dir=reports_dir,
        mode="full",
        seed=17,
    )

    assert result["audit"] == {"audit": "ok"}
    assert result["validation"] == {"validation": "ok"}
    assert result["candidate"] is candidate_data
    assert result["comparison"] == {"comparison": "ok"}
    assert result["sensitivity"] == {"sensitivity": "ok"}
    assert result["immutability_after"]["immutable"] is True
    assert (output_dir / "mobilite_casa_settat_candidate.csv").exists()
    assert (output_dir / "reconstruction_metadata.csv").exists()
    assert (output_dir / "reconstruction_change_log.csv").exists()
    assert source_path.read_bytes() == original_bytes
    assert output_dir.is_relative_to(tmp_path)
    assert reports_dir.is_relative_to(tmp_path)
