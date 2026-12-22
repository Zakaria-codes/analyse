> **Archive historique (v1.1.0-corrections / 2026-12)** — Instantané figé. Pour l'état actuel vérifié des tests et de la couverture, consulter le [README.md](../../README.md) et la CI GitHub Actions.

# Bilan détaillé de correction — Mobility Insights Casablanca–Settat

> **Statut de livraison :** espace de travail local vérifié — **aucun commit Git**, **aucun push GitHub**, **aucun déploiement externe** et **aucune infrastructure Docker** ajoutés.

## 1. Fiche d'identité et métadonnées de référence

| Paramètre | Valeur vérifiée |
| --- | --- |
| **Projet** | Mobility Insights — Casablanca–Settat |
| **Dépôt GitHub de référence** | https://github.com/Zakaria-codes/analyse |
| **Commit de base (`HEAD`)** | `309cb81502042b1c2af2d3b32785b8ce698037cc` (branche `main`) |
| **Date de génération du rapport** | `2026-12-20 21:10 UTC` |
| **Dataset canonique de production** | `mobilite_casa_settat_final.csv` (version `1.1.0`  **6 724** lignes × **48** colonnes) |
| **Authenticité du dataset** | **462** lignes officielles / calculées sur réel (**6.8709 %**) : **420** étiquetées directes (dont 49 zéros pré-service) + **42** calculées sur réel |
| **SHA-256 canonique LF (cross-plateforme)** | `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c` |
| **SHA-256 brut Windows CRLF** | `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706` |
| **Archive originale v1.0.0 (Git `46af447`)** | SHA-256 CRLF `319a51493e65956644e8a98e065da75d8efdc348588f48228b879bac3202ca46` |
| **Intégrité du CSV source** | **Intact** (`verify_original_dataset_immutability` → `immutable: True`) |
| **Tests automatisés (`python -m pytest tests/ -q`)** | **94 passed, 0 failed** (67 tests de base + 27 nouveaux tests dans `tests/test_audit_fixes.py`) |
| **Recalcul indépendant des KPI** | **10 / 10 PASS** (`KPI_VALIDATION.csv`) |
| **Validation navigateur en direct** | `http://localhost:8512` — Pages `01`, `02`, `03`, `06`, `09`, `10` et `13` vérifiées (0 exception Streamlit, 0 erreur console) |
| **Politique Docker** | Exclu (application native Python / Streamlit compatible Streamlit Community Cloud) |

---

## 2. Synthèse globale par sévérité (80 / 80 anomalies)

Source intégrale : `CORRECTION_TRACKER.csv` (adossé au registre d'audit `AUDIT_ISSUES.csv`, 80 anomalies `MI-001` à `MI-080`).

| Sévérité d'origine | `FIXED_AND_VERIFIED` | `MITIGATED` | `BLOCKED_EXTERNAL_DATA` | Total | Part résolue (corrigée) |
| --- | :---: | :---: | :---: | :---: | :---: |
| **P0** | **5** | 0 | 0 | **5** | 100.0 % |
| **P1** | **43** | 6 | 3 | **52** | 82.7 % |
| **P2** | **20** | 0 | 0 | **20** | 100.0 % |
| **P3** | **2** | 1 | 0 | **3** | 66.7 % |
| **Total** | **70 (87.5 %)** | **7 (8.75 %)** | **3 (3.75 %)** | **80** | **87.5 %** |

**Points clés :**
- **100 % des défauts critiques `P0` (5 / 5)** sont corrigés et verrouillés par des tests de non-régression automatisés.
- **100 % des défauts moyens `P2` (20 / 20)** sont corrigés et vérifiés.
- **Aucun résultat, aucune source et aucune valeur historique manquante n'ont été inventés.** Les 3 points bloqués relèvent exclusivement de documents primaires externes absents du dépôt.

---

## 3. Analyse détaillée des 5 défauts critiques (`P0`)

### MI-001 — Double comptage régional sur les flux (accidents et immatriculations)
- **Cause racine :** `src/time_series_analysis.py::prepare_regular_time_series` et `src/seasonality_analysis.py` regroupaient uniquement par période (`sum`) en conservant simultanément les lignes parentes régionales (`Casablanca-Settat`, `Grand Casablanca`) et les lignes provinciales / sous-zones.
- **Avant correction :** Janv. 2020 : **4 972** accidents et **12 670** immatriculations (≈ 2× la réalité sur 36 mois d'accidents et 120 mois d'immatriculations).
- **Après correction :** Janv. 2020 : **2 486** accidents et **6 335** immatriculations (grain géographique unique non chevauchant).
- **Fichiers concernés :** `src/indicator_registry.py` (`resolve_non_overlapping_geographic_grain`), `src/time_series_analysis.py`, `src/seasonality_analysis.py`, `src/correlation_analysis.py`.
- **Test de non-régression :** `tests/test_audit_fixes.py::test_mi001_regional_flows_not_double_counted` — **PASS**.

### MI-002 — Agrégation arbitraire des stocks dépendante de l'ordre des lignes
- **Cause racine :** L'agrégation `last` s'appliquait directement à toutes les lignes d'une même période sans grouper au préalable par territoire (`Zone`). Un simple mélange de lignes changeait 102 mois sur 120.
- **Avant correction :** Janv. 2020 : **854 797** habitants (ligne El Jadida arbitraire) ; permutation aléatoire → **462 999**.
- **Après correction :** Janv. 2020 : **7 302 928** habitants (partition exclusive des 9 provinces de Casablanca–Settat), **100 % invariant** sur 3 permutations aléatoires.
- **Fichiers concernés :** `src/indicator_registry.py`, `src/time_series_analysis.py::_aggregate_stock_by_period`.
- **Test de non-régression :** `tests/test_audit_fixes.py::test_mi002_stock_aggregation_and_row_order_invariance` — **PASS**.

### MI-003 — Trafic routier annuel (TMJA) sommé au lieu d'être pondéré par jours calendaires
- **Cause racine :** `src/forecasting/backtesting.py::build_annual_2030_projection` testait `stock_or_flow == 'flux'` et appliquait `sum()` au lieu de reconnaître que `Usagers_ou_Vehicules_Jour_Estime` est un débit journalier moyen (`valid_aggregation == 'mean'`).
- **Avant correction :** A3–A31 2025 = **507 248** véh./j ; Postes permanents 2024 = **161 694,9** véh./j (facteur ×12).
- **Après correction :** A3–A31 2025 = **42 269,56** véh./j ; Postes permanents 2024 (bissextile, 366 j) = **13 462,34** véh./j via `sum(v_m × d_m) / sum(d_m)`.
- **Fichiers concernés :** `src/forecasting/backtesting.py`, `src/time_series_analysis.py::_compute_day_weighted_annual`.
- **Test de non-régression :** `tests/test_audit_fixes.py::test_mi003_annual_traffic_day_weighted_tmja` — **PASS**.

### MI-004 — Crash runtime sur la prévision de population (pandas 3.x)
- **Cause racine :** Appel à `Series.last()` comme réducteur scalaire (`AttributeError` sous pandas 3.1.2 car cette méthode de sélection temporelle a été supprimée).
- **Avant correction :** Échec complet de la Page 09 sur la cible *Population — Préfecture de Casablanca*.
- **Après correction :** Extraction chronologique explicite (`sort_values('date')` puis `iloc[-1]` non nul) pour `value` et les 4 bornes d'intervalle (`lower_80`, `upper_80`, `lower_95`, `upper_95`).
- **Fichiers concernés :** `src/forecasting/backtesting.py::build_annual_2030_projection`.
- **Test de non-régression :** `tests/test_audit_fixes.py::test_mi004_population_forecast_both_frequencies` — **PASS** + QA navigateur Page 09.

### MI-005 — Observation estimée admise dans le mode « Officielles uniquement »
- **Cause racine :** `extract_clean_indicator_frame` ne filtrait que sur `Statut_Donnee` au niveau ligne sans lire les drapeaux cellule `KPI_Estimes` / `KPI_Calcules` ni le caractère diffusé (broadcast).
- **Avant correction :** Déc. 2012 Tramway : **26,67 min** (`Temps_Trajet_Moyen_Min` listé dans `KPI_Estimes`) survivait comme unique observation `official_only`.
- **Après correction :** Application de `classify_cell_provenance` **avant** tout filtrage de fiabilité : **0 ligne** `travel_time` retenue en mode `official_only`.
- **Fichiers concernés :** `src/indicator_registry.py`, `src/statistical_reliability.py`.
- **Test de non-régression :** `tests/test_audit_fixes.py::test_mi005_indicator_level_provenance_excludes_estimated_cells` — **PASS**.

---

## 4. Synthèse des corrections par domaine technique (`P1`, `P2`, `P3`)

### 4.1 Intégrité des données, checksums, schéma, cache et persistance de session (`MI-006`, `MI-007`, `MI-011`, `MI-014`, `MI-055`–`MI-060`)
- Normalisation canonique **LF** cross-plateforme via `.gitattributes`, manifeste versionné `data/dataset_manifest.json` et fonction `compute_canonical_csv_sha256` (accepte LF et CRLF identiques, rejette toute altération d'un seul octet).
- Isolation par défaut des sorties du pipeline de reconstruction dans `data/reconstruction/staging` et `reports/staging`, avec prise en charge de l'archive v1.0.0 ou de la base v1.1.0 sans écrasement des artefacts de production (`MI-007`).
- Jointure de traçabilité `attach_effective_reconstruction_methods` exposant `Methode_Effective_Cellule` en Page 12 sans altérer `Methode_Estimation` d'origine (`MI-011`).
- Tirage `isolated_random` dans `_build_gap_masks` contraint à des indices strictement non adjacents (longueur maximale de lacune consécutive = `1`, `MI-014`).
- Contrat de schéma obligatoire (7 colonnes clés), rejet des doublons `(Date, Segment, Zone)`, quarantaine des dates/clés invalides et neutralisation des valeurs infinies ou `> 1e15` (`MI-056`, `MI-057`).
- Invalidation automatique du cache par empreinte de contenu (`taille + mtime_ns + SHA-256`) sur CSV principal, tables de support, couches GeoJSON et CSS (`MI-058`).
- Gardes CSV vide et mono-année (`min_y == max_y`, `MI-055`), persistance des filtres globaux via clés `_gf_*` indépendantes des widgets (`MI-059`) et restauration de `Trimestre_Raw` (`T1`–`T4`) à l'export Page 12 (`MI-060`).

### 4.2 Business Intelligence, KPI, Visualisation et SIG (`MI-009`, `MI-015`–`MI-030`, `MI-061`, `MI-063`, `MI-080`)
- Ventilation transparente sur Pages 01 et 11 : **420** lignes étiquetées directes (dont **49** zéros pré-service), **42** calculées sur réel, **3 252** mixtes et distinction réseaux régionaux vs total et libellés de zones (`MI-009`).
- Vérification d'exposition mensuelle avant affichage de `voy./an` et variation YoY sur mois appariés en Page 01 + colonne `Mois_Couverts` en Page 05 (`MI-015`), et marquage/exclusion des années partielles (`2012`, `2026`) en série annuelle (`MI-016`).
- Recadrage des cartes KPI Page 06 sur un grain territorial unique (`MI-017`), rupture visuelle des lignes sur les lacunes `2018–2019` (`connectgaps=False`, `MI-025`), et somme des 4 sous-zones de Casablanca par date avant classement (`~4 514,6/mois`, `MI-018`).
- Lecture exclusive du segment natif `Contexte_Economique_IPC` en Page 07 (`MI-029`), exposition active réelle (`Busway` = `2024–2025`, `22 mois actifs`) et somme multi-zones dans `compute_transport_comparison` (`MI-026`), blocage explicite du mélange d'unités `voyageurs/j` vs `véh./j` (`MI-030`), dates par indicateur en Page 10 (`MI-027`, `MI-028`), couverture dynamique `TCSP Combiné` en Page 03 (`MI-080`).
- SIG (`src/geo_processing.py`, `src/section_09_territorial.py`) : conservation des zéros réels de décès (`Nouaceur 2016 = 0,0833/mois`, `MI-019`), interdiction de substitution vers le futur (`1960` accidents → absent), stocks fin de période (`MI-020`), filtrage temporel à la granularité `YYYY-MM` (`Busway 2024-03`, `T3/T4 2024-09`, `A31 2025-11`, `MI-021`), cache spatial UTM 29N / tampons `400/500/800 m` (`max_entries=16`, `MI-063`) et retours à la ligne automatiques des titres Plotly (`MI-061`).

### 4.3 Moteurs statistiques et inférentiels (`MI-031`–`MI-040`, `MI-077`–`MI-079`)
- Différenciation Δ₁ et corrélations croisées décalées exécutées strictement par territoire sur grille mensuelle complète (`≤ 306` diffs intra-territoire au lieu de `323`, `MI-031`).
- Résolution canonique des alias géographiques via `territory_id` avant filtrage et suppression du fallback population non sollicité (`MI-032`).
- Provenance appariée sur l'intersection réelle, détection d'autocorrélation lag-1 et d'ex-aequo (`> 25 %`) désactivant `p_value_valid` et l'IC Fisher sur rangs à forts paliers (`MI-033`).
- Validation croisée interne Ridge/Lasso strictement chronologique à fenêtre croissante avec centrage/standardisation locaux par pli (`MI-034`), split panel sur dates entières (`144` Train / `36` Test) et filtrage de variance sur Train seul (`MI-035`).
- Alignement conjoint par index/position des séries appariées (`MI-036`), refus explicite des groupes constants en ANOVA/Kruskal (`MI-037`), masquage des dénominateurs nuls supprimant `inf` (`MI-038`).
- Taux de valeurs manquantes calculé sur grille calendaire attendue (`MI-039`), restriction de la pondération démographique aux seuls taux compatibles (`MI-040`), plus long bloc calendaire contigu pour ACF/PACF/ADF/KPSS (`MI-077`), corrélation partielle Kendall explicitée sur rangs (`MI-078`) et Block Bootstrap par clusters de dates (`date_cluster_block`, `MI-079`).

### 4.4 Prévision, backtesting et quantification de l'incertitude (`MI-041`–`MI-054`, `MI-062`, `MI-068`, `MI-075`, `MI-076`)
- Suppression complète de `.bfill()` sur les exogènes et screening causal jusqu'à `as_of_cutoff` (`MI-041`) ; recalcul de la fiabilité sur les dates retenues après troncature (`Bus_Casa` = `33,3 %`, `MI-042`).
- Calibration pré-test de Validation strictement sur backtesting Train seul (`MI-043`) ; rédaction dynamique et exacte de `vintage_audit` (`MI-044`).
- Persistance de `use_seasonal_diff` dans SARIMA (`MI-046`), nommage fidèle des estimateurs (`SARIMA (AR additif saisonnier CSS)`, `Régression Ridge exogène + AR(1)`, `MI-047`) et verrouillage ML anti-repli SES silencieux avec marquage `[repli SES]` (`MI-048`).
- Correction de `chronological_train_val_test_split` pour tout `n ≥ 4` (seuil annuel relevé à `n ≥ 6`, `MI-049`), ajout de `Ratio MAE vs Naïf (Test)` (`MI-050`), 500 simulations jointes corrélées (`AR(1) ρ = 0,70`) pour les intervalles annuels 2030 (`MI-052`).
- Séparation stricte de la frontière Validation/Test sur les graphiques (`MI-053`), alerte d'origine ancienne `< 2022` et exclusion de `seasonal_naive` annuel redondant (`MI-054`), origine commune obligatoire en sensibilité de fiabilité (`Bus_Casa` = `2013-12`, `MI-075`), unités adaptées à la fréquence (`voyageurs/an`, `MI-076`), case ML optionnelle en Page 09 (`MI-062`) et garde `fail-closed` sur l'archive Git v1.0.0 (`MI-068`).

### 4.5 Sécurité, dépendances, CI, compatibilité et documentation (`MI-064`–`MI-074`)
- Plafonds `max_entries` ajoutés sur tous les caches `@st.cache_data` restants (`MI-064`).
- Quota agrégé d'upload en Page 14 (10 fichiers max, 15 Mo total max) et affichage des noms de fichiers en texte brut échappé via `st.text` (`MI-065`), espace groupe qualifié d'optionnel (`MI-074`).
- Bornes de versions testées dans `requirements.txt` (retrait de `pytest` et `scikit-learn` du runtime) et séparation dans `requirements-dev.txt` (`MI-066`).
- Remplacement des `except Exception` larges par des exceptions ciblées avec `logging.warning` et métadonnées `load_status` / `load_error` (`MI-067`).
- Enrichissement de `.github/workflows/ci.yml` avec `requirements-dev.txt` et assertions numériques P0 (`MI-071`), suppression des avertissements `use_container_width` / `geo_layer_*` (`MI-073`), nettoyage des imports inutilisés dans les modules modifiés (`MI-072`), et mise en cohérence de `docs/ACADEMIC_REPORT.md` (`EPSG:32629` UTM 29N, `MI-069`) et `README.md` (`MI-070`).

---

## 5. Registre complet des 80 points d'audit (`MI-001` à `MI-080`)

| ID | Sév. | Catégorie | Statut final | Correction implémentée | Test / Validation | Limites restantes |
| --- | :---: | --- | --- | --- | --- | --- |
| `MI-001` | **P0** | Aggregation | `FIXED_AND_VERIFIED` | Ajout de resolve_non_overlapping_geographic_grain dans src/indicator_registry.py et intégration dans time_series_analysis.py, seasonality_analysis.py et correlation_analysis.py : préfère le parent régional unique (Casablanca-Settat) sans sommer parents et provinces. | tests/test_audit_fixes.py::test_mi001_regional_flows_not_double_counted — PASS (2486.0 accidents & 6335.0 immatriculations en Jan 2020) | Rupture de périmètre 2014 (Grand Casablanca -> Casablanca-Settat) signalée par avertissement explicite. |
| `MI-002` | **P0** | Stocks | `FIXED_AND_VERIFIED` | Tri canonique déterministe (_date, Segment, Zone) et réduction de stock en fin de période par entité (_aggregate_stock_by_period) avec somme limitée aux partitions homogènes mutuellement exclusives (9 provinces -> 7 302 928). | tests/test_audit_fixes.py::test_mi002_stock_aggregation_and_row_order_invariance — PASS (7302928.0 en Jan 2020, invariant sur 3 permutations aléatoires) | Les stocks multi-segments hétérogènes exigent un filtre segment/zone explicite. |
| `MI-003` | **P0** | Forecast units | `FIXED_AND_VERIFIED` | Moyenne pondérée par jours calendaires sum(v_m * d_m)/sum(d_m) implémentée dans backtesting.py::build_annual_2030_projection et time_series_analysis.py::_compute_day_weighted_annual. | tests/test_audit_fixes.py::test_mi003_annual_traffic_day_weighted_tmja — PASS (A3 2025=42269.56 veh/j ; Postes 2024 bissextile=13462.34 veh/j) | Nécessite des mois calendaires renseignés ; les années incomplètes sont signalées. |
| `MI-004` | **P0** | Runtime | `FIXED_AND_VERIFIED` | Remplacement de Series.last() (supprimé sous pandas 3.x) par sélection chronologique explicite iloc[-1] sur les valeurs non nulles pour value et les 4 bornes IC. | tests/test_audit_fixes.py::test_mi004_population_forecast_both_frequencies — PASS (prévision population MS & YS sans erreur sous pandas 3.1.2) | Aucune limite technique restante. |
| `MI-005` | **P0** | Provenance | `FIXED_AND_VERIFIED` | Classification de provenance au niveau cellule (classify_cell_provenance lisant KPI_Estimes, KPI_Calcules et colonnes broadcast) appliquée AVANT filtrage reliability_mode dans extract_clean_indicator_frame et compute_reliability_profile. | tests/test_audit_fixes.py::test_mi005_indicator_level_provenance_excludes_estimated_cells — PASS (0 ligne retenue pour travel_time en mode official_only) | Dépend de la complétude des annotations KPI_Estimes dans le CSV source. |
| `MI-006` | **P1** | Release | `FIXED_AND_VERIFIED` | Ajout de .gitattributes (eol=lf canonique), data/dataset_manifest.json (hashes LF et CRLF) et compute_canonical_csv_sha256 dans src/reconstruction/provenance.py. | tests/test_audit_fixes.py::test_mi006_cross_platform_lf_crlf_checksum — PASS (LF et CRLF valides, altération 1 octet rejetée) | Un futur commit appliquera les fins de ligne LF aux clones propres. |
| `MI-007` | **P1** | Reproduction | `FIXED_AND_VERIFIED` | Séparation des sorties par défaut vers data/reconstruction/staging et reports/staging + support d'entrée v1.0.0 archivé ou v1.1.0 consolidé dans pipeline.py et scripts/run_reconstruction_pipeline.py. | tests/test_reconstruction.py::test_consolidated_production_csv_sha256_and_single_dataset_architecture — PASS | Une promotion vers production reste une étape manuelle contrôlée. |
| `MI-008` | **P1** | Authenticity | `BLOCKED_EXTERNAL_DATA` | Création du registre transparent SOURCE_REGISTER.csv distinguant les 18 libellés sources en attente de tableaux primaires (SOURCE_LABELLED_PROVISIONAL) des couches OSM vérifiées localement, affiché en Page 13. | Inspection manuelle + pages/methodology.py — PASS (transparence complète sans source inventée) | L'archivage des tableaux bruts primaires HCP/NARSA/ONCF/ADM/Casa Transports requiert l'obtention de fichiers externes non fournis. |
| `MI-009` | **P1** | Reliability | `FIXED_AND_VERIFIED` | Séparation explicite sur Page 01 et Page 11 entre 420 lignes étiquetées directes (dont 49 zéros pré-service), 42 lignes calculées sur réel, part mixte, réseaux régionaux distincts et libellés de zones. | KPI_VALIDATION.csv + QA navigateur Page 01 & Page 11 — PASS | Les statuts sources demeurent tributaires de la vérification primaire externe (MI-008). |
| `MI-010` | **P1** | Consistency | `BLOCKED_EXTERNAL_DATA` | Documenté dans KPI_DICTIONARY.md et SOURCE_REGISTER.csv ; CSV original préservé sans modification non documentée (confirmant l'écart historique 1965–2004 entre séries Population_Totale et Population_Urbaine/Taux_Urbanisation_Pct). | Préservation intégrité CSV (test_reconstruction.py) — PASS (CSV intact, réserve documentée) | Harmonisation numérique exacte bloquée sans tables RGPH 1960–2004 primaires confirmant le dénominateur commun. |
| `MI-011` | **P1** | Lineage | `FIXED_AND_VERIFIED` | Ajout de attach_effective_reconstruction_methods dans ui/data_context.py joignant reconstruction_metadata.csv par clé (Date, Segment, Zone) et exposé en Page 12 sans écraser Methode_Estimation d'origine. | tests/test_audit_fixes.py::test_mi060_raw_quarter_preserved + Page 12 UI — PASS | Le CSV brut de 48 colonnes conserve son schéma figé ; la méthode effective cellule est jointe à la lecture. |
| `MI-012` | **P1** | Growth | `MITIGATED` | Documenté dans KPI_DICTIONARY.md et la documentation méthodologique sans réécrire les colonnes CSV historiques (préservation stricte de l'empreinte v1.1.0). | KPI_DICTIONARY.md + test_reconstruction.py — PASS (limitation documentée) | La réécriture uniforme de Variation_Mensuelle_Pct sur les 6 724 lignes modifierait le CSV gelé ; à intégrer dans une future release dataset v1.2.0. |
| `MI-013` | **P1** | Reconstruction | `MITIGATED` | Reclassement explicite du statut de validation dans src/reconstruction/pipeline.py en 'Validation extrapolée (lacune 48/60 mois > banc 6/12 mois)' lorsque gap_length excède le masque validé. | Inspection pipeline.py + tests/test_reconstruction.py — PASS | Aucune série officielle continue de 60+ mois n'est disponible dans le dépôt pour tester directement une lacune de 60 mois. |
| `MI-014` | **P2** | Validation | `FIXED_AND_VERIFIED` | Correction de _build_gap_masks dans src/reconstruction/validation.py pour imposer un tirage sans indices adjacents (longueur maximale de lacune consécutive strictement égale à 1). | tests/test_audit_fixes.py::test_mi014_isolated_random_gap_masks_strict_singletons — PASS (0 paire adjacente sur 5 tirages) | Aucune limite restante. |
| `MI-015` | **P1** | Annual KPIs | `FIXED_AND_VERIFIED` | Contrôle explicite du nombre de mois couverts sur Page 01 (carte Tramway : 'voy./an' réservé aux 12 mois, variation YoY calculée uniquement sur mois appariés) et sur Page 05 (colonne Mois_Couverts et avertissement partiel). | KPI_VALIDATION.csv + QA navigateur Page 01 & Page 05 — PASS | Aucune limite restante. |
| `MI-016` | **P1** | Forecast input | `FIXED_AND_VERIFIED` | Détection et marquage systématique des années civiles incomplètes (< 12 mois, ex. Tramway 2012, IPC 2026) dans prepare_regular_time_series(frequency='YS') avec exclusion automatique en prévision annuelle. | tests/test_audit_fixes.py::test_mi016_incomplete_years_flagged_in_annual_series — PASS (2026 détecté incomplet et exclu en mode strict) | Aucune limite restante. |
| `MI-017` | **P1** | Geography | `FIXED_AND_VERIFIED` | Recadrage des cartes KPI de Page 06 (pages/road_safety.py) sur un grain territorial unique (Casablanca-Settat en priorité, sinon Grand Casablanca, sinon moyenne provinciale hors national) avec affichage de n. | QA navigateur Page 06 + KPI_VALIDATION.csv — PASS | Aucune limite restante. |
| `MI-018` | **P1** | Ranking | `FIXED_AND_VERIFIED` | Agrégation préalable par (canonical_name, _date) dans src/statistical_insights.py afin de sommer les 4 sous-zones de Casablanca avant moyenne mensuelle (~4 514,6/mois sur 240 mois). | tests/test_audit_fixes.py::test_mi018_casablanca_registration_ranking_sums_subzones — PASS | Aucune limite restante. |
| `MI-019` | **P1** | GIS | `FIXED_AND_VERIFIED` | Suppression du filtre > 0 sur les indicateurs de sécurité routière (accidents, deces, blesses) dans src/geo_processing.py : les zéros réels sont préservés (Nouaceur 2016 = 1/12 = 0,0833 décès/mois). | tests/test_audit_fixes.py::test_mi019_mi020_mi021_gis_zeros_no_future_fallback_and_opening_months — PASS (0.083333 exact) | Aucune limite restante. |
| `MI-020` | **P1** | GIS | `FIXED_AND_VERIFIED` | Correction de compute_province_indicator_table : interdiction de substituer une année future (1960 accidents -> absent), respect strict du mois demandé, option explicite de bascule antérieure et fin de période pour les stocks (population 2024). | tests/test_audit_fixes.py::test_mi019_mi020_mi021_gis_zeros_no_future_fallback_and_opening_months — PASS | Aucune limite restante. |
| `MI-021` | **P1** | GIS | `FIXED_AND_VERIFIED` | Filtrage temporel SIG à la granularité complète YYYY-MM dans filter_infrastructure_by_year (Busway 2024-03, T3/T4 2024-09, A31 2025-11) connecté au filtre mois de Page 02. | tests/test_audit_fixes.py::test_mi019_mi020_mi021_gis_zeros_no_future_fallback_and_opening_months — PASS (0 point Busway en Jan 2024, 78 en Avr 2024) | Les géométries reflètent l'état actuel OSM et non des tracés historiques ligne par ligne. |
| `MI-022` | **P1** | GIS | `MITIGATED` | Qualification explicite des années d'ouverture non documentées comme millésime géométrique actuel OSM dans SOURCE_REGISTER.csv, docs/ACADEMIC_REPORT.md et Page 02. | Inspection SOURCE_REGISTER.csv + docs/ACADEMIC_REPORT.md — PASS (limitation documentée) | Les dates historiques exactes de chaque gare ONCF et route classée requièrent des archives externes non disponibles. |
| `MI-023` | **P1** | GIS | `MITIGATED` | Distinction explicite en Page 02 entre 'Points d'arrêt OSM' (incluant quais par sens, ex. 78 points Busway) et stock opérateur CSV (42 stations). | Inspection src/section_09_territorial.py + QA navigateur Page 02 — PASS | Un appariement unitaire identifiant par identifiant nécessite le référentiel GTFS/arrêts officiel Casa Transports. |
| `MI-024` | **P1** | Geography | `BLOCKED_EXTERNAL_DATA` | Exclusion de 'Casablanca - Médiouna - Nouaceur' des agrégations provinciales chevauchantes et mention explicite de la réserve de périmètre rural NARSA dans SOURCE_REGISTER.csv et KPI_DICTIONARY.md. | src/indicator_registry.py + SOURCE_REGISTER.csv — PASS | Confirmation définitive de la couverture rurale bloquée sans dictionnaire officiel NARSA 2016–2017. |
| `MI-025` | **P2** | Charts | `FIXED_AND_VERIFIED` | Réindexation mensuelle complète par zone avec connectgaps=False dans pages/road_safety.py pour afficher proprement la coupure 2018–2019. | QA navigateur Page 06 + inspection pages/road_safety.py — PASS | Aucune limite restante. |
| `MI-026` | **P1** | Comparability | `FIXED_AND_VERIFIED` | Calcul de la période réellement active (hors zéros pré-ouverture : Busway 2024–2025 sur 22 mois), ajout des colonnes Mois actifs et Zones, et somme par date pour segments collectifs multi-zones dans ui/chart_theme.py::compute_transport_comparison. | tests/test_audit_fixes.py::test_mi026_transport_comparison_active_exposure — PASS (Busway 2024–2025, 22 mois actifs) | Aucune limite restante. |
| `MI-027` | **P2** | Growth | `FIXED_AND_VERIFIED` | Affichage de plages d'années distinctes par indicateur (Période flux, Période temps, Période saturation) et correction B023 dans pages/analytical_summary.py. | Inspection pages/analytical_summary.py + QA navigateur Page 10 — PASS | Aucune limite restante. |
| `MI-028` | **P1** | Filters | `FIXED_AND_VERIFIED` | Séparation explicite des repères prédictifs fixes ('Repère fixe — base complète hors filtre courant') et calcul des insights statistiques sur le périmètre filtré dans pages/analytical_summary.py. | Inspection pages/analytical_summary.py + QA navigateur Page 10 — PASS | Sous 24 observations filtrées, le moteur d'insights bascule explicitement vers la base complète. |
| `MI-029` | **P2** | Macro | `FIXED_AND_VERIFIED` | Suppression du fallback vers filtered_df dans pages/economic_context.py : lecture exclusive du segment natif Contexte_Economique_IPC. | Inspection pages/economic_context.py + QA navigateur Page 07 — PASS | Aucune limite restante. |
| `MI-030` | **P1** | Units | `FIXED_AND_VERIFIED` | Blocage explicite du mélange d'unités incompatibles (voyageurs/j vs véhicules/j ; rames vs bus vs taxis) via has_heterogeneous_units dans indicator_registry.py et time_series_analysis.py. | tests/test_audit_fixes.py::test_mi030_heterogeneous_daily_flow_units_blocked — PASS (unit_conflict=True, série refusée proprement) | Aucune limite restante. |
| `MI-031` | **P1** | Statistics | `FIXED_AND_VERIFIED` | Différenciation Δ1 et corrélation croisée décalée exécutées strictement par territoire sur grille mensuelle complète dans src/correlation_analysis.py (zéro saut inter-territoires ou inter-lacunes). | tests/test_audit_fixes.py::test_mi031_diff_and_lag_stay_within_territory — PASS (<= 306 diffs intra-territoire au lieu de 323) | Aucune limite restante. |
| `MI-032` | **P1** | Statistics | `FIXED_AND_VERIFIED` | Résolution canonique d'alias territoriaux (territory_id) avant filtrage dans extract_clean_indicator_frame et suppression du fallback population non sollicité dans build_aligned_indicator_panel. | tests/test_audit_fixes.py::test_mi032_zone_alias_resolves_canonically — PASS ('Casablanca' -> territory_id=='casablanca') | Seul l'IPC macro HCP peut être aligné explicitement par date sur une zone sans IPC propre. |
| `MI-033` | **P1** | Inference | `FIXED_AND_VERIFIED` | Provenance appariée calculée sur l'intersection réelle, détection d'autocorrélation lag-1 et d'ex-aequo (>25 %) invalidant p_value_valid et retirant l'IC Fisher sur rangs à forts paliers. | tests/test_audit_fixes.py::test_mi033_mi078_partial_kendall_not_silent_pearson — PASS | Aucune limite restante. |
| `MI-034` | **P1** | Regression | `FIXED_AND_VERIFIED` | Remplacement du CV bidirectionnel dans _fit_ridge_cv_numpy et _fit_lasso_cv_numpy par une validation croisée strictement chronologique à fenêtre croissante avec centrage/standardisation locaux par pli. | tests/test_audit_fixes.py::test_mi034_mi035_regression_forward_cv_and_whole_date_panel_split — PASS | Aucune limite restante. |
| `MI-035` | **P1** | Regression | `FIXED_AND_VERIFIED` | Split chronologique sur dates uniques entières (aucun mois coupé entre Train et Test) et filtrage de variance des prédicteurs restreint à Train dans run_explanatory_regression. | tests/test_audit_fixes.py::test_mi034_mi035_regression_forward_cv_and_whole_date_panel_split — PASS (144 Train / 36 Test exacts sur 20 dates × 9 territoires) | Aucune limite restante. |
| `MI-036` | **P1** | Inference | `FIXED_AND_VERIFIED` | Alignement conjoint par index/position des séries appariées avant suppression des valeurs manquantes dans src/hypothesis_testing.py::compare_two_groups. | tests/test_audit_fixes.py::test_mi036_mi037_hypothesis_paired_alignment_and_constant_multi_groups — PASS (n=3 paires complètes exactes, diff_mean=1.0) | Aucune limite restante. |
| `MI-037` | **P1** | Inference | `FIXED_AND_VERIFIED` | Contrôle de variance combinée non nulle et de finitude de stat et p_value dans compare_multiple_groups (renvoie success=False sur groupes constants). | tests/test_audit_fixes.py::test_mi036_mi037_hypothesis_paired_alignment_and_constant_multi_groups — PASS (success=False sur 3 groupes de cinq 1) | Aucune limite restante. |
| `MI-038` | **P1** | Growth | `FIXED_AND_VERIFIED` | Masquage des dénominateurs nuls et non finis avant pct_change dans compute_time_series_metrics (plus de inf sur séquences contenant 0). | tests/test_audit_fixes.py::test_mi038_mi077_zero_base_growth_and_contiguous_acf_stationarity — PASS (aucun inf sur [2, 0, 3]) | Aucune limite restante. |
| `MI-039` | **P2** | Statistics | `FIXED_AND_VERIFIED` | Calcul de la grille calendaire attendue (entités × mois calendaires) dans compute_indicator_descriptive_profile pour rapporter le vrai taux de périodes manquantes (ex. accidents 2016–2020 > 30 %). | tests/test_audit_fixes.py::test_mi039_mi040_mi079_descriptive_missingness_weights_and_cluster_bootstrap — PASS | Aucune limite restante. |
| `MI-040` | **P1** | Weighting | `FIXED_AND_VERIFIED` | Restriction de la pondération démographique aux seuls taux démographiques/macro compatibles (urbanization_rate, unemployment_rate, activity_rate) ; suppression sur saturation_rate. | tests/test_audit_fixes.py::test_mi039_mi040_mi079_descriptive_missingness_weights_and_cluster_bootstrap — PASS (weighted_mean is None sur saturation_rate) | Des poids de capacité réseau seraient requis pour une saturation pondérée. |
| `MI-041` | **P1** | Forecast data | `FIXED_AND_VERIFIED` | Suppression complète de .bfill() dans prepare_exogenous_predictors et screening causal jusqu'à as_of_cutoff (exog_population_casa 2014 n'est plus rétro-assigné à 2012). | tests/test_audit_fixes.py::test_mi041_mi042_mi076_forecast_no_bfill_recomputed_reliability_and_annual_units — PASS | Aucune limite restante. |
| `MI-042` | **P1** | Forecast data | `FIXED_AND_VERIFIED` | Recalcul de reliability et seasonality_audit strictement sur les dates retenues après troncature dans prepare_forecast_series (Bus 2005–2022 -> 33,3 % officiel). | tests/test_audit_fixes.py::test_mi041_mi042_mi076_forecast_no_bfill_recomputed_reliability_and_annual_units — PASS (official_pct = 33.3 %) | Aucune limite restante. |
| `MI-043` | **P1** | Forecast validation | `FIXED_AND_VERIFIED` | Calibration de sigma_val_check sur backtesting strictement restreint à Train (d_tr, y_tr) dans run_full_forecasting_pipeline : zéro chevauchement avec les cibles de validation y_val. | tests/test_forecasting.py + tests/test_audit_fixes.py — PASS | Aucune limite restante. |
| `MI-044` | **P1** | Forecast validation | `FIXED_AND_VERIFIED` | Génération dynamique de vintage_audit['evaluation_regime'] et alignment_label_fr selon le statut réel et le repli historique court (Busway n'est plus qualifié de relevé direct ni d'aligné fin d'année). | tests/test_audit_fixes.py::test_mi044_mi050_vintage_audit_busway_and_test_naive_ratio — PASS | Aucune limite restante. |
| `MI-045` | **P1** | Forecast validation | `MITIGATED` | Qualification explicite de l'évaluation prédictive comme 'évaluation rétrospective contrainte' sur toutes les séries reconstruites dans vintage_audit, Page 09 et docs/ACADEMIC_REPORT.md. | Inspection backtesting.py + docs/ACADEMIC_REPORT.md — PASS (transparence rétrospective complète) | Une validation véritablement temps réel sur millésimes successifs exige de nouvelles publications futures non encore parues. |
| `MI-046` | **P1** | Forecast tuning | `FIXED_AND_VERIFIED` | Persistance explicite de use_seasonal_diff dans les hyperparamètres retournés par _fit_predict_sarima_css et lecture cohérente dans fit_and_forecast. | tests/test_audit_fixes.py::test_mi046_sarima_tuning_roundtrip_persists_use_seasonal_diff — PASS (rejeu exact tolérance 1e-6) | Aucune limite restante. |
| `MI-047` | **P1** | Model identity | `FIXED_AND_VERIFIED` | Renommage transparent des estimateurs personnalisés dans MODEL_LABELS_FR : 'SARIMA (AR additif saisonnier CSS)' et 'Régression Ridge exogène + AR(1)' en cohérence exacte avec leurs équations. | tests/test_forecasting.py::test_interval_calibration_and_model_naming_integrity — PASS | Les implémentations exactes NumPy/SciPy garantissent la compatibilité Windows App Control. |
| `MI-048` | **P1** | Model identity | `FIXED_AND_VERIFIED` | Verrouillage d'éligibilité ML sur fenêtre minimale utilisable (n>=48 mensuel, n>=24 annuel) + marquage explicite '[repli SES]' si fallback déclenché. | tests/test_audit_fixes.py::test_mi041_mi042_mi076_forecast_no_bfill_recomputed_reliability_and_annual_units — PASS (RF/XGB exclus sur Tramway annuel n=13) | Aucune limite restante. |
| `MI-049` | **P1** | Forecast eligibility | `FIXED_AND_VERIFIED` | Correction de chronological_train_val_test_split pour garantir 2 <= train_end < val_end < n pour tout n >= 4 et relèvement du seuil annuel d'éligibilité à n >= 6. | tests/test_audit_fixes.py::test_mi049_short_annual_split_does_not_crash — PASS (tous n de 4 à 14 valides) | Aucune limite restante. |
| `MI-050` | **P1** | Metrics | `FIXED_AND_VERIFIED` | Ajout de la colonne 'Ratio MAE vs Naïf (Test)' sur les dates exactes de Test dans comparison_df et adaptation de l'interprétation en Page 09 pour ne pas confondre MASE < 1 avec une victoire sur Test. | tests/test_audit_fixes.py::test_mi044_mi050_vintage_audit_busway_and_test_naive_ratio — PASS | Aucune limite restante. |
| `MI-051` | **P1** | Uncertainty | `MITIGATED` | Étiquetage explicite des intervalles 80/95 % comme bandes heuristiques pré-test (σ₁ · h^γ) avec alerte automatique lorsque l'horizon demandé dépasse la taille validée du bloc Test. | src/forecasting/uncertainty.py + pages/forecasting.py — PASS | Des intervalles conformes par horizon nécessiteraient davantage d'années officielles indépendantes. |
| `MI-052` | **P1** | Uncertainty | `FIXED_AND_VERIFIED` | Remplacement de la sommation naïve des bornes marginales dans build_annual_2030_projection par 500 trajectoires jointes corrélées (AR(1) ρ=0,70) avec colonne explicite 'Base intervalles'. | tests/test_audit_fixes.py::test_mi003_annual_traffic_day_weighted_tmja — PASS | Les bornes annuelles demeurent heuristiques et conditionnelles. |
| `MI-053` | **P2** | Forecast plot | `FIXED_AND_VERIFIED` | Séparation stricte de hist_te (> val_end_dt) avec segment connecteur discret sans info-bulle et libellé 'Test (observé/reconstruit)' dans src/forecasting/visualization.py. | Inspection visualization.py + QA navigateur Page 09 — PASS | Aucune limite restante. |
| `MI-054` | **P2** | Forecast horizon | `FIXED_AND_VERIFIED` | Avertissement explicite d'origine historique ancienne (< 2022) et exclusion du Naïf saisonnier redondant en fréquence annuelle (saison = 1) dans data_preparation.py. | src/forecasting/data_preparation.py + tests/test_audit_fixes.py — PASS | Aucune limite restante. |
| `MI-055` | **P1** | Input validation | `FIXED_AND_VERIFIED` | Gardes sur DataFrame vide / années invalides dans app.py et ui/filters.py ; omission du slider (affichage année unique) et bornage des presets lorsque min_y == max_y. | Inspection app.py + ui/filters.py — PASS | Aucune limite restante. |
| `MI-056` | **P1** | Schema | `FIXED_AND_VERIFIED` | Validation stricte du contrat de schéma (7 colonnes obligatoires) et rejet des clés composites dupliquées (Date, Segment, Zone) dans ui/data_context.py::validate_mobility_dataframe. | tests/test_audit_fixes.py::test_mi056_mi057_mi058_schema_duplicates_and_cache_invalidation — PASS | Aucune limite restante. |
| `MI-057` | **P1** | Quality | `FIXED_AND_VERIFIED` | Quarantaine diagnostiquée des dates invalides / clés nulles et neutralisation des valeurs infinies ou > 1e15 dans ui/data_context.py. | tests/test_audit_fixes.py::test_mi056_mi057_mi058_schema_duplicates_and_cache_invalidation — PASS | Aucune limite restante. |
| `MI-058` | **P1** | Cache | `FIXED_AND_VERIFIED` | Invalidation automatique du cache par empreinte de contenu (taille + mtime_ns + SHA-256) sur CSV principal, tables support, couches GeoJSON et feuille CSS. | tests/test_audit_fixes.py::test_mi056_mi057_mi058_schema_duplicates_and_cache_invalidation — PASS (3 -> 4 lignes détectées immédiatement après remplacement) | Aucune limite restante. |
| `MI-059` | **P1** | Session | `FIXED_AND_VERIFIED` | Séparation des clés persistantes de session (_gf_*) des clés widgets transitoires (mi_*) avec réhydratation automatique dans ui/filters.py. | QA navigateur multi-pages (Page 01 -> 03 -> 13 -> 01) — PASS | Aucune limite restante. |
| `MI-060` | **P2** | Export | `FIXED_AND_VERIFIED` | Conservation de Trimestre_Raw (T1–T4) au chargement et restauration intégrale lors de l'aperçu et de l'export CSV complet en Page 12. | tests/test_audit_fixes.py::test_mi060_raw_quarter_preserved — PASS | Aucune limite restante. |
| `MI-061` | **P2** | Responsiveness | `FIXED_AND_VERIFIED` | Retour à la ligne automatique (textwrap.wrap) des titres longs Plotly et ajustement dynamique de top_margin et taille de police (13.5 px) dans ui/chart_theme.py. | QA navigateur 1440 / 768 / 390 px — PASS | Aucune limite restante. |
| `MI-062` | **P2** | Performance | `FIXED_AND_VERIFIED` | Option explicite d'inclusion des modèles ML récursifs lourds (décochée par défaut pour réponse initiale rapide en ~1–2 s) dans pages/forecasting.py. | QA navigateur Page 09 — PASS | Aucune limite restante. |
| `MI-063` | **P2** | Performance | `FIXED_AND_VERIFIED` | Mise en cache dédiée (_cached_spatial_tab_summary, max_entries=16) des analyses spatiales UTM 29N et des 3 unions de tampons (400/500/800 m) par (année, mois) dans src/section_09_territorial.py. | QA navigateur Page 02 + tests/test_geographic_data.py — PASS | Aucune limite restante. |
| `MI-064` | **P2** | Capacity | `FIXED_AND_VERIFIED` | Ajout de plafonds max_entries explicites sur tous les caches @st.cache_data restants (statistical_dashboard.py, analytical_summary.py, geo_loader.py, data_context.py, theme.py). | Inspection code + tests/test_audit_fixes.py — PASS | Aucune limite restante. |
| `MI-065` | **P2** | Security | `FIXED_AND_VERIFIED` | Quota cumulé strict (10 fichiers max, 15 Mo total max) et affichage des noms de fichiers en texte brut échappé (st.text) dans pages/about.py. | Inspection pages/about.py + QA navigateur Page 14 — PASS | Aucune limite restante. |
| `MI-066` | **P2** | Deployment | `FIXED_AND_VERIFIED` | Ajout de bornes supérieures et inférieures testées dans requirements.txt, retrait de pytest et scikit-learn du runtime, et création de requirements-dev.txt. | Inspection requirements.txt & requirements-dev.txt — PASS | Aucune limite restante. |
| `MI-067` | **P2** | Error handling | `FIXED_AND_VERIFIED` | Remplacement des except Exception génériques par des exceptions ciblées avec journalisation logging.warning et métadonnées load_status/load_error dans geo_loader.py et regression_analysis.py. | tests/test_audit_fixes.py::test_mi067_corrupt_geojson_reports_error_metadata — PASS | Aucune limite restante. |
| `MI-068` | **P1** | Reporting | `FIXED_AND_VERIFIED` | Durcissement en fail-closed de _load_archived_v10_df dans scripts/evaluate_forecasting_reliability.py avec contrôle SHA-256 strict et levée de RuntimeError si l'archive Git est absente. | Inspection scripts/evaluate_forecasting_reliability.py — PASS | Aucune limite restante. |
| `MI-069` | **P2** | Documentation | `FIXED_AND_VERIFIED` | Mise à jour de docs/ACADEMIC_REPORT.md : correction CRS en UTM 29N (EPSG:32629), nuance sur l'évaluation rétrospective et les gains moteur vs dataset. | Inspection docs/ACADEMIC_REPORT.md — PASS | Aucune limite restante. |
| `MI-070` | **P3** | Documentation | `FIXED_AND_VERIFIED` | Harmonisation de README.md : suppression des compteurs divergents '55 tests', remplacement de l'aperçu par page01_dashboard_v110.png et alignement CI sans Docker. | Inspection README.md — PASS | Aucune limite restante. |
| `MI-071` | **P2** | QA | `FIXED_AND_VERIFIED` | Enrichissement de .github/workflows/ci.yml : installation requirements-dev.txt et ajout des assertions numériques P0 (MI-001 à MI-005) dans le smoke test CI. | Inspection .github/workflows/ci.yml + exécution locale pytest — PASS | Exécution distante GitHub Actions à vérifier lors du prochain push autorisé. |
| `MI-072` | **P3** | Maintenance | `MITIGATED` | Nettoyage des imports inutilisés, variables mortes et avertissements Ruff sur les modules modifiés (pages, src/forecasting, src/reconstruction, src/geo_loader, src/section_09_territorial, src/statistical_dashboard, ui/chart_theme). | Exécution pytest complète sans régression — PASS | Quelques scripts hors-ligne historiques (collect_geographic_data.py, extract_from_geofabrik.py) conservés intacts pour éviter tout risque de régression SIG. |
| `MI-073` | **P2** | Compatibility | `FIXED_AND_VERIFIED` | Remplacement des use_container_width dépréciés (statistical_dashboard.py:742, section_09_territorial.py:399) et initialisation unique via session_state pour geo_layer_* (suppression des 13 warnings widget). | QA navigateur sans avertissement widget/width — PASS | Aucune limite restante. |
| `MI-074` | **P3** | UX | `FIXED_AND_VERIFIED` | Qualification explicite de l'espace de dépôt de groupe comme optionnel (session uniquement) et mise en avant des livrables validés du projet en Page 14. | Inspection pages/about.py + QA navigateur Page 14 — PASS | Le dépôt durable multi-utilisateurs reste hors périmètre sans backend externe. |
| `MI-075` | **P1** | Sensitivity | `FIXED_AND_VERIFIED` | Alignement strict de tous les modes de fiabilité sur une origine calendaire commune (ex. 2013-12 pour Bus_Casa) et le même modèle avant tout calcul d'écart % dans uncertainty.py. | tests/test_audit_fixes.py::test_mi075_reliability_sensitivity_aligns_common_origin — PASS (origine unique 2013-12 partagée) | Aucune limite restante. |
| `MI-076` | **P1** | Forecast units | `FIXED_AND_VERIFIED` | Propagation d'unités adaptées à la fréquence (_unit_for_frequency : voyageurs/an en annuel, TMJA annuel pour daily_flow) dans data_preparation.py et pages/forecasting.py. | tests/test_audit_fixes.py::test_mi041_mi042_mi076_forecast_no_bfill_recomputed_reliability_and_annual_units — PASS (unit == 'voyageurs/an') | Aucune limite restante. |
| `MI-077` | **P1** | Time series | `FIXED_AND_VERIFIED` | Extraction du plus long bloc calendaire contigu (_extract_longest_contiguous_block) avant ACF/PACF et ADF/KPSS dans time_series_analysis.py et passage de l'index temporel depuis statistical_dashboard.py. | tests/test_audit_fixes.py::test_mi038_mi077_zero_base_growth_and_contiguous_acf_stationarity — PASS (n=24 contigus retenus sur série à trou 24m ; janvier seul refusé) | Aucune limite restante. |
| `MI-078` | **P2** | Statistics UI | `FIXED_AND_VERIFIED` | Affichage explicite de la méthode partielle effective (spearman_rank_residuals avec avertissement si Kendall sélectionné, jamais Pearson silencieux) dans correlation_analysis.py et statistical_dashboard.py. | tests/test_audit_fixes.py::test_mi033_mi078_partial_kendall_not_silent_pearson — PASS | Aucune limite restante. |
| `MI-079` | **P1** | Inference | `FIXED_AND_VERIFIED` | Mise à niveau de moving_block_bootstrap_ci vers un rééchantillonnage par blocs de clusters de dates complètes (date_cluster_block) sur les panels multi-territoires dans statistical_reliability.py et descriptive_statistics.py. | tests/test_audit_fixes.py::test_mi039_mi040_mi079_descriptive_missingness_weights_and_cluster_bootstrap — PASS (mode date_cluster_block vérifié) | Aucune limite restante. |
| `MI-080` | **P2** | Visualization | `FIXED_AND_VERIFIED` | Calcul dynamique de la période de couverture TCSP Combiné à partir des flux positifs non nuls de chaque métrique dans pages/temporal_dynamics.py (2025 uniquement pour les voyageurs). | Inspection pages/temporal_dynamics.py + QA navigateur Page 03 — PASS | Aucune limite restante. |

---

## 6. Points bloqués par données externes et points atténués

### 6.1 `BLOCKED_EXTERNAL_DATA` (3 points)

- **`MI-008` (P1 · Authenticity)** — Agency labels cannot substantiate observations : L'archivage des tableaux bruts primaires HCP/NARSA/ONCF/ADM/Casa Transports requiert l'obtention de fichiers externes non fournis.
  - *Mesure de transparence en place :* Création du registre transparent SOURCE_REGISTER.csv distinguant les 18 libellés sources en attente de tableaux primaires (SOURCE_LABELLED_PROVISIONAL) des couches OSM vérifiées localement, affiché en Page 13.
- **`MI-010` (P1 · Consistency)** — Urbanization identity broken : Harmonisation numérique exacte bloquée sans tables RGPH 1960–2004 primaires confirmant le dénominateur commun.
  - *Mesure de transparence en place :* Documenté dans KPI_DICTIONARY.md et SOURCE_REGISTER.csv ; CSV original préservé sans modification non documentée (confirmant l'écart historique 1965–2004 entre séries Population_Totale et Population_Urbaine/Taux_Urbanisation_Pct).
- **`MI-024` (P1 · Geography)** — Disjointness of interprovincial row unproven : Confirmation définitive de la couverture rurale bloquée sans dictionnaire officiel NARSA 2016–2017.
  - *Mesure de transparence en place :* Exclusion de 'Casablanca - Médiouna - Nouaceur' des agrégations provinciales chevauchantes et mention explicite de la réserve de périmètre rural NARSA dans SOURCE_REGISTER.csv et KPI_DICTIONARY.md.

### 6.2 `MITIGATED` (7 points)

- **`MI-012` (P1 · Growth)** — Growth changes denominator within a series : La réécriture uniforme de Variation_Mensuelle_Pct sur les 6 724 lignes modifierait le CSV gelé ; à intégrer dans une future release dataset v1.2.0.
  - *Garde-fou implémenté :* Documenté dans KPI_DICTIONARY.md et la documentation méthodologique sans réécrire les colonnes CSV historiques (préservation stricte de l'empreinte v1.1.0).
- **`MI-013` (P1 · Reconstruction)** — Long-gap evidence overstated : Aucune série officielle continue de 60+ mois n'est disponible dans le dépôt pour tester directement une lacune de 60 mois.
  - *Garde-fou implémenté :* Reclassement explicite du statut de validation dans src/reconstruction/pipeline.py en 'Validation extrapolée (lacune 48/60 mois > banc 6/12 mois)' lorsque gap_length excède le masque validé.
- **`MI-022` (P1 · GIS)** — Placeholder years treated as historical coverage : Les dates historiques exactes de chaque gare ONCF et route classée requièrent des archives externes non disponibles.
  - *Garde-fou implémenté :* Qualification explicite des années d'ouverture non documentées comme millésime géométrique actuel OSM dans SOURCE_REGISTER.csv, docs/ACADEMIC_REPORT.md et Page 02.
- **`MI-023` (P1 · GIS)** — Passenger station and mapped point definitions unresolved : Un appariement unitaire identifiant par identifiant nécessite le référentiel GTFS/arrêts officiel Casa Transports.
  - *Garde-fou implémenté :* Distinction explicite en Page 02 entre 'Points d'arrêt OSM' (incluant quais par sens, ex. 78 points Busway) et stock opérateur CSV (42 stations).
- **`MI-045` (P1 · Forecast validation)** — Retrospective reconstruction crosses origins : Une validation véritablement temps réel sur millésimes successifs exige de nouvelles publications futures non encore parues.
  - *Garde-fou implémenté :* Qualification explicite de l'évaluation prédictive comme 'évaluation rétrospective contrainte' sur toutes les séries reconstruites dans vintage_audit, Page 09 et docs/ACADEMIC_REPORT.md.
- **`MI-051` (P1 · Uncertainty)** — Nominal bands lack horizon-specific validation : Des intervalles conformes par horizon nécessiteraient davantage d'années officielles indépendantes.
  - *Garde-fou implémenté :* Étiquetage explicite des intervalles 80/95 % comme bandes heuristiques pré-test (σ₁ · h^γ) avec alerte automatique lorsque l'horizon demandé dépasse la taille validée du bloc Test.
- **`MI-072` (P3 · Maintenance)** — Unused imports and dead assignments : Quelques scripts hors-ligne historiques (collect_geographic_data.py, extract_from_geofabrik.py) conservés intacts pour éviter tout risque de régression SIG.
  - *Garde-fou implémenté :* Nettoyage des imports inutilisés, variables mortes et avertissements Ruff sur les modules modifiés (pages, src/forecasting, src/reconstruction, src/geo_loader, src/section_09_territorial, src/statistical_dashboard, ui/chart_theme).

---

## 7. Vérifications et résultats empiriques

### 7.1 Recalcul indépendant des KPI (`KPI_VALIDATION.csv`)

| KPI | Indicateur | Périmètre & période | Unité | Valeur indépendante (brut) | Valeur production | Écart abs. | Tolérance | Statut |
| --- | --- | --- | --- | :---: | :---: | :---: | :---: | :---: |
| `KPI-11` | Accidents corporels régionaux | Casablanca-Settat · 2020-01 | accidents/mois | `2486.0` | `2486.0` | `0.0` | `0.01` | **PASS** |
| `KPI-09` | Nouvelles immatriculations régionales | Casablanca-Settat · 2020-01 | véh./mois | `6335.0` | `6335.0` | `0.0` | `0.01` | **PASS** |
| `KPI-07` | Population régionale (9 provinces) | Casablanca-Settat · 2020-01 | habitants | `7302928.0` | `7302928.0` | `0.0` | `0.01` | **PASS** |
| `KPI-02a` | TMJA annuel Autoroute A3–A31 | Casa–Berrechid–Settat · 2025 | véh./jour | `42269.5622` | `42269.56` | `0.002192` | `0.05` | **PASS** |
| `KPI-02b` | TMJA annuel Postes permanents (bissextile) | Region Casablanca-Settat · 2024 | véh./jour | `13462.3443` | `13462.34` | `0.004262` | `0.05` | **PASS** |
| `KPI-01` | Voyageurs annuels Tramway | Casablanca · 2025 (12 mois) | voyageurs/an | `85800000.0` | `85800000.0` | `0.0` | `0.01` | **PASS** |
| `KPI-12` | Décès mensuels moyens (zéros inclus) | Province de Nouaceur · 2016 | décès/mois | `0.0833` | `0.0833` | `0.0` | `0.0001` | **PASS** |
| `KPI-05` | Saturation moyenne Busway (22 mois actifs) | Casablanca · 2024–2025 | % | `74.3545` | `74.3545` | `0.0` | `0.001` | **PASS** |
| `KPI-13` | IPC Transport annuel Casablanca (natif) | Casablanca · 2025 | Base 2017 | `117.1667` | `117.1667` | `0.0` | `0.001` | **PASS** |
| `KPI-06` | Observations travel_time officielles (hors KPI_Estimes) | Tous segments · official_only | lignes | `0.0` | `0.0` | `0.0` | `0.0` | **PASS** |

### 7.2 Suite de tests automatisés (`pytest`)

- **Commande exécutée :** `python -m pytest tests/ -q`
- **Résultat final vérifié :** **94 passed, 0 failed** (1 avertissement mineur `dateutil` issu du cas de test de date volontairement invalide `not-a-date` dans `test_mi056_mi057_mi058_schema_duplicates_and_cache_invalidation`).
- **Couverture de non-régression ajoutée :** 27 tests ciblés dans `tests/test_audit_fixes.py` (couvrant `MI-001` à `MI-006`, `MI-014`, `MI-016`, `MI-018`–`MI-021`, `MI-026`, `MI-030`–`MI-042`, `MI-044`, `MI-046`, `MI-048`–`MI-050`, `MI-056`–`MI-058`, `MI-060`, `MI-067`, `MI-075`–`MI-079`).
- **Contrôle d'intégrité CSV :** `verify_original_dataset_immutability('mobilite_casa_settat_final.csv', CONSOLIDATED_CSV_SHA256_LF)` → `immutable: True`.

### 7.3 Validation navigateur en direct (`http://localhost:8512`)

| Vérification | Résultat | Observation |
| --- | :---: | --- |
| **Page 01** (`1440×900`) | **PASS** | 0 exception Streamlit, 0 erreur console ; ventilation direct/dérivé/mixte/pré-service conforme ; `KeyError: 'Période'` détecté au premier passage puis corrigé en `'Période active'`. |
| **Persistance des filtres (`MI-059`)** | **PASS** | `Focus quinquennal (2021–2025)` (`1 560` obs.) conservé sur `Page 01 → Page 03 → Page 13 → Page 01`, puis réinitialisé proprement à `6 724` obs. |
| **Page 02** (SIG Folium) | **PASS** | Carte interactive chargée, 0 exception, 0 warning `geo_layer_*`. |
| **Page 06** (Parc & Sécurité) | **PASS** | KPIs cadrés sur un niveau unique (`2 254,5` accidents, `6 182` immatriculations en régional Casa–Settat) ; onglet Sécurité routière rendu proprement. |
| **Page 09** (Prévision Population) | **PASS** | Prévision *Population — Préfecture de Casablanca* exécutée sans `AttributeError`, avec trajectoire et projection annuelle 2030. |
| **Page 10** (`1440×900`) | **PASS** | 0 exception Streamlit, 0 erreur console (référence `'Période active'` corrigée). |
| **Page 13** (Méthodologie & Sources) | **PASS** | Registre `SOURCE_REGISTER.csv` visible dans le tableau interactif. |
| **Responsive `768×1024` (sidebar repliée)** | **PASS** | 0 px de débordement horizontal ; les 3 titres SVG de Page 01 tiennent strictement dans leur conteneur (`rightOverflowPx`: `-193 px`, `-49 px`, `-153 px`). |
| **Responsive `390×844`** | **PASS** | 0 px de débordement horizontal ; mise en page en 1 colonne ; 0 troncature de titre SVG. |

> **Note responsive mineure (non bloquante) :** à `768×1024` lorsque la barre latérale Streamlit reste ouverte par défaut au chargement initial, la colonne droite est comprimée (`181 px`), entraînant une troncature du titre de graphique jusqu'au repli de la sidebar. Un ajustement cosmétique mineur des marges axes peut également être envisagé sur `Chart 0` / `Chart 1` à `768 px`.

### 7.4 Résumé du registre des sources (`SOURCE_REGISTER.csv`)

- Total entrées : **19** (`18` libellés `Source_Reference` du CSV + `1` source géospatiale OSM/Geofabrik vérifiée localement).
- `SOURCE_LABELLED_PROVISIONAL` : **17**
- `MODEL_ESTIMATED_UNVERIFIED` : **1**
- `VERIFIED_LOCAL_EXTRACT` : **1**

---

## 8. Inventaire des fichiers modifiés et ajoutés

### 8.1 Fichiers modifiés (`git status --short` : 49 fichiers)

- `.github/workflows/ci.yml`
- `README.md`
- `app.py` *(contient aussi une modification locale préexistante d'en-tête préservée)*
- `docs/ACADEMIC_REPORT.md`
- `pages/about.py`
- `pages/analytical_summary.py`
- `pages/data_explorer.py`
- `pages/data_quality.py`
- `pages/economic_context.py`
- `pages/forecasting.py`
- `pages/historical_trends.py`
- `pages/methodology.py`
- `pages/road_safety.py`
- `pages/strategic_dashboard.py`
- `pages/temporal_dynamics.py`
- `requirements.txt`
- `scripts/evaluate_forecasting_reliability.py`
- `scripts/run_reconstruction_pipeline.py`
- `src/correlation_analysis.py`
- `src/descriptive_statistics.py`
- `src/forecasting/backtesting.py`
- `src/forecasting/data_preparation.py`
- `src/forecasting/evaluation.py`
- `src/forecasting/features.py`
- `src/forecasting/models.py`
- `src/forecasting/uncertainty.py`
- `src/forecasting/visualization.py`
- `src/geo_loader.py`
- `src/geo_processing.py`
- `src/hypothesis_testing.py`
- `src/indicator_registry.py`
- `src/reconstruction/audit.py`
- `src/reconstruction/comparison.py`
- `src/reconstruction/indicator_registry.py`
- `src/reconstruction/pipeline.py`
- `src/reconstruction/provenance.py`
- `src/reconstruction/validation.py`
- `src/regression_analysis.py`
- `src/seasonality_analysis.py`
- `src/section_09_territorial.py`
- `src/statistical_dashboard.py`
- `src/statistical_insights.py`
- `src/statistical_reliability.py`
- `src/statistical_validation.py`
- `src/time_series_analysis.py`
- `ui/chart_theme.py`
- `ui/data_context.py`
- `ui/filters.py`
- `ui/theme.py`

### 8.2 Nouveaux fichiers créés (9 fichiers non suivis avant ce rapport)

- `.gitattributes`
- `CORRECTION_TRACKER.csv`
- `KPI_DICTIONARY.md`
- `KPI_VALIDATION.csv`
- `SOURCE_REGISTER.csv`
- `data/dataset_manifest.json`
- `reports/RAPPORT_FACTUEL_TRAVAUX.md` *(fichier local préexistant préservé)*
- `requirements-dev.txt`
- `tests/test_audit_fixes.py`
- `reports/BILAN_CORRECTION_DETAILLE.md` *(le présent rapport)*
