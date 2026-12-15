# Changelog — Mobility Insights Casablanca–Settat

Toutes les évolutions notables du projet sont documentées ci-dessous.

## [1.1.0] — Consolidated Scientific Release (`feature/final-consolidated-release`)

### Added
- **Consolidation sélective définitive (`mobilite_casa_settat_final.csv`, SHA-256 `af24a1f1...`)** : 5 groupes directement validés ou comptablement exacts intégrés (`3 799` modifications primaires + `4 071` KPI dépendants recalculés) ; `462 / 462` observations officielles préservées bit-à-bit (`6,87 %` inchangé).
- **Package `src/reconstruction/` (12 modules) & CLI hors-ligne (`scripts/run_reconstruction_pipeline.py`)** : audit forensique, banc de `106` expériences de validation empirique sur 5 séries officielles, Denton–Cholette, Chow–Lin, Kalman RTS, arrondi entier Hamilton, calibration d'incertitude Moving-Block Bootstrap (`3 615` intervalles calibrés), sensibilité statistique.
- **Rapports scientifiques & audit final** : `reports/FINAL_DATASET_VALIDATION.md`, `reports/FINAL_RELEASE_AUDIT.md`, `reports/RECONSTRUCTION_BASELINE_AUDIT.md`, `reports/RECONSTRUCTION_VALIDATION.md`, `reports/DATASET_COMPARISON.md`, `reports/STATISTICAL_SENSITIVITY_ANALYSIS.md`, `reports/FORECASTING_RELIABILITY_COMPARISON.md`, `docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md`, `RELEASE_NOTES_v1.1.0.md`.
- **12 nouveaux tests scientifiques** dans `tests/test_reconstruction.py` portant la suite à **67 / 67 tests Pytest réussis**.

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
- **Suite de documentation complète** : `README.md` (diagrammes Mermaid & captures réelles), `docs/PROJECT_OVERVIEW.md`, `docs/ARCHITECTURE.md`, `docs/DATASET_DOCUMENTATION.md`, `docs/GIS_METHODOLOGY.md`, `docs/USER_GUIDE.md`, `docs/DEPLOYMENT.md`, `docs/ACADEMIC_REPORT.md`, `docs/PRESENTATION_OUTLINE.md`, `reports/FINAL_AUDIT.md`, `reports/MODEL_EVALUATION.md`, `reports/PERFORMANCE_BENCHMARK.md`, `reports/TEST_RESULTS.md`.
- **Tests automatisés (`55` tests Pytest)** couvrant SIG, statistiques, prévisions, anti-leakage, navigation et UI.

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
