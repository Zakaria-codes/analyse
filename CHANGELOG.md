# Changelog — Mobility Insights Casablanca–Settat

Toutes les évolutions notables du projet sont documentées ci-dessous. Pour l'état vérifié courant des tests, de la couverture et de l'audit indépendant, consulter [README.md](README.md), [reports/audits/AUDIT_FINAL.md](reports/audits/AUDIT_FINAL.md) et `.github/workflows/ci.yml`.

## [1.2.0] — 2026-12-22 — Refonte 8 pages, remédiation scientifique complète & audit indépendant

### Added
- **Système centralisé de provenance cellulaire en 9 catégories (`src/provenance.py`)** : distingue explicitement les observations officielles avec document primaire vérifié (18 cellules RGPH 2024), officielles déclarées sans archive primaire, calculées sur réelles, bilans annuels désagrégés, interpolées, modélisées, et les **49 zéros structurels pré-ouverture** (`Tramway < 2012-12`, `Busway < 2024-03`). Empêche toute colonne listée dans `KPI_Estimes` d'hériter du statut officiel de sa ligne.
- **Registre documentaire des preuves externes (`SOURCE_EVIDENCE_REGISTER.csv`)** : 12 entrées traçant organisme, titre, URL officielle, dates de publication/consultation, indicateur, périmètre, valeur primaire, transformation et statut de vérification (`VÉRIFIÉE` vs `NON VÉRIFIÉE` / `BLOQUÉ PAR SOURCE EXTERNE`).
- **Qualification prédictive dynamique en 6 statuts & contre-épreuve 4 fenêtres IPC (`src/forecasting/backtesting.py`, `pages/forecasting.py`)** : `evaluate_model_qualification()` recalcule dynamiquement le statut selon `(cible, modèle affiché, fréquence, horizon, fraîcheur, part reconstruite, stabilité multi-périodes, PICP)` et intègre en direct la contre-épreuve 4 fenêtres disjointes (`2022-09 → 2026-08`).
- **Mode SIG vectoriel local 100 % hors ligne (`src/geo_visualization.py`, `src/section_09_territorial.py`)** : fond `"Fond vectoriel local (hors ligne)"` (Plotly embarqué sur GeoJSON locaux WGS84, zéro requête externe) + gestionnaire JS gracieux `tileerror` sur les fonds Folium en ligne.
- **Exports CSV bruts et analytiques centralisés (`src/derived_layer.py`, `pages/data_explorer.py`)** : `build_raw_export_df()` (`6 724 × 48` valeurs originales intactes), `build_analytical_export_df()` (`6 724 × 55` incluant `Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct`, `Base_Variation_Recalculee`, `Taux_Urbanisation_Pct_Source`, `Provenance_Ligne` et `Methode_Effective_Cellule`) et téléchargement direct du CSV brut immuable.
- **Fichier de versions reproductibles (`constraints-py312.txt`)** et livrables d'audit (`AUDIT_CORRECTIONS_TRACKER.csv`, `RAPPORT_CORRECTIONS.md`, `AUDIT_FINAL.md`, `VALIDATION_KPI.csv`, `VALIDATION_EXPORTS.csv`, `BENCHMARK_PREVISIONS.csv`, `VALIDATION_SCIENTIFIQUE.md`, `PERFORMANCE_AVANT_APRES.md`).
- **Suite étendue de tests de non-régression** (`tests/test_remediation_suite.py`, `tests/test_reconstruction_pipeline_full.py`) portant la suite à **172 passed, 0 failed, 0 skipped** et la couverture combinée `src/ui/pages` au-delà de **87 %**.

### Changed
- **Architecture consolidée en 8 pages / 4 catégories (`ui/navigation.py`)** : 100 % visible au-dessus du pli sans repli `View more`, regroupant `01 Synthèse & décisions`, `02 Cartographie SIG`, `03 Réseaux de transport`, `04 Parc, routes & sécurité`, `05 Démographie & économie`, `06 Analyse statistique`, `07 Prévisions & scénarios`, `08 Données & sources`.
- **Page 06 — Chargement paresseux à la demande (`src/statistical_dashboard.py`)** : remplacement des `st.tabs` avides (16 graphiques Plotly construits au 1er chargement) par un sélecteur de module à la demande + option ECDF/quantiles réduisant les graphiques initiaux à **2** (**−87,5 %**) et le temps de calcul serveur de **−84,0 %**.
- **CI GitHub Actions (`.github/workflows/ci.yml`)** : alignement complet sur les 8 pages / 4 catégories / 1 défaut + `AppTest` smoke `app.py`, alignement Ruff complet (`python -m ruff check .`), ajout de `python -m pip check`, seuil de couverture porté à `--cov-fail-under=70`.
- **Optimisation des artefacts volumineux sans Git LFS** : compression déterministe `.csv.gz` de `reconstruction_metadata.csv.gz`, `reconstruction_change_log.csv.gz` et `mobilite_casa_settat_analytique.csv.gz` (`13,42 Mo → 443 Ko`, **−96,7 %**) tout en conservant `mobilite_casa_settat_final.csv` en clair et strictement intact.

### Fixed
- **Page 01 (`pages/strategic_dashboard.py`)** : suppression totale du repli silencieux `used_full_fallback = len(filtered_df) < 24` (tous les KPI, graphiques, recommandations et constats respectent strictement les filtres actifs ; comparaison régionale isolée en expander distinct avec export séparé) ; comptage des réseaux réellement en service (`Busway + 2021 = 0 réseau actif`) ; calcul dynamique du nombre de mois communs de saturation (`22`, `12` ou `1` mois selon sélection).
- **Page 08 (`pages/data_explorer.py`)** : exposition effective dans l'export analytique téléchargé des colonnes `Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct` et `Base_Variation_Recalculee` (vérifié par téléchargement Chromium réel : `Postes Permanents 2020-01 = −20,07 %` vs `−65,96 %` historique ; `Nouaceur 2004-09 = +6,59 %` vs `0,00 %`).
- **Corrélations (`src/correlation_analysis.py`, `src/statistical_insights.py`)** : métadonnées temporelles calculées uniquement sur les observations réellement appariées (`Immatriculations ↔ Accidents` : `2016, 2017 et 2020`, 36 mois communs, lacune `2018–2019`, jamais `2004–2023`) + affichage simultané brut (`+0,868`), $\Delta_1$ (`+0,356`) et intra-territoire (`+0,027`) avec mention de sélection max-de-4.
- **Sensibilité à la reconstruction (`src/statistical_reliability.py`)** : garde-fous de suffisance (`min_official_obs = 12`, recouvrement temporel minimal) empêchant un verdict de sensibilité sur le seul mois de lancement du Tramway (`2012-12`) au profit de `« Comparaison non concluante — observations officielles insuffisantes ou périodes non comparables »`.
- **Prévisions (`pages/forecasting.py`)** : suppression du libellé `"100 % Officiel · Qualifié"` codé en dur et liaison dynamique du statut au modèle effectivement consulté (`sel_m`) ainsi qu'à l'horizon (`12/24/60` mois, `YS`).
- **Qualité logicielle & UI** : suppression des 3 imports inutilisés (`MODEL_TIERS`, `callout_box`, `format_number`), remplacement des codes internes (`Tramway_Casa`) par des libellés français (`MODE_NAMES`), sanitisation de `inf`/`-inf`/`NaN`/`None` en `—`, et responsive vérifié à `0 px` de débordement sur 7 viewports (`1920` à `360 px`).

## [1.1.0] — Consolidated Scientific Release (`feature/final-consolidated-release`)

### Added
- **Consolidation sélective définitive (`mobilite_casa_settat_final.csv`, SHA-256 LF `77b59f0d...`, CRLF `af24a1f1...`)** : 5 groupes directement validés ou comptablement exacts intégrés (`3 799` modifications primaires + `4 071` KPI dépendants recalculés) ; `462 / 462` observations officielles préservées bit-à-bit (`6,87 %` inchangé).
- **Package `src/reconstruction/` (12 modules) & CLI hors-ligne (`scripts/run_reconstruction_pipeline.py`)** : audit forensique, banc de validation empirique sur 5 séries officielles, Denton–Cholette, Chow–Lin, Kalman RTS, arrondi entier Hamilton, calibration d'incertitude Moving-Block Bootstrap, sensibilité statistique.

### Fixed
- **1 490 comptages décimaux interdits** et **91 sommes annuelles non entières** sur `Securite_Routiere` ramenés à `0` (écart régional `0,40 → 0,00`, corrélation artificielle `Accidents vs Décès` `r = +0,824 → -0,256`).
- **Écart mensuel TCSP 2025** (`TCSP_Casa_Combine − (Tramway + Busway)`) ramené de `520` à `0` voyageur.
- **Rejet explicite des 209 modifications non validées de `Taux_Saturation_Pct`** et des transferts inter-segments non validés.

## [1.0.0] — Release Candidate (`3d6c44d`)
- Architecture initiale multipage (14 pages), moteur de prévision chronologique (`src/forecasting/`, 10 modèles), CI GitHub Actions et suite initiale de documentation.

## [0.3.0] — Module Analyse Statistique Avancée (`80633eb`)
- Ajout des 12 modules statistiques (`src/indicator_registry.py` à `src/statistical_dashboard.py`) et tests unitaires.

## [0.2.0] — Module SIG & Intelligence Territoriale (`c8afe2a`)
- Collecte vérifiée de 12 couches GeoJSON OpenStreetMap, normalisation des 33 zones (`territory_mapping.csv`) et carte Folium multi-modes.

## [0.1.0] — Tableau de bord initial & Charte visuelle
- Tableau de bord historique consolidé (`1960–2026`) et charte visuelle institutionnelle.
