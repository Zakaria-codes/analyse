# Integration Contract — Advanced Statistical Analysis & Mobility Intelligence

Ce document définit le contrat d'interface du module statistique avancé pour **Mobility Insights — Casablanca–Settat**, permettant son intégration propre dans `app.py` (déjà câblée en Section 12 sur la branche `feature/advanced-statistics`) ou son invocation autonome dans tout autre front-end Streamlit.

---

## 1. Point d'entrée UI Streamlit

```python
from src.statistical_dashboard import render_statistical_intelligence_section

render_statistical_intelligence_section(df)
```

### Prérequis sur `df: pd.DataFrame`
- Dataset original `mobilite_casa_settat_final.csv` chargé tel quel (ou avec colonne `Date` déjà convertie en `datetime64[ns]`).
- **Immutabilité garantie** : aucune fonction du module ne modifie `df` en place (toutes travaillent sur des copies filtrées).
- Colonnes structurelles attendues : `Date`, `Annee`, `Mois`, `Segment`, `Zone`, `Statut_Donnee`, `Methode_Estimation`, `Source_Reference`, plus les colonnes numériques documentées dans `src/indicator_registry.py`.
- Réutilisation du mapping territorial de la Section 09 : `data/geographic/territory_mapping.csv` via `src.geo_loader.load_territory_mapping()`.

### Onglets rendus (10)
1. `Synthèse statistique`
2. `Distributions & variabilité`
3. `Corrélations & dépendances`
4. `Séries temporelles`
5. `Saisonnalité`
6. `Tests d'hypothèses`
7. `Régression & facteurs`
8. `Analyse multivariée`
9. `Fiabilité & incertitude`
10. `Conclusions statistiques`

---

## 2. API des modules backend réutilisables (`src/`)

| Module | Responsabilité principale | Fonctions publiques clés |
| --- | --- | --- |
| `src/indicator_registry.py` | Registre centralisé des 22 indicateurs, modes de fiabilité, anti-double comptage | `INDICATOR_REGISTRY`, `RELIABILITY_MODES`, `extract_clean_indicator_frame()`, `registry_as_dataframe()` |
| `src/statistical_validation.py` | Audit complet du CSV, détection broadcast macro, constantes, saisonnalité reconstruite | `run_full_statistical_audit()`, `check_indicator_pair_validity()`, `detect_reconstructed_seasonality()` |
| `src/descriptive_statistics.py` | Statistiques descriptives avancées, comparaisons par groupe, ECDF, KDE | `compute_descriptive_summary()`, `compute_indicator_descriptive_profile()`, `compute_group_comparison()` |
| `src/correlation_analysis.py` | Pearson/Spearman/Kendall, FDR Benjamini–Hochberg, brut vs différencié, partielle, lags | `build_aligned_indicator_panel()`, `compute_correlation_matrix()`, `compute_raw_vs_detrended_correlation()`, `compute_partial_correlation()`, `compute_lagged_cross_correlation()` |
| `src/time_series_analysis.py` | Séries mensuelles/annuelles, MoM/YoY/CAGR, STL/additive/mult., ACF/PACF, ADF/KPSS, ruptures | `prepare_regular_time_series()`, `compute_time_series_metrics()`, `compute_decomposition()`, `compute_acf_pacf()`, `compute_stationarity_tests()`, `detect_structural_breaks()` |
| `src/seasonality_analysis.py` | Heatmaps Année×Mois, indices Base 100, comparaison périodes & modes, split officiel/reconstruit | `compute_seasonality_profile()`, `compare_seasonality_across_periods()`, `compare_seasonality_across_modes()` |
| `src/hypothesis_testing.py` | Shapiro–Wilk, Levene, t Student/Welch, Mann–Whitney, t apparié, Wilcoxon, ANOVA, Kruskal, Khi-deux | `compare_two_groups()`, `compare_multiple_groups()`, `run_chi_square_independence()` |
| `src/regression_analysis.py` | OLS, Polynomiale, Robuste Huber, Ridge/Lasso, split chronologique, VIF, BP, DW, Cook | `run_explanatory_regression()` |
| `src/multivariate_analysis.py` | ACP standardisée, matrice strictement provinciale (≤ 9 provinces), K-Means & Ward | `build_provincial_multivariate_table()`, `run_pca_analysis()`, `run_territorial_clustering()` |
| `src/statistical_reliability.py` | Profil de fiabilité, sensibilité 3 modes, Moving Block Bootstrap | `compute_reliability_profile()`, `compare_reliability_modes_sensitivity()`, `moving_block_bootstrap_ci()` |
| `src/statistical_insights.py` | Générateur dynamique d'insights statistiques en français | `generate_automated_statistical_insights()`, `insights_to_dataframe()` |
| `src/statistical_visualization.py` | Constructeurs Plotly conformes à la charte Mobility Insights | `plot_histogram_kde()`, `plot_correlation_heatmap()`, `plot_decomposition_panels()`, `plot_regression_diagnostics()`, `plot_pca_scree_and_biplot()`, `plot_dendrogram_plotly()`, etc. |

---

## 3. Dépendances & exécution des tests

- **Application complète (14 pages incluant le SIG Page 02)** : `requirements.txt` (manifeste de référence unique — `AUD-063`)
  ```powershell
  pip install -r requirements.txt
  python -m streamlit run app.py
  ```
- **Environnement complet de développement & tests** : `requirements-dev.txt`
  ```powershell
  pip install -r requirements-dev.txt
  python -m pytest tests/ -v
  ```
- *(L'ancien profil restreint `requirements-backend.txt` hors SIG a été retiré afin de maintenir un seul manifeste applicatif cohérent `requirements.txt`.)*
