> **Archive historique (v0.3.0 / 2026-12)** — Instantané figé. Pour l'état actuel vérifié des tests et de la couverture, consulter le [README.md](../../README.md) et la CI GitHub Actions.

# Audit statistique complet — Mobility Insights Casablanca–Settat

> Rapport généré automatiquement à partir de `mobilite_casa_settat_final.csv` (conservé intact, sans modification).

## 1. Synthèse structurelle du dataset

| Indicateur d'audit | Valeur vérifiée |
| --- | --- |
| Nombre d'observations (lignes) | 6,724 |
| Nombre de variables (colonnes) | 48 |
| Doublons complets | 0 |
| Doublons sur la clé `(Date, Segment, Zone)` | 0 |
| Dates non parsables | 0 |
| Valeurs infinies (`±inf`) | 0 |
| Couverture temporelle | 1960 – 2026 |
| Nombre de segments analytiques | 16 |
| Nombre de libellés de zones bruts | 33 |
| Nombre de sources de référence | 18 |
| Part officielle directe globale | 6.9 % |
| Part reconstruite / estimée / interpolée globale | 93.1 % |

## 2. Distribution des statuts de fiabilité

| Statut_Donnee | Observations | Part (%) |
| --- | --- | --- |
| Mixte_Reelle_Estimee | 3252 | 48.36 |
| Interpolee | 2856 | 42.47 |
| Reelle_Officielle | 420 | 6.25 |
| Estimee_Modele | 154 | 2.29 |
| Calculee_Donnees_Reelles | 42 | 0.62 |

## 3. Couverture temporelle, complétude mensuelle et saisonnalité par segment

| Segment | Observations | Zones | Début | Fin | Mois couverts / étendue | Complétude mensuelle (%) | Part officielle directe (%) | Part reconstruite / estimée (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Contexte_Demographique | 2568 | 10 | 1960-01 | 2024-12 | 780/780 | 100.0 | 1.2 | 98.8 |
| Parc_Automobile | 2052 | 14 | 1965-01 | 2023-12 | 312/708 | 44.1 | 0.0 | 100.0 |
| Securite_Routiere | 468 | 12 | 2007-01 | 2020-12 | 120/168 | 71.4 | 7.7 | 92.3 |
| Bus_Casa | 312 | 1 | 1997-01 | 2022-12 | 312/312 | 100.0 | 23.1 | 76.9 |
| Reseau_Routier_Terrestre | 240 | 10 | 2017-01 | 2024-12 | 96/96 | 100.0 | 0.0 | 100.0 |
| Contexte_Economique_IPC | 232 | 2 | 2017-01 | 2026-08 | 116/116 | 100.0 | 100.0 | 0.0 |
| Tramway_Casa | 168 | 1 | 2012-01 | 2025-12 | 168/168 | 100.0 | 7.1 | 92.9 |
| Taxi_Casa | 120 | 2 | 2003-01 | 2014-12 | 120/144 | 83.3 | 0.0 | 100.0 |
| Autoroute_A3_A31 | 108 | 1 | 2017-01 | 2025-12 | 108/108 | 100.0 | 0.0 | 100.0 |
| Autoroutes_National_ADM | 84 | 1 | 2019-01 | 2025-12 | 84/84 | 100.0 | 0.0 | 100.0 |
| Train_National_ONCF | 84 | 1 | 2019-01 | 2025-12 | 84/84 | 100.0 | 0.0 | 100.0 |
| TNR_Casa_Settat | 84 | 1 | 2019-01 | 2025-12 | 84/84 | 100.0 | 0.0 | 100.0 |
| Trafic_Routier_Postes_Permanents | 84 | 1 | 2018-01 | 2024-12 | 84/84 | 100.0 | 50.0 | 50.0 |
| Busway_Casa | 60 | 1 | 2021-01 | 2025-12 | 60/60 | 100.0 | 63.3 | 36.7 |
| Train_Regional_ONCF | 36 | 3 | 2023-01 | 2023-12 | 12/12 | 100.0 | 0.0 | 100.0 |
| TCSP_Casa_Combine | 24 | 1 | 2024-01 | 2025-12 | 24/24 | 100.0 | 0.0 | 100.0 |

## 4. Colonnes macroéconomiques et démographiques diffusées (risque de double comptage)

Ces colonnes sont recopiées sur des segments de transport hors de leur segment natif. Le registre centralisé (`src/indicator_registry.py`) restreint impérativement chaque lecture à son **segment natif** afin d'empêcher tout gonflement artificiel d'échantillon ou de corrélation.

| Colonne | Segment natif | Lignes natives | Lignes diffusées (hors natif) | Segments impactés | Risque double comptage |
| --- | --- | --- | --- | --- | --- |
| IPC_Transport_Base2017 | Contexte_Economique_IPC | 232 | 3780 | 12 | Élevé |
| IPC_Carburants_Base2017 | Contexte_Economique_IPC | 232 | 3780 | 12 | Élevé |
| Taux_Chomage_Pct | Contexte_Economique_IPC | 216 | 3804 | 12 | Élevé |
| Taux_Activite_Pct | Contexte_Economique_IPC | 192 | 3720 | 12 | Élevé |
| PIB_Regional_MDH | Contexte_Economique_IPC | 144 | 3108 | 12 | Élevé |
| Population_Totale | Contexte_Demographique | 2568 | 690 | 8 | Élevé |

## 5. Variables constantes et quasi-constantes par segment

| Segment | Variable | Observations valides | Valeurs uniques | Moyenne | CV | Diagnostic |
| --- | --- | --- | --- | --- | --- | --- |
| Tramway_Casa | Temps_Trajet_Moyen_Min | 157 | 1 | 26.67 | 0.0 | Constante (variance nulle) |
| Busway_Casa | Temps_Trajet_Moyen_Min | 22 | 1 | 24.0 | 0.0 | Constante (variance nulle) |
| TNR_Casa_Settat | Temps_Trajet_Moyen_Min | 84 | 1 | 53.0 | 0.0 | Constante (variance nulle) |
| Tramway_Casa | Tarif_Moyen_MAD | 157 | 2 | 6.31 | 0.1145 | Quasi-constante / paliers |
| Busway_Casa | Tarif_Moyen_MAD | 22 | 1 | 8.0 | 0.0 | Constante (variance nulle) |
| Bus_Casa | Tarif_Moyen_MAD | 12 | 1 | 5.0 | 0.0 | Constante (variance nulle) |
| TNR_Casa_Settat | Tarif_Moyen_MAD | 84 | 2 | 33.29 | 0.0449 | Quasi-constante / paliers |
| Autoroute_A3_A31 | Tarif_Moyen_MAD | 108 | 2 | 68.33 | 0.0693 | Quasi-constante / paliers |
| Busway_Casa | Reseau_Km_Reel | 22 | 1 | 24.5 | 0.0 | Constante (variance nulle) |
| TNR_Casa_Settat | Reseau_Km_Reel | 84 | 1 | 67.0 | 0.0 | Constante (variance nulle) |
| Busway_Casa | Nombre_Vehicules_Flotte | 22 | 1 | 40.0 | 0.0 | Constante (variance nulle) |
| Tramway_Casa | Frequence_Passage_Heure | 84 | 1 | 13.33 | 0.0 | Constante (variance nulle) |
| Busway_Casa | Frequence_Passage_Heure | 22 | 1 | 10.91 | 0.0 | Constante (variance nulle) |
| TNR_Casa_Settat | Frequence_Passage_Heure | 84 | 1 | 1.0 | 0.0 | Constante (variance nulle) |
| Tramway_Casa | Recettes_Transport_MDH | 12 | 1 | 117.0 | 0.0 | Constante (variance nulle) |
| Bus_Casa | Recettes_Transport_MDH | 12 | 1 | 518.0 | 0.0 | Constante (variance nulle) |
| Contexte_Demographique | Taux_Urbanisation_Pct | 540 | 201 | 94.11 | 0.0074 | Quasi-constante / paliers |

## 6. Profil exhaustif des 48 colonnes

| Colonne | Type | Valides | Manquantes (%) | Cardinalité | Zéros | Négatifs | Infinis | Min | Max | Extrêmes (IQR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Date | Texte / Catégorielle | 6724 | 0.0 | 800 | 0 | 0 | 0 | — | — | 0 |
| Annee | Numérique | 6724 | 0.0 | 67 | 0 | 0 | 0 | 1960.0 | 2026.0 | 468 |
| Mois | Numérique | 6724 | 0.0 | 12 | 0 | 0 | 0 | 1.0 | 12.0 | 0 |
| Trimestre | Texte / Catégorielle | 6724 | 0.0 | 4 | 0 | 0 | 0 | — | — | 0 |
| Segment | Texte / Catégorielle | 6724 | 0.0 | 16 | 0 | 0 | 0 | — | — | 0 |
| Zone | Texte / Catégorielle | 6724 | 0.0 | 33 | 0 | 0 | 0 | — | — | 0 |
| Reseau_Km_Reel | Numérique | 924 | 86.26 | 40 | 49 | 0 | 0 | 0.0 | 49717.0 | 144 |
| Capacite_Infra | Texte / Catégorielle | 444 | 93.4 | 12 | 0 | 0 | 0 | — | — | 0 |
| Usagers_ou_Vehicules_Jour_Estime | Numérique | 948 | 85.9 | 900 | 49 | 0 | 0 | 0.0 | 419969.4 | 0 |
| Indice_Frequentation_Base100 | Numérique | 768 | 88.58 | 558 | 49 | 0 | 0 | 0.0 | 223.62 | 68 |
| Temps_Trajet_Moyen_Min | Numérique | 420 | 93.75 | 39 | 49 | 0 | 0 | 0.0 | 53.0 | 0 |
| Taux_Saturation_Pct | Numérique | 419 | 93.77 | 267 | 49 | 0 | 0 | 0.0 | 97.0 | 60 |
| Tarif_Moyen_MAD | Numérique | 480 | 92.86 | 11 | 49 | 0 | 0 | 0.0 | 75.0 | 0 |
| Indicateur_Macro_Officiel | Texte / Catégorielle | 6724 | 0.0 | 3227 | 0 | 0 | 0 | — | — | 0 |
| Statut_Donnee | Texte / Catégorielle | 6724 | 0.0 | 5 | 0 | 0 | 0 | — | — | 0 |
| Evenement_Reel_Verifie | Texte / Catégorielle | 17 | 99.75 | 17 | 0 | 0 | 0 | — | — | 0 |
| Source_Reference | Texte / Catégorielle | 6724 | 0.0 | 18 | 0 | 0 | 0 | — | — | 0 |
| Mode_Transport | Texte / Catégorielle | 6724 | 0.0 | 13 | 0 | 0 | 0 | — | — | 0 |
| Niveau_Geographique | Texte / Catégorielle | 6724 | 0.0 | 35 | 0 | 0 | 0 | — | — | 0 |
| Type_Observation | Texte / Catégorielle | 6724 | 0.0 | 4 | 0 | 0 | 0 | — | — | 0 |
| Methode_Estimation | Texte / Catégorielle | 6724 | 0.0 | 26 | 0 | 0 | 0 | — | — | 0 |
| KPI_Estimes | Texte / Catégorielle | 6235 | 7.27 | 21 | 0 | 0 | 0 | — | — | 0 |
| KPI_Calcules | Texte / Catégorielle | 556 | 91.73 | 7 | 0 | 0 | 0 | — | — | 0 |
| Voyageurs_Mois | Numérique | 708 | 89.47 | 660 | 49 | 0 | 0 | 0.0 | 12653956.0 | 0 |
| Variation_Mensuelle_Pct | Numérique | 5259 | 21.79 | 508 | 3129 | 651 | 0 | -81.54 | 538.97 | 1422 |
| Variation_Annuelle_Pct | Numérique | 4467 | 33.57 | 814 | 1827 | 668 | 0 | -92.98 | 690.83 | 918 |
| Nombre_Lignes | Numérique | 480 | 92.86 | 17 | 49 | 0 | 0 | 0.0 | 82.0 | 0 |
| Nombre_Stations | Numérique | 228 | 96.61 | 5 | 49 | 0 | 0 | 0.0 | 109.0 | 0 |
| Nombre_Vehicules_Flotte | Numérique | 552 | 91.79 | 29 | 49 | 0 | 0 | 0.0 | 16050.0 | 120 |
| Routes_Revetues_Km | Numérique | 96 | 98.57 | 5 | 0 | 0 | 0 | 46015.0 | 49717.0 | 12 |
| Frequence_Passage_Heure | Numérique | 214 | 96.82 | 5 | 0 | 0 | 0 | 1.0 | 13.33 | 0 |
| Recettes_Transport_MDH | Numérique | 180 | 97.32 | 15 | 0 | 0 | 0 | 117.0 | 5149.0 | 0 |
| IPC_Transport_Base2017 | Numérique | 4012 | 40.33 | 165 | 0 | 0 | 0 | 93.7 | 138.5 | 0 |
| IPC_Carburants_Base2017 | Numérique | 4012 | 40.33 | 190 | 0 | 0 | 0 | 76.2 | 169.9 | 6 |
| PIB_Regional_MDH | Numérique | 3252 | 51.64 | 7 | 0 | 0 | 0 | 31.3 | 32.3 | 780 |
| Taux_Chomage_Pct | Numérique | 4020 | 40.21 | 10 | 0 | 0 | 0 | 9.2 | 13.3 | 432 |
| Taux_Activite_Pct | Numérique | 3912 | 41.82 | 8 | 0 | 0 | 0 | 43.5 | 46.7 | 0 |
| Population_Totale | Numérique | 3258 | 51.55 | 2474 | 0 | 0 | 0 | 62609.0 | 7776987.0 | 58 |
| Population_Urbaine | Numérique | 540 | 91.97 | 529 | 0 | 0 | 0 | 1000287.0 | 3477591.0 | 0 |
| Taux_Urbanisation_Pct | Numérique | 540 | 91.97 | 201 | 0 | 0 | 0 | 93.45 | 95.8 | 60 |
| Nombre_Menages | Numérique | 1320 | 80.37 | 1207 | 0 | 0 | 0 | 39560.0 | 1032576.0 | 264 |
| Parc_Automobile_Total | Numérique | 468 | 93.04 | 15 | 0 | 0 | 0 | 12692.0 | 4518116.0 | 84 |
| Immatriculations_Nouvelles | Numérique | 1980 | 70.55 | 1100 | 0 | 0 | 0 | 24.0 | 23814.0 | 210 |
| Nombre_Taxis | Numérique | 120 | 98.22 | 10 | 0 | 0 | 0 | 11240.0 | 16050.0 | 0 |
| Nombre_Accidents | Numérique | 468 | 93.04 | 394 | 0 | 0 | 0 | 1.1 | 3385.1 | 80 |
| Nombre_Deces | Numérique | 468 | 93.04 | 190 | 0 | 0 | 0 | 0.1 | 83.8 | 39 |
| Nombre_Blesses_Graves | Numérique | 396 | 94.11 | 248 | 0 | 0 | 0 | 0.1 | 226.6 | 51 |
| Nombre_Blesses_Legers | Numérique | 396 | 94.11 | 348 | 0 | 0 | 0 | 1.0 | 4542.7 | 71 |

## 7. Registre centralisé des indicateurs analytiques

| Indicateur | Colonne CSV | Unité | Nature | Agrégation valide | Granularité géographique | Granularité temporelle | Segments natifs | Fiabilité | Limites statistiques |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Flux journalier (usagers ou véhicules / jour) | Usagers_ou_Vehicules_Jour_Estime | usagers ou véh./j | Flux | mean | Réseau urbain / Corridor / Région | Mensuelle | Tramway_Casa, Busway_Casa, Bus_Casa, TNR_Casa_Settat, Train_Regional_ONCF, Autoroute_A3_A31, Trafic_Routier_Postes_Permanents | Mixte majoritaire (bilans annuels officiels + désagrégation saisonnière empirique) ; TNR et Busway estimés. | Unités hétérogènes (voyageurs vs véhicules) : ne jamais sommer entre TC et routes ; saisonnalité mensuelle en grande partie reconstruite. |
| Voyageurs mensuels (transports collectifs) | Voyageurs_Mois | voyageurs/mois | Flux | sum | Ville / Corridor / Province ONCF | Mensuelle | Tramway_Casa, Busway_Casa, Bus_Casa, TNR_Casa_Settat, Train_Regional_ONCF | Mixte sur Tramway/Bus (totaux annuels officiels conservés), Estimée sur TNR et Busway. | Exclure impérativement TCSP_Casa_Combine et Train_National_ONCF pour éviter tout double comptage. |
| Indice de fréquentation (Base 100) | Indice_Frequentation_Base100 | Base 100 | Indice | mean | Réseau / Corridor / Région | Mensuelle | Tramway_Casa, Busway_Casa, Bus_Casa, TNR_Casa_Settat, Train_Regional_ONCF, Autoroute_A3_A31, Trafic_Routier_Postes_Permanents | Dérivé des séries de flux mensuels (officielles, mixtes ou modélisées selon le segment). | Un indice Base 100 ne s'additionne jamais ; la période de référence diffère selon la date d'ouverture du réseau. |
| Taux de saturation (%) | Taux_Saturation_Pct | % | Taux | mean | Ville (Casablanca) / Corridor Casa–Berrechid–Settat | Mensuelle | Tramway_Casa, Busway_Casa, TNR_Casa_Settat, Autoroute_A3_A31 | Mixte sur Tramway/A3–A31, Estimée sur TNR/Busway ; 1 valeur manquante (Tramway 2012-12). | Corrélation mécanique partielle avec les volumes journaliers à capacité constante ; ne jamais sommer. |
| Temps moyen de trajet (min) | Temps_Trajet_Moyen_Min | minutes | Taux | mean | Ville (Casablanca) / Corridor Casa–Berrechid–Settat | Mensuelle | Tramway_Casa, Busway_Casa, TNR_Casa_Settat, Autoroute_A3_A31 | Seul le corridor Autoroute_A3_A31 présente une variabilité mensuelle (35 valeurs distinctes). | Quasi-constant (1 valeur unique) sur Tramway (26,67 min), Busway (24,0 min) et TNR (53,0 min) : variance nulle hors A3–A31. |
| Tarif moyen (MAD) | Tarif_Moyen_MAD | MAD | Taux | mean | Réseau / Corridor | Mensuelle (paliers tarifaires) | Tramway_Casa, Busway_Casa, Bus_Casa, TNR_Casa_Settat, Autoroute_A3_A31 | Tarifs officiels opérateurs (paliers discrets : 1 à 2 valeurs uniques par réseau). | Variable par paliers à très faible cardinalité : corrélation linéaire fragile sans contrôle des changements structurels. |
| Linéaire d'infrastructure (km) | Reseau_Km_Reel | km | Stock | last | Réseau / Province / Région | Mensuelle (stock par paliers) | Tramway_Casa, Busway_Casa, Bus_Casa, TNR_Casa_Settat, Autoroute_A3_A31, Reseau_Routier_Terrestre | Officielle / Mixte (paliers lors des extensions T1–T4, BW1–BW2, A31). | Variable de STOCK : ne jamais sommer entre mois ; ne pas mélanger linéaire routier classé et linéaire tramway. |
| Flotte en exploitation (véhicules / rames / taxis) | Nombre_Vehicules_Flotte | unités | Stock | last | Ville / Grand Casablanca | Mensuelle (stock) | Tramway_Casa, Busway_Casa, Bus_Casa, Taxi_Casa | Officielle / Mixte (Casa Transports, Cour des Comptes, Wilaya). | Variable de STOCK aux unités hétérogènes (rames de tramway vs bus vs taxis) : analyser par mode séparément. |
| Fréquence de passage (véh. ou trains / heure) | Frequence_Passage_Heure | passages/h | Taux | mean | Réseau / Corridor | Mensuelle (paliers d'offre) | Tramway_Casa, Busway_Casa, TNR_Casa_Settat | Données d'offre opérateurs (Casa Transports, ONCF). | Évolue par paliers lors des changements de grille horaire ou d'acquisition de rames. |
| Recettes de transport (MDH) | Recettes_Transport_MDH | MDH | Flux | mean | Réseau / National (ONCF, ADM) | Annuelle répétée mensuellement | Tramway_Casa, Bus_Casa, Train_National_ONCF, Autoroutes_National_ADM | Bilans financiers officiels (ONCF/AMMC, ADM, Cour des Comptes), répétés en paliers annuels. | Série en paliers annuels (6–7 valeurs uniques sur ONCF/ADM, 1 valeur sur Tramway/Bus) : ne pas sommer sur 12 mois. |
| IPC Transport (Base 100 = 2017) | IPC_Transport_Base2017 | Base 2017 | Indice | mean | Ville (Casablanca, Settat) | Mensuelle (2017-01 à 2026-08) | Contexte_Economique_IPC | 100 % Réelle officielle (HCP Base de Données Statistiques, 232 obs.). | Diffusée (broadcast) sur d'autres segments dans le CSV brut : toujours extraire depuis Contexte_Economique_IPC. |
| IPC Carburants (Base 100 = 2017) | IPC_Carburants_Base2017 | Base 2017 | Indice | mean | Ville (Casablanca, Settat) | Mensuelle (2017-01 à 2026-08) | Contexte_Economique_IPC | 100 % Réelle officielle (HCP, 232 obs.). | Composante majeure de l'IPC Transport (forte colinéarité mécanique avec IPC_Transport_Base2017). |
| Taux de chômage régional (%) | Taux_Chomage_Pct | % | Taux | mean | Région / Ville (rattaché IPC) | Annuelle/trimestrielle répétée mensuellement | Contexte_Economique_IPC | Indicateur macro HCP diffusé sur plusieurs segments ; lire uniquement depuis le segment natif. | Valeurs répétées par année/période : faible nombre de degrés de liberté effectifs. |
| Taux d'activité régional (%) | Taux_Activite_Pct | % | Taux | mean | Région / Ville (rattaché IPC) | Annuelle répétée mensuellement | Contexte_Economique_IPC | Indicateur macro HCP ; lire exclusivement sur son segment natif. | Valeurs répétées mensuellement ; ne jamais agréger sur l'ensemble des segments du CSV. |
| Part du PIB régional dans le PIB national (%) | PIB_Regional_MDH | % du PIB national | Taux | mean | Région Casablanca–Settat | Annuelle répétée mensuellement | Contexte_Economique_IPC | Comptes régionaux HCP (paliers annuels). | Anomalie de nommage détectée lors de l'audit : l'unité réelle est un pourcentage (31,3–32,3 %), pas des MDH. Très faible variance. |
| Population totale (RGPH) | Population_Totale | habitants | Stock | last | Préfecture / Province / Grand Casablanca | Mensuelle (98,8 % interpolée PCHIP entre 5 recensements) | Contexte_Demographique | 30 points de recensement officiels RGPH + 2 538 interpolations PCHIP. | Variable de STOCK hautement autocorrélée et interpolée : risque élevé de corrélation fallacieuse avec toute série tendancielle. |
| Taux d'urbanisation (%) | Taux_Urbanisation_Pct | % | Taux | mean | Grand Casablanca | Mensuelle (interpolée intercensitaire) | Contexte_Demographique | RGPH HCP + interpolation intercensitaire PCHIP. | Disponible uniquement sur Grand Casablanca (540 obs., 93,45–95,80 %) : série monotone quasi-déterministe. |
| Parc automobile en circulation (stock) | Parc_Automobile_Total | véhicules | Stock | last | Province / Grand Casablanca / National | Paliers pluri-annuels (3 à 6 valeurs uniques par zone) | Parc_Automobile | Mixte NARSA/METL/DRET (paliers historiques avec lacunes). | Variable de STOCK en paliers : ne jamais sommer entre mois ; préférer Immatriculations_Nouvelles pour l'analyse mensuelle. |
| Nouvelles immatriculations mensuelles | Immatriculations_Nouvelles | véhicules/mois | Flux | sum | Province / Préfecture / Sous-zones Casablanca | Mensuelle (jusqu'à 240 mois continus) | Parc_Automobile | Mixte (totaux annuels officiels NARSA/METL + désagrégation mensuelle). | Ne jamais sommer Casablanca-Settat avec les provinces individuelles ni doubler Casablanca avec ses 4 sous-zones. |
| Accidents corporels de la route | Nombre_Accidents | accidents/mois | Flux | sum | Province / Préfecture / Région | Mensuelle (2007–2013 & 2016–2020, lacune 2014–2015) | Securite_Routiere | Réelle officielle (36 obs.) + Mixte NARSA/MTL (384 obs.) + Interpolée (48 obs.). | Valeurs décimales issues de désagrégations mensuelles ; rupture 2014–2015 et changement de nomenclature territoriale. |
| Décès routiers | Nombre_Deces | décès/mois | Flux | sum | Province / Préfecture / Région | Mensuelle (2007–2013 & 2016–2020) | Securite_Routiere | NARSA / MTL / Gendarmerie Royale / HCP. | Mêmes limites de lacunes temporelles (2014–2015) et de désagrégation que Nombre_Accidents. |
| Blessés graves routiers | Nombre_Blesses_Graves | blessés graves/mois | Flux | sum | Province / Préfecture / Région | Mensuelle (2016–2020 principalement) | Securite_Routiere | MTL / NARSA Bilans Provinciaux. | Non renseigné sur une partie de la période historique 2007–2013. |

## 8. Risques méthodologiques critiques identifiés & garde-fous intégrés

1. **Double comptage multimodal (`TCSP_Casa_Combine`)** : ce segment additionne `Tramway_Casa` et `Busway_Casa`. Il est exclu par défaut de toute agrégation multi-segments.
2. **Mélange d'échelles nationales et régionales** : `Train_National_ONCF`, `Autoroutes_National_ADM` et les zones `Maroc (National)` / `Morocco (National)` / `Maroc (Réseau Routier National)` sont isolés en tant que benchmarks nationaux et exclus par défaut des analyses régionales.
3. **Double comptage hiérarchique territorial** : `Casablanca-Settat` (agrégat régional) et les 4 sous-zones de Casablanca (`Casa-Anfa`, `Aïn Sebaâ–Hay Mohammadi`, etc.) ne doivent jamais être sommés avec les provinces individuelles.
4. **Libellé trompeur `PIB_Regional_MDH`** : les valeurs observées (`31,30` à `32,30`) correspondent à la **part du PIB régional dans le PIB national (%)**, et non à un montant en millions de dirhams. Le CSV original est conservé intact et l'unité réelle (%) est documentée dans le registre.
5. **Zéros pré-ouverture** : 49 lignes nulles précèdent la mise en service réelle (`Tramway_Casa` 2012-01..2012-11 et `Busway_Casa` 2021-01..2024-02). Les calculs de moyennes, variances et séries temporelles excluent ces zéros pré-ouverture sans jamais imputer `NaN -> 0`.
6. **Saisonnalité reconstruite vs observée** : seuls `Contexte_Economique_IPC` (232/232 officiels), `Bus_Casa` (72/312 officiels), `Trafic_Routier_Postes_Permanents` (42/84 calculés sur données réelles) et `Securite_Routiere` (36/468 officiels) possèdent des variations mensuelles directement mesurées ; la majorité des autres séries mensuelles résultent d'une désagrégation saisonnière ou d'une interpolation. Chaque résultat statistique affiche explicitement la part officielle vs reconstruite.
7. **Stocks vs flux** : `Parc_Automobile_Total`, `Population_Totale`, `Longueur_Reseau_Km`, `Nombre_Vehicules_Parc` et `Nombre_Stations` sont des variables de stock (agrégation par dernière valeur ou moyenne, jamais par somme mensuelle).
8. **Séries trop courtes pour STL** : `Busway_Casa` ne compte que 22 mois actifs (`< 24`), rendant une décomposition saisonnière annuelle STL non défendable ; le moteur bloque automatiquement STL et informe l'utilisateur.
