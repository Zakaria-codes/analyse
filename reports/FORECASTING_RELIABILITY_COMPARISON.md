# Comparaison de Fiabilité Prédictive — Avant vs Après & Original vs Candidat

> **Généré automatiquement** le 2026-12-15 11:45 UTC  
> **Transparence scientifique (Phase 11.2)** : la fenêtre de test 2025 ayant déjà été observée lors du développement de la v1.0.0, son indépendance stricte vis-à-vis de la conception méthodologique est atténuée. Pour compenser cette limite, une **validation chronologique imbriquée** (fenêtre reculée de 12 mois) est systématiquement présentée ci-dessous.

---

## 1. Améliorations introduites dans le moteur de prévision (Phase 11)

1. **Prévention des fuites induites par la reconstruction (Phase 11.1)** : sur toute série mensuelle majoritairement reconstruite (≥ 50 %) à partir de bilans annuels officiels (`Mixte_Reelle_Estimee`), les coupures du backtesting rolling-origin sont automatiquement alignées sur des **fins d'année civile (décembre)** afin d'éviter de scinder un même total annuel entre Train et Backtest. Les évaluations sont étiquetées *rétrospectives contraintes* (et non *temps réel*).
2. **Sélection parcimonieuse sensible à la reconstruction (Phase 11.2)** : la sélection reste 100 % pré-test (Validation + Backtesting glissant, jamais le Test final). Sur les séries majoritairement reconstruites ou lorsque `Backtest MASE ≥ 1,0`, une règle de parcimonie renforcée (marge 15 % + pénalité de sous-couverture sur la fenêtre Validation) évite de sélectionner des modèles complexes (`SARIMA`, `Holt-Winters`) qui sur-ajustent une saisonnalité synthétique répétée.
3. **Calibration hybride pré-test des intervalles de prévision (Phase 11.3)** : combine les résidus multi-pas de la fenêtre Validation (normalisés par $h^\gamma$) et les résidus rolling-origin du backtesting, empêchant l'effondrement des intervalles (ex. Holt-Winters 0 % → couvertures réalistes à largeur maîtrisée).

---

## 2. Benchmark principal : v1.0.0 vs Moteur amélioré (Original vs Candidat)

| Série cible | Part off. (%) | v1.0.0 Modèle (MASE | IC80/95) | Original Amélioré (MASE | IC80/95 | Larg80) | Candidat Amélioré (MASE | IC80/95 | Larg80) | Backtest aligné déc. |
| --- | --- | --- | --- | --- | --- |
| IPC Transport — Casablanca (100 % Officiel) | 100.0 | Moyenne mobile (0.901 \| 67/75 %) | Moyenne mobile (0.901 \| 66.7/75.0 % \| 7.5 %) | Moyenne mobile (0.901 \| 66.7/75.0 % \| 7.5 %) | Non (mensuel réel) |
| Demande Tramway — Casablanca | 0.6 | SARIMA (saisonnier) (2.798 \| 25/67 %) | Naïf (persistance) (1.488 \| 100.0/100.0 % \| 88.7 %) | Naïf (persistance) (2.886 \| 83.3/100.0 % \| 99.2 %) | Oui |
| Trafic Autoroutes A3–A31 | 0.0 | Holt-Winters (amorti) (1.050 \| 0/8 %) | Random Forest Regressor (CART) (1.008 \| 41.7/91.7 % \| 24.7 %) | Random Forest Regressor (CART) (1.414 \| 25.0/66.7 % \| 22.9 %) | Oui |
| Demande Bus — Grand Casablanca | 25.0 | Non benchmarké v1 | Moyenne mobile (1.107 \| 100.0/100.0 % \| 150.4 %) | Holt-Winters (amorti) (0.235 \| 91.7/100.0 % \| 18.1 %) | Oui |
| Demande Busway — Casablanca (série courte) | 0.0 | Moyenne mobile (0.228 \| 100/100 %) | Moyenne mobile (0.228 \| 100.0/100.0 % \| 22.1 %) | Moyenne mobile (0.228 \| 100.0/100.0 % \| 22.1 %) | Non (mensuel réel) |


---

## 3. Validation chronologique imbriquée (fenêtre reculée de 12 mois)

| Série cible | Fenêtre test imbriquée | Original (Modèle | MASE | IC80/95) | Candidat (Modèle | MASE | IC80/95) |
| --- | --- | --- | --- |
| IPC Transport — Casablanca (100 % Officiel) | Fin 2025-08 | Naïf (persistance) \| 0.635 \| 100.0/100.0 % | Naïf (persistance) \| 0.635 \| 100.0/100.0 % |
| Demande Tramway — Casablanca | Fin 2024-12 | Naïf (persistance) \| 0.810 \| 100.0/100.0 % | Naïf (persistance) \| 0.394 \| 100.0/100.0 % |
| Trafic Autoroutes A3–A31 | Fin 2024-12 | Random Forest Regressor (CART) \| 0.555 \| 100.0/100.0 % | Random Forest Regressor (CART) \| 0.434 \| 100.0/100.0 % |
| Demande Bus — Grand Casablanca | Fin 2021-12 | Lissage exponentiel (SES) \| 1.356 \| 100.0/100.0 % | Holt-Winters (amorti) \| 0.117 \| 100.0/100.0 % |


---

## 4. Évaluation sur observations 100 % officielles uniquement

| Série cible | Éligible Officiel seul | Détail |
| --- | --- | --- |
| IPC Transport — Casablanca (100 % Officiel) | Oui | n=116, SARIMAX (exogènes causaux), Test MASE=1.126, IC 80/95=50.0/66.7 % |
| Demande Tramway — Casablanca | Non | Série trop courte (n = 1 < 12 observations requises pour la fréquence mensuelle). |
| Trafic Autoroutes A3–A31 | Non | Aucune observation disponible avec les filtres sélectionnés. |
| Demande Bus — Grand Casablanca | Oui | n=48, Moyenne mobile, Test MASE=1.229, IC 80/95=66.7/83.3 % |
| Demande Busway — Casablanca (série courte) | Non | Aucune observation disponible avec les filtres sélectionnés. |


> **Avertissement fondamental (Phase 11.4)** : seule la série **IPC Transport — Casablanca** (100 % officielle HCP, `n = 116`) permet une mesure d'exactitude prédictive contre des observations mensuelles réelles indépendantes. Pour le Tramway, l'Autoroute A3–A31 et le Busway, les métriques de test mesurent la capacité à prédire des cibles **mensuelles reconstruites** et ne prouvent pas une exactitude équivalente sur des comptages réels mensuels non publiés.

---

## 5. Sensibilité des prévisions aux trajectoires multiples reconstruites (15 trajectoires)

| Série (horizon 12 mois, SES) | Trajectoires | Médiane prévision (P50) | Plage [P10 ; P90] | Dispersion (P90−P10)/P50 (%) |
| --- | --- | --- | --- | --- |
| Tramway Casablanca (Voyageurs/mois) | 15 | 7 300 797.1 | [6 859 695.3 ; 7 690 855.2] | 11.38 % |
| Autoroute A3–A31 (TMJA véh./j) | 15 | 42 731.1 | [38 383.2 ; 44 976.1] | 15.43 % |

