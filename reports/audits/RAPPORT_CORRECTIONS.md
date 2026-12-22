# Rapport Détaillé des Corrections — Mobility Insights Casablanca–Settat (`v1.2.0`)

Ce rapport documente de manière factuelle et vérifiable l'ensemble des **18 constats suivis** (`COR-001` à `COR-018`, correspondant à l'ensemble des anomalies identifiées lors de l'audit initial `75/100` sur le commit `8033cf4`), avec pour chaque entrée : problème initial, gravité, cause racine, fichiers modifiés, modification effectuée, test ajouté, résultat avant/après et statut final conforme à la nomenclature obligatoire.

> **Synthèse des statuts (18 constats)** :
> - **`CORRIGÉ ET TESTÉ`** : **16** (`COR-001` à `COR-008`, `COR-010` à `COR-017`)
> - **`CORRIGÉ PARTIELLEMENT`** : **1** (`COR-009` — architecture de provenance cellulaire en 9 catégories et registre de preuves livrés et testés, mais taux structurel de 93,13 % de séries non directes dépendant de sources externes)
> - **`BLOQUÉ PAR SOURCE EXTERNE`** : **1** (`COR-018` — documents primaires mensuels opérateurs non publiés en accès ouvert ou non archivés)
> - **`NON CORRIGÉ` / `À VÉRIFIER`** : **0**

---

### `COR-001` — Pipeline CI en échec (`assert len(ACTIVE_PAGES) == 14`) & divergence Ruff
- **Problème initial** : Le workflow `.github/workflows/ci.yml` échouait systématiquement sur `assert len(ACTIVE_PAGES) == 14` depuis la refonte à 8 pages (`8033cf4`), et sa règle Ruff différait de `pyproject.toml`.
- **Gravité** : `P0`
- **Cause racine** : Assertion héritée de l'ancienne architecture à 14 pages non mise à jour ; absence de `pip check` et de smoke `AppTest` de `app.py`.
- **Fichier concerné** : `.github/workflows/ci.yml`
- **Modification effectuée** : Remplacement par une validation complète des **8 pages uniques, 4 catégories, 1 page par défaut, 8 scripts existants**, de l'invariant `Busway 2021 == 0 réseau en service`, d'un smoke réel `AppTest.from_file("app.py")`, de `python -m ruff check .`, de `python -m pip check` et du relèvement du seuil `--cov-fail-under=70`.
- **Test ajouté** : Exécution locale du smoke CI (`LOCAL_CI_SMOKE_PASSED`) + `tests/test_remediation_suite.py::test_phase10_entrypoint_app_py_and_page06_lazy_modules_and_page08_single_year`.
- **Résultat avant correction** : Échec CI garanti (`AssertionError: 8 != 14`) ; 3 imports inutilisés non bloqués en CI.
- **Résultat après correction** : Smoke CI vert (`LOCAL_CI_SMOKE_PASSED`), `ruff check .` = `0` erreur, `pip check` = propre.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-002` — Élargissement silencieux hors filtres (`len(filtered_df) < 24`) en Page 01
- **Problème initial** : Sur une petite sélection (ex. `Tramway` + `2025`, 12 lignes), la Page 01 retombait silencieusement sur `df_full` et affichait des recommandations/constats sur Busway, TNR ou IPC absents des filtres.
- **Gravité** : `P0`
- **Cause racine** : `used_full_fallback = len(filtered_df) < 24` et appel `_cached_stat_insights(df_full, ...)` dans `pages/strategic_dashboard.py`.
- **Fichier concerné** : `pages/strategic_dashboard.py`
- **Modification effectuée** : Suppression totale du repli silencieux vers `df_full` ; extraction de `compute_strategic_scope_metrics()` strictement sur `filtered_df` ; message explicite lorsque l'effectif est insuffisant ; isolation d'une comparaison régionale complète optionnelle dans un expander dédié avec case opt-in et export CSV séparé (`constats_reference_regionale_hors_filtres.csv`).
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase3_page01_strict_scope_sizes_no_silent_fallback` (paramétré sur `0, 1, 11, 12, 23, 24` observations) + `test_phase3_page01_apptest_tramway_2025_and_busway_2021`.
- **Résultat avant correction** : Tramway 2025 déclenchait des constats Busway/TNR/IPC.
- **Résultat après correction** : `0` recommandation ni constat sur un segment absent de la sélection sur tous les cas limites (`0` à `24` obs., mono-mois, mono-année, mono-territoire, mono-réseau).
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-003` — Compteur de réseaux actifs & zéros structurels pré-ouverture (Page 01)
- **Problème initial** : La sélection `Busway` + `2021` affichait « 1 réseau actif » et « 100 % données directes », alors que le Busway n'a ouvert qu'en mars 2024 et que les 12 lignes de 2021 sont des zéros structurels pré-ouverture.
- **Gravité** : `P0`
- **Cause racine** : Comptage brut `nunique()` sur `Segment` sans contrôle des dates de mise en service ni exclusion des 49 zéros pré-ouverture.
- **Fichiers concernés** : `src/provenance.py`, `pages/strategic_dashboard.py`, `ui/chart_theme.py`
- **Modification effectuée** : Centralisation des dates d'ouverture (`SERVICE_OPENING_DATES`), détection exacte des 49 zéros pré-ouverture (`is_pre_service_structural_zero_mask` : 11 Tramway `< 2012-12` + 38 Busway `< 2024-03`, tout en conservant les vrais zéros observés après ouverture), et comptage des réseaux réellement en service (`count_operational_networks`).
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase2_pre_service_zeros_and_operational_networks` + `VALIDATION_KPI.csv::KPI-16`.
- **Résultat avant correction** : `Busway + 2021` = `1 réseau actif`, `100 % données directes`.
- **Résultat après correction** : `Busway + 2021` = **`0 réseau en service`**, **`0,0 %` directes actives**, **`12` zéros structurels pré-ouverture** ; `Nouaceur 2016` décès = `0,0833/mois` intact.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-004` — Fenêtre commune de saturation codée en dur (« 22 mois »)
- **Problème initial** : La légende de saturation en Page 01 affichait en dur `22 mois actifs` même lorsqu'une seule année (`12` mois) ou un seul mois (`1` mois) était sélectionné.
- **Gravité** : `P0`
- **Cause racine** : Chaîne statique dans `pages/strategic_dashboard.py` et seuil `>= 2` mois dans `compute_common_window_saturation`.
- **Fichiers concernés** : `pages/strategic_dashboard.py`, `ui/chart_theme.py`
- **Modification effectuée** : Calcul dynamique de `n_common_months` (`>= 1` mois commun supporté, métadonnées `is_short_window` et `single_mode_only`), injecté dans tous les KPI, titres, graphiques et exports.
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase3_dynamic_common_window_saturation`.
- **Résultat avant correction** : Texte figé « 22 mois » quelle que soit la plage filtrée.
- **Résultat après correction** : `2024-03 → 2025-12` = **`22 mois`** (TNR `91,99 %`, Busway `74,35 %`, A3–A31 `56,02 %`, Tramway `53,84 %`) ; `2025` = **`12 mois`** ; `2025-06` = **`1 mois`**.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-005` — Colonnes de variations recalculées omises de l'export CSV analytique (Page 08)
- **Problème initial** : `Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct` et `Base_Variation_Recalculee` étaient calculées en mémoire mais filtrées hors du fichier CSV téléchargé par l'utilisateur.
- **Gravité** : `P0`
- **Cause racine** : Inclusion de `DERIVED_HELPER_COLS` dans la liste d'exclusion `INTERNAL_HELPER_COLS` lors de la préparation de l'export.
- **Fichiers concernés** : `src/derived_layer.py`, `pages/data_explorer.py`
- **Modification effectuée** : Création de `build_raw_export_df` (`6 724 × 48` valeurs originales intactes) et `build_analytical_export_df` (`6 724 × 55` incluant `Taux_Urbanisation_Pct_Source`, `Taux_Urbanisation_Derived_Flag`, `Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct`, `Base_Variation_Recalculee`, `Provenance_Ligne` et `Methode_Effective_Cellule`) + bouton de téléchargement direct du fichier brut original exact `mobilite_casa_settat_final.csv` (UTF-8 BOM).
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase4_raw_and_analytical_csv_exports_roundtrip` + vérification par **téléchargement réel Chromium** (`VALIDATION_EXPORTS.csv`).
- **Résultat avant correction** : Export analytique dépourvu des variations recalculées.
- **Résultat après correction** : `7/7 CONFORME` sur les fichiers réellement téléchargés dans Chromium (`Postes Permanents 2020-01` = **`−20,07 %`** recalculée vs **`−65,96 %`** historique ; `Nouaceur 2004-09` = **`+6,59 %`** vs **`0,00 %`** ; `1 761 / 5 259` divergences MoM et `1 553 / 4 467` YoY documentées ; UTF-8 BOM `True`).
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-006` — Période trompeuse (`2004–2023`) et omission de la corrélation intra-territoire
- **Problème initial** : La corrélation `Immatriculations ↔ Accidents` était présentée sur `2004–2023` (union des deux variables) sans afficher les 3 années réellement communes ni la corrélation après centrage territorial (`+0,027`).
- **Gravité** : `P0`
- **Cause racine** : `period_start`/`period_end` calculés avant l'intersection non nulle dans `build_aligned_indicator_panel()`, et synthèse tronquée dans `src/statistical_insights.py`.
- **Fichiers concernés** : `src/correlation_analysis.py`, `src/statistical_insights.py`
- **Modification effectuée** : Calcul strict sur les lignes appariées non nulles (`common_years`, `missing_years`, `n_common_months`, `n_common_territories`, `n_paired_obs`, `paired_period_label`) ; restitution simultanée des 3 coefficients (`brut`, `Δ1`, `centré intra-territoire`), mention explicite de la sélection `max-de-4` et suppression des formulations sur-confiantes.
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase5_paired_correlation_exact_years_and_three_coefficients`.
- **Résultat avant correction** : Affichait `2004–2023` sans corrélation intra-territoire.
- **Résultat après correction** : Affiche exactement **`2016, 2017 et 2020 (36 mois communs ; lacune 2018–2019)`**, `7` territoires, `252` obs. appariées (`238` différenciées), **`+0,868` brut / `+0,356` Δ1 / `+0,027` intra-territoire**.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-007` — Verdict trompeur de sensibilité (`394,1 %`) sur un seul mois de lancement Tramway
- **Problème initial** : La Page 06 affichait « Sensibilité élevée : 394,1 % » sur le Tramway en comparant 157 mois (`2012–2025`) à un unique mois direct (`2012-12`, ouverture de T1).
- **Gravité** : `P0`
- **Cause racine** : Absence de seuil minimal d'effectif officiel et de recouvrement temporel dans `compare_reliability_modes_sensitivity()`.
- **Fichiers concernés** : `src/statistical_reliability.py`, `src/statistical_dashboard.py`
- **Modification effectuée** : Ajout des critères `min_official_obs = 12` et `min_overlap_ratio = 0,10` + colonne `Période couverte` ; verdict explicite `« Comparaison non concluante — observations officielles insuffisantes ou périodes non comparables. »` lorsque la comparaison est insuffisante.
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase5_sensitivity_sufficiency_0_1_and_12_official_months` + contrôle Chromium Page 06.
- **Résultat avant correction** : Alerte « Sensibilité élevée : 394,1 % » sur 1 mois officiel.
- **Résultat après correction** : Tramway (1 mois direct) affiche « Comparaison non concluante... » (vérifié unitairement et dans Chromium) ; Bus (72 mois directs) reste concluant.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-008` — Statut « Qualifié » codé en dur, bandeau découplé du modèle affiché & absence multi-périodes (Page 07)
- **Problème initial** : `_get_ui_catalog()` affichait `"100 % Officiel · Qualifié"` même à 24 mois ou en fréquence annuelle ; le bandeau reflétait `best_key` au lieu du modèle choisi `sel_m` ; aucune contre-épreuve multi-périodes n'était visible.
- **Gravité** : `P0`
- **Cause racine** : Libellé statique en dur et évaluation limitée au dernier holdout sur le seul modèle gagnant.
- **Fichiers concernés** : `pages/forecasting.py`, `src/forecasting/backtesting.py`, `src/forecasting/evaluation.py`, `src/forecasting/data_preparation.py`
- **Modification effectuée** : Suppression de tout `"Qualifié"` codé en dur ; ajout de la métrique `bias` ; implémentation de `evaluate_model_qualification()` sur **6 statuts explicites** calculés par modèle (`qualification_by_model`), horizon, fraîcheur et part reconstruite ; déplacement du sélecteur `sel_m` au-dessus du bandeau ; intégration en direct dans l'onglet 2 de `run_multi_period_backtest_evaluation()` sur les 4 fenêtres disjointes IPC.
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase6_dynamic_qualification_and_no_hardcoded_qualifie` + `test_phase6_ipc_4_window_multi_period_reproducible` + `BENCHMARK_PREVISIONS.csv`.
- **Résultat avant correction** : IPC Transport affiché « Qualifié » en dur quelle que soit la configuration.
- **Résultat après correction** : Contre-épreuve 4 fenêtres reproduite exactement (`1,402 / 2,292 / 1,000 / 0,994` → agrégé **`1,252`**) ; IPC Transport dynamiquement classé **`Scénario exploratoire`** ; `Naïf`, `24m`, `60m` et `YS` jamais qualifiés ; séries reconstruites classées **`Scénario rétrospectif conditionnel`**.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-009` — Provenance cellulaire en 9 catégories & assainissement des libellés sources
- **Problème initial** : Qualification principalement au niveau ligne, 49 zéros pré-ouverture confondus avec des mesures directes, absence de registre externe de preuves documentaires, et libellés UI ambigus (`100 % officiel`).
- **Gravité** : `P1`
- **Cause racine** : Absence d'un module centralisé de qualification cellulaire et de registre de preuves documentaires externes.
- **Fichiers concernés** : `src/provenance.py`, `SOURCE_EVIDENCE_REGISTER.csv`, `ui/components.py`, `ui/data_context.py`, `ui/theme.py`, `pages/data_explorer.py`
- **Modification effectuée** : Création de `src/provenance.py` (9 catégories explicites, protection stricte de `KPI_Estimes`, 18 cellules RGPH 2024 vérifiées HCP), création et affichage en Page 08 de `SOURCE_EVIDENCE_REGISTER.csv` (12 entrées, 14 colonnes), correction des libellés UI ambigus.
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase2_cell_provenance_9_categories_and_kpi_estimes`.
- **Résultat avant correction** : Aucune séparation des 9 niveaux de provenance ni registre de preuves externes.
- **Résultat après correction** : Système de provenance et transparence UI 100 % corrigés et testés ; le taux structurel de `93,13 %` non directes demeure inchangé faute de documents mensuels primaires ouverts (d'où le statut honnête partiel).
- **Statut final** : `CORRIGÉ PARTIELLEMENT`

---

### `COR-010` — Imports inutilisés détectés par Ruff complet
- **Problème initial** : 3 imports inutilisés (`MODEL_TIERS` dans `pages/forecasting.py`, `callout_box` dans `pages/strategic_dashboard.py`, `format_number` dans `pages/temporal_dynamics.py`).
- **Gravité** : `P1`
- **Cause racine** : Nettoyage incomplet après refactorisation.
- **Fichiers concernés** : `pages/forecasting.py`, `pages/strategic_dashboard.py`, `pages/temporal_dynamics.py`, `src/section_09_territorial.py`
- **Modification effectuée** : Suppression des imports morts et utilisation effective de `callout_box` en Page 01.
- **Test ajouté** : `python -m ruff check .` intégré en CI.
- **Résultat avant correction** : 3 erreurs `F401`.
- **Résultat après correction** : `All checks passed!` (`0` erreur).
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-011` — Surcharge initiale de la Page 06 (16 graphiques Plotly au 1er rendu)
- **Problème initial** : Les 4 onglets `st.tabs` construisaient 16 graphiques Plotly dès le premier chargement de la Page 06.
- **Gravité** : `P1`
- **Cause racine** : Exécution avide de tous les blocs `st.tabs` par Streamlit.
- **Fichier concerné** : `src/statistical_dashboard.py`
- **Modification effectuée** : Conversion en sélecteur de module à la demande (`st.radio(horizontal=True)`) + case à cocher opt-in pour les 2 graphiques ECDF/quantiles dans l'expander replié (aucune fonctionnalité supprimée).
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase10_entrypoint_app_py_and_page06_lazy_modules_and_page08_single_year` + benchmarks Chromium & Python (`PERFORMANCE_AVANT_APRES.md`).
- **Résultat avant correction** : `16` graphiques Plotly au 1er rendu (`1 086,4 ms` de calcul serveur).
- **Résultat après correction** : **`2` graphiques Plotly** au 1er rendu (**−87,5 %**), calcul serveur initial réduit à **`174,3 ms`** (**−84,0 %**).
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-012` — Erreur JS SIG hors ligne & précisions cartographiques (Page 02)
- **Problème initial** : Blocage des tuiles externes générant une erreur JS `Event` sans solution vectorielle locale hors ligne.
- **Gravité** : `P1`
- **Cause racine** : Absence de gestionnaire `tileerror` sur Folium et de fond vectoriel 100 % local.
- **Fichiers concernés** : `src/geo_visualization.py`, `src/section_09_territorial.py`
- **Modification effectuée** : Ajout du 5e fond **`Fond vectoriel local (hors ligne)`** rendu en Plotly local WGS84 (`build_offline_vector_plotly_map`, zéro requête externe), ajout du gestionnaire JS `tileerror` (`#mi-offline-tile-banner`) sur les fonds Folium en ligne, et mentions explicites sur les points/quais OSM, linéaires aller-retour, dates inconnues et tampons euclidiens.
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase8_gis_offline_basemap_and_guard` + test Chromium hors ligne (`browser_e2e_report.json`).
- **Résultat avant correction** : Erreur JS `Event` hors ligne, pas de mode vectoriel local.
- **Résultat après correction** : **`0` exception, `0` erreur JS** en mode tuiles bloquées dans Chromium, et carte vectorielle locale 100 % fonctionnelle hors ligne.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-013` — Responsive mobile (`360–1920 px`), libellés tronqués & noms internes
- **Problème initial** : Libellés IPC tronqués à `390 px`, code interne `Tramway_Casa` visible sur Page 06, gestion insuffisante de `inf`/`NaN` et absence de breakpoint `360 px`.
- **Gravité** : `P1`
- **Cause racine** : Libellés trop longs dans les `selectbox`, absence de mapping `MODE_NAMES` sur le boxplot/table Page 06 et CSS mobile incomplet.
- **Fichiers concernés** : `assets/styles.css`, `pages/forecasting.py`, `src/statistical_dashboard.py`, `ui/chart_theme.py`
- **Modification effectuée** : Libellés IPC raccourcis sans perte de sens, mapping `MODE_NAMES` intégral sur Page 06, sanitisation systématique de `inf`/`-inf`/`NaN`/`None` en `—`, renforcement CSS `<=480 px` et `<=375 px`.
- **Test ajouté** : `tests/test_remediation_suite.py::test_phase9_formatting_never_exposes_inf_or_nan` + Playwright **7 viewports** (`1920×1080`, `1440×900`, `1366×768`, `1024×768`, `768×1024`, `390×844`, `360×800`).
- **Résultat avant correction** : Libellés tronqués sur 390 px et `Tramway_Casa` brut en Page 06.
- **Résultat après correction** : **`0 px` de débordement** sur les **7 viewports**, `no_raw_tramway_casa_code = True`, libellés IPC lisibles intégralement sur `390×844`.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-014` — Couverture de tests insuffisante sur modules critiques (`74,37 %`)
- **Problème initial** : Modules critiques sous-couverts (`pipeline.py` 0 %, `validation.py` 19 %, `audit.py`/`comparison.py`/`sensitivity.py`/`method_selection.py` 0 %, `ui/filters.py` 44 %) ; 150 tests au total.
- **Gravité** : `P1`
- **Cause racine** : Absence de tests couvrant le pipeline complet de reconstruction isolé, les cas limites de filtres et les exports.
- **Fichiers concernés** : `tests/test_remediation_suite.py`, `tests/test_reconstruction_pipeline_full.py`, `tests/test_pages_apptest.py`
- **Modification effectuée** : Conservation intégrale des 150 tests existants et ajout de **22 nouveaux tests** de non-régression, d'intégration, de filtres, d'exports, de prévisions multi-périodes et de reconstruction isolée.
- **Test ajouté** : Suite complète `pytest --cov=src --cov=ui --cov=pages --cov-report=term-missing`.
- **Résultat avant correction** : `150 passed`, couverture `74,37 %`.
- **Résultat après correction** : **`172 passed, 0 failed, 0 skipped`**, couverture **`87,19 %`** (`10 605` instructions, `1 359` manquées ; `pipeline.py` `94 %`, `validation.py` `98 %`, `audit.py` `97 %`, `comparison.py` `95 %`, `method_selection.py` `97 %`, `sensitivity.py` `94 %`, `ui/filters.py` `85 %`, `ui/navigation.py` `100 %`).
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-015` — Documentation active désynchronisée (anciennes 14 pages & compteurs obsolètes)
- **Problème initial** : `README.md`, `CHANGELOG.md`, `CONTRACT.md`, `docs/*` et `INVENTAIRE_APP.*` mentionnaient encore 14 pages, `155` tests / `71 %`, d'anciennes routes et des formulations ambiguës.
- **Gravité** : `P1`
- **Cause racine** : Mise à jour documentaire non exécutée après le commit `8033cf4`.
- **Fichiers concernés** : `README.md`, `CHANGELOG.md`, `CONTRACT.md`, `KPI_DICTIONARY.md`, `KPI_VALIDATION.csv`, `docs/PROJECT_OVERVIEW.md`, `docs/ARCHITECTURE.md`, `docs/USER_GUIDE.md`, `docs/DEPLOYMENT.md`, `docs/DATASET_DOCUMENTATION.md`, `docs/STATISTICAL_METHODOLOGY.md`, `docs/FORECASTING_METHODOLOGY.md`, `docs/GIS_METHODOLOGY.md`, `docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md`, `docs/ACADEMIC_REPORT.md`, `docs/PRESENTATION_OUTLINE.md`, `INVENTAIRE_APP.md`, `INVENTAIRE_APP.csv`
- **Modification effectuée** : Synchronisation complète sur les **8 pages / 4 catégories**, distinction claire moteur (10 modèles / 13 séries) vs UI (6 MS / 5 YS / 7 séries), 16 nouvelles captures réelles desktop/mobile dans `docs/screenshots/` et 3 visuels actualisés dans `assets/images/`.
- **Test ajouté** : Vérification automatique de 100 % des liens relatifs Markdown.
- **Résultat avant correction** : Multiples contradictions 14 vs 8 pages et `155` vs `150` tests.
- **Résultat après correction** : **0 contradiction, 0 lien brisé** sur l'ensemble des documents actifs.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-016` — Absence de fichier de versions reproductibles
- **Problème initial** : Aucun fichier de contraintes figées pour reproduire exactement l'environnement validé.
- **Gravité** : `P2`
- **Cause racine** : Seul `requirements.txt` avec bornes souples était versionné.
- **Fichiers concernés** : `constraints-py312.txt`, `README.md`, `docs/DEPLOYMENT.md`
- **Modification effectuée** : Génération de `constraints-py312.txt` (60 paquets figés depuis le venv propre Python 3.12.10) validé par `pip check`.
- **Test ajouté** : `python -m pip check` + 172 tests en venv propre.
- **Résultat avant correction** : Pas de fichier de versions reproductibles.
- **Résultat après correction** : `constraints-py312.txt` livré et vérifié sans conflit.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-017` — Reproductibilité isolée de la reconstruction historique & analyse démographique territoriale
- **Problème initial** : Nécessité de re-vérifier le pipeline complet en dossier isolé (112 expériences, 462 obs. protégées, 20,5 % d'intervalles calibrés) et de publier les erreurs démographiques par territoire.
- **Gravité** : `P2`
- **Cause racine** : Absence de test automatisé du pipeline complet et de tableau territorial détaillé dans les rapports.
- **Fichiers concernés** : `tests/test_reconstruction_pipeline_full.py`, `VALIDATION_SCIENTIFIQUE.md`, `docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md`
- **Modification effectuée** : Ré-exécution isolée (`seed=42`, `3,95 s`), création du test d'intégration `tmp_path`, publication des erreurs par territoire (`Grand Casablanca`, `Mohammedia`, `Médiouna`, `Nouaceur`) sur 4 méthodes et confirmation du marquage `Indisponible (non calibrable)`.
- **Test ajouté** : `tests/test_reconstruction_pipeline_full.py` (2 tests complets).
- **Résultat avant correction** : `pipeline.py` à `0 %` de couverture, pas de ventilation démographique territoriale publiée.
- **Résultat après correction** : `112/112` essais reproduits à l'identique, `462/462` officielles intactes, `20,49 %` calibrées, `pipeline.py` à `94 %` de couverture.
- **Statut final** : `CORRIGÉ ET TESTÉ`

---

### `COR-018` — Sources primaires mensuelles opérateurs non disponibles en accès ouvert
- **Problème initial** : Les archives PDF/tableaux mensuels bruts des opérateurs (Casa Transports mensuel, TNR, MEE/DGR postes permanents bruts, NARSA provincial mensuel, extraction brute IPC 2017–2026, Bus/Taxis) ne sont pas publiés en accès ouvert mensuel ni archivés dans le dépôt.
- **Gravité** : `P2`
- **Cause racine** : Contrainte externe de disponibilité des données publiques marocaines.
- **Fichiers concernés** : `SOURCE_EVIDENCE_REGISTER.csv`, `SOURCE_REGISTER.csv`
- **Modification effectuée** : Recherche web réelle ayant confirmé RGPH 2024 (18 cellules exactes HCP), dates d'ouverture (`T1–T4`, `BW1–BW2`, `A31`) et totaux annuels ONCF ; documentation transparente des 7 flux restants en `NON VÉRIFIÉE` sans aucune donnée inventée.
- **Test ajouté** : Contrôle de jointure verbatim `SOURCE_REGISTER.csv` (`tests/test_audit_contracts.py`) et vérification manuelle `SOURCE_EVIDENCE_REGISTER.csv`.
- **Résultat avant correction** : Blocage externe non structuré dans un registre de preuves.
- **Résultat après correction** : Blocage externe documenté proprement avec URLs, dates et limites ; aucune donnée fabriquée.
- **Statut final** : `BLOQUÉ PAR SOURCE EXTERNE`
