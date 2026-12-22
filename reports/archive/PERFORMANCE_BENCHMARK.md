> **Archive historique (v1.1.0 / 2026-12-15)** — Instantané figé. Pour l'état actuel vérifié des tests et de la couverture, consulter le [README.md](../../README.md) et la CI GitHub Actions.

# Benchmark de Performance & Empreinte Cloud — Mobility Insights v1.1.0

> **Mesures réelles exécutées le 2026-12-15** sur le jeu de données unique consolidé `mobilite_casa_settat_final.csv` (`6 724 × 48`, v1.1.0, Python 3.12.10, Windows 11 local). Aucune valeur estimée ou fabriquée.

---

## 1. Temps d'exécution mesurés (à froid vs mis en cache)

| Composant mesuré | Temps à froid mesuré | Mécanisme d'optimisation actif | Temps après cache |
| --- | --- | --- | --- |
| **Chargement dataset principal** (`6 724 × 48` + enrichissement) | **1 551,9 ms** (`1,55 s`) | `@st.cache_data` centralisé (`ui/data_context.py`) | `< 5 ms` |
| **Chargement complet des 12 couches SIG** (GeoJSON WGS84) | **386,3 ms** (`0,39 s`) | `@st.cache_data` (`src/geo_loader.py`) | `< 5 ms` |
| **Audit statistique complet** (`run_full_statistical_audit`) | **4 039,0 ms** (`4,04 s`) | Exécution paresseuse par pôle + `@st.cache_data(max_entries=...)` | `< 10 ms` |
| **Pipeline prédictif 10 modèles** (`IPC Casa`, Train/Val/Backtest/Test + 2030) | **20,48 s** | Formulaire explicite `st.form` + `@st.cache_data(max_entries=12)` | `< 20 ms` |
| **Rendu navigateur page d'accueil** (`01 — Tableau de bord`, `1440×900`) | **~2,6–4,5 s** (vs `6,81 s` avant refonte) | Architecture multipage `st.navigation` (seule la page active s'exécute) | `< 1 s` |

---

## 2. Empreinte mémoire et disque (compatibilité Streamlit Community Cloud)

| Ressource | Mesure réelle | Plafond indicatif Streamlit Community Cloud |
| --- | --- | --- |
| **Tas Python (`tracemalloc`) — courant** (pile complète chargée : Pandas, GeoPandas, Statsmodels, Plotly, Forecasting) | **83,3 Mo** | ~1 024 Mo (marge > 10×) |
| **Tas Python (`tracemalloc`) — pic** | **86,7 Mo** | ~1 024 Mo |
| **Dataset unique de production** (`mobilite_casa_settat_final.csv`) | **2,65 Mo** | Inclus dans le dépôt Git |
| **12 couches vectorielles SIG** (`data/geographic/*.geojson`) | **0,91 Mo** | Inclus dans le dépôt Git |
| **Fichiers de support de traçabilité** (`data/reconstruction/*.csv`, 3 fichiers) | **9,05 Mo** | Chargés paresseusement sur Pages 11 & 12 uniquement |
| **Total des assets embarqués** | **12,61 Mo** | Léger et 100 % portable (sans Docker, sans API externe obligatoire) |

---

## 3. Contrôles d'optimisation vérifiés (Phase 12)

- **Cache centralisé unique** : toutes les 14 pages partagent `load_mobility_dataset()` sans rechargement multiple.
- **Invalidation automatique** : remplacement du fichier consolidé + redémarrage serveur valident la nouvelle empreinte SHA-256.
- **Exécution paresseuse** : seul le module de la page sélectionnée s'exécute ; les calculs lourds (Page 08 pôles statistiques, Page 09 formulaire prédictif) ne bloquent jamais la navigation.
- **Bornes de cache** : `max_entries` configuré sur les caches statistiques, prédictifs et métadonnées pour prévenir toute dérive mémoire sur le cloud.
