# Méthodologie de Reconstruction Historique, Validation Empirique et Traçabilité Scientifique

**Projet :** Mobility Insights — Casablanca–Settat (`v1.1.0`)  
**Jeu de données de production unique consolidé :** `mobilite_casa_settat_final.csv` (`6 724 × 48`, SHA-256 : `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706`)  
**Archive originale v1.0.0 (historique Git `c16d9ed`) :** SHA-256 `319a51493e65956644e8a98e065da75d8efdc348588f48228b879bac3202ca46`

---

## 1. Problématique de disponibilité des données historiques

Le jeu de données historique de mobilité de la région Casablanca–Settat couvre la période **1960–2026** à travers **16 segments analytiques** et **18 sources institutionnelles officielles** (HCP, Casa Transports, ONCF, ADM, MEE/DGR, NARSA, Gendarmerie Royale, M'dina Bus, Cour des Comptes).

Dans les archives publiques marocaines, la grande majorité des bilans sont publiés à une **granularité annuelle** (bilans d'exploitation Tramway, ONCF, ADM, NARSA) ou **décennale** (recensements RGPH 1960, 1971, 1982, 1994, 2004, 2014, 2024). Seules **462 observations sur 6 724 (6,87 %)** sont des relevés mensuels directs officiels (`Reelle_Officielle` : 420) ou calculés directement sur comptages réels (`Calculee_Donnees_Reelles` : 42). Les **6 262 observations restantes (93,13 %)** sont des séries mensuelles reconstruites (`Mixte_Reelle_Estimee` : 3 252 ; `Interpolee` : 2 856 ; `Estimee_Modele` : 154).

**Principe directeur absolu :** aucune méthode mathématique de reconstruction n'augmente le taux d'authenticité (`6,87 %` avant et après). L'objectif est d'améliorer la **rigueur économétrique**, la **cohérence physique et comptable**, la **validation empirique**, la **quantification d'incertitude** et la **traçabilité cellule par cellule**.

---

## 2. Audit de la méthodologie originale (`reports/RECONSTRUCTION_BASELINE_AUDIT.md`)

L'audit forensique du CSV original a mis en évidence 5 faiblesses documentées :

1. **1 490 violations d'intégralité** dans `Securite_Routiere` (`Nombre_Accidents` : 393, `Nombre_Deces` : 401, `Nombre_Blesses_Graves` : 352, `Nombre_Blesses_Legers` : 344) générées par une désagrégation proportionnelle arrondie à 1 décimale, induisant **91 sommes annuelles non entières** et un écart régional/provincial de `+0,4` en 2020.
2. **Effet escalier Décembre → Janvier (*step problem*)** : la désagrégation année par année par parts mensuelles fixes crée des sauts artificiels en janvier (`Bus_Casa` : **41,66 %** vs 8,40 % soit ratio **4,96×** ; `Trafic_Routier_Postes_Permanents` : **34,23 %** vs 14,21 % soit **2,41×** ; `Tramway_Casa` : **21,56 %** vs 9,00 % soit **2,40×** ; `Autoroutes_National_ADM` : profil répété identiquement avec `corr = 1,0000`).
3. **Écart de réconciliation multimodale TCSP 2025** : `Tramway_Casa` (`85 800 002`) + `Busway_Casa` (`24 200 000`) différait de `TCSP_Casa_Combine` (`110 000 000`) jusqu'à **520 voyageurs/mois**.
4. **Anomalie d'unité sur `PIB_Regional_MDH`** : valeurs comprises entre `31,3` et `32,3` (part en **%** du PIB national, et non en MDH) avec diffusion statique de `32,3` sur `Contexte_Demographique` (1994–2024). Aucune conversion en MDH n'est inventée sans comptes régionaux officiels complets.
5. **Nuance de provenance par cellule** : 119 lignes classées `Reelle_Officielle` portent des colonnes auxiliaires diffusées ou estimées (`Population_Totale(interp_RGPH)`, `Temps_Trajet_Moyen_Min`).

---

## 3. Classification sémantique des indicateurs (`src/reconstruction/indicator_registry.py`)

Les 28 variables numériques sont classées par famille et nature comptable :

- **Flux additifs entiers (`sum`)** : `Voyageurs_Mois`, `Nombre_Accidents`, `Nombre_Deces`, `Nombre_Blesses_Graves`, `Nombre_Blesses_Legers`, `Immatriculations_Nouvelles`.
- **Flux journaliers / TMJA (`calendar_weighted_mean`)** : `Usagers_ou_Vehicules_Jour_Estime`.
- **Stocks démographiques (`census_anchor`, entiers)** : `Population_Totale`, `Population_Urbaine`, `Nombre_Menages`.
- **Stocks d'infrastructure & flottes (`stepwise`, entiers ou km)** : `Reseau_Km_Reel`, `Routes_Revetues_Km`, `Nombre_Lignes`, `Nombre_Stations`, `Nombre_Vehicules_Flotte`, `Nombre_Taxis`, `Parc_Automobile_Total`.
- **Prix et tarifs (`stepwise`)** : `Tarif_Moyen_MAD`.
- **Indices économiques (`mean`, 100 % officiels)** : `IPC_Transport_Base2017`, `IPC_Carburants_Base2017`.
- **Taux et indicateurs opérationnels** : `Taux_Saturation_Pct`, `Temps_Trajet_Moyen_Min`, `Frequence_Passage_Heure`, `Recettes_Transport_MDH`, `Taux_Chomage_Pct`, `Taux_Activite_Pct`, `PIB_Regional_MDH`, `Taux_Urbanisation_Pct`.

---

## 4. Mécanismes de données manquantes et méthodes testées

Le package `src/reconstruction/` implémente deux grandes familles d'algorithmes (100 % NumPy/SciPy, reproductibles et sans fuite) :

- **Interpolation & espace d'états (`interpolation.py`)** : Linéaire, Géométrique / Log-linéaire, PCHIP (Fritsch–Carlson), Log-PCHIP, Paliers discrets (`stepwise`), Interpolation saisonnière (moyenne mobile centrée 2×12), et **Lisseur de Kalman Rauch–Tung–Striebel (RTS)** (niveau + pente amortie + variance a posteriori).
- **Désagrégation temporelle (`temporal_disaggregation.py`)** : Référence uniforme pondérée jours calendaires, Proportionnelle (pro-rata), **Denton–Cholette proportionnel (1971/1984)** (résolution KKT exacte, variante neutre et saisonnière), **Denton–Cholette additif**, et **Chow–Lin (1971) GLS AR(1)** par maximum de vraisemblance profilée.

---

## 5. Expériences de validation empirique (`reports/RECONSTRUCTION_VALIDATION.md`)

**112 expériences contrôlées** (`seed = 42`, incluant le banc non saisonnier `kalman_state_space_nonseasonal` pour `Securite_Routiere` 2008–2011) ont été exécutées exclusivement sur les **5 bancs d'observations officielles vérifiées** du CSV :

| Famille (Banc officiel) | Expérience | Méthode de référence | Méthode retenue | sMAPE réf. → retenue | Gain relatif |
| --- | --- | --- | --- | --- | --- |
| **Demande TC** (`Bus_Casa`, 72 mois officiels) | Lacunes (1m, 3m, 6m, 12m) | Linéaire (8,54 %) / PCHIP (9,16 %) | **Kalman RTS saisonnier** | 8,54 % → **5,39 %** | **+37,0 %** |
| **Trafic routier** (`Postes Permanents`, 42 mois réels) | Désagrégation TMJA (24 mois) | Pro-rata profil OOS (17,42 %) | **Denton–Cholette neutre** | 17,42 % → **11,13 %** | **+36,1 %** |
| **Trafic routier** (`Postes Permanents`, 2021–2022) | Lacunes (1m, 3m, 6m) | Complétion saisonnière (11,08 %) / Linéaire (7,17 %) | **PCHIP** | 7,17 % → **6,95 %** | **+3,0 %** (+37,3 % vs sais.) |
| **Sécurité routière** (`Grand Casa`, 36 mois officiels) | Désagrégation Accidents & Décès | Pro-rata profil 2007 (23,10 %) | **Denton–Cholette neutre + Hamilton** | 23,10 % → **16,76 %** | **+27,4 %** |
| **Sécurité routière** (`Grand Casa`, 2012–2013) | Lacunes (1m, 3m, 6m) | Linéaire (26,46 %) | **Kalman RTS + entier** | 26,46 % → **25,45 %** | **+3,8 %** |
| **Démographie** (`RGPH`, 10 holdouts intérieurs) | Leave-One-Interior-Census-Out | PCHIP (11,97 %) | **Interpolation linéaire** | 11,97 % → **9,08 %** | **+24,2 %** |
| **Indices économiques** (`IPC Transport Casa`, n=116) | Désagrégation (9 ans, aux=Carburants) | Pro-rata/Uniforme (1,71 %) | **Chow–Lin (auxiliaire)** | 1,71 % → **0,61 %** | **+64,3 %** *(non appliqué : IPC déjà 100 % officiel)* |

---

## 6. Sélection sélective et consolidation définitive v1.1.0 (`reconciliation.py`, `reports/archive/FINAL_DATASET_VALIDATION.md`)

Seules les 5 familles bénéficiant d'une **validation empirique directe sur leurs propres séries officielles** ou d'une **réconciliation comptable exacte** ont été consolidées dans `mobilite_casa_settat_final.csv` (**3 799 cellules primaires modifiées** + **4 071 KPI dépendants synchronisés** sur **15 929 cellules tracées**). Tous les transferts inter-segments non validés (`Tramway 2013–2024`, `Autoroute_A3_A31`, `ADM`, `ONCF National`, et `209` saturations) ont été **explicitement rejetés** :

- **Observations officielles verrouillées** : **462 / 462 (100 % bit-à-bit identiques à l'archive v1.0.0)** ; taux d'authenticité strictement inchangé (**6,87 %**).
- **Arrondi entier conservateur (Hamilton / plus forts restes)** : ramène les comptages décimaux interdits de **1 490 à 0** et les sommes annuelles non entières de **91 à 0**.
- **Réconciliation géographique (`Securite_Routiere` 2016, 2017, 2020)** : écart `Casablanca-Settat − Σ(provinces + zone rurale)` ramené de **0,40 à 0,00**.
- **Réconciliation multimodale TCSP 2025** : `TCSP_Casa_Combine(m) = Tramway(m) + Busway(m)` exact chaque mois (`85 800 000 + 24 200 000 = 110 000 000`), écart ramené de **520 à 0 voyageur**.
- **Sauts artificiels décembre → janvier** : `Bus_Casa` **41,66 % → 9,46 %** (ratio 4,96× → 1,09×) ; `Postes Permanents` **34,23 % → 16,49 %** (ratio 2,41× → 1,21×, CAGR `−3,65 %` préservé).
- **Indicateurs conservés intacts (rejet des transferts non validés)** : `Tramway_Casa 2013–2024`, `Autoroute_A3_A31`, `Autoroutes_National_ADM`, `Train_National_ONCF`, `Taux_Saturation_Pct` (`0` modification), `IPC_Transport` & `IPC_Carburants` (100 % officiels), `Immatriculations_Nouvelles`, `Parc_Automobile_Total`, `Taxi_Casa`, `TNR_Casa_Settat`, `Tarif_Moyen_MAD`, `Temps_Trajet_Moyen_Min`, `Frequence_Passage_Heure`, `Recettes_Transport_MDH`, `PIB_Regional_MDH` (anomalie `%` vs `MDH` documentée), `Taux_Chomage_Pct`, `Taux_Activite_Pct`, `Reseau_Km_Reel`, `Nombre_Lignes`, `Nombre_Stations`, `Nombre_Vehicules_Flotte`.

---

## 7. Quantification de l'incertitude de reconstruction (`uncertainty.py`)

Aucun pourcentage arbitraire (±10 %, ±20 %) n'est assigné. Les bornes à 80 % sont calibrées uniquement par :
1. **Moving-Block Bootstrap** ($b = 3$ mois, 400 tirages) sur les résidus empiriques de désagrégation de la Phase 4.
2. **Quantiles empiriques de validation** sur les lacunes courtes.
3. **Écart-type a posteriori Kalman RTS** pour les lacunes lissées par espace d'états (`Bus_Casa 2014–2018`, `Securite_Routiere Grand Casa 2008–2011`).

Résultat : **3 615 cellules reconstruites** disposent d'intervalles calibrés empiriquement dans `data/reconstruction/reconstruction_metadata.csv` ; les autres sont explicitement marquées *Indisponible (non calibrable)*.

---

## 8. Sensibilité statistique et prédictive (`STATISTICAL_SENSITIVITY_ANALYSIS.md`, `FORECASTING_RELIABILITY_COMPARISON.md`)

- **Découverte majeure de sensibilité statistique** : sur `Securite_Routiere` (2016, 2017, 2020), la corrélation mensuelle `Accidents vs Décès` passe de **`r = +0,8241`** (`ΔMoM r = +0,9581`) dans l'original à **`r = -0,2562`** dans le candidat — démontrant que la forte corrélation apparente provenait d'un **profil saisonnier synthétique identique** appliqué aux deux colonnes, alors que les bilans annuels officiels évoluent en sens opposé en 2020 (`29 329` accidents en hausse vs `726` décès en baisse).
- **Fiabilité prédictive (Phase 11)** : l'alignement du backtesting sur fins d'année civile (décembre), la calibration hybride pré-test (Validation + Backtesting) et la règle de parcimonie sur séries reconstruites réduisent le `Test MASE` du Tramway (original) de **2,798 → 1,488** (`IC 80/95` : `25/67 % → 100/100 %`), relèvent la couverture `IC 95 %` de l'Autoroute A3–A31 de **8,3 % → 91,7 %**, et conservent intact le benchmark officiel `IPC Transport — Casablanca` (`MASE = 0,901`). En validation chronologique imbriquée (−12 mois), le candidat réduit les erreurs sur Tramway (`0,810 → 0,394`), A3–A31 (`0,555 → 0,434`) et Bus (`1,356 → 0,117`). Enfin, 15 trajectoires réconciliées montrent une dispersion prédictive de **11,4 %** (Tramway) à **15,4 %** (A3–A31) due uniquement à l'incertitude de reconstruction.

---

## 9. Reproductibilité hors-ligne (Python natif, sans Docker)

```bash
# Audit forensique seul (Phase 1)
python scripts/run_reconstruction_pipeline.py --audit-only

# Validation empirique sur les 5 bancs officiels (Phase 4)
python scripts/run_reconstruction_pipeline.py --validate-methods

# Génération du dataset candidat + métadonnées + journal des changements (Phases 5–8)
python scripts/run_reconstruction_pipeline.py --generate-candidate

# Comparaison Original vs Candidat & sensibilité statistique (Phases 9–10)
python scripts/run_reconstruction_pipeline.py --compare

# Pipeline complet reproductible (seed=42)
python scripts/run_reconstruction_pipeline.py --full

# Benchmark comparatif de fiabilité prédictive (Phase 11)
python scripts/evaluate_forecasting_reliability.py

# Suite complète de tests automatisés (155 passed, 71 % de couverture — voir README.md et CI)
python -m pytest tests/ -v --cov=src --cov=ui --cov=pages
```
