# Integration Contract — Mobility Insights Casablanca–Settat

Ce document définit le contrat d'interface de la plateforme **Mobility Insights — Casablanca–Settat (`v1.2.0`)**, ses points d'entrée Streamlit (8 pages / 4 catégories), ses modules backend réutilisables (`src/`) et ses garanties d'intégrité.

---

## 1. Point d'entrée applicatif & module statistique

### Application multipage complète
```bash
python -m streamlit run app.py
```
`app.py` charge la base consolidée une seule fois via `ui/data_context.py`, applique en mémoire la couche analytique dérivée réversible (`src/derived_layer.py`), initialise les filtres globaux partagés (`ui/filters.py`) et orchestre les **8 pages actives** définies dans `ui/navigation.py::ACTIVE_PAGES` (4 catégories, 1 page par défaut `/`).

### Invocation autonome du module statistique (Page 06)
```python
from src.statistical_dashboard import render_statistical_intelligence_section

render_statistical_intelligence_section(df)
```

### Prérequis sur `df: pd.DataFrame`
- Dataset brut `mobilite_casa_settat_final.csv` strictement préservé en lecture seule (`6 724 × 48`, SHA-256 LF `77b59f0d...`).
- **Immutabilité garantie** : aucune fonction de `src/` ne modifie `df` en place.
- Colonnes structurelles attendues : `Date`, `Annee`, `Mois`, `Segment`, `Zone`, `Statut_Donnee`, `Methode_Estimation`, `Source_Reference`, `KPI_Estimes`, `KPI_Calcules`, plus les variables numériques documentées dans `src/indicator_registry.py`.
- Mapping territorial canonique : `data/geographic/territory_mapping.csv` via `src.geo_loader.load_territory_mapping()`.

### Modules analytiques de la Page 06 (4 modules directs à chargement paresseux)
1. `1. Profil, Distributions & Fiabilité` (distributions, histogramme+KDE, boxplot/violin par groupe, ECDF/quantiles opt-in, sensibilité aux modes de fiabilité avec seuils de suffisance, Moving Block Bootstrap)
2. `2. Tendances, Ruptures & Saisonnalité` (séries régulières MS/YS, CAGR/pentes, ruptures MAD, STL/additive/multiplicative, heatmap Année×Mois, officiel vs reconstruit, ADF/KPSS, ACF/PACF)
3. `3. Corrélations (Brut vs Δ1)` (alignement apparié strict, corrélation brute + différences premières + centrage intra-territoire + FDR Benjamini–Hochberg, partielle, lags)
4. `4. Tests d'hypothèses & Régression` (Shapiro–Wilk, Levene, Student/Welch, Mann–Whitney, ANOVA/Kruskal–Wallis, Khi-deux, OLS/Polynomiale/Robuste/Ridge/Lasso à split chronologique)

---

## 2. API des modules backend réutilisables (`src/`)

| Module | Responsabilité principale | Fonctions publiques clés |
| --- | --- | --- |
| `src/provenance.py` | Qualification cellulaire en 9 catégories, dates de mise en service, détection des 49 zéros pré-ouverture | `PROVENANCE_LABELS_FR`, `SERVICE_OPENING_DATES`, `is_pre_service_structural_zero_mask()`, `count_operational_networks()`, `classify_cell_provenance_detailed()`, `compute_provenance_breakdown()` |
| `src/derived_layer.py` | Couche analytique dérivée réversible (`515` taux d'urbanisation), variations MoM/YoY exactes et exports brut/analytique | `apply_derived_analytical_layer()`, `compute_consistent_growth_columns()`, `build_raw_export_df()`, `build_analytical_export_df()` |
| `src/indicator_registry.py` | Registre centralisé des 22 indicateurs, modes de fiabilité, anti-double comptage & résolution de grain | `INDICATOR_REGISTRY`, `RELIABILITY_MODES`, `extract_clean_indicator_frame()`, `resolve_non_overlapping_geographic_grain()` |
| `src/statistical_validation.py` | Audit du CSV, détection broadcast macro, constantes, saisonnalité reconstruite | `run_full_statistical_audit()`, `check_indicator_pair_validity()`, `detect_reconstructed_seasonality()` |
| `src/descriptive_statistics.py` | Descriptives pondérées, comparaisons par groupe, ECDF, KDE | `compute_descriptive_summary()`, `compute_indicator_descriptive_profile()`, `compute_group_comparison()` |
| `src/correlation_analysis.py` | Alignement apparié strict, Pearson/Spearman/Kendall, FDR, brut vs $\Delta_1$ vs intra-territoire | `build_aligned_indicator_panel()`, `compute_correlation_matrix()`, `compute_raw_vs_detrended_correlation()`, `compute_partial_correlation()` |
| `src/time_series_analysis.py` | Séries mensuelles/annuelles, MoM/YoY/CAGR, STL, ACF/PACF, ADF/KPSS, ruptures | `prepare_regular_time_series()`, `compute_time_series_metrics()`, `compute_decomposition()`, `compute_stationarity_tests()` |
| `src/seasonality_analysis.py` | Matrices Année×Mois, Base 100, split officiel vs reconstruit | `compute_seasonality_profile()`, `compare_seasonality_across_periods()`, `compare_seasonality_across_modes()` |
| `src/hypothesis_testing.py` | Tests paramétriques / non paramétriques guidés par les hypothèses + tailles d'effet | `compare_two_groups()`, `compare_multiple_groups()`, `run_chi_square_independence()` |
| `src/regression_analysis.py` | OLS, Polynomiale, Robuste Huber, Ridge/Lasso, split chronologique par dates entières, VIF/BP/DW/Cook | `run_explanatory_regression()` |
| `src/multivariate_analysis.py` | ACP standardisée & clustering provincial (≤ 9 provinces, API backend) | `build_provincial_multivariate_table()`, `run_pca_analysis()`, `run_territorial_clustering()` |
| `src/statistical_reliability.py` | Sensibilité 3 modes avec garde-fous de suffisance (`min_official_obs`, recouvrement), Block Bootstrap | `compute_reliability_profile()`, `compare_reliability_modes_sensitivity()`, `moving_block_bootstrap_ci()` |
| `src/statistical_insights.py` | Constats statistiques factuels alignés sur les filtres actifs | `generate_automated_statistical_insights()`, `insights_to_dataframe()` |
| `src/forecasting/` | Moteur chronologique (10 modèles backend, 6 MS / 5 YS exposés en UI), qualification dynamique 6 statuts, multi-périodes | `prepare_forecast_series()`, `run_full_forecasting_pipeline()`, `evaluate_model_qualification()`, `run_multi_period_backtest_evaluation()` |
| `src/geo_*.py` | SIG WGS84/UTM 29N (12 GeoJSON OSM), Folium + garde `tileerror`, carte vectorielle Plotly 100 % hors ligne | `load_all_layers()`, `validate_all_layers()`, `compute_spatial_analytics()`, `build_gis_map()`, `build_offline_vector_plotly_map()` |
| `src/reconstruction/` | Audit forensique, 112 essais de validation, Denton–Cholette, Chow–Lin, Kalman RTS, incertitude | `run_reconstruction_pipeline()`, `run_validation_experiments()`, `reconcile_and_validate_candidate()` |

---

## 3. Dépendances & exécution des tests

- **Application complète (8 pages incluant SIG, Statistiques & Prévisions)** : `requirements.txt` (manifeste unique, version figée reproductible dans `constraints-py312.txt`)
  ```powershell
  pip install -r requirements.txt -c constraints-py312.txt
  python -m streamlit run app.py
  ```
- **Environnement de développement, lint & tests** : `requirements-dev.txt`
  ```powershell
  pip install -r requirements-dev.txt
  python -m ruff check .
  python -m pip check
  python -m pytest tests/ -v --cov=src --cov=ui --cov=pages --cov-report=term-missing
  ```
