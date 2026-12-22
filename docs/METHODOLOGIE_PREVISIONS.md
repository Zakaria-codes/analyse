# Méthodologie de Prévision & Validation Temporelle — Mobility Insights Casablanca–Settat

> **Module couvert :** `src/forecasting/` (`data_preparation.py`, `features.py`, `models.py`, `evaluation.py`, `uncertainty.py`, `backtesting.py`, `visualization.py`) et Page 07 ([pages/forecasting.py](../pages/forecasting.py)).  
> **Principes directeurs :** zéro fuite temporelle, évaluation indépendante par horizon et par modèle, séparation stricte entre modèle fixe et procédure de sélection automatique, calibration conforme pré-test des intervalles et honnêteté scientifique face au modèle Naïf.

---

## 1. Préparation causale des séries et gestion des ruptures

1. **Extraction native et anti-double comptage (`data_preparation.py`) :**
   - Chaque série est extraite exclusivement sur son segment natif via `src/indicator_registry.py`, en excluant les benchmarks nationaux (`Train_National_ONCF`, `Autoroutes_National_ADM`), le segment composite (`TCSP_Casa_Combine`) et les zéros structurels pré-ouverture (49 lignes opérationnelles à `0,0`).
   - En fréquence annuelle (`YS`), les années civiles incomplètes (`< 12` mois) sont exclues afin d'empêcher tout biais de troncature.
   - En présence d'une lacune interne supérieure à 2 périodes consécutives, seul le **plus long bloc contigu récent** est conservé (aucune imputation silencieuse de longues lacunes ; seuls les micro-trous `≤ 2` périodes utilisent un report causal `ffill`).
2. **Contrôle d'éligibilité sans fuite de test :**
   - L'unicité des valeurs et le coefficient de variation (`CV >= 0,2 %`, `> 3` valeurs distinctes) sont contrôlés **exclusivement sur le préfixe d'entraînement** (`<= train_end`), afin que la fenêtre de test ne modifie jamais l'inclusion d'une série ni les modèles candidats.
   - Les variables exogènes éventuelles (`prepare_exogenous_predictors`) sont filtrées jusqu'à la coupure causale (`ffill` uniquement, zéro `bfill` depuis le futur) et projetées dans le futur par lissage exponentiel amorti (`φ = 0,85`) calibré sur le seul passé.
3. **Traçabilité de fraîcheur (`as_of_date`) et ruptures structurelles :**
   - Tout retard supérieur à **18 mois** par rapport à la date de référence marque `is_stale_origin = True` (ex. séries historiques arrêtées avant 2025).
   - Les ruptures structurelles (COVID-19 2020–2021, extensions T3–T4 / BW1–BW2 / A31, changements tarifaires) sont détectées automatiquement (`z_threshold = 2,8`) et signalées en réserve explicite dans la qualification.

---

## 2. Protocole de validation indépendant par horizon (Rolling Origin)

Chaque horizon `H` est évalué **indépendamment** sur ses propres fenêtres d'évaluation — aucun résultat à 12 mois n'est jamais réutilisé pour qualifier 3, 6, 24 ou 60 mois :

- **Horizons mensuels (`MS`) :** `3`, `6`, `12`, `24` et `60` mois.
- **Horizons annuels (`YS`) :** `1`, `2`, `3` et `5` ans.

### 2.1. Construction des origines glissantes (`_select_rolling_origins_for_horizon`)

Pour un horizon `H` et une série de longueur `n` :
1. **Entraînement minimal (`min_train`) :**
   - `MS` : `24` mois pour `H ≤ 12` (`max(12, n // 2)` si série courte `< 36` mois et `H ≤ 6`), `36` mois pour `H ∈ {24, 60}`.
   - `YS` : `4` ans minimum.
2. **Cas historique insuffisant :** si `n < min_train + H`, le moteur retourne explicitement `status = "INSUFFICIENT_HISTORY"`, `n_windows = 0`, `horizon_evaluated = 0`, et empêche toute qualification favorable.
3. **Fenêtres disjointes prioritaires (chevauchement = `0,0 %`) :**
   - Ancrage rétrograde depuis la dernière origine complète `n - H` par pas exact de `H` (`max_origins = 8` pour `H ≤ 6`, `6` pour `H = 12`, `4` pour `H = 24`, `3` pour `H = 60` en `MS` ; `5` ou `4` en `YS`).
   - Sur `H = 3` (8 fenêtres disjointes), les origines couvrent automatiquement **les 4 saisons** ; sur `H = 6` (jusqu'à 8 fenêtres), **les 2 saisons semestrielles**.
   - Sur les séries mensuelles majoritairement reconstruites (`≥ 50 %`) et `H` multiple de 12 (`12`, `24`, `60`), les origines sont alignées sur **fin décembre** (`year_end_aligned = True`) lorsqu'au moins 2 origines de décembre sont disponibles, limitant la fuite intra-annuelle liée à la désagrégation de bilans annuels.
   - Si un chevauchement est explicitement autorisé (`allow_overlap = True`) lorsque les fenêtres disjointes sont insuffisantes, le taux exact de chevauchement `overlap_pct` est calculé et affiché en réserve.
4. **Conservation du protocole historique IPC (4 fenêtres de référence) :**
   - Les 4 coupures disjointes historiques IPC (`2023-08`, `2024-08`, `2025-08`, `2026-08`) restent exécutables via `run_multi_period_backtest_evaluation(..., horizon=H)` pour assurer la reproductibilité intégrale des références d'audit.

### 2.2. Séparation stricte à chaque origine `orig` (zéro fuite temporelle)

Pour chaque origine `orig` (dernière observation disponible `dates[orig - 1]`) :
1. Les données sont tronquées strictement à `[:orig]` (et exogènes à `date <= dates[orig - 1]`). Aucune valeur de `y[orig:]` n'est lue avant le calcul final des erreurs.
2. Les hyperparamètres de chaque modèle sont réglés sur une **validation interne antérieure** `InnerTrain -> InnerVal` strictement incluse dans `[:orig]`.
3. Les intervalles de prévision sont calibrés sur des **résidus hors échantillon strictement antérieurs à `orig`** (backtesting imbriqué sur `[:orig]` + résidus `InnerVal`).
4. Le modèle est ajusté sur `[:orig]` et produit **exactement `H` prévisions** comparées aux `H` observations `y[orig : orig + H]`.

---

## 3. Séparation stricte : Modèles fixes vs Procédure de sélection automatique

À chaque horizon `H`, le moteur distingue obligatoirement trois lectures :

- **A. Performance de chaque modèle fixe** (`naive`, `seasonal_naive`, `moving_average`, `exponential_smoothing`, `holt_winters`, `sarima` en `MS` ; `naive`, `moving_average`, `exponential_smoothing`, `holt_winters`, `arima` en `YS`) évalué indépendamment sur toutes ses origines éligibles.
- **B. Performance de la procédure de sélection automatique** (`auto_selection`), où `select_best_model()` choisit le modèle gagnant sur les seuls scores pré-origine (Validation + Backtesting imbriqué + pénalité d'instabilité + règle de parcimonie), de sorte que le modèle gagnant peut changer d'une origine à l'autre.
- **C. Performance du modèle consulté par l'utilisateur** dans l'interface Streamlit : la sélection manuelle d'un modèle actualise toutes les métriques, intervalles, graphiques et le statut de qualification pour ce modèle fixe précis.

---

## 4. Métriques scientifiques et règle d'agrégation exacte

Toutes les métriques sont calculées dans `src/forecasting/evaluation.py` :
- **MAE, RMSE, sMAPE, MASE, Biais moyen (`y_pred - y_true`), R² complémentaire.**
- **MAPE avec traitement explicite des valeurs nulles :** dès qu'au moins une observation vérifie `|y_true| <= 1e-6`, `MAPE` retourne `None` (`mape_zero_guard_triggered = True`) afin d'éviter toute division par zéro ou explosion artificielle.
- **Ratios agrégés exacts sans arrondi intermédiaire (`compute_exact_aggregate_ratio`) :**
  $$\text{Ratio MAE agrégé} = \frac{\sum_{t \in \mathcal{T}} |y_t - \hat{y}_t|}{\sum_{t \in \mathcal{T}} |y_t - \hat{y}^{\text{ref}}_t|}$$
  calculé sur les erreurs absolues brutes non arrondies, sur des ensembles de dates $\mathcal{T}$ strictement identiques entre le modèle et la référence (`Naïf` ou `Naïf saisonnier`). Si le dénominateur est `<= 1e-12`, le ratio retourne explicitement `None`. L'arrondi (`3` décimales) n'intervient qu'à l'affichage ou l'export.
- **Stabilité & intervalles :** nombre de fenêtres évaluées, nombre de victoires contre chaque référence, écart-type inter-fenêtres du ratio vs Naïf, couvertures empiriques `PICP 80 %` / `PICP 95 %` et largeurs absolues et relatives moyennes.

---

## 5. Calibration conforme pré-test des intervalles de prévision

Dans `src/forecasting/uncertainty.py` (`compute_prediction_intervals`), les bandes `80 %` et `95 %` reposent sur une **calibration conforme à échantillon fini** sur les scores de non-conformité normalisés par l'horizon :

$$s_i = \frac{|e_i|}{h_i^\gamma}, \qquad q_{1-\alpha} = s_{(\lceil (n_{\text{cal}} + 1)(1 - \alpha) \rceil)}$$

avec $\gamma = 0{,}50$ (Naïf / Naïf saisonnier), $0{,}45$ (SES / Holt-Winters / ARIMA / SARIMA / SARIMAX) ou $0{,}42$ (autres modèles), et plancher de sécurité `0,85 · Z · σ₁` pour éviter tout effondrement artificiel sur séries lissées.

| Taille d'échantillon de calibration pré-test (`n_cal`) | Méthode IC 80 % | Méthode IC 95 % |
| --- | --- | --- |
| `n_cal >= 18` | Calibration conforme empirique pré-test | Calibration conforme empirique pré-test |
| `12 <= n_cal < 18` | Calibration conforme empirique pré-test | Heuristique pré-test (`Z_95 · σ₁ · h^γ`) |
| `n_cal < 12` (et `σ₁ > 0`) | Heuristique pré-test (`Z_80 · σ₁ · h^γ`) | Heuristique pré-test (`Z_95 · σ₁ · h^γ`) |
| `σ₁ <= 0` et `n_cal = 0` | Non calibrable | Non calibrable |

**Garanties :** aucune observation du jeu de test évalué n'entre dans `n_cal`. Sur les séries reconstruites (`≥ 50 %`), l'interface rappelle explicitement que les intervalles prédictifs ne propagent pas l'incertitude latente de reconstruction historique.

---

## 6. Grille dynamique de qualification (6 statuts & seuils documentés)

La qualification (`evaluate_model_qualification`) est calculée dynamiquement pour chaque combinaison `(Série, Modèle, Fréquence, Horizon, Fiabilité, Date d'origine)` sans aucun statut codé en dur :

| Paramètre (`QUALIFICATION_THRESHOLDS`) | Seuil | Justification méthodologique |
| --- | --- | --- |
| `min_test_obs_ms` / `min_test_obs_ys` | `6` mois / `3` ans | Échantillon minimal pour éviter les verdicts instables sur 1–2 points |
| `min_windows_ms_short` / `min_windows_ms_long` / `min_windows_ys` | `3` (H ≤ 12) / `2` (H ≥ 24) / `2` (YS) | Réplication minimale sur plusieurs origines disjointes |
| `max_reconstructed_pct` | `< 50,0 %` | Au-delà, absence de millésimes *as-of* → `Scénario rétrospectif conditionnel` |
| `max_reporting_lag_months` | `≤ 18` mois | Au-delà, origine trop ancienne pour une prévision opérationnelle courante |
| `reserve_max_ratio_naive` / `robust_max_ratio_naive` | `< 1,00` / `≤ 0,95` | Doit battre strictement le Naïf (`≥ 5 %` de gain pour statut robuste sans réserve) |
| `max_multi_period_ratio` | `< 1,05` | Garde-fou contre l'instabilité multi-périodes |
| `min_picp95_admissible` / `min_picp95_robust` | `≥ 75,0 %` / `≥ 85,0 %` | Couverture empirique minimale des intervalles à 95 % |
| `max_ratio_std_robust` | `≤ 0,25` | Dispersion maximale admissible du ratio entre fenêtres |

**Hiérarchie des 6 statuts :**
1. **Prévision non admissible** : série non éligible (constante, trop courte) ou horizon `≤ 0`.
2. **Données insuffisantes** : `n_test < min_test` ou `0` fenêtre complète évaluable à l'horizon demandé `H` (sur série officielle récente).
3. **Scénario rétrospectif conditionnel** : part reconstruite `≥ 50 %` ou retard d'origine `> 18` mois (absence de millésimes *as-of*).
4. **Scénario exploratoire** : au moins un critère bloquant non satisfait (ne bat pas le Naïf ou Naïf saisonnier à l'horizon `H`, `n_windows < min_windows`, couverture 95 % `< 75 %`, instabilité multi-périodes).
5. **Prévision évaluée avec réserves** : tous les critères bloquants sont satisfaits mais au moins une réserve existe (gain marginal `< 5 %`, IC 95 % entre `75 %` et `85 %`, ruptures structurelles, dispersion `> 0,25`, victoires minoritaires).
6. **Prévision évaluée avec résultats robustes** : tous les critères bloquants sont satisfaits sans aucune réserve.

---

## 7. Limites rétrospectives et projection 2030

- Les séries issues de désagrégations annuelles (`Tramway`, `Autoroutes A3–A31`, `Postes permanents`, `TNR`, `Saturation`) ne disposent pas de millésimes historiques (*as-of vintages*) : leur évaluation reste par construction un **scénario rétrospectif conditionnel**.
- Les projections annuelles jusqu'en **2030** dépassent les horizons évaluables sur plusieurs origines et ne sont jamais qualifiées comme prévisions opérationnelles validées.
