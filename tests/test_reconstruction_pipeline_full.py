"""
Tests d'intégration complets et isolés du pipeline de reconstruction historique
(`src/reconstruction/{pipeline,audit,validation,method_selection,comparison,sensitivity,provenance}.py`).

S'exécute exclusivement dans un dossier temporaire (`tmp_path`) sans jamais modifier
`mobilite_casa_settat_final.csv` ni les artefacts suivis dans `data/reconstruction/`.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.reconstruction.pipeline import run_reconstruction_pipeline
from src.reconstruction.provenance import (
    CONSOLIDATED_CSV_SHA256_LF,
    verify_original_dataset_immutability,
)

ROOT = Path(__file__).resolve().parent.parent
RAW_CSV = ROOT / "mobilite_casa_settat_final.csv"


def test_full_isolated_reconstruction_pipeline_preserves_invariants(tmp_path: Path) -> None:
    out_dir = tmp_path / "recon_data"
    rep_dir = tmp_path / "recon_reports"

    before = verify_original_dataset_immutability(RAW_CSV, CONSOLIDATED_CSV_SHA256_LF)
    assert before["immutable"] is True

    outputs = run_reconstruction_pipeline(
        original_csv=RAW_CSV,
        output_dir=out_dir,
        reports_dir=rep_dir,
        mode="full",
        seed=42,
    )

    after = verify_original_dataset_immutability(RAW_CSV, CONSOLIDATED_CSV_SHA256_LF)
    assert after["immutable"] is True
    assert outputs["immutability_after"]["immutable"] is True

    # Vérifier la reproduction exacte des 112 expériences de validation
    val_iso = pd.read_csv(out_dir / "reconstruction_validation_results.csv")
    val_repo = pd.read_csv(ROOT / "data" / "reconstruction" / "reconstruction_validation_results.csv")
    assert len(val_iso) == 112
    assert len(val_iso) == len(val_repo)
    pd.testing.assert_frame_equal(val_iso, val_repo, check_dtype=False, rtol=1e-6, atol=1e-6)

    # Vérifier les 462 observations officielles protégées & conformité physique
    cand_out = outputs["candidate"]
    assert cand_out["preservation_check"]["official_rows_count"] == 462
    assert cand_out["preservation_check"]["passed"] is True
    assert cand_out["physical_candidate"]["all_passed"] is True

    # Vérifier les métadonnées et le journal
    meta_df = cand_out["metadata_df"]
    assert len(meta_df) == 15929
    assert (meta_df["Calibration_Method"].astype(str).str.contains("non calibrable", case=False)).any()

    # Vérifier les rapports Markdown produits dans le dossier isolé
    for fname in (
        "RECONSTRUCTION_BASELINE_AUDIT.md",
        "RECONSTRUCTION_VALIDATION.md",
        "DATASET_COMPARISON.md",
        "STATISTICAL_SENSITIVITY_ANALYSIS.md",
    ):
        p = rep_dir / fname
        assert p.exists() and p.stat().st_size > 200

    # Vérifier validation démographique (PCHIP ~11,82 % vs Log-linéaire ~9,73 %)
    demo = val_iso[val_iso["family"] == "demographic"]
    by_m = demo.groupby("method")["mape_pct"].mean()
    assert float(by_m["pchip"]) == pytest.approx(11.82, abs=0.1)
    assert float(by_m["log_linear"]) == pytest.approx(9.73, abs=0.1)


def test_reconstruction_pipeline_audit_only_and_validate_only_modes(tmp_path: Path) -> None:
    out_a = run_reconstruction_pipeline(
        original_csv=RAW_CSV,
        output_dir=tmp_path / "a_data",
        reports_dir=tmp_path / "a_rep",
        mode="audit-only",
        seed=42,
    )
    assert "audit" in out_a and "candidate" not in out_a
    assert (tmp_path / "a_rep" / "RECONSTRUCTION_BASELINE_AUDIT.md").exists()

    # Rejet immédiat si SHA-256 non conforme
    with pytest.raises(RuntimeError, match="SHA-256"):
        run_reconstruction_pipeline(
            original_csv=RAW_CSV,
            output_dir=tmp_path / "bad_data",
            reports_dir=tmp_path / "bad_rep",
            mode="audit-only",
            expected_sha256="0" * 64,
        )
