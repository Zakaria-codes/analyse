# Évaluation des Modèles de Prévision — Mobility Insights Casablanca–Settat

> Résultats réels obtenus par séparation chronologique stricte **Train / Validation / Test final intact** et **Rolling-Origin Backtesting** (4 fenêtres expansives). Les intervalles de prévision sont calibrés exclusivement sur résidus pré-test.

## IPC Transport — Casablanca (100 % Officiel)

- **Observations continues** : `n = 116` · **Part officielle directe** : `100.0 %` · **Part reconstruite** : `0.0 %`
- **Découpage chronologique** : Train `2017-01 → 2024-08` (`n=92`) | Validation `2024-09 → 2025-08` (`n=12`) | Test intact `2025-09 → 2026-08` (`n=12`)
- **Modèle sélectionné automatiquement** : **Moyenne mobile**
- **Justification** : « Moyenne mobile » retenu par principe de parcimonie : performance de validation (Val MASE = 0.628) équivalente à < 2 % près au meilleur modèle complexe (« SARIMAX (exogènes causaux) », Val MASE = 0.622), avec une meilleure stabilité.
- **Projection 2030** : Projection annuelle 2026–2030 calculable (historique jusqu'en 2026, n = 116), à interpréter comme trajectoire tendancielle conditionnelle et non comme certitude.


| Modèle | Val MASE | Backtest MASE | Test MAE | Test RMSE | Test sMAPE (%) | Test MASE | Couv. IC 80 % | Couv. IC 95 % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Naïf (persistance) | 0.635 | 0.553 | 4.5 | 5.41 | 3.72 | 0.906 | 83.3 | 100.0 |
| Naïf saisonnier | 0.814 | 1.833 | 5.3 | 6.376 | 4.4 | 1.067 | 100.0 | 100.0 |
| Moyenne mobile | 0.628 | 0.409 | 4.475 | 5.737 | 3.7 | 0.901 | 66.7 | 75.0 |
| Lissage exponentiel (SES) | 0.636 | 0.541 | 4.5 | 5.432 | 3.72 | 0.906 | 75.0 | 100.0 |
| Holt-Winters (amorti) | 1.069 | 1.079 | 4.842 | 5.278 | 4.01 | 0.975 | 100.0 | 100.0 |
| ARIMA | 0.749 | 1.077 | 6.914 | 9.39 | 5.83 | 1.392 | 66.7 | 100.0 |
| SARIMA (saisonnier) | 0.906 | 0.692 | 4.099 | 4.719 | 3.39 | 0.825 | 100.0 | 100.0 |
| SARIMAX (exogènes causaux) | 0.622 | 0.388 | 4.971 | 6.626 | 4.13 | 1.001 | 66.7 | 83.3 |
| Random Forest Regressor (CART) | 0.689 | 0.785 | 4.441 | 5.548 | 3.67 | 0.894 | 75.0 | 100.0 |
| GBDT régularisé L2 (NumPy/SciPy) | 0.211 | 1.142 | 4.777 | 6.688 | 3.96 | 0.962 | 91.7 | 100.0 |

## Demande Tramway Casablanca (Voyageurs/mois)

- **Observations continues** : `n = 157` · **Part officielle directe** : `0.6 %` · **Part reconstruite** : `99.4 %`
- **Découpage chronologique** : Train `2012-12 → 2023-12` (`n=133`) | Validation `2024-01 → 2024-12` (`n=12`) | Test intact `2025-01 → 2025-12` (`n=12`)
- **Modèle sélectionné automatiquement** : **SARIMA (saisonnier)**
- **Justification** : « SARIMA (saisonnier) » sélectionné automatiquement sur la validation chronologique et la stabilité en backtesting (Val MASE = 0.731) (MASE validation = 0.731 < 1,0 : surpasse la référence naïve). Le jeu de test final est resté strictement intact jusqu'à l'évaluation finale.
- **Projection 2030** : Projection annuelle 2026–2030 calculable (historique jusqu'en 2025, n = 157), à interpréter comme trajectoire tendancielle conditionnelle et non comme certitude.


| Modèle | Val MASE | Backtest MASE | Test MAE | Test RMSE | Test sMAPE (%) | Test MASE | Couv. IC 80 % | Couv. IC 95 % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Naïf (persistance) | 0.81 | 1.863 | 870999.5 | 923215.854 | 12.81 | 1.488 | 100.0 | 100.0 |
| Naïf saisonnier | 1.034 | 2.052 | 2188333.417 | 2256953.184 | 36.73 | 3.739 | 66.7 | 91.7 |
| Moyenne mobile | 0.988 | 1.932 | 1077993.928 | 1147016.761 | 16.13 | 1.842 | 91.7 | 100.0 |
| Lissage exponentiel (SES) | 0.832 | 1.843 | 920306.497 | 976907.281 | 13.59 | 1.573 | 100.0 | 100.0 |
| Holt-Winters (amorti) | 1.077 | 1.603 | 1138016.816 | 1192949.937 | 17.24 | 1.945 | 66.7 | 100.0 |
| ARIMA | 0.751 | 1.623 | 732551.284 | 777788.03 | 10.68 | 1.252 | 100.0 | 100.0 |
| SARIMA (saisonnier) | 0.731 | 1.497 | 1637411.48 | 1681826.635 | 26.09 | 2.798 | 25.0 | 66.7 |
| SARIMAX (exogènes causaux) | 1.255 | 1.508 | 2189161.342 | 2255827.517 | 36.26 | 3.741 | 16.7 | 83.3 |
| Random Forest Regressor (CART) | 1.573 | 2.029 | 1738476.944 | 1776207.083 | 27.51 | 2.971 | 58.3 | 91.7 |
| GBDT régularisé L2 (NumPy/SciPy) | 1.994 | 2.197 | 2336968.507 | 2363683.41 | 38.91 | 3.993 | 16.7 | 66.7 |

## Trafic Autoroutes A3–A31 (Véhicules/jour TMJA)

- **Observations continues** : `n = 108` · **Part officielle directe** : `0.0 %` · **Part reconstruite** : `100.0 %`
- **Découpage chronologique** : Train `2017-01 → 2023-12` (`n=84`) | Validation `2024-01 → 2024-12` (`n=12`) | Test intact `2025-01 → 2025-12` (`n=12`)
- **Modèle sélectionné automatiquement** : **Holt-Winters (amorti)**
- **Justification** : « Holt-Winters (amorti) » sélectionné automatiquement sur la validation chronologique et la stabilité en backtesting (Val MASE = 0.550) (MASE validation = 0.550 < 1,0 : surpasse la référence naïve). Le jeu de test final est resté strictement intact jusqu'à l'évaluation finale.
- **Projection 2030** : Projection annuelle 2026–2030 calculable (historique jusqu'en 2025, n = 108), à interpréter comme trajectoire tendancielle conditionnelle et non comme certitude.


| Modèle | Val MASE | Backtest MASE | Test MAE | Test RMSE | Test sMAPE (%) | Test MASE | Couv. IC 80 % | Couv. IC 95 % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Naïf (persistance) | 0.879 | 0.565 | 5847.267 | 6280.423 | 14.7 | 1.376 | 83.3 | 100.0 |
| Naïf saisonnier | 0.496 | 0.826 | 3981.975 | 3987.825 | 9.89 | 0.937 | 100.0 | 100.0 |
| Moyenne mobile | 0.494 | 0.713 | 3705.071 | 4297.077 | 9.02 | 0.872 | 100.0 | 100.0 |
| Lissage exponentiel (SES) | 0.872 | 0.561 | 5812.11 | 6247.704 | 14.61 | 1.368 | 75.0 | 100.0 |
| Holt-Winters (amorti) | 0.55 | 0.105 | 4462.387 | 4488.567 | 11.11 | 1.05 | 0.0 | 8.3 |
| ARIMA | 0.77 | 0.567 | 5203.768 | 5666.165 | 12.97 | 1.225 | 83.3 | 100.0 |
| SARIMA (saisonnier) | 0.492 | 1.285 | 3755.621 | 3837.434 | 9.27 | 0.884 | 100.0 | 100.0 |
| SARIMAX (exogènes causaux) | 0.749 | 0.554 | 7113.394 | 7362.162 | 18.35 | 1.674 | 75.0 | 100.0 |
| Random Forest Regressor (CART) | 0.555 | 0.376 | 4282.758 | 4612.286 | 10.55 | 1.008 | 41.7 | 75.0 |
| GBDT régularisé L2 (NumPy/SciPy) | 0.464 | 0.655 | 4845.884 | 5310.059 | 12.09 | 1.14 | 75.0 | 100.0 |

## Demande Busway Casablanca (Série courte, n = 22)

- **Observations continues** : `n = 22` · **Part officielle directe** : `0.0 %` · **Part reconstruite** : `100.0 %`
- **Découpage chronologique** : Train `2024-03 → 2025-04` (`n=14`) | Validation `2025-05 → 2025-08` (`n=4`) | Test intact `2025-09 → 2025-12` (`n=4`)
- **Modèle sélectionné automatiquement** : **Moyenne mobile**
- **Justification** : « Moyenne mobile » sélectionné automatiquement sur la validation chronologique et la stabilité en backtesting (Val MASE = 0.851) (MASE validation = 0.851 < 1,0 : surpasse la référence naïve). Le jeu de test final est resté strictement intact jusqu'à l'évaluation finale.
- **Projection 2030** : Historique trop court (n = 22) pour soutenir une projection pluriannuelle jusqu'en 2030.


| Modèle | Val MASE | Backtest MASE | Test MAE | Test RMSE | Test sMAPE (%) | Test MASE | Couv. IC 80 % | Couv. IC 95 % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Naïf (persistance) | 0.916 | 0.602 | 324022.5 | 333756.147 | 17.16 | 0.524 | 25.0 | 100.0 |
| Moyenne mobile | 0.851 | 0.471 | 141137.315 | 162574.657 | 7.1 | 0.228 | 100.0 | 100.0 |
| Lissage exponentiel (SES) | 0.868 | 0.541 | 269969.819 | 281578.211 | 14.08 | 0.436 | 25.0 | 100.0 |
