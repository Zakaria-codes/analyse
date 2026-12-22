"""
Tests de non-régression complets sur les extrêmes globaux (min/max) et la détection
d'anomalies de Tukey (1,5 × IQR) — Mobility Insights Casablanca–Settat.

Couvre intégralement les 11 tests obligatoires + cas limites (vide, n=1, n=2, IQR=0,
valeurs négatives, dates non consécutives, 18 couples segment×année historiques,
concordance UI Page 01 / Page 06 / export CSV via AppTest et intégrité SHA-256).
"""

from __future__ import annotations

import hashlib
import html
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.descriptive_statistics import (
    analyze_extremes_and_tukey_anomalies,
    format_extremes_and_tukey_summary_fr,
)
from src.statistical_insights import (
    analyze_filtered_indicator_extremes,
    generate_automated_statistical_insights,
    insights_to_dataframe,
)
from ui.data_context import DATA_FILE, load_mobility_dataset
from ui.filters import apply_global_filters

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_RAW_SHA256_LF = "77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c"


@pytest.fixture(scope="module")
def full_df() -> pd.DataFrame:
    return load_mobility_dataset(str(DATA_FILE))


# =============================================================================
# TEST 1 — TRAMWAY 2025 (CAS REPRODUCTIBLE PRINCIPAL)
# =============================================================================


def test_01_tramway_2025_extremes_and_low_anomaly(full_df: pd.DataFrame) -> None:
    tram_2025 = apply_global_filters(full_df, year_range=(2025, 2025), modes=["Tramway de Casablanca"])
    assert len(tram_2025) == 12

    an = analyze_filtered_indicator_extremes(tram_2025, indicator_key="saturation_rate", year_range=(2025, 2025))
    assert an["n_valid"] == 12
    assert an["n_missing"] == 0
    assert an["n_structural_zeros"] == 0
    assert an["min"] == pytest.approx(47.0, abs=1e-6)
    assert an["global_min_records"][0]["date_iso"] == "2025-08"
    assert an["global_min_records"][0]["date_fr"] == "août 2025"
    assert an["max"] == pytest.approx(59.0, abs=1e-6)
    assert an["global_max_records"][0]["date_iso"] == "2025-12"
    assert an["global_max_records"][0]["date_fr"] == "décembre 2025"
    assert round(float(an["mean"]), 1) == 56.3
    assert an["median"] == pytest.approx(57.1, abs=1e-6)
    assert an["q1"] == pytest.approx(55.775, abs=1e-6)
    assert an["q3"] == pytest.approx(58.325, abs=1e-6)
    assert an["iqr"] == pytest.approx(2.55, abs=1e-6)
    assert an["std"] is not None and an["std"] > 0

    # Anomalie basse uniquement (août 2025 = 47 %), aucune anomalie haute
    assert an["tukey_applicable"] is True
    assert an["tukey_status"] == "LOW_ONLY"
    assert an["n_low_anomalies"] == 1
    assert an["n_high_anomalies"] == 0
    assert an["low_anomalies"][0]["value"] == pytest.approx(47.0, abs=1e-6)
    assert an["low_anomalies"][0]["date_iso"] == "2025-08"
    assert an["anomalies_never_auto_removed"] is True
    assert len(an["classified_df"]) == 12

    # Texte automatique : 56,3 % moyenne, 47 % min en août 2025, 59 % max en décembre 2025, JAMAIS 47 % en maximum
    insights = generate_automated_statistical_insights(tram_2025, year_range=(2025, 2025))
    sat_ins = [i for i in insights if "saturation" in i.indicator.lower()]
    assert len(sat_ins) == 1
    txt = sat_ins[0].finding_fr
    assert "56,3 %" in txt
    assert "minimum global est de 47 % en août 2025" in txt
    assert "maximum global est de 59 % en décembre 2025" in txt
    assert "valeur atypique basse" in txt
    assert "Maximum observé : 47" not in txt
    assert "maximum global est de 47" not in txt.lower()
    # Indication explicite de fiabilité (100 % estimée/modélisée)
    assert "estimée/reconstruite" in sat_ins[0].reliability_note.lower()
    assert "jamais supprimées automatiquement" in sat_ins[0].reliability_note.lower()


# =============================================================================
# TESTS 2, 3, 4 — ANOMALIE BASSE SEULE, HAUTE SEULE, ET LES DEUX SIMULTANÉMENT
# =============================================================================


def test_02_series_with_low_anomaly_only() -> None:
    df = pd.DataFrame(
        {
            "_date": pd.date_range("2025-01-01", periods=10, freq="MS"),
            "_value": [60.0, 61.0, 62.0, 60.5, 61.5, 20.0, 62.5, 61.0, 63.0, 60.0],
        }
    )
    an = analyze_extremes_and_tukey_anomalies(df, unit="%")
    assert an["min"] == pytest.approx(20.0)
    assert an["max"] == pytest.approx(63.0)
    assert an["tukey_status"] == "LOW_ONLY"
    assert an["n_low_anomalies"] == 1
    assert an["n_high_anomalies"] == 0
    assert an["low_anomalies"][0]["value"] == pytest.approx(20.0)

    msg = format_extremes_and_tukey_summary_fr(an, subject_label="L'indicateur")["finding_fr"]
    assert "minimum global est de 20 % en juin 2025" in msg
    assert "maximum global est de 63 % en septembre 2025" in msg
    assert "1 valeur atypique basse" in msg
    assert "sans valeur atypique haute" in msg


def test_03_series_with_high_anomaly_only() -> None:
    df = pd.DataFrame(
        {
            "_date": pd.date_range("2025-01-01", periods=10, freq="MS"),
            "_value": [50.0, 51.0, 52.0, 50.5, 51.5, 95.0, 52.5, 51.0, 52.0, 50.0],
        }
    )
    an = analyze_extremes_and_tukey_anomalies(df, unit="%")
    assert an["min"] == pytest.approx(50.0)
    assert an["max"] == pytest.approx(95.0)
    assert an["tukey_status"] == "HIGH_ONLY"
    assert an["n_low_anomalies"] == 0
    assert an["n_high_anomalies"] == 1
    assert an["high_anomalies"][0]["value"] == pytest.approx(95.0)

    msg = format_extremes_and_tukey_summary_fr(an, subject_label="L'indicateur")["finding_fr"]
    assert "maximum global est de 95 % en juin 2025" in msg
    assert "1 valeur atypique haute" in msg
    assert "sans valeur atypique basse" in msg


def test_04_series_with_multiple_low_and_high_anomalies_and_negatives() -> None:
    df = pd.DataFrame(
        {
            "_date": pd.date_range("2024-01-01", periods=14, freq="MS"),
            "_value": [-25.0, -18.0, 10.0, 11.0, 10.5, 11.5, 12.0, 10.2, 11.8, 10.8, 11.2, 10.9, 45.0, 52.0],
        }
    )
    an = analyze_extremes_and_tukey_anomalies(df, unit="%")
    assert an["has_negative_values"] is True
    assert an["min"] == pytest.approx(-25.0)
    assert an["max"] == pytest.approx(52.0)
    assert an["tukey_status"] == "BOTH_LOW_AND_HIGH"
    assert an["n_low_anomalies"] == 2
    assert an["n_high_anomalies"] == 2
    assert an["n_total_anomalies"] == 4
    assert [r["value"] for r in an["low_anomalies"]] == [-25.0, -18.0]
    assert [r["value"] for r in an["high_anomalies"]] == [52.0, 45.0]
    assert len(an["classified_df"]) == 14  # Jamais supprimées

    msg = format_extremes_and_tukey_summary_fr(an, subject_label="La variation")["finding_fr"]
    assert "-25 %" in msg
    assert "52 %" in msg
    assert "2 basses" in msg
    assert "2 hautes" in msg


# =============================================================================
# TESTS 5, 6, 7 — CONSTANTE / IQR=0, VALEURS MANQUANTES, EXTREMA EX AEQUO, LACUNES
# =============================================================================


def test_05_constant_series_and_zero_iqr_and_small_samples() -> None:
    # 5a. Série constante
    df_const = pd.DataFrame({"_date": pd.date_range("2025-01-01", periods=12, freq="MS"), "_value": [42.0] * 12})
    an_c = analyze_extremes_and_tukey_anomalies(df_const, unit="%")
    assert an_c["is_constant"] is True
    assert an_c["min"] == 42.0 and an_c["max"] == 42.0 and an_c["iqr"] == 0.0 and an_c["std"] == 0.0
    assert an_c["tukey_applicable"] is False
    assert an_c["tukey_status"] == "CONSTANT_SERIES"
    assert an_c["n_total_anomalies"] == 0
    msg_c = format_extremes_and_tukey_summary_fr(an_c)["finding_fr"]
    assert "constante" in msg_c.lower() and "42 %" in msg_c

    # 5b. Non constante mais IQR = 0 (Q1 == Q3)
    df_ziqr = pd.DataFrame({"_date": pd.date_range("2025-01-01", periods=8, freq="MS"), "_value": [50.0, 50.0, 50.0, 50.0, 50.0, 50.0, 50.0, 85.0]})
    an_z = analyze_extremes_and_tukey_anomalies(df_ziqr, unit="%")
    assert an_z["is_constant"] is False
    assert an_z["iqr"] == 0.0
    assert an_z["min"] == 50.0 and an_z["max"] == 85.0
    assert an_z["tukey_applicable"] is False
    assert an_z["tukey_status"] == "ZERO_IQR"

    # 5c. Vide, n=1, n=2
    an_empty = analyze_extremes_and_tukey_anomalies(pd.DataFrame({"_value": []}), unit="%")
    assert an_empty["n_valid"] == 0 and an_empty["tukey_status"] == "EMPTY"

    an_n1 = analyze_extremes_and_tukey_anomalies(pd.DataFrame({"_date": [pd.Timestamp("2025-08-01")], "_value": [47.0]}), unit="%")
    assert an_n1["n_valid"] == 1 and an_n1["std"] is None and an_n1["tukey_status"] == "SINGLE_OBSERVATION"

    an_n2 = analyze_extremes_and_tukey_anomalies(
        pd.DataFrame({"_date": [pd.Timestamp("2025-08-01"), pd.Timestamp("2025-12-01")], "_value": [47.0, 59.0]}), unit="%"
    )
    assert an_n2["n_valid"] == 2 and an_n2["min"] == 47.0 and an_n2["max"] == 59.0 and an_n2["tukey_status"] == "INSUFFICIENT_SAMPLE"


def test_06_series_with_missing_values_and_non_consecutive_dates() -> None:
    df = pd.DataFrame(
        {
            "_date": pd.to_datetime(["2025-01-01", "2025-02-01", "2025-05-01", "2025-06-01", "2025-07-01", "2025-08-01", "2025-09-01"]),
            "_value": [55.0, np.nan, 56.0, 57.0, 56.5, np.inf, 58.0],
        }
    )
    an = analyze_extremes_and_tukey_anomalies(df, unit="%")
    assert an["n_valid"] == 5
    assert an["n_missing"] == 2  # NaN + inf comptés comme manquants, jamais remplacés par 0
    assert an["min"] == pytest.approx(55.0)
    assert an["max"] == pytest.approx(58.0)
    assert an["dates_consecutive"] is False
    assert an["n_calendar_gaps"] >= 2
    assert int(an["classified_df"]["Est_Manquante"].sum()) == 2

    msg = format_extremes_and_tukey_summary_fr(an)["finding_fr"]
    assert "Dates non consécutives" in msg
    assert "2 valeurs manquantes" in msg


def test_07_series_with_multiple_identical_extrema() -> None:
    df = pd.DataFrame(
        {
            "_date": pd.date_range("2025-01-01", periods=8, freq="MS"),
            "_value": [40.0, 55.0, 40.0, 56.0, 70.0, 57.0, 70.0, 55.0],
        }
    )
    an = analyze_extremes_and_tukey_anomalies(df, unit="%")
    assert an["min"] == pytest.approx(40.0)
    assert an["max"] == pytest.approx(70.0)
    assert an["n_min_ties"] == 2
    assert an["n_max_ties"] == 2
    assert [r["date_iso"] for r in an["global_min_records"]] == ["2025-01", "2025-03"]
    assert [r["date_iso"] for r in an["global_max_records"]] == ["2025-05", "2025-07"]

    msg = format_extremes_and_tukey_summary_fr(an)["finding_fr"]
    assert "ex æquo sur 2 observations" in msg
    assert "janvier 2025, mars 2025" in msg
    assert "mai 2025, juillet 2025" in msg


# =============================================================================
# TESTS 8, 9, 10 — FILTRES ANNÉE UNIQUE, MOIS UNIQUE, PRÉ-OUVERTURE + 18 COUPLES HISTORIQUES
# =============================================================================


def test_08_single_year_filtered_all_18_historically_inverted_cases(full_df: pd.DataFrame) -> None:
    """Vérifie qu'aucun couple segment × année n'inverse jamais minimum et maximum global."""
    checked = 0
    for seg in ("Tramway_Casa", "Busway_Casa", "TNR_Casa_Settat"):
        yrs = sorted(full_df.loc[full_df["Segment"] == seg, "Annee"].dropna().astype(int).unique())
        for yr in yrs:
            sub = full_df[(full_df["Segment"] == seg) & (full_df["Annee"] == yr)]
            an = analyze_filtered_indicator_extremes(sub, indicator_key="saturation_rate", year_range=(yr, yr))
            if an["n_valid"] >= 2:
                checked += 1
                assert an["min"] <= an["max"]
                insights = generate_automated_statistical_insights(sub, year_range=(yr, yr))
                sat_ins = [i for i in insights if "saturation" in i.indicator.lower()]
                assert len(sat_ins) == 1
                assert "Maximum observé :" not in sat_ins[0].finding_fr
                # Si uniquement anomalie(s) basse(s), la valeur atypique basse ne doit jamais être décrite comme maximum global
                if an["tukey_status"] == "LOW_ONLY":
                    assert an["low_anomalies"][0]["value"] < an["max"]
                    assert "sans valeur atypique haute" in sat_ins[0].finding_fr
    assert checked >= 18


def test_09_single_month_filtered_selection(full_df: pd.DataFrame) -> None:
    sub_1m = apply_global_filters(full_df, year_range=(2025, 2025), modes=["Tramway de Casablanca"], months=[8])
    assert len(sub_1m) == 1
    an = analyze_filtered_indicator_extremes(sub_1m, indicator_key="saturation_rate", year_range=(2025, 2025), months=[8])
    assert an["n_valid"] == 1
    assert an["min"] == pytest.approx(47.0)
    assert an["max"] == pytest.approx(47.0)
    assert an["std"] is None
    assert an["tukey_applicable"] is False
    assert an["tukey_status"] == "SINGLE_OBSERVATION"

    insights = generate_automated_statistical_insights(sub_1m, year_range=(2025, 2025), months=[8])
    assert len(insights) == 1
    assert "47 %" in insights[0].finding_fr
    assert "août 2025" in insights[0].finding_fr
    assert "non applicables (n = 1)" in insights[0].finding_fr


def test_10_pre_opening_period_structural_zeros_preserved_and_excluded(full_df: pd.DataFrame) -> None:
    bw_2021 = apply_global_filters(full_df, year_range=(2021, 2021), modes=["Busway de Casablanca"])
    assert len(bw_2021) == 12
    an = analyze_filtered_indicator_extremes(bw_2021, indicator_key="saturation_rate", year_range=(2021, 2021))
    assert an["n_valid"] == 0
    assert an["n_structural_zeros"] == 12
    assert an["min"] is None and an["max"] is None
    assert an["tukey_applicable"] is False
    assert an["tukey_status"] == "PRE_OPENING_ONLY"
    assert int(an["classified_df"]["Est_Zero_Structurel"].sum()) == 12

    insights = generate_automated_statistical_insights(bw_2021, year_range=(2021, 2021))
    assert len(insights) == 1
    assert "pré-ouverture" in insights[0].finding_fr.lower()
    assert "12 lignes enregistrées" in insights[0].finding_fr
    assert "estimée/reconstruite" not in insights[0].reliability_note.lower()


# =============================================================================
# TEST 11 — CONCORDANCE UI STREAMLIT (PAGE 01 + PAGE 06), EXPORT CSV & INTÉGRITÉ BRUTE
# =============================================================================


def test_11_ui_text_and_export_concordance_page01_and_page06_tramway_2025(full_df: pd.DataFrame) -> None:
    tram_2025 = apply_global_filters(full_df, year_range=(2025, 2025), modes=["Tramway de Casablanca"])

    # 1. Page 01 (Synthèse & Recommandations) via AppTest
    at = AppTest.from_file(str(ROOT / "pages" / "strategic_dashboard.py"), default_timeout=35)
    at.session_state["_mi_full_df"] = full_df
    at.session_state["_mi_filtered_df"] = tram_2025
    at.run()
    assert not at.exception
    html_p01 = " ".join(str(el.value) for el in at.get("html"))

    # Carte KPI 3 : Saturation moyenne = 56.3 % avec Min 47 % · Max 59 %
    assert "Saturation moyenne" in html_p01
    assert "56.3" in html_p01
    assert "Min 47 % · Max 59 %" in html_p01
    # Recommandation & Constat automatique strictement alignés
    assert "56,3 %" in html_p01
    assert "minimum global est de 47 % en août 2025" in html_p01
    assert "maximum global est de 59 % en décembre 2025" in html_p01
    assert "1 valeur atypique basse" in html_p01
    assert "Maximum observé : 47" not in html_p01
    # Zéro fuite de segment externe
    assert "Busway" not in html_p01
    assert "TNR" not in html_p01

    # 2. Page 06 (Analyse statistique — Module 1) via AppTest sur saturation Tramway 2025
    at6 = AppTest.from_file(str(ROOT / "pages" / "statistical_intelligence.py"), default_timeout=35)
    at6.session_state["_mi_full_df"] = full_df
    at6.session_state["_mi_filtered_df"] = full_df
    at6.session_state["stat_main_indicator"] = "saturation_rate"
    at6.session_state["stat_rel_mode"] = "all_observations"
    at6.session_state["stat_segments"] = ["Tramway_Casa"]
    at6.session_state["stat_year_range"] = (2025, 2025)
    at6.run()
    assert not at6.exception
    html_p06 = html.unescape(" ".join(str(el.value) for el in at6.get("html")))
    assert "Extrêmes globaux & anomalies Tukey" in html_p06
    assert "minimum global est de 47 % en août 2025" in html_p06
    assert "maximum global est de 59 % en décembre 2025" in html_p06
    assert "1 valeur atypique basse" in html_p06

    # 3. Concordance avec l'export CSV des constats statistiques
    exp_df = insights_to_dataframe(generate_automated_statistical_insights(tram_2025, year_range=(2025, 2025)))
    assert not exp_df.empty
    sat_row = exp_df[exp_df["Indicateur"] == "Taux de saturation (%)"].iloc[0]
    assert "56,3 %" in sat_row["Constat statistique"]
    assert "47 % en août 2025" in sat_row["Constat statistique"]
    assert "59 % en décembre 2025" in sat_row["Constat statistique"]
    assert sat_row["Périmètre"] == "Tramway de Casablanca"

    # 4. Intégrité stricte du CSV brut original
    raw_bytes = DATA_FILE.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw_bytes).hexdigest() == EXPECTED_RAW_SHA256_LF
