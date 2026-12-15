"""Tests automatisés pour l'audit, le registre d'indicateurs et la validation statistique."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.indicator_registry import (
    COMPOSITE_SEGMENTS,
    NATIONAL_BENCHMARK_SEGMENTS,
    extract_clean_indicator_frame,
    get_indicator_spec,
)
from src.statistical_validation import (
    audit_constant_and_quasi_constant,
    check_indicator_pair_validity,
    detect_broadcast_macro_columns,
    detect_reconstructed_seasonality,
    run_full_statistical_audit,
)

DATA_PATH = Path(__file__).resolve().parents[1] / "mobilite_casa_settat_final.csv"


@pytest.fixture(scope="module")
def real_df() -> pd.DataFrame:
    return pd.read_csv(DATA_PATH)


def test_real_dataset_integrity_and_audit(real_df: pd.DataFrame) -> None:
    audit = run_full_statistical_audit(real_df)
    assert audit["n_rows"] == 6724
    assert audit["n_cols"] == 48
    assert audit["full_duplicates"] == 0
    assert audit["key_duplicates"] == 0
    assert audit["unparseable_dates"] == 0
    assert audit["infinite_values_total"] == 0
    assert audit["year_min"] == 1960
    assert audit["year_max"] == 2026


def test_broadcast_macro_detection_and_native_isolation(real_df: pd.DataFrame) -> None:
    bm = detect_broadcast_macro_columns(real_df)
    assert not bm.empty
    ipc_row = bm[bm["Colonne"] == "IPC_Fuel" if "IPC_Fuel" in bm["Colonne"].values else bm["Colonne"] == "IPC_Carburants_Base2017"]
    assert not ipc_row.empty
    assert int(ipc_row["Lignes diffusées (hors natif)"].iloc[0]) > 0

    # Vérifie que extract_clean_indicator_frame lit uniquement le segment natif
    clean_ipc = extract_clean_indicator_frame(real_df, "ipc_fuel")
    assert set(clean_ipc["Segment"].unique()) == {"Contexte_Economique_IPC"}
    assert len(clean_ipc) <= 250


def test_double_counting_exclusion_tcsp_and_national(real_df: pd.DataFrame) -> None:
    clean_ridership = extract_clean_indicator_frame(real_df, "monthly_passengers", exclude_national=True, exclude_composite=True)
    assert not set(clean_ridership["Segment"].unique()).intersection(COMPOSITE_SEGMENTS)
    assert not set(clean_ridership["Segment"].unique()).intersection(NATIONAL_BENCHMARK_SEGMENTS)
    # Les zéros pré-ouverture doivent être exclus
    assert (clean_ridership["_value"] > 0).all()


def test_pair_compatibility_mechanical_dependency() -> None:
    rep = check_indicator_pair_validity("monthly_passengers", "daily_flow")
    assert rep.is_valid is True
    assert rep.mechanical_dependency is True
    assert len(rep.warnings) >= 1

    self_rep = check_indicator_pair_validity("saturation_rate", "saturation_rate")
    assert self_rep.is_valid is False


def test_constant_variable_detection(real_df: pd.DataFrame) -> None:
    const_df = audit_constant_and_quasi_constant(real_df)
    assert not const_df.empty
    assert "Temps_Trajet_Moyen_Min" in const_df["Variable"].values


def test_reconstructed_seasonality_flag(real_df: pd.DataFrame) -> None:
    ipc = real_df[real_df["Segment"] == "Contexte_Economique_IPC"]
    diag_ipc = detect_reconstructed_seasonality(ipc)
    assert diag_ipc["official_direct_pct"] == 100.0
    assert diag_ipc["has_reconstructed_seasonality"] is False

    tram = real_df[real_df["Segment"] == "Tramway_Casa"]
    diag_tram = detect_reconstructed_seasonality(tram)
    assert diag_tram["has_reconstructed_seasonality"] is True


def test_gdp_share_unit_documented() -> None:
    spec = get_indicator_spec("gdp_share_pct")
    assert spec.column == "PIB_Regional_MDH"
    assert spec.unit == "% du PIB national"


def test_audit_handles_bool_and_datetime_helper_columns(real_df: pd.DataFrame) -> None:
    df_with_helpers = real_df.copy()
    df_with_helpers["Date"] = pd.to_datetime(df_with_helpers["Date"], format="%Y-%m")
    df_with_helpers["Est_Benchmark_National"] = df_with_helpers["Segment"].isin(NATIONAL_BENCHMARK_SEGMENTS)
    audit = run_full_statistical_audit(df_with_helpers)
    assert audit["n_rows"] == 6724
    assert not audit["column_profile"].empty
