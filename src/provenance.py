"""
Système centralisé de gouvernance et de qualification de la provenance (ligne & cellule),
vérification primaire sur référentiel versionné (HCP RGPH 2024) et mise en service des réseaux
— Mobility Insights Casablanca–Settat.

Distingue explicitement :
  - La provenance au NIVEAU LIGNE (`classify_row_provenance_detailed`)
  - La provenance au NIVEAU CELLULE (`classify_cell_provenance_detailed`) selon les 9 catégories :
      1. OFFICIELLE_PRIMAIRE_VERIFIEE          — Donnée officielle avec document primaire vérifié
      2. OFFICIELLE_DECLAREE_SANS_DOCUMENT     — Donnée déclarée officielle sans document primaire disponible
      3. CALCULEE_SUR_REELLES                  — Donnée calculée à partir de valeurs réelles
      4. BILAN_ANNUEL_DESAGREGE                — Donnée issue d'un bilan annuel désagrégé
      5. INTERPOLEE                            — Donnée interpolée
      6. MODELISEE                             — Donnée modélisée
      7. ZERO_STRUCTUREL_PRE_OUVERTURE         — Zéro structurel avant ouverture
      8. INDISPONIBLE                          — Donnée indisponible
      9. NON_APPLICABLE                        — Donnée non applicable

Garanties scientifiques strictes :
  1. `ZERO_STRUCTUREL_PRE_OUVERTURE` n'est appliqué au niveau cellule QUE si les 6 conditions
     cumulatives sont réunies (réseau daté, date < ouverture, indicateur opérationnel d'exploitation,
     applicabilité au segment, valeur numérique finie strictement égale à 0,0 — jamais > 0, < 0 ou NaN).
     Aucune variable démographique, économique ou macroéconomique diffusée (Population, IPC, PIB,
     Chômage, Activité) ne reçoit jamais le statut `ZERO_STRUCTUREL_PRE_OUVERTURE`.
  2. `OFFICIELLE_PRIMAIRE_VERIFIEE` exige une concordance stricte par cellule contre le référentiel
     primaire versionné (`data/primary_sources/hcp/rgph_2024_reference.csv` & `rgph_2024_manifest.json`) :
     organisme, source documentaire, territoire, période, indicateur, unité, valeur exacte et version
     de preuve. Toute modification artificielle (+1 habitant/ménage), date ou source erronée retire
     automatiquement le statut vérifié.
  3. Aucune cellule listée dans `KPI_Estimes` n'hérite jamais d'un statut officiel.
  4. Les vrais zéros observés après ouverture (ex. mois sans décès routier) sont strictement préservés.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
PRIMARY_HCP_DIR = ROOT_DIR / "data" / "primary_sources" / "hcp"
RGPH2024_REFERENCE_FILE = PRIMARY_HCP_DIR / "rgph_2024_reference.csv"
RGPH2024_MANIFEST_FILE = PRIMARY_HCP_DIR / "rgph_2024_manifest.json"

# ── 9 catégories explicites de provenance ────────────────────────────────────
PROVENANCE_LABELS_FR: dict[str, str] = {
    "OFFICIELLE_PRIMAIRE_VERIFIEE": "Donnée officielle avec document primaire vérifié",
    "OFFICIELLE_DECLAREE_SANS_DOCUMENT": "Donnée déclarée officielle sans document primaire disponible",
    "CALCULEE_SUR_REELLES": "Donnée calculée à partir de valeurs réelles",
    "BILAN_ANNUEL_DESAGREGE": "Donnée issue d'un bilan annuel désagrégé",
    "INTERPOLEE": "Donnée interpolée",
    "MODELISEE": "Donnée modélisée",
    "ZERO_STRUCTUREL_PRE_OUVERTURE": "Zéro structurel avant ouverture",
    "INDISPONIBLE": "Donnée indisponible",
    "NON_APPLICABLE": "Donnée non applicable",
}

ROW_STATUS_TO_PROVENANCE: dict[str, str] = {
    "Reelle_Officielle": "OFFICIELLE_DECLAREE_SANS_DOCUMENT",
    "Calculee_Donnees_Reelles": "CALCULEE_SUR_REELLES",
    "Mixte_Reelle_Estimee": "BILAN_ANNUEL_DESAGREGE",
    "Interpolee": "INTERPOLEE",
    "Estimee_Modele": "MODELISEE",
}

# ── Dates documentées de mise en service commerciale ─────────────────────────
# Sources vérifiées : Casa Transports (T1 12 déc. 2012, BW1/BW2 1er mars 2024, T3/T4 23 sept. 2024),
# ADM (A3 2001, A31 27 nov. 2025).
SERVICE_OPENING_DATES: dict[str, pd.Timestamp] = {
    "Tramway_Casa": pd.Timestamp("2012-12-01"),
    "Busway_Casa": pd.Timestamp("2024-03-01"),
    "TCSP_Casa_Combine": pd.Timestamp("2024-03-01"),
    "Autoroute_A3_A31": pd.Timestamp("2001-01-01"),
}

SERVICE_MILESTONES_FR: dict[str, str] = {
    "Tramway_Casa": "T1 : 12 déc. 2012 · T2 : 24 janv. 2019 · T3 & T4 : 23 sept. 2024",
    "Busway_Casa": "BW1 & BW2 : 1er mars 2024",
    "TCSP_Casa_Combine": "Combinaison Tramway + Busway (à partir de mars 2024 ; consolidé 2025 dans le CSV)",
    "Autoroute_A3_A31": "A3 Casa–Settat : 2001 · A31 Tit Mellil–Berrechid : 27 nov. 2025",
}

# ── Liste centralisée et justifiée métier des indicateurs opérationnels ──────
# Seuls ces indicateurs d'exploitation réseau peuvent recevoir `ZERO_STRUCTUREL_PRE_OUVERTURE`
# (et uniquement sur les segments datés où ils s'appliquent et lorsque valeur == 0.0).
# Toutes les variables démographiques, économiques, macroéconomiques, de sécurité routière,
# de variations (%) et les métadonnées textuelles en sont explicitement EXCLUES.
_TCSP_DATED_SEGMENTS: frozenset[str] = frozenset({"Tramway_Casa", "Busway_Casa", "TCSP_Casa_Combine"})
_ALL_DATED_NETWORK_SEGMENTS: frozenset[str] = frozenset(SERVICE_OPENING_DATES.keys())

OPERATIONAL_STRUCTURAL_ZERO_INDICATORS: dict[str, frozenset[str]] = {
    "Voyageurs_Mois": _TCSP_DATED_SEGMENTS,
    "Usagers_ou_Vehicules_Jour_Estime": _ALL_DATED_NETWORK_SEGMENTS,
    "Indice_Frequentation_Base100": _ALL_DATED_NETWORK_SEGMENTS,
    "Taux_Saturation_Pct": _ALL_DATED_NETWORK_SEGMENTS,
    "Temps_Trajet_Moyen_Min": _ALL_DATED_NETWORK_SEGMENTS,
    "Tarif_Moyen_MAD": _TCSP_DATED_SEGMENTS,
    "Reseau_Km_Reel": _ALL_DATED_NETWORK_SEGMENTS,
    "Nombre_Lignes": _TCSP_DATED_SEGMENTS,
    "Nombre_Stations": _TCSP_DATED_SEGMENTS,
    "Nombre_Vehicules_Flotte": _TCSP_DATED_SEGMENTS,
    "Frequence_Passage_Heure": _TCSP_DATED_SEGMENTS,
    "Recettes_Transport_MDH": _TCSP_DATED_SEGMENTS,
}
OPERATIONAL_STRUCTURAL_ZERO_COLUMNS: frozenset[str] = frozenset(OPERATIONAL_STRUCTURAL_ZERO_INDICATORS.keys())

# Colonnes opérationnelles permettant de confirmer l'activité réelle d'un réseau de transport
_OPERATIONAL_ACTIVITY_COLS: tuple[str, ...] = (
    "Voyageurs_Mois",
    "Usagers_ou_Vehicules_Jour_Estime",
    "Taux_Saturation_Pct",
    "Nombre_Vehicules_Flotte",
    "Nombre_Taxis",
)

# Provenance intrinsèque des variables macro/démographiques diffusées (broadcast) sur d'autres segments
BROADCAST_MACRO_PROVENANCE: dict[str, str] = {
    "Population_Totale": "INTERPOLEE",
    "Population_Urbaine": "INTERPOLEE",
    "Taux_Urbanisation_Pct": "INTERPOLEE",
    "Nombre_Menages": "INTERPOLEE",
    "IPC_Transport_Base2017": "OFFICIELLE_DECLAREE_SANS_DOCUMENT",
    "IPC_Carburants_Base2017": "OFFICIELLE_DECLAREE_SANS_DOCUMENT",
    "PIB_Regional_MDH": "BILAN_ANNUEL_DESAGREGE",
    "Taux_Chomage_Pct": "BILAN_ANNUEL_DESAGREGE",
    "Taux_Activite_Pct": "BILAN_ANNUEL_DESAGREGE",
}
_BROADCAST_MACRO_COLS: frozenset[str] = frozenset(BROADCAST_MACRO_PROVENANCE.keys())

# Unités canoniques attendues pour la vérification primaire par indicateur
CANONICAL_PRIMARY_UNITS: dict[str, str] = {
    "Population_Totale": "habitants",
    "Nombre_Menages": "ménages",
    "Population_Urbaine": "habitants",
    "Taux_Urbanisation_Pct": "%",
}

# Colonnes analytiques/numériques du dataset (hors colonnes d'identification et de métadonnées)
DATA_INDICATOR_COLUMNS: tuple[str, ...] = (
    "Reseau_Km_Reel",
    "Usagers_ou_Vehicules_Jour_Estime",
    "Indice_Frequentation_Base100",
    "Temps_Trajet_Moyen_Min",
    "Taux_Saturation_Pct",
    "Tarif_Moyen_MAD",
    "Voyageurs_Mois",
    "Variation_Mensuelle_Pct",
    "Variation_Annuelle_Pct",
    "Nombre_Lignes",
    "Nombre_Stations",
    "Nombre_Vehicules_Flotte",
    "Routes_Revetues_Km",
    "Frequence_Passage_Heure",
    "Recettes_Transport_MDH",
    "IPC_Transport_Base2017",
    "IPC_Carburants_Base2017",
    "PIB_Regional_MDH",
    "Taux_Chomage_Pct",
    "Taux_Activite_Pct",
    "Population_Totale",
    "Population_Urbaine",
    "Taux_Urbanisation_Pct",
    "Nombre_Menages",
    "Parc_Automobile_Total",
    "Immatriculations_Nouvelles",
    "Nombre_Taxis",
    "Nombre_Accidents",
    "Nombre_Deces",
    "Nombre_Blesses_Graves",
    "Nombre_Blesses_Legers",
)

# Constantes rétro-compatibles (dérivées du référentiel HCP RGPH 2024)
PRIMARY_VERIFIED_RGPH2024_ZONES: frozenset[str] = frozenset(
    {
        "Préfecture de Casablanca",
        "Préfecture de Mohammadia",
        "Province d'El Jadida",
        "Province de Benslimane",
        "Province de Berrechid",
        "Province de Médiouna",
        "Province de Nouaceur",
        "Province de Settat",
        "Province de Sidi Bennour",
    }
)
PRIMARY_VERIFIED_RGPH2024_COLS: frozenset[str] = frozenset(
    {"Population_Totale", "Nombre_Menages", "Population_Urbaine"}
)


@lru_cache(maxsize=4)
def load_rgph2024_manifest(path_str: str | None = None) -> dict[str, Any]:
    """Charge le manifeste primaire versionné HCP RGPH 2024."""
    target = Path(path_str) if path_str else RGPH2024_MANIFEST_FILE
    if not target.exists():
        return {}
    return json.loads(target.read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def load_rgph2024_primary_reference(path_str: str | None = None) -> pd.DataFrame:
    """Charge la table de référence primaire vérifiée HCP RGPH 2024 (27 cellules : 9 territoires × 3 indicateurs)."""
    target = Path(path_str) if path_str else RGPH2024_REFERENCE_FILE
    if not target.exists():
        return pd.DataFrame()
    df = pd.read_csv(target, encoding="utf-8-sig")
    if "Valeur_Officielle" in df.columns:
        df["Valeur_Officielle"] = pd.to_numeric(df["Valeur_Officielle"], errors="coerce")
    return df


def _parse_flag_tokens(cell_value: Any) -> set[str]:
    if pd.isna(cell_value):
        return set()
    tokens = [tok.strip() for tok in str(cell_value).split(";") if tok.strip()]
    return {tok.split("(")[0].strip() for tok in tokens if tok.split("(")[0].strip()}


def _as_datetime_series(df: pd.DataFrame) -> pd.Series:
    if "Date" in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df["Date"]):
            return df["Date"]
        dt = pd.to_datetime(df["Date"].astype(str).str.strip(), format="%Y-%m", errors="coerce")
        if dt.isna().any():
            dt = dt.fillna(pd.to_datetime(df["Date"], errors="coerce"))
        return dt
    if "_date" in df.columns:
        return pd.to_datetime(df["_date"], errors="coerce")
    if {"Annee", "Mois"}.issubset(df.columns):
        return pd.to_datetime(
            dict(
                year=pd.to_numeric(df["Annee"], errors="coerce"),
                month=pd.to_numeric(df["Mois"], errors="coerce"),
                day=1,
            ),
            errors="coerce",
        )
    return pd.Series(pd.NaT, index=df.index)


def _is_valid_hcp_rgph_source(source_series: pd.Series, manifest: dict[str, Any]) -> pd.Series:
    """Vérifie que `Source_Reference` correspond bien à la source documentaire HCP RGPH autorisée."""
    accepted = [str(s).strip().lower() for s in manifest.get("source_reference_acceptee", []) if str(s).strip()]
    s_norm = source_series.fillna("").astype(str).str.strip().str.lower()
    if accepted:
        exact_hit = s_norm.isin(accepted)
    else:
        exact_hit = pd.Series(False, index=source_series.index, dtype=bool)
    pattern_hit = s_norm.str.contains("hcp", na=False) & s_norm.str.contains("rgph", na=False)
    return exact_hit | pattern_hit


def is_pre_service_structural_zero_mask(df: pd.DataFrame) -> pd.Series:
    """
    Identifie au NIVEAU LIGNE les observations correspondant à une période antérieure à la mise en
    service commerciale d'une infrastructure datée (ex. Tramway janv.–nov. 2012 : 11 lignes ;
    Busway janv. 2021–févr. 2024 : 38 lignes ; total = 49 lignes).

    Contraintes strictes :
      - Réseau présent dans `SERVICE_OPENING_DATES` et date strictement antérieure à l'ouverture ;
      - Activité opérationnelle (`Voyageurs_Mois`, `Usagers_ou_Vehicules_Jour_Estime`) strictement
        égale à `0.0` (jamais négative, jamais positive, jamais entièrement manquante).
    Ne marque JAMAIS un vrai zéro observé après ouverture (ex. mois sans décès routier).
    """
    if df is None or df.empty or "Segment" not in df.columns:
        return pd.Series(False, index=df.index if df is not None else [], dtype=bool)

    dates = _as_datetime_series(df)
    segs = df["Segment"].fillna("").astype(str).str.strip()
    mask = pd.Series(False, index=df.index, dtype=bool)

    voy = pd.to_numeric(df["Voyageurs_Mois"], errors="coerce") if "Voyageurs_Mois" in df.columns else pd.Series(np.nan, index=df.index)
    flux = (
        pd.to_numeric(df["Usagers_ou_Vehicules_Jour_Estime"], errors="coerce")
        if "Usagers_ou_Vehicules_Jour_Estime" in df.columns
        else pd.Series(np.nan, index=df.index)
    )
    # Strictement == 0.0 (aucune valeur négative ni positive n'est assimilée à un zéro structurel)
    voy_zero_or_na = voy.isna() | (np.isfinite(voy) & (voy == 0.0))
    flux_zero_or_na = flux.isna() | (np.isfinite(flux) & (flux == 0.0))
    has_operational_zero = (voy.notna() & (voy == 0.0)) | (flux.notna() & (flux == 0.0))
    zero_activity = voy_zero_or_na & flux_zero_or_na & has_operational_zero

    for seg_name, open_dt in SERVICE_OPENING_DATES.items():
        seg_mask = (segs == seg_name) & dates.notna() & (dates < open_dt) & zero_activity
        mask = mask | seg_mask

    return mask


def is_cell_pre_service_structural_zero(
    df: pd.DataFrame,
    column: str,
    native_segments: tuple[str, ...] | set[str] | frozenset[str] | None = None,
) -> pd.Series:
    """
    Détermine au NIVEAU CELLULE si une cellule est un véritable zéro structurel avant mise en service.

    Exige simultanément les 6 conditions obligatoires :
      1. `column` figure dans la liste centralisée `OPERATIONAL_STRUCTURAL_ZERO_INDICATORS` ;
      2. Le segment possède une date documentée dans `SERVICE_OPENING_DATES` ;
      3. `column` est applicable à ce segment (`seg in OPERATIONAL_STRUCTURAL_ZERO_INDICATORS[column]`
         et `seg in native_segments` si fourni) ;
      4. La date de l'observation précède strictement la date d'ouverture (`date < open_dt`) ;
      5. La valeur numérique de la cellule est finie et STRICTEMENT égale à `0.0` ;
      6. La valeur n'est ni manquante (`NaN`), ni positive (`> 0`), ni négative (`< 0`).
    """
    if df is None or df.empty:
        return pd.Series(dtype=bool)
    false_s = pd.Series(False, index=df.index, dtype=bool)
    if column not in OPERATIONAL_STRUCTURAL_ZERO_INDICATORS or column not in df.columns or "Segment" not in df.columns:
        return false_s

    eligible_segs = OPERATIONAL_STRUCTURAL_ZERO_INDICATORS[column]
    if native_segments:
        eligible_segs = eligible_segs & frozenset(native_segments)
    if not eligible_segs:
        return false_s

    segs = df["Segment"].fillna("").astype(str).str.strip()
    dates = _as_datetime_series(df)
    num_vals = pd.to_numeric(df[column], errors="coerce")
    strictly_zero = num_vals.notna() & np.isfinite(num_vals) & (num_vals == 0.0)

    mask = pd.Series(False, index=df.index, dtype=bool)
    for seg_name in eligible_segs:
        open_dt = SERVICE_OPENING_DATES.get(seg_name)
        if open_dt is None:
            continue
        seg_hit = (segs == seg_name) & dates.notna() & (dates < open_dt) & strictly_zero
        mask = mask | seg_hit

    return mask


def verify_cells_against_primary_reference(
    df: pd.DataFrame,
    column: str,
    reference_df: pd.DataFrame | None = None,
    manifest: dict[str, Any] | None = None,
    tolerance: float = 1e-6,
) -> tuple[pd.Series, pd.Series]:
    """
    Vérification primaire stricte par cellule contre le référentiel versionné (HCP RGPH 2024).

    Retourne `(verified_mask, proof_ref_series)` où `verified_mask` est True UNIQUEMENT si les
    8 conditions cumulatives sont satisfaites :
      1. Organisme identifié dans le référentiel et le manifeste ;
      2. Source documentaire (`Source_Reference`) cohérente avec la source officielle HCP RGPH ;
      3. Territoire (`Zone`) correspondant exactement au référentiel ;
      4. Période (`Date`) correspondant exactement (`2024-09`) ;
      5. Indicateur (`column`) correspondant exactement ;
      6. Unité compatible avec `CANONICAL_PRIMARY_UNITS` ;
      7. Valeur numérique finie exactement conforme à `Valeur_Officielle` (`|v - ref| <= tolerance`) ;
      8. Version de preuve (`Proof_Version`) et empreinte SHA-256 documentaire identifiables.
    """
    if df is None or df.empty:
        return pd.Series(dtype=bool), pd.Series(dtype=str)

    false_mask = pd.Series(False, index=df.index, dtype=bool)
    empty_ref = pd.Series("", index=df.index, dtype=str)

    if column not in df.columns:
        return false_mask, empty_ref

    ref_df = load_rgph2024_primary_reference() if reference_df is None else reference_df
    man = load_rgph2024_manifest() if manifest is None else manifest
    if ref_df is None or ref_df.empty:
        return false_mask, empty_ref

    sub_ref = ref_df[ref_df["Indicateur"] == column].copy()
    if sub_ref.empty:
        return false_mask, empty_ref

    # Vérifier la présence des métadonnées obligatoires de preuve (organisme, SHA-256, version, unité)
    expected_unit = CANONICAL_PRIMARY_UNITS.get(column, "")
    valid_ref_rows = sub_ref[
        sub_ref["Organisme"].fillna("").astype(str).str.strip().ne("")
        & sub_ref["URL_Officielle"].fillna("").astype(str).str.strip().ne("")
        & sub_ref["Document_SHA256"].fillna("").astype(str).str.strip().str.len().ge(32)
        & sub_ref["Proof_Version"].fillna("").astype(str).str.strip().ne("")
        & sub_ref["Valeur_Officielle"].notna()
        & (sub_ref["Unite"].fillna("").astype(str).str.strip() == expected_unit if expected_unit else True)
    ]
    if valid_ref_rows.empty:
        return false_mask, empty_ref

    lookup: dict[tuple[str, str, str], dict[str, Any]] = {}
    for _, r in valid_ref_rows.iterrows():
        key = (str(r["Segment"]).strip(), str(r["Zone"]).strip(), str(r["Periode"]).strip())
        lookup[key] = {
            "val": float(r["Valeur_Officielle"]),
            "cell": str(r["Cellule_Source"]).strip(),
            "sheet": str(r["Feuille_Excel"]).strip(),
            "sha": str(r["Document_SHA256"]).strip(),
            "ver": str(r["Proof_Version"]).strip(),
            "url": str(r["URL_Officielle"]).strip(),
        }

    segs = df["Segment"].fillna("").astype(str).str.strip() if "Segment" in df.columns else pd.Series("", index=df.index)
    zones = df["Zone"].fillna("").astype(str).str.strip() if "Zone" in df.columns else pd.Series("", index=df.index)
    dates = _as_datetime_series(df)
    ym_str = dates.dt.strftime("%Y-%m").fillna("")
    src_ok = (
        _is_valid_hcp_rgph_source(df["Source_Reference"], man)
        if "Source_Reference" in df.columns
        else pd.Series(False, index=df.index, dtype=bool)
    )
    row_status = (
        df["Statut_Donnee"].fillna("").astype(str).str.strip()
        if "Statut_Donnee" in df.columns
        else pd.Series("", index=df.index)
    )
    is_est = (
        df["KPI_Estimes"].map(lambda v: column in _parse_flag_tokens(v)).astype(bool)
        if "KPI_Estimes" in df.columns
        else pd.Series(False, index=df.index, dtype=bool)
    )
    num_vals = pd.to_numeric(df[column], errors="coerce")

    verified = pd.Series(False, index=df.index, dtype=bool)
    proof_refs = pd.Series("", index=df.index, dtype=str)

    # Itération ciblée uniquement sur les lignes candidates au référentiel (très rapide : <= 9 lignes)
    candidate_periods = {k[2] for k in lookup}
    candidate_segs = {k[0] for k in lookup}
    cand_idx = df.index[
        segs.isin(candidate_segs)
        & ym_str.isin(candidate_periods)
        & src_ok
        & (row_status == "Reelle_Officielle")
        & (~is_est)
    ]

    for idx in cand_idx:
        key = (segs.at[idx], zones.at[idx], ym_str.at[idx])
        ref_entry = lookup.get(key)
        if ref_entry is None:
            continue
        v = num_vals.at[idx]
        if pd.isna(v) or not np.isfinite(float(v)):
            continue
        if abs(float(v) - ref_entry["val"]) <= tolerance:
            verified.at[idx] = True
            proof_refs.at[idx] = (
                f"HCP RGPH 2024 ({ref_entry['url']}, {ref_entry['sheet']} {ref_entry['cell']}, "
                f"sha256:{ref_entry['sha'][:12]}, {ref_entry['ver']})"
            )

    return verified, proof_refs


def is_segment_operational_in_frame(df_seg: pd.DataFrame, segment: str) -> bool:
    """
    Vérifie si un segment de transport est réellement en service commercial sur la sélection fournie :
      1. Si une date documentée d'ouverture existe (`SERVICE_OPENING_DATES`), au moins une observation
         doit être postérieure ou égale à cette date ;
      2. Au moins un indicateur opérationnel pertinent doit être strictement positif (> 0)
         après cette date (les zéros structurels pré-ouverture ne comptent pas comme service actif).
    """
    if df_seg is None or df_seg.empty:
        return False

    work = df_seg.copy()
    open_dt = SERVICE_OPENING_DATES.get(str(segment).strip())
    if open_dt is not None:
        dates = _as_datetime_series(work)
        work = work[dates.notna() & (dates >= open_dt)]
        if work.empty:
            return False

    for col in _OPERATIONAL_ACTIVITY_COLS:
        if col in work.columns:
            vals = pd.to_numeric(work[col], errors="coerce")
            if (vals > 0).any():
                return True
    return False


def count_operational_networks(
    df: pd.DataFrame,
    transport_segments: set[str] | frozenset[str] | None = None,
    exclude_benchmarks: bool = True,
    exclude_composite: bool = True,
) -> dict[str, Any]:
    """
    Dénombre les réseaux réellement opérationnels sur la sélection filtrée (en excluant
    les réseaux uniquement présents par des zéros structurels pré-ouverture, ex. Busway en 2021).
    """
    from ui.data_context import NATIONAL_BENCHMARK_SEGMENTS, TRANSPORT_SEGMENTS

    allowed_segs = set(transport_segments if transport_segments is not None else TRANSPORT_SEGMENTS)
    if exclude_composite:
        allowed_segs.discard("TCSP_Casa_Combine")
    if exclude_benchmarks:
        allowed_segs -= set(NATIONAL_BENCHMARK_SEGMENTS)

    if df is None or df.empty or "Segment" not in df.columns:
        return {
            "n_operational": 0,
            "operational_segments": [],
            "pre_service_segments": [],
            "inactive_or_unmeasured_segments": [],
            "n_present_segments": 0,
        }

    sub = df[df["Segment"].isin(allowed_segs)].copy()
    if exclude_benchmarks and "Est_Benchmark_National" in sub.columns:
        sub = sub[~sub["Est_Benchmark_National"]]

    if sub.empty:
        return {
            "n_operational": 0,
            "operational_segments": [],
            "pre_service_segments": [],
            "inactive_or_unmeasured_segments": [],
            "n_present_segments": 0,
        }

    pre_mask = is_pre_service_structural_zero_mask(sub)
    operational: list[str] = []
    pre_only: list[str] = []
    inactive: list[str] = []

    for seg in sorted(sub["Segment"].dropna().astype(str).unique()):
        seg_df = sub[sub["Segment"] == seg]
        if is_segment_operational_in_frame(seg_df, seg):
            operational.append(seg)
        elif pre_mask.loc[seg_df.index].all():
            pre_only.append(seg)
        else:
            open_dt = SERVICE_OPENING_DATES.get(seg)
            dates = _as_datetime_series(seg_df)
            if open_dt is not None and dates.notna().all() and (dates < open_dt).all():
                pre_only.append(seg)
            else:
                inactive.append(seg)

    return {
        "n_operational": len(operational),
        "operational_segments": operational,
        "pre_service_segments": pre_only,
        "inactive_or_unmeasured_segments": inactive,
        "n_present_segments": len(operational) + len(pre_only) + len(inactive),
    }


def classify_cell_provenance_detailed(
    df: pd.DataFrame,
    column: str,
    native_segments: tuple[str, ...] | set[str] | frozenset[str] | None = None,
    reference_df: pd.DataFrame | None = None,
    manifest: dict[str, Any] | None = None,
) -> pd.Series:
    """
    Qualification centralisée au NIVEAU CELLULE selon les 9 catégories explicites.

    Ordre strict de résolution :
      1. Statut de base de la ligne (`Statut_Donnee`) sur les cellules renseignées ;
      2. Cellules nulles -> `NON_APPLICABLE` (hors segment natif) ou `INDISPONIBLE` (segment natif) ;
         Variables macro/démographiques diffusées en broadcast sur segment non natif -> provenance
         intrinsèque (`BROADCAST_MACRO_PROVENANCE`), préservée même sur les lignes pré-ouverture ;
      3. `ZERO_STRUCTUREL_PRE_OUVERTURE` appliqué UNIQUEMENT via `is_cell_pre_service_structural_zero`
         (6 conditions cumulatives : indicateur opérationnel, segment daté applicable, date < ouverture,
         valeur numérique finie strictement égale à 0.0) ;
      4. `KPI_Calcules` + taux d'urbanisation calculé RGPH 2024 en couche dérivée (`RGPH2024_Urban_Derived_Flag`)
         -> `CALCULEE_SUR_REELLES` ;
      5. `KPI_Estimes` -> une cellule estimée n'hérite JAMAIS d'un statut officiel ou calculé ;
      6. Vérification primaire stricte contre le référentiel HCP RGPH 2024 (`verify_cells_against_primary_reference`)
         -> `OFFICIELLE_PRIMAIRE_VERIFIEE` uniquement si les 8 conditions (dont valeur exacte) sont remplies.
    """
    if df is None or df.empty:
        return pd.Series(dtype=str)

    if column not in df.columns:
        return pd.Series("INDISPONIBLE", index=df.index, dtype=str)

    if native_segments is None:
        try:
            from src.indicator_registry import get_indicator_spec

            native_set = set(get_indicator_spec(column).native_segments)
        except KeyError:
            native_set = set()
    else:
        native_set = set(native_segments)

    segs = df["Segment"].fillna("").astype(str).str.strip() if "Segment" in df.columns else pd.Series("", index=df.index)
    row_status = (
        df["Statut_Donnee"].fillna("").astype(str).str.strip()
        if "Statut_Donnee" in df.columns
        else pd.Series("", index=df.index)
    )
    vals = df[column]
    is_null = vals.isna()

    result = pd.Series("INDISPONIBLE", index=df.index, dtype=str)

    # 1. Statut de base par ligne sur les cellules renseignées
    mapped = row_status.map(ROW_STATUS_TO_PROVENANCE).fillna("MODELISEE")
    result = result.where(is_null, mapped)

    # 2. Cellules nulles (Non applicable vs Indisponible) & provenance propre des variables diffusées (broadcast)
    if native_set:
        non_native = ~segs.isin(native_set)
        result = result.where(~(is_null & non_native), "NON_APPLICABLE")
        if column in BROADCAST_MACRO_PROVENANCE:
            bcast_non_null = (~is_null) & non_native
            result = result.where(~bcast_non_null, BROADCAST_MACRO_PROVENANCE[column])
    elif column in BROADCAST_MACRO_PROVENANCE:
        # Cas d'une colonne broadcast hors registre (ex. Population_Urbaine, Nombre_Menages)
        non_demo = segs != "Contexte_Demographique"
        non_ipc = segs != "Contexte_Economique_IPC"
        non_native = non_demo if column in ("Population_Totale", "Population_Urbaine", "Taux_Urbanisation_Pct", "Nombre_Menages") else non_ipc
        result = result.where(~(is_null & non_native), "NON_APPLICABLE")
        result = result.where(~((~is_null) & non_native), BROADCAST_MACRO_PROVENANCE[column])

    # 3. Zéros structurels pré-ouverture (STRICTEMENT 6 conditions cumulatives — zéro valeur >0, <0 ou NaN)
    cell_pre_zero = is_cell_pre_service_structural_zero(df, column, native_segments=native_set or None)
    if cell_pre_zero.any():
        result = result.where(~cell_pre_zero, "ZERO_STRUCTUREL_PRE_OUVERTURE")

    # 4. Vérification de `KPI_Calcules` et du taux d'urbanisation RGPH 2024 calculé en couche dérivée
    if "KPI_Calcules" in df.columns:
        is_calc = df["KPI_Calcules"].map(lambda v: column in _parse_flag_tokens(v)).astype(bool)
        is_direct = result == "OFFICIELLE_DECLAREE_SANS_DOCUMENT"
        result = result.where(~(is_direct & is_calc & (~is_null)), "CALCULEE_SUR_REELLES")

    if column == "Taux_Urbanisation_Pct" and "RGPH2024_Urban_Derived_Flag" in df.columns:
        rgph_urb_calc = df["RGPH2024_Urban_Derived_Flag"].fillna(False).astype(bool) & (~is_null)
        # Vérifier que Population_Totale et Population_Urbaine sur ces lignes sont bien vérifiées !
        if rgph_urb_calc.any():
            v_pop, _ = verify_cells_against_primary_reference(df, "Population_Totale", reference_df=reference_df, manifest=manifest)
            v_urb, _ = verify_cells_against_primary_reference(df, "Population_Urbaine", reference_df=reference_df, manifest=manifest)
            valid_calc = rgph_urb_calc & v_pop & v_urb
            result = result.where(~valid_calc, "CALCULEE_SUR_REELLES")

    # 5. Vérification stricte de `KPI_Estimes` (une cellule estimée n'hérite JAMAIS d'un statut officiel)
    if "KPI_Estimes" in df.columns:
        is_est = df["KPI_Estimes"].map(lambda v: column in _parse_flag_tokens(v)).astype(bool)
        is_off_or_calc = result.isin(["OFFICIELLE_DECLAREE_SANS_DOCUMENT", "OFFICIELLE_PRIMAIRE_VERIFIEE", "CALCULEE_SUR_REELLES"])
        result = result.where(~(is_off_or_calc & is_est & (~is_null)), "MODELISEE")

    # 6. Vérification primaire stricte par cellule contre le référentiel HCP RGPH 2024 (8 conditions dont valeur exacte)
    if column in PRIMARY_VERIFIED_RGPH2024_COLS:
        ver_mask, _ = verify_cells_against_primary_reference(df, column, reference_df=reference_df, manifest=manifest)
        # Ne jamais promouvoir une cellule qui serait dans KPI_Estimes
        if "KPI_Estimes" in df.columns:
            is_est = df["KPI_Estimes"].map(lambda v: column in _parse_flag_tokens(v)).astype(bool)
            ver_mask = ver_mask & (~is_est)
        result = result.where(~ver_mask, "OFFICIELLE_PRIMAIRE_VERIFIEE")

    return result


def build_row_primary_verification_columns(
    df: pd.DataFrame,
    reference_df: pd.DataFrame | None = None,
    manifest: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """
    Construit au niveau ligne les colonnes de traçabilité primaire sans jamais généraliser la
    vérification de 2 ou 3 cellules à l'ensemble des 48 colonnes :
      - `Has_Primary_Verified_Cells` (bool)
      - `Champs_Verifies_Primaire` (ex. "Population_Totale;Nombre_Menages;Population_Urbaine")
      - `Reference_Preuve_Primaire` (URL, feuille, cellules exactes, SHA-256 et version de preuve)
      - `Provenance_Ligne_Code` (code 9 catégories)
      - `Provenance_Ligne` (libellé français unifié UI & Export)
    """
    if df is None or df.empty:
        return pd.DataFrame(
            columns=[
                "Has_Primary_Verified_Cells",
                "Champs_Verifies_Primaire",
                "Reference_Preuve_Primaire",
                "Provenance_Ligne_Code",
                "Provenance_Ligne",
            ]
        )

    man = load_rgph2024_manifest() if manifest is None else manifest
    ref_df = load_rgph2024_primary_reference() if reference_df is None else reference_df

    verified_cols_per_idx: dict[Any, list[str]] = {}
    cell_coords_per_idx: dict[Any, list[str]] = {}
    url_str = str(man.get("url_exacte", "https://www.hcp.ma/file/242341"))
    sheet_str = str(man.get("feuille_excel", "Population_légale"))
    sha_short = str(man.get("sha256_classeur", ""))[:12]
    proof_ver = str(man.get("proof_version", "hcp-rgph2024-v1.0.0"))

    # Lookup des coordonnées exactes (D91, E91, D179...)
    coord_map: dict[tuple[str, str], str] = {}
    if ref_df is not None and not ref_df.empty:
        for _, r in ref_df.iterrows():
            coord_map[(str(r["Zone"]).strip(), str(r["Indicateur"]).strip())] = str(r["Cellule_Source"]).strip()

    for col in ("Population_Totale", "Nombre_Menages", "Population_Urbaine"):
        if col not in df.columns:
            continue
        ver_mask, _ = verify_cells_against_primary_reference(df, col, reference_df=ref_df, manifest=man)
        for idx in df.index[ver_mask]:
            verified_cols_per_idx.setdefault(idx, []).append(col)
            z_name = str(df.at[idx, "Zone"]).strip() if "Zone" in df.columns else ""
            c_coord = coord_map.get((z_name, col), "")
            if c_coord:
                cell_coords_per_idx.setdefault(idx, []).append(c_coord)

    row_status = (
        df["Statut_Donnee"].fillna("").astype(str).str.strip()
        if "Statut_Donnee" in df.columns
        else pd.Series("", index=df.index)
    )
    pre_mask = is_pre_service_structural_zero_mask(df)
    row_codes = row_status.map(ROW_STATUS_TO_PROVENANCE).fillna("MODELISEE")
    row_codes = row_codes.where(~pre_mask, "ZERO_STRUCTUREL_PRE_OUVERTURE")

    has_ver = pd.Series(False, index=df.index, dtype=bool)
    fields_s = pd.Series("", index=df.index, dtype=str)
    refs_s = pd.Series("", index=df.index, dtype=str)

    for idx, cols in verified_cols_per_idx.items():
        has_ver.at[idx] = True
        row_codes.at[idx] = "OFFICIELLE_PRIMAIRE_VERIFIEE"
        fields_s.at[idx] = ";".join(cols)
        coords = "/".join(cell_coords_per_idx.get(idx, []))
        refs_s.at[idx] = f"HCP RGPH 2024 ({url_str}, {sheet_str} {coords}, sha256:{sha_short}, {proof_ver})"

    labels = row_codes.map(PROVENANCE_LABELS_FR).fillna(PROVENANCE_LABELS_FR["MODELISEE"])
    # Préciser explicitement que la vérification primaire concerne uniquement les champs listés
    labels = labels.where(
        ~has_ver,
        PROVENANCE_LABELS_FR["OFFICIELLE_PRIMAIRE_VERIFIEE"] + " (cellules vérifiées : " + fields_s + ")",
    )

    return pd.DataFrame(
        {
            "Has_Primary_Verified_Cells": has_ver,
            "Champs_Verifies_Primaire": fields_s,
            "Reference_Preuve_Primaire": refs_s,
            "Provenance_Ligne_Code": row_codes,
            "Provenance_Ligne": labels,
        },
        index=df.index,
    )


def classify_row_provenance_detailed(
    df: pd.DataFrame,
    reference_df: pd.DataFrame | None = None,
    manifest: dict[str, Any] | None = None,
) -> pd.Series:
    """
    Qualification centralisée au NIVEAU LIGNE (9 catégories).
    La catégorie `OFFICIELLE_PRIMAIRE_VERIFIEE` n'est attribuée qu'aux lignes possédant au moins
    une cellule réellement conforme au référentiel primaire versionné (vérification de valeur incluse).
    """
    if df is None or df.empty:
        return pd.Series(dtype=str)
    return build_row_primary_verification_columns(df, reference_df=reference_df, manifest=manifest)["Provenance_Ligne_Code"]


def compute_dataset_cell_provenance_summary(
    df: pd.DataFrame,
    columns: tuple[str, ...] | list[str] | None = None,
    reference_df: pd.DataFrame | None = None,
    manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Calcule le bilan exhaustif au niveau CELLULE sur toutes les colonnes numériques/indicateurs
    du DataFrame, en distinguant strictement :
      - Nombre de lignes contenant au moins une cellule vérifiée (`rows_with_verified_cells`)
      - Nombre exact de cellules primaires vérifiées (`verified_cells_n`)
      - Nombre de cellules déclarées officielles sans preuve primaire (`declared_official_without_proof_cells_n`)
      - Nombre de cellules calculées (`calculated_cells_n`)
      - Nombre de cellules reconstruites (`reconstructed_cells_n` = mixtes + interpolées + modélisées)
      - Nombre de cellules zéro structurel pré-ouverture (`structural_zero_cells_n`, 0 valeur positive !)
      - Nombre de cellules indisponibles / non applicables (`unavailable_cells_n`, `not_applicable_cells_n`).
    """
    if df is None or df.empty:
        return {
            "rows_with_verified_cells": 0,
            "verified_cells_n": 0,
            "declared_official_without_proof_cells_n": 0,
            "calculated_cells_n": 0,
            "reconstructed_cells_n": 0,
            "mixed_cells_n": 0,
            "interpolated_cells_n": 0,
            "modeled_cells_n": 0,
            "structural_zero_cells_n": 0,
            "unavailable_cells_n": 0,
            "not_applicable_cells_n": 0,
            "positive_cells_as_structural_zero_n": 0,
            "verified_cells_by_column": {},
            "structural_zero_cells_by_column": {},
        }

    cols = [c for c in (columns if columns is not None else DATA_INDICATOR_COLUMNS) if c in df.columns]
    row_ver_info = build_row_primary_verification_columns(df, reference_df=reference_df, manifest=manifest)
    rows_with_ver = int(row_ver_info["Has_Primary_Verified_Cells"].sum())

    totals = {k: 0 for k in PROVENANCE_LABELS_FR}
    verified_by_col: dict[str, int] = {}
    struct_zero_by_col: dict[str, int] = {}
    bad_pos_zero = 0

    for col in cols:
        cats = classify_cell_provenance_detailed(df, col, reference_df=reference_df, manifest=manifest)
        vc = cats.value_counts().to_dict()
        for k in totals:
            totals[k] += int(vc.get(k, 0))
        if int(vc.get("OFFICIELLE_PRIMAIRE_VERIFIEE", 0)) > 0:
            verified_by_col[col] = int(vc["OFFICIELLE_PRIMAIRE_VERIFIEE"])
        if int(vc.get("ZERO_STRUCTUREL_PRE_OUVERTURE", 0)) > 0:
            struct_zero_by_col[col] = int(vc["ZERO_STRUCTUREL_PRE_OUVERTURE"])
            num_v = pd.to_numeric(df[col], errors="coerce")
            bad_pos_zero += int(((cats == "ZERO_STRUCTUREL_PRE_OUVERTURE") & (num_v > 0)).sum())

    return {
        "rows_with_verified_cells": rows_with_ver,
        "verified_cells_n": totals["OFFICIELLE_PRIMAIRE_VERIFIEE"],
        "declared_official_without_proof_cells_n": totals["OFFICIELLE_DECLAREE_SANS_DOCUMENT"],
        "calculated_cells_n": totals["CALCULEE_SUR_REELLES"],
        "mixed_cells_n": totals["BILAN_ANNUEL_DESAGREGE"],
        "interpolated_cells_n": totals["INTERPOLEE"],
        "modeled_cells_n": totals["MODELISEE"],
        "reconstructed_cells_n": totals["BILAN_ANNUEL_DESAGREGE"] + totals["INTERPOLEE"] + totals["MODELISEE"],
        "structural_zero_cells_n": totals["ZERO_STRUCTUREL_PRE_OUVERTURE"],
        "unavailable_cells_n": totals["INDISPONIBLE"],
        "not_applicable_cells_n": totals["NON_APPLICABLE"],
        "positive_cells_as_structural_zero_n": bad_pos_zero,
        "verified_cells_by_column": verified_by_col,
        "structural_zero_cells_by_column": struct_zero_by_col,
    }


def compute_provenance_breakdown(
    df: pd.DataFrame,
    column: str | None = None,
    reference_df: pd.DataFrame | None = None,
    manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Calcule la ventilation transparente des observations (niveau ligne si `column=None`,
    ou niveau cellule si `column` est fourni), en séparant explicitement les zéros structurels
    pré-ouverture des mesures actives du service et en vérifiant les valeurs RGPH 2024 contre
    le référentiel primaire versionné.
    """
    if df is None or df.empty:
        return {
            "granularity": "cell" if column is not None else "row",
            "total_rows": 0,
            "active_rows": 0,
            "direct_verified_n": 0,
            "rows_with_verified_cells": 0,
            "verified_cells_n": 0,
            "direct_declared_n": 0,
            "calculated_n": 0,
            "mixed_n": 0,
            "interpolated_n": 0,
            "modeled_n": 0,
            "structural_zero_n": 0,
            "unavailable_n": 0,
            "not_applicable_n": 0,
            "direct_verified_pct": 0.0,
            "direct_declared_pct": 0.0,
            "calculated_pct": 0.0,
            "mixed_pct": 0.0,
            "interpolated_pct": 0.0,
            "modeled_pct": 0.0,
            "structural_zero_pct": 0.0,
            "active_direct_or_calc_pct": 0.0,
            "reconstructed_or_estimated_pct": 0.0,
        }

    if column is not None:
        cats = classify_cell_provenance_detailed(df, column, reference_df=reference_df, manifest=manifest)
        verified_cells_n = int((cats == "OFFICIELLE_PRIMAIRE_VERIFIEE").sum())
        rows_with_ver = verified_cells_n
    else:
        row_info = build_row_primary_verification_columns(df, reference_df=reference_df, manifest=manifest)
        cats = row_info["Provenance_Ligne_Code"]
        rows_with_ver = int(row_info["Has_Primary_Verified_Cells"].sum())
        verified_cells_n = int(
            row_info["Champs_Verifies_Primaire"]
            .map(lambda s: len([x for x in str(s).split(";") if x.strip()]))
            .sum()
        )

    counts = cats.value_counts().to_dict()
    total_n = int(len(df))
    c_ver = int(counts.get("OFFICIELLE_PRIMAIRE_VERIFIEE", 0))
    c_dec = int(counts.get("OFFICIELLE_DECLAREE_SANS_DOCUMENT", 0))
    c_cal = int(counts.get("CALCULEE_SUR_REELLES", 0))
    c_mix = int(counts.get("BILAN_ANNUEL_DESAGREGE", 0))
    c_int = int(counts.get("INTERPOLEE", 0))
    c_mod = int(counts.get("MODELISEE", 0))
    c_zpr = int(counts.get("ZERO_STRUCTUREL_PRE_OUVERTURE", 0))
    c_ind = int(counts.get("INDISPONIBLE", 0))
    c_na = int(counts.get("NON_APPLICABLE", 0))

    denom_all = max(1, total_n)
    active_n = c_ver + c_dec + c_cal + c_mix + c_int + c_mod
    denom_active = max(1, active_n)

    return {
        "granularity": "cell" if column is not None else "row",
        "total_rows": total_n,
        "active_rows": active_n,
        "direct_verified_n": c_ver,
        "rows_with_verified_cells": rows_with_ver,
        "verified_cells_n": verified_cells_n,
        "direct_declared_n": c_dec,
        "calculated_n": c_cal,
        "mixed_n": c_mix,
        "interpolated_n": c_int,
        "modeled_n": c_mod,
        "structural_zero_n": c_zpr,
        "unavailable_n": c_ind,
        "not_applicable_n": c_na,
        "direct_verified_pct": round(c_ver / denom_all * 100.0, 2),
        "direct_declared_pct": round(c_dec / denom_all * 100.0, 2),
        "calculated_pct": round(c_cal / denom_all * 100.0, 2),
        "mixed_pct": round(c_mix / denom_all * 100.0, 2),
        "interpolated_pct": round(c_int / denom_all * 100.0, 2),
        "modeled_pct": round(c_mod / denom_all * 100.0, 2),
        "structural_zero_pct": round(c_zpr / denom_all * 100.0, 2),
        "active_direct_or_calc_pct": round((c_ver + c_dec + c_cal) / denom_active * 100.0, 2) if active_n > 0 else 0.0,
        "reconstructed_or_estimated_pct": round((c_mix + c_int + c_mod) / denom_active * 100.0, 2) if active_n > 0 else 0.0,
    }


def verify_rgph2024_dataset_table(
    raw_df: pd.DataFrame,
    derived_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Construit la table complète de contrôle RGPH 2024 (territoire × indicateur + contrôle régional)
    comparant le référentiel primaire HCP, le CSV brut et la couche analytique dérivée.
    """
    ref = load_rgph2024_primary_reference()
    if ref.empty:
        return pd.DataFrame()

    raw_dt = _as_datetime_series(raw_df).dt.strftime("%Y-%m")
    der_dt = _as_datetime_series(derived_df).dt.strftime("%Y-%m")

    rows: list[dict[str, Any]] = []
    for _, r in ref.iterrows():
        seg = str(r["Segment"]).strip()
        zone = str(r["Zone"]).strip()
        per = str(r["Periode"]).strip()
        ind = str(r["Indicateur"]).strip()
        ref_val = float(r["Valeur_Officielle"])

        raw_sub = raw_df[(raw_df["Segment"] == seg) & (raw_df["Zone"] == zone) & (raw_dt == per)]
        der_sub = derived_df[(derived_df["Segment"] == seg) & (derived_df["Zone"] == zone) & (der_dt == per)]

        raw_v = float(pd.to_numeric(raw_sub[ind], errors="coerce").iloc[0]) if (not raw_sub.empty and ind in raw_sub.columns and pd.notna(raw_sub[ind].iloc[0])) else None
        der_v = float(pd.to_numeric(der_sub[ind], errors="coerce").iloc[0]) if (not der_sub.empty and ind in der_sub.columns and pd.notna(der_sub[ind].iloc[0])) else None

        raw_status = classify_cell_provenance_detailed(raw_sub, ind).iloc[0] if not raw_sub.empty else "INDISPONIBLE"
        der_status = classify_cell_provenance_detailed(der_sub, ind).iloc[0] if not der_sub.empty else "INDISPONIBLE"

        rows.append(
            {
                "Reference_ID": r["Reference_ID"],
                "Territoire": zone,
                "Periode": per,
                "Indicateur": ind,
                "Unite": r["Unite"],
                "Cellule_Excel_HCP": f"{r['Feuille_Excel']}!{r['Cellule_Source']}",
                "Valeur_Officielle_HCP": int(round(ref_val)),
                "Valeur_CSV_Brut": int(round(raw_v)) if raw_v is not None else "",
                "Valeur_Couche_Derivee": int(round(der_v)) if der_v is not None else "",
                "Ecart_Couche_Derivee": round((der_v - ref_val), 4) if der_v is not None else "",
                "Provenance_CSV_Brut": raw_status,
                "Provenance_Couche_Derivee": der_status,
                "Conformite": "CONFORME" if (der_v is not None and abs(der_v - ref_val) <= 1e-6 and der_status == "OFFICIELLE_PRIMAIRE_VERIFIEE") else "ÉCART",
            }
        )

    # Ajouter les 9 taux d'urbanisation calculés en couche dérivée (CALCULEE_SUR_REELLES)
    for zone in sorted(PRIMARY_VERIFIED_RGPH2024_ZONES):
        der_sub = derived_df[(derived_df["Segment"] == "Contexte_Demographique") & (derived_df["Zone"] == zone) & (der_dt == "2024-09")]
        if der_sub.empty:
            continue
        pt = pd.to_numeric(der_sub["Population_Totale"], errors="coerce").iloc[0]
        pu = pd.to_numeric(der_sub["Population_Urbaine"], errors="coerce").iloc[0]
        tu = pd.to_numeric(der_sub["Taux_Urbanisation_Pct"], errors="coerce").iloc[0]
        expected_tu = round(100.0 * float(pu) / float(pt), 2) if (pd.notna(pt) and pd.notna(pu) and float(pt) > 0) else None
        der_status = classify_cell_provenance_detailed(der_sub, "Taux_Urbanisation_Pct").iloc[0]
        conforme = (
            expected_tu is not None
            and pd.notna(tu)
            and abs(float(tu) - expected_tu) <= 0.01
            and der_status == "CALCULEE_SUR_REELLES"
        )
        rows.append(
            {
                "Reference_ID": "CALC-RGPH24-URB",
                "Territoire": zone,
                "Periode": "2024-09",
                "Indicateur": "Taux_Urbanisation_Pct",
                "Unite": "%",
                "Cellule_Excel_HCP": "Calculé = 100 × D179:D187 / D91:D99",
                "Valeur_Officielle_HCP": expected_tu if expected_tu is not None else "",
                "Valeur_CSV_Brut": "",
                "Valeur_Couche_Derivee": round(float(tu), 2) if pd.notna(tu) else "",
                "Ecart_Couche_Derivee": round(float(tu) - expected_tu, 4) if (expected_tu is not None and pd.notna(tu)) else "",
                "Provenance_CSV_Brut": "INDISPONIBLE",
                "Provenance_Couche_Derivee": der_status,
                "Conformite": "CONFORME" if conforme else "ÉCART",
            }
        )

    # Contrôles régionaux agrégés (somme exacte des 9 territoires RGPH 2024)
    raw_rgph = raw_df[(raw_df["Segment"] == "Contexte_Demographique") & (raw_df["Zone"].isin(PRIMARY_VERIFIED_RGPH2024_ZONES)) & (raw_dt == "2024-09")]
    der_rgph = derived_df[(derived_df["Segment"] == "Contexte_Demographique") & (derived_df["Zone"].isin(PRIMARY_VERIFIED_RGPH2024_ZONES)) & (der_dt == "2024-09")]
    tot_pop_ref = int(round(float(ref.loc[ref["Indicateur"] == "Population_Totale", "Valeur_Officielle"].sum())))
    tot_men_ref = int(round(float(ref.loc[ref["Indicateur"] == "Nombre_Menages", "Valeur_Officielle"].sum())))
    tot_urb_ref = int(round(float(ref.loc[ref["Indicateur"] == "Population_Urbaine", "Valeur_Officielle"].sum())))
    reg_urb_pct_ref = round(100.0 * tot_urb_ref / tot_pop_ref, 2) if tot_pop_ref > 0 else 0.0

    raw_pop_sum = int(round(float(pd.to_numeric(raw_rgph["Population_Totale"], errors="coerce").sum()))) if not raw_rgph.empty else 0
    der_pop_sum = int(round(float(pd.to_numeric(der_rgph["Population_Totale"], errors="coerce").sum()))) if not der_rgph.empty else 0
    raw_men_sum = int(round(float(pd.to_numeric(raw_rgph["Nombre_Menages"], errors="coerce").sum()))) if not raw_rgph.empty else 0
    der_men_sum = int(round(float(pd.to_numeric(der_rgph["Nombre_Menages"], errors="coerce").sum()))) if not der_rgph.empty else 0
    der_urb_sum = int(round(float(pd.to_numeric(der_rgph["Population_Urbaine"], errors="coerce").sum()))) if not der_rgph.empty else 0
    der_urb_pct = round(100.0 * der_urb_sum / der_pop_sum, 2) if der_pop_sum > 0 else 0.0

    regional_rows = [
        {
            "Reference_ID": "CTRL-REG-POP",
            "Territoire": "Région Casablanca-Settat (somme 9 territoires)",
            "Periode": "2024-09",
            "Indicateur": "Population_Totale",
            "Unite": "habitants",
            "Cellule_Excel_HCP": "Population_légale!SUM(D91:D99)",
            "Valeur_Officielle_HCP": tot_pop_ref,
            "Valeur_CSV_Brut": raw_pop_sum,
            "Valeur_Couche_Derivee": der_pop_sum,
            "Ecart_Couche_Derivee": der_pop_sum - tot_pop_ref,
            "Provenance_CSV_Brut": "OFFICIELLE_PRIMAIRE_VERIFIEE",
            "Provenance_Couche_Derivee": "OFFICIELLE_PRIMAIRE_VERIFIEE",
            "Conformite": "CONFORME" if (raw_pop_sum == tot_pop_ref and der_pop_sum == tot_pop_ref) else "ÉCART",
        },
        {
            "Reference_ID": "CTRL-REG-MEN",
            "Territoire": "Région Casablanca-Settat (somme 9 territoires)",
            "Periode": "2024-09",
            "Indicateur": "Nombre_Menages",
            "Unite": "ménages",
            "Cellule_Excel_HCP": "Population_légale!SUM(E91:E99)",
            "Valeur_Officielle_HCP": tot_men_ref,
            "Valeur_CSV_Brut": raw_men_sum,
            "Valeur_Couche_Derivee": der_men_sum,
            "Ecart_Couche_Derivee": der_men_sum - tot_men_ref,
            "Provenance_CSV_Brut": "OFFICIELLE_PRIMAIRE_VERIFIEE",
            "Provenance_Couche_Derivee": "OFFICIELLE_PRIMAIRE_VERIFIEE",
            "Conformite": "CONFORME" if (raw_men_sum == tot_men_ref and der_men_sum == tot_men_ref) else "ÉCART",
        },
        {
            "Reference_ID": "CTRL-REG-URB",
            "Territoire": "Région Casablanca-Settat (somme 9 territoires)",
            "Periode": "2024-09",
            "Indicateur": "Population_Urbaine",
            "Unite": "habitants",
            "Cellule_Excel_HCP": "Population_légale!SUM(D179:D187)",
            "Valeur_Officielle_HCP": tot_urb_ref,
            "Valeur_CSV_Brut": "",
            "Valeur_Couche_Derivee": der_urb_sum,
            "Ecart_Couche_Derivee": der_urb_sum - tot_urb_ref,
            "Provenance_CSV_Brut": "INDISPONIBLE",
            "Provenance_Couche_Derivee": "OFFICIELLE_PRIMAIRE_VERIFIEE",
            "Conformite": "CONFORME" if der_urb_sum == tot_urb_ref else "ÉCART",
        },
        {
            "Reference_ID": "CTRL-REG-TXURB",
            "Territoire": "Région Casablanca-Settat (somme 9 territoires)",
            "Periode": "2024-09",
            "Indicateur": "Taux_Urbanisation_Pct",
            "Unite": "%",
            "Cellule_Excel_HCP": "Calculé = 100 × SUM(D179:D187) / SUM(D91:D99)",
            "Valeur_Officielle_HCP": reg_urb_pct_ref,
            "Valeur_CSV_Brut": "",
            "Valeur_Couche_Derivee": der_urb_pct,
            "Ecart_Couche_Derivee": round(der_urb_pct - reg_urb_pct_ref, 4),
            "Provenance_CSV_Brut": "INDISPONIBLE",
            "Provenance_Couche_Derivee": "CALCULEE_SUR_REELLES",
            "Conformite": "CONFORME" if abs(der_urb_pct - reg_urb_pct_ref) <= 0.01 else "ÉCART",
        },
    ]
    rows.extend(regional_rows)

    return pd.DataFrame(rows)
