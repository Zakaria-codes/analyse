> **Archive historique (v1.1.0-verif b1e5a99 / 2026-12-21)** — Instantané figé. Pour l'état actuel vérifié des tests et de la couverture, consulter le [README.md](../../README.md) et la CI GitHub Actions.

# FINAL INDEPENDENT VERIFICATION — Mobility Insights Casablanca–Settat

**Date de vérification :** 2026-12-21  
**Commit de référence audité :** `b1e5a99ddc5691e59d9dcc50a6254dc3f8d8e9bb` (`main`)  
**Périmètre :** Vérification indépendante complète (code source, calculs bruts, pipeline statistique, moteurs prédictifs, SIG, interface Streamlit 14 pages × 5 résolutions, environnement Python propre sans Docker, tests unitaires & régression, couverture de code, benchmarks, sécurité et intégrité SHA-256).  
**Politique Git :** Aucun `commit`, `push` ou déploiement n'a été effectué.

> **Note sur les documents de référence :** `CORRECTION_TRACKER.csv`, `KPI_VALIDATION.csv`, `KPI_DICTIONARY.md`, `SOURCE_REGISTER.csv`, `data/dataset_manifest.json` et `reports/BILAN_CORRECTION_DETAILLE.md` ont tous été audités directement. Le fichier externe `AUDIT_ISSUES.csv` n'est pas présent dans le dépôt ; l'ensemble des 80 constats (`MI-001` à `MI-080`) y est toutefois répertorié intégralement via `CORRECTION_TRACKER.csv`.

---

## 1. Verdict final : **READY WITH LIMITATIONS**

L'application **Mobility Insights Casablanca–Settat** est **techniquement opérationnelle, reproductible dans un environnement Python propre sans Docker, exempte de crash runtime sur ses 14 pages, et conforme à l'intégrité cryptographique SHA-256 de son dataset de production**. Toutes les régressions et corrections incomplètes découvertes lors de cette vérification indépendante ont été corrigées et couvertes par des tests de non-régression automatisés (**101 passed, 0 failed**).

Le verdict est **`READY WITH LIMITATIONS`** (et non `READY` absolu) pour des raisons **scientifiques et de données primaires** strictement documentées :
1. **93,13 % (`6 262 / 6 724`) des observations mensuelles** ne sont pas des relevés mensuels directs officiels mais des désagrégations de bilans annuels (`Mixte_Reelle_Estimee` : `3 252`), interpolations (`Interpolee` : `2 856`) ou estimations par modèle (`Estimee_Modele` : `154`).
2. **3 constats `BLOCKED_EXTERNAL_DATA` (`MI-008`, `MI-010`, `MI-024`)** restent non résolvables sans publication de documents primaires officiels additionnels.
3. **Limites résiduelles de couverture de test UI / scripts hors-ligne** (couverture globale `51 %` sur `9 295` instructions incluant les scripts de pages Streamlit non importés par pytest, contre `82–96 %` sur les moteurs métiers analytiques et prédictifs) et **dette de style mineure `ruff`** (`229` avertissements principalement stylistiques `RUF046`/`C408`/`I001`).

---

## 2. Intégrité du dataset original & recalcul indépendant des KPI

### 2.1 Contrôle cryptographique SHA-256 (`mobilite_casa_settat_final.csv`)

| Contrôle | Valeur attendue (`data/dataset_manifest.json` / `provenance.py`) | Valeur recalculée | Statut |
| --- | --- | --- | --- |
| Dimensions | `6 724 × 48` (`2 781 052` octets) | `6 724 × 48` (`2 781 052` octets) | **CONFORME** |
| SHA-256 brut (CRLF Windows) | `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706` | `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706` | **CONFORME** |
| SHA-256 canonique (LF cross-platform) | `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c` | `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c` | **CONFORME** |

Le fichier `mobilite_casa_settat_final.csv` et son schéma à 48 colonnes n'ont subi **aucune modification**.

### 2.2 Recalcul indépendant des KPI clés

- **`KPI-01` à `KPI-15` (référentiel `KPI_VALIDATION.csv`)** : concordent exactement avec le recalcul indépendant depuis le CSV brut (`écart = 0,00` sur les agrégats vérifiés).
- **TMJA annuel pondéré par jours calendaires (`MI-003`)** :
  - `Autoroute_A3_A31` (2025) : `42 269,562192 véh./j` (`écart = 0,00`)
  - `Trafic_Routier_Postes_Permanents` (2024 bissextile, 366 jours) : `13 462,344262 véh./j` (`écart = 0,00`)
  - `Tramway_Casa` (2025) : `235 068,48 voy./j` (`écart = 0,00`)
- **Flux régionaux sans double comptage (`MI-001`)** : accidents régionaux `2 486,0` (`2020-01`) / `1 983,0` (`2016-01`) ; nouvelles immatriculations `6 335,0` (`2020-01`) / `4 704,0` (`2014-01`).
- **Stocks démographiques invariants à l'ordre des lignes (`MI-002`)** : population `7 302 928,0` (`2020-01`) et `7 688 967,0` (`2024-12`).
- **Part officielle & ventilation des statuts (`KPI-15`)** : `420` `Reelle_Officielle` (incluant `49` zéros pré-service) + `42` `Calculee_Donnees_Reelles` = `462 / 6 724` (**`6,8709 %`**) ; `3 252` `Mixte_Reelle_Estimee` ; `2 856` `Interpolee` ; `154` `Estimee_Modele`.
- **Densité & part PIB (`KPI-08`, `KPI-14`)** : densité Préfecture de Casablanca 2024 = `14 861,8482 hab./km²` sur `216,53 km²` ; colonne `PIB_Regional_MDH` comprise entre `31,30 %` et `32,30 %` (moyenne `31,9833 %`, anomalie d'unité documentée `MI-008`).

---

## 3. Corrections précédentes vérifiées vs régressions / corrections incomplètes

### 3.1 Corrections précédentes confirmées valides
- Les 5 corrections critiques **P0** au cœur des moteurs de calcul (`MI-001` sur séries régulières et saisonnalité, `MI-002` sur `population`, `MI-003` TMJA pondéré, `MI-004` compatibilité `pandas 3.1.2` pour la prévision démographique, `MI-005` dans `extract_clean_indicator_frame` — zéro fuite `KPI_Estimes` en `official_only` sur les 22 indicateurs) sont **confirmées**.
- `MI-006` (SHA-256 canonique LF + CRLF), `MI-014` (masquage strict singletons), `MI-016` (années incomplètes), `MI-026` (exposition active), `MI-030` (blocage des unités hétérogènes), `MI-031`–`MI-038`, `MI-042`, `MI-044`, `MI-046`, `MI-049`, `MI-050`, `MI-056`–`MI-058`, `MI-060` (préservation `Trimestre_Raw`), `MI-067` (GeoJSON corrompu) et `MI-075`–`MI-077` sont **confirmés par tests automatisés**.
- Vérification des **13 cibles prédictives × 2 fréquences (`MS`/`YS` = 26 exécutions)** : 25 réussies sans erreur, 1 convenablement rejetée (`busway_passengers [YS]`, `n = 1 < 6`), zéro plantage.

### 3.2 Régressions, corrections incomplètes et nouveaux défauts découverts (tous corrigés)

| ID / Réf. | Gravité | Type | Constat empirique indépendant | Fichier(s) |
| --- | --- | --- | --- | --- |
| **F-01** (`MI-063`/`MI-021`) | **Haute** | Régression | Onglet 2 « Analyse spatiale » de Page 02 passait `spatial_month=0` (`"Tous les mois"`) sans convertir `0 → None` : filtrage `Mois == 0` vide (`Population / station` → `NaN`), et `compute_spatial_analytics` ignorait `selected_month`. | `src/section_09_territorial.py`, `src/geo_processing.py` |
| **F-02** (`MI-060`) | **Haute** | Régression | `src/statistical_dashboard.py` possédait une copie obsolète de `_INTERNAL_APP_HELPER_COLS` sans `Trimestre_Raw` ni `Methode_Effective_Cellule` → l'audit Page 08 affichait **`49 col.`** au lieu de **`48 col.`**. | `src/statistical_dashboard.py` |
| **F-03** (`F821` ruff) | **Haute** | Nouveau bug | `ORIGINAL_CSV_SHA256` utilisé à la ligne 775 de `src/reconstruction/pipeline.py` sans être importé (`NameError` garanti lors d'un appel avec `expected_sha256=None`). | `src/reconstruction/pipeline.py` |
| **F-04** (`MI-018`) | **Haute** | Incomplet | `build_provincial_multivariate_table` filtrait uniquement `geographic_level == "Province/Préfecture"`, excluant les 4 sous-zones de Casablanca (`2007–2023`) : Casablanca sous-estimée (`20 746/an` au lieu de `> 54 000/an`) et **absente** de l'ACP/clustering sur `2014–2024`. | `src/multivariate_analysis.py` |
| **F-05** (`MI-001`/`MI-002`) | **Moyenne** | Incomplet | `vehicle_stock` enchaînait `Grand Casablanca` (`2012 : 730 019`) vers `Mohammedia` (`2013 : 14 585`) avec `perimeter_break=False`. De plus, `compute_indicator_descriptive_profile` ne résolvait pas le grain géographique lorsque `zones=None`. | `src/indicator_registry.py`, `src/descriptive_statistics.py` |
| **F-06** (`MI-005` / Obj. 14) | **Moyenne** | Incomplet | Le graphique des statuts Page 08 (Onglet 9) comptait `Statut_Donnee` brut au lieu de `_cell_status`, et `classify_cell_provenance` attribuait `"Reelle_Officielle"` aux IPC broadcastés non natifs. | `src/statistical_dashboard.py`, `src/indicator_registry.py` |
| **F-07** (`MI-013`) | **Moyenne** | Incomplet | `reconstruction_metadata.csv` affichait encore `"Empiriquement validée"` pour les lacunes de `60` mois (`Bus_Casa`) et `48` mois (`Securite_Routiere`) supérieures aux bancs `12`/`6` mois, et Page 11 n'affichait pas la colonne `Validation_Status`. | `ui/data_context.py`, `pages/data_quality.py` |
| **F-08** (`MI-020`) | **Moyenne** | Incomplet | `compute_corridor_and_network_metrics` retombait sur `min(avail_years)` (année **future**) quand `selected_year < min(avail_years)` et conservait toute l'année quand le mois filtré était vide. | `src/geo_processing.py` |
| **F-09** (`MI-041`/`MI-047`/`MI-053`) | **Moyenne** | Incomplet | `plot_forecast_trajectory` n'appliquait jamais `title` à la figure (graphiques principaux Page 09 sans titre ni sous-titre) ; `MODEL_TIERS` gardait les anciens libellés `SARIMA (saisonnier)` / `SARIMAX` ; screening exogène à `0.75 * n` au lieu de `train_end` ; `.bfill()` résiduel dans `_fit_predict_sarimax`. | `src/forecasting/visualization.py`, `src/forecasting/data_preparation.py`, `src/forecasting/models.py`, `pages/forecasting.py`, `ui/chart_theme.py` |
| **F-10** (`MI-009`/`MI-019`/`MI-028`/`MI-080`) | **Basse–Moy.** | Incomplet | Page 10 comptait `9` réseaux (incluant `TCSP Combiné`) et ne séparait pas les zéros pré-service ni le repli `< 24` obs. ; Page 06 excluait les `0` accidents réels (`positive_mean`) et moyennait un stock `Reseau_Km_Reel` ; Page 03 Onglet `Voyageurs_Mois` omettait la note dynamique `TCSP Combiné`. | `pages/analytical_summary.py`, `pages/road_safety.py`, `pages/temporal_dynamics.py` |
| **F-11** (`MI-079`/`MI-064`/`MI-065`/`MI-070`) | **Basse–Moy.** | Incomplet | `moving_block_bootstrap_ci` créait des blocs à cheval sur des lacunes calendaires et n'était pas appelé avec `dates`/`groups` dans `compare_reliability_modes_sensitivity` et Page 08 ; `_cached_audit` sans `max_entries` ; échappement Markdown manquant dans l'avertissement de quota Page 14 ; `README.md` et `docs/ACADEMIC_REPORT.md` affichaient encore `67 passed`. | `src/statistical_reliability.py`, `src/statistical_dashboard.py`, `pages/about.py`, `README.md`, `docs/ACADEMIC_REPORT.md` |
| **F-12** (`MI-061` / Obj. 7) | **Haute (UX)** | Incomplet | Compression sidebar et graphiques étroits à `768 px`, titres non découpés dans `_apply_stat_layout` et 5 graphiques inline Page 08, léger clipping supérieur du titre et léger chevauchement légende/`Année` sur Page 01 à `768 px`. | `assets/styles.css`, `ui/chart_theme.py`, `src/statistical_visualization.py`, `src/statistical_dashboard.py` |
| **F-13** (`MI-022`) | **Basse** | Mitigé (amélioré) | Les autoroutes autres que `A3`/`A31` affichaient `"Ouverture vérifiée"` pour des repères OSM par défaut (`2001-01-01`), et le tooltip ferroviaire ne précisait pas `"état OSM actuel"`. | `src/geo_visualization.py` |

---

## 4. Réévaluation des 7 constats `MITIGATED` et préservation des 3 `BLOCKED_EXTERNAL_DATA`

### 4.1 7 constats `MITIGATED`
- **`MI-013` (Longues lacunes 48m/60m)** : **amélioration sûre appliquée** — normalisation à l'affichage dans `load_reconstruction_metadata` (`ui/data_context.py`) + ajout de `Validation_Status` et `Gap_Length` sur Page 11 (sans toucher aux `120 mois` RGPH directement validés en Leave-One-Census-Out).
- **`MI-022` (Millésimes OSM historiques)** : **amélioration sûre appliquée** — distinction explicite entre ouvertures vérifiées (`A3`, `A31`, `T1–T4`, `BW1–BW2`) et repères OSM non historisés (`2001-01-01`, rail). Les tracés historiques année par année restent indisponibles sans archive SIG externe.
- **`MI-012` (`Variation_Mensuelle_Pct` hétérogène)**, **`MI-023` (`78` points OSM Busway vs `42` stations opérateur)**, **`MI-045` (indépendance partielle fenêtre test 2025 reconstruite)**, **`MI-051` (calibration heuristique des intervalles)** et **`MI-072` (limites de la validation empirique hors-ligne)** : **confirmés comme correctement documentés et non modifiables sans données primaires externes ni altération du CSV**.

### 4.2 3 constats `BLOCKED_EXTERNAL_DATA` (préservés intacts)
- **`MI-008` (`PIB_Regional_MDH` exprimé en `%` du PIB national `31,3–32,3 %`)** : aucun compte régional officiel HCP en MDH présent dans le dépôt — **préservé intact et signalé**.
- **`MI-010` (écart d'identité d'urbanisation `Grand Casablanca`, max `0,8521 pp`, `84/540` lignes > `0,5 pp`)** : aucune table RGPH corrigée primaire disponible — **préservé intact**.
- **`MI-024` (agrégat inter-provincial `Casablanca - Médiouna - Nouaceur` en `2016–2017`)** : les 24 lignes réconcilient exactement (`2016 : 22 844 + 1 416 = 24 260` ; `2017 : 25 758 + 1 816 = 27 574`), mais aucune ventilation officielle par préfecture n'existe — **préservé intact**.

---

## 5. Correctifs implémentés & nouveaux tests de non-régression

Fichiers modifiés (minimaux, ciblés, sans refonte architecturale ni altération du CSV) :
- `src/section_09_territorial.py`, `src/geo_processing.py`, `src/geo_visualization.py`
- `src/statistical_dashboard.py`, `src/statistical_visualization.py`, `src/descriptive_statistics.py`, `src/multivariate_analysis.py`, `src/indicator_registry.py`, `src/statistical_reliability.py`
- `src/forecasting/visualization.py`, `src/forecasting/data_preparation.py`, `src/forecasting/models.py`, `pages/forecasting.py`
- `src/reconstruction/pipeline.py` (import manquant `ORIGINAL_CSV_SHA256`)
- `pages/temporal_dynamics.py`, `pages/road_safety.py`, `pages/analytical_summary.py`, `pages/data_quality.py`, `pages/about.py`
- `ui/data_context.py`, `ui/chart_theme.py`, `assets/styles.css`
- `README.md`, `docs/ACADEMIC_REPORT.md`
- `tests/test_audit_fixes.py` (+7 nouveaux tests `test_final_reg_*` couvrant tous les défauts corrigés)

---

## 6. Résultats empiriques : Tests, Couverture & Navigateur

### 6.1 Environnement Python propre sans Docker (Objectif 11)
- Création d'un `venv` Python `3.12.10` vierge hors dépôt (`scratch/clean_venv`).
- `pip install -r requirements-dev.txt --no-input` : **exit 0 en 58 s** (`streamlit 1.68.0`, `pandas 3.1.2`, `numpy 2.5.5`, `scipy 1.18.1`, `statsmodels 0.15.0`, `plotly 6.9.0`, `folium 0.20.0`, `streamlit-folium 0.28.1`, `geopandas 1.2.1`, `shapely 2.2.0`, `pyproj 3.8.0`, `branca 0.8.2`, `requests 2.34.2`, `pytest 9.2.0`, `pytest-cov 7.1.0`, `ruff 0.17.8`).
- `pip check` : **`No broken requirements found.`** (à la fois dans le venv propre et dans l'environnement système).
- *Note de compatibilité dépendances* : l'environnement système utilise `plotly 7.2.0` et `folium 1.0.0`, tandis que `requirements.txt` borne `plotly>=5.22.0,<7.0.0` et `folium>=0.17.0,<1.0.0`. Les 101 tests passent avec **les deux ensembles de versions**.

### 6.2 Suite complète pytest & couverture réelle (`clean_venv`)
- **Résultat final :** **`101 passed, 0 failed, 0 skipped` en `52,52 s`** dans le venv propre Python 3.12 (`pytest tests/ -q` après correction finale). Lors du run de mesure de couverture (`pytest tests/ -v --cov=src --cov=ui --cov=pages --cov-report=term-missing`), 100/101 tests avaient réussi avant correction de la clé `pipe["models"]` dans `test_final_reg_mi047_mi053_forecast_title_and_labels`.
- **Couverture totale (`9 295` instructions) : `51 %`** (`4 544` non couvertes, majoritairement les scripts de pages UI `pages/*.py` et modules hors-ligne `src/reconstruction/{audit,comparison,method_selection,pipeline,sensitivity}.py`).
- **Couverture des moteurs analytiques, SIG et prédictifs :**
  - `src/statistical_validation.py` : **96 %**
  - `src/forecasting/models.py` : **95 %**
  - `src/forecasting/backtesting.py` : **94 %**
  - `src/forecasting/data_preparation.py` : **94 %**
  - `src/statistical_insights.py` : **94 %**
  - `src/forecasting/evaluation.py`, `features.py`, `uncertainty.py` : **92 %**
  - `src/regression_analysis.py` : **91 %**
  - `src/multivariate_analysis.py` : **90 %**
  - `src/correlation_analysis.py` : **89 %**
  - `src/descriptive_statistics.py`, `src/indicator_registry.py` : **88 %**
  - `src/geo_validation.py`, `src/statistical_reliability.py` : **87 %**
  - `src/hypothesis_testing.py` : **85 %**
  - `src/geo_loader.py` : **84 %**
  - `src/geo_processing.py` : **82 %**
  - `ui/data_context.py` : **77 %** · `ui/navigation.py` : **80 %**

### 6.3 Audit navigateur Chromium headless (14 pages × 5 résolutions)
- **Pages 01 à 14 (`1440×900`)** : **14 / 14 chargées (`ok=True`, `exceptions=0`)**, temps de navigation `1,89–2,05 s`, iframe Folium vérifié sur Page `02` (`iframes=1`), onglet « Analyse spatiale & Accessibilité » ouvert sans erreur (`UTM 29N`, `ex=0`).
- **Vérifications interactives ciblées** :
  - Page `08` : rapporte **`48` colonnes** (aucune fuite de `49 col.`), pôle « Fiabilité et conclusions » OK.
  - Page `09` : soumission du formulaire « Lancer / Actualiser les prévisions » réussie (`ex=0`), **titre et sous-titre affichés** (`"Trajectoire historique et prévision (12 mois) — Demande Tramway Casablanca (Voyageurs/mois) ..."`).
  - Page `10` : affiche **`8` réseaux distincts** et mentionne explicitement les **zéros pré-ouverture**.
- **Matrice responsive (`1920×1080`, `1440×900`, `1024×768`, `768×1024`, `390×844`)** :
  - **Débordement horizontal (`scrollWidth - innerWidth`) : `0 px` sur 15 / 15 combinaisons testées.**
  - Largeurs effectives du contenu principal : `1 620 px` (`1920`), `1 140 px` (`1440`), `724 px` (`1024`), **`767 px` (`768`)**, **`390 px` (`390`)** (la sidebar passe désormais en overlay `position: fixed` sous `820 px` et les colonnes s'empilent à `100 %`).
  - Re-vérification visuelle après polish CSS/Plotly (`p01_768_chart.png`, `p01_390_chart.png`) : graphiques pleine largeur **`735 px`** à `768 px` et **`358 px`** à `390 px`, **`titleClipRight = 0 px`**, **`titleClipTop = 0 px`**, **`svgClipPx = 1 px`** (bordure 1 px du conteneur).
  - Chevauchement mineur repéré visuellement entre le label `Année` et la légende sur Page 01 à `768 px` → corrigé dans `ui/chart_theme.py` (`legend.y = -0.28`, `legend_bottom_margin = 98`).

### 6.4 Statut de sécurité & analyse statique (`ruff` + AST)
- **AST Sécurité (`app.py`, `pages/`, `src/`, `ui/`)** : `0` `eval`/`exec`, `0` `pickle.loads`, `0` `subprocess(..., shell=True)`, `0` `bare except`, `8` `unsafe_allow_html=True` (cartes HTML institutionnelles statiques / échappées via `html.escape`), `12` `except Exception` documentés.
- **`ruff check app.py pages src ui tests --statistics`** : `229` constats dont **`1` vrai bug (`F821 ORIGINAL_CSV_SHA256`, corrigé)** ; le reste est essentiellement stylistique (`84` `RUF046`, `67` `C408`, `21` `I001`, `13` `BLE001`).

---

## 7. Benchmarks de performance mesurés

Mesures réalisées sur Windows 11 / Python 3.12.10 (`bench_and_security.py` + mesure murale dédiée **sans** surcoût `tracemalloc`) :

| Opération | Temps froid | Temps chaud (cache) | Gain / Détail |
| --- | --- | --- | --- |
| Chargement dataset (`6 724 × 48`) | `357,23 ms` | `14,72 ms` | **`24,3×`** |
| Métadonnées reconstruction (`15 929` lignes) | `79,81 ms` | `23,94 ms` | `3,3×` |
| Chargement couches GeoJSON (12 couches) | `281,27 ms` | — | Cache `@st.cache_data` |
| Calcul spatial UTM 29N (`2025`) | `240,38 ms` | — | Cache par `(année, mois)` |
| Audit statistique complet (`48` col.) | `1 733,0 ms` | — | Cache `max_entries=4` |
| Mémoire Python (`tracemalloc`) | `19,98 Mo` (après load) | `49,69 Mo` (pic total) | RSS : `193 → 218 → 284 Mo` |

**Latence murale réelle des pipelines de prévision (`MS`, horizon 12 mois, sans `tracemalloc`) :**

| Cible prédictive | Préparation | Pipeline multi-modèles | Total | Meilleur modèle pré-test |
| --- | --- | --- | --- | --- |
| `ipc_transport_casa` (`n=116`, 10 mod.) | `638,7 ms` | `6 144,2 ms` | **`6,78 s`** | `moving_average` |
| `tramway_passengers` (`n=157`, 9 mod.) | `1 014,5 ms` | `7 411,6 ms` | **`8,43 s`** | `naive` |
| `bus_passengers` (`n=216`, 9 mod.) | `815,7 ms` | `8 321,4 ms` | **`9,14 s`** | `holt_winters` |
| `highway_a3_traffic` (`n=108`, 10 mod.) | `764,3 ms` | `9 870,3 ms` | **`10,63 s`** | `random_forest` |

---

## 8. Préparation au déploiement (Streamlit Community Cloud, sans Docker)

- **Point d'entrée :** `app.py` (navigation `st.navigation`, exécution paresseuse par page).
- **Dépendances :** `requirements.txt` installable proprement en < 60 s sans Docker ni secret requis (`requirements-dev.txt` isolé pour les tests/lint).
- **Compatibilité multiplateforme :** SHA-256 canonique LF indépendant des fins de ligne Windows/Linux.
- **Recommandation avant déploiement** : envisager d'élargir progressivement les tests d'intégration sur `pages/` et de traiter les 229 avertissements stylistiques `ruff` si un linter strict est activé en CI.

---

## 9. Limitations scientifiques et techniques restantes

1. **Part élevée de données reconstruites (`93,13 %`)** : aucune amélioration logicielle ne remplace des relevés mensuels directs non publiés.
2. **3 blocages externes (`MI-008`, `MI-010`, `MI-024`)** : nécessitent des comptes régionaux HCP en MDH, une table RGPH réconciliée et une ventilation provinciale `2016–2017` de `Casablanca - Médiouna - Nouaceur`.
3. **Géométries SIG OpenStreetMap** : reflètent l'état actuel du réseau (non historisé année par année) et des zones tampons euclidiennes à vol d'oiseau.
4. **Couverture de test UI** : les fichiers `pages/*.py` et certains modules hors-ligne de `src/reconstruction/` sont validés via navigateur headless (Pages 01–14) plutôt que via tests unitaires pytest (`51 %` global, `82–96 %` sur les moteurs).
5. **Version legacy `requirements-backend.txt`** : fichier hérité mentionnant `scikit-learn` et `pytest` mélangés ; `requirements.txt` et `requirements-dev.txt` constituent les fichiers de référence.
