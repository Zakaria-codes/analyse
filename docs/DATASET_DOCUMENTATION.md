# Documentation du Dataset Unique Consolidé — `mobilite_casa_settat_final.csv` (v1.1.0)

## 1. Caractéristiques vérifiées

- **Version faisant foi** : `v1.1.0` (consolidation sélective validée empiriquement ; empreinte SHA-256 : `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706` ; version originale v1.0.0 archivée dans Git : `319a51493e65956644e8a98e065da75d8efdc348588f48228b879bac3202ca46`).
- **Dimensions** : **6 724 lignes × 48 colonnes** (encodage UTF-8).
- **Période** : **1960-01 → 2026-08** (67 années civiles, fréquence mensuelle).
- **Intégrité structurelle & physique** : `0` doublon complet, `0` doublon `(Date, Segment, Zone)`, `0` date invalide, `0` valeur infinie (`±inf`), `0` comptage décimal interdit (vs `1 490` en v1.0.0), `0` écart TCSP 2025 (vs `520`), `0` écart géographique régional sécurité routière.
- **Segments analytiques** : `16` segments couvrant `33` libellés de zones normalisés via `data/geographic/territory_mapping.csv`.
- **Fichiers de support associés** (non alternatifs) : `data/reconstruction/reconstruction_metadata.csv` (`15 929` cellules tracées, `3 615` intervalles d'incertitude calibrés), `reconstruction_validation_results.csv` (`106` expériences) et `reconstruction_change_log.csv` (`3 799` modifications primaires).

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

## 4. Statut interne et preuve de provenance

Les valeurs `Statut_Donnee` décrivent le traitement attribué à une observation dans le projet ; elles ne certifient pas indépendamment son origine. En particulier, `Reelle_Officielle` signifie « classée comme observation officielle dans le registre », et non « vérifiée à partir d'une pièce primaire archivée et reliée à cette cellule ». Les 6 262 lignes mixtes, interpolées ou estimées (93,13 %) ne deviennent pas des observations empiriques par agrégation ou validation statistique.

Le `SOURCE_REGISTER.csv` distingue désormais le rôle des références (`Reference_Classification`) du résultat limité des contrôles d'accès effectués le 21 décembre 2026 (`URL_Audit_2026_12_21`). Une page accessible ou un PDF téléchargé sans lecture de ses tableaux ne constitue pas une vérification des valeurs. Les 18 pièces primaires tabulaires restent absentes du dépôt.

| Priorité | Données concernées | État de la preuve et éléments manquants |
|---|---|---|
| 1 | Population / RGPH (`SRC-01`) | La page régionale HCP est accessible et renvoie vers une publication ; les URLs PDF HCP ont renvoyé du contenu PDF brut, mais leurs tableaux n'ont pas été extraits. L'écart de 178 000 entre les totaux précédemment consignés demeure non résolu. Il manque les tableaux officiels lisibles, leurs pages/éditions et le rapprochement cellule-source. Aucune valeur n'a été corrigée. |
| 2 | Voyages Tramway, Busway et TCSP (`SRC-04`) | La page RATP Dev lisible rapporte plus de 110 millions de voyages combinés en 2025, sans ventilation mensuelle ni par mode. L'URL du dossier Casa Transports a renvoyé du contenu PDF, mais celui-ci n'a pas été extrait. Il manque les tableaux primaires ventilés et la preuve des désagrégations mensuelles. |
| 3 | Sécurité routière (`SRC-03`, `SRC-13`) | Le catalogue NARSA accessible présente des jeux nationaux récents, pas les séries provinciales mensuelles historiques. Le lien du rapport routier 2020 a échoué au niveau DNS/TLS lors de ce contrôle. Il manque les bilans primaires 2016–2017/2020, leurs définitions territoriales et le rapprochement des lignes reconstruites. |

Les références des autres lignes n'ont pas toutes été retestées lors de cet audit ; leur classification décrit le rôle/limite consignés, pas une disponibilité actuelle garantie.

## 5. Procédure reproductible de validation des sources

Cette procédure ne peut pas être achevée pour une série tant que son artefact primaire exact et ses métadonnées ne sont pas obtenus. Elle ne modifie jamais le CSV de production pendant la validation.

1. Pour chaque `Source_ID`, obtenir le fichier primaire exact (pas seulement une page d'accueil), avec son titre, éditeur, édition/date, URL stable, date de consultation, licence, page/table/feuille, définition de l'indicateur, unité, zone et période. Archiver le fichier dans le dépôt si la licence le permet ; sinon consigner un emplacement versionné durable.
2. Calculer et enregistrer son empreinte : `Get-FileHash <fichier> -Algorithm SHA256`. Conserver cette empreinte avec les métadonnées, afin que le contrôle puisse être répété sur le même artefact.
3. Créer une table de correspondance explicite entre chaque mesure source et ses lignes du dataset (clés de date, segment, zone et indicateur). Relever les nombres directement publiés sans les confondre avec des cellules interpolées, estimées, calculées ou désagrégées.
4. Reproduire les transformations documentées depuis une copie de travail, avec scripts, paramètres, versions d'environnement et contrôles d'arrondi enregistrés. Pour les flux, réconcilier les sommes mensuelles avec les totaux annuels publiés quand ils existent ; pour les stocks, comparer les dates d'observation publiées sans sommer les mois. Pour les ventilations reconstruites, distinguer explicitement le total officiel de son allocation estimée.
5. Produire un rapport par source listant cellules contrôlées, écarts, tolérances justifiées et résultat. Une seconde personne vérifie l'extraction et les rapprochements. Ne passer `Primary_Artifact_Available_In_Repo` à `Yes` qu'après archivage effectif ; ne qualifier aucune cellule de vérifiée sans référence précise à son artefact et à sa table/page.

Le contrôle du 21 décembre 2026 n'a pas permis d'extraire le contenu des réponses PDF HCP/Casa Transports/ADM ni d'accéder au rapport routier 2020. Il s'agit de limites d'accès ou d'extraction, pas de preuve que les valeurs sont erronées ni de validation de celles-ci. La divergence RGPH reste ouverte jusqu'à obtention d'une clarification HCP faisant autorité.
