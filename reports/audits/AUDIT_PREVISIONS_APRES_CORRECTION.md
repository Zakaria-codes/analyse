# Audit du Moteur de Prévision Après Correction — Mobility Insights Casablanca–Settat

> **Périmètre audité et corrigé :** `src/forecasting/` (`evaluation.py`, `uncertainty.py`, `backtesting.py`, `visualization.py`), Page 07 ([pages/forecasting.py](../../pages/forecasting.py)), suite de tests ([tests/test_forecasting_validation.py](../../tests/test_forecasting_validation.py)) et méthodologie unifiée ([docs/FORECASTING_METHODOLOGY.md](../../docs/FORECASTING_METHODOLOGY.md)).  
> **Environnement de validation :** Python `3.12.10`, Streamlit `1.69.0`, Pytest `9.2.0`, Playwright Chromium headless (`1440 × 900` et `390 × 844`).  
> **Intégrité du CSV brut :** `mobilite_casa_settat_final.csv` strictement inchangé (`6 724 × 48`, empreinte SHA-256 LF `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`).

---

## 1. Synthèse avant / après des 7 défauts d'audit résolus

| # | Défaut identifié lors de l'audit précédent | Correction réellement implémentée | Preuve empirique vérifiée |
| --- | --- | --- | --- |
| **1** | Backtesting multi-périodes de la Page 07 figé à `horizon=12` pour plusieurs horizons mensuels | Évaluation rolling-origin indépendante par horizon (`3, 6, 12, 24, 60` mois et `1, 2, 3, 5` ans) via `run_horizon_rolling_origin_evaluation()` et `_cached_horizon_eval()` | Sur IPC Transport (`MS`), `H=3` (8 fenêtres), `H=6` (8), `H=12` (6), `H=24` (3), `H=60` (1) retournent des résultats distincts |
| **2** | Les horizons `3`, `6` et `12` mois réutilisaient le même ratio agrégé `1,252` sur IPC Transport | Suppression totale du réemploi de `H=12` ; calcul de chaque ratio exact sur sa propre tranche d'horizon `H` | Protocole 4 fenêtres IPC Transport (procédure auto) : **`0,967`** (`H=3`), **`1,152`** (`H=6`), **`1,252`** (`H=12`) |
| **3** | Validation multi-périodes limitée au modèle auto-sélectionné (et aux 2 IPC en `MS`) | Généralisation multi-horizons à **toutes les 7 séries UI** (`MS` et `YS`) et à **tous les modèles éligibles** séparément | `364` configurations évaluées dans [BENCHMARK_PREVISIONS_PAR_HORIZON.csv](../benchmarks/BENCHMARK_PREVISIONS_PAR_HORIZON.csv) et `1 281` fenêtres dans [BACKTEST_MULTI_PERIODES.csv](../benchmarks/BACKTEST_MULTI_PERIODES.csv) |
| **4** | La consultation manuelle d'un autre modèle retombait sur la seule dernière fenêtre holdout | Sélecteur `Modèle consulté` placé au-dessus des 3 onglets, liant les KPI, graphiques, intervalles, onglet 3 et qualification dynamique au modèle fixe choisi | Playwright Page 07 : bascule manuelle vers `SARIMA` actualise le ratio en direct à **`1,121`** (`H=12`) et synchronise l'onglet 3 |
| **5** | Confusion entre performance d'un modèle fixe et performance de la procédure de sélection automatique | Séparation explicite des 3 rôles : **(A)** chaque modèle fixe, **(B)** procédure automatique (`auto_selection`), **(C)** modèle consulté | `IPC Transport MS H=12` (6 fenêtres) : SES fixe **`1,014`**, SARIMA fixe **`1,121`**, MA fixe **`1,227`**, Procédure auto **`1,246`** |
| **6** | Sous-couverture empirique des intervalles à 95 % (heuristique gaussienne seule, `75,0 %` sur IPC Transport) | Calibration conforme empirique à échantillon fini sur résidus pré-test (`n_cal >= 12` pour IC 80 %, `n_cal >= 18` pour IC 95 %), sans aucune donnée du test final | Moyenne mensuelle (`231` configs) : PICP 80 % = **`87,2 %`**, PICP 95 % = **`95,5 %`** (`182/231` calibrées par méthode conforme) |
| **7** | Risque de sur-confiance sur séries reconstruites sans millésimes historiques | Maintien strict du statut `Scénario rétrospectif conditionnel` dès que la part reconstruite `≥ 50 %`, alignement fin décembre sur `H ∈ {12, 24, 60}`, mention explicite de l'absence de millésimes *as-of* | **`209 / 209`** configurations reconstruites restent qualifiées en `Scénario rétrospectif conditionnel` (0 faux positif qualifié) |

---

## 2. Reproduction des références historiques d'audit (Phase 10 — zéro codage en dur)

Sur les 4 coupures historiques disjointes IPC (`2023-08`, `2024-08`, `2025-08`, `2026-08`) exécutées par `run_multi_period_backtest_evaluation()` à partir des erreurs absolues exactes non arrondies (`compute_exact_aggregate_ratio`) :

| Série & Protocole de référence (4 fenêtres IPC) | Modèle / Rôle | Horizon évalué | Cible d'audit attendue | Valeur mesurée exacte | Écart absolu |
| --- | --- | --- | --- | --- | --- |
| IPC Transport Casablanca | Procédure de sélection automatique | 3 premiers mois | ≈ `0,967` | **`0,967`** (`0,966977`) | `0,000` |
| IPC Transport Casablanca | Procédure de sélection automatique | 6 premiers mois | ≈ `1,152` | **`1,152`** (`1,152142`) | `0,000` |
| IPC Transport Casablanca | Procédure de sélection automatique | 12 mois | ≈ `1,252` | **`1,252`** (`1,251561`) | `0,000` |
| IPC Carburants Casablanca | Procédure de sélection automatique | 12 mois | ≈ `0,999` | **`0,999`** (`0,998921`) | `0,000` |
| IPC Transport Casablanca | Modèle fixe `SARIMA` | 12 mois | ≈ `1,406` | **`1,406`** | `0,000` |
| IPC Carburants Casablanca | Modèle fixe `Moyenne mobile` | 12 mois | ≈ `1,270` | **`1,270`** | `0,000` |

*Compléments mesurés sur ce même protocole 4 fenêtres IPC (12 mois) :*
- **IPC Transport (`H=12`) :** Naïf = `1,000` · SES fixe = `1,016` · Moyenne mobile fixe = `1,248` · SARIMA fixe = `1,406` · Holt-Winters fixe = `1,531` · Procédure auto = `1,252`.
- **IPC Carburants (`H=3 / H=6 / H=12`) :** Procédure auto = `0,953` (`H=3`), `0,956` (`H=6`), `0,999` (`H=12`) ; SES fixe `H=12` = `1,022` ; SARIMA fixe `H=12` = `1,361`.

---

## 3. Résultats du protocole Rolling-Origin multi-horizons (7 séries UI × `MS` & `YS`)

L'ensemble des `364` configurations (`7` séries UI × horizons mensuels `3, 6, 12, 24, 60` + annuels `1, 2, 3, 5` × tous modèles fixes + procédure automatique, chevauchement `0,0 %`) est consigné dans [BENCHMARK_PREVISIONS_PAR_HORIZON.csv](../benchmarks/BENCHMARK_PREVISIONS_PAR_HORIZON.csv) et [BENCHMARK_PREVISIONS_PAR_MODELE.csv](../benchmarks/BENCHMARK_PREVISIONS_PAR_MODELE.csv).

### 3.1. Répartition globale des 364 qualifications dynamiques

| Statut dynamique (`evaluate_model_qualification`) | Nombre de configurations | Explication empirique |
| --- | --- | --- |
| **Prévision évaluée avec résultats robustes** | **0** | Aucun modèle ne bat le Naïf de `≥ 5 %` sur des séries officielles multi-origines sans réserve |
| **Prévision évaluée avec réserves** | **2** | Uniquement `Lissage exponentiel (SES)` fixe à très court terme (`H = 3` mois) sur IPC Transport (`0,996`) et IPC Carburants (`0,998`) |
| **Scénario exploratoire** | **68** | Séries officielles IPC où le modèle ne bat pas le Naïf (ou nombre de fenêtres insuffisant, ex. `H = 60` avec 1 fenêtre) |
| **Scénario rétrospectif conditionnel** | **209** | Toutes les configurations portant sur les 5 séries majoritairement reconstruites (`50 %` à `100 %`) |
| **Données insuffisantes** | **85** | Séries annuelles (`YS`) ou horizons longs sans fenêtre complète évaluable (`INSUFFICIENT_HISTORY`) |
| **Prévision non admissible** | **0** | Aucune des 7 séries actives UI n'est constante ou non éligible |

> **Constat scientifique assumé explicitement :** sur les séries mensuelles officielles (`IPC Transport` et `IPC Carburants`), **le modèle Naïf de persistance (ou le quasi-persistant `SES` à `H = 3` mois)** reste le meilleur benchmark empirique. Dès `H ≥ 6` mois, aucun modèle statistique fixe ni la procédure de sélection automatique ne bat le Naïf sur origines glissantes disjointes.

### 3.2. IPC Transport Casablanca (`MS`, `0,0 %` reconstruit) — Détail par horizon

| Horizon `H` | Fenêtres (pts) | Modèle fixe `Naïf` | Modèle fixe `SES` | Modèle fixe `MA` | Modèle fixe `SARIMA` | Procédure `Auto` | Couv. IC 95 % (`SES` / `SARIMA`) | Qualification (`SES` / `Auto`) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **3 mois** | 8 (24 pts · 4 saisons) | `1,000` | **`0,996`** | `1,193` | `1,079` | `1,050` | `87,5 %` / `91,7 %` | **Avec réserves** / Exploratoire |
| **6 mois** | 8 (48 pts · 2 saisons) | `1,000` | `1,003` | `1,039` | `1,178` | `1,146` | `95,8 %` / `95,8 %` | Exploratoire / Exploratoire |
| **12 mois** | 6 (72 pts) | `1,000` | `1,014` | `1,227` | `1,121` | `1,246` | `97,2 %` / `98,6 %` | Exploratoire / Exploratoire |
| **24 mois** | 3 (72 pts) | `1,000` | `1,012` | `1,159` | `1,178` | `1,141` | `97,2 %` / `98,6 %` | Exploratoire / Exploratoire |
| **60 mois** | 1 (60 pts · `LIMITED`) | `1,000` | `1,005` | `1,073` | `0,548` | `0,548` | `95,0 %` / `98,3 %` | Exploratoire (`1 < 2` fen.) |

### 3.3. IPC Carburants Casablanca (`MS`, `0,0 %` reconstruit) — Détail par horizon

| Horizon `H` | Fenêtres (pts) | Modèle fixe `Naïf` | Modèle fixe `SES` | Modèle fixe `MA` | Modèle fixe `SARIMA` | Procédure `Auto` | Couv. IC 95 % (`SES` / `SARIMA`) | Qualification (`SES` / `Auto`) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **3 mois** | 8 (24 pts · 4 saisons) | `1,000` | **`0,998`** | `1,194` | `1,118` | `1,439` | `87,5 %` / `79,2 %` | **Avec réserves** / Exploratoire |
| **6 mois** | 8 (48 pts · 2 saisons) | `1,000` | `1,014` | `1,201` | `1,049` | `1,079` | `91,7 %` / `91,7 %` | Exploratoire / Exploratoire |
| **12 mois** | 6 (72 pts) | `1,000` | `1,013` | `1,207` | `1,185` | `1,230` | `97,2 %` / `97,2 %` | Exploratoire / Exploratoire |
| **24 mois** | 3 (72 pts) | `1,000` | `1,018` | `1,242` | `1,127` | `1,153` | `97,2 %` / `97,2 %` | Exploratoire / Exploratoire |
| **60 mois** | 1 (60 pts · `LIMITED`) | `1,000` | `1,001` | `1,024` | `1,008` | `1,008` | `95,0 %` / `95,0 %` | Exploratoire (`1 < 2` fen.) |

### 3.4. Autres séries mensuelles (`H = 12`) et fréquence annuelle (`YS`)

- **Séries reconstruites `MS` (`H = 12`, alignées fin décembre) :**
  - `tramway_passengers` (`99,4 %` rec., 6 fen./72 pts) : SES `0,995`, SARIMA `1,241`, Auto `1,155` → **Scénario rétrospectif conditionnel**.
  - `highway_a3_traffic` (`100,0 %` rec., 6 fen./72 pts) : SES `0,997`, SARIMA `1,254`, Auto `0,978` → **Scénario rétrospectif conditionnel**.
  - `permanent_posts_traffic` (`50,0 %` rec., 5 fen./60 pts) : SES `1,004`, SARIMA `1,022`, Auto `1,186` → **Scénario rétrospectif conditionnel**.
  - `tnr_passengers` (`100,0 %` rec., 5 fen./60 pts) : SES `0,999`, SARIMA `1,908`, Auto `1,265` → **Scénario rétrospectif conditionnel**.
  - `tramway_saturation` (`100,0 %` rec., 6 fen./72 pts) : SES `0,984`, SARIMA `0,972`, Auto `1,213` → **Scénario rétrospectif conditionnel**.
- **Fréquence annuelle (`YS`, `H = 1, 2, 3, 5` ans) :** aucune série n'atteint un statut opérationnel qualifié (`Données insuffisantes` sur IPC/A3/Postes/TNR et `Scénario rétrospectif conditionnel` sur Tramway). En particulier, `H = 5` ans retourne `INSUFFICIENT_HISTORY` (`0` fenêtre) sur `permanent_posts_traffic` et `tnr_passengers`, et `LIMITED_WINDOWS` (`1` fenêtre) sur les autres cibles.

---

## 4. Validation des intervalles de prévision (`VALIDATION_INTERVALLES.csv`)

Détail complet sur les `360` configurations évaluables dans [VALIDATION_INTERVALLES.csv](../validation/VALIDATION_INTERVALLES.csv) :

| Fréquence | Configurations | Couv. observée 80 % (cible `80 %`) | Couv. observée 95 % (cible `95 %`) | Taille calibration pré-test (`n_cal` moy.) | Configurations calibrées conformes IC 95 % |
| --- | --- | --- | --- | --- | --- |
| **Mensuelle (`MS`)** | `231` | **`87,2 %`** | **`95,5 %`** | `30,9` résidus pré-test | **`182 / 231`** (`78,8 %`) |
| **Annuelle (`YS`)** | `129` | **`68,6 %`** | **`82,5 %`** | `4,1` résidus pré-test | **`0 / 129`** (`0 %` — étiquetées *Heuristique*) |

- **Gain empirique avant / après :** sur `IPC Transport`, la couverture 95 % qui chutait à `75,0 %` avec les bandes gaussiennes heuristiques atteint désormais **`87,5 %` à `98,6 %`** sur tous les horizons mensuels (`3` à `60` mois) avec calibration conforme pré-test.
- **Transparence en annuel (`YS`) :** lorsque `n_cal < 12` (moyenne `4,1`), le moteur refuse la calibration conforme, conserve un statut explicite `Heuristique pré-test` et expose les limites de validité directement dans l'onglet 3 de la Page 07.

---

## 5. Résultats des vérifications exécutées (Pytest, Ruff, Playwright, Perturbation)

1. **Suite Pytest complète (environnement propre Python `3.12.10`, exécution sans contention) :**
   - Commande : `python -m pytest tests/ -q --cov=src --cov=ui --cov=pages --cov-report=term-missing --cov-fail-under=50`
   - Résultat : **`191 passed, 0 failed, 0 skipped`** en `164,97 s` (`8` nouveaux tests dédiés dans [tests/test_forecasting_validation.py](../../tests/test_forecasting_validation.py)).
   - **Couverture combinée `src/ + ui/ + pages/` : `88,15 %`** (`11 432` instructions, `1 355` non couvertes) :
     - `src/forecasting/backtesting.py` : **`96 %`** · `models.py` : **`96 %`** · `uncertainty.py` : **`94 %`** · `data_preparation.py` : **`93 %`** · `evaluation.py` : **`93 %`** · `features.py` : **`92 %`** · `visualization.py` : **`87 %`** · `pages/forecasting.py` : **`87 %`**.
2. **Contrôle statique Ruff :** `python -m ruff check .` → **`All checks passed!`** (`0` erreur).
3. **Tests de non-fuite temporelle par perturbation future (`test_future_perturbation_invariance_zero_temporal_leakage`) :**
   - Multiplication par `50×` de toutes les observations postérieures à une origine `orig` : les prévisions futures (`forecast`), les bornes d'intervalles (`lower_95`, `upper_95`), la taille `n_cal` et le modèle sélectionné restent **strictement identiques au bit près** (`max_abs_diff == 0.0`).
4. **Navigation et téléchargements réels Playwright Chromium (Page 07 — `/previsions-mobilite`) :**
   - Temps de chargement complet Page 07 à froid (incluant benchmark multi-horizons et référence 4 fenêtres) : **`8,44 s`**, **0 Traceback / 0 Exception**.
   - Affichage vérifié de l'horizon demandé (`12 mois`) et de la mention `Calibration conforme pré-test`.
   - **Changement manuel de modèle** (`Modèle consulté` → `SARIMA`) : mise à jour en direct du ratio agrégé à **`1,121`** et synchronisation immédiate de l'onglet 3 (`Intervalles, Fiabilité & Limites`).
   - **Onglet 2** : graphique `Modèles fixes vs Procédure automatique`, graphique `Comparaison des performances par horizon`, téléchargement réel de `benchmark_multi_horizons_ipc_transport_casa_MS.csv` (**`35` lignes**, horizons **`[3, 6, 12, 24, 60]`**).
   - **Onglet 3** : téléchargement réel de `validation_intervalles_ipc_transport_casa_12m.csv` (**`7` lignes** : 6 modèles fixes + procédure auto).
   - **Responsive mobile `390 × 844`** : **`0 px`** de débordement horizontal.
5. **Intégrité du dataset brut :** `mobilite_casa_settat_final.csv` strictement identique avant et après intervention (`77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`).

---

## 6. Limites scientifiques résiduelles assumées

1. **Absence de millésimes historiques (*as-of vintages*)** : pour les séries mensuelles désagrégées à partir de bilans annuels (`50 %` à `100 %` reconstruites), il est impossible de reconstituer sans accès aux archives mensuelles primaires ce qu'aurait vu un prévisionniste en cours d'année ; ces séries demeurent donc en `Scénario rétrospectif conditionnel`.
2. **Faible prévisibilité structurelle des IPC au-delà de 3 mois** : les chocs tarifaires et pétroliers exogènes rendent la persistance naïve difficile à battre ; seule la quasi-persistance `SES` obtient un gain marginal à `H = 3` mois (`-0,4 %` / `-0,2 %` MAE).
3. **Historique court en fréquence annuelle (`YS`)** : `6` à `14` années civiles complètes interdisent toute calibration conforme (`n_cal ≤ 5`) et rendent les horizons `3` à `5` ans exploratoires ou insuffisants.
4. **Projections 2030** : conservées exclusivement à titre de **scénarios exploratoires conditionnels** (intervalles heuristiques `ρ = 0,70`), jamais présentées comme des prévisions validées hors échantillon.

---

## 7. Inventaire des 6 livrables produits

| Livrable | Emplacement | Contenu vérifié |
| --- | --- | --- |
| Rapport d'audit après correction | [reports/audits/AUDIT_PREVISIONS_APRES_CORRECTION.md](AUDIT_PREVISIONS_APRES_CORRECTION.md) | Ce document (synthèse avant/après, reproduction Phase 10, résultats, tests) |
| Méthodologie de prévision | [docs/FORECASTING_METHODOLOGY.md](../../docs/FORECASTING_METHODOLOGY.md) | Méthodologie unifiée : backend vs UI, rolling-origin, métriques exactes, calibration conforme, grille 6 statuts |
| Benchmark par horizon | [reports/benchmarks/BENCHMARK_PREVISIONS_PAR_HORIZON.csv](../benchmarks/BENCHMARK_PREVISIONS_PAR_HORIZON.csv) | `364` lignes (`7` séries × `MS`/`YS` × tous horizons × modèles fixes & auto) |
| Benchmark par modèle | [reports/benchmarks/BENCHMARK_PREVISIONS_PAR_MODELE.csv](../benchmarks/BENCHMARK_PREVISIONS_PAR_MODELE.csv) | `360` lignes évaluables triées par série, fréquence, modèle et horizon |
| Backtesting multi-périodes | [reports/benchmarks/BACKTEST_MULTI_PERIODES.csv](../benchmarks/BACKTEST_MULTI_PERIODES.csv) | `1 281` évaluations détaillées (rolling-origin + 4 fenêtres référence IPC) |
| Validation des intervalles | [reports/validation/VALIDATION_INTERVALLES.csv](../validation/VALIDATION_INTERVALLES.csv) | `360` lignes (`PICP 80/95 %`, largeurs, `n_cal`, méthodes conforme/heuristique) |
