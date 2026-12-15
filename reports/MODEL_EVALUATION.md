# Évaluation des Modèles de Prévision — Mobility Insights Casablanca–Settat (v1.1.0)

> **Généré automatiquement** le 2026-12-15 12:08 UTC sur le jeu de données unique consolidé `mobilite_casa_settat_final.csv` (v1.1.0).  
> Séparation chronologique stricte **Train / Validation / Test final intact**, **Rolling-Origin Backtesting** aligné sur fin d'année civile (décembre) pour les séries reconstruites, calibration pré-test hybride (Validation multi-pas + Backtesting) et règle de parcimonie scientifique.

## IPC Transport — Casablanca (100 % Officiel)

- **Observations continues** : `n = 116` · **Part officielle directe** : `100.0 %` · **Part reconstruite** : `0.0 %`
- **Régime d'évaluation** : Évaluation temps réel réaliste (série 100 % officielle mensuelle)
- **Découpage chronologique** : Train `2017-01 → 2024-08` (`n=92`) | Validation `2024-09 → 2025-08` (`n=12`) | Test intact `2025-09 → 2026-08` (`n=12`)
- **Modèle sélectionné automatiquement** : **Moyenne mobile**
- **Justification** : « Moyenne mobile » retenu par principe de parcimonie (écart < 2 % en validation) : baseline robuste (Val MASE = 0.628) préférée au modèle complexe « SARIMAX (exogènes causaux) » (Val MASE = 0.622) afin d'éviter le sur-ajustement sur données reconstruites ou ruptures structurelles. Le jeu de test final est resté strictement intact.
- **Projection 2030** : Projection annuelle 2026–2030 calculable (historique jusqu'en 2026, n = 116), à interpréter comme trajectoire tendancielle conditionnelle et non comme certitude.

| Modèle | Val MASE | Backtest MASE | Test MAE | Test RMSE | Test sMAPE (%) | Test MASE | Couv. IC 80 % | Couv. IC 95 % | Larg. IC 80 % (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Naïf (persistance) | 0.635 | 0.553 | 4.5 | 5.41 | 3.72 | 0.906 | 91.7 | 100.0 | 11.5 |
| Naïf saisonnier | 0.814 | 1.833 | 5.3 | 6.376 | 4.4 | 1.067 | 100.0 | 100.0 | 35.9 |
| Moyenne mobile | 0.628 | 0.409 | 4.475 | 5.737 | 3.7 | 0.901 | 66.7 | 75.0 | 7.5 |
| Lissage exponentiel (SES) | 0.636 | 0.541 | 4.5 | 5.432 | 3.72 | 0.906 | 75.0 | 100.0 | 10.3 |
| Holt-Winters (amorti) | 1.069 | 1.079 | 4.842 | 5.278 | 4.01 | 0.975 | 100.0 | 100.0 | 21.0 |
| ARIMA | 0.749 | 1.077 | 6.914 | 9.39 | 5.83 | 1.392 | 91.7 | 100.0 | 22.1 |
| SARIMA (saisonnier) | 0.906 | 0.692 | 4.099 | 4.719 | 3.39 | 0.825 | 100.0 | 100.0 | 13.5 |
| SARIMAX (exogènes causaux) | 0.622 | 0.388 | 4.971 | 6.626 | 4.13 | 1.001 | 58.3 | 75.0 | 8.1 |
| Random Forest Regressor (CART) | 0.689 | 0.785 | 4.441 | 5.548 | 3.67 | 0.894 | 91.7 | 100.0 | 12.9 |
| GBDT régularisé L2 (NumPy/SciPy) | 0.211 | 1.142 | 4.777 | 6.688 | 3.96 | 0.962 | 100.0 | 100.0 | 19.5 |


## Demande Tramway — Casablanca (Voyageurs/mois)

- **Observations continues** : `n = 157` · **Part officielle directe** : `0.6 %` · **Part reconstruite** : `99.4 %`
- **Régime d'évaluation** : Évaluation rétrospective contrainte (données mensuelles désagrégées sur bilans annuels ; coupures backtesting alignées sur fins d'année civile pour éviter la fuite intra-annuelle)
- **Découpage chronologique** : Train `2012-12 → 2023-12` (`n=133`) | Validation `2024-01 → 2024-12` (`n=12`) | Test intact `2025-01 → 2025-12` (`n=12`)
- **Modèle sélectionné automatiquement** : **Naïf (persistance)**
- **Justification** : « Naïf (persistance) » retenu par principe de parcimonie (série à 99.4 % reconstruite et Backtest MASE du meilleur modèle complexe = 2.535 ≥ 1,0) : baseline robuste (Val MASE = 0.810) préférée au modèle complexe « ARIMA » (Val MASE = 0.751) afin d'éviter le sur-ajustement sur données reconstruites ou ruptures structurelles. Le jeu de test final est resté strictement intact.
- **Projection 2030** : Projection annuelle 2026–2030 calculable (historique jusqu'en 2025, n = 157), à interpréter comme trajectoire tendancielle conditionnelle et non comme certitude.

| Modèle | Val MASE | Backtest MASE | Test MAE | Test RMSE | Test sMAPE (%) | Test MASE | Couv. IC 80 % | Couv. IC 95 % | Larg. IC 80 % (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Naïf (persistance) | 0.81 | 2.567 | 870999.333 | 923215.623 | 12.81 | 1.488 | 100.0 | 100.0 | 88.7 |
| Naïf saisonnier | 1.034 | 2.743 | 2188333.25 | 2256953.036 | 36.73 | 3.739 | 58.3 | 91.7 | 111.6 |
| Moyenne mobile | 0.988 | 2.698 | 1077993.761 | 1147016.543 | 16.13 | 1.842 | 100.0 | 100.0 | 79.3 |
| Lissage exponentiel (SES) | 0.832 | 2.604 | 920306.331 | 976907.053 | 13.59 | 1.573 | 100.0 | 100.0 | 79.2 |
| Holt-Winters (amorti) | 1.077 | 3.023 | 1138016.65 | 1192949.741 | 17.24 | 1.945 | 100.0 | 100.0 | 110.1 |
| ARIMA | 0.751 | 2.535 | 732551.118 | 777787.802 | 10.68 | 1.252 | 100.0 | 100.0 | 77.3 |
| SARIMA (saisonnier) | 0.731 | 3.138 | 1637411.313 | 1681826.468 | 26.09 | 2.798 | 100.0 | 100.0 | 136.8 |
| SARIMAX (exogènes causaux) | 1.255 | 2.387 | 2189161.175 | 2255827.328 | 36.26 | 3.741 | 50.0 | 100.0 | 97.5 |
| Random Forest Regressor (CART) | 1.573 | 2.904 | 1738476.777 | 1776206.877 | 27.51 | 2.971 | 83.3 | 100.0 | 96.2 |
| GBDT régularisé L2 (NumPy/SciPy) | 1.994 | 2.915 | 2336968.34 | 2363683.21 | 38.91 | 3.993 | 75.0 | 91.7 | 119.0 |


## Trafic Autoroutes A3–A31 (Véhicules/jour TMJA)

- **Observations continues** : `n = 108` · **Part officielle directe** : `0.0 %` · **Part reconstruite** : `100.0 %`
- **Régime d'évaluation** : Évaluation rétrospective contrainte (données mensuelles désagrégées sur bilans annuels ; coupures backtesting alignées sur fins d'année civile pour éviter la fuite intra-annuelle)
- **Découpage chronologique** : Train `2017-01 → 2023-12` (`n=84`) | Validation `2024-01 → 2024-12` (`n=12`) | Test intact `2025-01 → 2025-12` (`n=12`)
- **Modèle sélectionné automatiquement** : **Random Forest Regressor (CART)**
- **Justification** : « Random Forest Regressor (CART) » sélectionné automatiquement sur la validation chronologique et la stabilité en backtesting (Val MASE = 0.555) (MASE validation = 0.555 < 1,0 : surpasse la référence naïve). Le jeu de test final est resté strictement intact jusqu'à l'évaluation finale.
- **Projection 2030** : Projection annuelle 2026–2030 calculable (historique jusqu'en 2025, n = 108), à interpréter comme trajectoire tendancielle conditionnelle et non comme certitude.

| Modèle | Val MASE | Backtest MASE | Test MAE | Test RMSE | Test sMAPE (%) | Test MASE | Couv. IC 80 % | Couv. IC 95 % | Larg. IC 80 % (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Naïf (persistance) | 0.879 | 0.56 | 5847.267 | 6280.423 | 14.7 | 1.376 | 91.7 | 100.0 | 51.8 |
| Naïf saisonnier | 0.496 | 0.801 | 3981.975 | 3987.825 | 9.89 | 0.937 | 100.0 | 100.0 | 70.9 |
| Moyenne mobile | 0.494 | 0.54 | 3705.071 | 4297.077 | 9.02 | 0.872 | 100.0 | 100.0 | 36.2 |
| Lissage exponentiel (SES) | 0.872 | 0.555 | 5812.11 | 6247.704 | 14.61 | 1.368 | 83.3 | 100.0 | 46.9 |
| Holt-Winters (amorti) | 0.55 | 0.331 | 4462.387 | 4488.567 | 11.11 | 1.05 | 66.7 | 91.7 | 25.4 |
| ARIMA | 0.77 | 0.526 | 5203.768 | 5666.165 | 12.97 | 1.225 | 83.3 | 100.0 | 43.9 |
| SARIMA (saisonnier) | 0.492 | 1.132 | 3755.621 | 3837.434 | 9.27 | 0.884 | 100.0 | 100.0 | 81.1 |
| SARIMAX (exogènes causaux) | 0.749 | 0.493 | 7113.394 | 7362.162 | 18.35 | 1.674 | 50.0 | 100.0 | 40.4 |
| Random Forest Regressor (CART) | 0.555 | 0.326 | 4282.758 | 4612.286 | 10.55 | 1.008 | 41.7 | 91.7 | 24.7 |
| GBDT régularisé L2 (NumPy/SciPy) | 0.464 | 0.431 | 4845.884 | 5310.059 | 12.09 | 1.14 | 75.0 | 100.0 | 30.5 |


## Demande Bus — Grand Casablanca (Voyageurs/mois)

- **Observations continues** : `n = 216` · **Part officielle directe** : `25.0 %` · **Part reconstruite** : `75.0 %`
- **Régime d'évaluation** : Évaluation rétrospective contrainte (données mensuelles désagrégées sur bilans annuels ; coupures backtesting alignées sur fins d'année civile pour éviter la fuite intra-annuelle)
- **Découpage chronologique** : Train `2005-01 → 2020-12` (`n=192`) | Validation `2021-01 → 2021-12` (`n=12`) | Test intact `2022-01 → 2022-12` (`n=12`)
- **Modèle sélectionné automatiquement** : **Holt-Winters (amorti)**
- **Justification** : « Holt-Winters (amorti) » sélectionné automatiquement sur la validation chronologique et la stabilité en backtesting (Val MASE = 0.117) (MASE validation = 0.117 < 1,0 : surpasse la référence naïve). Le jeu de test final est resté strictement intact jusqu'à l'évaluation finale.
- **Projection 2030** : Projection annuelle 2026–2030 calculable (historique jusqu'en 2022, n = 216), à interpréter comme trajectoire tendancielle conditionnelle et non comme certitude.

| Modèle | Val MASE | Backtest MASE | Test MAE | Test RMSE | Test sMAPE (%) | Test MASE | Couv. IC 80 % | Couv. IC 95 % | Larg. IC 80 % (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Naïf (persistance) | 0.733 | 0.602 | 553926.75 | 607613.311 | 7.32 | 0.355 | 100.0 | 100.0 | 64.8 |
| Naïf saisonnier | 1.793 | 1.586 | 1833333.417 | 1878393.741 | 27.74 | 1.174 | 100.0 | 100.0 | 209.4 |
| Moyenne mobile | 0.942 | 0.536 | 758422.905 | 874782.587 | 10.17 | 0.486 | 100.0 | 100.0 | 57.2 |
| Lissage exponentiel (SES) | 0.963 | 0.564 | 762813.667 | 891754.584 | 10.23 | 0.489 | 100.0 | 100.0 | 62.4 |
| Holt-Winters (amorti) | 0.117 | 0.205 | 367233.72 | 486542.699 | 4.63 | 0.235 | 91.7 | 100.0 | 18.1 |
| ARIMA | 0.462 | 1.354 | 467768.483 | 534038.82 | 6.17 | 0.3 | 100.0 | 100.0 | 129.1 |
| SARIMA (saisonnier) | 0.265 | 0.677 | 345454.933 | 381557.669 | 4.57 | 0.221 | 100.0 | 100.0 | 62.9 |
| Random Forest Regressor (CART) | 1.351 | 0.838 | 1061846.224 | 1172757.825 | 14.63 | 0.68 | 100.0 | 100.0 | 90.1 |
| GBDT régularisé L2 (NumPy/SciPy) | 0.861 | 1.455 | 628509.38 | 715395.48 | 8.34 | 0.403 | 100.0 | 100.0 | 149.8 |


## Demande Busway — Casablanca (Série courte, n = 22)

- **Observations continues** : `n = 22` · **Part officielle directe** : `0.0 %` · **Part reconstruite** : `100.0 %`
- **Régime d'évaluation** : Évaluation rétrospective contrainte (données mensuelles désagrégées sur bilans annuels ; coupures backtesting alignées sur fins d'année civile pour éviter la fuite intra-annuelle)
- **Découpage chronologique** : Train `2024-03 → 2025-04` (`n=14`) | Validation `2025-05 → 2025-08` (`n=4`) | Test intact `2025-09 → 2025-12` (`n=4`)
- **Modèle sélectionné automatiquement** : **Moyenne mobile**
- **Justification** : « Moyenne mobile » sélectionné automatiquement sur la validation chronologique et la stabilité en backtesting (Val MASE = 0.851) (MASE validation = 0.851 < 1,0 : surpasse la référence naïve). Le jeu de test final est resté strictement intact jusqu'à l'évaluation finale.
- **Projection 2030** : Historique trop court (n = 22) pour soutenir une projection pluriannuelle jusqu'en 2030.

| Modèle | Val MASE | Backtest MASE | Test MAE | Test RMSE | Test sMAPE (%) | Test MASE | Couv. IC 80 % | Couv. IC 95 % | Larg. IC 80 % (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Naïf (persistance) | 0.916 | 0.602 | 324022.5 | 333756.147 | 17.16 | 0.524 | 25.0 | 50.0 | 27.5 |
| Moyenne mobile | 0.851 | 0.471 | 141137.315 | 162574.657 | 7.1 | 0.228 | 100.0 | 100.0 | 22.1 |
| Lissage exponentiel (SES) | 0.868 | 0.541 | 269969.819 | 281578.211 | 14.08 | 0.436 | 25.0 | 100.0 | 24.1 |

