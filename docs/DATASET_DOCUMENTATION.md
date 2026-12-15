# Documentation du Dataset — `mobilite_casa_settat_final.csv`

## 1. Caractéristiques vérifiées

- **Dimensions** : **6 724 lignes × 48 colonnes** (encodage UTF-8 BOM).
- **Période** : **1960-01 → 2026-08** (67 années civiles, fréquence mensuelle).
- **Intégrité structurelle** : `0` doublon complet, `0` doublon sur la clé `(Date, Segment, Zone)`, `0` date invalide, `0` valeur infinie (`±inf`), `0` valeur négative inattendue hors taux de variation.
- **Segments analytiques** : `16` segments couvrant `33` libellés de zones normalisés via `data/geographic/territory_mapping.csv`.

## 2. Répartition exacte des statuts de fiabilité

| Statut (`Statut_Donnee`) | Observations | Part (%) | Nature méthodologique |
| --- | --- | --- | --- |
| `Mixte_Reelle_Estimee` | 3 252 | 48,36 % | Totaux annuels officiels désagrégés mensuellement |
| `Interpolee` | 2 856 | 42,47 % | Interpolations intercensitaires (PCHIP RGPH) ou séries lissées |
| `Reelle_Officielle` | 420 | 6,25 % | Observations mensuelles directes officielles (IPC HCP, comptages, bus, sécurité) |
| `Estimee_Modele` | 154 | 2,29 % | Estimations par modèle calibré |
| `Calculee_Donnees_Reelles` | 42 | 0,62 % | Indicateurs dérivés directement de comptages réels |
| **Total non direct (Mixte + Interpolée + Estimée)** | **6 262** | **93,13 %** | **Limitation majeure affichée sur toute la plateforme** |

## 3. Règles strictes d'agrégation et garde-fous

1. **Stock vs Flux vs Taux** :
   - *Flux* (`Voyageurs_Mois`, `Immatriculations_Nouvelles`, `Nombre_Accidents`, `Nombre_Deces`, `Nombre_Blesses_Graves`) : agrégation annuelle par **somme** (`sum`).
   - *Stocks* (`Population_Totale`, `Parc_Automobile_Total`, `Reseau_Km_Reel`, `Nombre_Vehicules_Flotte`, `Nombre_Stations`) : agrégation par **dernière observation** (`last`), jamais sommés entre mois.
   - *Taux & indices* (`Taux_Saturation_Pct`, `IPC_Transport_Base2017`, `IPC_Carburants_Base2017`, `Taux_Chomage_Pct`, `Indice_Frequentation_Base100`) : **moyenne** (`mean`).
2. **Anti-double comptage** :
   - Exclure `TCSP_Casa_Combine` (somme `Tramway_Casa` + `Busway_Casa`).
   - Isoler `Train_National_ONCF`, `Autoroutes_National_ADM` et les zones `Maroc (National)` / `Morocco (National)` / `Maroc (Réseau Routier National)`.
   - Ne jamais additionner les totaux régionaux (`Casablanca-Settat`, `Grand Casablanca`) ni les 4 sous-zones de Casablanca avec les provinces individuelles.
3. **Colonnes macro diffusées (broadcast)** : `IPC_Transport_Base2017`, `IPC_Carburants_Base2017`, `Taux_Chomage_Pct`, `Taux_Activite_Pct`, `PIB_Regional_MDH` et `Population_Totale` sont lues uniquement sur leurs segments natifs (`Contexte_Economique_IPC`, `Contexte_Demographique`).
4. **Anomalie de nommage documentée** : `PIB_Regional_MDH` stocke la **part du PIB régional dans le PIB national (%)** (`31,30 %` à `32,30 %`) et non un montant en MDH. Le CSV original est conservé intact et l'unité réelle est corrigée dans le registre.
5. **Zéros pré-ouverture** : 49 lignes nulles (`Tramway_Casa` 2012-01..2012-11, `Busway_Casa` 2021-01..2024-02) sont exclues des moyennes et modèles sans jamais convertir `NaN → 0`.

Pour le profil complet des 48 colonnes, consulter `reports/statistical_audit.md`.
