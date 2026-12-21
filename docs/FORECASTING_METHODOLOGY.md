# Méthodologie de prévision et d'intelligence prédictive — Mobility Insights Casablanca–Settat

Ce document décrit le protocole scientifique du module `09 — Prévisions et intelligence prédictive` (`src/forecasting/` et `pages/forecasting.py`).

---

## 1. Préparation des données et limitation majeure de fiabilité

1. **Source intacte** : toutes les séries sont extraites via `src/indicator_registry.py` (`extract_clean_indicator_frame`) depuis leurs **segments natifs**, en excluant `TCSP_Casa_Combine`, les benchmarks nationaux et les 49 zéros pré-ouverture.
2. **Limitation centrale (93,1 % de données non directes)** : environ 93,1 % des observations du dataset consolidé proviennent de désagrégations mensuelles sur bilans annuels officiels (`Mixte_Reelle_Estimee`), d'interpolations intercensitaires (`Interpolee`) ou de modèles calibrés (`Estimee_Modele`). Seules certaines séries (notamment `IPC Transport` et `IPC Carburants` HCP à 100 % officiels, et partiellement `Postes permanents` à 50 % et `Bus_Casa` à 25 %) contiennent des relevés mensuels directs.
3. **Gestion des lacunes et variables constantes** :
   - Les lacunes supérieures à 2 périodes consécutives (ex. 24 mois sur `Bus_Casa`) ne sont jamais imputées artificiellement : le moteur sélectionne le **bloc continu le plus récent** et documente la troncature.
   - Les variables constantes ou en paliers (`Tarif_Moyen_MAD`, `Temps_Trajet_Moyen_Min` sur Tramway/Busway/TNR) sont automatiquement déclarées inéligibles.
4. **Règle d'éligibilité des modèles par taille d'échantillon** :
   - $n < 12$ mois : prévision refusée.
   - $12 \le n < 24$ mois (ex. `Busway_Casa`, 22 mois) : uniquement `Naive`, `Moving Average`, `Exponential Smoothing (SES)`.
   - $24 \le n < 36$ mois : ajout de `Seasonal Naive`, `Holt-Winters amorti`, `ARIMA`.
   - $n \ge 36$ mois : ajout de `SARIMA` et `SARIMAX` (si variables exogènes alignées à ≥ 75 %).
   - $n \ge 48$ mois : ajout des régresseurs Machine Learning récursifs (`Random Forest`, `XGBoost / GBDT régularisé L2`).

---

## 2. Prévention absolue du Data Leakage

- **Variables explicatives causales (`src/forecasting/features.py`)** : les lags (`lag_1, 2, 3, 6, 12`), moyennes/écarts-types mobiles (`3, 6, 12`), indicateurs de croissance (`growth_1_lag1`, `growth_yoy_lag1`) et encodages cycliques mensuels pour prédire $t$ utilisent uniquement les observations $\le t - 1$.
- **Prévision récursive multi-pas** : pour les modèles ML (`Random Forest`, `XGBoost/GBDT`), la prévision $\hat{y}_{T+1}$ est réinjectée comme lag pour prédire $T+2$, et ainsi de suite.
- **Variables exogènes futures** : les prédicteurs macroéconomiques/démographiques (`IPC Carburants`, `IPC Transport`, `Chômage`, `Population`) ne sont jamais lus dans le futur ; ils sont projetés indépendamment par lissage exponentiel à tendance amortie ($\phi = 0,85$) calibré uniquement sur le passé d'entraînement.

---

## 3. Protocole de validation, backtesting et métriques

1. **Séparation chronologique stricte en 3 blocs** :
   - **Train** : apprentissage initial.
   - **Validation** : sélection des hyperparamètres et choix du modèle gagnant.
   - **Test final intact** : évaluation hors échantillon stricte, jamais consultée pendant le tuning.
2. **Rolling-Origin Backtesting (fenêtre expansive)** : jusqu'à 4 origines pré-test ; les dates doivent être régulières, uniques et sans lacune. Ce backtesting est un diagnostic de stabilité pré-test, mais il n'est pas indépendant du tuning actuel : les hyperparamètres sont réglés sur Validation avant que les folds Train + Validation soient calculés. Il ne doit donc pas être présenté comme une validation imbriquée indépendante.
3. **Métriques calculées (`src/forecasting/evaluation.py`)** :
   - `MAE`, `RMSE`, `MAPE` (désactivé si valeurs nulles), `sMAPE`, **`MASE`** (rapport MAE / échelle naïve saisonnière en échantillon lorsque la fréquence est mensuelle, avec un lag de 12 ; lag 1 sinon), `R²` (complémentaire) et **couverture empirique des intervalles de prévision** (`PICP 80 %`, `PICP 95 %`).
4. **Règle de parcimonie** : si un modèle complexe améliore le meilleur modèle de référence simple de moins de 2 % sur la Validation, le modèle simple est automatiquement privilégié.

---

## 4. Incertitude, sensibilité et projections 2030

- **Intervalles heuristiques affichés aux niveaux nominaux 80 % et 95 %** : échelle résiduelle pré-test combinant résidus de backtesting, Validation et ajustement, puis élargissement en $h^{\gamma}$ ($\gamma \in [0,42 ; 0,50]$). Les multiplicateurs normaux ne constituent pas une calibration conformelle et la couverture nominale n'est pas garantie. Les résidus de Validation peuvent avoir participé au tuning ; la calibration peut donc être optimiste. La contrainte de non-négativité est appliquée aux volumes/taux positifs.
- **Couverture empirique (PICP)** : proportion de valeurs Test comprises dans les intervalles, rapportée séparément des niveaux nominaux. Avec 12 observations Test, chaque observation représente 8,3 points de pourcentage ; avec 4 observations, 25 points. Ces taux sont descriptifs et ne prouvent pas une couverture à long terme de 80 % ou 95 %.
- **Sensibilité aux données reconstruites** : comparaison systématique entre les modes `1. Officielles uniquement`, `2. Officielles + Mixtes` et `3. Toutes observations`.
- **Projections annuelles 2030** : autorisées uniquement si la série se termine $\ge 2022$ et dispose d'un historique suffisant ($n \ge 36$ mois ou $\ge 6$ ans), avec agrégation stricte **Flux (`sum`) vs Stock (`last`) vs Taux/Indice (`mean`)**.
- **Portabilité Windows / Linux** : les algorithmes utilisent nativement `xgboost`/`prophet` lorsqu'ils sont installés et autorisés par la politique système, et disposent d'implémentations mathématiques exactes en NumPy/SciPy pur lorsque des extensions Cython sont bloquées.
