# Architecture Technique — Mobility Insights Casablanca–Settat (`v1.2.0`)

## 1. Principes architecturaux

- **Séparation stricte logique métier / interface** : tous les calculs de provenance, couche dérivée, statistiques, SIG, reconstruction et prévisions vivent dans `src/` (testables sans Streamlit) ; la couche UI centralisée vit dans `ui/` et `assets/` ; chaque page dans `pages/` est un orchestrateur fin.
- **Navigation consolidée à 8 pages / 4 catégories (`st.navigation` + `st.Page`)** : `app.py` initialise le design system, charge le dataset une seule fois via `ui/data_context.py`, applique la couche dérivée en mémoire, gère les filtres globaux partagés et exécute **uniquement** le script de la page active (100 % visible au-dessus du pli, sans bouton « View more »).
- **Exécution paresseuse intra-page** : la Page `06 — Analyse statistique ciblée` utilise un sélecteur de module à la demande (seulement **2 graphiques Plotly** au 1er chargement au lieu de 16 auparavant, −84 % de calcul serveur initial).
- **Immutabilité des données sources** : `mobilite_casa_settat_final.csv` (`6 724 × 48`, SHA-256 LF `77b59f0d...`) et `data/geographic/` sont lus strictement en lecture seule et mis en cache via `@st.cache_data` avec invalidation SHA-256.

## 2. Arborescence des modules

| Dossier / Fichier | Rôle |
| --- | --- |
| `app.py` | Point d'entrée unique : configuration page, CSS global, chargement CSV caché, navigation **8 pages / 4 catégories**, filtres globaux |
| `assets/styles.css` | Design system institutionnel (`DM Sans`, Navy `#132F3E`, Teal `#0F766E`, Amber `#C97A1D`, breakpoints `1920/1440/1366/1024/768/480/375 px`) |
| `ui/` | `theme.py` (tokens), `chart_theme.py` (thème Plotly, fenêtre commune dynamique, formatage sans `inf`/`NaN`), `components.py`, `data_context.py` (CSV + registres), `filters.py` (état partagé), `layouts.py`, `navigation.py` (8 pages) |
| `pages/` | 8 scripts actifs (`strategic_dashboard.py`, `territorial_analysis.py`, `temporal_dynamics.py`, `road_safety.py`, `economic_context.py`, `statistical_intelligence.py`, `forecasting.py`, `data_explorer.py`) |
| `src/provenance.py` | Qualification cellulaire en **9 catégories**, dates de mise en service (`SERVICE_OPENING_DATES`), détection des **49 zéros structurels pré-ouverture** et comptage réel des réseaux en service |
| `src/derived_layer.py` & `data/derived/` | Couche analytique dérivée réversible (`515` taux d'urbanisation recalculés sur lignes interpolées, 0 ligne officielle modifiée), variations MoM/YoY calendaires exactes et constructeurs d'exports brut/analytique (`build_raw_export_df`, `build_analytical_export_df`) |
| `src/geo_*.py` & `src/section_09_territorial.py` | Pipeline SIG : 12 GeoJSON OSM, validation CRS WGS84, calculs métriques UTM 29N (`EPSG:32629`), Folium avec garde `tileerror` et **carte vectorielle Plotly 100 % hors ligne** (`build_offline_vector_plotly_map`) |
| `src/indicator_registry.py` & `src/statistical_*.py` | Registre 22 indicateurs, descriptives, corrélations appariées strictes (brut + $\Delta_1$ + centré intra-territoire + FDR), STL/ADF/KPSS, inférence, régressions chronologiques, sensibilité avec seuils de suffisance, Block Bootstrap, insights |
| `src/forecasting/` | Moteur chronologique (10 modèles backend, 6 MS / 5 YS exposés en UI), qualification dynamique **6 statuts** (`evaluate_model_qualification`), contre-épreuve multi-périodes (`run_multi_period_backtest_evaluation`), `sigma_pretest` gelé |
| `src/reconstruction/` | Pipeline hors-ligne de reconstruction historique (audit forensique, 112 essais de validation, Denton–Cholette, Chow–Lin, Kalman RTS, Hamilton, incertitude) |
| `tests/` | Suite Pytest automatisée (**202 tests**, couverture combinée `src/ui/pages` **88,27 %** — voir [README.md](../README.md) et [AUDIT_FINAL.md](../reports/audits/AUDIT_FINAL.md)) |
| `.github/workflows/ci.yml`, `pyproject.toml`, `constraints-py312.txt` | CI Python 3.11 & 3.12 (`ruff check .`, `pip check`, SHA-256 LF, `pytest --cov-fail-under=70`, smoke `AppTest` 8 pages) et versions reproductibles |

## 3. Contrats internes clés

- **Session State partagé** : `_mi_full_df`, `_mi_filtered_df`, `mi_year_range`, `mi_families`, `mi_modes`, `mi_zones`, `mi_statuses`, `mi_months`, `mi_exclude_national`.
- **Contrat d'interface** : documenté dans [docs/CONTRACT.md](CONTRACT.md).
- **Source unique de vérité métier** : `src/indicator_registry.py` (unités, stock/flux, segments natifs), `src/provenance.py` (provenance 9 catégories, dates d'ouverture) et `src/derived_layer.py` (couche analytique et exports).
