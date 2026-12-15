# Résultats de la Suite de Tests Automatisés — Mobility Insights Casablanca–Settat

> Exécution réelle réalisée via `python -m pytest tests/ -v` sur Python 3.12.10 (`pytest 9.2.0`) sur la branche `feature/final-project-release`.

## 1. Synthèse d'exécution

| Module de test | Périmètre couvert | Tests | Statut |
| --- | --- | --- | --- |
| `tests/test_geographic_data.py` | 12 couches GeoJSON, 9 provinces, `territory_mapping.csv`, filtre ouverture, buffers UTM 29N, rendu Folium | 10 | **10 PASS** |
| `tests/test_statistical_validation.py` | Intégrité CSV, broadcast macro, exclusion TCSP/national, variables constantes, saisonnalité reconstruite, colonnes bool/datetime | 8 | **8 PASS** |
| `tests/test_descriptive_statistics.py` | Moyenne/médiane/variance/IQR/MAD/CV/IC contrôlés, moyenne pondérée, garde-fou valeurs négatives, ECDF/KDE, groupes | 5 | **5 PASS** |
| `tests/test_correlation_analysis.py` | Pearson/Spearman/Kendall, détection tendances fallacieuses, corrélation partielle, cross-corrélation décalée, correction FDR (BH) | 5 | **5 PASS** |
| `tests/test_time_series_analysis.py` | CAGR, STL/décomposition, blocage séries courtes (`Busway`), non-sommation des stocks, ACF/PACF, ADF/KPSS, ruptures, saisonnalité | 5 | **5 PASS** |
| `tests/test_hypothesis_testing.py` | Sélection auto Student/Welch/Mann–Whitney, appariés, ANOVA/Kruskal, Khi-deux + tailles d'effet | 4 | **4 PASS** |
| `tests/test_regression_analysis.py` | Récupération exacte MCO, split chronologique sans fuite, VIF/Durbin–Watson, robuste/Ridge/Lasso/polynomiale | 3 | **3 PASS** |
| `tests/test_statistical_reliability.py` | Reproductibilité Block Bootstrap, 3 modes de fiabilité, ACP/clustering strictement provincial (≤ 9), insights réels | 4 | **4 PASS** |
| `tests/test_forecasting.py` | Éligibilité & blocage séries courtes/constantes, preuve zéro data leakage features & Test intact, 10 modèles, métriques/IC, pipeline 2030, nommage transparent | 6 | **6 PASS** |
| `tests/test_ui_redesign.py` | Navigation séquentielle exacte `01`–`14`, zéro module réservé exposé, design tokens/CSS, immutabilité CSV, filtres partagés, thème Plotly | 5 | **5 PASS** |
| **TOTAL** | **10 modules de tests** | **55** | **55 PASS · 0 FAIL · 0 SKIP** |

## 2. Commande de reproduction

```powershell
python -m pytest tests/ -v
```
