> **Archive historique (v1.1.0 (309cb81) / 2026-12-19)** — Instantané figé. Pour l'état actuel vérifié des tests et de la couverture, consulter le [README.md](../../README.md) et la CI GitHub Actions.

# Rapport factuel des travaux réalisés — Mobility Insights (Casablanca–Settat)

> **Date d’inspection de l’espace de travail :** 19 décembre 2026  
> **Dépôt GitHub :** `https://github.com/Zakaria-codes/analyse.git`  
> **Branche active au moment de l’inspection :** `main` (synchronisée avec `origin/main` au commit `309cb81`, 37 commits au total, 137 fichiers suivis par Git, aucun tag Git créé).

---

## 1. Résumé du projet

**Mobility Insights — Casablanca–Settat** est une plateforme web analytique développée en Python et Streamlit dédiée à l’étude historique, territoriale, statistique et prédictive de la mobilité dans la région Casablanca–Settat sur la période **1960–2026**.

Dans son état actuel (`HEAD = 309cb81`, version documentée `v1.1.0`), le projet articule quatre piliers au sein d’une architecture multipage de **14 pages** regroupées en 5 catégories :
- **Business Intelligence** : tableaux de bord exécutifs, dynamiques temporelles, comparatifs modaux, trajectoires historiques, parc automobile/réseau routier/sécurité routière et cadrage démographique et économique (pages `01` et `03` à `07`).
- **Intelligence territoriale (SIG)** : cartographie interactive Folium reposant sur **12 couches vectorielles GeoJSON** vérifiées (OpenStreetMap/Geofabrik), couvrant les 9 préfectures/provinces, 15 itinéraires structurants et 220 stations/gares (page `02`).
- **Analyse statistique avancée** : moteur modulaire en 5 pôles (10 modules) couvrant statistiques descriptives, corrélations brutes/détrendées avec correction FDR, séries temporelles (STL, ACF/PACF, ADF/KPSS), tests d’hypothèses, régressions chronologiques, ACP/clustering et fiabilité (page `08`).
- **Modélisation prédictive et reconstruction historique** : moteur de prévision à 10 modèles avec séparation chronologique stricte et backtesting à origine glissante (page `09`), synthèse décisionnelle (page `10`), audit de fiabilité et traçabilité cellule par cellule (page `11`) et exploration/exportation (page `12`).

Le projet repose sur un **jeu de données de production unique** ([mobilite_casa_settat_final.csv](../../mobilite_casa_settat_final.csv)) de **6 724 observations mensuelles × 48 colonnes**, couvrant **16 segments analytiques**, **33 zones géographiques** et **18 sources institutionnelles** (HCP, Casa Transports, ONCF, ADM, NARSA, MEE/DGR, Gendarmerie Royale, M’dina Bus, Cour des Comptes, etc.).

---

## 2. Travaux réalisés

Pour respecter la traçabilité historique, les travaux sont distingués selon trois catégories : l’existant initial du dépôt, les évolutions commitées puis en cours dans l’espace de travail, et les éléments dont l’auteur réel ne peut être établi avec certitude.

### 2.1 Éléments déjà présents dans le dépôt avant les changements récents

1. **État initial du dépôt (commit `46af447`, `2026-12-14 19:29:38 UTC`)** :
   - Une application Streamlit monolithique dans [app.py](../../app.py) (`2 563` lignes).
   - Le jeu de données historique initial [mobilite_casa_settat_final.csv](../../mobilite_casa_settat_final.csv) (`6 724 × 48`, empreinte SHA-256 archivée `319a51493e65956644e8a98e065da75d8efdc348588f48228b879bac3202ca46`).
   - Un fichier [requirements.txt](../../requirements.txt) minimal de 3 lignes.
2. **Développements successifs antérieurs à la consolidation finale `v1.1.0` (commits `a9ee14d` à `c16d9ed`, du `2026-12-14 20:20 UTC` au `2026-12-15 11:52 UTC`)** :
   - **Design visuel initial et inventaire des 18 sources officielles** (`a9ee14d`).
   - **Module SIG et intelligence territoriale** (`3462552`, `20cc397`, `c8afe2a`, branche `feature/territorial-intelligence`) : collecte de 12 couches GeoJSON, table de correspondance territoriale (`data/geographic/territory_mapping.csv`), scripts de collecte et 10 tests SIG.
   - **Moteur d’analyse statistique avancée** (`7dbd3eb`, `7c86289`, `80633eb`, branche `feature/advanced-statistics`) : registre centralisé des indicateurs, 12 modules statistiques, 34 tests unitaires, audit statistique et contrat d’intégration.
   - **Refonte UI/UX multipage** (`a2a7123`, `984f755`, `3e7ba4e`, branche `feature/ui-ux-redesign`) : passage à `st.navigation` / `st.Page`, design system centralisé (`ui/`, `assets/styles.css`), filtres globaux partagés et réorganisation en 5 pôles statistiques.
   - **Module de prévision et ML** (`a39ed83`, `28748a7`, branche `feature/forecasting`) : package `src/forecasting/`, 10 modèles, features causales, backtesting rolling-origin, intervalles 80 % / 95 % et Page `09`.
   - **Préparation release `v1.0.0` sans Docker** (`d6d56a5` → `3d6c44d`, branche `feature/final-project-release`) : fixation exacte des 14 pages (`01`–`14`), workflow GitHub Actions Python natif, suppression de `Dockerfile` / `.dockerignore` (qui avaient été ajoutés en `7bcc49d` puis retirés en `3d6c44d`), documentation complète.
   - **Audit, validation et reconstruction historique** (`a1bd561` → `c16d9ed`, branche `feature/historical-reconstruction-validation`) : création du package `src/reconstruction/` (12 modules), exécution de 106 expériences empiriques sur les 5 séries officielles, génération d’un CSV candidat temporaire, calibration d’incertitude et analyse de sensibilité.

### 2.2 Modifications réellement effectuées dans la phase finale et l’espace de travail

1. **Consolidation sélective `v1.1.0` intégrée sur `main` (9 commits `18ec370` → `309cb81`, `2026-12-15 12:18 UTC`, branche `feature/final-consolidated-release`)** :
   - Remplacement contrôlé de [mobilite_casa_settat_final.csv](../../mobilite_casa_settat_final.csv) par la version consolidée (nouveau SHA-256 vérifié : `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706`).
   - Suppression du CSV candidat temporaire `data/reconstruction/mobilite_casa_settat_candidate.csv` de l’arbre de production (`18ec370`), tout en conservant sa trace dans l’historique Git (`a07ce7b`).
   - Recalcul algébrique des indicateurs dépendants affectés (`Usagers_ou_Vehicules_Jour_Estime`, `Indice_Frequentation_Base100`, `Variation_Mensuelle_Pct`, `Variation_Annuelle_Pct`) dans [src/reconstruction/pipeline.py](../../src/reconstruction/pipeline.py) (`805e10a`).
   - Recalcul des benchmarks de prévision et mise à jour des rapports scientifiques (`663b3e1`).
   - Suppression de `load_candidate_dataset()` dans [ui/data_context.py](../../ui/data_context.py) et des sélecteurs temporaires Original/Candidat dans les pages `08`, `09` et `12` (`31742a7`).
   - Finalisation de la Page `11` avec le bilan des décisions acceptées/rejetées et ajout des captures `v1.1.0` (`6a3c790`).
   - Mise à jour de [tests/test_reconstruction.py](../../tests/test_reconstruction.py), [.github/workflows/ci.yml](../../.github/workflows/ci.yml) et [requirements.txt](../../requirements.txt) (`a622b68`), puis de la documentation et du rapport académique en 25 sections (`8acacf9`, `6900924`, `309cb81`).
2. **Modification locale non commitée présente dans le working tree** :
   - [app.py](../../app.py) présente un diff non indexé (`1 insertion, 5 deletions`, dernière modification horodatée `2026-12-15 19:49:39`) correspondant à la suppression du bloc d’en-tête commenté de 5 lignes en haut du fichier (`# MOBILITY INSIGHTS — CASABLANCA–SETTAT ...`), sans incidence fonctionnelle apparente.
3. **Worktree secondaire existant sur la machine** :
   - `git worktree list` indique un second worktree à `C:/Users/PREDATOR/Desktop/analyse-codex` positionné sur `feature/data-science` (`a9ee14d`). Son contenu interne n’a pas été inspecté (`à confirmer`).

### 2.3 Actions ou décisions dont l’auteur ne peut pas être déterminé

- **Attribution individuelle des commits** : les 37 commits de l’historique portent tous la même identité Git configurée localement (`Zakaria-codes <zakaria.bachar.70@edu.uiz.ac.ma>`). L’historique Git ne permet pas de distinguer de manière vérifiable la répartition exacte des contributions entre plusieurs membres éventuels d’un groupe académique, ni la proportion exacte de code rédigé manuellement par rapport à une assistance automatisée (`à confirmer`).
- **Identité des membres du groupe et encadrement** : l'ancienne page `pages/about.py` (retirée lors de la consolidation en 8 pages, remplacée par [pages/data_explorer.py](../../pages/data_explorer.py)) contenait un espace réservé aux contributions du groupe mais ne mentionnait aucun nom d’étudiant, d’encadrant ni d’établissement (`à confirmer`).
- **Origine de la modification non commitée de `app.py`** : effectuée le `2026-12-15 19:49:39`, postérieurement au dernier push (`12:21 UTC`), sans trace d’auteur ou d’intention (`à confirmer`).
- **Construction initiale du CSV v1.0.0 (`46af447`)** : les scripts amont ayant assemblé le fichier initial `mobilite_casa_settat_final.csv` ne figurent pas dans le dépôt (`à confirmer`).

---

## 3. Fichiers ajoutés ou modifiés

Entre le commit initial `46af447` (3 fichiers) et `HEAD` `309cb81` (137 fichiers suivis par Git), **134 fichiers ont été ajoutés** et les **3 fichiers initiaux ont été modifiés** (`app.py`, `mobilite_casa_settat_final.csv`, `requirements.txt`). Un fichier temporaire (`data/reconstruction/mobilite_casa_settat_candidate.csv`) ainsi que des fichiers Docker temporaires (`Dockerfile`, `.dockerignore`) ont été créés puis supprimés dans des commits ultérieurs.

### Synthèse par répertoire

| Emplacement | Statut (vs `46af447`) | Contenu principal |
| --- | --- | --- |
| Racine | 3 modifiés, 9 ajoutés | [app.py](../../app.py) (`M`, + diff local non commité), [mobilite_casa_settat_final.csv](../../mobilite_casa_settat_final.csv) (`M`), [requirements.txt](../../requirements.txt) (`M`), [README.md](../../README.md), [CHANGELOG.md](../../CHANGELOG.md), [RELEASE_NOTES_v1.0.0.md](../../docs/releases/RELEASE_NOTES_v1.0.0.md), [RELEASE_NOTES_v1.1.0.md](../../docs/releases/RELEASE_NOTES_v1.1.0.md), [CONTRACT.md](../../docs/CONTRACT.md), [GEOGRAPHIC_MODULE.md](../../docs/GIS_METHODOLOGY.md), `requirements-backend.txt`, [.gitignore](../../.gitignore) |
| `pages/` | 14 ajoutés | `strategic_dashboard.py`, `territorial_analysis.py`, `temporal_dynamics.py`, `network_performance.py`, `historical_trends.py`, `road_safety.py`, `economic_context.py`, `statistical_intelligence.py`, `forecasting.py`, `analytical_summary.py`, `data_quality.py`, `data_explorer.py`, `methodology.py`, `about.py` |
| `ui/` & `assets/` | 14 ajoutés | Design system (`theme.py`, `components.py`, `chart_theme.py`, `navigation.py`, `filters.py`, `layouts.py`, `data_context.py`), feuille [assets/styles.css](../../assets/styles.css) et 5 captures PNG dans `assets/images/` |
| `src/` | 39 ajoutés | 5 modules SIG (`geo_*.py`, `section_09_territorial.py`), 13 modules statistiques (`indicator_registry.py`, `descriptive_statistics.py`, `correlation_analysis.py`, `time_series_analysis.py`, `seasonality_analysis.py`, `hypothesis_testing.py`, `regression_analysis.py`, `multivariate_analysis.py`, `statistical_*.py`), 8 modules prévision (`src/forecasting/*.py`), 13 modules reconstruction (`src/reconstruction/*.py`) |
| `data/` | 17 ajoutés | 12 couches GeoJSON + `sources.json` + `territory_mapping.csv` dans `data/geographic/` ; 3 fichiers CSV de traçabilité dans `data/reconstruction/` (`reconstruction_metadata.csv`, `reconstruction_validation_results.csv`, `reconstruction_change_log.csv`) |
| `scripts/` | 4 ajoutés | `collect_geographic_data.py`, `extract_from_geofabrik.py`, `run_reconstruction_pipeline.py`, `evaluate_forecasting_reliability.py` |
| `tests/` | 11 ajoutés | 11 suites Pytest (`test_geographic_data.py`, `test_statistical_*.py`, `test_descriptive_statistics.py`, `test_correlation_analysis.py`, `test_time_series_analysis.py`, `test_hypothesis_testing.py`, `test_regression_analysis.py`, `test_ui_redesign.py`, `test_forecasting.py`, `test_reconstruction.py`) |
| `docs/` & `reports/` | 24 ajoutés | 11 documents techniques/académiques (`docs/`) dont [ACADEMIC_REPORT.md](../../docs/ACADEMIC_REPORT.md) et [HISTORICAL_RECONSTRUCTION_METHODOLOGY.md](../../docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md) ; 13 rapports d’audit, d’évaluation et de tests (`reports/`) |
| `.github/` & `.streamlit/` | 2 ajoutés | [.github/workflows/ci.yml](../../.github/workflows/ci.yml), [.streamlit/config.toml](../../.streamlit/config.toml) |

---

## 4. Décisions techniques et méthodologiques

1. **Architecture à jeu de données unique et protection des observations officielles** :
   - Un seul CSV de production ([mobilite_casa_settat_final.csv](../../mobilite_casa_settat_final.csv)) est chargé centralement par [ui/data_context.py](../../ui/data_context.py). Les 3 CSV situés dans `data/reconstruction/` sont strictement des métadonnées de support et non un dataset alternatif.
   - Les **462 observations officielles ou calculées sur données réelles** (`420 Reelle_Officielle` + `42 Calculee_Donnees_Reelles`) sont verrouillées bit-à-bit. Le taux d’authenticité est maintenu explicitement à **6,87 %** avant et après consolidation (`93,13 %` d’observations mixtes, interpolées ou estimées).
2. **Consolidation sélective fondée sur la validation directe (et non sur des transferts inter-segments)** :
   - **Acceptées (`3 799` cellules primaires + `4 071` KPI dépendants synchronisés)** : `Securite_Routiere` (Denton–Cholette neutre + arrondi entier de Hamilton + réconciliation géographique régionale + Kalman RTS 2008–2011), `Contexte_Demographique` (interpolation linéaire intercensitaire sur les 4 zones multi-RGPH), `Bus_Casa` (Kalman RTS saisonnier 2014–2018 + Denton–Cholette sur blocs mixtes), `Trafic_Routier_Postes_Permanents` (PCHIP sur 29 mois intérieurs hors COVID 2020) et réconciliation comptable exacte `TCSP 2025` (`Tramway + Busway = TCSP Combiné = 110 000 000`).
   - **Rejetées (valeurs v1.0.0 préservées)** : `Tramway_Casa 2013–2024`, `Autoroute_A3_A31`, `Autoroutes_National_ADM`, `Train_National_ONCF`, les `209` modifications non validées de `Taux_Saturation_Pct`, ainsi que les indicateurs officiels (`IPC`), discrets (`Tarif_Moyen_MAD`, infrastructures) ou à unité ambiguë (`PIB_Regional_MDH`).
3. **Garde-fous statistiques et anti-double comptage** :
   - Registre centralisé ([src/indicator_registry.py](../../src/indicator_registry.py)) séparant strictement flux (`sum`), stocks (`last`) et taux/indices (`mean`), excluant `TCSP_Casa_Combine` et les benchmarks nationaux (`Train_National_ONCF`, `Autoroutes_National_ADM`) des agrégats régionaux, et isolant les variables macro diffusées sur des segments non natifs.
4. **Protocole de prévision sans fuite temporelle** :
   - Séparation chronologique **Train / Validation / Test final intact**, features causales (`lag <= t - 1`), backtesting rolling-origin aligné sur **fin d’année civile (décembre)** pour les séries mensuelles désagrégées à partir de bilans annuels, calibration pré-test hybride des intervalles 80 % / 95 % et règle de parcimonie privilégiant les baselines simples sur séries majoritairement reconstruites.
5. **Quantification d’incertitude sans bornes arbitraires** :
   - Aucune marge forfaitaire (`±10 %` / `±20 %`) ; les **3 615 intervalles calibrés** à 80 % dans [reconstruction_metadata.csv](../../data/reconstruction/reconstruction_metadata.csv.gz) reposent sur les résidus empiriques des expériences de validation (Moving-Block Bootstrap $b = 3$) ou sur l’écart-type a posteriori Kalman RTS ; les autres cellules sont explicitement marquées indisponibles.
6. **Compatibilité d’exécution native sans Docker** :
   - Déploiement ciblé en Python/Streamlit natif (Streamlit Community Cloud, `streamlit>=1.36.0`). Des implémentations NumPy/SciPy exactes ont été retenues pour certains algorithmes statistiques/ML afin d’assurer l’exécution sur postes Windows soumis à une politique *Application Control* bloquant certaines extensions Cython `.pyd`.

---

## 5. Tests et validations, avec leurs résultats exacts

> **Note de méthode :** Aucun test n’a été relancé durant l’inspection du 19 décembre 2026. Les résultats ci-dessous proviennent exclusivement des rapports versionnés présents dans le dépôt (`reports/`), dont les horodatages datent du **15 décembre 2026** (antérieurement à la modification locale non commitée de 5 lignes de commentaires dans `app.py`).

### 5.1 Suite de tests automatisés ([TEST_RESULTS.md](./TEST_RESULTS.md))
- **Commande documentée :** `python -m pytest tests/ -v` (Python `3.12.10`, Pytest `9.2.0`, exécutée le `2026-12-15`).
- **Résultat exact enregistré :** **67 passed, 0 failed, 0 skipped** en **`12,15 s`** sur 11 modules (`test_reconstruction.py` : 12, `test_geographic_data.py` : 10, `test_statistical_validation.py` : 8, `test_forecasting.py` : 6, `test_correlation_analysis.py` : 5, `test_descriptive_statistics.py` : 5, `test_time_series_analysis.py` : 5, `test_ui_redesign.py` : 5, `test_hypothesis_testing.py` : 4, `test_statistical_reliability.py` : 4, `test_regression_analysis.py` : 3).
- **Couverture de code (`pytest-cov`) :** non mesurée localement (`pytest_cov_installed: False` dans le rapport) ; configurée dans `.github/workflows/ci.yml`, dont l’exécution sur les serveurs GitHub reste **à confirmer**.

### 5.2 Validation empirique de la reconstruction ([RECONSTRUCTION_VALIDATION.md](../RECONSTRUCTION_VALIDATION.md) & [FINAL_DATASET_VALIDATION.md](./FINAL_DATASET_VALIDATION.md))
- **106 expériences reproductibles** (`seed = 42`) sur les 5 séries officielles vérifiées :
  - `Bus_Casa` (72 mois officiels, lacunes 1m–12m) : Kalman RTS saisonnier `sMAPE = 5,39 %` vs linéaire `8,54 %` (`+37,0 %`).
  - `Postes Permanents` (42 mois réels) : désagrégation TMJA Denton–Cholette neutre `11,13 %` vs pro-rata `17,42 %` (`+36,1 %`) ; lacunes PCHIP `6,95 %` vs complétion saisonnière `11,08 %`.
  - `Securite_Routiere` (36 mois officiels) : Denton–Cholette neutre + Hamilton `16,76 %` vs pro-rata 2007 `23,10 %` (`+27,4 %`).
  - `Contexte_Demographique` (10 holdouts RGPH) : linéaire `9,08 %` vs PCHIP `11,97 %` (`+24,2 %`).
  - `IPC Transport Casablanca` (100 % officiel, non modifié) : Chow–Lin avec auxiliaire `IPC_Carburants` `0,61 %` vs uniforme `1,71 %`.
- **Contrôles d’intégrité vérifiés sur le fichier actuel** :
  - SHA-256 vérifié le 19/12/2026 sur [mobilite_casa_settat_final.csv](../../mobilite_casa_settat_final.csv) : `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706` (conforme à `CONSOLIDATED_CSV_SHA256`).
  - Violations physiques/comptables ramenées à zéro selon [FINAL_DATASET_VALIDATION.md](./FINAL_DATASET_VALIDATION.md) : décimales interdites `1 490 → 0`, sommes annuelles non entières `91 → 0`, écart régional sécurité routière `0,40 → 0,00`, écart mensuel max TCSP 2025 `520 → 0 voyageur`, modifications non validées de saturation `0`.

### 5.3 Évaluation des modèles prédictifs ([MODEL_EVALUATION.md](../MODEL_EVALUATION.md) & [FORECASTING_RELIABILITY_COMPARISON.md](../FORECASTING_RELIABILITY_COMPARISON.md))
- **IPC Transport — Casablanca (100 % officiel, `n = 116`)** : Moyenne mobile, `Test MASE = 0,901`, `IC 80/95 = 66,7 / 75,0 %`, largeur `7,5 %`.
- **Demande Tramway — Casablanca (0,6 % officiel, `n = 157`)** : Naïf (persistance), `Test MASE = 1,488` (vs `2,798` en v1.0.0), `IC 80/95 = 100,0 / 100,0 %`, largeur `88,7 %`.
- **Trafic Autoroutes A3–A31 (0,0 % officiel, `n = 108`)** : Random Forest (CART), `Test MASE = 1,008` (vs `1,050`), `IC 80/95 = 41,7 / 91,7 %` (vs `0,0 / 8,3 %`), largeur `24,7 %`.
- **Demande Bus — Grand Casablanca (25,0 % officiel)** : Holt-Winters (amorti), `Test MASE = 0,235` (vs `1,107`), `IC 80/95 = 91,7 / 100,0 %`, largeur `18,1 %`.
- **Demande Busway — Casablanca (`n = 22`)** : Moyenne mobile, `Test MASE = 0,228`, `IC 80/95 = 100,0 / 100,0 %`.

### 5.4 Performances et validation navigateur ([PERFORMANCE_BENCHMARK.md](./PERFORMANCE_BENCHMARK.md) & [FINAL_RELEASE_AUDIT.md](./FINAL_RELEASE_AUDIT.md))
- **Mesures locales enregistrées (2026-12-15)** : chargement CSV `1 551,9 ms` (`< 5 ms` en cache), 12 couches SIG `386,3 ms`, audit statistique `4 039,0 ms`, pipeline prédictif 10 modèles `20,48 s`, tas Python `83,3 Mo` courant / `86,7 Mo` pic, assets embarqués `12,61 Mo`.
- **QA navigateur enregistrée** : 14/14 pages et 5 résolutions (`1920×1080`, `1440×900`, `1366×768`, `768×1024`, `390×844`) validées le `2026-12-15` avec `0` exception Streamlit, `0` erreur console et `0` débordement horizontal.
- **Audit final de publication ([FINAL_RELEASE_AUDIT.md](./FINAL_RELEASE_AUDIT.md))** : `23 / 24` critères `PASSED`, `1 / 24` `PARTIALLY VERIFIED` (CI GitHub Actions distante non vérifiée).

---

## 6. Problèmes, limites et points restant à traiter

### 6.1 Limites scientifiques et données
- **Proportion majoritaire de données reconstruites (`93,13 %`)** : seules `462` observations sur `6 724` (`6,87 %`) sont des relevés mensuels directs officiels ou calculés sur comptages réels.
- **Séries sans banc mensuel officiel direct** : `Tramway_Casa 2013–2024`, `Autoroute_A3_A31`, `TNR_Casa_Settat`, `Immatriculations_Nouvelles` et `Taxi_Casa` ne disposent pas d’une validation mensuelle directe ; leurs prévisions mesurent l’adéquation à des cibles reconstruites.
- **Anomalie d’unité sur `PIB_Regional_MDH`** : la colonne contient la part en `%` du PIB national (`31,3–32,3 %`) et non des millions de dirhams ; elle a été laissée intacte faute de série officielle complète en MDH.
- **Indépendance atténuée du jeu de test 2025** : déjà observé en v1.0.0 (partiellement compensé par la validation chronologique imbriquée `-12 mois`).
- **Limites SIG** : couches OpenStreetMap actuelles (non historiques année par année) et tampons d’accessibilité euclidiens (vol d’oiseau, sans graphe piéton).

### 6.2 Points techniques et organisationnels restant à traiter
- **Modification locale non commitée dans [app.py](../../app.py)** : trancher si la suppression des 5 lignes d’en-tête commenté doit être annulée ou commitée (et relancer `pytest` après décision).
- **CI GitHub Actions distante & couverture de code** : vérifier sur GitHub l’issue réelle du workflow [.github/workflows/ci.yml](../../.github/workflows/ci.yml) sur `main` (`309cb81`) et récupérer les pourcentages `pytest-cov` (`à confirmer`).
- **Tag de version et déploiement** : aucun tag Git (`v1.0.0` / `v1.1.0`) n’existe actuellement (`git tag -l` vide) ; l’état d’un éventuel déploiement sur Streamlit Community Cloud reste `à confirmer`.
- **Hygiène du dépôt et branches locales** : 7 branches de travail locales et un worktree secondaire (`C:/Users/PREDATOR/Desktop/analyse-codex` sur `feature/data-science`) subsistent localement ; de même, `requirements-backend.txt` coexiste avec [requirements.txt](../../requirements.txt) (héritage de la phase statistique).
- **Espace groupe (`pages/about.py`, consolidée dans [pages/data_explorer.py](../../pages/data_explorer.py))** : les noms des membres du groupe, leurs contributions nominatives et d’éventuels documents académiques restent à renseigner (`à confirmer`).

---

## 7. Références vérifiables

### Fichiers principaux du projet
- Point d’entrée et configuration : [app.py](../../app.py), [requirements.txt](../../requirements.txt), [.streamlit/config.toml](../../.streamlit/config.toml), [.github/workflows/ci.yml](../../.github/workflows/ci.yml)
- Jeu de données unique et métadonnées de support : [mobilite_casa_settat_final.csv](../../mobilite_casa_settat_final.csv), [data/reconstruction/reconstruction_metadata.csv](../../data/reconstruction/reconstruction_metadata.csv.gz), [data/reconstruction/reconstruction_validation_results.csv](../../data/reconstruction/reconstruction_validation_results.csv), [data/reconstruction/reconstruction_change_log.csv](../../data/reconstruction/reconstruction_change_log.csv.gz), [data/geographic/sources.json](../../data/geographic/sources.json)
- Modules cœur : [ui/data_context.py](../../ui/data_context.py), [ui/navigation.py](../../ui/navigation.py), [src/indicator_registry.py](../../src/indicator_registry.py), [src/forecasting/backtesting.py](../../src/forecasting/backtesting.py), [src/reconstruction/pipeline.py](../../src/reconstruction/pipeline.py), [src/reconstruction/provenance.py](../../src/reconstruction/provenance.py)
- Documentation et rapports de validation : [README.md](../../README.md), [CHANGELOG.md](../../CHANGELOG.md), [RELEASE_NOTES_v1.1.0.md](../../docs/releases/RELEASE_NOTES_v1.1.0.md), [docs/ACADEMIC_REPORT.md](../../docs/ACADEMIC_REPORT.md), [docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md](../../docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md), [FINAL_DATASET_VALIDATION.md](./FINAL_DATASET_VALIDATION.md), [FINAL_RELEASE_AUDIT.md](./FINAL_RELEASE_AUDIT.md), [TEST_RESULTS.md](./TEST_RESULTS.md), [MODEL_EVALUATION.md](../MODEL_EVALUATION.md), [PERFORMANCE_BENCHMARK.md](./PERFORMANCE_BENCHMARK.md)

### Commits jalons de l’historique Git
- `46af447` — `dataset et 1ere essaye de app streamlit` (`2026-12-14 19:29 UTC`)
- `a9ee14d` — `Improve UI design system, charts, responsive layout, and add official data sources table` (`2026-12-14 20:20 UTC`)
- `c8afe2a` — `Complete Section 09 Territorial Intelligence GIS data, map polish, and validation` (`2026-12-15 00:32 UTC`)
- `80633eb` — `test(docs): add 34 statistical unit tests, audit report, methodology docs & integration contract` (`2026-12-15 01:04 UTC`)
- `3e7ba4e` — `test(docs): add UI/UX regression tests, before/after audit report & updated README` (`2026-12-15 01:36 UTC`)
- `28748a7` — `feat(ui): activate Page 09 forecasting dashboard, add unit tests & methodology docs` (`2026-12-15 10:48 UTC`)
- `3d6c44d` — `chore(cloud): remove Docker files/references and optimize native Streamlit Community Cloud config` (`2026-12-15 11:12 UTC`)
- `c16d9ed` — `docs: document reconstruction methodology` (`2026-12-15 11:52 UTC`)
- `18ec370` → `309cb81` — Série de 9 commits de consolidation `v1.1.0` (`2026-12-15 12:18 UTC`, `HEAD = 309cb81` : `fix(data): finalize consolidated production dataset, SHA-256 provenance and validation report`)

### Commandes de vérification utilisées ou pertinentes
```powershell
git status -sb
git branch -vv
git worktree list
git tag -l
git log --all --graph --format="%h | %ad | %an <%ae> | %d %s" --date=iso
git diff app.py
git diff --name-status 46af447..HEAD
Get-FileHash .\mobilite_casa_settat_final.csv -Algorithm SHA256
# Commandes de ré-exécution :
python -m pytest tests/ -v
python -m streamlit run app.py
```
