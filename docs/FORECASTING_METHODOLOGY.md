# Méthodologie de prévision chronologique — Mobility Insights Casablanca–Settat (`v1.2.0`)

Ce document précise le protocole scientifique du moteur prédictif (`src/forecasting/`) et de son interface sur la Page `07 — Prévisions et scénarios` (`pages/forecasting.py`), en distinguant clairement le catalogue moteur complet de la sélection exposée dans l'interface utilisateur.

---

## 1. Distinction explicite : moteur backend vs interface utilisateur (Page 07)

| Dimension | Moteur backend (`src/forecasting/`) | Interface Page `07` (`pages/forecasting.py`) |
| --- | --- | --- |
| **Séries cibles** | `13` séries dans `FORECAST_TARGET_CATALOG` | **`7` séries actuelles et exploitables** : `IPC Transport Casablanca`, `IPC Carburants Casablanca`, `Tramway Voyageurs`, `Autoroutes A3–A31`, `Postes Permanents`, `Train TNR (modélisé)`, `Tramway Saturation` |
| **Modèles mensuels (`MS`)** | `10` modèles (baselines, SES, HW, ARIMA, SARIMA, Ridge exogène `sarimax`, RF CART, GBDT L2 NumPy) | **`6` modèles statistiques éprouvés** : `Naïf`, `Naïf saisonnier`, `Moyenne mobile`, `Lissage exponentiel (SES)`, `Holt-Winters amorti`, `SARIMA` |
| **Modèles annuels (`YS`)** | `10` modèles selon éligibilité $n$ | **`5` modèles statistiques** : `Naïf`, `Moyenne mobile`, `SES`, `Holt-Winters`, `ARIMA` |
| **Justification du filtrage UI** | Conservés et testés pour reproductibilité scientifique | Random Forest, GBDT NumPy et SARIMAX n'ont démontré aucun gain robuste face au Naïf dans le banc complet et sont retirés de l'UI pour éviter une complexité illusoire |

---

## 2. Prévention absolue du Data Leakage & découpage chronologique

1. **Séparation stricte en 3 blocs chronologiques** : **Train** (apprentissage initial), **Validation** (réglage imbriqué des hyperparamètres et sélection du modèle), **Test final intact** (jamais consulté pendant le tuning).
2. **Features causales uniquement** (`src/forecasting/features.py`) : chaque variable retardée (`lag_1..12`), moyenne mobile ou taux de croissance pour la date $t$ n'utilise strictement que les observations $\le t - 1$.
3. **Éligibilité et transformations sur préfixe d'entraînement** : toute standardisation ou projection exogène est ajustée uniquement sur le préfixe d'entraînement de chaque pli.
4. **Backtesting à origine glissante** (`rolling_origin_backtest`) : jusqu'à 4 origines expansives dans le périmètre pré-test (alignées sur fins d'année civile pour les séries désagrégées).
5. **Contre-épreuve multi-périodes disjointes (`run_multi_period_backtest_evaluation`)** : exécutée en direct sur 4 fenêtres annuelles disjointes pour les IPC (`2022-09→2023-08`, `2023-09→2024-08`, `2024-09→2025-08`, `2025-09→2026-08`) plus 2 origines antérieures exploitables (`2021-08`, `2022-08`), sans fuite future.

---

## 3. Métriques & résultats de référence vérifiés (`BENCHMARK_PREVISIONS.csv`)

Toutes les comparaisons sont effectuées sur des **dates de test strictement identiques** : `MAE`, `RMSE`, `MASE`, `sMAPE`, **`Biais moyen`**, **`Ratio MAE vs Naïf (Test)`**, **`Ratio MAE vs Naïf saisonnier (Test)`**, stabilité inter-plis (`Backtest std MASE`), largeur et couverture empirique **`PICP 80 %` / `PICP 95 %`** avec effectif `n_test`.

### Contre-épreuve multi-périodes 4 fenêtres (IPC Casablanca, 6 modèles UI)
- **IPC Transport — Casablanca** : ratios MAE vs Naïf = **`1,402`** (`2022–2023`), **`2,292`** (`2023–2024`), **`1,000`** (`2024–2025`), **`0,994`** (`2025–2026`) → **ratio agrégé = `1,252`** (`1/4` fenêtres battant le Naïf). Le modèle complexe ne bat donc pas de façon robuste la persistance sur plusieurs régimes.
- **IPC Carburants — Casablanca** : ratios MAE vs Naïf = **`1,000`**, **`1,000`**, **`1,000`**, **`0,997`** → **ratio agrégé = `0,999`** (`1/4` fenêtres battant le Naïf, gain quasi nul de `0,1 %`).

---

## 4. Qualification dynamique en 6 statuts (`evaluate_model_qualification`)

Aucun libellé `« Qualifié »` n'est codé en dur. Le statut est recalculé dynamiquement à chaque changement de **cible**, **modèle affiché**, **fréquence** ou **horizon** :

1. **`Prévision évaluée avec résultats robustes`** : série directe non reconstruite, horizon $\le 12$ mois évalué, `n_test >= 6`, bat Naïf (`ratio <= 0,98`) et Naïf saisonnier (`ratio <= 0,98`), couverture `PICP 95 % >= 80 %`, et stabilité multi-périodes confirmée (`ratio agrégé < 1,05`).
2. **`Prévision évaluée avec réserves`** : série directe, horizon évalué, bat les références mais gain marginal (`< 2 %`) ou couverture `PICP 95 %` entre `65 %` et `80 %`, sans instabilité multi-périodes majeure.
3. **`Scénario exploratoire`** : série directe ne remplissant pas les critères de qualification (ex. modèle Naïf affiché, instabilité multi-périodes `1,252 >= 1,05` sur IPC Transport, horizon `24` ou `60` mois dépassant l'horizon testé de `12` mois).
4. **`Scénario rétrospectif conditionnel`** : série contenant une part reconstruite/désagrégée (`> 20 %`, ex. Tramway, A3–A31, Postes permanents, TNR) dont les bilans annuels historiques interdisent toute assimilation à une validation temps réel *as-of*.
5. **`Données insuffisantes`** : `n_test < 3` (toutes les séries annuelles `YS` actuelles) ou historique trop court.
6. **`Prévision non admissible`** : série inéligible, constante ou sans observations valides.

Une qualification à 12 mois n'est **jamais transférée** à 24 mois, 60 mois ou 2030.

---

## 5. Projections annuelles 2030 & intervalles d'incertitude

- Les intervalles à `80 %` et `95 %` reposent sur une échelle résiduelle **strictement pré-test** (`sigma_pretest` gelé avant le test final) élargie en $h^{\gamma}$ et sont explicitement étiquetés **intervalles heuristiques**.
- Chaque projection affiche la **date de dernière observation**, l'écart de fraîcheur par rapport à la date de consultation, la **durée réellement extrapolée**, la part reconstruite, le modèle utilisé, les hypothèses et le statut dynamique de qualification.
