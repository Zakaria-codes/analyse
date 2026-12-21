"""
Moteur d'analyse statistique multivariée — Mobility Insights Casablanca–Settat.

Implémente en NumPy/SciPy exact (sans dépendance Cython vulnérable) :
  - Analyse en Composantes Principales (ACP / PCA) standardisée par SVD exacte :
    variance expliquée, variance cumulée, scree plot, loadings, biplot 2D
  - Construction de matrices territoriales strictement au niveau des 9 provinces/préfectures
    canoniques (aucun doublon mensuel ni mélange avec l'agrégat régional ou national)
  - Clustering exploratoire territorial : K-Means++ & Classification Hiérarchique Ascendante (Ward),
    score de silhouette exact (k = 2..5), profils de clusters et matrice de liaison (dendrogramme).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import pdist, squareform

from src.geo_loader import load_territory_mapping
from src.indicator_registry import (
    CASABLANCA_SUBZONES,
    extract_clean_indicator_frame,
    get_indicator_spec,
)

PROVINCIAL_INDICATORS = [
    "population",
    "new_registrations",
    "accidents",
    "fatalities",
    "severe_injuries",
    "network_length",
]

# AUD-033 : libellés explicitant l'agrégation annuelle des flux sommés par année (jamais "mensuelles" sur un total annuel)
ANNUAL_FLOW_LABELS_FR: dict[str, str] = {
    "new_registrations": "Nouvelles immatriculations annuelles moyennes (véh./an)",
    "accidents": "Accidents corporels annuels moyens (acc./an)",
    "fatalities": "Décès routiers annuels moyens (décès/an)",
    "severe_injuries": "Blessés graves annuels moyens (blessés/an)",
    "monthly_passengers": "Fréquentation annuelle moyenne (voy./an)",
}


def _standardize(X: np.ndarray) -> np.ndarray:
    mu = np.mean(X, axis=0)
    sd = np.std(X, axis=0, ddof=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    return (X - mu) / sd


def _kmeans_pp_numpy(X: np.ndarray, k: int, n_init: int = 20, max_iter: int = 100, seed: int = 42) -> np.ndarray:
    """K-Means++ exact en NumPy pur, reproductible via seed."""
    rng = np.random.default_rng(seed)
    n = X.shape[0]
    best_labels = np.zeros(n, dtype=int)
    best_inertia = float("inf")

    for _ in range(n_init):
        # Initialisation K-Means++
        centers = np.empty((k, X.shape[1]), dtype=float)
        first_idx = int(rng.integers(0, n))
        centers[0] = X[first_idx]
        for c in range(1, k):
            dists = np.min(np.sum((X[:, None, :] - centers[None, :c, :]) ** 2, axis=2), axis=1)
            total = float(np.sum(dists))
            if total <= 1e-15:
                next_idx = int(rng.integers(0, n))
            else:
                probs = dists / total
                next_idx = int(rng.choice(n, p=probs))
            centers[c] = X[next_idx]

        labels = np.zeros(n, dtype=int)
        for _ in range(max_iter):
            sq_d = np.sum((X[:, None, :] - centers[None, :, :]) ** 2, axis=2)
            new_labels = np.argmin(sq_d, axis=1)
            if np.array_equal(new_labels, labels):
                break
            labels = new_labels
            for c in range(k):
                members = X[labels == c]
                if len(members) > 0:
                    centers[c] = np.mean(members, axis=0)

        inertia = float(np.sum((X - centers[labels]) ** 2))
        if inertia < best_inertia:
            best_inertia = inertia
            best_labels = labels.copy()

    return best_labels


def _silhouette_score_exact(X: np.ndarray, labels: np.ndarray) -> float:
    """Calcule le score de silhouette moyen exact (distance euclidienne)."""
    uniq = np.unique(labels)
    if len(uniq) < 2 or len(uniq) >= len(X):
        return 0.0
    D = squareform(pdist(X, metric="euclidean"))
    s_vals = np.zeros(len(X), dtype=float)
    for i in range(len(X)):
        own = labels == labels[i]
        own_count = int(np.sum(own)) - 1
        if own_count <= 0:
            s_vals[i] = 0.0
            continue
        a_i = float(np.sum(D[i, own]) / own_count)
        b_i = float("inf")
        for cl in uniq:
            if cl == labels[i]:
                continue
            other = labels == cl
            b_i = min(b_i, float(np.mean(D[i, other])))
        denom = max(a_i, b_i)
        s_vals[i] = (b_i - a_i) / denom if denom > 1e-12 else 0.0
    return float(np.mean(s_vals))


def build_provincial_multivariate_table(
    df: pd.DataFrame,
    indicator_keys: list[str] | None = None,
    reliability_mode: str = "all_observations",
    year_range: tuple[int, int] | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    """
    Construit une matrice strictement provinciale (les 9 provinces/préfectures de Casablanca–Settat)
    où chaque ligne représente un territoire canonique unique — jamais de répétition mensuelle
    ni de mélange avec l'agrégat régional ou les benchmarks nationaux.
    """
    keys = indicator_keys or PROVINCIAL_INDICATORS
    mapping = load_territory_mapping()
    if mapping.empty:
        return pd.DataFrame(), ["Table territory_mapping.csv introuvable."]

    valid_provinces = mapping[mapping["geographic_level"] == "Province/Préfecture"][
        ["territory_id", "canonical_name"]
    ].drop_duplicates("territory_id")

    base = valid_provinces.copy()
    used_cols: list[str] = []
    warnings_list: list[str] = []
    field_vintages: dict[str, str] = {}

    for key in keys:
        spec = get_indicator_spec(key)
        clean = extract_clean_indicator_frame(
            df,
            indicator_key=key,
            reliability_mode=reliability_mode,
            exclude_national=True,
            exclude_composite=True,
            exclude_regional_aggregates=True,
            year_range=year_range,
        )
        if clean.empty:
            continue

        # MI-018 : consolider les 4 sous-zones de Casablanca (2007–2023) vers la Préfecture de Casablanca
        # sans jamais double-compter les dates où la ligne directe "Casablanca" existe déjà (2004–2006).
        sub_mask = clean["Zone"].isin(CASABLANCA_SUBZONES) & (clean["territory_id"] == "casablanca")
        prov_mask = (clean["geographic_level"] == "Province/Préfecture") & clean["territory_id"].isin(valid_provinces["territory_id"])
        clean_prov = clean[prov_mask].copy()
        if sub_mask.any() and spec.valid_aggregation in ("sum", "last"):
            casa_direct_dates = set(clean_prov.loc[clean_prov["territory_id"] == "casablanca", "_date"].dropna().tolist())
            sub_df = clean[sub_mask].copy()
            if casa_direct_dates:
                sub_df = sub_df[~sub_df["_date"].isin(casa_direct_dates)]
            if not sub_df.empty:
                casa_cons = (
                    sub_df.groupby(["_date", "Annee"], as_index=False)["_value"]
                    .sum()
                    .assign(
                        territory_id="casablanca",
                        canonical_name="Préfecture de Casablanca",
                        geographic_level="Province/Préfecture",
                    )
                )
                clean_prov = pd.concat([clean_prov[["territory_id", "canonical_name", "geographic_level", "_date", "Annee", "_value"]], casa_cons], ignore_index=True)
                warnings_list.append(
                    f"« {spec.label_fr} » : les 4 sous-zones historiques de Casablanca ({int(sub_df['Annee'].min())}–{int(sub_df['Annee'].max())}) "
                    "ont été consolidées par date vers la Préfecture de Casablanca (sans double comptage)."
                )
        clean = clean_prov
        if clean["territory_id"].nunique() < 4:
            warnings_list.append(
                f"« {spec.label_fr} » ne couvre que {clean['territory_id'].nunique()} province(s) sur 9 et a été écarté de l'analyse provinciale."
            )
            continue

        if spec.valid_aggregation == "last":
            agg_series = clean.sort_values("_date").groupby("territory_id")["_value"].last()
            col_name = f"{spec.label_fr} (dernier stock)"
            yr_span = f"{int(clean['Annee'].min())}–{int(clean['Annee'].max())} (dernier point)"
        elif spec.valid_aggregation == "sum":
            # AUD-033 : vérifier la complétude annuelle (12 mois distincts) avant de calculer les totaux annuels moyens
            ym_grp = clean.groupby(["territory_id", "Annee"], as_index=False).agg(
                val_sum=("_value", "sum"),
                n_months=("_date", lambda s: int(s.dt.month.nunique()) if hasattr(s, "dt") else int(len(s))),
            )
            complete_yrs = ym_grp[ym_grp["n_months"] >= 12]
            if not complete_yrs.empty:
                n_dropped_inc = int(len(ym_grp) - len(complete_yrs))
                if n_dropped_inc > 0:
                    warnings_list.append(
                        f"« {spec.label_fr} » : {n_dropped_inc} province-année(s) incomplète(s) (< 12 mois) écartée(s) du total annuel moyen (AUD-033)."
                    )
                per_year = complete_yrs
            else:
                per_year = ym_grp
                warnings_list.append(
                    f"« {spec.label_fr} » : aucune année complète de 12 mois disponible dans la fenêtre ; moyenne calculée sur années partielles."
                )
            agg_series = per_year.groupby("territory_id")["val_sum"].mean()
            col_name = ANNUAL_FLOW_LABELS_FR.get(key, f"{spec.label_fr} — total annuel moyen")
            yr_span = f"{int(per_year['Annee'].min())}–{int(per_year['Annee'].max())} (moy. annuelle)"
        else:
            agg_series = clean.groupby("territory_id")["_value"].mean()
            col_name = spec.label_fr
            yr_span = f"{int(clean['Annee'].min())}–{int(clean['Annee'].max())} (moy. période)"

        base[col_name] = base["territory_id"].map(agg_series)
        used_cols.append(col_name)
        field_vintages[col_name] = yr_span

    if not used_cols:
        return pd.DataFrame(), warnings_list + ["Aucun indicateur ne couvre suffisamment de provinces avec les filtres actifs."]

    valid_feature_cols = [c for c in used_cols if base[c].notna().sum() >= 6]
    if len(valid_feature_cols) < 2:
        return pd.DataFrame(), warnings_list + ["Moins de 2 indicateurs provinciaux comparables sur au moins 6 provinces."]

    result = base[["territory_id", "canonical_name"] + valid_feature_cols].dropna().reset_index(drop=True)
    # AUD-028 : signaler explicitement les provinces exclues et les millésimes hétérogènes
    included_names = set(result["canonical_name"].tolist())
    excluded_rows = base[~base["canonical_name"].isin(included_names)]
    excluded_names = excluded_rows["canonical_name"].tolist()
    if excluded_names:
        warnings_list.append(
            f"Couverture complète : {len(result)}/{len(base)} provinces retenues — exclues faute de données complètes : "
            + ", ".join(excluded_names)
            + " (analyse strictement exploratoire, AUD-028)."
        )
    vintage_summary = " ; ".join(f"{c} [{field_vintages[c]}]" for c in valid_feature_cols if c in field_vintages)
    if vintage_summary:
        warnings_list.append(f"Millésimes par variable (AUD-028) : {vintage_summary}.")
    if len(result) < 4:
        warnings_list.append(f"Seulement {len(result)} provinces disposent de valeurs complètes simultanément sur tous les indicateurs sélectionnés.")

    result.attrs["provincial_audit"] = {
        "n_total_provinces": int(len(base)),
        "n_included_provinces": int(len(result)),
        "included_provinces": sorted(included_names),
        "excluded_provinces": excluded_names,
        "field_vintages": {c: field_vintages[c] for c in valid_feature_cols if c in field_vintages},
    }
    return result, warnings_list


def run_pca_analysis(
    data_df: pd.DataFrame,
    feature_cols: list[str],
    label_col: str | None = None,
    n_components: int | None = None,
) -> dict[str, Any]:
    """
    Exécute une Analyse en Composantes Principales (ACP) standardisée par SVD exacte.
    Retourne scree data, loadings, scores (biplot) et diagnostics de validité.
    """
    if data_df.empty:
        return {"success": False, "message": "Table d'entrée vide pour l'ACP."}

    present = [c for c in feature_cols if c in data_df.columns]
    if len(present) < 2:
        return {"success": False, "message": "L'ACP requiert au moins 2 variables numériques."}

    cols_keep = ([label_col] if (label_col and label_col in data_df.columns) else []) + present
    work = data_df[cols_keep].copy()
    for c in present:
        work[c] = pd.to_numeric(work[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    work = work.dropna(subset=present).reset_index(drop=True)

    active_cols = [c for c in present if not np.isclose(work[c].std(ddof=1), 0.0)]
    dropped_const = [c for c in present if c not in active_cols]
    if len(active_cols) < 2:
        return {"success": False, "message": "Moins de 2 variables non constantes après nettoyage."}
    if len(work) < 4:
        return {"success": False, "message": f"Effectif insuffisant pour l'ACP (n = {len(work)} < 4)."}

    X = work[active_cols].to_numpy(dtype=float)
    X_sc = _standardize(X)

    n_obs = X_sc.shape[0]
    U, S, Vt = np.linalg.svd(X_sc, full_matrices=False)
    # Convention de signe déterministe (identique à scikit-learn svd_flip)
    max_abs_cols = np.argmax(np.abs(U), axis=0)
    signs = np.sign(U[max_abs_cols, range(U.shape[1])])
    signs[signs == 0] = 1.0
    U *= signs
    Vt *= signs[:, np.newaxis]

    eigenvalues = (S ** 2) / max(1, n_obs - 1)
    total_var = float(np.sum(eigenvalues))
    var_ratio_all = (eigenvalues / total_var * 100.0) if total_var > 0 else np.zeros_like(eigenvalues)

    max_comp = min(n_obs, len(active_cols))
    k = min(n_components, max_comp) if n_components is not None else max_comp

    scores = U[:, :k] * S[:k]
    components = Vt[:k, :]
    eig_k = eigenvalues[:k]
    var_ratio = var_ratio_all[:k]
    cum_var = np.cumsum(var_ratio)

    pc_names = [f"CP{i + 1}" for i in range(k)]
    scree_df = pd.DataFrame(
        {
            "Composante": pc_names,
            "Valeur propre": np.round(eig_k, 3),
            "Variance expliquée (%)": np.round(var_ratio, 2),
            "Variance cumulée (%)": np.round(cum_var, 2),
        }
    )

    loadings_mat = components.T * np.sqrt(eig_k)
    loadings_df = pd.DataFrame(loadings_mat, index=active_cols, columns=pc_names).round(3)
    loadings_df.insert(0, "Variable", loadings_df.index)
    loadings_df = loadings_df.reset_index(drop=True)

    scores_df = pd.DataFrame(scores, columns=pc_names)
    if label_col and label_col in work.columns:
        scores_df.insert(0, "Label", work[label_col].astype(str).to_numpy())
    else:
        scores_df.insert(0, "Label", [f"Obs {i + 1}" for i in range(n_obs)])

    warnings_list = []
    if dropped_const:
        warnings_list.append(f"Variable(s) constante(s) exclue(s) : {', '.join(dropped_const)}.")
    if n_obs < len(active_cols) * 2:
        warnings_list.append(
            f"Ratio observations/variables réduit ({n_obs} observations pour {len(active_cols)} variables) : "
            "l'ACP doit être interprétée de façon exploratoire."
        )

    # AUD-028 : diagnostic de sensibilité Leave-One-Unit-Out sur petits échantillons territoriaux (n <= 15)
    loo_stability: dict[str, Any] | None = None
    if 5 <= n_obs <= 15:
        loo_rows = []
        labels_list = scores_df["Label"].tolist()
        for drop_i in range(n_obs):
            X_sub = np.delete(X, drop_i, axis=0)
            if np.any(np.isclose(np.std(X_sub, axis=0, ddof=0), 0.0)):
                continue
            X_sub_sc = _standardize(X_sub)
            _, s_sub, _ = np.linalg.svd(X_sub_sc, full_matrices=False)
            eig_sub = (s_sub ** 2) / max(1, X_sub_sc.shape[0] - 1)
            tv_sub = float(np.sum(eig_sub))
            pc1_sub = float(eig_sub[0] / tv_sub * 100.0) if tv_sub > 0 else np.nan
            loo_rows.append({"Unité omise": labels_list[drop_i], "Variance CP1 (%)": round(pc1_sub, 2)})
        if loo_rows:
            pc1_vals = [r["Variance CP1 (%)"] for r in loo_rows]
            loo_min, loo_max = float(min(pc1_vals)), float(max(pc1_vals))
            loo_range = round(loo_max - loo_min, 2)
            loo_stability = {
                "pc1_min_pct": loo_min,
                "pc1_max_pct": loo_max,
                "pc1_range_pp": loo_range,
                "table": pd.DataFrame(loo_rows),
            }
            if loo_range >= 8.0:
                warnings_list.append(
                    f"Sensibilité Leave-One-Out élevée (AUD-028) : la variance expliquée par CP1 varie de "
                    f"{loo_min:.2f} % à {loo_max:.2f} % (amplitude {loo_range:.2f} pts) selon l'unité omise."
                )

    return {
        "success": True,
        "n_obs": int(n_obs),
        "n_features": int(len(active_cols)),
        "features": active_cols,
        "scree_df": scree_df,
        "loadings_df": loadings_df,
        "loo_stability": loo_stability,
        "scores_df": scores_df,
        "var_pc1_pc2_pct": round(float(cum_var[min(1, k - 1)]), 2),
        "warnings": warnings_list,
    }


def run_territorial_clustering(
    data_df: pd.DataFrame,
    feature_cols: list[str],
    label_col: str = "canonical_name",
    n_clusters: int = 3,
    method: str = "kmeans",
) -> dict[str, Any]:
    """
    Exécute un clustering exploratoire (K-Means++ ou Hiérarchique Ward) sur des entités
    territoriales comparables, avec calcul du score de silhouette exact et profils de clusters.
    """
    if data_df.empty or label_col not in data_df.columns:
        return {"success": False, "message": "Données territoriales indisponibles pour le clustering."}

    present = [c for c in feature_cols if c in data_df.columns]
    work = data_df[[label_col] + present].copy()
    for c in present:
        work[c] = pd.to_numeric(work[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    work = work.dropna(subset=present).reset_index(drop=True)
    active_cols = [c for c in present if not np.isclose(work[c].std(ddof=1), 0.0)]

    n = int(len(work))
    if n < 4 or len(active_cols) < 2:
        return {
            "success": False,
            "message": f"Clustering non justifié : {n} entité(s) et {len(active_cols)} variable(s) non constante(s) (minimum 4 entités et 2 variables).",
        }

    k_eff = int(np.clip(n_clusters, 2, n - 1))
    X_sc = _standardize(work[active_cols].to_numpy(dtype=float))

    sil_rows = []
    for k_try in range(2, min(6, n)):
        lbl_try = _kmeans_pp_numpy(X_sc, k=k_try, n_init=20, seed=42)
        sil = _silhouette_score_exact(X_sc, lbl_try)
        sil_rows.append({"k": k_try, "Silhouette (K-Means)": round(sil, 3)})
    sil_df = pd.DataFrame(sil_rows)

    Z = linkage(X_sc, method="ward")
    if method.lower() == "hierarchical":
        labels = fcluster(Z, t=k_eff, criterion="maxclust") - 1
        method_label = "Classification Hiérarchique Ascendante (Ward)"
    else:
        labels = _kmeans_pp_numpy(X_sc, k=k_eff, n_init=20, seed=42)
        method_label = "K-Means++ (standardisé)"

    sil_chosen = _silhouette_score_exact(X_sc, labels) if len(np.unique(labels)) >= 2 else None

    assigned = work.copy()
    assigned["Cluster"] = [f"Cluster {int(c) + 1}" for c in labels]

    profiles = assigned.groupby("Cluster", as_index=False)[active_cols].mean().round(2)
    counts = assigned.groupby("Cluster").size().rename("Nb territoires").reset_index()
    members = (
        assigned.groupby("Cluster")[label_col]
        .apply(lambda s: ", ".join(s.astype(str).tolist()))
        .rename("Territoires")
        .reset_index()
    )
    profiles = counts.merge(members, on="Cluster").merge(profiles, on="Cluster")

    return {
        "success": True,
        "method": method.lower(),
        "method_label_fr": method_label,
        "n_entities": n,
        "n_clusters": k_eff,
        "features": active_cols,
        "silhouette_score": round(sil_chosen, 3) if sil_chosen is not None else None,
        "silhouette_scan": sil_df,
        "assigned_df": assigned,
        "cluster_profiles": profiles,
        "linkage_matrix": Z,
        "entity_labels": work[label_col].astype(str).tolist(),
        "warnings": [
            "Clustering exploratoire descriptif sur un nombre restreint de provinces : les groupes reflètent des proximités statistiques et ne constituent pas un zonage administratif officiel."
        ],
    }
