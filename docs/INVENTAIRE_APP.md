# INVENTAIRE DE L'APPLICATION STREAMLIT — Mobility Insights Casablanca–Settat (`v1.2.0`)

> **Périmètre vérifié** : inventaire complet de l'application déployée (`app.py`, `ui/navigation.py::ACTIVE_PAGES` — **8 pages actives** réparties en **4 catégories**, 100 % visibles au-dessus du pli sans repli « View more »).
>
> **Protocole d'observation réelle (reproductible)** :
> - Environnement virtuel propre Python `3.12.10` installé depuis `requirements.txt` (`constraints-py312.txt`, `Streamlit 1.69.0`, `Pandas 3.1.2`, `NumPy 2.5.5`, `SciPy 1.18.1`, `Statsmodels 0.15.0`, `Plotly 6.9.0`, `Folium 0.20.0`, `GeoPandas 1.2.1`).
> - **Playwright Chromium E2E** exécuté sur **8/8 pages** en Desktop `1440×900` et Mobile `390×844`, plus **7/7 viewports responsives** (`1920×1080`, `1440×900`, `1366×768`, `1024×768`, `768×1024`, `390×844`, `360×800`) : **0 exception, 0 erreur JS, 0 px de débordement horizontal**.
> - **Exports CSV téléchargés réellement dans Chromium** vérifiés (`VALIDATION_EXPORTS.csv` : **7/7 CONFORME**).
> - **Mode SIG hors ligne** vérifié avec blocage des serveurs de tuiles externes (**0 exception, 0 erreur JS**) + carte vectorielle locale Plotly 100 % hors ligne.
> - **Table CSV synchronisée** : [INVENTAIRE_APP.csv](INVENTAIRE_APP.csv).

---

## 1. Architecture actuelle (8 pages · 4 catégories)

| Code | Catégorie | Titre de page | Libellé navigation | Script | Route URL | Filtres | Défaut |
| :---: | --- | --- | --- | --- | --- | --- | :---: |
| `01` | PILOTAGE & DÉCISION | `01 — Synthèse & Recommandations` | `01 — Synthèse & décisions` | `pages/strategic_dashboard.py` | `/` (`tableau-de-bord`) | Globaux (stricts) | Oui |
| `02` | PILOTAGE & DÉCISION | `02 — Cartographie territoriale (SIG)` | `02 — Cartographie SIG` | `pages/territorial_analysis.py` | `/cartographie-territoriale` | Locaux SIG | Non |
| `03` | ANALYSE DES MOBILITÉS | `03 — Réseaux de transport` | `03 — Réseaux de transport` | `pages/temporal_dynamics.py` | `/reseaux-transport` | Globaux | Non |
| `04` | ANALYSE DES MOBILITÉS | `04 — Motorisation, routes & sécurité` | `04 — Parc, routes & sécurité` | `pages/road_safety.py` | `/parc-routes-securite` | Globaux | Non |
| `05` | ANALYSE DES MOBILITÉS | `05 — Contexte démographique & économique` | `05 — Démographie & économie` | `pages/economic_context.py` | `/contexte-demographique-economique` | Globaux | Non |
| `06` | DATA SCIENCE & PRÉVISION | `06 — Analyse statistique ciblée` | `06 — Analyse statistique` | `pages/statistical_intelligence.py` | `/analyse-statistique` | Locaux stats | Non |
| `07` | DATA SCIENCE & PRÉVISION | `07 — Prévisions et scénarios` | `07 — Prévisions & scénarios` | `pages/forecasting.py` | `/previsions-mobilite` | Locaux prévision | Non |
| `08` | DONNÉES & MÉTHODOLOGIE | `08 — Données, qualité & sources` | `08 — Données & sources` | `pages/data_explorer.py` | `/donnees-methodologie` | Globaux | Non |

---

## 2. Détail fonctionnel des composants par page

### Page `01 — Synthèse & Recommandations` (`pages/strategic_dashboard.py`)
- **4 KPI exécutifs** strictement filtrés : *Réseaux régionaux en service* (selon dates d'ouverture `src/provenance.py`, `Busway + 2021 = 0`), *Tramway Casablanca 2025* (`85,8 M voy./an`), *Saturation max comparée* (fenêtre commune calculée dynamiquement : `22`, `12` ou `1` mois), *Part directe & calculée (actives)* (excluant les 49 zéros pré-ouverture).
- **2 graphiques phares** : trajectoire Base 100 annuelle + saturation comparée sur fenêtre commune dynamique.
- **Recommandations prioritaires & constats statistiques** : strictement alignés sur `filtered_df` (zéro repli silencieux vers `df_full`), avec export CSV filtré. Une comparaison régionale complète optionnelle est isolée dans un panneau distinct avec export séparé (`constats_reference_regionale_hors_filtres.csv`).
- **Expander** : 17 jalons d'infrastructure vérifiés.

### Page `02 — Cartographie territoriale (SIG)` (`pages/territorial_analysis.py` + `src/section_09_territorial.py`)
- **Onglet 1 — Carte interactive & Territoires** : 4 KPIs OSM (`9/9` territoires, `220` points/quais OSM, `14` axes en 2024, `1 858,9 km` voies aller-retour), 7 modes cartographiques, **5 fonds de carte** (4 Folium en ligne protégés par garde JS `tileerror` + **`Fond vectoriel local (hors ligne)`** en Plotly local WGS84), filtre temporel par dates d'ouverture vérifiées, fiche territoire et classement Plotly.
- **Onglet 2 — Analyse spatiale & Accessibilité** : métriques de densité projetées en `EPSG:32629` (UTM 29N), distinction explicite points/quais vs stations commerciales et voies aller-retour vs linéaire commercial, tampons euclidiens `400 / 500 / 800 m` à vol d'oiseau.

### Page `03 — Réseaux de transport` (`pages/temporal_dynamics.py`)
- Sélecteur de granularité (`Mensuel` / `Annuel`), exclusion par défaut de `TCSP_Casa_Combine` et des benchmarks nationaux.
- **4 onglets** : *Fréquentation & Indice Base 100* (voyageurs TC strictement séparés du TMJA routier), *Saturation & Temps de parcours*, *Comparatif multimodal* (fenêtre commune), *Offre, Flotte & Tarifs* + export CSV.

### Page `04 — Motorisation, routes & sécurité` (`pages/road_safety.py`)
- **3 onglets** : *Parc & Immatriculations (1965–2023)*, *Sécurité routière (2007–2020, vrais zéros conservés, lacune 2018–2019 non reliée)*, *Routes classées (2017–2024)* avec bandeaux explicites de couverture temporelle.

### Page `05 — Contexte démographique & économique` (`pages/economic_context.py`)
- **2 onglets** : *Démographie RGPH (1960–2024, rupture administrative 2014 annotée, taux d'urbanisation dérivé)* et *IPC Transport, Carburants & Indicateurs macroéconomiques* (déduplication annuelle stricte sur PIB `%`, chômage et activité).

### Page `06 — Analyse statistique ciblée` (`pages/statistical_intelligence.py` + `src/statistical_dashboard.py`)
- **Chargement paresseux à la demande** via sélecteur radio des **4 modules directs** (**2 graphiques Plotly** au 1er rendu contre 16 auparavant, −87,5 % ; ECDF/quantiles opt-in) :
  1. *Profil, Distributions & Fiabilité* : KPIs, histogramme+KDE, boxplot/violin avec libellés `MODE_NAMES` (zéro code interne brut), sensibilité 3 modes avec critères de suffisance (Tramway → *Comparaison non concluante*), Moving Block Bootstrap.
  2. *Tendances, Ruptures & Saisonnalité* : CAGR, ruptures MAD, STL, heatmap Année×Mois, officiel vs reconstruit, ADF/KPSS, ACF/PACF.
  3. *Corrélations (Brut vs Δ1)* : alignement apparié strict (`Immatriculations ↔ Accidents` → `2016, 2017 et 2020`), triple lecture (brut, $\Delta_1$, centré intra-territoire), FDR Benjamini–Hochberg, partielle, lags.
  4. *Tests d'hypothèses & Régression* : Shapiro–Wilk, Levene, Student/Welch, Mann–Whitney, ANOVA/Kruskal, Khi-deux, OLS/Polynomiale/Robuste/Ridge/Lasso à split chronologique.

### Page `07 — Prévisions et scénarios` (`pages/forecasting.py` + `src/forecasting/`)
- **Interface épurée** : **7 séries cibles** actuelles, **6 modèles MS / 5 modèles YS** statistiques éprouvés (sur 10 modèles / 13 séries dans le moteur `src/forecasting/`).
- **3 onglets** :
  1. *Prévision & Projection 2030* : sélecteur du modèle affiché mettant à jour dynamiquement le bandeau de **qualification en 6 statuts**, fraîcheur vs date de consultation, graphique historique + validation + test + projection avec IC heuristiques 80/95 %, projection annuelle 2030 conditionnelle.
  2. *Benchmark & Backtesting* : tableau comparatif (`MAE`, `RMSE`, `MASE`, `sMAPE`, `Biais`, `Ratio MAE vs Naïf`, `Ratio vs Naïf sais.`, `PICP 80/95 %`), backtesting rolling-origin et **contre-épreuve multi-périodes 4 fenêtres IPC**.
  3. *Fiabilité, Sensibilité & Limites* : sensibilité aux 3 modes de fiabilité (opt-in) et synthèse méthodologique.

### Page `08 — Données, qualité & sources` (`pages/data_explorer.py`)
- **4 onglets** :
  1. *Explorateur & Export CSV* : sélecteur **Export analytique (55 col. incluant variations recalculées, urbanisation corrigée, provenance & méthode effective)** vs **Export brut filtré (48 col. originales)** + bouton de téléchargement direct du CSV brut immuable `mobilite_casa_settat_final.csv` (UTF-8 BOM).
  2. *Qualité & Reconstruction* : ventilation de la provenance en 9 catégories, zéros pré-ouverture séparés, validation empirique (112 essais) et journaux de reconstruction/couche dérivée.
  3. *Méthodologie & Sources* : registre des 18 sources (`SOURCE_REGISTER.csv`), **registre des preuves documentaires (`SOURCE_EVIDENCE_REGISTER.csv`)**, validation des 12 couches SIG et registre des 22 indicateurs.
  4. *À propos du projet* : présentation concise du périmètre, licences (MIT / ODbL) et cadre académique.
