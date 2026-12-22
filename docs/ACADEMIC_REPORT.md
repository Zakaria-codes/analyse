# Rapport Académique — Mobility Insights : Casablanca–Settat (`v1.2.0`)

**Plateforme décisionnelle d'intelligence territoriale, d'analyse statistique ciblée, de reconstruction historique validée et de prévision chronologique de la mobilité urbaine (1960–2026)**

---

## 1. Introduction générale

La région **Casablanca–Settat** constitue le premier pôle démographique et économique du Maroc (`7 688 967` habitants et `2 021 032` ménages au RGPH 2024 vérifiés auprès du HCP, `31,3–32,3 %` du PIB national). Face à la croissance soutenue des déplacements et au déploiement des réseaux structurants (Tramway `T1–T4`, Busway `BW1–BW2`, corridor ferroviaire TNR, autoroutes `A3–A31`), le pilotage public requiert un outil articulant Business Intelligence, cartographie SIG, inférence statistique rigoureuse et modélisation prédictive prudente. **Mobility Insights — Casablanca–Settat (`v1.2.0`)** répond à cet objectif via une plateforme web Python/Streamlit native de **8 pages analytiques réparties en 4 catégories** construite sur un jeu de données consolidé unique en lecture seule (`mobilite_casa_settat_final.csv`, `6 724 × 48`).

## 2. Problématique & gouvernance scientifique

Les statistiques publiques de mobilité de la région proviennent de **18 libellés sources** publiés à des fréquences hétérogènes (mensuelle pour l'IPC, annuelle pour les bilans d'exploitation, décennale pour le RGPH) et à des mailles géographiques imbriquées. Cette hétérogénéité expose toute plateforme naïve à des biais majeurs : double comptage (`TCSP_Casa_Combine = Tramway + Busway`), mélange des benchmarks nationaux et régionaux, addition de stocks dans le temps, comptage de réseaux avant leur date d'ouverture (`Busway` en 2021), corrélations fallacieuses sur périodes mal alignées et surestimation de la qualification des prévisions.

## 3. Architecture des 8 pages (4 catégories)

| Catégorie | Pages actives | Rôle analytique |
| --- | --- | --- |
| **PILOTAGE & DÉCISION** | `01 — Synthèse & Recommandations` · `02 — Cartographie territoriale (SIG)` | Pilotage multimodal strictement filtré (réseaux en service, saturation sur fenêtre commune dynamique) et SIG 12 couches OSM / UTM 29N (en ligne + mode vectoriel local hors ligne) |
| **ANALYSE DES MOBILITÉS** | `03 — Réseaux de transport` · `04 — Motorisation, routes & sécurité` · `05 — Contexte démographique & économique` | Dynamique mensuelle/annuelle sans mélange d'unités, parc/immatriculations/accidents/routes, démographie RGPH et IPC/macro dédupliqué |
| **DATA SCIENCE & PRÉVISION** | `06 — Analyse statistique ciblée` · `07 — Prévisions et scénarios` | 4 modules statistiques à chargement paresseux (2 graphes initiaux) ; 6 modèles MS / 5 YS sur 7 séries avec qualification dynamique 6 statuts et contre-épreuve 4 fenêtres IPC |
| **DONNÉES & MÉTHODOLOGIE** | `08 — Données, qualité & sources` | Double export CSV (Brut 48 col. / Analytique 55 col. avec variations recalculées), téléchargement brut immuable, provenance cellulaire 9 catégories et registre des preuves externes |

![Tableau de bord stratégique — Page 01](screenshots/desktop_01_tableau-de-bord.png)

## 4. Fiabilité des données & registre de preuves documentaires

Le module centralisé `src/provenance.py` qualifie les données selon **9 catégories explicites** et distingue systématiquement les cellules listées dans `KPI_Estimes` du statut de leur ligne :
- **420 lignes** étiquetées `Reelle_Officielle` — dont **49 zéros structurels pré-ouverture** (`11` Tramway `< 2012-12`, `38` Busway `< 2024-03`) exclus des mesures de disponibilité réelle du service — et **42 lignes** `Calculee_Donnees_Reelles` (**6,87 %** brut ; **6,14 %** d'observations actives directes/calculées) ;
- **6 262 lignes (`93,13 %`)** mixtes (`48,36 %`), interpolées (`42,47 %`) ou modélisées (`2,29 %`) ;
- Le registre externe [SOURCE_EVIDENCE_REGISTER.csv](../SOURCE_EVIDENCE_REGISTER.csv) documente les vérifications primaires effectuées (**18 cellules RGPH 2024** concordant exactement à l'habitant près avec le HCP, dates d'ouverture Casa Transports / ADM `A31`, totaux annuels ONCF, méthodologie IPC HCP) et classe honnêtement en `NON VÉRIFIÉE` / `BLOQUÉ PAR SOURCE EXTERNE` les séries mensuelles dont aucun document primaire n'est publié ou archivé.

## 5. Couche analytique dérivée & reconstruction historique

- **Couche analytique dérivée réversible (`src/derived_layer.py`)** : préserve `mobilite_casa_settat_final.csv` strictement bit-à-bit intact (SHA-256 LF `77b59f0d...`), recalcule `515` taux d'urbanisation sur lignes interpolées (`0` ligne officielle modifiée) et attache les variations exactes sur mois calendaires (`Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct`, `Base_Variation_Recalculee`), effectivement présentes dans l'export analytique téléchargé (vérifié : `Postes Permanents 2020-01 = −20,07 %` vs `−65,96 %` ; `Nouaceur 2004-09 = +6,59 %` vs `0,00 %`).
- **Validation isolée du pipeline de reconstruction (`src/reconstruction/`, `seed = 42`)** : **112 expériences empiriques** reproduites à l'identique sur les 5 bancs officiels (`Kalman RTS saisonnier` +37,0 % sur `Bus_Casa`, `Denton–Cholette` +36,1 % sur `Postes Permanents` et +27,4 % sur `Securite_Routiere`, `Linéaire` sMAPE `9,08 %` / `Log-linéaire` MAPE `9,73 %` vs `PCHIP` MAPE `11,82 %` en démographie RGPH), `462/462` lignes officielles protégées et `20,49 %` (`2 847 / 13 894`) des cellules reconstruites dotées d'intervalles calibrés (le reste explicitement marqué `Indisponible (non calibrable)`).

## 6. Intelligence territoriale (SIG — Page 02)

La Page `02` exploite **12 couches GeoJSON OpenStreetMap** validées en WGS84 (`EPSG:4326`), avec calculs métriques unifiés en **UTM Zone 29N (`EPSG:32629`)**, distinction explicite des points/quais OSM (`220` dont `78` quais Busway vs `42` stations commerciales), des linéaires aller-retour (`1 858,9 km` en 2024 / `1 924,7 km` en 2026), des tampons euclidiens `400/500/800 m` à vol d'oiseau et un **mode vectoriel local 100 % hors ligne** garantissant un rendu interactif sans requête réseau externe.

![Cartographie territoriale SIG — Page 02](screenshots/desktop_02_cartographie-territoriale.png)

## 7. Analyse statistique ciblée (Page 06)

Réorganisée en **4 modules directs à chargement paresseux** (réduisant les graphiques Plotly construits au premier rendu de **16 → 2**, soit **−87,5 %** et le calcul serveur initial de **−84,0 %**), la Page `06` garantit :
- **Corrélations appariées exactes** : pour `Immatriculations ↔ Accidents`, affichage exact de la période commune (`2016, 2017 et 2020 — 36 mois communs, lacune 2018–2019`, `7` territoires, `n = 252`, jamais `2004–2023`) et triple lecture (`ρ brut = +0,868`, `Δ1 = +0,356`, `centré intra-territoire = +0,027`) mettant en évidence l'effet de taille territoriale.
- **Sensibilité à la reconstruction avec critères de suffisance** : sur le Tramway (`1` seul mois direct en déc. 2012 vs `157` mois), le verdict est honnêtement qualifié `« Comparaison non concluante — observations officielles insuffisantes ou périodes non comparables »`.

## 8. Prévisions chronologiques & contre-épreuve multi-périodes (Page 07)

La Page `07` expose **6 modèles statistiques mensuels / 5 annuels** sur **7 séries cibles** (sur les 10 modèles / 13 cibles du moteur `src/forecasting/`), sans aucun statut `« Qualifié »` codé en dur :
- La qualification est calculée dynamiquement sur **6 statuts** (`Prévision évaluée avec résultats robustes`, `Prévision évaluée avec réserves`, `Scénario exploratoire`, `Scénario rétrospectif conditionnel`, `Données insuffisantes`, `Prévision non admissible`) selon la cible, le modèle affiché, l'horizon, la fraîcheur et la stabilité multi-périodes.
- La contre-épreuve **4 fenêtres disjointes IPC Transport** (`2022–2023`, `2023–2024`, `2024–2025`, `2025–2026`) reproduit exactement les ratios MAE vs Naïf (`1,402`, `2,292`, `1,000`, `0,994` → **ratio agrégé `1,252`**, `1/4` fenêtres gagnées), justifiant scientifiquement le statut **Scénario exploratoire** (voir [reports/benchmarks/BENCHMARK_PREVISIONS.csv](../reports/benchmarks/BENCHMARK_PREVISIONS.csv)).

![Prévisions et scénarios — Page 07](screenshots/desktop_07_previsions-mobilite.png)

## 9. Validation logicielle, tests & limites scientifiques

- **Tests & lint** : **202 passed, 0 failed, 0 skipped**, couverture combinée `src/ui/pages` **88,27 %**, **0 erreur `ruff check .`**, `pip check` propre, **17/17 invariants KPI** conformes ([VALIDATION_KPI.csv](../reports/validation/VALIDATION_KPI.csv)), **10/10 contrôles d'export** conformes ([VALIDATION_EXPORTS.csv](../reports/validation/VALIDATION_EXPORTS.csv)), **29/29 extrêmes & Tukey** conformes ([VALIDATION_STATISTIQUES_EXTREMES.csv](../reports/validation/VALIDATION_STATISTIQUES_EXTREMES.csv)).
- **Browser E2E Playwright Chromium** : **8/8 pages** validées desktop (`1440×900`) et mobile (`390×844`), **7/7 viewports** (`1920` à `360 px`) à `0 px` de débordement, téléchargements CSV réels vérifiés et mode SIG hors ligne validé à `0` erreur JS.
- **Limites scientifiques restantes** : part structurelle de `93,13 %` de séries non directes (accès mensuel primaire opérateurs non ouvert), pouvoir prédictif limité des séries IPC face à la persistance sur plusieurs régimes, calibration d'incertitude limitée à `20,49 %` des cellules reconstruites, géométries OSM statiques 2026 et tampons euclidiens sans graphe piéton.

Pour la notation indépendante détaillée avant/après (`/100`) : consulter [AUDIT_FINAL.md](../reports/audits/AUDIT_FINAL.md) et [VALIDATION_SCIENTIFIQUE.md](../reports/validation/VALIDATION_SCIENTIFIQUE.md).
