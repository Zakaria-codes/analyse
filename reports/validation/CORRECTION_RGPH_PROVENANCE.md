# Rapport de correction — Gouvernance et traçabilité primaire RGPH 2024

> **Projet :** Mobility Insights — Casablanca–Settat (`v1.2.0`)  
> **Date d'exécution :** 22 décembre 2026  
> **Source primaire contrôlée :** Haut-Commissariat au Plan (HCP) du Maroc — *Population légale du Royaume du Maroc selon les résultats du RGPH 2024*, classeur officiel `https://www.hcp.ma/file/242341`, feuille `Population_légale`, SHA-256 vérifié `7e9d3d402cc2fd0d9c4fc941c4f23c6a5e5ddcbefbba80b7540267f8e2728dca`.  
> **Intégrité du dataset brut :** `mobilite_casa_settat_final.csv` strictement intact (`6 724 × 48`, SHA-256 LF `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`).

---

## 1. Anomalies reproduites avant correction

1. **Contradiction Interface Page 08 ↔ Export analytique CSV :** `pages/data_explorer.py` affichait `9` lignes primaires vérifiées (via `src/provenance.py`), tandis que `src/derived_layer.py::build_analytical_export_df()` utilisait une table `prov_map` concurrente qui classait ces 9 mêmes lignes RGPH 2024 en `"Donnée déclarée officielle sans document primaire disponible"`.
2. **Absence de contrôle sur les valeurs réelles (vulnérabilité à la falsification) :** `src/provenance.py` attribuait `OFFICIELLE_PRIMAIRE_VERIFIEE` uniquement sur la présence du triplet `(Segment, Zone, Date == 2024-09)` sans comparer les valeurs numériques à un référentiel primaire. Une modification artificielle de `+1` habitant ou `+1` ménage conservait abusivement le statut primaire vérifié.
3. **Absence de référentiel primaire versionné et populations urbaines RGPH 2024 non intégrées en couche dérivée :** les 9 valeurs officielles de population urbaine présentes dans le classeur HCP (`Population_légale!D179:D187`, somme `5 633 748` hab., taux régional calculé `73,27 %`) étaient absentes (`NaN`) dans la base brute et dans la couche analytique dérivée.
4. **Ambiguïté ligne vs cellule :** l'interface ne distinguait pas assez visiblement le nombre de *lignes contenant des cellules vérifiées* (`9`) du nombre exact de *cellules vérifiées* (`18` en brut / `27` en couche dérivée), risquant une généralisation implicite aux 48 colonnes.

---

## 2. Vérification cryptographique de la source primaire HCP RGPH 2024

Le classeur officiel `https://www.hcp.ma/file/242341` (`166 693` octets) a été téléchargé et contrôlé cryptographiquement (hors dépôt, dans le répertoire temporaire de vérification) :

- **Empreinte SHA-256 calculée :** `7e9d3d402cc2fd0d9c4fc941c4f23c6a5e5ddcbefbba80b7540267f8e2728dca` — **concordance exacte (100 %)** avec la référence d'audit.
- **Date de publication (métadonnée OOXML `dcterms:modified`) :** `2024-11-22`.
- **Feuille extraite :** `Population_légale` (`D91:D99` Population totale, `E91:E99` Ménages, `D179:D187` Population urbaine ; totaux de contrôle `D90 = 7 688 967`, `E90 = 2 021 032`, `D178 = 5 633 748`).
- **Référentiel primaire versionné créé dans le dépôt :**
  - [data/primary_sources/hcp/rgph_2024_manifest.json](../../data/primary_sources/hcp/rgph_2024_manifest.json) (métadonnées complètes, URL, SHA-256, coordonnées Excel, méthode d'extraction, conditions de réutilisation)
  - [data/primary_sources/hcp/rgph_2024_reference.csv](../../data/primary_sources/hcp/rgph_2024_reference.csv) (27 cellules primaires vérifiées : 9 territoires × 3 indicateurs)
  - [reports/validation/RGPH_VERIFICATION_RESULTS.csv](RGPH_VERIFICATION_RESULTS.csv) (40 contrôles complets : 27 cellules primaires HCP + 9 taux d'urbanisation calculés + 4 totaux régionaux — **40/40 `CONFORME`**).

### 2.1. Tableau de concordance des 9 territoires et des totaux régionaux (`2024-09`)

| Territoire | Cellules HCP (`Population_légale`) | Population totale (Brut & Dérivée) | Ménages (Brut & Dérivée) | Population urbaine (Brut = NaN · Dérivée = Officielle vérifiée) | Taux d'urbanisation calculé (`CALCULEE_SUR_REELLES`) |
| --- | --- | ---: | ---: | ---: | ---: |
| Préfecture de Casablanca | `D91` / `E91` / `D179` | 3 218 036 | 909 829 | 3 218 036 | 100,00 % |
| Préfecture de Mohammadia | `D92` / `E92` / `D180` | 514 057 | 137 265 | 397 315 | 77,29 % |
| Province d'El Jadida | `D93` / `E93` / `D181` | 914 367 | 221 678 | 376 148 | 41,14 % |
| Province de Nouaceur | `D94` / `E94` / `D182` | 672 324 | 183 539 | 572 840 | 85,20 % |
| Province de Médiouna | `D95` / `E95` / `D183` | 345 787 | 88 190 | 173 968 | 50,31 % |
| Province de Benslimane | `D96` / `E96` / `D184` | 279 517 | 69 353 | 152 178 | 54,44 % |
| Province de Berrechid | `D97` / `E97` / `D185` | 640 657 | 160 957 | 405 860 | 63,35 % |
| Province de Settat | `D98` / `E98` / `D186` | 652 292 | 148 224 | 247 089 | 37,88 % |
| Province de Sidi Bennour | `D99` / `E99` / `D187` | 451 930 | 101 997 | 90 314 | 19,98 % |
| **Total Région Casablanca–Settat** | `D90` / `E90` / `D178` | **7 688 967** | **2 021 032** | **5 633 748** | **73,27 %** |

---

## 3. Architecture centralisée et évolution du schéma d'export

### 3.1. Vérification primaire stricte à 8 conditions (`src/provenance.py`)

Une cellule ne reçoit `OFFICIELLE_PRIMAIRE_VERIFIEE` via `verify_cells_against_primary_reference()` que si **les 8 conditions cumulatives** sont satisfaites :
1. Organisme identifié dans le référentiel et le manifeste ;
2. Source documentaire (`Source_Reference`) conforme à la liste officielle HCP RGPH ;
3. Territoire (`Zone`) correspondant exactement ;
4. Période (`Date`) correspondant exactement (`2024-09`) ;
5. Indicateur (`column`) correspondant exactement ;
6. Unité compatible avec `CANONICAL_PRIMARY_UNITS` (`habitants` / `ménages`) ;
7. Valeur numérique finie exactement égale à `Valeur_Officielle` (`|v - ref| <= 1e-6`, et colonne absente de `KPI_Estimes`) ;
8. Version de preuve (`Proof_Version = hcp-rgph2024-v1.0.0`) et empreinte SHA-256 documentaire (`≥ 32` caractères) présentes.

Toute altération (`+1` habitant, `+1` ménage, mauvaise source, mauvaise date, mauvais territoire ou `NaN`) retire immédiatement `OFFICIELLE_PRIMAIRE_VERIFIEE` (et retire également `CALCULEE_SUR_REELLES` au taux d'urbanisation dérivé si la population totale est altérée).

### 3.2. Couche dérivée distincte & séparation observation / calcul (`src/derived_layer.py`)

- **CSV brut (`mobilite_casa_settat_final.csv`) et Export Brut (`build_raw_export_df`) :** strictement `6 724 × 48` colonnes, `Population_Urbaine` et `Taux_Urbanisation_Pct` restaurés à leurs valeurs sources (`NaN` sur les 9 lignes RGPH 2024).
- **Couche dérivée (`apply_derived_analytical_layer`, version `1.2.1-derived`) :**
  - Intègre les 9 valeurs officielles vérifiées de `Population_Urbaine` **uniquement sur `2024-09`** (strictement **0 extrapolation** vers `2024-08`, `2024-10`, `2024-11` ou `2024-12`), classées `OFFICIELLE_PRIMAIRE_VERIFIEE`.
  - Calcule `Taux_Urbanisation_Pct = round(100 * Population_Urbaine / Population_Totale, 2)` sur ces 9 lignes, classé `CALCULEE_SUR_REELLES` (explicitement distingué de la population urbaine observée).
  - Préserve intacte la réconciliation AUD-002 des `515` lignes historiques interpolées (`urbanization_cells_recalculated = 515`, `urbanization_max_delta_after_pp = 0,010907 pp`).
  - Artefacts régénérés sous [data/derived/](../../data/derived/) (`mobilite_casa_settat_analytique.csv.gz`, `derived_change_log.csv`, `derived_provenance.csv`, `derived_manifest.json`).
- **Évolution documentée du schéma d'Export Analytique (`build_analytical_export_df`) :**
  - **Avant :** `54` colonnes (`48` brutes + `5` dérivées + `Provenance_Ligne`) / `55` sur Page 08 avec `Methode_Effective_Cellule`.
  - **Après :** `58` colonnes moteur / `59` colonnes sur Page 08 (`48` brutes + `7` dérivées incluant `Population_Urbaine_Source` et `RGPH2024_Urban_Derived_Flag` + `3` traçabilité primaire `Provenance_Ligne`, `Champs_Verifies_Primaire`, `Reference_Preuve_Primaire` + `Methode_Effective_Cellule`). Aucune colonne existante n'a été supprimée ni renommée.

---

## 4. Comparaison avant / après (gouvernance & cohérence UI ↔ Export)

| Critère | Avant correction | Après correction |
| --- | --- | --- |
| Libellé `Provenance_Ligne` des 9 lignes RGPH 2024 dans l'Export Analytique | `"Donnée déclarée officielle sans document primaire disponible"` (**contradictoire avec UI**) | `"Donnée officielle avec document primaire vérifié (cellules vérifiées : Population_Totale;Nombre_Menages;Population_Urbaine)"` (**100 % aligné UI**) |
| Champs vérifiés et preuve documentaire dans l'export | Absents | `Champs_Verifies_Primaire` + `Reference_Preuve_Primaire` (`https://www.hcp.ma/file/242341`, `Population_légale`, cellules exactes, `sha256:7e9d3d402cc2`, `hcp-rgph2024-v1.0.0`) |
| Test `+1` habitant / `+1` ménage sur copie de test | Conservait abusivement `OFFICIELLE_PRIMAIRE_VERIFIEE` | Perd automatiquement `OFFICIELLE_PRIMAIRE_VERIFIEE` → `OFFICIELLE_DECLAREE_SANS_DOCUMENT` |
| Distinction lignes vs cellules (base complète, 31 col. indicateurs = 208 444 cellules) | Affichait uniquement `9` sans décompte cellulaire | **CSV brut :** `9` lignes / `18` cellules vérifiées · `9 640` déclarées sans preuve · `380` calculées · `34 777` reconstruites · `490` zéros pré-ouverture.<br>**Couche dérivée :** `9` lignes / `27` cellules vérifiées · `9 640` déclarées sans preuve · `389` calculées · `34 777` reconstruites · `490` zéros pré-ouverture |
| Population urbaine RGPH 2024 (`2024-09`) | `NaN` partout | **Brut :** `NaN` (intact) · **Dérivée :** `5 633 748` hab. (`9/9` territoires, `OFFICIELLE_PRIMAIRE_VERIFIEE`) + taux `73,27 %` (`CALCULEE_SUR_REELLES`) |
| Registres sources (`SOURCE_REGISTER.csv`, `SOURCE_EVIDENCE_REGISTER.csv`) | `hcp.ma` générique sans URL de classeur ni SHA-256 | URL exacte `https://www.hcp.ma/file/242341`, feuille `Population_légale`, plages `D91:E99` & `D179:D187`, SHA-256 vérifié et lien vers `data/primary_sources/hcp/` |

---

## 5. Validation réelle par Playwright, Pytest et Ruff

### 5.1. Téléchargement réel depuis l'interface Streamlit (Playwright Chromium — Page 08 `/donnees-methodologie`)

Exécution réelle sur serveur Streamlit local (`Python 3.12.10`, `Streamlit 1.69.0`, Chromium headless `1440 × 900`) :

- **Page 01 (`/tableau-de-bord`) & Page 05 (`/contexte-demographique-economique`) :** chargées sans erreur, affichage des marqueurs RGPH 2024 (`Population_Urbaine` / `Taux_Urbanisation_Pct`) et du bandeau `9 ligne(s) (27 cell.)` confirmé.
- **Filtre global de fiabilité (`ui/filters.py`, `ui/data_context.py`, `ui/theme.py`) :** aligné sur le moteur unique `classify_row_provenance_detailed()` ; la sélection `"Officielle vérifiée (document primaire HCP)"` isole strictement les **9 lignes RGPH 2024**, et `"Zéro structurel pré-ouverture (hors service)"` isole strictement les **49 lignes pré-ouverture**.
- **Page 08 — Onglet 1 (*Explorateur & Export CSV*) :**
  - Bandeau de fiabilité affiché : `Primaires vérifiées : 9 ligne(s) (27 cell.)` et `Lignes pré-ouverture (exploitation nulle) : 49`.
  - Téléchargement réel de **`mobilite_casa_settat_analytique_filtre.csv`** : encodage **UTF-8 BOM (`True`)**, dimensions **`6 724 × 59`**, exactement **`9`** lignes RGPH 2024 portant `Donnée officielle avec document primaire vérifié (cellules vérifiées : Population_Totale;Nombre_Menages;Population_Urbaine)`, `Champs_Verifies_Primaire == "Population_Totale;Nombre_Menages;Population_Urbaine"`, `Reference_Preuve_Primaire` contenant `https://www.hcp.ma/file/242341` et `7e9d3d402cc2`, `0` mention `"sans document primaire"`, sommes exactes `7 688 967` hab., `2 021 032` ménages, `5 633 748` urbains et `73,27 %`.
  - Téléchargement réel de **`mobilite_casa_settat_brut_fidele_filtre.csv`** : encodage **UTF-8 BOM (`True`)**, dimensions **`6 724 × 48`**, `0` valeur non nulle dans `Population_Urbaine` et `Taux_Urbanisation_Pct` sur les 9 lignes RGPH 2024 (intégrité brute préservée).
- **Page 08 — Onglet 2 (*Qualité & Reconstruction*) :** présence vérifiée de la section *Traçabilité au niveau cellule vs niveau ligne* et du compteur `9 l. (27 cell. vérif.)`.
- **Page 08 — Onglet 3 (*Méthodologie & Sources*) :** présence vérifiée du bloc *Contrôle primaire versionné — HCP RGPH 2024* et de l'URL officielle `https://www.hcp.ma/file/242341`.

### 5.2. Suite automatisée, qualité et intégrité

- **Tests ciblés (`pytest tests/test_provenance_integrity.py -v`) :** **11 passed, 0 failed** (couvrant les 8 conditions complètes du référentiel primaire, les 6 tests de falsification, le filtre sidebar de fiabilité, la Page 05 et la cohérence Page 08 ↔ Export).
- **Suite complète (`pytest tests/ -v --cov=src --cov=ui --cov=pages --cov-report=term-missing`) :** **183 passed, 0 failed, 0 skipped**, couverture combinée **87,76 %** (`88 %` arrondi — `src/provenance.py` **92 %**, `pages/data_explorer.py` **96 %**).
- **Ruff (`python -m ruff check .`) :** **0 erreur**.
- **CSV brut original :** `mobilite_casa_settat_final.csv` strictement inchangé (`6 724 × 48`, SHA-256 LF `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`).

---

## 6. Limites résiduelles honnêtement maintenues

1. **Recensements historiques (1960–2014) et autres organismes :** seules les 27 cellules RGPH 2024 (18 brutes + 9 urbaines dérivées) disposent d'un classeur primaire officiel contrôlé par SHA-256 ; les autres observations étiquetées `Reelle_Officielle` (`9 640` cellules : IPC HCP, Bus 2006–2013, RGPH antérieurs, etc.) restent explicitement qualifiées `OFFICIELLE_DECLAREE_SANS_DOCUMENT`.
2. **Non-redistribution du classeur `.xlsx` brut :** le classeur binaire HCP n'est pas embarqué dans le dépôt Git ; seule la table structurée de référence (`rgph_2024_reference.csv`) et le manifeste cryptographique (`rgph_2024_manifest.json`) sont versionnés, permettant à tout auditeur de re-télécharger `https://www.hcp.ma/file/242341` et de vérifier le SHA-256.
3. **Couverture temporelle de `Population_Urbaine` :** l'intégration porte strictement sur le mois de recensement `2024-09` (aucune extrapolation vers les autres mois de 2024 n'a été générée).
