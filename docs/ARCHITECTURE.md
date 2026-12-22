# Architecture Technique — Mobility Insights Casablanca–Settat

## 1. Principes architecturaux

- **Séparation stricte logique métier / interface** : tous les calculs statistiques, géospatiaux et prédictifs vivent dans `src/` (testables sans Streamlit) ; la couche UI centralisée vit dans `ui/` et `assets/` ; chaque page dans `pages/` est un orchestrateur fin.
- **Exécution paresseuse par page (`st.navigation` + `st.Page`)** : `app.py` initialise la configuration, le design system, le dataset mis en cache et les filtres globaux partagés, puis exécute **uniquement** le script de la page active.
- **Immutabilité des données sources** : `mobilite_casa_settat_final.csv` et `data/geographic/` sont lus en lecture seule et mis en cache via `@st.cache_data`.

## 2. Arborescence des modules

| Dossier / Fichier | Rôle |
| --- | --- |
| `app.py` | Point d'entrée unique : configuration page, CSS global, chargement CSV, navigation 14 pages, filtres globaux |
| `assets/styles.css` | Feuille de style centralisée (`DM Sans`, variables CSS, breakpoints `1366/1024/768/480 px`) |
| `ui/` | `theme.py` (tokens), `chart_theme.py` (thème Plotly), `components.py` (composants réutilisables), `data_context.py` (CSV caché), `filters.py` (état partagé), `layouts.py`, `navigation.py` (14 pages) |
| `pages/` | 14 scripts modulaires numérotés `01` à `14` |
| `src/geo_*.py` & `src/section_09_territorial.py` | Pipeline SIG : chargement GeoJSON, validation CRS/géométries, jointures territoriales, buffers UTM 29N, rendu Folium |
| `src/indicator_registry.py` & `src/statistical_*.py` | Registre de 22 indicateurs, audit, descriptives, corrélations FDR, séries temporelles, saisonnalité, inférence, régressions, ACP/clustering, fiabilité Block Bootstrap, insights |
| `src/forecasting/` | `data_preparation.py`, `features.py`, `models.py`, `evaluation.py`, `backtesting.py`, `uncertainty.py`, `visualization.py` |
| `src/derived_layer.py` & `data/derived/` | Couche analytique dérivée réversible v1.2.0 (`515` taux d'urbanisation recalculés sur lignes interpolées, journal & manifeste SHA-256) |
| `tests/` | 14 modules Pytest automatisés (**155 tests**, **71 %** de couverture combinée — voir [README.md](../README.md) et la CI) |
| `.github/workflows/ci.yml` & `.streamlit/config.toml` | Validation CI continue Python natif (3.11/3.12) et configuration Streamlit Community Cloud |

## 3. Contrats internes clés

- **Session State partagé** : `_mi_full_df`, `_mi_filtered_df`, `mi_year_range`, `mi_families`, `mi_modes`, `mi_zones`, `mi_statuses`, `mi_months`, `mi_exclude_national`.
- **Contrat statistique** : documenté dans `CONTRACT.md`.
- **Registre des indicateurs** : `src/indicator_registry.py::INDICATOR_REGISTRY` est la source unique de vérité pour les unités, la classification stock/flux et les segments natifs.
