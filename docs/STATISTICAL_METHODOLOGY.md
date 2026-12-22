# Méthodologie statistique — Mobility Insights Casablanca–Settat (`v1.2.0`)

Ce document détaille le cadre scientifique, les méthodes statistiques, les garde-fous anti-biais et les limites documentées de la Page `06 — Analyse statistique ciblée` (`src/statistical_dashboard.py`, 4 modules directs à chargement paresseux) et des modules backend `src/`.

---

## 1. Principes d'intégrité et de gouvernance des données

1. **Immutabilité du dataset source** : `mobilite_casa_settat_final.csv` (`6 724 × 48`) n'est jamais modifié.
2. **Séparation stricte des 49 zéros pré-ouverture et conservation des vrais zéros** (`src/provenance.py`) : les 11 zéros `Tramway_Casa` avant déc. 2012 et les 38 zéros `Busway_Casa` avant mars 2024 sont exclus des mesures de service actif ; les vrais zéros observés après ouverture (ex. sécurité routière Nouaceur 2016) sont strictement préservés.
3. **Neutralisation des colonnes macro diffusées (broadcast)** : `IPC_Transport_Base2017`, `IPC_Carburants_Base2017`, `Taux_Chomage_Pct`, `Taux_Activite_Pct`, `PIB_Regional_MDH` et `Population_Totale` sont extraits uniquement sur leur segment natif.
4. **Anti-double comptage multimodal et géographique** : `TCSP_Casa_Combine` et les benchmarks nationaux sont exclus par défaut ; les agrégations géographiques résolvent les chevauchements parent/enfant via `resolve_non_overlapping_geographic_grain()`.
5. **Distinction Stock vs Flux vs Débit vs Taux** : flux sommés (`sum`), débits journaliers pondérés par jours calendaires, stocks pris à la dernière date par entité (`last`), taux et indices moyennés (`mean`) avec déduplication annuelle sur les variables macro.

---

## 2. Statistiques descriptives et distributions (`src/descriptive_statistics.py`)

- Module 1 de la Page `06` : effectif valide `n`, part manquante, moyenne, médiane, écart-type sans biais (`ddof = 1`), CV (uniquement si `mean > 0` et `min >= 0`), quartiles (`Q1`, `Q3`), IQR, MAD, asymétrie, kurtosis, histogramme + KDE, boxplot/violin par groupe (avec libellés français `MODE_NAMES`, aucun code interne brut) et courbes ECDF/quantiles chargées à la demande.
- **Intervalles de confiance** : IC paramétrique complété par un **Moving Block Bootstrap** (`src/statistical_reliability.py`) tenant compte de l'autocorrélation temporelle et des lacunes calendaires.

---

## 3. Corrélations appariées et prévention des corrélations fallacieuses (`src/correlation_analysis.py`)

- **Métadonnées temporelles calculées strictement sur les observations appariées non nulles** : `build_aligned_indicator_panel()` calcule `period_start`, `period_end`, `common_years`, `missing_years`, `n_common_months`, `n_common_territories`, `n_paired_obs` et `paired_period_label` uniquement sur les lignes où **les deux variables** sont effectivement observées (jamais l'union des plages individuelles).
  - *Exemple de référence (`Immatriculations ↔ Accidents`)* : **252 observations appariées** (`238` différenciées), **7 territoires**, **36 mois communs** répartis exactement sur **2016, 2017 et 2020 (lacune 2018–2019)** — jamais présenté comme `2004–2023`.
- **Triple lecture systématique** :
  1. Corrélation **brute** (ex. $\rho = +0,868$ sur Immatriculations ↔ Accidents) ;
  2. Corrélation en **différences premières $\Delta_1$** ($\rho_{\Delta 1} = +0,356$) ;
  3. Corrélation **après centrage intra-territoire** ($\rho_{\text{within}} = +0,027$), qui démontre ici un fort effet de taille territoriale plutôt qu'une co-évolution mensuelle forte.
- **Correction des comparaisons multiples** : procédure de **Benjamini–Hochberg (FDR)** ; toute sélection de la plus forte paire parmi plusieurs candidats (`max-de-4`) est explicitement signalée dans `src/statistical_insights.py`.
- **Aucune interprétation causale** : les relations mécaniques (`mechanically_linked`), tendances communes, effets de taille et reconstructions sont signalés avant toute interprétation.

---

## 4. Sensibilité aux données reconstruites (`src/statistical_reliability.py`)

La fonction `compare_reliability_modes_sensitivity()` compare les 3 modes (`official_only`, `official_and_mixed`, `all_observations`) en imposant des **critères de suffisance explicites** :
- Effectif officiel minimal (`min_official_obs = 12`) ;
- Recouvrement temporel minimal entre le sous-échantillon officiel et la série complète (`min_overlap_ratio = 0,10`) ;
- Affichage explicite de la colonne `Période couverte` pour chaque mode.

Lorsque ces critères ne sont pas remplis (cas du **Tramway de Casablanca** : **1 seul mois officiel direct en décembre 2012** lors du lancement vs `157` mois sur `2012–2025`), le moteur n'émet plus un verdict trompeur de « sensibilité élevée de 394,1 % », mais affiche :
> *« Comparaison non concluante — observations officielles insuffisantes ou périodes non comparables. »*

---

## 5. Séries temporelles, saisonnalité, tests d'hypothèses et régression

- **Séries temporelles (`src/time_series_analysis.py`, `src/seasonality_analysis.py`)** : fréquences mensuelle (`MS`) et annuelle (`YS`) séparées ; décomposition STL/additive/multiplicative exigeant $n \ge 24$ mois sans lacune $> 3$ mois (`Busway_Casa`, $n = 22$, bloqué automatiquement) ; tests conjoints **ADF** et **KPSS** ; ACF/PACF ; ruptures par Z-score robuste MAD ; comparaison de la saisonnalité officielle vs reconstruite.
- **Tests d'hypothèses (`src/hypothesis_testing.py`)** : vérification préalable Shapiro–Wilk et Levene, choix guidé (Student, Welch, Mann–Whitney, t apparié, Wilcoxon, ANOVA, Kruskal–Wallis, Khi-deux), tailles d'effet obligatoires (Cohen's $d$, Hedges' $g$, $\eta^2$, $\epsilon^2$, V de Cramér) et signalement explicite de l'invalidation des p-values *i.i.d.* en présence d'autocorrélation ou de séries reconstruites.
- **Régression explicative (`src/regression_analysis.py`)** : OLS, Polynomiale, Robuste Huber, Ridge/Lasso avec découpage chronologique par dates calendaires entières (80 % Train / 20 % Test), standardisation ajustée sur Train uniquement et diagnostics VIF, Breusch–Pagan, Durbin–Watson, Ljung–Box et distance de Cook.
- **Analyse multivariée (`src/multivariate_analysis.py`)** : conservée et testée dans le backend Python (`≤ 9` provinces canoniques), retirée de l'interface principale Page 06 pour limiter la surcharge visuelle sur faible effectif ($n = 7$–$9$).
