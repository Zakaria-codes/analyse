# Mobility Insights — Casablanca–Settat

![Version](https://img.shields.io/badge/Version-1.2.0-132F3E)
![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-132F3E?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Multipage%208%20Pages-0F766E?logo=streamlit&logoColor=white)
![Tests](https://img.shields.io/badge/Pytest-202%20Passed%20%7C%2088%25%20Cov-2E8B57?logo=pytest&logoColor=white)
![GIS](https://img.shields.io/badge/GIS-OpenStreetMap%20%7C%20WGS84%20%2F%20UTM%2029N-236B8E)
![CI](https://img.shields.io/badge/CI-GitHub%20Actions-1B4154?logo=githubactions&logoColor=white)

Plateforme complète d'**intelligence territoriale**, de **Business Intelligence**, d'**analyse statistique ciblée** et de **prévision chronologique** dédiée à la mobilité urbaine et régionale dans la région **Casablanca–Settat (1960–2026)**.

---

## Contexte régional & objectifs

Première région économique et démographique du Maroc (**9 préfectures et provinces**, `7 688 967` habitants au RGPH 2024, `31,3–32,3 %` du PIB national), **Casablanca–Settat** connaît une transformation majeure de ses mobilités : Tramway (`T1–T4`), Busway (`BW1–BW2`), corridor ferroviaire TNR Casa–Berrechid–Settat, pression autoroutière `A3–A31`, croissance du parc automobile et enjeux de sécurité routière.

**Mobility Insights** consolide **6 724 observations mensuelles** couvrant **16 segments** et **48 variables** référencées sous **18 libellés sources** (voir [SOURCE_REGISTER.csv](SOURCE_REGISTER.csv) et [SOURCE_EVIDENCE_REGISTER.csv](SOURCE_EVIDENCE_REGISTER.csv)) avec une **qualification cellulaire transparente en 9 catégories** (`src/provenance.py`) :
- **420 lignes** étiquetées `Reelle_Officielle` (dont **49 zéros structurels pré-ouverture** avant la mise en service du Tramway/Busway, explicitement exclus des mesures de disponibilité réelle du service) et **42 lignes** `Calculee_Donnees_Reelles` (**6,87 %** brut, **6,14 %** d'observations actives directes/calculées) ;
- **6 262 lignes (93,13 %)** issues de bilans annuels désagrégés (`Mixte_Reelle_Estimee` : 3 252), d'interpolations intercensitaires ou lissages (`Interpolee` : 2 856) ou de modèles calibrés (`Estimee_Modele` : 154) ;
- **18 cellules RGPH 2024** recoupées exactement à l'habitant près auprès du HCP (`7 688 967` hab., `2 021 032` ménages), plus vérification documentaire des jalons d'ouverture (`T1–T4`, `BW1–BW2`, `A31`) et des totaux annuels ONCF/HCP ; les archives mensuelles primaires non publiées en accès ouvert restent honnêtement qualifiées `NON VÉRIFIÉE` / `BLOQUÉ PAR SOURCE EXTERNE`.

La plateforme fournit :
1. Un **pilotage stratégique multimodal** (`Page 01`) strictement aligné sur les filtres actifs (zéro repli silencieux vers `df_full`), avec comptage réel des réseaux en service selon les dates d'ouverture (`Busway + 2021 = 0 réseau en service`) et comparaison de saturation sur fenêtre commune calculée dynamiquement.
2. Une **cartographie SIG interactive vérifiée** (`Page 02` : 12 couches OpenStreetMap, 9 provinces, 220 points/quais OSM, 1 924,7 km de voies aller-retour, projections métriques `EPSG:32629`, tampons euclidiens 400–800 m et **mode vectoriel local 100 % hors ligne**).
3. Un **moteur statistique rigoureux** (`Page 06`, 4 modules directs à **chargement paresseux à la demande**) : distributions & sensibilité à la reconstruction (avec garde-fous de suffisance d'échantillon), tendances/STL/ruptures, corrélations appariées exactes (brut + $\Delta_1$ + centré intra-territoire + FDR) et tests d'hypothèses/régressions chronologiques.
4. Un **moteur de prévision chronologique sans fuite** (`Page 07`) exposant dans l'interface **6 modèles statistiques mensuels / 5 annuels** sur **7 séries cibles** (sur les 10 modèles / 13 cibles du moteur `src/forecasting/`), avec **validation rolling-origin indépendante par horizon** (`3, 6, 12, 24, 60` mois ; `1, 2, 3, 5` ans), **séparation stricte modèles fixes vs procédure automatique**, **calibration conforme pré-test des intervalles** et **qualification dynamique en 6 statuts** synchronisée en direct sur le modèle consulté.
5. Un **double export CSV traçable** (`Page 08`) distinguant l'**Export brut** (48 colonnes originales préservées + téléchargement exact de `mobilite_casa_settat_final.csv`) et l'**Export analytique** (valeurs originales traçables + 515 taux d'urbanisation réconciliés + `Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct`, `Base_Variation_Recalculee`, provenance et méthode effective).

---

## Aperçu visuel de l'application (captures réelles `1440 × 900`)

| Synthèse & Recommandations (Page 01) | Cartographie territoriale SIG (Page 02) | Prévisions & scénarios (Page 07 — IPC Transport) |
| --- | --- | --- |
| ![Synthèse et recommandations](docs/screenshots/desktop_01_tableau-de-bord.png) | ![Cartographie SIG](docs/screenshots/desktop_02_cartographie-territoriale.png) | ![Prévisions et scénarios](docs/screenshots/desktop_07_previsions-mobilite.png) |

L'ensemble des 16 captures desktop (`1440 × 900`) et mobile (`390 × 844`) des 8 pages est disponible dans `docs/screenshots/`.

---

## Architecture applicative (8 pages fonctionnelles · 4 catégories)

```mermaid
flowchart LR
    CSV["mobilite_casa_settat_final.csv<br/>(6 724 × 48 · 1960–2026)"] --> DL["src/derived_layer.py<br/>+ src/provenance.py"]
    DL --> DC["ui/data_context.py<br/>(@st.cache_data)"]
    GEO["data/geographic/<br/>(12 GeoJSON OSM + Mapping)"] --> GL["src/geo_loader.py<br/>(@st.cache_data SHA-256)"]
    DC --> APP["app.py<br/>(st.navigation · 8 pages)"]
    GL --> P02["02 — Cartographie SIG"]
    APP --> P01["01 — Synthèse & décisions"]
    APP --> P02
    APP --> MOB["03 Réseaux · 04 Sécurité · 05 Démo/Éco"]
    APP --> P06["06 — Analyse statistique<br/>(4 modules paresseux)"]
    APP --> P07["07 — Prévisions & scénarios<br/>(6 statuts dynamiques)"]
    APP --> P08["08 — Données, qualité & sources<br/>(Exports brut/analytique + preuves)"]
```

### Plan de navigation (4 catégories · 8 pages — 100 % visible sans repli)

| Catégorie | Page | Route | Filtres |
| --- | --- | --- | --- |
| **PILOTAGE & DÉCISION** | `01 — Synthèse & Recommandations` | `/` (`tableau-de-bord`, défaut) | Globaux (sidebar) |
| **PILOTAGE & DÉCISION** | `02 — Cartographie territoriale (SIG)` | `/cartographie-territoriale` | Locaux SIG |
| **ANALYSE DES MOBILITÉS** | `03 — Réseaux de transport` | `/reseaux-transport` | Globaux (sidebar) |
| **ANALYSE DES MOBILITÉS** | `04 — Motorisation, routes & sécurité` | `/parc-routes-securite` | Globaux (sidebar) |
| **ANALYSE DES MOBILITÉS** | `05 — Contexte démographique & économique` | `/contexte-demographique-economique` | Globaux (sidebar) |
| **DATA SCIENCE & PRÉVISION** | `06 — Analyse statistique ciblée` | `/analyse-statistique` | Locaux statistiques |
| **DATA SCIENCE & PRÉVISION** | `07 — Prévisions et scénarios` | `/previsions-mobilite` | Locaux prévision |
| **DONNÉES & MÉTHODOLOGIE** | `08 — Données, qualité & sources` | `/donnees-methodologie` | Globaux (sidebar) |

---

## Stack technique & installation locale

- **Interface & Visualisation** : Python **3.11 / 3.12**, Streamlit (`st.navigation`, `st.Page`), Plotly, Folium, CSS responsive (`1920` à `360 px`).
- **Data Engineering, Statistiques & Prévision** : Pandas, NumPy, SciPy, Statsmodels, GeoPandas, Shapely, PyProj (`EPSG:4326` / `EPSG:32629`).
- **Qualité & Reproductibilité** : Pytest (`tests/`), Ruff (`pyproject.toml` aligné CI), `constraints-py312.txt`, GitHub Actions (`.github/workflows/ci.yml`), déploiement natif **Streamlit Community Cloud** (sans Docker).

### Windows (PowerShell)
```powershell
git clone https://github.com/Zakaria-codes/analyse.git
cd analyse
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m streamlit run app.py
```

### Installation reproductible figée (Python 3.12)
```powershell
pip install -r requirements.txt -c constraints-py312.txt
```

### Tests automatisés & qualité logicielle

```bash
python -m ruff check .
python -m pip check
python -m pytest tests/ -v --cov=src --cov=ui --cov=pages --cov-report=term-missing
```

Résultats mesurés sur environnement propre Python 3.12.10 (`Streamlit 1.69.0`) :
- **Pytest** : **202 passed, 0 failed, 0 skipped** — couverture combinée `src/ui/pages` **88,27 %** (`88 %` arrondi, détails dans [reports/validation/CORRECTION_STATISTIQUES_EXTREMES.md](reports/validation/CORRECTION_STATISTIQUES_EXTREMES.md), [reports/audits/AUDIT_PREVISIONS_APRES_CORRECTION.md](reports/audits/AUDIT_PREVISIONS_APRES_CORRECTION.md), [reports/validation/CORRECTION_PROVENANCE.md](reports/validation/CORRECTION_PROVENANCE.md), [reports/validation/CORRECTION_RGPH_PROVENANCE.md](reports/validation/CORRECTION_RGPH_PROVENANCE.md) et [reports/audits/AUDIT_FINAL.md](reports/audits/AUDIT_FINAL.md)).
- **Ruff** : **0 erreur** sur la règle unifiée `E9,F63,F7,F82,F841,F401,B023`.
- **Intégrité CSV brut** : `mobilite_casa_settat_final.csv` strictement intact (`6 724 × 48`, SHA-256 LF `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`).
- **Navigation Playwright Chromium** : **8/8 pages** validées en desktop `1440 × 900` et mobile `390 × 844`, **7/7 viewports** (`1920` à `360 px`) à **0 px de débordement**, téléchargements CSV réels conformes (**10/10**, incluant cohérence UI ↔ Export RGPH 2024) et mode SIG hors ligne opérationnel.

---

## Limites scientifiques assumées

1. **Part élevée de séries reconstruites (`93,13 %`)** : aucun lissage mathématique ne transforme une désagrégation annuelle en mesure mensuelle directe. Seules les **18 cellules brutes RGPH 2024** (+ **9 populations urbaines** intégrées en couche dérivée uniquement, référentiel SHA-256 dans [data/primary_sources/hcp/rgph_2024_manifest.json](data/primary_sources/hcp/rgph_2024_manifest.json)) et les jalons/totaux documentés dans [SOURCE_EVIDENCE_REGISTER.csv](SOURCE_EVIDENCE_REGISTER.csv) disposent de preuves externes vérifiées ; les séries mensuelles opérateurs non publiées restent `BLOQUÉ PAR SOURCE EXTERNE`.
2. **Pouvoir prédictif modeste hors échantillon** : sur le protocole rolling-origin multi-horizons (`364` configurations dans [reports/benchmarks/BENCHMARK_PREVISIONS_PAR_HORIZON.csv](reports/benchmarks/BENCHMARK_PREVISIONS_PAR_HORIZON.csv)), seules **2 configurations** obtiennent `Prévision évaluée avec réserves` (`Lissage exponentiel SES` fixe à `H = 3` mois sur IPC Transport `0,996` et IPC Carburants `0,998`). Dès `H ≥ 6` mois, le Naïf reste le meilleur benchmark (contre-épreuve 4 fenêtres IPC Transport : `0,967` à 3m, `1,152` à 6m, `1,252` à 12m). Aucune série annuelle (`YS`) n'est qualifiée ; les séries reconstruites restent en **Scénario rétrospectif conditionnel**.
3. **Incertitude de reconstruction calibrée sur `20,49 %`** des cellules reconstruites (`2 847 / 13 894`) ; les autres portent explicitement la mention `Indisponible (non calibrable)`.
4. **Limites SIG** : géométries OpenStreetMap reflétant l'état 2026 (non historiques), comptage OSM par points/quais et linéaires aller-retour distingué du linéaire commercial, et tampons 400–800 m euclidiens (à vol d'oiseau en UTM 29N, non isochrones piétonnes).

---

## Documentation & livrables de référence

| Document | Contenu |
| --- | --- |
| [reports/audits/AUDIT_FINAL.md](reports/audits/AUDIT_FINAL.md) & [reports/audits/RAPPORT_CORRECTIONS.md](reports/audits/RAPPORT_CORRECTIONS.md) | Audit indépendant avant/après (/100) et bilan détaillé de toutes les corrections |
| [reports/audits/AUDIT_CORRECTIONS_TRACKER.csv](reports/audits/AUDIT_CORRECTIONS_TRACKER.csv) & [SOURCE_EVIDENCE_REGISTER.csv](SOURCE_EVIDENCE_REGISTER.csv) | Suivi complet P0–P2 et registre des preuves documentaires externes |
| [reports/validation/CORRECTION_STATISTIQUES_EXTREMES.md](reports/validation/CORRECTION_STATISTIQUES_EXTREMES.md) & [reports/validation/VALIDATION_STATISTIQUES_EXTREMES.csv](reports/validation/VALIDATION_STATISTIQUES_EXTREMES.csv) | Correction des extrêmes globaux (min/max) et anomalies Tukey (`29/29 CONFORME`) |
| [reports/validation/CORRECTION_PROVENANCE.md](reports/validation/CORRECTION_PROVENANCE.md) & [reports/validation/CORRECTION_RGPH_PROVENANCE.md](reports/validation/CORRECTION_RGPH_PROVENANCE.md) | Correction des 227 zéros structurels et gouvernance primaire RGPH 2024 ([RGPH_VERIFICATION_RESULTS.csv](reports/validation/RGPH_VERIFICATION_RESULTS.csv)) |
| [reports/validation/VALIDATION_KPI.csv](reports/validation/VALIDATION_KPI.csv) & [reports/validation/VALIDATION_EXPORTS.csv](reports/validation/VALIDATION_EXPORTS.csv) | Validation des 17 invariants KPI et des 10 contrôles d'exports bruts/analytiques |
| [reports/audits/AUDIT_PREVISIONS_APRES_CORRECTION.md](reports/audits/AUDIT_PREVISIONS_APRES_CORRECTION.md) & [docs/METHODOLOGIE_PREVISIONS.md](docs/METHODOLOGIE_PREVISIONS.md) | Audit complet du moteur de prévision après correction et méthodologie rolling-origin / conforme |
| [reports/benchmarks/BENCHMARK_PREVISIONS_PAR_HORIZON.csv](reports/benchmarks/BENCHMARK_PREVISIONS_PAR_HORIZON.csv) & [reports/benchmarks/BENCHMARK_PREVISIONS_PAR_MODELE.csv](reports/benchmarks/BENCHMARK_PREVISIONS_PAR_MODELE.csv) | Benchmarks multi-horizons (`364` configs) et par modèle fixe vs auto (`360` configs) |
| [reports/benchmarks/BACKTEST_MULTI_PERIODES.csv](reports/benchmarks/BACKTEST_MULTI_PERIODES.csv) & [reports/validation/VALIDATION_INTERVALLES.csv](reports/validation/VALIDATION_INTERVALLES.csv) | Détail des `1 281` fenêtres de backtesting et validation empirique des intervalles (`360` configs) |
| [reports/benchmarks/BENCHMARK_PREVISIONS.csv](reports/benchmarks/BENCHMARK_PREVISIONS.csv) & [reports/validation/VALIDATION_SCIENTIFIQUE.md](reports/validation/VALIDATION_SCIENTIFIQUE.md) | Banc prédictif historique, corrélations appariées et reconstruction isolée |
| [reports/benchmarks/PERFORMANCE_AVANT_APRES.md](reports/benchmarks/PERFORMANCE_AVANT_APRES.md) & [docs/INVENTAIRE_APP.md](docs/INVENTAIRE_APP.md) | Benchmarks latence/mémoire/responsive (7 viewports) et inventaire 8 pages |
| [reports/maintenance/PROJECT_CLEANUP_REPORT.md](reports/maintenance/PROJECT_CLEANUP_REPORT.md) & [docs/CONTRACT.md](docs/CONTRACT.md) | Bilan du nettoyage architectural et contrat d'interface backend |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) & [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Architecture technique modulaire et guide utilisateur des 8 pages |
| [docs/DATASET_DOCUMENTATION.md](docs/DATASET_DOCUMENTATION.md) & [KPI_DICTIONARY.md](KPI_DICTIONARY.md) | Schéma du dataset, 9 niveaux de provenance cellulaire et règles d'agrégation |
| [docs/STATISTICAL_METHODOLOGY.md](docs/STATISTICAL_METHODOLOGY.md) & [docs/FORECASTING_METHODOLOGY.md](docs/FORECASTING_METHODOLOGY.md) | Méthodologie statistique (corrélations/sensibilité) et prévision 6 statuts |
| [docs/GIS_METHODOLOGY.md](docs/GIS_METHODOLOGY.md) & [docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md](docs/HISTORICAL_RECONSTRUCTION_METHODOLOGY.md) | Méthodologie SIG (UTM 29N, hors ligne) et reconstruction historique (112 essais) |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) & [docs/ACADEMIC_REPORT.md](docs/ACADEMIC_REPORT.md) | Installation propre, Streamlit Cloud, CI et rapport académique de soutenance |
| [CHANGELOG.md](CHANGELOG.md) & [reports/archive/README.md](reports/archive/README.md) | Historique SemVer et archives figées des audits antérieurs |

## Contexte académique & licence

Projet académique de Data Engineering, Data Science et Business Intelligence dédié à la mobilité dans la région Casablanca–Settat (`v1.2.0`, [pyproject.toml](pyproject.toml)). Couches géographiques OpenStreetMap sous licence **ODbL 1.0** (`© OpenStreetMap contributors`). Code source distribué sous licence **MIT** ([LICENSE](LICENSE)).
