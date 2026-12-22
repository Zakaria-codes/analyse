# Changelog — Mobility Insights Casablanca–Settat

Toutes les évolutions notables du projet sont documentées ci-dessous. Pour l'état actuel vérifié des tests, de la couverture et du lint, consulter le [README.md](README.md) et la CI `.github/workflows/ci.yml`.

## [1.2.0] — 2026-12-22 — Consolidation post-audit (`AUD-001` à `AUD-066`) & assainissement du dépôt

### Added
- **Couche analytique dérivée réversible (`src/derived_layer.py`, `data/derived/`, v1.2.0)** : recalcul des `515` taux d'urbanisation interpolés incohérents (`0` ligne officielle modifiée, écart max `0,0109 pp`), variations calendaires recalculées et double export brut v1.1.0 / analytique v1.2.0 sur la Page 12.
- **Contrôles de contrats et `AppTest` 14 pages** : `tests/test_audit_contracts.py` (`38` tests, dont les `15` contrôles indépendants) et `tests/test_pages_apptest.py` (`16` tests), portant la suite vérifiée à **155 passed, 0 failed, 0 skipped** (**71 %** de couverture combinée `src/ui/pages`, **0 erreur** `ruff` sur `E9,F63,F7,F82,F841`).
- **Standards de dépôt & gouvernance** : ajout de `LICENSE` (MIT) et `pyproject.toml` (métadonnées SemVer `1.2.0`, configuration `pytest` et `ruff`), durcissement `.gitignore` / `.gitattributes` (`*.gz binary`), suppression de l'ancien `requirements-backend.txt`.
- **Traçabilité consolidée** : `CORRECTION_STATUS.csv` (66 constats uniques), `SOURCE_REGISTER.csv` (jointure verbatim 18/18), `data/reconstruction/` régénéré (`112` tests de validation, `15 929` métadonnées, `7 870` cellules au journal) et réorganisation documentaire (`docs/releases/`, `reports/archive/`).

### Changed
- **Optimisation des artefacts volumineux sans Git LFS** : compression déterministe `.csv.gz` (compatible `pd.read_csv`, CI GitHub Actions et Streamlit Community Cloud) de `reconstruction_metadata.csv.gz`, `reconstruction_change_log.csv.gz` et `mobilite_casa_settat_analytique.csv.gz` (`13,42 Mo → 443 Ko`, soit **−96,7 %**), tout en conservant `mobilite_casa_settat_final.csv` en clair et intact.

### Fixed
- **5 défauts P0 résolus et vérifiés** : somme multi-zones `Train_Regional_ONCF` (`AUD-001`), cohérence urbanisation sur couche dérivée (`AUD-002`), blocage du mélange `voyageurs/jour` vs `véhicules/jour` (`AUD-003`), clés 4-uplets de validation/calibration (`AUD-004`), compatibilité plancher `Streamlit 1.36.0` jusqu'à `1.68.0` (`AUD-005`).
- **Statistiques, prévisions, SIG & UI** : découpages CV internes par dates calendaires entières, réglage prédictif imbriqué sans fuite, `sigma_pretest` gelé, porte de qualification opérationnelle, caches SIG empreintés SHA-256, chargement paresseux Pages 09/10, contrastes `#132F3E`, balises `<h1>`/`<h2>` accessibles et quota d'upload `15 Mo`.

## [1.1.0] — Consolidated Scientific Release (`feature/final-consolidated-release`)

### Added
- **Consolidation sélective définitive (`mobilite_casa_settat_final.csv`, SHA-256 `af24a1f1...`)** : 5 groupes directement validés ou comptablement exacts intégrés (`3 799` modifications primaires + `4 071` KPI dépendants recalculés) ; `462 / 462` observations officielles préservées bit-à-bit (`6,87 %` inchangé).
- **Package `src/reconstruction/` (12 modules) & CLI hors-ligne (`scripts/run_reconstruction_pipeline.py`)** : audit forensique, banc de `106` expériences de validation empirique sur 5 séries officielles, Denton–Cholette, Chow–Lin, Kalman RTS, arrondi entier Hamilton, calibration d'incertitude Moving-Block Bootstrap (`3 615` intervalles calibrés), sensibilité statistique.
- **Rapports scientifiques & audit final (instantané v1.1.0)** : `reports/archive/FINAL_DATASET_VALIDATION.md`, `reports/archive/FINAL_RELEASE_AUDIT.md`, `reports/RECONSTRUCTION_BASELINE_AUDIT.md`, `reports/RECONSTRUCTION_VALIDATION.md`, `reports/DATASET_COMPARISON.md`, `reports/STATISTICAL_SENSITIVITY_ANALYSIS.md`, `reports/FORECASTING_RELIABILITY_COMPARISON.md`, `docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md`, `docs/releases/RELEASE_NOTES_v1.1.0.md`.
- **12 nouveaux tests scientifiques** dans `tests/test_reconstruction.py` (instantané historique v1.1.0 : 67 tests à cette date ; voir `README.md` pour le compteur courant vérifié).

### Changed
- **Architecture à jeu de données unique** : suppression du CSV candidat temporaire de l'arbre de production (`data/reconstruction/mobilite_casa_settat_candidate.csv`, préservé dans l'historique Git) et suppression des sélecteurs temporaires Original/Candidat dans `ui/data_context.py`, `pages/statistical_intelligence.py`, `pages/forecasting.py` et `pages/data_explorer.py`.
- **Page `11 — Fiabilité et traçabilité des données`** : communication complète de la consolidation v1.1.0 (provenance cellule par cellule, 106 tests empiriques, tableau des décisions acceptées/rejetées).
- **Moteur prédictif (`src/forecasting/`)** : alignement automatique du backtesting rolling-origin sur fins d'année civile (décembre) pour les séries reconstruites, calibration hybride pré-test (Validation multi-pas + Backtesting) et règle de parcimonie renforcée (`Tramway MASE 2,798 → 1,488`, `A3–A31 IC 95 % 8,3 % → 91,7 %`, `Bus MASE 1,107 → 0,235`).
- **Rapport académique (`docs/ACADEMIC_REPORT.md`)** : restructuré en 25 sections complètes avec résultats et captures réels v1.1.0.
- **`requirements.txt` & CI** : `streamlit>=1.36.0` et vérification automatique du SHA-256 consolidé et de l'absence de CSV candidat temporaire dans `.github/workflows/ci.yml`.

### Fixed
- **1 490 comptages décimaux interdits** et **91 sommes annuelles non entières** sur `Securite_Routiere` corrigés à `0` (avec écart géographique régional `0,40 → 0,00` et élimination de la corrélation artificielle `Accidents vs Décès` `r = +0,824 → -0,256`).
- **Écart mensuel TCSP 2025** (`TCSP_Casa_Combine − (Tramway + Busway)`) ramené de `520` à `0` voyageur.
- **Rejet explicite des 209 modifications non validées de `Taux_Saturation_Pct`** et des transferts inter-segments non validés (`Tramway 2013–2024`, `Autoroute_A3_A31`, `ADM`, `ONCF National`).

## [1.0.0] — Release Candidate (`3d6c44d`)

### Added
- **Architecture finale 14 pages (`01`–`14`)** : réorganisation complète en 5 catégories métier sans aucun module vide ni lien mort.
- **Module Prévisions & ML (`09 — Prévisions et intelligence prédictive`, `src/forecasting/`)** : 10 modèles (Naive, Seasonal Naive, Moving Average, SES, Holt-Winters, ARIMA, SARIMA, SARIMAX, Random Forest, GBDT régularisé L2 + Prophet optionnel), features causales zéro-leakage, split Train/Validation/Test intact, backtesting à origine glissante, intervalles 80/95 % pré-test, sensibilité aux données reconstruites et projections annuelles 2030 conditionnelles.
- **Synthèse décisionnelle transversale (`10 — Synthèse analytique et recommandations`)** : intégration BI + SIG + Statistiques + Prévisions et tableau de recommandations exportable.
- **CI/CD & Préparation Cloud** : `.github/workflows/ci.yml` (Python 3.11 & 3.12 natif), configuration `.streamlit/config.toml` et bornage mémoire des caches pour déploiement direct sur **Streamlit Community Cloud**.
- **Suite de documentation complète (instantané v1.0.0)** : `README.md` (diagrammes Mermaid & captures réelles), `docs/PROJECT_OVERVIEW.md`, `docs/ARCHITECTURE.md`, `docs/DATASET_DOCUMENTATION.md`, `docs/GIS_METHODOLOGY.md`, `docs/USER_GUIDE.md`, `docs/DEPLOYMENT.md`, `docs/ACADEMIC_REPORT.md`, `docs/PRESENTATION_OUTLINE.md`, `reports/archive/FINAL_AUDIT.md`, `reports/MODEL_EVALUATION.md`, `reports/archive/PERFORMANCE_BENCHMARK.md`, `reports/archive/TEST_RESULTS.md`.
- **Tests automatisés (instantané historique v1.0.0)** : 55 tests initiaux couvrant SIG, statistiques, prévisions, anti-leakage, navigation et UI (voir `README.md` pour l'état courant vérifié).

### Changed
- **Refonte UI/UX multipage** (`ui/`, `assets/styles.css`) : design system centralisé (`DM Sans`, Navy `#132F3E`, Teal `#0F766E`, Amber `#C97A1D`), exécution paresseuse réduisant le chargement initial de `6,81 s` à `2,56 s` (−62,4 %) et la hauteur d'accueil de `14 571 px` à `2 306 px` (−84,2 %).
- **Analyse statistique (`08`)** : réorganisation des 10 analyses en 5 pôles thématiques à exécution paresseuse.
- **Prévision (`09`)** : formulaire explicite `st.form` évitant les ré-entraînements involontaires, courbe distincte des prédictions Validation, sélection composite Validation + Backtesting.

### Fixed
- Calibration des intervalles futurs `sigma_fut` rendue 100 % pré-test (exclusion stricte des résidus du jeu Test final).
- Transparence du libellé GBDT : affiché `GBDT régularisé L2 (NumPy/SciPy)` lorsque `xgboost` natif n'est pas chargé.
- Callback `on_click` pour la réinitialisation des filtres globaux (élimination de `StreamlitWidgetAlreadyInstantiatedError`).
- Clés uniques sur chaque `st.plotly_chart` de la Page 09 (élimination de `StreamlitDuplicateElementId`).
- Gestion des colonnes booléennes et datetime dans l'audit statistique (`src/statistical_validation.py`).
- Contraste des placeholders multiselect dans la barre latérale sombre et repli automatique sur tablette/mobile (`initial_sidebar_state="auto"`).

## [0.3.0] — Module Analyse Statistique Avancée (`80633eb`)
- Ajout des 12 modules statistiques (`src/indicator_registry.py` à `src/statistical_dashboard.py`), 34 tests unitaires, audit statistique et méthodologie.

## [0.2.0] — Module SIG & Intelligence Territoriale (`c8afe2a`)
- Collecte vérifiée de 12 couches GeoJSON OpenStreetMap, normalisation des 33 zones (`territory_mapping.csv`), carte Folium multi-modes et 10 tests géographiques.

## [0.1.0] — Tableau de bord initial & Charte visuelle
- Tableau de bord historique consolidé (`1960–2026`), palette institutionnelle et inventaire des 18 sources officielles.
