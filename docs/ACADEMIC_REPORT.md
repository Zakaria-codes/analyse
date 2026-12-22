# Rapport Académique — Mobility Insights : Casablanca–Settat (v1.1.0)

**Plateforme décisionnelle d'intelligence territoriale, d'analyse statistique avancée, de reconstruction historique validée et de prévision de la mobilité urbaine (1960–2026)**

---

## 1. Introduction générale

La région **Casablanca–Settat** concentre le premier pôle démographique et économique du Maroc (`7,69 millions` d'habitants au RGPH 2024, environ `31,3–32,3 %` du PIB national). Face à la croissance rapide de la demande de déplacements et aux investissements structurants en transports collectifs en site propre (Tramway T1–T4, Busway BW1–BW2, corridor ferroviaire TNR, axes autoroutiers A3–A31), le pilotage public exige des outils capables de croiser l'analyse descriptive (BI), la cartographie territoriale (SIG), l'inférence statistique rigoureuse et la modélisation prédictive. **Mobility Insights — Casablanca–Settat (v1.1.0)** répond à ce besoin sous la forme d'une plateforme web Python/Streamlit native de **14 pages analytiques** reposant sur un jeu de données historique consolidé unique (`6 724 × 48`).

## 2. Contexte et problématique

Les données publiques de mobilité disponibles dans la région sont dispersées entre de multiples institutions (HCP, Casa Transports, ONCF, ADM, MEE/DGR, NARSA, Gendarmerie Royale, M'dina Bus, Cour des Comptes), publiées à des fréquences hétérogènes (mensuelle pour l'IPC, annuelle pour les bilans d'exploitation, décennale pour le RGPH) et à des échelles géographiques imbriquées (ville, préfecture, province, corridor, région, national). Cette hétérogénéité expose toute analyse naïve à quatre biais majeurs : double comptage multimodal (`TCSP = Tramway + Busway`), mélange des benchmarks nationaux et régionaux, agrégation erronée de stocks et de flux, et surestimation de la fiabilité statistique des séries mensuelles reconstruites.

## 3. Objectifs du projet

1. Consolider en un **jeu de données unique faisant foi** (`mobilite_casa_settat_final.csv`, 48 colonnes) 66 années d'indicateurs multimodaux, démographiques, économiques et de sécurité routière.
2. Valider empiriquement les méthodes de reconstruction historique sur les observations officielles disponibles et documenter la provenance et l'incertitude cellule par cellule.
3. Intégrer quatre piliers analytiques au sein d'une interface multipage moderne : **Business Intelligence**, **Intelligence Territoriale (SIG)**, **Analyse Statistique Avancée** et **Modélisation Prédictive**.
4. Garantir la reproductibilité intégrale (tests automatisés, CLI hors-ligne, déploiement natif sans Docker).

## 4. Présentation de Casablanca–Settat

La région regroupe **9 préfectures et provinces** : préfectures de **Casablanca** (`3 218 036` hab. en 2024, en légère déconcentration depuis `3 359 818` en 2014) et **Mohammedia** (`514 057` hab.), et provinces de **Nouaceur** (`672 324` hab., forte croissance périurbaine), **Médiouna** (`345 787`), **Berrechid** (`640 657`), **Settat** (`652 292`), **Benslimane** (`279 517`), **El Jadida** (`914 367`) et **Sidi Bennour** (`451 930`). L'infrastructure structurante articule le réseau TCSP casablancais (`T1–T4`, `BW1–BW2`), le corridor ferroviaire Casa–Berrechid–Settat (TNR) et les axes autoroutiers A3–A31.

## 5. Collecte des données

Le jeu de données rassemble **18 sources institutionnelles officielles** couvrant la période `1960-01` à `2026-08` (HCP RGPH & IPC Base 2017, Casa Transports / RATP Dev, ONCF / AMMC, ADM, NARSA / METL / DRET, MEE / DGR Recensement circulation & Postes permanents, MTL, Gendarmerie Royale, Wilaya, RATC, M'dina Bus, Casabus Alsa, Cour des Comptes). Les couches géographiques vectorielles proviennent d'OpenStreetMap / Geofabrik (`© OpenStreetMap contributors`, licence ODbL 1.0) et ont été validées en WGS84 (`EPSG:4326`).

## 6. Construction du dataset historique

La table consolidée compte **6 724 observations mensuelles** × **48 variables** réparties en **16 segments analytiques** et **33 zones géographiques** normalisées via `data/geographic/territory_mapping.csv`. Un registre centralisé (`src/indicator_registry.py`) classe chaque indicateur par unité, nature (`flux`, `stock`, `taux`, `indice`), règle d'agrégation valide (`sum`, `last`, `mean`), segments natifs et dépendances mécaniques.

## 7. Audit et qualité des données

L'audit forensique de la version originale v1.0.0 (`SHA-256 : 319a51493e65956644e8a98e065da75d8efdc348588f48228b879bac3202ca46`) a révélé :
- **462 observations officielles ou calculées sur réel (`6,87 %`)** contre **6 262 observations reconstruites (`93,13 %`)** (`Mixte_Reelle_Estimee` : 48,36 % ; `Interpolee` : 42,47 % ; `Estimee_Modele` : 2,29 %).
- **1 490 valeurs décimales interdites** sur les 4 colonnes de comptage de `Securite_Routiere` et **91 sommes annuelles non entières**, plus un écart régional/provincial de `0,40`.
- Des **discontinuités artificielles décembre → janvier** (*step problem*) atteignant `41,66 %` sur `Bus_Casa` (`4,96×` la variation intra-annuelle) et `34,23 %` sur `Trafic_Routier_Postes_Permanents` (`2,41×`).
- Un écart comptable jusqu'à **520 voyageurs/mois** en 2025 entre `TCSP_Casa_Combine` et `Tramway_Casa + Busway_Casa`.
- Une **anomalie d'intitulé sur `PIB_Regional_MDH`**, dont les valeurs (`31,3–32,3`) correspondent à une **part (%) du PIB national** et non à des millions de dirhams ; aucune valeur en MDH n'a été fabriquée en l'absence de comptes régionaux officiels complets.

## 8. Reconstruction historique

Le package modulaire `src/reconstruction/` (12 modules) distingue les méthodes selon la sémantique de chaque indicateur :
- **Interpolation & espace d'états (`interpolation.py`)** : linéaire, log-linéaire, PCHIP, Log-PCHIP, paliers discrets (`stepwise`), interpolation saisonnière (moyenne mobile centrée 2×12) et **lisseur d'espace d'états Kalman Rauch–Tung–Striebel (RTS)**.
- **Désagrégation temporelle (`temporal_disaggregation.py`)** : référence uniforme pondérée jours calendaires, proportionnelle (pro-rata), **Denton–Cholette proportionnel et additif (1971/1984)** par système KKT exact, et **Chow–Lin (1971) GLS AR(1)**.
- Les indicateurs discrets ou constants (`Tarif_Moyen_MAD`, `Temps_Trajet_Moyen_Min`, `Frequence_Passage_Heure`, `Recettes_Transport_MDH`, stocks d'infrastructure) sont strictement préservés sans variance artificielle.

## 9. Validation scientifique des méthodes

Un banc automatisé de **106 expériences reproductibles (`seed = 42`)** a été exécuté exclusivement sur les **5 familles d'observations officielles vérifiées** (`reports/RECONSTRUCTION_VALIDATION.md`) :

| Famille (Banc officiel) | Protocole | Référence → Retenue | sMAPE | Gain relatif |
| --- | --- | --- | --- | --- |
| **Demande TC (`Bus_Casa`, 72 mois officiels)** | Masquage lacunes (1m, 3m, 6m, 12m) | Linéaire → **Kalman RTS saisonnier** | 8,54 % → **5,39 %** | **+37,0 %** |
| **Trafic routier (`Postes Permanents`, 42 mois réels)** | Désagrégation TMJA (24 mois) | Pro-rata OOS → **Denton–Cholette neutre** | 17,42 % → **11,13 %** | **+36,1 %** |
| **Trafic routier (`Postes Permanents`, 2021–2022)** | Masquage lacunes (1m, 3m, 6m) | Sais. (11,08 %) / Lin. (7,17 %) → **PCHIP** | 7,17 % → **6,95 %** | **+3,0 %** (+37,3 % vs sais.) |
| **Sécurité routière (`Grand Casa`, 36 mois officiels)** | Désagrégation Accidents & Décès | Pro-rata 2007 → **Denton–Cholette neutre + Hamilton** | 23,10 % → **16,76 %** | **+27,4 %** |
| **Sécurité routière (`Grand Casa`, 2012–2013)** | Masquage lacunes (1m, 3m, 6m) | Linéaire → **Kalman RTS + entier** | 26,46 % → **25,45 %** | **+3,8 %** |
| **Démographie (`RGPH`, 10 holdouts intérieurs)** | Leave-One-Interior-Census-Out | PCHIP → **Linéaire intercensitaire** | 11,97 % → **9,08 %** | **+24,2 %** |
| **Indices économiques (`IPC Transport Casa`, n=116)** | Désagrégation (aux = `IPC_Carburants`) | Pro-rata/Uniforme → **Chow–Lin** | 1,71 % → **0,61 %** | **+64,3 %** *(IPC non modifié : 100 % officiel)* |

## 10. Réconciliation des observations

La consolidation sélective v1.1.0 (`SHA-256 : af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706`) **accepte uniquement** les 5 groupes directement validés ou comptablement exacts (**3 799 cellules primaires** + **4 071 KPI dépendants recalculés**, soit **7 870 entrées** au journal) et **rejette explicitement** les transferts non validés (`Tramway 2013–2024`, `Autoroute_A3_A31`, `ADM`, `ONCF National`, éliminant les `209` modifications non validées de `Taux_Saturation_Pct`). En complément, une couche analytique dérivée réversible (`data/derived/`, v1.2.0) recalcule les `515` taux d'urbanisation interpolés incohérents sans modifier le CSV brut. Résultats vérifiés (`reports/archive/FINAL_DATASET_VALIDATION.md`, `reports/archive/RAPPORT_CORRECTIONS.md`) :
- **462 / 462 observations officielles** préservées bit-à-bit ; authenticité strictement inchangée à **6,87 %**.
- Comptages décimaux interdits : **1 490 → 0** ; sommes annuelles non entières : **91 → 0** ; écart régional/provincial sécurité routière : **0,40 → 0,00** ; écart mensuel max TCSP 2025 : **520 → 0 voyageur**.
- Saut artificiel décembre→janvier : `Bus_Casa` **41,66 % → 9,46 %** (`4,96× → 1,09×`), `Postes Permanents` **34,23 % → 16,49 %** (`2,41× → 1,21×`, CAGR identique `−3,65 %`).

## 11. Quantification de l'incertitude

Les métadonnées de provenance au niveau cellule (`data/reconstruction/reconstruction_metadata.csv`, **15 929 entrées** uniques) distinguent l'authenticité au niveau ligne (`Statut_Donnee`) de la fiabilité par indicateur. Aucune borne arbitraire (±10 % / ±20 %) n'est assignée : **3 615 cellules reconstruites** disposent d'intervalles à 80 % calibrés exclusivement sur les résidus empiriques de validation (Moving-Block Bootstrap $b = 3$) ou sur l'écart-type a posteriori Kalman RTS ; les autres sont marquées *Indisponible (non calibrable)*.

## 12. Architecture technique

L'application repose sur une architecture Python/Streamlit native (sans Docker) organisée autour d'un point d'entrée unique (`app.py`, `st.navigation` + `st.Page` sur **14 pages exactes**), un chargeur centralisé unique (`ui/data_context.py`), un design system partagé (`ui/theme.py`, `ui/components.py`, `ui/chart_theme.py`, `assets/styles.css`) et quatre packages métier : `src/geo_*` (SIG), `src/statistical_*` (statistiques), `src/forecasting/` (prévisions) et `src/reconstruction/` (audit, validation, réconciliation, incertitude), complétés par `src/derived_layer.py` (couche analytique dérivée). Les mesures réelles (`reports/archive/PERFORMANCE_BENCHMARK.md`) confirment un pic mémoire Python de **86,7 Mo** et `12,61 Mo` d'assets embarqués, compatibles avec Streamlit Community Cloud.

## 13. Business Intelligence

Les pages `01` et `03` à `07` offrent une lecture exécutive et thématique complète : tableau de bord stratégique, dynamique temporelle mensuelle/annuelle, comparaison des performances modales sans double comptage, trajectoires historiques multi-décennies, parc automobile/réseau routier/sécurité routière, et cadrage démographique et économique. Des filtres globaux partagés via `st.session_state` (période, famille, segment, zone, statut) assurent la cohérence transversale.

![Tableau de bord stratégique v1.1.0](../assets/images/page01_dashboard_v110.png)

## 14. Intelligence territoriale et GIS

La Page `02 — Cartographie territoriale` (`src/geo_*.py`) intègre **12 couches vectorielles GeoJSON vérifiées** couvrant les **9 provinces/préfectures**, `15` itinéraires structurants (`T1–T4`, `BW1–BW2`, corridor ferroviaire, autoroutes A3–A31, routes principales) et `220` points d'arrêt/gares OSM (`1 924,7 km` cartographiés). Elle propose 7 modes cartographiques Folium, des filtres temporels à la granularité mois/année (`YYYY-MM`) respectant les dates vérifiées d'ouverture des infrastructures, des indicateurs de densité spatiale projetés en **UTM Zone 29N (`EPSG:32629`)** et des tampons d'accessibilité à vol d'oiseau (`400 m`, `500 m`, `800 m`) explicitement étiquetés comme approximations euclidiennes (les géométries reflètent l'instantané OpenStreetMap actuel et non les tracés historiques).

## 15. Analyse statistique avancée

La Page `08 — Analyse statistique avancée` regroupe 10 modules scientifiques en 5 pôles : statistiques descriptives pondérées et distributions (ECDF, KDE, boxplots, violons), corrélations Pearson/Spearman/Kendall/partielles/décalées avec correction FDR Benjamini–Hochberg et comparaison brute vs différenciée, tests d'hypothèses guidés par les prérequis (Shapiro–Wilk, Levene, Student/Welch, Mann–Whitney, ANOVA/Kruskal–Wallis, Chi²) avec tailles d'effet, régressions OLS/polynomiale/robuste/Ridge/Lasso (diagnostics VIF, résidus, Q–Q), ACP et clustering territorial provincial.

**Enseignement clé de sensibilité statistique (`reports/STATISTICAL_SENSITIVITY_ANALYSIS.md`) :** dans le dataset original v1.0.0, la corrélation mensuelle `Accidents vs Décès` en région (`2016, 2017, 2020`) atteignait `r = +0,8241` (`ΔMoM r = +0,9581`) uniquement parce que les deux colonnes partageaient le même profil saisonnier synthétique. La consolidation v1.1.0 (Denton–Cholette neutre sans saisonnalité imposée) ramène cette relation à `r = -0,2562`, cohérent avec les bilans annuels officiels (hausse des accidents en 2020 mais baisse des décès).

## 16. Analyse des séries temporelles

Le pôle temporel implémente variations MoM/YoY, CAGR, moyennes mobiles (3, 6, 12 mois), volatilité glissante, indices Base 100, décomposition additive/multiplicative/STL, fonctions ACF/PACF, tests de stationnarité ADF/KPSS, détection de ruptures structurelles et profils saisonniers année × mois, avec blocage explicite de STL sur séries trop courtes (ex. Busway, $n = 22$) et avertissement systématique sur la saisonnalité reconstruite.

## 17. Modélisation prédictive

La Page `09 — Prévisions et intelligence prédictive` (`src/forecasting/`) évalue jusqu'à **10 modèles** (`Naïf`, `Naïf saisonnier`, `Moyenne mobile`, `SES`, `Holt-Winters`, `ARIMA (CSS)`, `SARIMA (AR additif saisonnier CSS)`, `Régression Ridge exogène + AR(1)`, `Random Forest CART`, `GBDT régularisé L2`) sous séparation chronologique stricte **Train / Validation / Test final intact**, features causales (`lag <= t - 1`, sans backfill exogène), backtesting rolling-origin aligné sur **fin d'année civile (décembre)** lorsque l'historique reconstruit le permet (avec mention explicite en cas de repli historique court ou d'évaluation rétrospective), calibration heuristique pré-test des intervalles 80 % / 95 % (et simulations jointes corrélées sur les projections annuelles 2030) et comparaison directe au Naïf sur les mêmes dates de test (`Ratio MAE vs Naïf (Test)`). Note d'audit : sur les séries historiques reconstruites (ex. Tramway, Bus, A3–A31), les scores mesurent l'ajustement rétrospectif sur un millésime consolidé et distinguent les gains liés aux règles du moteur prédictif des gains propres au dataset.

## 18. Évaluation des modèles

Résultats réels mesurés sur le jeu consolidé v1.1.0 (`reports/MODEL_EVALUATION.md`, `reports/FORECASTING_RELIABILITY_COMPARISON.md`) :

| Série cible | Part off. | Modèle retenu (pré-test) | Test MASE (v1.0 → v1.1) | Couv. IC 80 / 95 % | Larg. IC 80 % |
| --- | --- | --- | --- | --- | --- |
| **IPC Transport — Casablanca** | **100,0 %** | Moyenne mobile | `0,901` → **`0,901`** | `66,7 / 75,0 %` | `7,5 %` |
| **Demande Tramway — Casablanca** | 0,6 % | Naïf (persistance) | `2,798` → **`1,488`** | `100,0 / 100,0 %` | `88,7 %` |
| **Autoroutes A3–A31 (TMJA)** | 0,0 % | Random Forest (CART) | `1,050` → **`1,008`** | `41,7 / 91,7 %` | `24,7 %` |
| **Demande Bus — Grand Casa** | 25,0 % | Holt-Winters (amorti) | `1,107` → **`0,235`** | `91,7 / 100,0 %` | `18,1 %` |
| **Demande Busway (n = 22)** | 0,0 % | Moyenne mobile | `0,228` → **`0,228`** | `100,0 / 100,0 %` | `22,1 %` |

La validation chronologique imbriquée (−12 mois) confirme la stabilité des résultats et 15 trajectoires réconciliées montrent une dispersion prédictive de `11,4 %` (Tramway) à `15,4 %` (A3–A31) imputable uniquement à l'incertitude de reconstruction.

## 19. Interface utilisateur

Le design system centralisé (`#132F3E`, `#1B4154`, `#0F766E`, `#C97A1D`, `#F4F7F6`, typographie `DM Sans`) unifie les 14 pages en 5 catégories, sans aucun sélecteur temporaire de version de dataset. La Page `11 — Fiabilité et traçabilité des données` expose de façon transparente la provenance cellule par cellule, les **112 tests de validation empirique**, les contrôles physiques calculés en direct et le tableau des décisions acceptées/rejetées de la consolidation.

![Audit de reconstruction v1.1.0 sur la page 11](../assets/images/page11_reconstruction_v110.png)

## 20. Tests et validation

- **Tests automatisés & analyse statique** : **155 passed, 0 failed, 0 skipped** (**71 %** de couverture combinée `src/`, `ui/`, `pages/` — `0` erreur critique `ruff` sur `E9,F63,F7,F82,F841`), incluant les 15 contrôles indépendants d'audit (`tests/test_audit_contracts.py`), les 14 tests `AppTest` multi-pages (`tests/test_pages_apptest.py`), le contrôle SHA-256 consolidé, la préservation bit-à-bit des 462 lignes officielles, l'absence de fuite temporelle et la conformité physique globale (voir [README.md](../README.md), [CORRECTION_STATUS.csv](../CORRECTION_STATUS.csv) et la CI `.github/workflows/ci.yml`).
- **Validation navigateur en direct (Playwright Chromium)** : **14 / 14 pages validées** sans exception sur la pile courante (`Streamlit 1.68.0`, 27 onglets, 5 pôles statistiques, 7 exports CSV) et sur le plancher `Streamlit 1.36.0`, avec **0 px de débordement horizontal** sur `1440×950`, `820×1100` et `390×844`.

## 21. Résultats obtenus

La plateforme consolide en un outil décisionnel unique : un dataset de production scientifiquement assaini (`0` violation entière, `0` écart TCSP 2025, `0` écart géo sécurité routière), une traçabilité intégrale (`15 929` cellules documentées, `3 615` intervalles calibrés), 14 pages rapides (`86,7 Mo` pic RAM), une cartographie SIG complète (`9/9` provinces, `220` stations) et des recommandations dynamiques fondées sur les faits (Page `10`).

## 22. Limites scientifiques

1. **Part élevée d'observations reconstruites (`93,13 %`)** : aucun traitement mathématique ne remplace des relevés mensuels directs non publiés.
2. **Séries sans banc mensuel officiel direct** : `Immatriculations_Nouvelles`, `TNR_Casa_Settat`, `Taxi_Casa`, `Tramway 2013–2024` et `Autoroute_A3_A31` ne disposent pas de référence mensuelle directe pluriannuelle ; leurs valeurs originales ont donc été conservées avec avertissement explicite.
3. **Anomalie d'unité `PIB_Regional_MDH`** : colonne exprimée en `%` du PIB national (`31,3–32,3 %`) non convertie sans comptes régionaux officiels en MDH.
4. **Indépendance partielle de la fenêtre test 2025** : déjà observée en v1.0.0, d'où l'ajout systématique d'une validation chronologique imbriquée (−12 mois).
5. **Limites SIG** : géométries OpenStreetMap actuelles (non historiques) et accessibilité euclidienne (vol d'oiseau).

## 23. Perspectives

- Intégration de flux mensuels directs en open data / API (billetterie TCSP, comptages permanents MEE/DGR, bulletins mensuels NARSA).
- Analyse d'accessibilité piétonne sur graphe routier réel (isochrones 5/10/15 minutes) et données de validation par station.
- Ajout futur de modules de détection d'anomalies temps réel et de simulation de transfert modal dès que des séries mensuelles directes seront disponibles.

## 24. Conclusion générale

**Mobility Insights — Casablanca–Settat (v1.1.0)** illustre une démarche complète d'ingénierie des données et de Data Science où l'honnêteté scientifique prime sur l'esthétique des scores. En consolidant sélectivement les seules améliorations validées empiriquement, en rejetant les transferts douteux, en préservant intactes les 462 observations officielles et en exposant clairement chaque limite et chaque incertitude, la plateforme constitue un livrable robuste, reproductible et directement défendable devant un jury académique comme en contexte professionnel.

## 25. Références et sources

- **HCP (Haut-Commissariat au Plan)** : Recensements Généraux de la Population et de l'Habitat (RGPH 1960–2024) ; Base de données statistiques IPC Base 2017 (2017–2026) ; Annuaires Statistiques Régionaux Casablanca–Settat.
- **Casa Transports SA / RATP Dev Casablanca** : Rapports d'exploitation et bilans Tramway (T1–T4) et Busway (BW1–BW2), 2012–2025.
- **ONCF / AMMC** : Rapports annuels et indicateurs ferroviaires (TNR Casa–Settat, Train Régional et National), 2019–2025.
- **Autoroutes du Maroc (ADM)** : Rapports financiers et indicateurs de trafic autoroutier (A3–A31 et réseau national), 2017–2025.
- **MEE / DGR, MTL, NARSA, DRET, Gendarmerie Royale** : Recensement de la circulation routière, postes permanents de comptage, immatriculations, parc automobile et bilans d'accidentalité (1965–2024).
- **M'dina Bus, Casabus Alsa, RATC, ECI Al Baida, Cour des Comptes, Wilaya** : Bilans historiques bus urbains et taxis (1997–2022).
- **OpenStreetMap & Geofabrik** : Couches vectorielles routières, ferroviaires, TCSP et limites administratives (`© OpenStreetMap contributors`, licence ODbL 1.0).
- **Références scientifiques** : Denton (1971) & Cholette (1984), *Adjustment of Sub-Annual Series to Yearly Benchmarks* ; Chow & Lin (1971), *Best Linear Unbiased Interpolation, Distribution, and Extrapolation of Time Series* ; Fritsch & Carlson (1980), *Monotone Piecewise Cubic Interpolation* ; Rauch, Tung & Striebel (1965), *Maximum Likelihood Estimates of Linear Dynamic Systems* ; Hyndman & Athanasopoulos, *Forecasting: Principles and Practice* (3e éd.) ; Cleveland et al. (1990), *STL* ; Benjamini & Hochberg (1995), *FDR*.
