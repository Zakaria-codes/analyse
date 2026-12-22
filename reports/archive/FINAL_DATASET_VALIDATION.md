> **Archive historique (v1.1.0 / 2026-12-15)** — Instantané figé. Pour l'état actuel vérifié des tests et de la couverture, consulter le [README.md](../../README.md) et la CI GitHub Actions.

# Validation Finale du Jeu de Données Consolidé — Mobility Insights v1.1.0

> **Date de validation** : 2026-12-15  
> **Jeu de données de production unique faisant foi** : `mobilite_casa_settat_final.csv`  
> **Version précédente archivée (Git `c16d9ed` / `3d6c44d`) — SHA-256** : `319a51493e65956644e8a98e065da75d8efdc348588f48228b879bac3202ca46`  
> **Version consolidée définitive v1.1.0 — SHA-256** : `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706`

---

## 1. Contrôles d'intégrité, d'authenticité et de conformité physique

| Contrôle scientifique | Archive v1.0.0 (originale) | Production consolidée v1.1.0 | Statut |
| --- | --- | --- | --- |
| Dimensions (`lignes × colonnes`) | `6 724 × 48` | `6 724 × 48` | **PASS** |
| Clés uniques `(Date, Segment, Zone)` | `6 724` (`0` doublon) | `6 724` (`0` doublon) | **PASS** |
| Dates invalides / valeurs `Inf` | `0` / `0` | `0` / `0` | **PASS** |
| Observations officielles préservées (`Reelle_Officielle` + `Calculee_Donnees_Reelles`) | `462` (`420 + 42`) | `462` (`100 %` bit-à-bit identiques) | **PASS** |
| Taux d'authenticité officiel | **6,87 %** | **6,87 %** (strictement inchangé) | **PASS** |
| Valeurs décimales sur comptages entiers (`Securite_Routiere`) | `1 490` | **`0`** | **CORRIGÉ** |
| Sommes annuelles non entières (`Securite_Routiere`) | `91` | **`0`** | **CORRIGÉ** |
| Écart régional vs somme provinces (`Securite_Routiere`) | `0,40` | **`0,00`** | **CORRIGÉ** |
| Écart mensuel max `TCSP_Casa_Combine − (Tramway + Busway)` (2025) | `520` voyageurs | **`0`** voyageur | **CORRIGÉ** |
| Modifications non validées de `Taux_Saturation_Pct` | `209` (candidat v1) | **`0`** (rejetées) | **PASS** |
| Violations pré-ouverture d'infrastructure (Tramway < 2012-12, Busway < 2024-03) | `0` | `0` | **PASS** |
| Valeurs négatives interdites / hors bornes `[0, 100]` | `0` / `0` | `0` / `0` | **PASS** |
| Cellules manquantes (non applicables, non fabriquées) | `182 783` | `182 783` (aucune imputation non justifiée) | **PASS** |

---

## 2. Décisions de consolidation sélective (Phase 2)

### 2.1 Modifications ACCEPTÉES (3 799 cellules primaires + 4 071 KPI dépendants synchronisés)

| Segment / Famille | Indicateurs primaires modifiés | Cellules primaires | Méthode retenue | Justification scientifique vérifiée |
| --- | --- | --- | --- | --- |
| **Sécurité routière** (`2016, 2017, 2020` Mixte + `2008–2011` Interpolee) | `Nombre_Accidents` (431), `Nombre_Deces` (424), `Nombre_Blesses_Graves` (380), `Nombre_Blesses_Legers` (384) | **1 619** | Denton–Cholette neutre + Hamilton entier + réconciliation géographique ; Kalman RTS (2008–2011) | Validation directe sur 36 mois officiels (`−27,4 %` sMAPE désagrégation ; `−3,8 %` Kalman) ; supprime **1 490 décimales impossibles**, **91 sommes non entières** et l'artefact de corrélation partagée (`r = +0,824 → −0,256`). |
| **Démographie RGPH** (4 territoires multi-RGPH) | `Population_Totale` | **1 714** | Interpolation linéaire intercensitaire (ancrée sur 30 RGPH officiels) | Validation directe Leave-One-Interior-Census-Out sur 10 recensements RGPH (`sMAPE 9,08 %` vs `11,97 %` PCHIP, **−24,2 %**) + additivité géographique exacte. |
| **Bus Urbain (`Bus_Casa`)** (`2014–2018` Interpolee + blocs Mixte) | `Voyageurs_Mois` (204), `Usagers_ou_Vehicules_Jour_Estime` (204) | **408** | Kalman RTS saisonnier (`2014–2018`) + Denton–Cholette proportionnel + Hamilton (`Mixte`) | Validation directe sur les **72 mois officiels** de `Bus_Casa` (`−37,0 %` sMAPE vs linéaire, `−41,2 %` vs PCHIP) ; saut janvier ramené de **41,66 % à 9,46 %** (`4,96× → 1,09×`). |
| **Trafic routier (`Postes Permanents`)** (29 mois intérieurs hors COVID 2020) | `Usagers_ou_Vehicules_Jour_Estime` | **29** | Interpolation PCHIP intérieure (42 mois réels + 2020 COVID + bords verrouillés) | Validation directe sur les **42 mois réels** (`6,95 %` vs `11,08 %` complétion saisonnière, **−37,3 %**) ; saut janvier ramené de **34,23 % à 16,49 %** ; CAGR inchangé (`−3,65 %`). |
| **Hiérarchie TCSP 2025** (`TCSP_Casa_Combine`, `Tramway`, `Busway`) | `Voyageurs_Mois` (14), `Usagers_ou_Vehicules_Jour_Estime` (15) | **29** | Réconciliation comptable exacte Hamilton (`85,8 M + 24,2 M = 110,0 M`) | Identité comptable exacte (`écart mensuel max 520 → 0 voyageur`), variation `< 0,01 %`. |

### 2.2 Modifications REJETÉES (valeurs originales v1.0.0 conservées intégralement)

| Segment / Indicateur rejeté | Cellules rejetées | Raison scientifique du rejet |
| --- | --- | --- |
| **`Tramway_Casa` (2013–2024)** — Denton–Cholette transféré + `Taux_Saturation_Pct` | `354` | Absence de série mensuelle officielle pluriannuelle directe (`1` seul mois officiel `2012-12`) ; gain négligeable sur le saut janvier (`21,56 % → 21,01 %`) ; détérioration prédictive (`MASE 1,488 → 2,886`) ; `113` modifications non validées de saturation. |
| **`Autoroute_A3_A31` (2017–2025)** — Denton–Cholette transféré + `Taux_Saturation_Pct` | `192` | Aucun défaut de saut janvier dans l'original (`5,51 % < 6,64 %`, ratio `0,83`) ; absence de référence mensuelle officielle directe ; détérioration prédictive (`MASE 1,008 → 1,414`) ; `96` modifications non validées de saturation. |
| **`Autoroutes_National_ADM` (2022–2025)** | `48` | Benchmark national hors périmètre régional, sans banc mensuel officiel direct. |
| **`Train_National_ONCF` (2022–2025)** | `96` | Benchmark national sans banc mensuel officiel direct et transférabilité non prouvée. |
| **`PIB_Regional_MDH`** | `0` | Anomalie d'unité documentée (`31,3–32,3 %` du PIB national au lieu de MDH) — aucune fabrication sans comptes régionaux officiels complets en MDH. |
| **Indicateurs discrets / non validés** (`IPC`, `Tarif_Moyen_MAD`, `Temps_Trajet`, `Frequence`, `Recettes`, `Immatriculations_Nouvelles`, `Parc_Automobile_Total`, `Taxi_Casa`, `TNR`, `Reseau_Km_Reel`, `Nombre_Stations`, `Nombre_Lignes`, `Flotte`, `Chomage`, `Activite`) | `0` | Officiels (IPC 100 %), paliers discrets opérateurs ou sans validation directe suffisante. |

---

## 3. Recalcul cohérent des indicateurs dépendants (Phase 4)

Exclusivement sur les lignes reconstruites affectées (aucune ligne officielle modifiée, `0` division par zéro, `0` valeur infinie) :

- `Usagers_ou_Vehicules_Jour_Estime` : **248** cellules synchronisées par jours calendaires exacts (`28/29/30/31` j).
- `Indice_Frequentation_Base100` : **91** cellules rescalées proportionnellement (`Bus_Casa` : 60, `Postes Permanents` : 29, `Tramway 2025` : 2).
- `Variation_Mensuelle_Pct` : **2 019** cellules recalculées chronologiquement par `(Segment, Zone)` (`Contexte_Demographique` : 1 520, `Securite_Routiere` : 253, `Bus_Casa` : 203, `Postes Permanents` : 29, `TCSP_Casa_Combine` : 11, `Tramway` : 3).
- `Variation_Annuelle_Pct` : **1 961** cellules recalculées chronologiquement (`Contexte_Demographique` : 1 691, `Bus_Casa` : 191, `Securite_Routiere` : 48, `Postes Permanents` : 31).
- `Taux_Saturation_Pct` : **0** modification (100 % cohérent avec le rejet des modifications Tramway 2013–2024 et A3–A31).

---

## 4. Métadonnées et incertitude associées

- [data/reconstruction/reconstruction_metadata.csv](../../data/reconstruction/reconstruction_metadata.csv.gz) : **15 929** cellules tracées (`0` doublon de clé), dont **3 615** dotées d'intervalles d'incertitude à 80 % calibrés sur résidus empiriques de validation ou écart-type a posteriori Kalman RTS.
- [data/reconstruction/reconstruction_change_log.csv](../../data/reconstruction/reconstruction_change_log.csv.gz) : **3 799** modifications primaires tracées ligne par ligne.
- [data/reconstruction/reconstruction_validation_results.csv](../../data/reconstruction/reconstruction_validation_results.csv) : **106** expériences reproductibles (`seed = 42`).
