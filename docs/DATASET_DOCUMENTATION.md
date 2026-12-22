# Documentation du Dataset Consolidé — `mobilite_casa_settat_final.csv`

## 1. Caractéristiques vérifiées (CSV brut strictement intact)

- **Fichier brut immuable** : `mobilite_casa_settat_final.csv` (`v1.1.0`, strictement préservé en lecture seule) :
  - **SHA-256 canonique LF** : `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`
  - **SHA-256 Windows CRLF** : `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706`
  - **Dimensions** : **6 724 lignes × 48 colonnes** (UTF-8), période **1960-01 → 2026-08** (`16` segments, `33` libellés de zones).
- **Intégrité structurelle & physique** : `0` doublon complet, `0` doublon `(Date, Segment, Zone)`, `0` date invalide, `0` valeur `±inf`, `0` comptage décimal interdit, `0` écart TCSP 2025, `0` écart géographique régional sécurité routière.
- **Couche analytique dérivée réversible (`src/derived_layer.py`, `data/derived/`)** : applique en mémoire sans altérer le CSV brut la correction des **515 taux d'urbanisation** interpolés (`0` ligne officielle modifiée) et les variations exactes sur décalages calendaires (`Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct`, `Base_Variation_Recalculee`), exposées dans l'**Export analytique (55 col.)** de la Page `08`.

## 2. Qualification de la provenance en 9 catégories (`src/provenance.py`)

Une colonne listée dans `KPI_Estimes` **n'hérite jamais** du statut officiel de sa ligne (ex. `Temps_Trajet_Moyen_Min = 26,67` sur `Tramway_Casa` déc. 2012). Les **49 zéros structurels pré-ouverture** (`11` mois Tramway avant déc. 2012 + `38` mois Busway avant mars 2024) sont explicitement séparés des mesures actives de service, tandis que les vrais zéros observés après ouverture (ex. décès routiers Nouaceur 2016) sont conservés.

| Statut ligne (`Statut_Donnee`) | Lignes totales | Part totale | Dont zéros pré-ouverture | Lignes actives | Niveau de preuve documentaire (`SOURCE_EVIDENCE_REGISTER.csv`) |
| --- | ---: | ---: | ---: | ---: | --- |
| `Reelle_Officielle` | 420 | 6,25 % | 49 | 371 | **18 cellules RGPH 2024** vérifiées à l'habitant près auprès du HCP ; reste déclaré officiel sans PDF mensuel archivé |
| `Calculee_Donnees_Reelles` | 42 | 0,62 % | 0 | 42 | Postes permanents MEE/DGR (extraction brute non archivée) |
| `Mixte_Reelle_Estimee` | 3 252 | 48,36 % | 0 | 3 252 | Bilans annuels désagrégés mensuellement |
| `Interpolee` | 2 856 | 42,47 % | 0 | 2 856 | Interpolations intercensitaires RGPH ou séries lissées Kalman/PCHIP |
| `Estimee_Modele` | 154 | 2,29 % | 0 | 154 | Modèle de corridor / estimations calibrées (dont TNR 100 % modélisé) |
| **Total non direct (Mixte + Interp. + Modélisée)** | **6 262** | **93,13 %** | **0** | **6 262** | **Limitation majeure affichée sur toute la plateforme** |

## 3. Règles d'agrégation et garde-fous métier

1. **Stock vs Flux vs Débit vs Taux** :
   - *Flux additifs* (`Voyageurs_Mois`, `Immatriculations_Nouvelles`, `Nombre_Accidents`, `Nombre_Deces`) : **somme** (`sum`), vrais zéros conservés.
   - *Débits journaliers* (`Usagers_ou_Vehicules_Jour_Estime`) : **moyenne pondérée par jours calendaires**, unités `voyageurs/jour` et `véhicules/jour` jamais mélangées.
   - *Stocks* (`Population_Totale`, `Parc_Automobile_Total`, `Reseau_Km_Reel`, `Nombre_Vehicules_Flotte`) : **dernière observation chronologique par entité** (`last`).
   - *Taux & indices* (`Taux_Saturation_Pct`, `IPC_*`, `Taux_Chomage_Pct`, `Indice_Frequentation_Base100`) : **moyenne** (`mean`), avec déduplication annuelle stricte sur les covariables macro (`PIB_Regional_MDH`, `Taux_Chomage_Pct`, `Taux_Activite_Pct`).
2. **Anti-double comptage** : exclusion par défaut de `TCSP_Casa_Combine` et des benchmarks nationaux (`Train_National_ONCF`, `Autoroutes_National_ADM`, zones `Maroc/Morocco`), et résolution non chevauchante parent/enfant sur la géographie.
3. **Anomalie d'intitulé conservée et documentée** : `PIB_Regional_MDH` stocke la **part (%) du PIB national** (`31,3–32,3 %`) et non un montant en MDH.

Pour le registre complet des preuves externes : [SOURCE_EVIDENCE_REGISTER.csv](../SOURCE_EVIDENCE_REGISTER.csv) et [SOURCE_REGISTER.csv](../SOURCE_REGISTER.csv).
