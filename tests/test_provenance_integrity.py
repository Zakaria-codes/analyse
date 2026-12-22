"""
Suite de non-régression exhaustive — Gouvernance de la provenance (zéros structurels pré-ouverture
& vérification primaire versionnée HCP RGPH 2024 + cohérence interface/export).

Couvre :
  1. Zéros structurels pré-ouverture (6 conditions cumulatives au niveau cellule) :
     - 0 valeur positive classée `ZERO_STRUCTUREL_PRE_OUVERTURE` sur les 48 colonnes
     - 49 lignes pré-ouverture exactes (11 Tramway + 38 Busway) et 490 cellules opérationnelles
     - Conservation des vrais zéros post-ouverture (ex. décès = 0 Nouaceur 2016 + cas synthétique)
     - Conservation des NaN, des valeurs économiques/démographiques avant ouverture, des statuts
       interpolés et des valeurs négatives (jamais transformées en zéros)
     - Garde stricte `KPI_Estimes` (n'hérite jamais d'un statut officiel)
  2. Vérification primaire stricte HCP RGPH 2024 (8 conditions cumulatives par cellule) :
     - Référentiel versionné `data/primary_sources/hcp/` (manifeste + CSV + SHA-256)
     - 18 cellules brutes vérifiées (9 Population_Totale + 9 Nombre_Menages)
     - 9 populations urbaines officielles intégrées uniquement en couche dérivée (2024-09, 0 extrapolation)
       + 9 taux d'urbanisation calculés (`CALCULEE_SUR_REELLES`)
     - Concordance exacte des 9 territoires et des totaux régionaux (7 688 967 / 2 021 032 / 5 633 748 / 73,27 %)
     - Tests de falsification (+1 habitant, +1 ménage, source erronée, date erronée, territoire erroné, NaN)
     - Correspondance exacte Interface Page 08 ↔ Export analytique & Export brut intact (6 724 × 48, SHA-256 LF)
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.derived_layer import (
    apply_derived_analytical_layer,
    build_analytical_export_df,
    build_raw_export_df,
)
from src.indicator_registry import extract_clean_indicator_frame
from src.provenance import (
    OPERATIONAL_STRUCTURAL_ZERO_COLUMNS,
    PRIMARY_VERIFIED_RGPH2024_ZONES,
    PROVENANCE_LABELS_FR,
    build_row_primary_verification_columns,
    classify_cell_provenance_detailed,
    classify_row_provenance_detailed,
    compute_dataset_cell_provenance_summary,
    compute_provenance_breakdown,
    is_cell_pre_service_structural_zero,
    is_pre_service_structural_zero_mask,
    load_rgph2024_manifest,
    load_rgph2024_primary_reference,
    verify_cells_against_primary_reference,
    verify_rgph2024_dataset_table,
)
from src.reconstruction.provenance import CONSOLIDATED_CSV_SHA256_LF
from ui.data_context import (
    DATA_FILE,
    RGPH2024_MANIFEST_FILE,
    RGPH2024_REFERENCE_FILE,
    load_mobility_dataset,
)

ROOT = Path(__file__).resolve().parent.parent

EXPECTED_HCP_SHA256 = "7e9d3d402cc2fd0d9c4fc941c4f23c6a5e5ddcbefbba80b7540267f8e2728dca"

EXPECTED_RGPH_PROVINCES: dict[str, tuple[int, int, int, float]] = {
    "Préfecture de Casablanca": (3_218_036, 909_829, 3_218_036, 100.00),
    "Préfecture de Mohammadia": (514_057, 137_265, 397_315, 77.29),
    "Province d'El Jadida": (914_367, 221_678, 376_148, 41.14),
    "Province de Nouaceur": (672_324, 183_539, 572_840, 85.20),
    "Province de Médiouna": (345_787, 88_190, 173_968, 50.31),
    "Province de Benslimane": (279_517, 69_353, 152_178, 54.44),
    "Province de Berrechid": (640_657, 160_957, 405_860, 63.35),
    "Province de Settat": (652_292, 148_224, 247_089, 37.88),
    "Province de Sidi Bennour": (451_930, 101_997, 90_314, 19.98),
}


@pytest.fixture(scope="module")
def raw_df() -> pd.DataFrame:
    return pd.read_csv(DATA_FILE, encoding="utf-8-sig", low_memory=False)


@pytest.fixture(scope="module")
def derived_df() -> pd.DataFrame:
    return load_mobility_dataset(str(DATA_FILE))


# =============================================================================
# PARTIE 1 : ZÉROS STRUCTURELS PRÉ-OUVERTURE (CORRECTION DES 227 CELLULES)
# =============================================================================


def test_zero_positive_values_classified_as_structural_zero_across_all_columns(
    raw_df: pd.DataFrame,
    derived_df: pd.DataFrame,
) -> None:
    """Aucune valeur positive (ni négative, ni NaN) ne doit jamais recevoir ZERO_STRUCTUREL_PRE_OUVERTURE."""
    assert len(PROVENANCE_LABELS_FR) == 9

    for frame in (raw_df, derived_df):
        for col in raw_df.columns:
            cats = classify_cell_provenance_detailed(frame, col)
            zmask = cats == "ZERO_STRUCTUREL_PRE_OUVERTURE"
            if zmask.any():
                assert col in OPERATIONAL_STRUCTURAL_ZERO_COLUMNS, f"Colonne non opérationnelle classée zéro structurel : {col}"
                nums = pd.to_numeric(frame.loc[zmask, col], errors="coerce")
                assert nums.notna().all(), f"Valeur NaN classée zéro structurel dans {col}"
                assert (nums == 0.0).all(), f"Valeur non nulle classée zéro structurel dans {col}"
                assert not (nums > 0).any(), f"Valeur positive classée zéro structurel dans {col}"
                assert not (nums < 0).any(), f"Valeur négative classée zéro structurel dans {col}"

    raw_summary = compute_dataset_cell_provenance_summary(raw_df)
    der_summary = compute_dataset_cell_provenance_summary(derived_df)
    assert raw_summary["positive_cells_as_structural_zero_n"] == 0
    assert der_summary["positive_cells_as_structural_zero_n"] == 0
    assert raw_summary["structural_zero_cells_n"] == 490
    assert der_summary["structural_zero_cells_n"] == 490


def test_exact_49_pre_opening_rows_11_tramway_38_busway(raw_df: pd.DataFrame, derived_df: pd.DataFrame) -> None:
    """Exactement 49 lignes pré-ouverture : 11 Tramway (2012-01..11) + 38 Busway (2021-01..2024-02)."""
    for frame in (raw_df, derived_df):
        pre_mask = is_pre_service_structural_zero_mask(frame)
        assert int(pre_mask.sum()) == 49
        assert int(pre_mask[frame["Segment"] == "Tramway_Casa"].sum()) == 11
        assert int(pre_mask[frame["Segment"] == "Busway_Casa"].sum()) == 38
        other_segs = pre_mask & (~frame["Segment"].isin(["Tramway_Casa", "Busway_Casa"]))
        assert int(other_segs.sum()) == 0


def test_broadcast_demographic_and_economic_provenance_preserved_before_opening(raw_df: pd.DataFrame) -> None:
    """Les 227 cellules positives diffusées sur les 49 lignes pré-ouverture conservent leur vraie provenance."""
    pre_mask = is_pre_service_structural_zero_mask(raw_df)

    # Population_Totale : 49 valeurs positives -> INTERPOLEE (0 zéro structurel)
    pop_pre = classify_cell_provenance_detailed(raw_df, "Population_Totale")[pre_mask]
    assert int((pop_pre == "ZERO_STRUCTUREL_PRE_OUVERTURE").sum()) == 0
    assert int((pop_pre == "INTERPOLEE").sum()) == 49

    # IPC_Transport & IPC_Carburants : 38 valeurs positives (Busway 2021–2024) + 11 NaN (Tramway 2012)
    for ipc_col in ("IPC_Transport_Base2017", "IPC_Carburants_Base2017"):
        ipc_pre = classify_cell_provenance_detailed(raw_df, ipc_col)[pre_mask]
        assert int((ipc_pre == "ZERO_STRUCTUREL_PRE_OUVERTURE").sum()) == 0
        assert int((ipc_pre == "OFFICIELLE_DECLAREE_SANS_DOCUMENT").sum()) == 38
        assert int((ipc_pre == "NON_APPLICABLE").sum()) == 11

    # PIB_Regional_MDH : 26 valeurs positives + 23 NaN
    pib_pre = classify_cell_provenance_detailed(raw_df, "PIB_Regional_MDH")[pre_mask]
    assert int((pib_pre == "ZERO_STRUCTUREL_PRE_OUVERTURE").sum()) == 0
    assert int((pib_pre == "BILAN_ANNUEL_DESAGREGE").sum()) == 26
    assert int((pib_pre == "NON_APPLICABLE").sum()) == 23

    # Taux_Activite_Pct & Taux_Chomage_Pct : 38 valeurs positives + 11 NaN
    for eco_col in ("Taux_Activite_Pct", "Taux_Chomage_Pct"):
        eco_pre = classify_cell_provenance_detailed(raw_df, eco_col)[pre_mask]
        assert int((eco_pre == "ZERO_STRUCTUREL_PRE_OUVERTURE").sum()) == 0
        assert int((eco_pre == "BILAN_ANNUEL_DESAGREGE").sum()) == 38
        assert int((eco_pre == "NON_APPLICABLE").sum()) == 11


def test_true_post_opening_zeros_and_missing_and_negative_values_preserved(
    raw_df: pd.DataFrame,
    derived_df: pd.DataFrame,
) -> None:
    """Conservation des vrais zéros post-ouverture, des NaN, des statuts interpolés et des valeurs négatives."""
    # 1. Vrais zéros post-ouverture réels : mois sans décès routier (Nouaceur 2016)
    noua_zeros = raw_df[
        (raw_df["Segment"] == "Securite_Routiere")
        & (raw_df["Zone"].str.contains("Nouaceur", na=False))
        & (raw_df["Annee"] == 2016)
        & (pd.to_numeric(raw_df["Nombre_Deces"], errors="coerce") == 0)
    ]
    assert len(noua_zeros) >= 10
    dec_cats = classify_cell_provenance_detailed(noua_zeros, "Nombre_Deces")
    assert not (dec_cats == "ZERO_STRUCTUREL_PRE_OUVERTURE").any()
    assert not is_cell_pre_service_structural_zero(noua_zeros, "Nombre_Deces").any()

    # 2. Vrai zéro opérationnel synthétique APRÈS ouverture (Busway 2024-06 == 0.0) : préservé !
    synth = derived_df[(derived_df["Segment"] == "Busway_Casa") & (derived_df["Annee"] == 2024)].copy()
    june_idx = synth[synth["Mois"] == 6].index[0]
    feb_idx = synth[synth["Mois"] == 2].index[0]
    synth.at[june_idx, "Voyageurs_Mois"] = 0.0
    synth_cats = classify_cell_provenance_detailed(synth, "Voyageurs_Mois")
    assert synth_cats.at[feb_idx] == "ZERO_STRUCTUREL_PRE_OUVERTURE"
    assert synth_cats.at[june_idx] != "ZERO_STRUCTUREL_PRE_OUVERTURE"
    extracted = extract_clean_indicator_frame(synth, "monthly_passengers", segments=["Busway_Casa"])
    assert pd.Timestamp("2024-02-01") not in set(extracted["_date"])
    assert pd.Timestamp("2024-06-01") in set(extracted["_date"])
    assert float(extracted.loc[extracted["_date"] == pd.Timestamp("2024-06-01"), "_value"].iloc[0]) == 0.0

    # 3. Valeurs manquantes (NaN) sur ligne pré-ouverture ne deviennent jamais ZERO_STRUCTUREL_PRE_OUVERTURE
    synth_na = synth.copy()
    synth_na.at[feb_idx, "Voyageurs_Mois"] = np.nan
    na_cats = classify_cell_provenance_detailed(synth_na, "Voyageurs_Mois")
    assert na_cats.at[feb_idx] == "INDISPONIBLE"

    # 4. Valeurs négatives jamais transformées en zéros et jamais ZERO_STRUCTUREL_PRE_OUVERTURE
    synth_neg = synth.copy()
    synth_neg.at[feb_idx, "Voyageurs_Mois"] = -5.0
    neg_cats = classify_cell_provenance_detailed(synth_neg, "Voyageurs_Mois")
    assert neg_cats.at[feb_idx] != "ZERO_STRUCTUREL_PRE_OUVERTURE"
    assert not bool(is_cell_pre_service_structural_zero(synth_neg, "Voyageurs_Mois").at[feb_idx])
    assert float(synth_neg.at[feb_idx, "Voyageurs_Mois"]) == -5.0

    # 5. Variations négatives réelles conservées sans reclassement pré-ouverture
    var_neg = raw_df[pd.to_numeric(raw_df["Variation_Mensuelle_Pct"], errors="coerce") < 0]
    assert len(var_neg) > 100
    var_cats = classify_cell_provenance_detailed(var_neg, "Variation_Mensuelle_Pct")
    assert not (var_cats == "ZERO_STRUCTUREL_PRE_OUVERTURE").any()

    # 6. Statut INTERPOLEE conservé sur séries intercensitaires démographiques
    demo_interp = raw_df[(raw_df["Segment"] == "Contexte_Demographique") & (raw_df["Statut_Donnee"] == "Interpolee")]
    assert len(demo_interp) == 2538
    assert (classify_cell_provenance_detailed(demo_interp, "Population_Totale") == "INTERPOLEE").all()


def test_kpi_estimes_never_inherits_official_status(raw_df: pd.DataFrame) -> None:
    """Aucune cellule listée dans KPI_Estimes ne peut recevoir de statut officiel ou primaire vérifié."""
    # Cas réel : Tramway 2012-12 Temps_Trajet_Moyen_Min
    tt_cats = classify_cell_provenance_detailed(raw_df, "Temps_Trajet_Moyen_Min")
    dec12_idx = raw_df[(raw_df["Segment"] == "Tramway_Casa") & (raw_df["Date"] == "2012-12")].index[0]
    assert tt_cats.at[dec12_idx] == "MODELISEE"

    # Cas synthétique : si Population_Totale sur RGPH 2024 est listée dans KPI_Estimes -> perd statut officiel
    tampered = raw_df.copy()
    casa_idx = tampered[
        (tampered["Segment"] == "Contexte_Demographique")
        & (tampered["Zone"] == "Préfecture de Casablanca")
        & (tampered["Date"] == "2024-09")
    ].index[0]
    tampered.at[casa_idx, "KPI_Estimes"] = "Population_Totale"
    pop_cats = classify_cell_provenance_detailed(tampered, "Population_Totale")
    assert pop_cats.at[casa_idx] == "MODELISEE"
    ver_mask, _ = verify_cells_against_primary_reference(tampered, "Population_Totale")
    assert not bool(ver_mask.at[casa_idx])


# =============================================================================
# PARTIE 2 : RÉFÉRENTIEL PRIMAIRE HCP RGPH 2024, COUCHE DÉRIVÉE & EXPORT/UI
# =============================================================================


def test_rgph2024_versioned_manifest_and_reference_files() -> None:
    """Le référentiel primaire versionné HCP RGPH 2024 est complet et porte l'empreinte SHA-256 attendue."""
    assert RGPH2024_MANIFEST_FILE.exists()
    assert RGPH2024_REFERENCE_FILE.exists()

    manifest = load_rgph2024_manifest()
    assert manifest["organisme"] == "Haut-Commissariat au Plan (HCP) du Maroc"
    assert manifest["url_exacte"] == "https://www.hcp.ma/file/242341"
    assert manifest["feuille_excel"] == "Population_légale"
    assert manifest["sha256_classeur"] == EXPECTED_HCP_SHA256
    ind_map = {item["indicateur"]: item for item in manifest["indicateurs"]}
    assert ind_map["Population_Totale"]["total_regional_officiel"] == 7_688_967
    assert ind_map["Nombre_Menages"]["total_regional_officiel"] == 2_021_032
    assert ind_map["Population_Urbaine"]["total_regional_officiel"] == 5_633_748
    assert ind_map["Taux_Urbanisation_Pct"]["taux_regional_calcule_pct"] == pytest.approx(73.27, abs=0.01)
    assert len(manifest["territoires"]) == 9

    ref = load_rgph2024_primary_reference()
    assert len(ref) == 27
    assert set(ref["Zone"].unique()) == set(PRIMARY_VERIFIED_RGPH2024_ZONES)
    assert set(ref["Indicateur"].unique()) == {"Population_Totale", "Nombre_Menages", "Population_Urbaine"}
    assert (ref["Document_SHA256"] == EXPECTED_HCP_SHA256).all()


def test_rgph2024_18_raw_cells_9_territories_and_regional_totals(
    raw_df: pd.DataFrame,
    derived_df: pd.DataFrame,
) -> None:
    """Vérification des 18 cellules brutes, des 9 territoires, des totaux régionaux et des 9 populations urbaines dérivées."""
    # 1. CSV brut : exactement 18 cellules primaires vérifiées (9 Population_Totale + 9 Nombre_Menages), 0 urbaine
    raw_summary = compute_dataset_cell_provenance_summary(raw_df)
    assert raw_summary["rows_with_verified_cells"] == 9
    assert raw_summary["verified_cells_n"] == 18
    assert raw_summary["verified_cells_by_column"] == {"Population_Totale": 9, "Nombre_Menages": 9}

    # 2. Couche dérivée : 27 cellules primaires vérifiées (+9 Population_Urbaine) + 9 taux calculés
    der_summary = compute_dataset_cell_provenance_summary(derived_df)
    assert der_summary["rows_with_verified_cells"] == 9
    assert der_summary["verified_cells_n"] == 27
    assert der_summary["verified_cells_by_column"] == {
        "Population_Totale": 9,
        "Population_Urbaine": 9,
        "Nombre_Menages": 9,
    }
    assert der_summary["calculated_cells_n"] == raw_summary["calculated_cells_n"] + 9

    # 3. Concordance exacte des 9 territoires & distinction Population_Urbaine (officielle) vs Taux (calculé)
    rgph_der = derived_df[
        (derived_df["Segment"] == "Contexte_Demographique")
        & (derived_df["Date"] == pd.Timestamp("2024-09-01"))
    ].copy()
    assert len(rgph_der) == 9
    assert set(rgph_der["Zone"]) == set(EXPECTED_RGPH_PROVINCES.keys())

    pop_cat = classify_cell_provenance_detailed(rgph_der, "Population_Totale")
    men_cat = classify_cell_provenance_detailed(rgph_der, "Nombre_Menages")
    urb_cat = classify_cell_provenance_detailed(rgph_der, "Population_Urbaine")
    tx_cat = classify_cell_provenance_detailed(rgph_der, "Taux_Urbanisation_Pct")

    assert (pop_cat == "OFFICIELLE_PRIMAIRE_VERIFIEE").all()
    assert (men_cat == "OFFICIELLE_PRIMAIRE_VERIFIEE").all()
    assert (urb_cat == "OFFICIELLE_PRIMAIRE_VERIFIEE").all()
    assert (tx_cat == "CALCULEE_SUR_REELLES").all()

    for _, row in rgph_der.iterrows():
        exp_pop, exp_men, exp_urb, exp_tx = EXPECTED_RGPH_PROVINCES[row["Zone"]]
        assert int(round(float(row["Population_Totale"]))) == exp_pop
        assert int(round(float(row["Nombre_Menages"]))) == exp_men
        assert int(round(float(row["Population_Urbaine"]))) == exp_urb
        assert float(row["Taux_Urbanisation_Pct"]) == pytest.approx(exp_tx, abs=0.01)
        assert pd.isna(row["Population_Urbaine_Source"])
        assert pd.isna(row["Taux_Urbanisation_Pct_Source"])
        assert bool(row["RGPH2024_Urban_Derived_Flag"]) is True

    # 4. Totaux régionaux exacts
    assert int(round(float(rgph_der["Population_Totale"].sum()))) == 7_688_967
    assert int(round(float(rgph_der["Nombre_Menages"].sum()))) == 2_021_032
    assert int(round(float(rgph_der["Population_Urbaine"].sum()))) == 5_633_748
    reg_rate = round(100.0 * float(rgph_der["Population_Urbaine"].sum()) / float(rgph_der["Population_Totale"].sum()), 2)
    assert reg_rate == pytest.approx(73.27, abs=0.01)

    # 5. ZÉRO extrapolation aux autres mois (ex. 2024-08, 2024-10, 2024-11, 2024-12)
    other_2024 = derived_df[
        (derived_df["Segment"] == "Contexte_Demographique")
        & (derived_df["Annee"] == 2024)
        & (derived_df["Mois"] != 9)
    ]
    assert not other_2024.empty
    assert not bool(other_2024["RGPH2024_Urban_Derived_Flag"].any())
    assert other_2024["Population_Urbaine"].isna().all()

    # 6. Table de vérification complète : 40/40 CONFORME
    ver_tbl = verify_rgph2024_dataset_table(raw_df, derived_df)
    assert len(ver_tbl) == 40
    assert (ver_tbl["Conformite"] == "CONFORME").all()


def test_rgph2024_tampering_retires_primary_verified_status(derived_df: pd.DataFrame) -> None:
    """Toute modification artificielle (+1 hab., +1 ménage, source, date, territoire, NaN) retire le statut vérifié."""
    base = derived_df[
        (derived_df["Segment"] == "Contexte_Demographique")
        & (derived_df["Date"] == pd.Timestamp("2024-09-01"))
    ].copy()
    casa_idx = base[base["Zone"] == "Préfecture de Casablanca"].index[0]

    # 1. +1 habitant sur Casablanca -> Population_Totale perd OFFICIELLE_PRIMAIRE_VERIFIEE (+ taux perd CALCULEE_SUR_REELLES)
    t_pop = base.copy()
    t_pop.at[casa_idx, "Population_Totale"] = float(t_pop.at[casa_idx, "Population_Totale"]) + 1.0
    assert classify_cell_provenance_detailed(t_pop, "Population_Totale").at[casa_idx] == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"
    assert classify_cell_provenance_detailed(t_pop, "Taux_Urbanisation_Pct").at[casa_idx] != "CALCULEE_SUR_REELLES"
    row_info_pop = build_row_primary_verification_columns(t_pop)
    assert "Population_Totale" not in str(row_info_pop.at[casa_idx, "Champs_Verifies_Primaire"])
    assert "Nombre_Menages" in str(row_info_pop.at[casa_idx, "Champs_Verifies_Primaire"])

    # 2. +1 ménage sur Casablanca -> Nombre_Menages perd OFFICIELLE_PRIMAIRE_VERIFIEE
    t_men = base.copy()
    t_men.at[casa_idx, "Nombre_Menages"] = float(t_men.at[casa_idx, "Nombre_Menages"]) + 1.0
    assert classify_cell_provenance_detailed(t_men, "Nombre_Menages").at[casa_idx] == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"
    assert classify_cell_provenance_detailed(t_men, "Population_Totale").at[casa_idx] == "OFFICIELLE_PRIMAIRE_VERIFIEE"

    # 3. Source documentaire incorrecte -> toutes les cellules de la ligne perdent OFFICIELLE_PRIMAIRE_VERIFIEE
    t_src = base.copy()
    t_src.at[casa_idx, "Source_Reference"] = "Source Non Documentée"
    assert classify_cell_provenance_detailed(t_src, "Population_Totale").at[casa_idx] == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"
    assert classify_cell_provenance_detailed(t_src, "Nombre_Menages").at[casa_idx] == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"
    assert classify_cell_provenance_detailed(t_src, "Population_Urbaine").at[casa_idx] == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"
    assert classify_row_provenance_detailed(t_src).at[casa_idx] == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"

    # 4. Date incorrecte (2024-08) -> perd OFFICIELLE_PRIMAIRE_VERIFIEE
    t_date = base.copy()
    t_date.at[casa_idx, "Date"] = pd.Timestamp("2024-08-01")
    assert classify_cell_provenance_detailed(t_date, "Population_Totale").at[casa_idx] == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"
    assert classify_row_provenance_detailed(t_date).at[casa_idx] == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"

    # 5. Territoire incorrect -> perd OFFICIELLE_PRIMAIRE_VERIFIEE
    t_zone = base.copy()
    t_zone.at[casa_idx, "Zone"] = "Province Inconnue"
    assert classify_cell_provenance_detailed(t_zone, "Population_Totale").at[casa_idx] == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"
    assert classify_row_provenance_detailed(t_zone).at[casa_idx] == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"

    # 6. Valeur manquante (NaN) -> devient INDISPONIBLE (jamais vérifiée)
    t_na = base.copy()
    t_na.at[casa_idx, "Population_Totale"] = np.nan
    assert classify_cell_provenance_detailed(t_na, "Population_Totale").at[casa_idx] == "INDISPONIBLE"

    # 7. Contrôle strict des métadonnées de preuve (Organisme, Unité, Version, SHA-256)
    ref_ok = load_rgph2024_primary_reference()
    for bad_col, bad_val in (
        ("Organisme", ""),
        ("Unite", "milliers"),
        ("Proof_Version", ""),
        ("Document_SHA256", "too_short"),
    ):
        bad_ref = ref_ok.copy()
        bad_ref[bad_col] = bad_val
        ver_m, _ = verify_cells_against_primary_reference(base, "Population_Totale", reference_df=bad_ref)
        assert not bool(ver_m.any()), f"Référence corrompue ({bad_col}={bad_val!r}) ne doit jamais valider une cellule"


def test_sidebar_reliability_filter_and_page05_use_centralized_provenance(derived_df: pd.DataFrame) -> None:
    """Le filtre global de fiabilité (sidebar) et la Page 05 s'appuient sur la provenance centralisée."""
    from ui.data_context import PROVENANCE_FILTER_LABELS
    from ui.filters import apply_global_filters

    # 1. Filtrer sur 'Officielle vérifiée (document primaire HCP)' -> exactement les 9 lignes RGPH 2024
    lbl_ver = PROVENANCE_FILTER_LABELS["OFFICIELLE_PRIMAIRE_VERIFIEE"]
    ver_only = apply_global_filters(derived_df, statuses=[lbl_ver])
    assert len(ver_only) == 9
    assert set(ver_only["Zone"]) == set(PRIMARY_VERIFIED_RGPH2024_ZONES)
    assert (ver_only["Date"] == pd.Timestamp("2024-09-01")).all()

    # 2. Filtrer sur 'Zéro structurel pré-ouverture (hors service)' -> exactement les 49 lignes pré-ouverture
    lbl_pre = PROVENANCE_FILTER_LABELS["ZERO_STRUCTUREL_PRE_OUVERTURE"]
    pre_only = apply_global_filters(derived_df, statuses=[lbl_pre])
    assert len(pre_only) == 49
    assert int((pre_only["Segment"] == "Tramway_Casa").sum()) == 11
    assert int((pre_only["Segment"] == "Busway_Casa").sum()) == 38

    # 3. Page 05 (Contexte démographique & économique) affiche Population_Urbaine et Taux_Urbanisation_Pct sans erreur
    at5 = AppTest.from_file(str(ROOT / "pages" / "economic_context.py"), default_timeout=35)
    at5.session_state["_mi_full_df"] = derived_df
    at5.session_state["_mi_filtered_df"] = derived_df
    at5.run()
    assert not at5.exception
    at5.selectbox(key="p07_demo_select").set_value("Population urbaine").run()
    assert not at5.exception
    at5.selectbox(key="p07_demo_select").set_value("Taux d'urbanisation (%)").run()
    assert not at5.exception


def test_ui_page08_and_exports_100pct_coherent_on_rgph2024(derived_df: pd.DataFrame) -> None:
    """Cohérence stricte entre Page 08 (UI), Export analytique (CSV UTF-8 BOM) et Export brut (6 724 × 48)."""
    raw_exp = build_raw_export_df(derived_df)
    ana_exp = build_analytical_export_df(derived_df, include_effective_lineage=True, include_provenance=True)

    # Export brut : 6 724 × 48 strictement intact, Population_Urbaine RGPH 2024 restaurée à NaN
    assert raw_exp.shape == (6724, 48)
    raw_rgph = raw_exp[(raw_exp["Segment"] == "Contexte_Demographique") & (raw_exp["Date"] == "2024-09")]
    assert len(raw_rgph) == 9
    assert raw_rgph["Population_Urbaine"].isna().all()
    assert raw_rgph["Taux_Urbanisation_Pct"].isna().all()

    # Export analytique roundtrip UTF-8 BOM : 9 lignes RGPH 2024 alignées avec preuve primaire et champs vérifiés
    csv_bytes = ana_exp.to_csv(index=False).encode("utf-8-sig")
    reloaded = pd.read_csv(io.BytesIO(csv_bytes), encoding="utf-8-sig", low_memory=False)
    ana_rgph = reloaded[(reloaded["Segment"] == "Contexte_Demographique") & (reloaded["Date"] == "2024-09")]
    assert len(ana_rgph) == 9
    assert (
        ana_rgph["Provenance_Ligne"]
        == "Donnée officielle avec document primaire vérifié (cellules vérifiées : Population_Totale;Nombre_Menages;Population_Urbaine)"
    ).all()
    assert not ana_rgph["Provenance_Ligne"].str.contains("sans document primaire", case=False).any()
    assert (ana_rgph["Champs_Verifies_Primaire"] == "Population_Totale;Nombre_Menages;Population_Urbaine").all()
    assert ana_rgph["Reference_Preuve_Primaire"].str.contains("https://www.hcp.ma/file/242341", regex=False).all()
    assert ana_rgph["Reference_Preuve_Primaire"].str.contains("7e9d3d402cc2", regex=False).all()
    assert int(round(float(ana_rgph["Population_Urbaine"].sum()))) == 5_633_748

    # Aucune autre ligne ne doit revendiquer une preuve primaire RGPH 2024
    non_rgph = reloaded[~((reloaded["Segment"] == "Contexte_Demographique") & (reloaded["Date"] == "2024-09"))]
    assert non_rgph["Champs_Verifies_Primaire"].fillna("").eq("").all()

    # AppTest réel sur Page 08 : cohérence entre les compteurs UI et l'export
    pb_ui = compute_provenance_breakdown(derived_df)
    assert pb_ui["rows_with_verified_cells"] == 9
    assert pb_ui["verified_cells_n"] == 27

    at = AppTest.from_file(str(ROOT / "pages" / "data_explorer.py"), default_timeout=40)
    at.session_state["_mi_full_df"] = derived_df
    at.session_state["_mi_filtered_df"] = derived_df
    at.run()
    assert not at.exception
    rendered_html = " ".join(str(el.value) for el in at.get("html"))
    assert "9 ligne(s) (27 cell.)" in rendered_html or "27 cell." in rendered_html


def test_raw_csv_immutable_6724x48_and_sha256_preserved(raw_df: pd.DataFrame) -> None:
    """Le CSV brut de production conserve strictement 6 724 lignes, 48 colonnes et son empreinte SHA-256 LF."""
    assert raw_df.shape == (6724, 48)
    actual_sha = hashlib.sha256(DATA_FILE.read_bytes().replace(b"\r\n", b"\n")).hexdigest().lower()
    assert actual_sha == CONSOLIDATED_CSV_SHA256_LF
    # Vérifier aussi que apply_derived_analytical_layer ne mute pas le DataFrame d'entrée
    raw_copy = raw_df.copy()
    _, rep = apply_derived_analytical_layer(raw_copy)
    assert rep["rgph2024_urban_cells_integrated"] == 9
    assert rep["rgph2024_urbanization_rates_calculated"] == 9
    assert raw_copy.equals(raw_df)
