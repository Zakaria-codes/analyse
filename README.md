# Mobility Insights — Casablanca–Settat

![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-132F3E?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Multipage%2014%20Pages-0F766E?logo=streamlit&logoColor=white)
![Tests](https://img.shields.io/badge/Pytest-55%20Tests%20Passing-2E8B57?logo=pytest&logoColor=white)
![GIS](https://img.shields.io/badge/GIS-OpenStreetMap%20%7C%20WGS84%20%2F%20UTM%2029N-236B8E)
![CI](https://img.shields.io/badge/CI-GitHub%20Actions-1B4154?logo=githubactions&logoColor=white)

Plateforme complète d'**intelligence territoriale**, de **Business Intelligence**, d'**analyse statistique avancée** et de **prévision (Machine Learning & séries temporelles)** dédiée à la mobilité urbaine et régionale dans la région **Casablanca–Settat (1960–2026)**.

---

## Contexte régional & objectifs

Première région économique et démographique du Maroc (9 préfectures et provinces, 31–32 % du PIB national), **Casablanca–Settat** connaît une transformation profonde de ses mobilités : déploiement du Tramway (T1–T4) et du Busway (BW1–BW2), corridor ferroviaire TNR Casa–Berrechid–Settat, pression autoroutière A3–A31, croissance du parc automobile et enjeux de sécurité routière.

**Mobility Insights** consolide **6 724 observations mensuelles** couvrant **16 segments** et **48 variables** issues de **18 sources officielles** afin de fournir :

1. Un **pilotage stratégique multimodal** sans double comptage ni mélange d'unités.
2. Une **cartographie SIG interactive vérifiée** (12 couches OpenStreetMap, 220 stations/gares, 1 924,7 km de réseaux, analyses spatiales métriques UTM 29N).
3. Un **moteur statistique rigoureux** en 5 pôles (10 modules : distributions, corrélations FDR & détrendées, STL/ADF/KPSS, tests d'hypothèses, régressions chronologiques, ACP/clustering provincial, fiabilité Block Bootstrap).
4. Un **moteur de prévision chronologique** comparant 10 modèles (baselines, SES, Holt-Winters, ARIMA, SARIMA, SARIMAX, Random Forest, GBDT régularisé L2) avec validation Train/Validation/Test intact, backtesting à origine glissante, intervalles 80/95 % et projections conditionnelles 2030.

---

## Aperçu visuel de l'application (captures réelles `1440 × 900`)

| Tableau de bord stratégique (Page 01) | Cartographie territoriale SIG (Page 02) | Prévisions & ML (Page 09) |
| --- | --- | --- |
| ![Tableau de bord](assets/images/page_01_dashboard.png) | ![Cartographie SIG](assets/images/page_02_gis_map.png) | ![Prévisions](assets/images/page_09_forecasting.png) |

---

## Architecture applicative (14 pages fonctionnelles)

```mermaid
flowchart LR
    CSV["mobilite_casa_settat_final.csv<br/>(6 724 × 48 · 1960–2026)"] --> DC["ui/data_context.py<br/>(@st.cache_data)"]
    GEO["data/geographic/<br/>(12 GeoJSON OSM + Mapping)"] --> GL["src/geo_loader.py<br/>(@st.cache_data)"]
    DC --> APP["app.py<br/>(st.navigation · 14 pages)"]
    GL --> P02["02 — Cartographie SIG"]
    APP --> BI["Pages 01, 03–07<br/>BI & Mobilités"]
    APP --> P02
    APP --> P08["08 — Statistiques avancées<br/>(src/ · 5 pôles / 10 modules)"]
    APP --> P09["09 — Prévisions & ML<br/>(src/forecasting/ · 10 modèles)"]
    APP --> P10["10 — Synthèse & décisions"]
    APP --> DATA["Pages 11–14<br/>Qualité, Export, Méthodo, Groupe"]
```

### Pipeline de données & prévention des biais

```mermaid
flowchart TD
    RAW["Dataset CSV original intact"] --> REG["src/indicator_registry.py<br/>(22 indicateurs · Stock vs Flux)"]
    REG --> GUARD["Garde-fous scientifiques<br/>• Segments natifs (anti-broadcast)<br/>• Hors TCSP Combiné & Benchmarks nationaux<br/>• Hors 49 zéros pré-ouverture (zéro NaN→0)"]
    GUARD --> REL["3 modes de fiabilité<br/>Officiel (6,87 %) · Mixte (48,36 %) · Complet (100 %)"]
    REL --> STAT["Statistiques & Inférence<br/>(FDR, Δ1 détrendé, STL, ACP ≤ 9 prov.)"]
    REL --> FC["Prévision chronologique<br/>(Train / Val tuning / Backtest / Test intact)"]
```

### Plan de navigation (5 catégories · 14 pages)

| Catégorie | Pages |
| --- | --- |
| **PILOTAGE STRATÉGIQUE** | `01 — Tableau de bord stratégique` · `02 — Cartographie territoriale` |
| **ANALYSE DES MOBILITÉS** | `03 — Dynamique temporelle` · `04 — Performance comparative` · `05 — Trajectoires historiques` · `06 — Parc, routes & sécurité` · `07 — Démographie & économie` |
| **DATA SCIENCE & INTELLIGENCE PRÉDICTIVE** | `08 — Analyse statistique avancée` · `09 — Prévisions et intelligence prédictive` |
| **AIDE À LA DÉCISION** | `10 — Synthèse analytique et recommandations` |
| **DONNÉES & TRANSPARENCE** | `11 — Fiabilité et traçabilité` · `12 — Exploration et exportation` · `13 — Méthodologie et sources` · `14 — À propos et contributions du groupe` |

---

## Stack technique

- **Interface & Visualisation** : Python 3.11/3.12, Streamlit (`st.navigation`, `st.Page`), Plotly, CSS Design System (`DM Sans`).
- **Data Engineering & Statistiques** : Pandas, NumPy, SciPy, Statsmodels.
- **SIG & Cartographie** : GeoPandas, Shapely, PyProj (WGS84 EPSG:4326 / UTM 29N EPSG:32629), Folium, Streamlit-Folium, Branca.
- **Qualité, CI/CD & Déploiement** : Pytest (`55` tests), GitHub Actions Python natif (`.github/workflows/ci.yml`), déploiement direct sur **Streamlit Community Cloud**.

---

## Installation et exécution locale

```powershell
git clone https://github.com/Zakaria-codes/analyse.git
cd analyse
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m streamlit run app.py
```

Sous Linux / macOS :
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run app.py
```

### Tests automatisés & pipeline de reconstruction hors-ligne

```bash
python -m pytest tests/ -v
python scripts/run_reconstruction_pipeline.py --full
```
Résultat vérifié : **67 passed, 0 failed, 0 skipped** (détails dans [reports/TEST_RESULTS.md](reports/TEST_RESULTS.md) et `tests/test_reconstruction.py`).

### Déploiement sur Streamlit Community Cloud

L'application est conçue pour un déploiement natif Python/Streamlit directement connecté au dépôt GitHub `https://github.com/Zakaria-codes/analyse` (point d'entrée `app.py`, dépendances dans `requirements.txt`, aucun secret requis).

Guide complet (environnement virtuel, Streamlit Community Cloud & dépannage) : [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## Résultats clés & limites scientifiques

- **Fiabilité transparente** : **93,13 %** (`6 262 / 6 724`) des observations mensuelles sont mixtes (`48,36 %`), interpolées (`42,47 %`) ou estimées (`2,29 %`), contre **6,87 %** (`462 / 6 724`) d'observations directes ou calculées sur réel (`IPC HCP`, `Postes permanents`, `Bus_Casa` partiel, `Sécurité routière` partielle). Cette limite est affichée explicitement sur chaque module.
- **Évaluation prédictive honnête** ([reports/MODEL_EVALUATION.md](reports/MODEL_EVALUATION.md)) : sur `IPC Transport Casablanca (100 % officiel)`, les baselines simples et SARIMA atteignent `Test MASE = 0,825–0,906` (`sMAPE = 3,4–3,7 %`) ; sur `Tramway Casablanca` (soumis aux chocs COVID-19 et ouvertures T3–T4), les ruptures structurelles limitent la précision hors échantillon (`Test MASE > 1,0`), démontrant l'importance de la prudence prédictive.
- **Validation scientifique de la reconstruction historique** ([docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md](docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md)) : un banc de **106 expériences empiriques** sur les 5 séries officielles (Kalman RTS, Denton–Cholette, Chow–Lin, PCHIP, Linéaire) produit un jeu candidat séparé (`data/reconstruction/mobilite_casa_settat_candidate.csv`, authenticité **strictement inchangée à 6,87 %**, **0 violation entière** vs 1 490 dans l'original, **0 écart TCSP 2025**, **15 929 cellules tracées** et incertitude calibrée empiriquement). Le fichier de production `mobilite_casa_settat_final.csv` reste intégralement intact.
- **Limites SIG** : les couches OpenStreetMap représentent le réseau actuel (non les tracés historiques année par année) et les tampons 400–800 m mesurent des distances euclidiennes à vol d'oiseau.

---

## Sources officielles (18 références)

HCP (RGPH 1960–2024, IPC Base 2017 2017–2026), Casa Transports / RATP Dev Casablanca, ONCF / AMMC, Autoroutes du Maroc (ADM), NARSA / METL / DRET, MEE / DGR (Recensement circulation & Postes permanents), MTL, Gendarmerie Royale, Wilaya / Ministère de l'Intérieur, M'dina Bus / Casabus Alsa / RATC / ECI Al Baida, OpenStreetMap / Geofabrik (ODbL).

---

## Documentation complète

| Document | Contenu |
| --- | --- |
| [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) | Vision produit, contexte territorial et périmètre |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Architecture logicielle, modules et flux de données |
| [docs/DATASET_DOCUMENTATION.md](docs/DATASET_DOCUMENTATION.md) | Dictionnaire du dataset, statuts et règles d'agrégation |
| [docs/GIS_METHODOLOGY.md](docs/GIS_METHODOLOGY.md) | Méthodologie SIG, CRS, licences OSM et limites |
| [docs/STATISTICAL_METHODOLOGY.md](docs/STATISTICAL_METHODOLOGY.md) | Méthodologie statistique avancée (5 pôles / 10 modules) |
| [docs/FORECASTING_METHODOLOGY.md](docs/FORECASTING_METHODOLOGY.md) | Protocole prédictif, zéro leakage, backtesting et incertitude |
| [docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md](docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md) | Méthodologie de reconstruction historique, validation empirique & réconciliation |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Guide utilisateur des 14 pages et filtres |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Installation locale, Streamlit Community Cloud & dépannage |
| [docs/ACADEMIC_REPORT.md](docs/ACADEMIC_REPORT.md) | Rapport académique complet en français (22 sections) |
| [docs/PRESENTATION_OUTLINE.md](docs/PRESENTATION_OUTLINE.md) | Plan de soutenance et scénario de démonstration en direct |
| [reports/RECONSTRUCTION_BASELINE_AUDIT.md](reports/RECONSTRUCTION_BASELINE_AUDIT.md) | Audit forensique de référence du CSV original |
| [reports/RECONSTRUCTION_VALIDATION.md](reports/RECONSTRUCTION_VALIDATION.md) | Résultats des 106 expériences empiriques sur séries officielles |
| [reports/DATASET_COMPARISON.md](reports/DATASET_COMPARISON.md) | Comparaison Original vs Candidat et critères d'acceptation |
| [reports/STATISTICAL_SENSITIVITY_ANALYSIS.md](reports/STATISTICAL_SENSITIVITY_ANALYSIS.md) | Sensibilité des corrélations et distributions à la reconstruction |
| [reports/FORECASTING_RELIABILITY_COMPARISON.md](reports/FORECASTING_RELIABILITY_COMPARISON.md) | Comparaison de fiabilité prédictive (v1.0.0 vs amélioré, Original vs Candidat) |
| [reports/FINAL_AUDIT.md](reports/FINAL_AUDIT.md) | Audit final priorisé et résolutions |
| [reports/MODEL_EVALUATION.md](reports/MODEL_EVALUATION.md) | Benchmarks réels des modèles de prévision |
| [reports/PERFORMANCE_BENCHMARK.md](reports/PERFORMANCE_BENCHMARK.md) | Mesures de performance avant/après |
| [CHANGELOG.md](CHANGELOG.md) & [RELEASE_NOTES_v1.0.0.md](RELEASE_NOTES_v1.0.0.md) | Historique et notes de version `v1.0.0` |

## Contexte académique & licence

Projet académique de Data Engineering, Data Science et Business Intelligence dédié à l'analyse de la mobilité urbaine et territoriale dans la région Casablanca–Settat. Les données géographiques OpenStreetMap sont soumises à la licence **ODbL 1.0** (`© OpenStreetMap contributors`). Le code source est distribué sous licence **MIT** (à usage académique et démonstratif).
