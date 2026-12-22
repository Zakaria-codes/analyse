# Validation Scientifique — Mobility Insights Casablanca–Settat (`v1.2.0`)

Ce rapport synthétise l'ensemble des vérifications scientifiques indépendantes réalisées sur les données, la provenance cellulaire, les invariants KPI, l'analyse statistique, la prévision chronologique multi-périodes et la reconstruction historique isolée.

---

## 1. Intégrité du dataset source & provenance cellulaire (9 catégories)

- **Fichier brut immuable (`mobilite_casa_settat_final.csv`)** : strictement intact (`6 724` lignes × `48` colonnes).
  - **SHA-256 canonique LF** : `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`
  - **SHA-256 brut Windows (CRLF)** : `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706`
- **Répartition exacte et qualification cellulaire (`src/provenance.py`)** :
  - `Reelle_Officielle` : `420` lignes (`6,25 %`), dont **`49` zéros structurels pré-ouverture** (`11` mois Tramway `< 2012-12` + `38` mois Busway `< 2024-03`) désormais exclus des mesures de disponibilité réelle du service (`371` lignes actives directes).
  - `Calculee_Donnees_Reelles` : `42` lignes (`0,62 %`, Postes Permanents MEE/DGR).
  - **Total direct/calculé actif** : `413 / 6 675` observations actives (`6,19 %`) ; total brut incluant pré-ouverture : `462 / 6 724` (`6,87 %`).
  - `Mixte_Reelle_Estimee` : `3 252` lignes (`48,36 %`), `Interpolee` : `2 856` (`42,47 %`), `Estimee_Modele` : `154` (`2,29 %`) → **`93,13 %` non directes**.
  - **Règle cellulaire stricte (`KPI_Estimes`)** : toute cellule mentionnée dans `KPI_Estimes` n'hérite jamais du caractère officiel de sa ligne (ex. `Temps_Trajet_Moyen_Min = 26,67 min` sur `Tramway_Casa` déc. 2012 -> `0` ligne officielle en mode `official_only`).
- **Preuves documentaires externes (`SOURCE_EVIDENCE_REGISTER.csv`)** :
  - **RGPH 2024 (HCP)** : concordance exacte à l'habitant près sur les **9 préfectures et provinces** (`7 688 967` hab., `2 021 032` ménages = **18 cellules vérifiées**).
  - **Jalons d'ouverture vérifiés** : `T1` (`12 déc. 2012`), `T2` (`24 janv. 2019`), `BW1–BW2` (`1er mars 2024`), `T3–T4` (`23 sept. 2024`), `A31` (`27 nov. 2025`, 30 km, 2×3 voies).
  - **Ordres de grandeur annuels ONCF confirmés** : `52,9 M` (2023), `~55 M` (2024), `55,6 M` (2025).
  - **Blocages externes documentés (`NON VÉRIFIÉE` / `BLOQUÉ PAR SOURCE EXTERNE`)** : bilans mensuels primaires Casa Transports (`85,8 M + 24,2 M = 110 M` en 2025 vs chiffres EEP publics à arbitrer), extraction brute mensuelle IPC HCP `2017–2026`, fichiers bruts MEE/DGR postes permanents, bilans provinciaux bruts NARSA/MTL (et statut rural de `Casablanca - Médiouna - Nouaceur`), corridor TNR (`100 %` modélisé) et rapports historiques Bus/Taxis.

---

## 2. Vérification indépendante des 16 invariants KPI (`VALIDATION_KPI.csv`)

Tous les **16 invariants numériques obligatoires** recalculés indépendamment depuis `mobilite_casa_settat_final.csv` concordent avec le moteur de production (`16 / 16 CONFORME`, écart maximal `3,3 × 10⁻⁵` sur arrondi à 4 décimales) :
- Accidents régionaux janv. 2020 : **`2 486`** ; Immatriculations janv. 2020 : **`6 335`** ; Population régionale janv. 2020 : **`7 302 928`**.
- TMJA `A3–A31` 2025 : **`42 269,56 véh./jour`** ; TMJA `Postes Permanents` 2024 (bissextile) : **`13 462,34 véh./jour`**.
- Voyageurs Tramway 2025 : **`85 800 000`** ; Voyageurs régionaux ONCF 2023 (3 zones disjointes) : **`20 224 621`**.
- Décès moyens Nouaceur 2016 (vrais zéros inclus) : **`0,0833 /mois`** ; IPC Transport Casablanca 2025 : **`117,1667`**.
- Taux d'urbanisation recalculés sur couche dérivée : **`515`** (`0` ligne officielle modifiée).
- Saturation sur fenêtre commune `2024-03 → 2025-12` (`22` mois dynamiques) : **TNR `91,99 %`**, **Busway `74,35 %`**, **Autoroutes A3–A31 `56,02 %`**, **Tramway `53,84 %`**.
- Réseaux en service `Busway + 2021` : **`0` réseau en service** (`12` zéros structurels pré-ouverture).

---

## 3. Contrôle scientifique des exports CSV (`VALIDATION_EXPORTS.csv`)

Vérifié à la fois en Python (`src/derived_layer.py`) et par **téléchargement réel dans Chromium sur la Page 08** :
- **Export brut filtré** : `6 724 × 48` colonnes originales intactes, UTF-8 BOM `True`.
- **Export analytique filtré** : `6 724 × 55` colonnes (incluant `Taux_Urbanisation_Pct_Source`, `Taux_Urbanisation_Derived_Flag`, `Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct`, `Base_Variation_Recalculee`, `Provenance_Ligne`, `Methode_Effective_Cellule`), UTF-8 BOM `True`.
- **Contrôles de référence** :
  - `Trafic_Routier_Postes_Permanents`, `2020-01` : variation mensuelle recalculée = **`−20,07 %`** (base `Usagers_ou_Vehicules_Jour_Estime`) vs **`−65,96 %`** historique conservée.
  - `Province de Nouaceur`, `2004-09` : variation annuelle recalculée = **`+6,59 %`** (base `Population_Totale`) vs **`0,00 %`** historique conservée.
- **Divergences documentées (> 0,1 pt)** : `1 761 / 5 259` variations mensuelles comparables et `1 553 / 4 467` variations annuelles comparables — dues à la différence entre les bases historiques originales et le recalcul strict sur mois calendaires exacts sans franchir de lacunes.

---

## 4. Analyse statistique : corrélations appariées & sensibilité

### 4.1 Corrélation `Immatriculations ↔ Accidents` (`src/correlation_analysis.py`, `src/statistical_insights.py`)
- **Période réellement appariée** : **`2016, 2017 et 2020 (36 mois communs ; lacune 2018–2019)`** sur **`7` territoires** (`252` observations appariées, `238` observations différenciées) — l'ancienne plage trompeuse `2004–2023` (union des deux variables) est définitivement éliminée.
- **Triple lecture simultanée** :
  - Corrélation brute (Spearman) : **`+0,868`**
  - Corrélation en différences premières ($\Delta_1$) : **`+0,356`**
  - Corrélation après centrage intra-territoire : **`+0,027`**
- **Interprétation scientifique** : l'effondrement de `+0,868` à `+0,027` après centrage territorial prouve que la forte corrélation brute reflète principalement un **effet de taille entre provinces** (Casablanca concentre les deux volumes) et non une co-évolution mensuelle forte intra-territoire. Le processus de sélection (`max-de-4` paires candidates) est explicitement signalé.

### 4.2 Sensibilité aux données reconstruites (`src/statistical_reliability.py`)
- Critères de suffisance implémentés : `min_official_obs = 12` et recouvrement temporel minimal `min_overlap_ratio = 0,10`.
- Sur **Tramway de Casablanca** (`157` mois complets `2012-12 → 2025-12` vs **`1` seul mois direct** en `2012-12`, mois de lancement commercial), le moteur n'émet plus le verdict trompeur « sensibilité élevée de 394,1 % », mais affiche :
  > *« Comparaison non concluante — observations officielles insuffisantes ou périodes non comparables. »*
- Sur **Bus urbain (`Bus_Casa`)** (`72` mois directs `2006–2007, 2010–2013` vs `252` mois), les critères de suffisance sont satisfaits et la comparaison reste concluante.

---

## 5. Prévisions chronologiques & contre-épreuve multi-périodes (`BENCHMARK_PREVISIONS.csv`)

### 5.1 Reproduction exacte des 4 fenêtres disjointes IPC Casablanca (6 modèles UI, sans fuite)

| Cible | Fenêtre test (12 mois) | Modèle retenu (Val) | MAE | sMAPE (%) | Biais moyen | Ratio MAE vs Naïf | Ratio vs Naïf sais. | PICP 95 % |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **IPC Transport** | `2022-09 → 2023-08` | Holt-Winters | 4,720 | 3,84 | +4,245 | **1,402** | 0,487 | 100,0 % |
| **IPC Transport** | `2023-09 → 2024-08` | Moyenne mobile | 3,227 | 2,67 | −3,227 | **2,292** | 1,398 | 100,0 % |
| **IPC Transport** | `2024-09 → 2025-08` | Naïf | 3,233 | 2,71 | +3,233 | **1,000** | 0,781 | 100,0 % |
| **IPC Transport** | `2025-09 → 2026-08` | Moyenne mobile | 4,475 | 3,70 | −2,811 | **0,994** | 0,844 | 75,0 % |
| **Agrégé 4 fenêtres (IPC Transport)** | `2022-09 → 2026-08` | — | — | — | — | **`1,252`** (`1/4` gagnées) | — | — |
| **IPC Carburants** | `2022-09 → 2023-08` | Naïf | 12,658 | 8,82 | +10,475 | **1,000** | 0,397 | 100,0 % |
| **IPC Carburants** | `2023-09 → 2024-08` | Naïf | 4,417 | 3,13 | −3,183 | **1,000** | 0,695 | 100,0 % |
| **IPC Carburants** | `2024-09 → 2025-08` | Naïf | 11,133 | 8,71 | +11,133 | **1,000** | 0,618 | 100,0 % |
| **IPC Carburants** | `2025-09 → 2026-08` | Moyenne mobile | 14,221 | 10,81 | −9,849 | **0,997** | 0,825 | 91,7 % |
| **Agrégé 4 fenêtres (IPC Carburants)** | `2022-09 → 2026-08` | — | — | — | — | **`0,999`** (`1/4` gagnées) | — | — |

Deux origines antérieures supplémentaires sans fuite ont également été évaluées (`2021-03 → 2021-08` et `2021-09 → 2022-08`) : `IPC Transport` obtient `6,864` (choc court 6 mois) et `0,806` (`SARIMA`), confirmant la forte variabilité inter-régimes. En conséquence :
- **IPC Transport Casablanca (12 mois)** est dynamiquement rétrogradé en **`Scénario exploratoire`** sur la Page 07 (ratio agrégé `1,252 ≥ 1,05`).
- **IPC Carburants Casablanca (12 mois)** obtient **`Prévision évaluée avec réserves`** (gain marginal `0,3 %` face au Naïf, ratio `0,997`, stabilité agrégée `0,999`).
- **Toutes les séries reconstruites** (`Tramway`, `A3–A31`, `Postes Permanents`, `TNR`, `Saturation`) sont qualifiées **`Scénario rétrospectif conditionnel`**.
- **Horizons `24` / `60` mois** : jamais qualifiés (`Scénario exploratoire`, dépassement de l'horizon évalué).
- **Fréquence annuelle (`YS`)** : `0 / 7` qualifiée (`Données insuffisantes`, `n_test ≤ 3`).

---

## 6. Reconstruction historique isolée & erreurs démographiques par territoire

Ré-exécution complète en répertoire isolé (`run_reconstruction_pipeline(mode="full", seed=42)`, durée `3,95 s`) :
- **112 / 112 expériences** reproduites à l'identique ; **828 cellules** proposées ; **15 929 métadonnées** ; **462 / 462 observations officielles intactes** (`6,8709 %`) ; contrôles physiques `all_passed = True`.
- **Incertitude calibrée** : **`2 847 / 13 894` (`20,49 %`)** des cellules reconstruites du candidat disposent d'intervalles empiriquement calibrés ; les `11 047` autres sont marquées **`Indisponible (non calibrable)`**.

### Erreurs démographiques *leave-one-interior-census-out* (10 holdouts RGPH 1960–2024)

| Territoire | Lacunes testées | Linéaire (MAPE / sMAPE) | Log-linéaire (MAPE / sMAPE) | PCHIP (MAPE / sMAPE) | Log-PCHIP (MAPE / sMAPE) | Meilleure méthode (MAPE) |
| --- | --- | :---: | :---: | :---: | :---: | --- |
| **Grand Casablanca** | 1971, 1982, 1994, 2004 (20–23 ans) | 2,19 % / 2,19 % | 3,98 % / 4,10 % | 2,42 % / 2,40 % | **1,78 % / 1,79 %** | Log-PCHIP |
| **Préfecture de Mohammadia** | 2004, 2014 (20 ans) | 3,00 % / 2,95 % | **0,32 % / 0,32 %** | 0,66 % / 0,65 % | 0,34 % / 0,34 % | Log-linéaire |
| **Province de Médiouna** | 2004, 2014 (20 ans) | 19,97 % / 17,31 % | **17,36 % / 17,14 %** | 23,92 % / 23,86 % | 22,33 % / 22,04 % | Log-linéaire |
| **Province de Nouaceur** | 2004, 2014 (20 ans) | 23,22 % / **20,74 %** | **23,01 %** / 24,19 % | 29,67 % / 30,54 % | 31,00 % / 30,69 % | Log-linéaire (MAPE) / Linéaire (sMAPE) |
| **Moyenne globale (10 holdouts)** | — | **10,11 % / 9,08 %** | **9,73 % / 9,97 %** | **11,82 % / 11,97 %** | **11,45 % / 11,33 %** | **Log-linéaire (MAPE)** / **Linéaire (sMAPE)** |

Ces résultats expliquent précisément pourquoi aucune méthode unique ne domine uniformément tous les territoires (les courbes exponentielles périurbaines de Médiouna/Nouaceur favorisent Log-linéaire en MAPE, tandis que la symétrie d'erreur pénalisant moins les sur-estimations favorise Linéaire en sMAPE) et confirment le rejet de PCHIP sur les recensements démographiques.
