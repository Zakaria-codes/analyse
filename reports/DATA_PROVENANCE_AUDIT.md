# Audit de traçabilité des sources — Mobility Insights

**Périmètre :** branche `audit/data-provenance-clarity`, état du dépôt au 21 décembre 2026.  
**Fichiers examinés :** `SOURCE_REGISTER.csv`, `data/dataset_manifest.json`, `docs/DATASET_DOCUMENTATION.md`, `reports/FINAL_DATASET_VALIDATION.md` et `README.md`.

## 1. Constat principal

Le registre recense 18 sources documentaires tabulaires (`SRC-01` à `SRC-18`). Pour chacune, le champ `Primary_Artifact_Available_In_Repo` vaut actuellement `No`. Les notes signalent notamment l'absence des tableaux bruts HCP, des rapports opérateurs, des bilans NARSA/MTL, des rapports ONCF/ADM et des fichiers de comptage primaires.

Le registre qualifie également ces références `SOURCE_LABELLED_PROVISIONAL` (et la série TNR `MODEL_ESTIMATED_UNVERIFIED`). Il faut donc distinguer :
- **la classification d'une observation dans le CSV** (`Reelle_Officielle`, `Calculee_Donnees_Reelles`, etc.) ;
- **la vérification indépendante de sa source primaire**, qui nécessite le document, le tableau ou le fichier source et une trace de son extraction.

L'absence des pièces dans Git ne prouve pas que les valeurs sont fausses. Elle signifie que leur vérification indépendante et leur reproduction à partir des documents sources ne sont pas possibles avec le seul contenu actuellement archivé dans le dépôt.

## 2. Chiffres déclarés par la documentation du dataset

| Élément | Valeur documentée |
|---|---:|
| Observations | 6 724 |
| Variables | 48 |
| Segments | 16 |
| Observations classées réelles officielles | 420 (6,25 %) |
| Observations calculées sur données réelles | 42 (0,62 %) |
| Total classé officiel ou calculé sur réel | 462 (6,87 %) |
| Observations mixtes, interpolées ou estimées | 6 262 (93,13 %) |
| Références tabulaires dans le registre | 18 |
| Pièces primaires tabulaires présentes selon le registre | 0 |

Ces valeurs reprennent les chiffres du manifeste et de la documentation ; cet audit n'a pas recalculé les 6 724 observations à partir du CSV.

## 3. Conséquence pour l'interprétation

Le taux de 6,87 % mesure la part des lignes portant les statuts internes `Reelle_Officielle` ou `Calculee_Donnees_Reelles`. Il ne doit pas être présenté comme un taux de vérification documentaire indépendante tant que les pièces primaires ne sont pas archivées et reliées aux observations.

Les analyses statistiques doivent continuer à séparer les données directes, calculées, mixtes, interpolées et estimées. Les intervalles de confiance statistiques ne corrigent pas l'incertitude liée à la reconstruction ou à l'absence de source primaire.

## 4. Améliorations prioritaires de la traçabilité

Pour chaque source tabulaire, compléter progressivement le registre avec :

1. URL stable vers le document ou la base officielle ;
2. titre exact, organisme émetteur, date de publication et date de consultation/extraction ;
3. page, tableau, feuille ou identifiant de série précis ;
4. copie du document source lorsque la licence et les conditions d'utilisation le permettent ;
5. empreinte SHA-256 de l'artefact archivé ;
6. période et géographie réellement couvertes par le document ;
7. correspondance explicite entre les valeurs sources, les lignes du CSV et les transformations appliquées ;
8. statut de vérification distinct du statut statistique de l'observation.

Ne pas transformer automatiquement les références en statut « vérifié » sans document primaire inspectable. Si une source n'est plus accessible, conserver la référence et marquer explicitement la limite.

## 5. État de l'audit

- **Confirmé dans les fichiers documentaires :** les 18 sources tabulaires sont référencées et déclarées sans artefact primaire dans le dépôt.
- **Non vérifié dans cet audit :** l'exactitude de chaque valeur du CSV, l'existence éventuelle de documents dans des espaces externes et la reproduction indépendante des transformations.
- **Hors périmètre :** l'extrait géographique OpenStreetMap/Geofabrik, qui dispose d'un registre de sources et de fichiers locaux séparés.

**Conclusion :** la priorité scientifique à court terme n'est pas d'ajouter de nouveaux modèles, mais d'améliorer la preuve de provenance des données et de maintenir une distinction visible entre observation directe, donnée reconstruite et source documentaire vérifiée.
