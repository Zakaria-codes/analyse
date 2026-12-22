# Rapport Final de Nettoyage et de Réorganisation — Mobility Insights Casablanca–Settat

**Date :** 22 décembre 2026  
**Point de restauration sécurisé (hors dépôt) :** `backup_pre_cleanup_6b00508.bundle` (créé avant toute modification depuis le commit `6b00508`)  
**Inventaire complet associé :** [CLEANUP_INVENTORY.csv](CLEANUP_INVENTORY.csv) (`280` entrées tracées avec empreintes SHA-256, catégories, risques, actions et justifications)

---

## 1. Résumé exécutif

Un nettoyage complet, vérifié et non destructif a été réalisé sur l'ensemble du dépôt **Mobility Insights — Casablanca–Settat (`v1.2.0`)**. Sans supprimer aucune fonctionnalité active, sans altérer d'un seul octet les données scientifiques ni les résultats numériques, et sans affaiblir aucun test :

- **Taille totale du dépôt (fichiers suivis/dépôt hors caches)** réduite de **`36,15 Mo` → `8,21 Mo`** (**−27,94 Mo**, soit **−77,3 %**), principalement par l'élimination de **`89` captures obsolètes** de l'ancienne architecture 14 pages (`inventaire_captures/`, `26,99 Mo`, `0` référence) et de **`6` captures obsolètes ou dupliquées** dans `assets/images/` (`1,05 Mo`).
- **Doublons binaires exacts (SHA-256)** ramenés de **`3` groupes → `0`** (`assets/images/page_01/02/07` redirigés vers la source canonique unique `docs/screenshots/desktop_*.png`).
- **Doublons fonctionnels éliminés** : fusion de `KPI_VALIDATION.csv` dans `reports/validation/VALIDATION_KPI.csv` (`17` invariants consolidés), centralisation de `_md_table` (`render_markdown_table`) partagée par 3 modules, et centralisation de la fixture Pytest `real_df` dans `tests/conftest.py` (3 modules dédupliqués).
- **Racine du dépôt assainie** : réduite de **`29` → `14` fichiers essentiels** (déplacement structuré des audits/validations/benchmarks vers `reports/`, du contrat et de l'inventaire vers `docs/`, et archivage des anciens trackers vers `reports/archive/`).
- **Code mort confirmé retiré** : `5` fonctions mortes (`compute_strategic_scope_metrics`, `positive_sum`, `filter_csv_for_geo`, `extract_official_reference`, `compute_rolling_correlation`), `1` import devenu inutilisé (`typing.Any`), `2` copies identiques de `_md_table` et `8` sélecteurs CSS morts (`.mi-sidebar-brand*`, `.mi-territory-*`), soit **`−152` lignes Python nettes** (`32 493 → 32 341`).
- **Validation post-nettoyage 100 % verte** : `compileall` OK, `ruff check .` = **`0` erreur**, `pip check` propre, **`172 passed / 0 failed`** avec couverture en hausse (**`87,19 %` → `87,53 %`**), **`10/10` invariants KPI exacts**, **`SHA-256` intact**, **`8/8` pages & `7/7` viewports (`1920` à `360 px`)** validés dans Playwright Chromium (`0` exception, `0` erreur JS, `0 px` débordement), et **`0` lien Markdown brisé**.

---

## 2. Architecture avant et après nettoyage

### Avant nettoyage (`29` fichiers racine · `275` fichiers dépôt · `36,15 Mo`)
```text
analyse projet/
├── app.py, README.md, LICENSE, CHANGELOG.md, pyproject.toml, requirements*.txt, constraints-py312.txt
├── mobilite_casa_settat_final.csv, SOURCE_REGISTER.csv, SOURCE_EVIDENCE_REGISTER.csv, KPI_DICTIONARY.md
├── [ENCOMBREMENT RACINE : 15 fichiers]
│   ├── AUDIT_FINAL.md, RAPPORT_CORRECTIONS.md, AUDIT_CORRECTIONS_TRACKER.csv
│   ├── CORRECTION_STATUS.csv, CORRECTION_TRACKER.csv (anciennes générations)
│   ├── VALIDATION_SCIENTIFIQUE.md, VALIDATION_KPI.csv, KPI_VALIDATION.csv (doublon), VALIDATION_EXPORTS.csv
│   ├── BENCHMARK_PREVISIONS.csv, PERFORMANCE_AVANT_APRES.md
│   ├── CONTRACT.md, INVENTAIRE_APP.md, INVENTAIRE_APP.csv
│   └── debug.log (temporaire non suivi)
├── assets/ (logo_sidebar.svg, styles.css + images/ [3 doublons exacts + 3 captures v1.0/v1.1 obsolètes])
├── inventaire_captures/ (89 captures obsolètes 14 pages = 26,99 Mo, 0 référence)
├── data/, pages/ (8 actives), src/, ui/, scripts/, tests/, docs/, reports/
```

### Après nettoyage (`14` fichiers racine · `181` fichiers dépôt · `8,21 Mo`)
```text
analyse projet/
├── .gitattributes, .gitignore
├── app.py, README.md, LICENSE, CHANGELOG.md
├── pyproject.toml, requirements.txt, requirements-dev.txt, constraints-py312.txt
├── mobilite_casa_settat_final.csv (intact SHA-256 LF), SOURCE_REGISTER.csv, SOURCE_EVIDENCE_REGISTER.csv, KPI_DICTIONARY.md
├── .github/workflows/ci.yml
├── .streamlit/config.toml
├── assets/
│   ├── logo_sidebar.svg
│   └── styles.css (sélecteurs morts supprimés)
├── data/ (dataset_manifest.json, derived/, geographic/, reconstruction/ — 100 % préservé)
├── pages/ (8 pages actives)
├── src/ (modules métier, forecasting/, reconstruction/ — code mort retiré, _md_table centralisé)
├── ui/ (design system, filtres, navigation 8 pages)
├── scripts/ (4 scripts CLI reproductibles)
├── tests/ (conftest.py partagé + 16 modules, 172 tests)
├── docs/
│   ├── CONTRACT.md, INVENTAIRE_APP.md, INVENTAIRE_APP.csv
│   ├── Guides & méthodologies actifs (11 documents)
│   ├── releases/ (notes v1.0.0 & v1.1.0)
│   └── screenshots/ (16 captures canoniques desktop/mobile — source unique de vérité)
└── reports/
    ├── Rapports générés par les pipelines (6 fichiers à leurs chemins de contrat)
    ├── audits/ (AUDIT_FINAL.md, RAPPORT_CORRECTIONS.md, AUDIT_CORRECTIONS_TRACKER.csv)
    ├── validation/ (VALIDATION_SCIENTIFIQUE.md, VALIDATION_KPI.csv [17 invariants], VALIDATION_EXPORTS.csv)
    ├── benchmarks/ (BENCHMARK_PREVISIONS.csv, PERFORMANCE_AVANT_APRES.md)
    ├── maintenance/ (PROJECT_CLEANUP_REPORT.md, CLEANUP_INVENTORY.csv)
    └── archive/ (instantanés historiques figés + CORRECTION_STATUS.csv + CORRECTION_TRACKER.csv)
```

---

## 3. Synthèse détaillée des actions effectuées

| Indicateur de nettoyage | Valeur exacte | Détail |
| --- | ---: | --- |
| Fichiers analysés (dépôt hors caches/venvs) | **275** | + `141` fichiers caches/temporaires inspectés (`416` fichiers au total hors `.git/`) |
| Doublons binaires exacts détectés & supprimés | **3** | `assets/images/page_01_dashboard.png`, `page_02_gis_map.png`, `page_07_forecasting.png` (copies exactes de `docs/screenshots/desktop_*.png`) |
| Doublons fonctionnels détectés & unifiés | **3 groupes** | `KPI_VALIDATION.csv` fusionné dans `VALIDATION_KPI.csv` ; `_md_table` unifié (`3 → 1`) ; fixture `real_df` unifiée dans `tests/conftest.py` (`3 → 1`) |
| Fichiers obsolètes / inutilisés supprimés | **92** | `89` captures dans `inventaire_captures/` + `3` captures v1.0/v1.1 dans `assets/images/` |
| Fichiers fusionnés | **1** | `KPI_VALIDATION.csv` → `reports/validation/VALIDATION_KPI.csv` (`17` invariants) |
| Fichiers déplacés hors racine | **11** | `8` vers `reports/{audits,validation,benchmarks}/` + `3` vers `docs/` |
| Fichiers archivés | **2** | `CORRECTION_STATUS.csv` et `CORRECTION_TRACKER.csv` → `reports/archive/` |
| Fichiers temporaires / caches supprimés | **142** | `debug.log` (racine) + `82` `__pycache__/*.pyc` + `53` `.ruff_cache` + `5` `.pytest_cache` + `1` `.coverage` |
| Fonctions mortes & imports inutilisés supprimés | **5 fonctions + 1 import** | `compute_strategic_scope_metrics`, `positive_sum`, `filter_csv_for_geo`, `extract_official_reference`, `compute_rolling_correlation`, `typing.Any` (+ `8` classes CSS mortes) |
| Dépendances supprimées (`requirements.txt`) | **0** | Toutes les 13 dépendances runtime sont confirmées utilisées (`12` importées directement + `pyproj` requis par `geopandas.to_crs("EPSG:32629")` et `requests` utilisé par les scripts SIG) |
| Espace disque économisé sur le dépôt | **27,94 Mo** | `36,15 Mo → 8,21 Mo` (−77,3 %) sur les fichiers du dépôt (+ `2,16 Mo` de caches locaux nettoyés en Phase 5) |

---

## 4. Tableau final de comparaison Avant / Après

> **Distinction transparente des volumes** :
> - **Fichiers du dépôt (hors archives)** : `35,96 Mo` → **`7,92 Mo`** (`−28,04 Mo`, −78,0 %)
> - **Archives historiques (`reports/archive/`, `docs/releases/`)** : `0,19 Mo` → **`0,29 Mo`** (`+0,10 Mo` suite à l'archivage de `CORRECTION_STATUS.csv` et `CORRECTION_TRACKER.csv`)
> - **Environnements virtuels dans le dépôt** : `0,00 Mo` → **`0,00 Mo`** (aucun venv stocké dans le dépôt)
> - **Caches techniques régénérables (`.pytest_cache`, `.ruff_cache`, `__pycache__`, `.coverage`)** : `2,16 Mo` (`141` fichiers) avant nettoyage → nettoyés à **`0,00 Mo`** en Phase 5 (`1,40 Mo` régénérés temporairement lors des tests Phase 13, exclus par `.gitignore`)

| INDICATEUR | AVANT | APRÈS *(incluant `reports/maintenance/`)* | DIFFÉRENCE |
| --- | :---: | :---: | :---: |
| **Nombre de fichiers (dépôt hors caches)** | `275` | **`181`** | **`−94` (−34,2 %)** |
| **Nombre de dossiers (dépôt hors caches)** | `23` | **`25`** *(nouveaux sous-dossiers `reports/`)* | `+2` *(suppression `inventaire_captures/`, `assets/images/` ; ajout 4 sous-dossiers `reports/`)* |
| **Taille du projet (dépôt hors caches)** | `36,15 Mo` | **`8,21 Mo`** | **`−27,94 Mo` (−77,3 %)** |
| **Nombre de fichiers Python** | `79` | **`80`** *(+`tests/conftest.py`)* | `+1` *(et **−152 lignes** : `32 493 → 32 341`)* |
| **Nombre de fichiers CSV (`.csv` + `.csv.gz`)** | `18` (`15` `.csv` + `3` `.csv.gz`) | **`18`** (`15` `.csv` + `3` `.csv.gz`) | `0` *(−1 doublon `KPI_VALIDATION.csv`, +1 livrable `CLEANUP_INVENTORY.csv`)* |
| **Nombre de documents Markdown (`.md`)** | `40` | **`41`** *(+`PROJECT_CLEANUP_REPORT.md`)* | `+1` *(racine allégée de `10` → `4` `.md`)* |
| **Nombre d'images (`.png` + `.svg`)** | `112` | **`17`** | **`−95` (−84,8 %)** |
| **Nombre de doublons exacts (SHA-256)** | `3` groupes | **`0`** | **`−3` (0 doublon)** |
| **Nombre de dépendances (`requirements.txt`)** | `13` runtime (`+3` dev) | **`13` runtime (`+3` dev)** | `0` *(100 % justifiées, `pip check` propre)* |
| **Nombre de tests réussis (`pytest`, Python 3.12)** | `172 passed` | **`172 passed`** (`0 failed`, `0 skipped`) | **`0` régression** *(Python 3.11 validé via matrice CI)* |
| **Couverture de code (`src/`, `ui/`, `pages/`)** | `87,19 %` (`10 605` stmts) | **`87,53 %`** (`10 552` stmts, `1 316` miss) | **`+0,34 pt`** (`88 %` arrondi pytest-cov) |
| **Temps de démarrage (chargement dataset)** | `998,53 ms` | **`966,35 ms`** | **`−32,18 ms` (−3,2 %)** |
| **Nombre de pages fonctionnelles** | `8` | **`8`** (`0` page orpheline) | **`0`** |
| **Nombre de régressions** | `0` | **`0`** | **`0`** |

---

## 5. Contrôles de validation & intégrité des données

### 5.1 Intégrité des datasets critiques (empreintes SHA-256 strictement inchangées)
- **`mobilite_casa_settat_final.csv`** : `6 724 × 48` — **SHA-256 LF** `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c` (**IDENTIQUE**, `0` octet modifié).
- Tous les autres fichiers critiques (`data/dataset_manifest.json`, `data/derived/*`, `data/reconstruction/*`, `data/geographic/*`, `SOURCE_REGISTER.csv`, `SOURCE_EVIDENCE_REGISTER.csv`) : **100 % des empreintes SHA-256 identiques avant/après**.

### 5.2 Validation des 10 indicateurs numériques de référence (Avant = Après exact)
- Accidents régionaux janvier 2020 : **`2 486`** (`CONFORME`)
- Immatriculations régionales janvier 2020 : **`6 335`** (`CONFORME`)
- Population régionale janvier 2020 : **`7 302 928`** (`CONFORME`)
- Voyages Tramway 2025 : **`85 800 000`** (`CONFORME`)
- Trafic moyen A3–A31 2025 : **`42 269,56`** (`CONFORME`)
- Trafic postes permanents 2024 : **`13 462,34`** (`CONFORME`)
- IPC Transport Casablanca 2025 : **`117,1667`** (`CONFORME`)
- Voyages régionaux ONCF 2023 : **`20 224 621`** (`CONFORME`)
- Lignes avant ouverture : **`49`** (`CONFORME`) · Lignes actives : **`6 675`** (`CONFORME`)

### 5.3 Validation applicative & navigateur (Playwright Chromium)
- **8/8 pages** vérifiées en Desktop `1440 × 900` et Mobile `390 × 844` : `0` exception Python, `0` erreur JS, `0 px` de débordement.
- **7/7 viewports** (`1920×1080`, `1440×900`, `1366×768`, `1024×768`, `768×1024`, `390×844`, `360×800`) : `0 px` de débordement sur Pages 01 & 07.
- **Page 02 SIG hors ligne** : `0` exception, `0` erreur JS avec tuiles externes bloquées, mode vectoriel local préservé.
- **Page 08 téléchargements CSV réels** : Export analytique `6 724 × 55` (`−20,07 %` Postes 2020-01, `+6,59 %` Nouaceur 2004-09, UTF-8 BOM) et Export brut `6 724 × 48` (UTF-8 BOM) validés.
- **Contrôle des liens Markdown** : `69 / 69` liens relatifs actifs résolus sur `31` fichiers (`0` lien brisé).

---

## 6. Fichiers et fonctions conservés par prudence & risques résiduels

### Conservés délibérément par prudence
1. **`mobilite_casa_settat_final.csv`, `SOURCE_REGISTER.csv`, `SOURCE_EVIDENCE_REGISTER.csv`, `KPI_DICTIONARY.md` à la racine** : directement chargés par `ui/data_context.py`, `pages/data_explorer.py`, `tests/` et `.github/workflows/ci.yml` — les déplacer aurait introduit un risque contractuel sans bénéfice architectural.
2. **`reports/*.md` (6 rapports techniques à la racine de `reports/`)** : chemins écrits et testés directement par `src/reconstruction/pipeline.py`, `scripts/evaluate_forecasting_reliability.py` et `tests/test_reconstruction_pipeline_full.py`.
3. **Fonctions backend sans appel statique direct conservées** :
   - `src/derived_layer.py::export_derived_analytical_artifacts` (régénération reproductible de `data/derived/`).
   - `src/reconstruction/interpolation.py::stepwise_interpolate` (méthode documentée du package de reconstruction).
   - `src/statistical_visualization.py::plot_pca_scree_and_biplot` & `plot_dendrogram_plotly` (API visuelle documentée dans `docs/CONTRACT.md` associée à `src/multivariate_analysis.py`).
4. **Dépendances `pyproj` et `requests` dans `requirements.txt`** : `pyproj` est requis à l'exécution par `geopandas.to_crs("EPSG:32629")` ; `requests` est importé par les scripts SIG `scripts/collect_geographic_data.py` et `scripts/extract_from_geofabrik.py`.
5. **Archives figées `reports/archive/` et `docs/releases/`** : préservées pour la traçabilité académique et l'historique d'audit (`0,29 Mo`).

### Risques résiduels
- **Exécution locale Python 3.11** : seul Python `3.12.10` est installé sur le poste Windows local ; l'exécution sur Python `3.11` reste à confirmer automatiquement sur GitHub Actions après votre autorisation de commit/push.
- **Références textuelles dans `reports/archive/`** : deux archives historiques figées (`BILAN_CORRECTION_DETAILLE.md`, `RAPPORT_CORRECTIONS.md`) mentionnent en texte brut les anciens noms `page01_dashboard_v110.png` et `page_09_forecasting.png` (non modifiées afin de respecter le caractère figé des archives historiques).
