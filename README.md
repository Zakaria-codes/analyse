# Mobility Insights — Casablanca–Settat

![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-132F3E?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Multipage%2014%20Pages-0F766E?logo=streamlit&logoColor=white)
![Tests](https://img.shields.io/badge/Pytest-Suite%20Compl%C3%A8te-2E8B57?logo=pytest&logoColor=white)
![GIS](https://img.shields.io/badge/GIS-OpenStreetMap%20%7C%20WGS84%20%2F%20UTM%2029N-236B8E)
![CI](https://img.shields.io/badge/CI-GitHub%20Actions-1B4154?logo=githubactions&logoColor=white)

Plateforme complète d'**intelligence territoriale**, de **Business Intelligence**, d'**analyse statistique avancée** et de **prévision (Machine Learning & séries temporelles)** dédiée à la mobilité urbaine et régionale dans la région **Casablanca–Settat (1960–2026)**.

---

## Contexte régional & objectifs

Première région économique et démographique du Maroc (9 préfectures et provinces, 31–32 % du PIB national), **Casablanca–Settat** connaît une transformation profonde de ses mobilités : déploiement du Tramway (T1–T4) et du Busway (BW1–BW2), corridor ferroviaire TNR Casa–Berrechid–Settat, pression autoroutière A3–A31, croissance du parc automobile et enjeux de sécurité routière.

**Mobility Insights** consolide **6 724 observations mensuelles** couvrant **16 segments** et **48 variables** référencées sous **18 libellés sources** (voir [SOURCE_REGISTER.csv](SOURCE_REGISTER.csv) : **18 cellules RGPH 2024** recoupées en vérification externe, **462 lignes** étiquetées directes/calculées dont les archives PDF primaires restent à verser au dépôt, **49 zéros pré-service** et **6 262 lignes** mixtes, interpolées ou estimées) afin de fournir :

1. Un **pilotage stratégique multimodal** sans double comptage ni mélange d'unités (`voyageurs/jour` vs `véhicules/jour` strictement séparés), appuyé sur une **couche analytique dérivée réversible** (`data/derived/`, v1.2.0) préservant le CSV brut strictement en lecture seule (`mobilite_casa_settat_final.csv`).
2. Une **cartographie SIG interactive vérifiée** (12 couches OpenStreetMap, 220 stations/gares, 1 924,7 km de réseaux, analyses spatiales métriques UTM 29N unifiées, distinction explicite entre ouvertures vérifiées et géométries OSM actuelles non datées).
3. Un **moteur statistique rigoureux** en 5 pôles (10 modules : distributions, corrélations intra-territoire & FDR, STL/ADF/KPSS avec statuts explicites, tests d'hypothèses qualifiés, régressions chronologiques à découpage interne/externe par dates calendaires uniques, ACP/clustering provincial avec audit d'exclusions et stabilité LOO, Block Bootstrap sensible aux lacunes).
4. Un **moteur de prévision chronologique** comparant 10 modèles (baselines, SES, Holt-Winters, ARIMA CSS, SARIMA AR/MA saisonnier CSS, Régression Ridge exogène + AR(1), Random Forest CART, GBDT régularisé L2 déterministe `gbdt_l2_numpy`) avec éligibilité sur préfixe d'entraînement uniquement, réglage imbriqué sans fuite, `sigma_pretest` gelé, porte de qualification opérationnelle et distinction stricte entre **scénarios rétrospectifs conditionnels** et prévisions temps réel.

---

## Aperçu visuel de l'application (captures réelles `1440 × 900`, révision post-audit)

| Tableau de bord stratégique (Page 01) | Cartographie territoriale SIG (Page 02) | Prévisions & ML (Page 09 — Tramway mensuel) |
| --- | --- | --- |
| ![Tableau de bord](assets/images/page01_dashboard_v110.png) | ![Cartographie SIG](assets/images/page_02_gis_map.png) | ![Prévisions](assets/images/page_09_forecasting.png) |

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
- **Qualité, CI/CD & Déploiement** : Pytest (`tests/`), GitHub Actions Python natif (`.github/workflows/ci.yml`, LF-canonical SHA-256 via `.gitattributes`), déploiement direct sur **Streamlit Community Cloud** (sans Docker).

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

### Tests automatisés & reproductibilité scientifique

```bash
python -m pytest tests/ -v --cov=src --cov=ui --cov=pages
```
Résultat vérifié : **155 passed, 0 failed, 0 skipped** (**71 %** de couverture combinée `src/`, `ui/`, `pages/`, incluant les 15 contrôles indépendants d'audit et les 14 tests `AppTest` multi-pages ; 0 erreur sur les règles critiques `ruff` ; compatibilité navigateur vérifiée sur `Streamlit 1.68.0` et plancher `Streamlit 1.36.0` — détails dans [RAPPORT_CORRECTIONS.md](RAPPORT_CORRECTIONS.md), [CORRECTION_STATUS.csv](CORRECTION_STATUS.csv) et `tests/`).

### Déploiement sur Streamlit Community Cloud (sans Docker)

L'application est conçue pour un déploiement natif Python/Streamlit directement connecté au dépôt GitHub `https://github.com/Zakaria-codes/analyse` (point d'entrée `app.py`, dépendances dans `requirements.txt`, aucun secret requis).

Guide complet (environnement virtuel, Streamlit Community Cloud & dépannage) : [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## Résultats clés & limites scientifiques

- **Fiabilité & traçabilité des sources (`AUD-006`, `AUD-032`)** : **93,13 %** (`6 262 / 6 724`) des observations mensuelles sont mixtes (`48,36 %`), interpolées (`42,47 %`) ou estimées (`2,29 %`), contre **6,87 %** (`462 / 6 724`) étiquetées directes (`420`, incluant `49` zéros structurels pré-service) ou calculées sur réel (`42`). Dans [SOURCE_REGISTER.csv](SOURCE_REGISTER.csv) (jointure verbatim **18/18**, `6 724/6 724` lignes), seules **18 cellules RGPH 2024** sont appuyées par une vérification primaire externe ; les 17 autres libellés sources restent provisoires faute de documents primaires PDF/XLS archivés dans le dépôt.
- **CSV brut immuable + couche analytique dérivée v1.2.0 (`AUD-002`, `AUD-008`, `AUD-009`)** : le jeu de données brut `mobilite_casa_settat_final.csv` reste **strictement intact en lecture seule** (SHA-256 LF `77b59f0d...`, CRLF `af24a1f1...`). La couche analytique dérivée (`data/derived/`) réconcilie les **515 taux d'urbanisation** interpolés incohérents (écart max post-recalcul `0,0109 pp`, 0 ligne officielle modifiée) et attache les variations exactes sur mois calendaires (`Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct`). La page 12 propose au choix l'export brut fidèle v1.1.0 ou l'export analytique dérivé v1.2.0 ainsi que les journaux complets (`7 870` cellules v1.0→v1.1, `515` cellules v1.2, `112` tests de validation).
- **Évaluation prédictive honnête (`AUD-034`–`AUD-042`)** : sur le banc complet des **13 cibles** avec réglage imbriqué, `sigma_pretest` gelé et éligibilité sur préfixe d'entraînement uniquement :
  - **Mensuel sans ML (`MS_stat`)** : `13/13` éligibles, **5/13** battent simultanément le Naïf et le Naïf saisonnier sur le jeu de test intact, et **2/13** franchissent la porte de qualification opérationnelle (**IPC Transport Casablanca** : `Ratio MAE vs Naïf = 0,994`, `MASE = 0,901`, `IC 95 % = 75,0 % [9/12]` ; **IPC Carburants Casablanca** : `SARIMAX`, `Ratio MAE vs Naïf = 0,920`, `IC 95 % = 91,7 % [11/12]`).
  - **Mensuel avec ML (`MS_all`)** : `5/13` battent les deux références, **1/13** qualifiée (`IPC Transport` ; sur `IPC Carburants`, le GBDT retenu en validation fait jeu égal avec la persistance sur test à `1,000`).
  - **Annuel (`YS`)** : `12/13` éligibles (`Busway_Casa` exclu, `n = 1`), `2/12` battent la persistance, **0/12** qualifiée opérationnellement. Les séries reconstruites restent présentées comme **scénarios rétrospectifs conditionnels** (non assimilables à une validation temps réel sans millésimes *as-of*).
- **Limites SIG (`AUD-043`, `AUD-044`, `AUD-064`)** : les couches OpenStreetMap représentent le réseau actuel (millésime 2026) et distinguent les ouvertures vérifiées (`Tramway T1–T4`, `Busway BW1–BW2`) des géométries OSM statiques non datées ; les tampons 400–800 m mesurent des distances euclidiennes à vol d'oiseau sur projection métrique UTM 29N unifiée (`EPSG:32629`) ; en réseau hors ligne, les tableaux locaux restent accessibles même si les tuiles cartographiques externes sont bloquées.

---

## Références sources enregistrées (18 libellés CSV + 1 extrait SIG OSM)

Voir [SOURCE_REGISTER.csv](SOURCE_REGISTER.csv) pour le statut exact de vérification par libellé (distinction vérifié externe / provisoire sans document primaire archivé / modèle estimé) : HCP (RGPH 1960–2024, IPC Base 2017), Casa Transports / RATP Dev Casablanca, ONCF / AMMC, Autoroutes du Maroc (ADM), NARSA / METL / DRET, MEE / DGR (Recensement circulation & Postes permanents), MTL, Gendarmerie Royale, Wilaya / Ministère de l'Intérieur, M'dina Bus / Casabus Alsa / RATC / ECI Al Baida, OpenStreetMap / Geofabrik (ODbL).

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
| [docs/ACADEMIC_REPORT.md](docs/ACADEMIC_REPORT.md) | Rapport académique complet en français (25 sections) |
| [docs/PRESENTATION_OUTLINE.md](docs/PRESENTATION_OUTLINE.md) | Plan de soutenance et scénario de démonstration en direct |
| [reports/FINAL_DATASET_VALIDATION.md](reports/FINAL_DATASET_VALIDATION.md) | Validation finale du dataset consolidé v1.1.0 (acceptées / rejetées) |
| [RAPPORT_CORRECTIONS.md](RAPPORT_CORRECTIONS.md) & [CORRECTION_STATUS.csv](CORRECTION_STATUS.csv) | Rapport complet et suivi vérifié des 66 constats d'audit (`AUD-001` à `AUD-066`) |
| [reports/FINAL_RELEASE_AUDIT.md](reports/FINAL_RELEASE_AUDIT.md) | Instantané historique de publication v1.1.0 (remplacé par `RAPPORT_CORRECTIONS.md`) |
| [reports/RECONSTRUCTION_BASELINE_AUDIT.md](reports/RECONSTRUCTION_BASELINE_AUDIT.md) | Audit forensique de référence de l'archive v1.0.0 |
| [reports/RECONSTRUCTION_VALIDATION.md](reports/RECONSTRUCTION_VALIDATION.md) | Résultats des 106 expériences empiriques sur séries officielles |
| [reports/DATASET_COMPARISON.md](reports/DATASET_COMPARISON.md) | Comparaison scientifique archive v1.0.0 vs consolidation |
| [reports/STATISTICAL_SENSITIVITY_ANALYSIS.md](reports/STATISTICAL_SENSITIVITY_ANALYSIS.md) | Sensibilité des corrélations et distributions à la reconstruction |
| [reports/FORECASTING_RELIABILITY_COMPARISON.md](reports/FORECASTING_RELIABILITY_COMPARISON.md) | Comparaison de fiabilité prédictive (v1.0.0 vs consolidé v1.1.0) |
| [reports/FINAL_AUDIT.md](reports/FINAL_AUDIT.md) | Audit final v1.0.0 et résolutions |
| [reports/MODEL_EVALUATION.md](reports/MODEL_EVALUATION.md) | Benchmarks réels des modèles de prévision (v1.1.0) |
| [reports/PERFORMANCE_BENCHMARK.md](reports/PERFORMANCE_BENCHMARK.md) | Mesures réelles de performance et mémoire (`86,7 Mo` pic) |
| [CHANGELOG.md](CHANGELOG.md) & [RELEASE_NOTES_v1.1.0.md](RELEASE_NOTES_v1.1.0.md) | Historique et notes de version `v1.1.0` |

## Contexte académique & licence

Projet académique de Data Engineering, Data Science et Business Intelligence dédié à l'analyse de la mobilité urbaine et territoriale dans la région Casablanca–Settat. Les données géographiques OpenStreetMap sont soumises à la licence **ODbL 1.0** (`© OpenStreetMap contributors`). Le code source est distribué sous licence **MIT** (à usage académique et démonstratif).
