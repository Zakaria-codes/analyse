# Rapport Académique — Mobility Insights : Plateforme d'Intelligence Territoriale, Statistique et Prédictive pour la Région Casablanca–Settat

> **Note de transparence** : ce rapport s'appuie exclusivement sur les données consolidées (`mobilite_casa_settat_final.csv`), les couches OpenStreetMap vérifiées et les résultats réellement calculés et testés par la plateforme. Les mentions institutionnelles (établissement, encadrant, répartition nominative des membres) sont laissées à compléter par les auteurs lors de la remise officielle.

---

## 1. Introduction générale

L'analyse des mobilités urbaines et interurbaines constitue un enjeu central d'aménagement du territoire, de compétitivité économique et de qualité de vie. Dans les métropoles à croissance rapide, la fragmentation des sources statistiques — opérateurs de transport public, gestionnaires d'autoroutes, administrations routières, recensements démographiques et instituts statistiques — freine la compréhension globale des dynamiques de déplacement. Le projet **Mobility Insights — Casablanca–Settat** répond à ce défi en concevant et en déployant une plateforme complète de Data Engineering, Business Intelligence, SIG, analyse statistique avancée et prévision chronologique dédiée à la première région économique du Maroc.

## 2. Contexte et problématique

Entre 1960 et 2026, le territoire de Casablanca–Settat a connu une mutation profonde : urbanisation accélérée, extension du parc automobile, mise en service successive des lignes de Tramway (`T1` en décembre 2012, `T2` en janvier 2019, `T3`/`T4` en septembre 2024) et de Busway (`BW1`/`BW2` en mars 2024), intensification du corridor ferroviaire TNR Casa–Berrechid–Settat et congestion autoroutière sur les axes A3–A31. La problématique scientifique adressée est double :
1. Comment consolider et exploiter des séries historiques multi-sources hétérogènes **sans introduire de double comptage, de mélange d'unités ni de biais d'interprétation** ?
2. Dans quelle mesure des méthodes statistiques et prédictives rigoureuses restent-elles exploitables lorsque **93,13 %** des observations mensuelles résultent de désagrégations, d'interpolations ou d'estimations ?

## 3. Objectifs du projet

- Structurer un référentiel analytique unifié et audité (`6 724` observations, `16` segments, `48` variables).
- Construire une application multipage ergonomique de **14 pages** combinant BI, cartographie SIG vérifiée, statistiques avancées et prévisions.
- Mettre en place des garde-fous scientifiques automatiques : prévention du data leakage, distinction stock/flux, correction FDR, validation chronologique Train/Validation/Test intact et transparence complète sur la fiabilité des données.
- Livrer un logiciel industrialisé, testé (`55` tests automatisés), documenté et prêt au déploiement natif Python sur **Streamlit Community Cloud** (avec CI GitHub Actions).

## 4. Présentation de la région Casablanca–Settat

La région Casablanca–Settat regroupe **9 préfectures et provinces** (`Casablanca`, `Mohammedia`, `El Jadida`, `Settat`, `Berrechid`, `Benslimane`, `Nouaceur`, `Médiouna`, `Sidi Bennour`). Elle concentre environ **31,3 % à 32,3 % du PIB national** selon les données HCP intégrées à la base, et articule un cœur métropolitain très dense autour de Casablanca–Mohammedia avec des pôles industriels, logistiques et universitaires périphériques (Nouaceur, Berrechid, Settat, El Jadida).

## 5. Collecte et construction du dataset

Le fichier principal `mobilite_casa_settat_final.csv` (conservé strictement intact) consolide **18 sources officielles** (HCP RGPH & IPC Base 2017, Casa Transports / RATP Dev Casablanca, ONCF / AMMC, Autoroutes du Maroc ADM, NARSA / METL / DRET, MEE / DGR, MTL, Gendarmerie Royale, Wilaya, M'dina Bus / Casabus Alsa / RATC / ECI Al Baida) sur la plage **1960-01 → 2026-08**. Les données géographiques (`data/geographic/`) proviennent exclusivement d'extractions **OpenStreetMap / Geofabrik** vérifiées (licence ODbL 1.0) regroupées en 12 fichiers GeoJSON normalisés en WGS84 (`EPSG:4326`).

## 6. Prétraitement et qualité des données

L'audit automatisé (`reports/statistical_audit.md`, `reports/FINAL_AUDIT.md`) confirme :
- `0` doublon complet, `0` doublon de clé `(Date, Segment, Zone)`, `0` date invalide, `0` valeur infinie, `0` valeur négative anormale.
- **Distribution des statuts** : `420` `Reelle_Officielle` (`6,25 %`), `42` `Calculee_Donnees_Reelles` (`0,62 %`), `3 252` `Mixte_Reelle_Estimee` (`48,36 %`), `2 856` `Interpolee` (`42,47 %`), `154` `Estimee_Modele` (`2,29 %`).
- **Corrections et garde-fous logiciels** : neutralisation des colonnes macro diffusées (lecture stricte sur segment natif via `src/indicator_registry.py`), exclusion par défaut de `TCSP_Casa_Combine` et des benchmarks nationaux, exclusion des 49 zéros pré-ouverture sans imputation `NaN → 0`, correction documentaire d'unité sur `PIB_Regional_MDH` (`% du PIB national`), et normalisation des 33 libellés territoriaux via `territory_mapping.csv`.

## 7. Architecture technique

L'application adopte une architecture modulaire en couches (`docs/ARCHITECTURE.md`) :
- `app.py` : point d'entrée multipage allégé (`st.navigation` + `st.Page`, 14 pages numérotées `01` à `14`).
- `ui/` & `assets/styles.css` : design system centralisé (`DM Sans`, Navy `#132F3E`, Teal `#0F766E`, Amber `#C97A1D`), thème Plotly unifié, composants réutilisables et filtres globaux persistants (`st.session_state`).
- `pages/` : 14 pages analytiques à exécution paresseuse.
- `src/` : moteurs indépendants SIG (`geo_*`), statistiques (`12` modules) et prévision (`src/forecasting/`, `7` modules).

## 8. Analyse exploratoire

L'analyse exploratoire (Pages `01`, `03`–`07`) met en lumière :
- L'essor structurel du **Tramway de Casablanca** (atteignant `85,8 M` voyageurs cumulés sur la dernière année complète filtrée après l'extension T3–T4) face au choc majeur de la crise COVID-19 en 2020–2021.
- La différenciation fonctionnelle entre réseaux urbains (temps moyens `24–27 min` sur Busway/Tramway) et corridors interurbains (`53 min` sur TNR Casa–Settat).
- La concentration territoriale des nouvelles immatriculations et des accidents corporels sur la préfecture de Casablanca, ainsi que la hausse marquée des indices IPC Transport et IPC Carburants (Base 2017) depuis 2021–2022.

## 9. Business Intelligence et visualisation

Le tableau de bord stratégique (`01 — Tableau de bord stratégique`) synthétise en vue exécutive au-dessus de la ligne de flottaison : 5 KPIs contextualisés (effectif, réseaux actifs, couverture territoriale, ancrage bilans & réel, volume Tramway), la trajectoire historique normalisée Base 100, la saturation comparée et la couverture par grand domaine. Tous les graphiques Plotly suivent une palette sémantique constante par mode de transport et évitent les camemberts superflus ou graphiques 3D.

## 10. Cartographie territoriale

La Page `02 — Cartographie territoriale` intègre un SIG complet sous Folium/GeoPandas (`docs/GIS_METHODOLOGY.md`) :
- **12 couches vérifiées** : limites régionale, provinciales (9) et communales, lignes et stations Tramway T1–T4 (`15` axes majeurs et `220` stations/gares cartographiées sur `1 924,7 km` de réseaux), Busway BW1–BW2, réseau ONCF, autoroutes A3/A31 et routes classées.
- **7 modes cartographiques** (Infrastructures, Choroplèthe, Demande, Saturation, Sécurité, Démographie, Multimodal), filtrage temporel respectant les dates d'ouverture officielles et analyses spatiales métriques en **UTM 29N (`EPSG:32629`)** avec tampons 400 / 500 / 800 m explicitement étiquetés « à vol d'oiseau ».

## 11. Analyse statistique avancée

La Page `08 — Analyse statistique avancée` regroupe **10 modules analytiques en 5 pôles thématiques** à exécution paresseuse (`docs/STATISTICAL_METHODOLOGY.md`) :
1. *Exploration statistique* : statistiques descriptives complètes, ECDF, KDE, boxplots/violins et comparaisons multi-dimensions.
2. *Relations et dépendances* : corrélations Pearson/Spearman/Kendall avec correction **Benjamini–Hochberg (FDR)**, comparaison **brut vs différencié ($\Delta_1$)** anti-tendances fallacieuses, corrélation partielle, cross-corrélation décalée, **ACP standardisée** et **clustering territorial** (K-Means++ / Ward strictement sur les 9 provinces).
3. *Analyse temporelle* : MoM, YoY, CAGR, moyennes mobiles, STL/additive/multiplicative, ACF/PACF, tests **ADF & KPSS**, ruptures structurelles et profils saisonniers ventilés **Officiel direct vs Reconstruit**.
4. *Inférence et modélisation* : vérification automatique Shapiro–Wilk/Levene, tests paramétriques/non paramétriques + tailles d'effet (Cohen's $d$, Hedges' $g$, $\eta^2$, $\epsilon^2$, V de Cramér), régressions MCO/polynomiale/robuste/Ridge/Lasso avec **split chronologique**, VIF, Breusch–Pagan, Durbin–Watson et distance de Cook.
5. *Fiabilité et conclusions* : comparaison des 3 modes de fiabilité, Moving Block Bootstrap et moteur d'insights dynamiques.

## 12. Séries temporelles

L'audit temporel démontre des comportements contrastés : `IPC Transport` et `IPC Carburants` (116 mois continus 100 % officiels), `Tramway` (157 mois continus), `Autoroutes A3–A31` (108 mois), `TNR` et `Postes permanents` (84 mois), mais des contraintes majeures sur `Bus_Casa` (lacune de 24 mois traitée par extraction du bloc continu récent) et `Busway_Casa` (22 mois actifs, insuffisant pour STL et modèles complexes).

## 13. Modèles de prévision

Le package `src/forecasting/` (`docs/FORECASTING_METHODOLOGY.md`) met en œuvre **10 modèles** avec prévention stricte du data leakage :
- *Références* : Naïf, Naïf saisonnier, Moyenne mobile.
- *Statistiques* : Lissage exponentiel (SES), Holt-Winters amorti, ARIMA, SARIMA, SARIMAX (variables exogènes projetées causalement).
- *Machine Learning récursif* : Random Forest Regressor (CART), GBDT régularisé L2 (NumPy/SciPy exact ; XGBoost natif si disponible).
- *Optionnel* : Prophet (détection automatique sans échec si non installé).

## 14. Évaluation et comparaison des modèles

Les résultats réels issus du protocole **Train / Validation (tuning) / Backtesting glissant / Test final intact** (`reports/MODEL_EVALUATION.md`) démontrent :
- **IPC Transport — Casablanca (100 % officiel, $n=116$)** : `Moyenne mobile` / `SARIMA` atteignent `Test MASE = 0,825–0,901` (`sMAPE = 3,4–3,7 %`) avec une couverture IC 95 % de `75–100 %`, confirmant une prévisibilité maîtrisée sur une série officielle sans choc d'infrastructure.
- **Tramway Casablanca ($n=157$, 0,6 % officiel direct)** : les chocs structurels récents (montée en charge T3–T4 après 2024) rendent le jeu de test final particulièrement exigeant (`Test MASE = 1,252` pour ARIMA et `1,488` pour le Naïf), illustrant la supériorité fréquente de modèles parcimonieux en régime de rupture.
- **Busway Casablanca ($n=22$)** : les garde-fous limitent automatiquement l'évaluation aux 3 modèles simples (`Test MASE = 0,228` sur Moyenne mobile) et bloquent toute extrapolation 2030 non justifiée.

## 15. Interface utilisateur

La refonte multipage et le design system centralisé (`reports/ui_ux_audit.md`) ont réduit le temps de chargement initial de **6,81 s à 2,56 s (−62,4 %)** et la hauteur de la page d'accueil de **14 571 px à 2 306 px (−84,2 %)**, avec **0 débordement horizontal** vérifié sur 5 résolutions (`1920×1080`, `1440×900`, `1366×768`, `768×1024`, `390×844`).

## 16. Tests et validation

La suite automatisée comporte **55 tests Pytest répartis sur 10 modules** (`reports/TEST_RESULTS.md`), tous passés (`55 passed, 0 failed, 0 skipped`), couvrant l'intégrité du dataset, les 12 couches SIG, les calculs statistiques contrôlés, la preuve formelle d'absence de fuite temporelle sur les features et sur le jeu Test intact, et la navigation exacte `01`–`14`. Chaque page a également été validée en direct dans un navigateur réel avec **0 exception Streamlit**.

## 17. Résultats et interprétations

La Page `10 — Synthèse analytique et recommandations` agrège dynamiquement l'ensemble des piliers (BI, SIG, statistiques et prévisions) en recommandations prioritaires traçables : suivi de la saturation des réseaux sous tension, déploiement de collectes mensuelles directes pour réduire les 93,13 % de données reconstruites, enrichissement station-par-station du SIG et utilisation des fourchettes IC 95 % pour la planification.

## 18. Limites scientifiques

1. **Part élevée de données reconstruites (93,13 %)** : les intervalles de prévision et tests inférentiels mesurent la variabilité d'échantillonnage mais ne quantifient pas l'erreur de modèle des séries reconstruites.
2. **Ruptures de régime exogènes** : aucun modèle univarié/exogène simple ne prévoit les futures décisions d'investissement (nouvelles lignes, réformes tarifaires) ni les chocs sanitaires.
3. **Limites SIG** : géométries actuelles OpenStreetMap (non historiques) et accessibilité euclidienne (vol d'oiseau) faute de graphe piéton complet et de comptages par station.
4. **Environnement Windows Application Control** : substitution transparente des extensions Cython bloquées par des implémentations exactes NumPy/SciPy (nommées explicitement sans ambiguïté).

## 19. Perspectives d'amélioration

- Intégration de flux mensuels directs par API ou open data (billetterie TCSP, comptages permanents MEE/DGR, bulletins NARSA).
- Analyse d'accessibilité piétonne sur graphe routier réel (isochrones 5/10/15 minutes) et comptages de fréquentation par station.
- Ajout futur, une fois des données haute fréquence directes disponibles, de modules dédiés de détection d'anomalies temps réel et de simulation de scénarios de transfert modal.

## 20. Conclusion générale

**Mobility Insights — Casablanca–Settat (v1.0.0)** démontre qu'il est possible de bâtir une plateforme décisionnelle multipage à la fois esthétique, performante et scientifiquement honnête. En plaçant la traçabilité des sources, la prévention des biais statistiques, la validation chronologique sans fuite et la transparence sur l'incertitude au cœur de son architecture, le projet offre un outil crédible pour la soutenance académique comme pour la valorisation professionnelle en Data Engineering et Data Science.

## 21. Validation scientifique et amélioration de la reconstruction des données historiques

### 21.1 Distinction fondamentale entre authenticité et rigueur de reconstruction

L'audit initial a établi que **93,13 %** des 6 724 observations du fichier `mobilite_casa_settat_final.csv` proviennent de désagrégations annuelles, d'interpolations intercensitaires ou d'estimations calibrées, contre **6,87 %** (462 lignes) d'observations mensuelles directes officielles ou calculées sur comptages réels. Ce travail complémentaire ne prétend en aucun cas augmenter le taux d'authenticité du jeu de données — celui-ci demeure strictement identique (**6,87 %**, vérifié par empreinte SHA-256 et verrouillage intégral des 462 lignes officielles). Il vise à améliorer la **rigueur économétrique**, la **conformité physique**, la **validation empirique**, la **quantification d'incertitude** et la **traçabilité au niveau cellule**.

### 21.2 Validation empirique sur les 5 séries officielles du projet

Un banc automatisé de **106 expériences reproductibles (`seed = 42`)** a masqué des observations officielles vérifiées (lacunes de 1 à 24 mois, désagrégation annuelle → mensuelle hors échantillon et validation croisée intercensitaire sur 10 points RGPH) :

- **Demande TC (`Bus_Casa`, 72 mois officiels)** : sur les lacunes multimensuelles, le lisseur d'espace d'états **Kalman RTS saisonnier** atteint `sMAPE = 5,39 %` contre `8,54 %` pour l'interpolation linéaire (**−37,0 % d'erreur**) et `9,16 %` pour PCHIP.
- **Trafic routier (`Postes Permanents`, 42 mois réels)** : en désagrégation TMJA pondérée par jours calendaires, **Denton–Cholette neutre** atteint `sMAPE = 11,13 %` contre `17,42 %` pour la désagrégation pro-rata (**−36,1 %**) ; sur les lacunes intérieures, **PCHIP** obtient `6,95 %` contre `11,08 %` pour la complétion saisonnière.
- **Sécurité routière (`Grand Casablanca`, 36 mois officiels)** : **Denton–Cholette neutre + arrondi entier de Hamilton** réduit la sMAPE de `23,10 %` à `16,76 %` (**−27,4 %**) tout en supprimant l'ensemble des **1 490 comptages décimaux impossibles** et les **91 sommes annuelles non entières**.
- **Démographie (`Contexte_Demographique`, 10 recensements RGPH masqués)** : l'interpolation linéaire intercensitaire (`sMAPE = 9,08 %`) surpasse PCHIP (`11,97 %`, **−24,2 %**) tout en garantissant l'additivité géographique exacte entre territoires.
- **Indices économiques (`IPC Transport Casablanca`, 100 % officiel)** : la désagrégation **Chow–Lin** avec l'auxiliaire `IPC_Carburants` réduit l'erreur de `1,71 %` à `0,61 %` (−64,3 %), mais l'IPC étant déjà 100 % officiel, aucune cellule n'est modifiée.

### 21.3 Jeu de données candidat, sensibilité statistique et fiabilité prédictive

Le pipeline génère un jeu de données candidat séparé (`data/reconstruction/mobilite_casa_settat_candidate.csv`, même schéma de 48 colonnes, **4 490 cellules reconstruites affinées** sur **15 929 cellules tracées** dans `reconstruction_metadata.csv`) sans altérer le fichier de production :

- **Conformité physique et réconciliation** : `0` comptage décimal interdit (vs `1 490`), `0` écart régional/provincial sur la sécurité routière (vs `0,40`), `0` écart mensuel sur `TCSP_Casa_Combine = Tramway + Busway` en 2025 (vs `520` voyageurs), et forte réduction des sauts artificiels décembre→janvier (`Bus_Casa` : `41,66 % → 9,46 %` ; `Postes Permanents` : `34,23 % → 16,49 %`).
- **Sensibilité statistique** : l'analyse comparative révèle que la forte corrélation mensuelle `Accidents vs Décès` dans l'original (`r = +0,8241`) était un artefact d'un profil saisonnier synthétique partagé, disparaissant dès que chaque série est désagrégée sans saisonnalité imposée (`r = -0,2562`, cohérent avec les bilans annuels 2016–2020).
- **Incertitude et prévision** : **3 929 cellules reconstruites (28,3 %)** reçoivent des bornes à 80 % calibrées sur résidus empiriques (Moving-Block Bootstrap / Kalman RTS), les autres restant explicitement marquées *Indisponible (non calibrable)*. L'alignement du backtesting sur fins d'année civile (décembre), la calibration pré-test hybride et la règle de parcimonie sur séries reconstruites réduisent le `Test MASE` du Tramway de **2,798 à 1,488** (`IC 95 %` : `66,7 % → 100 %`) et relèvent la couverture `IC 95 %` de l'Autoroute A3–A31 de **8,3 % à 91,7 %**, tout en préservant l'exactitude du benchmark officiel `IPC Transport` (`MASE = 0,901`).

**Recommandation scientifique :** adoption partielle et sélective du jeu de données candidat pour les familles empiriquement validées (Sécurité routière, Postes permanents, Bus, TCSP 2025, Démographie multi-RGPH), en conservant le fichier original intact comme référence de production tant que la bascule n'est pas explicitement décidée.

## 22. Bibliographie et sources

- **HCP (Haut-Commissariat au Plan)** : Recensements Généraux de la Population et de l'Habitat (RGPH 1960–2024) ; Base de données statistiques IPC Base 2017 (2017–2026) ; Annuaires Statistiques Régionaux Casablanca–Settat.
- **Casa Transports SA / RATP Dev Casablanca** : Rapports d'exploitation et bilans Tramway (T1–T4) et Busway (BW1–BW2), 2012–2025.
- **ONCF / AMMC** : Rapports annuels et indicateurs ferroviaires (TNR Casa–Settat, Train Régional et National), 2019–2025.
- **Autoroutes du Maroc (ADM)** : Rapports financiers et indicateurs de trafic autoroutier (A3–A31 et réseau national), 2017–2025.
- **MEE / DGR & MTL / NARSA / DRET / Gendarmerie Royale** : Recensement de la circulation routière, postes permanents de comptage, immatriculations, parc automobile et bilans d'accidentalité (1965–2024).
- **M'dina Bus / Casabus Alsa / RATC / ECI Al Baida / Cour des Comptes / Wilaya** : Bilans historiques bus urbains et taxis (1997–2022).
- **OpenStreetMap & Geofabrik** : Couches vectorielles routières, ferroviaires, TCSP et limites administratives (`© OpenStreetMap contributors`, licence ODbL 1.0).
- **Références méthodologiques** : Hyndman & Athanasopoulos, *Forecasting: Principles and Practice* (3e éd.) ; Cleveland et al. (1990), *STL: A Seasonal-Trend Decomposition Procedure Based on Loess* ; Benjamini & Hochberg (1995), *Controlling the False Discovery Rate*.
