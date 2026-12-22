# Méthodologie statistique — Mobility Insights Casablanca–Settat

Ce document détaille le cadre scientifique, les méthodes statistiques, les garde-fous anti-biais et les limites documentées de la plateforme d'analyse statistique avancée construite sur `mobilite_casa_settat_final.csv` (1960–2026, 6 724 observations, 48 variables, 16 segments).

---

## 1. Principes d'intégrité et de gouvernance des données

1. **Immutabilité du dataset source** : `mobilite_casa_settat_final.csv` n'est jamais modifié. Aucune observation historique n'est inventée ni modifiée.
2. **Interdiction d'imputation silencieuse `NaN → 0`** : les valeurs manquantes restent `NaN`. Les 49 zéros pré-ouverture documentés (`Tramway_Casa` 2012-01..2012-11 et `Busway_Casa` 2021-01..2024-02) sont exclus uniquement sur les indicateurs où ils représentent l'absence de mise en service.
3. **Neutralisation des colonnes macro diffusées (broadcast)** : les colonnes `IPC_Transport_Base2017`, `IPC_Carburants_Base2017`, `Taux_Chomage_Pct`, `Taux_Activite_Pct`, `PIB_Regional_MDH` et `Population_Totale` apparaissent recopiées sur plusieurs segments de transport. Le registre centralisé (`src/indicator_registry.py`) restreint impérativement leur extraction à leur **segment natif** (`Contexte_Economique_IPC` ou `Contexte_Demographique`).
4. **Anti-double comptage multimodal et géographique** :
   - `TCSP_Casa_Combine` (somme de `Tramway_Casa` + `Busway_Casa`) est exclu par défaut de toute agrégation.
   - Les benchmarks nationaux (`Train_National_ONCF`, `Autoroutes_National_ADM`, `Maroc (National)`, `Morocco (National)`, `Maroc (Réseau Routier National)`) sont isolés et exclus par défaut des analyses régionales.
   - Les analyses provinciales (`src/multivariate_analysis.py`) utilisent exclusivement les **9 provinces et préfectures canoniques** issues de `data/geographic/territory_mapping.csv`.
5. **Distinction Stock vs Flux** :
   - **Flux** (ex. fréquentation mensuelle, immatriculations nouvelles, accidents) : agrégation annuelle par somme (`sum`).
   - **Stocks** (ex. population, parc automobile total, longueur de réseau, flotte) : agrégation par dernière valeur observée (`last`) — **jamais sommés entre mois**.
   - **Taux et indices** (ex. saturation, IPC, chômage, densité) : agrégation par moyenne (`mean`).
6. **Correction documentaire d'unité** : la colonne `PIB_Regional_MDH` contient la part du PIB régional dans le PIB national (`31,30 %` à `32,30 %`) et est étiquetée `% PIB national` dans le registre sans altérer le CSV.

---

## 2. Statistiques descriptives et distributions (`src/descriptive_statistics.py`)

- Mesures calculées : effectif valide `n`, part manquante, moyenne, moyenne pondérée (par population pour les taux lorsque disponible), médiane, mode (uniquement si une valeur se répète ≥ 2 fois), min, max, étendue, variance et écart-type sans biais (`ddof = 1`), quartiles (`Q1`, `Q3`), IQR, percentiles (`P5`, `P10`, `P25`, `P50`, `P75`, `P90`, `P95`), MAD (`median(|x − med|)`), asymétrie (Fisher–Pearson ajustée), kurtosis en excès.
- **Coefficient de variation (CV)** : calculé uniquement lorsque `mean > 0` et `min >= 0` (échelle de ratio positive).
- **Intervalles de confiance** : IC paramétrique de Student complété par un **Moving Block Bootstrap** (`src/statistical_reliability.py`) sur les séries chronologiques (`n >= 12`) afin de tenir compte de l'autocorrélation temporelle.

---

## 3. Corrélations et dépendances (`src/correlation_analysis.py`)

- **Méthodes** : Pearson ($r$), Spearman ($\rho$), Kendall ($\tau$), corrélation partielle (via résidus MCO contrôlant le temps ou une covariable tierce) et corrélation croisée décalée (`lags -12..+12` sur variations premières).
- **Alignement strict** : alignement par `Date` (ou `Date × Territoire canonique` lorsque les deux variables partagent la maille provinciale), sans duplication.
- **Protection contre les corrélations fallacieuses** : comparaison systématique entre corrélation **en niveau (brute)** et **en variations premières ($\Delta_1$)**. Une alerte signale automatiquement toute forte corrélation brute (`|r| >= 0.55`) qui s'effondre (`|r_diff| < 0.25`) ou change de signe après différenciation.
- **Tests multiples** : ajustement des p-values par la procédure de **Benjamini–Hochberg (FDR)**.
- **Dépendances mécaniques** : signalées explicitement à partir du registre (`mechanically_linked`).
- **Causalité** : aucune corrélation n'est interprétée comme une relation causale.

---

## 4. Séries temporelles et saisonnalité (`src/time_series_analysis.py`, `src/seasonality_analysis.py`)

- **Séparation stricte des fréquences** : mensuelle (`MS`) vs annuelle (`YS`), jamais mélangées.
- **Indicateurs dynamiques** : variations MoM et YoY, CAGR annualisé, moyennes mobiles 3 / 6 / 12 mois, écart-type et CV mobiles, indice Base 100, pente OLS annuelle, accélération (2e moitié vs 1re moitié), volatilité historique, détection de ruptures structurelles (Z-score robuste MAD sur variations croisé avec `Evenement_Reel_Verifie`).
- **Décomposition (STL, Additive, Multiplicative)** :
  - Exige au moins **24 observations mensuelles valides** (`2 × période`) et aucune lacune consécutive supérieure à 3 mois. Par exemple, `Busway_Casa` (22 mois actifs) est automatiquement bloqué pour STL.
  - La décomposition multiplicative exige des valeurs strictement positives (`> 0`).
- **Stationnarité & autocorrélation** : tests conjoints **ADF** ($H_0$ : racine unitaire) et **KPSS** ($H_0$ : stationnarité) en niveau et en différence première, complétés par les corrélogrammes **ACF / PACF**.
- **Saisonnalité mesurée vs reconstruite** : les profils saisonniers (Base 100) distinguent explicitement les observations **officielles directes** (`Contexte_Economique_IPC`, `Bus_Casa` partiel, `Trafic_Routier_Postes_Permanents` partiel, `Securite_Routiere` partiel) des séries désagrégées ou estimées.

---

## 5. Statistiques inférentielles (`src/hypothesis_testing.py`)

- **Sélection guidée par les hypothèses** :
  - Normalité évaluée par **Shapiro–Wilk** ; homogénéité des variances évaluée par **Levene** (centré sur la médiane).
  - 2 groupes indépendants : Student (`equal_var=True`), Welch (`equal_var=False`) ou Mann–Whitney U.
  - 2 groupes appariés : t apparié ou Wilcoxon signed-rank.
  - $k \ge 3$ groupes : ANOVA à un facteur ou Kruskal–Wallis.
  - Catégoriel : Khi-deux ($\chi^2$) avec contrôle de la règle des effectifs théoriques ($\ge 5$) et V de Cramér.
- **Tailles d'effet obligatoires** : Cohen's $d$, Hedges' $g$, corrélation rang-bisériale, $\eta^2$ (ANOVA), $\epsilon^2$ (Kruskal–Wallis), V de Cramér.
- **Avertissement temporel** : toute comparaison avant/après sur série temporelle signale le biais d'autocorrélation et rappelle l'impossibilité de conclure à un effet causal d'une infrastructure.
- **Portée des p-values** : lorsqu'un test porte sur des observations temporellement dépendantes, reconstruites ou issues du panel répété du dataset, la p-value classique est signalée comme nominale et aucune décision confirmatoire de rejet de $H_0$ n'est affichée. Une inférence temporelle ou groupée adaptée reste nécessaire.
- **Tailles d'effet selon le plan** : Mann–Whitney rapporte une corrélation rang-bisériale orientée selon le groupe A; Wilcoxon rapporte la version appariée; le t apparié rapporte Hedges' $g_z$ calculé sur les différences. Ces effets sont descriptifs lorsque les hypothèses d'inférence ne sont pas satisfaites.

---

## 6. Régression explicative (`src/regression_analysis.py`)

- **Modèles** : MCO simple/multiple (`statsmodels.OLS`), polynomiale (degré 2–3 sur 1 prédicteur centré-réduit sur Train), robuste (`RLM` HuberT), régularisée (`RidgeCV`, `LassoCV`).
- **Validation chronologique anti-leakage** : séparation stricte 80 % passé (Train) / 20 % récent (Test) ; la standardisation et les transformations polynomiales sont ajustées uniquement sur Train.
- **Diagnostics** : $R^2$, $R^2$ ajusté (uniquement OLS et polynomiale non pénalisée), MAE, RMSE (Train et Test), **VIF** (multicolinéarité), **Breusch–Pagan** (hétéroscédasticité), **Durbin–Watson** & **Ljung–Box** (autocorrélation résiduelle), distance de **Cook** (observations influentes), et détection du surapprentissage. L'inférence OLS classique n'est pas corrigée HAC; une autocorrélation résiduelle ou une reconstruction peut invalider ses erreurs-types et p-values.

---

## 7. Analyse multivariée (`src/multivariate_analysis.py`)

- **ACP (PCA) standardisée** : calcul des valeurs propres, variance expliquée/cumulée, loadings et biplot CP1 × CP2.
- **Périmètre territorial strict** : les profils territoriaux agrègent exclusivement les **9 provinces/préfectures canoniques** (jamais de répétition mensuelle traitée comme territoire indépendant).
- **Clustering exploratoire** : K-Means et Classification Hiérarchique Ascendante (Ward) évalués par **score de silhouette** et dendrogramme, présentés comme typologies exploratoires.

---

## 8. Fiabilité, incertitude et limites majeures du dataset

- **3 modes d'analyse comparables** :
  1. `official_only` : `Reelle_Officielle` + `Calculee_Donnees_Reelles`
  2. `official_and_mixed` : Mode 1 + `Mixte_Reelle_Estimee`
  3. `all_observations` : ensemble incluant `Interpolee` et `Estimee_Modele`
- **Analyse de sensibilité** : compare systématiquement la moyenne, la médiane et l'effectif entre le mode officiel strict et le mode complet (alerte si dérive relative ≥ 10 %).
- **Limites non réductibles par les statistiques** :
  - Un intervalle de confiance (paramétrique ou block bootstrap) ne mesure que la variabilité d'échantillonnage et **ne quantifie pas l'erreur de modèle des données synthétiques/reconstruites**.
  - Plusieurs variables opérationnelles sont constantes ou en paliers (`Temps_Trajet_Moyen_Min` sur Tramway/Busway/TNR, `Parc_Automobile_Total`, `Recettes_Transport_MDH`), limitant leur usage en régression dynamique.
  - Les lacunes historiques (`Securite_Routiere` 2014–2015, `Bus_Casa` 24 mois, `Parc_Automobile`) interdisent certaines décompositions continues sans filtre temporel adapté.
