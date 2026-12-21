"""Tests for strict dataset schema, date parsing and invalid-row quarantine."""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import pytest

from ui import data_context
from ui.data_context import validate_mobility_dataframe


def _minimal_frame(dates: list[str]) -> pd.DataFrame:
    n = len(dates)
    return pd.DataFrame(
        {
            "Date": dates,
            "Annee": [2020] * n,
            "Segment": [f"Segment_{i}" for i in range(n)],
            "Zone": [f"Zone_{i}" for i in range(n)],
            "Statut_Donnee": ["Interpolee"] * n,
            "Voyageurs_Mois": [10.0] * n,
            "Usagers_ou_Vehicules_Jour_Estime": [20.0] * n,
        }
    )


def test_validate_dataframe_parses_mixed_dates_without_inference_warning() -> None:
    frame = _minimal_frame(["2020-01", "2020-02-15", "15/03/2020", "date-invalide"])

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        validated, report = validate_mobility_dataframe(frame)

    assert len(validated) == 3
    assert validated["Date"].notna().all()
    assert validated["Date"].dt.month.tolist() == [1, 2, 3]
    assert report["quarantined_invalid_date"] == 1
    assert not any("Could not infer format" in str(w.message) for w in caught)


def test_validate_dataframe_quarantines_infinite_and_overflow_numeric_values() -> None:
    frame = _minimal_frame(["2020-01", "2020-02", "2020-03"])
    frame["Voyageurs_Mois"] = [100.0, np.inf, 1e16]

    validated, report = validate_mobility_dataframe(frame)

    assert len(validated) == 3
    assert validated["Voyageurs_Mois"].iloc[0] == 100.0
    assert validated["Voyageurs_Mois"].iloc[1:].isna().all()
    assert report["non_finite_numeric_cells"] == 1
    assert report["overflow_numeric_cells"] == 1


def test_validate_dataframe_rejects_missing_required_columns_and_duplicate_keys() -> None:
    missing = _minimal_frame(["2020-01"]).drop(columns=["Zone"])
    with pytest.raises(ValueError, match="Schéma CSV invalide"):
        validate_mobility_dataframe(missing)

    duplicate = _minimal_frame(["2020-01", "2020-01"])
    duplicate.loc[1, "Segment"] = duplicate.loc[0, "Segment"]
    duplicate.loc[1, "Zone"] = duplicate.loc[0, "Zone"]
    with pytest.raises(ValueError, match="Clés composites"):
        validate_mobility_dataframe(duplicate)


def test_load_mobility_dataset_enriches_schema_and_tracks_file_content(tmp_path) -> None:
    csv_path = tmp_path / "mobility.csv"
    frame = _minimal_frame(["2020-01"])
    frame["Trimestre"] = ["T1"]
    frame["Mode_Transport"] = ["tramway"]
    frame.drop(columns=["Statut_Donnee"]).to_csv(csv_path, index=False)
    with pytest.raises(ValueError, match="Statut_Donnee"):
        data_context.load_mobility_dataset(str(csv_path))

    frame.to_csv(csv_path, index=False)
    loaded = data_context.load_mobility_dataset(str(csv_path))

    assert loaded["Date"].iloc[0] == pd.Timestamp("2020-01-01")
    assert loaded["Mois"].tolist() == [1]
    assert loaded["Trimestre"].tolist() == [1]
    assert loaded["Mode"].tolist() == ["Segment_0"]
    assert loaded["Famille"].tolist() == ["Autres séries"]
    assert loaded["Mode_Transport_Label"].tolist() == ["Tramway"]
    assert loaded.attrs["validation_report"]["raw_rows"] == 1
    assert loaded.attrs["content_fingerprint"] == data_context._file_content_fingerprint(csv_path)

    previous_fingerprint = loaded.attrs["content_fingerprint"]
    frame.loc[0, "Voyageurs_Mois"] = 11.0
    frame.to_csv(csv_path, index=False)
    assert data_context._file_content_fingerprint(csv_path) != previous_fingerprint
    assert data_context.load_mobility_dataset(str(csv_path))["Voyageurs_Mois"].iloc[0] == 11.0


def test_support_dataset_loaders_handle_missing_and_existing_files(tmp_path) -> None:
    absent = tmp_path / "absent.csv"
    assert data_context.load_reconstruction_metadata(absent).empty
    assert data_context.load_reconstruction_validation_results(absent).empty
    assert data_context.load_reconstruction_change_log(absent).empty

    metadata_path = tmp_path / "metadata.csv"
    validation_path = tmp_path / "validation.csv"
    change_log_path = tmp_path / "change_log.csv"
    for path in (metadata_path, validation_path, change_log_path):
        pd.DataFrame({"value": [1, 2]}).to_csv(path, index=False)
    assert data_context.load_reconstruction_metadata(metadata_path)["value"].tolist() == [1, 2]
    assert data_context.load_reconstruction_validation_results(validation_path)["value"].tolist() == [1, 2]
    assert data_context.load_reconstruction_change_log(change_log_path)["value"].tolist() == [1, 2]
    assert len(data_context.get_official_sources_df()) == len(data_context.OFFICIAL_SOURCES_RECORDS)


def test_effective_reconstruction_methods_join_without_overwriting_source(monkeypatch) -> None:
    metadata = pd.DataFrame(
        {
            "Date": ["2020-01-01", "2020-01-15"],
            "Segment": ["Tramway_Casa", "Tramway_Casa"],
            "Zone": ["Casablanca", "Casablanca"],
            "Indicator": ["monthly_passengers", "daily_flow"],
            "Reconstruction_Method": ["denton", "kalman"],
        }
    )
    monkeypatch.setattr(data_context, "load_reconstruction_metadata", lambda: metadata)
    frame = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2020-01-01", "2020-02-01"]),
            "Segment": ["Tramway_Casa", "Tramway_Casa"],
            "Zone": ["Casablanca", "Casablanca"],
            "Methode_Estimation": ["original-method", "original-fallback"],
        }
    )

    result = data_context.attach_effective_reconstruction_methods(frame)

    assert result["Methode_Estimation"].tolist() == ["original-method", "original-fallback"]
    assert result["Methode_Effective_Cellule"].tolist() == [
        "monthly_passengers: denton | daily_flow: kalman",
        "original-fallback",
    ]


def test_empty_dataset_validation_and_missing_reconstruction_metadata(monkeypatch, tmp_path) -> None:
    empty = pd.DataFrame(columns=data_context.REQUIRED_COLUMNS)
    validated, report = validate_mobility_dataframe(empty)
    assert validated.empty
    assert report["warnings"] == ["Le fichier CSV ne contient aucune ligne d'observation."]
    assert data_context._file_content_fingerprint(tmp_path / "not-created.csv") == "missing"

    source = pd.DataFrame(
        {
            "Date": ["2020-01-01"],
            "Segment": ["Tramway_Casa"],
            "Zone": ["Casablanca"],
            "Methode_Estimation": ["original"],
        }
    )
    monkeypatch.setattr(data_context, "load_reconstruction_metadata", pd.DataFrame)
    result = data_context.attach_effective_reconstruction_methods(source)
    assert result["Methode_Effective_Cellule"].tolist() == ["original"]
