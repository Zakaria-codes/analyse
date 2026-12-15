# Audit de Référence de la Reconstruction Historique — Mobility Insights Casablanca–Settat

> **Généré automatiquement** le 2026-12-15 12:04 UTC à partir du fichier immuable `mobilite_casa_settat_final.csv`.  
> **Empreinte SHA-256 (CSV original)** : `319a51493e65956644e8a98e065da75d8efdc348588f48228b879bac3202ca46`

---

## 1. Synthèse exécutive et empreinte d'intégrité

- **Dimensions du jeu de données original** : **6,724 observations × 48 colonnes** (`0` doublon exact, `0` doublon sur la clé `(Date, Segment, Zone)`).
- **Observations officielles ou calculées sur données réelles** : **462 lignes (6.87 %)** — strictement protégées et verrouillées.
- **Observations reconstruites (Mixtes, Interpolées, Estimées par modèle)** : **6262 lignes (93.13 %)**.
- **Principe fondamental** : aucune reconstruction ne peut augmenter le taux d'authenticité (6.87 %) sans apport de nouvelles données officielles vérifiées. L'objectif est d'améliorer la **rigueur méthodologique**, la **cohérence comptable et physique**, la **validation empirique**, la **quantification d'incertitude** et la **traçabilité au niveau indicateur**.

### Répartition exacte des statuts (`Statut_Donnee`)

| Statut_Donnee | Observations | Part (%) |
| --- | --- | --- |
| Mixte_Reelle_Estimee | 3252 | 48.36 |
| Interpolee | 2856 | 42.47 |
| Reelle_Officielle | 420 | 6.25 |
| Estimee_Modele | 154 | 2.29 |
| Calculee_Donnees_Reelles | 42 | 0.62 |


### Nuance de provenance au niveau indicateur (Phase 2)

L'inspection conjointe de `Statut_Donnee`, `KPI_Estimes` et `KPI_Calcules` montre que **69 lignes** classées `Reelle_Officielle` comportent néanmoins des colonnes auxiliaires estimées ou diffusées (notamment `Population_Totale(interp_RGPH)` et `Temps_Trajet_Moyen_Min`). Inversement, certaines colonnes structurelles (`Tarif_Moyen_MAD`, `Reseau_Km_Reel`, `Nombre_Stations`) portées par des lignes `Mixte_Reelle_Estimee` correspondent à des paliers officiels opérateurs. Le module `src/reconstruction/provenance.py` distingue donc explicitement la provenance au niveau cellule.

---

## 2. Inventaire complet des 28 indicateurs numériques

| Indicateur | Famille | Classe | Unité | Période (natif) | Obs. (natif) | Officielles | Reconstruites | Manq. natif (%) | Contrainte annuelle | Décimales interdites |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Voyageurs_Mois | passenger_demand | additive_flow | voyageurs/mois | 1997-01 → 2025-12 | 708 | 122 | 586 | 7.8 | sum | 0 |
| Usagers_ou_Vehicules_Jour_Estime | road_traffic | daily_flow_rate | usagers ou véh./j | 1997-01 → 2025-12 | 948 | 164 | 784 | 9.2 | calendar_weighted_mean | 0 |
| Nombre_Accidents | road_safety | count_flow | accidents/mois | 2007-01 → 2020-12 | 468 | 36 | 432 | 0.0 | sum | 393 |
| Nombre_Deces | road_safety | count_flow | décès/mois | 2007-01 → 2020-12 | 468 | 36 | 432 | 0.0 | sum | 401 |
| Nombre_Blesses_Graves | road_safety | count_flow | blessés graves/mois | 2007-01 → 2020-12 | 396 | 12 | 384 | 15.4 | sum | 352 |
| Nombre_Blesses_Legers | road_safety | count_flow | blessés légers/mois | 2007-01 → 2020-12 | 396 | 12 | 384 | 15.4 | sum | 344 |
| Population_Totale | demographic | stock_count | habitants | 1960-01 → 2024-12 | 2568 | 30 | 2538 | 0.0 | census_anchor | 0 |
| Population_Urbaine | demographic | stock_count | habitants | 1960-01 → 2004-12 | 540 | 5 | 535 | 79.0 | census_anchor | 0 |
| Taux_Urbanisation_Pct | demographic | rate_ratio | % | 1960-01 → 2004-12 | 540 | 5 | 535 | 79.0 | census_anchor | 0 |
| Nombre_Menages | demographic | stock_count | ménages | 2004-01 → 2024-12 | 1320 | 20 | 1300 | 48.6 | census_anchor | 0 |
| Immatriculations_Nouvelles | vehicle_fleet | count_flow | véhicules/mois | 2004-01 → 2023-12 | 1980 | 0 | 1980 | 3.5 | sum | 0 |
| Parc_Automobile_Total | vehicle_fleet | stock_count | véhicules | 2004-01 → 2023-12 | 468 | 0 | 468 | 77.2 | none | 0 |
| Nombre_Vehicules_Flotte | infrastructure | infrastructure_stock | unités | 2003-01 → 2025-12 | 552 | 122 | 430 | 16.4 | none | 0 |
| Nombre_Taxis | infrastructure | infrastructure_stock | taxis | 2003-01 → 2014-12 | 120 | 0 | 120 | 0.0 | none | 0 |
| Reseau_Km_Reel | infrastructure | infrastructure_stock | km | 1997-01 → 2025-12 | 924 | 122 | 802 | 7.2 | none | 0 |
| Routes_Revetues_Km | infrastructure | infrastructure_stock | km | 2017-01 → 2024-12 | 96 | 0 | 96 | 60.0 | none | 0 |
| Nombre_Lignes | infrastructure | infrastructure_stock | lignes | 1997-01 → 2025-12 | 480 | 122 | 358 | 23.1 | none | 0 |
| Nombre_Stations | infrastructure | infrastructure_stock | stations | 2012-01 → 2025-12 | 228 | 50 | 178 | 0.0 | none | 0 |
| Tarif_Moyen_MAD | tariff | price_tariff | MAD | 2012-01 → 2025-12 | 480 | 50 | 430 | 42.9 | none | 0 |
| IPC_Transport_Base2017 | economic | economic_index | Base 2017 | 2017-01 → 2026-08 | 232 | 232 | 0 | 0.0 | mean | 0 |
| IPC_Carburants_Base2017 | economic | economic_index | Base 2017 | 2017-01 → 2026-08 | 232 | 232 | 0 | 0.0 | mean | 0 |
| PIB_Regional_MDH | economic | rate_ratio | % du PIB national (anomalie d'intitulé CSV) | 2017-01 → 2024-12 | 144 | 144 | 0 | 37.9 | none | 0 |
| Taux_Chomage_Pct | economic | rate_ratio | % | 2017-01 → 2025-12 | 216 | 216 | 0 | 6.9 | none | 0 |
| Taux_Activite_Pct | economic | rate_ratio | % | 2017-01 → 2024-12 | 192 | 192 | 0 | 17.2 | none | 0 |
| Temps_Trajet_Moyen_Min | operational | operational_indicator | minutes | 2012-01 → 2025-12 | 420 | 50 | 370 | 0.0 | none | 0 |
| Taux_Saturation_Pct | operational | rate_ratio | % | 2012-01 → 2025-12 | 419 | 49 | 370 | 0.2 | none | 0 |
| Frequence_Passage_Heure | operational | operational_indicator | passages/h | 2019-01 → 2025-12 | 214 | 0 | 214 | 65.7 | none | 0 |
| Recettes_Transport_MDH | operational | additive_flow | MDH (palier annuel) | 2012-01 → 2025-12 | 180 | 12 | 168 | 72.2 | none | 0 |


---

## 3. Faiblesses et incohérences méthodologiques détectées

### 3.1 Violations d'intégralité et dérive des bilans annuels (`Securite_Routiere`)

Les quatre variables de comptage de sécurité routière présentent **1 490 cellules décimales impossibles** (ex. `104,3` accidents ou `2,4` décès) dues à une désagrégation proportionnelle arrondie à 1 décimale sans arrondi entier conservateur :

| Indicateur | Segments | Obs. valides | Valeurs décimales | Part décimale (%) |
| --- | --- | --- | --- | --- |
| Nombre_Accidents | Securite_Routiere | 468 | 393 | 84.0 |
| Nombre_Deces | Securite_Routiere | 468 | 401 | 85.7 |
| Nombre_Blesses_Graves | Securite_Routiere | 396 | 352 | 88.9 |
| Nombre_Blesses_Legers | Securite_Routiere | 396 | 344 | 86.9 |


Conséquence directe : **91 séries zone × année × indicateur** dans `Securite_Routiere` ne somment même plus exactement à un entier annuel (écarts de ±0,1 à ±0,4, par ex. `Casablanca-Settat 2017 = 27 573,8` au lieu de `27 574`). De plus, en 2020, la somme des 9 provinces vaut `29 328,6` contre `29 329,0` pour la région (`+0,4` d'erreur d'arrondi).

### 3.2 Effet escalier Décembre → Janvier et saisonnalité artificielle (Pro-rata sans Denton-Cholette)

La désagrégation annuelle année par année par profil saisonnier fixe crée des **sauts artificiels en janvier** (*step problem*) lorsque les totaux annuels évoluent d'une année à l'autre, ainsi que des profils mensuels quasi identiques d'une année à l'autre (ex. `Autoroutes_National_ADM` : écart-type des parts = `0,00000`, corrélation interannuelle = `1,0000`) :

| Segment | Zone | Indicateur | n | |MoM| Jan (%) | |MoM| Fév–Déc (%) | Ratio Jan/Autres | Écart-type parts mens. | Corr. profil N/N+1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tramway_Casa | Casablanca | Voyageurs_Mois | 157 | 21.56 | 9.0 | 2.4 | 0.00731 | 0.748 |
| Bus_Casa | Grand Casablanca | Voyageurs_Mois | 288 | 41.66 | 8.4 | 4.96 | 0.00563 | 0.7939 |
| Autoroute_A3_A31 | Casa-Berrechid-Settat | Usagers_ou_Vehicules_Jour_Estime | 108 | 5.51 | 6.64 | 0.83 | 0.00679 | 0.831 |
| Autoroutes_National_ADM | Maroc (National) | Usagers_ou_Vehicules_Jour_Estime | 48 | 6.25 | 4.33 | 1.44 | 0.0 | 1.0 |
| Train_National_ONCF | Maroc (National) | Voyageurs_Mois | 60 | 19.54 | 11.72 | 1.67 | 0.01073 | 0.7255 |
| TNR_Casa_Settat | Casa-Berrechid-Settat | Voyageurs_Mois | 84 | 14.41 | 10.38 | 1.39 | 0.00908 | 0.6389 |
| Trafic_Routier_Postes_Permanents | Region Casablanca-Settat | Usagers_ou_Vehicules_Jour_Estime | 84 | 34.23 | 14.21 | 2.41 | 0.01219 | 0.1803 |
| Securite_Routiere | Casablanca-Settat | Nombre_Accidents | 36 | 10.43 | 18.72 | 0.56 | 0.01142 | 0.7585 |
| Parc_Automobile | Mohammedia | Immatriculations_Nouvelles | 240 | 22.12 | 5.96 | 3.71 | 0.00459 | 0.9154 |


- Sur `Tramway_Casa`, la variation absolue moyenne décembre→janvier est **2,4× plus forte** que les variations intra-annuelles.
- Sur `Bus_Casa`, l'effet escalier atteint **5,0×** (41,66 % vs 8,40 %).
- Sur `Trafic_Routier_Postes_Permanents`, la complétion annuelle introduit un saut moyen janvier de **34,23 %** contre 14,21 % le reste de l'année.
- La méthode de **Denton-Cholette (1971/1984)** est spécifiquement conçue pour éliminer ce saut artificiel tout en conservant exactement les bilans annuels officiels.

### 3.3 Réconciliation multimodale `TCSP_Casa_Combine` vs `Tramway_Casa + Busway_Casa`

| Année | Tramway | Busway | Tram+Busway | TCSP_Combine | Écart annuel | Écart mensuel max |
| --- | --- | --- | --- | --- | --- | --- |
| 2024 | 59,540,001 | 15,683,119 | 75,223,120 | NaN (manquant) | N/A | N/A |
| 2025 | 85,800,002 | 24,200,000 | 110,000,002 | 110,000,000 | -2 | 520.0 |


En 2025, `Tramway_Casa` (`85 800 002`) + `Busway_Casa` (`24 200 000`) ne coïncide pas exactement avec `TCSP_Casa_Combine` (`110 000 000`), avec un écart mensuel atteignant **520 voyageurs**. En 2024, `TCSP_Casa_Combine` est manquant (`NaN`) et n'est pas inventé sans bilan combiné officiel publié.

### 3.4 Anomalie d'unité et de diffusion sur `PIB_Regional_MDH`

- **Valeurs observées** : `[31.3, 31.4, 31.8, 32.0, 32.1, 32.2, 32.3]` — il s'agit manifestement de la **part (%) de la région Casablanca–Settat dans le PIB national** (31,3 % à 32,3 %) et **non d'un PIB en millions de dirhams (MDH)**.
- **Diffusion statique incohérente** : la valeur `32,3` est copiée statiquement sur **1908 lignes** de `Contexte_Demographique` (1994–2024), créant deux valeurs distinctes la même année dans le CSV brut pour les années `[2015, 2016, 2017, 2019, 2022, 2023]`.
- **Décision scientifique** : conformément au principe de non-fabrication documentaire, aucune conversion synthétique en MDH n'est inventée ; l'anomalie est formellement documentée et les valeurs originales sont préservées.

### 3.5 Indicateurs opérationnels constants ou quasi-constants (non reconstructibles)

Les indicateurs suivants ne présentent aucune variabilité mensuelle exploitable ou évoluent par paliers discrets opérateurs. Conformément à la Phase 3.7, **aucune variabilité artificielle n'y sera injectée** :

| Indicateur | Segment | Obs. > 0 | Valeurs uniques | Plage |
| --- | --- | --- | --- | --- |
| Nombre_Vehicules_Flotte | Busway_Casa | 22 | 1 | 40.00–40.00 |
| Reseau_Km_Reel | Busway_Casa | 22 | 1 | 24.50–24.50 |
| Reseau_Km_Reel | TNR_Casa_Settat | 84 | 1 | 67.00–67.00 |
| Reseau_Km_Reel | TCSP_Casa_Combine | 24 | 1 | 98.00–98.00 |
| Nombre_Lignes | Busway_Casa | 22 | 1 | 2.00–2.00 |
| Nombre_Stations | Busway_Casa | 22 | 1 | 42.00–42.00 |
| Tarif_Moyen_MAD | Tramway_Casa | 157 | 2 | 6.00–8.00 |
| Tarif_Moyen_MAD | Busway_Casa | 22 | 1 | 8.00–8.00 |
| Tarif_Moyen_MAD | Bus_Casa | 12 | 1 | 5.00–5.00 |
| Tarif_Moyen_MAD | TNR_Casa_Settat | 84 | 2 | 32.00–35.00 |
| Tarif_Moyen_MAD | Autoroute_A3_A31 | 108 | 2 | 65.00–75.00 |
| Tarif_Moyen_MAD | TCSP_Casa_Combine | 12 | 1 | 8.00–8.00 |
| Temps_Trajet_Moyen_Min | Tramway_Casa | 157 | 1 | 26.67–26.67 |
| Temps_Trajet_Moyen_Min | Busway_Casa | 22 | 1 | 24.00–24.00 |
| Temps_Trajet_Moyen_Min | TNR_Casa_Settat | 84 | 1 | 53.00–53.00 |
| Frequence_Passage_Heure | Tramway_Casa | 84 | 1 | 13.33–13.33 |
| Frequence_Passage_Heure | Busway_Casa | 22 | 1 | 10.91–10.91 |
| Frequence_Passage_Heure | Bus_Casa | 24 | 2 | 3.00–4.62 |
| Frequence_Passage_Heure | TNR_Casa_Settat | 84 | 1 | 1.00–1.00 |
| Recettes_Transport_MDH | Tramway_Casa | 12 | 1 | 117.00–117.00 |
| Recettes_Transport_MDH | Bus_Casa | 12 | 1 | 518.00–518.00 |


### 3.6 Dates d'ouverture d'infrastructure documentées

| Segment | Ouverture documentée | Lignes pré-ouverture | Violations (> 0) |
| --- | --- | --- | --- |
| Tramway_Casa | 2012-12 | 11 | 0 |
| Busway_Casa | 2024-03 | 38 | 0 |
| TCSP_Casa_Combine | 2024-03 | 2 | 0 |


Aucune valeur de flux positive avant mise en service commerciale n'est détectée (`0` violation sur Tramway T1 avant 2012-12 et sur Busway BW1–BW2 avant 2024-03).

---

## 4. Bancs de séries officielles disponibles pour la validation empirique (Phase 4)

| Famille | Segment / Zone | Statut | n | Période | Usage validation |
| --- | --- | --- | --- | --- | --- |
| Demande TC (Voyageurs_Mois) | Bus_Casa — Grand Casablanca | Reelle_Officielle | 72 | 2006–2007, 2010–2013 (6 années complètes) | Masquage (1m, 3m, 6m, 12m) + Désagrégation annuelle→mensuelle (CV croisée) |
| Trafic routier (TMJ véh./j) | Trafic_Routier_Postes_Permanents — Région | Calculee_Donnees_Reelles | 42 | 2018–2024 (dont 24 mois continus 2021–2022 + 10 mois 2024) | Masquage (1m, 3m, 6m) + Désagrégation TMJA pondérée jours calendaires |
| Sécurité routière (Accidents & Décès) | Securite_Routiere — Grand Casablanca | Reelle_Officielle | 36 | 2007, 2012–2013 (3 années complètes) | Masquage (1m, 3m, 6m) + Désagrégation entière Hamilton + Denton-Cholette |
| Indices économiques (IPC Transport & Carburants) | Contexte_Economique_IPC — Casablanca & Settat | Reelle_Officielle | 232 | 2017-01 → 2026-08 (116 mois × 2 villes) | Masquage (1m, 3m, 6m, 12m, 24m) + Désagrégation annuelle & Chow-Lin auxiliaire |
| Démographie (Population_Totale) | Contexte_Demographique — 4 territoires multi-RGPH | Reelle_Officielle | 30 | 1960, 1971, 1982, 1994, 2004, 2014, 2024 (10 points intérieurs) | Validation croisée Leave-One-Interior-Census-Out (Linéaire vs Log-linéaire vs PCHIP vs Log-PCHIP) |


Ces 5 familles officielles permettent de conduire des expériences rigoureuses de **masquage de données réelles** et de **désagrégation annuelle→mensuelle** sans jamais fabriquer de référence synthétique.
