# Comparaison de Fiabilité Prédictive — Archive v1.0.0 vs Production Consolidée v1.1.0

> **Généré automatiquement** le 2026-12-15 12:08 UTC  
> **Transparence scientifique (Phase 7)** : la fenêtre de test 2025 ayant déjà été observée lors du développement de la v1.0.0, son indépendance absolue est atténuée ; une **validation chronologique imbriquée (−12 mois)** est présentée ci-dessous pour contrôler la robustesse.

---

## 1. Benchmark principal : v1.0.0 initial vs Production consolidée v1.1.0

| Série cible | Part off. (%) | v1.0.0 initial (MASE | IC80/95) | Archive v1.0 + Moteur v1.1 | Consolidé v1.1.0 (Production) | Backtest aligné déc. |
| --- | --- | --- | --- | --- | --- |
| IPC Transport — Casablanca (100 % Officiel) | 100.0 | Moyenne mobile (0.901 \| 67/75 %) | Moyenne mobile (0.901 \| 66.7/75.0 % \| Larg 7.5 %) | Moyenne mobile (0.901 \| 66.7/75.0 % \| Larg 7.5 %) | Non (mensuel réel) |
| Demande Tramway — Casablanca (Voyageurs/mois) | 0.6 | SARIMA (saisonnier) (2.798 \| 25/67 %) | Naïf (persistance) (1.488 \| 100.0/100.0 % \| Larg 88.7 %) | Naïf (persistance) (1.488 \| 100.0/100.0 % \| Larg 88.7 %) | Oui |
| Trafic Autoroutes A3–A31 (Véhicules/jour TMJA) | 0.0 | Holt-Winters (amorti) (1.050 \| 0/8 %) | Random Forest Regressor (CART) (1.008 \| 41.7/91.7 % \| Larg 24.7 %) | Random Forest Regressor (CART) (1.008 \| 41.7/91.7 % \| Larg 24.7 %) | Oui |
| Demande Bus — Grand Casablanca (Voyageurs/mois) | 25.0 | Non benchmarké v1.0 | Moyenne mobile (1.107 \| 100.0/100.0 % \| Larg 150.4 %) | Holt-Winters (amorti) (0.235 \| 91.7/100.0 % \| Larg 18.1 %) | Oui |
| Demande Busway — Casablanca (Série courte, n = 22) | 0.0 | Moyenne mobile (0.228 \| 100/100 %) | Moyenne mobile (0.228 \| 100.0/100.0 % \| Larg 22.1 %) | Moyenne mobile (0.228 \| 100.0/100.0 % \| Larg 22.1 %) | Non (mensuel réel) |


**Enseignement clé de la consolidation sélective :** en rejetant les transferts non validés sur Tramway 2013–2024 et A3–A31 tout en acceptant les améliorations directement validées sur `Bus_Casa` et `Securite_Routiere`, la production consolidée v1.1.0 cumule **tous les gains** sans aucune détérioration :
- **IPC Transport — Casablanca (100 % officiel)** : strictement identique (`Test MASE = 0,901`, `IC 80/95 = 66,7/75,0 %`, largeur `7,5 %`).
- **Demande Tramway** : `Test MASE` ramené de **2,798 → 1,488** (`IC 80/95 : 25/67 % → 100/100 %`).
- **Autoroutes A3–A31** : `Test MASE` **1,050 → 1,008**, `IC 95 %` relevé de **8,3 % → 91,7 %** (largeur `24,7 %`).
- **Demande Bus — Grand Casablanca** : `Test MASE` amélioré de **1,107 → 0,235** (`IC 80/95 : 91,7/100 %`, largeur réduite de `150,4 % → 18,1 %`).

---

## 2. Validation chronologique imbriquée (fenêtre reculée de 12 mois)

| Série cible | Fenêtre test imbriquée | Archive v1.0.0 (Modèle | MASE | IC80/95) | Consolidé v1.1.0 (Modèle | MASE | IC80/95) |
| --- | --- | --- | --- |
| IPC Transport — Casablanca (100 % Officiel) | Fin 2025-08 | Naïf (persistance) \| 0.635 \| 100.0/100.0 % | Naïf (persistance) \| 0.635 \| 100.0/100.0 % |
| Demande Tramway — Casablanca (Voyageurs/mois) | Fin 2024-12 | Naïf (persistance) \| 0.810 \| 100.0/100.0 % | Naïf (persistance) \| 0.810 \| 100.0/100.0 % |
| Trafic Autoroutes A3–A31 (Véhicules/jour TMJA) | Fin 2024-12 | Random Forest Regressor (CART) \| 0.555 \| 100.0/100.0 % | Random Forest Regressor (CART) \| 0.555 \| 100.0/100.0 % |
| Demande Bus — Grand Casablanca (Voyageurs/mois) | Fin 2021-12 | Lissage exponentiel (SES) \| 1.356 \| 100.0/100.0 % | Holt-Winters (amorti) \| 0.117 \| 100.0/100.0 % |


---

## 3. Évaluation sur observations 100 % officielles uniquement

| Série cible | Éligible Officiel seul | Détail |
| --- | --- | --- |
| IPC Transport — Casablanca (100 % Officiel) | Oui | n=116, SARIMAX (exogènes causaux), Test MASE=1.126, IC 80/95=50.0/66.7 % |
| Demande Tramway — Casablanca (Voyageurs/mois) | Non | Série trop courte (n = 1 < 12 observations requises pour la fréquence mensuelle). |
| Trafic Autoroutes A3–A31 (Véhicules/jour TMJA) | Non | Aucune observation disponible avec les filtres sélectionnés. |
| Demande Bus — Grand Casablanca (Voyageurs/mois) | Oui | n=48, Moyenne mobile, Test MASE=1.229, IC 80/95=66.7/83.3 % |
| Demande Busway — Casablanca (Série courte, n = 22) | Non | Aucune observation disponible avec les filtres sélectionnés. |


---

## 4. Dispersion prédictive due à l'incertitude de reconstruction (15 trajectoires réconciliées)

| Série (horizon 12 mois, SES) | Trajectoires | Médiane prévision (P50) | Plage [P10 ; P90] | Dispersion (P90−P10)/P50 (%) |
| --- | --- | --- | --- | --- |
| Tramway Casablanca (Voyageurs/mois) | 15 | 7 307 715.1 | [6 877 064.9 ; 7 727 335.3] | 11.64 % |
| Autoroute A3–A31 (TMJA véh./j) | 15 | 41 938.0 | [37 555.6 ; 44 073.3] | 15.54 % |

