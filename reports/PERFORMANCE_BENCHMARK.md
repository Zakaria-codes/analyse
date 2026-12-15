# Benchmark de Performance — Mobility Insights Casablanca–Settat

> Mesures réelles relevées sur le poste de travail local (Python 3.12.10, Windows 11, dataset `mobilite_casa_settat_final.csv` de 6 724 lignes × 48 colonnes).

## 1. Temps d'exécution backend mesurés

| Opération mesurée | Temps mesuré | Stratégie d'optimisation active |
| --- | --- | --- |
| Chargement CSV complet (`6 724 × 48`) | **14,7 ms** | `@st.cache_data` partagé en `st.session_state` |
| Chargement des 12 couches GeoJSON SIG | **394,9 ms** | `@st.cache_data` local (zéro appel Overpass/OSM au runtime) |
| Audit statistique complet (48 colonnes × 16 segments) | **158,4 ms** | `@st.cache_data` par dataset |
| Pipeline prédictif complet — `IPC Transport` (10 modèles, $n=116$, 4 folds backtest) | **2 988 ms** | `@st.cache_data` + `st.form` explicite |
| Pipeline prédictif complet — `Tramway` (10 modèles, $n=157$, 4 folds backtest) | **2 347 ms** | `@st.cache_data(max_entries=12)` + `st.form` explicite |
| Empreinte mémoire heap Python (CSV + 12 couches SIG + Audit + Pipeline 10 modèles) | **10,1 Mo** (pic **20,1 Mo**) | Compatible Streamlit Community Cloud (plafond 1 Go) |
| Poids total des assets embarqués (`CSV 2,77 Mo` + `12 GeoJSON 0,96 Mo`) | **3,73 Mo** | Chargement 100 % local sans latence API externe |

## 2. Comparaison Avant / Après refonte multipage (Navigateur `1440 × 900`)

| Indicateur navigateur | Monolithique initial | Multipage optimisé (14 pages) | Gain mesuré |
| --- | --- | --- | --- |
| Rendu initial page d'accueil | **6,81 s** | **2,56 s** | **−62,4 %** |
| Hauteur verticale page d'accueil | **14 571 px** | **2 306 px** | **−84,2 %** |
| Sections exécutées par rerun | 12 / 12 simultanément | **1 / 14** (exécution paresseuse) | −92 % de calculs inutiles |
| Onglets statistiques exécutés simultanément | 10 / 10 | **2 / 10** (par pôle thématique actif) | −80 % sur Page 08 |

## 3. Mécanismes de mise en cache vérifiés

1. `ui/data_context.py::load_mobility_dataset` (`@st.cache_data`) : chargement CSV unique entre les 14 pages.
2. `src/geo_loader.py::load_all_layers` (`@st.cache_data`) : chargement unique des 12 couches GeoJSON locales.
3. `src/statistical_dashboard.py` (`_cached_audit`, `_cached_insights`) + exécution paresseuse par pôle (5 pôles).
4. `pages/forecasting.py` (`_cached_audit_catalog`, `_cached_pipeline`, `_cached_sensitivity`) + formulaire explicite `st.form` empêchant tout ré-entraînement involontaire lors d'interactions secondaires.
