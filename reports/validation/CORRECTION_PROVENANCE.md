# Rapport de correction — Classification des zéros structurels pré-ouverture

> **Projet :** Mobility Insights — Casablanca–Settat (`v1.2.0`)  
> **Date d'exécution :** 22 décembre 2026  
> **Périmètre :** Correction définitive des 227 cellules positives (et 147 cellules textuelles) classées à tort `ZERO_STRUCTUREL_PRE_OUVERTURE` par `src/provenance.py`, séparation explicite provenance ligne vs cellule, harmonisation des filtres, statistiques, interface et exports.  
> **Intégrité du dataset brut :** `mobilite_casa_settat_final.csv` strictement intact (`6 724 × 48`, SHA-256 LF `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`).

---

## 1. Cause exacte du problème

Dans la version précédente de [src/provenance.py](../../src/provenance.py), la fonction `classify_cell_provenance_detailed(df, column)` évaluait le masque de pré-ouverture au **niveau ligne** (`is_pre_service_structural_zero_mask(df)`) puis appliquait brutalement le statut `ZERO_STRUCTUREL_PRE_OUVERTURE` à **toute cellule non nulle de n'importe quelle colonne** sur ces 49 lignes :

```python
# Ancien comportement défectueux :
pre_mask = is_pre_service_structural_zero_mask(df)
result = result.where(~(pre_mask & (~is_null)), "ZERO_STRUCTUREL_PRE_OUVERTURE")
```

Conséquences reproduites empiriquement avant correction :
1. Sur les 49 lignes antérieures à la mise en service (`11` lignes `Tramway_Casa` de `2012-01` à `2012-11` + `38` lignes `Busway_Casa` de `2021-01` à `2024-02`), toutes les variables démographiques et macroéconomiques diffusées en *broadcast* — contenant des **valeurs strictement positives** — recevaient le statut `ZERO_STRUCTUREL_PRE_OUVERTURE` (**227 cellules numériques positives** erronées).
2. Trois colonnes textuelles non numériques (`Capacite_Infra`, `Indicateur_Macro_Officiel`, `Mode_Transport`, soit `147` cellules) recevaient également ce statut sur les 49 lignes.
3. Le masque de ligne utilisait `<= 0` au lieu de `== 0.0`, ce qui aurait pu confondre d'éventuelles valeurs négatives avec des zéros structurels.
4. `src/indicator_registry.py` filtrait les zéros via `work["_value"] > 0` lorsque `exclude_preopening_zeros=True`, sans distinguer un zéro structurel pré-ouverture d'un éventuel vrai zéro observé après ouverture.

---

## 2. Corrections implémentées et fichiers modifiés

| Fichier | Nature des modifications |
| --- | --- |
| [src/provenance.py](../../src/provenance.py) | • Création de la liste centralisée et justifiée métier `OPERATIONAL_STRUCTURAL_ZERO_INDICATORS` (12 indicateurs d'exploitation réseau associés à leurs segments datés : `Voyageurs_Mois`, `Usagers_ou_Vehicules_Jour_Estime`, `Indice_Frequentation_Base100`, `Taux_Saturation_Pct`, `Temps_Trajet_Moyen_Min`, `Tarif_Moyen_MAD`, `Reseau_Km_Reel`, `Nombre_Lignes`, `Nombre_Stations`, `Nombre_Vehicules_Flotte`, `Frequence_Passage_Heure`, `Recettes_Transport_MDH`).<br>• Création de `is_cell_pre_service_structural_zero(df, column, native_segments)` exigeant cumulativement les **6 conditions obligatoires** : réseau daté dans `SERVICE_OPENING_DATES`, `Date < date_ouverture`, indicateur d'exploitation éligible, applicabilité au segment, valeur numérique finie et **strictement égale à `0.0`** (jamais `> 0`, `< 0` ou `NaN`).<br>• Durcissement de `is_pre_service_structural_zero_mask(df)` sur `== 0.0` (suppression de `<= 0`).<br>• Préservation systématique de la provenance propre des variables diffusées (`BROADCAST_MACRO_PROVENANCE` : `Population_*` → `INTERPOLEE`, `IPC_*` → `OFFICIELLE_DECLAREE_SANS_DOCUMENT`, `PIB_Regional_MDH`/`Taux_Chomage_Pct`/`Taux_Activite_Pct` → `BILAN_ANNUEL_DESAGREGE`).<br>• Séparation explicite niveau ligne (`classify_row_provenance_detailed`, `build_row_primary_verification_columns`) vs niveau cellule (`classify_cell_provenance_detailed`, `compute_dataset_cell_provenance_summary`).<br>• Maintien des **9 catégories de provenance** existantes et renforcement de la garde `KPI_Estimes` (aucune cellule estimée ne peut hériter d'un statut officiel). |
| [src/indicator_registry.py](../../src/indicator_registry.py) | • Harmonisation de `classify_cell_provenance()` sur le moteur centralisé `classify_cell_provenance_detailed()` (préservant la rétrocompatibilité `Diffusee_Officielle_IPC`).<br>• Remplacement de `work["_value"] > 0` dans `extract_clean_indicator_frame()` par `~is_cell_pre_service_structural_zero(work, spec.column, native_segments=spec.native_segments)` : exclut exactement les zéros pré-ouverture tout en préservant les vrais zéros observés après ouverture et les valeurs négatives. |
| [src/statistical_validation.py](../../src/statistical_validation.py) | • Harmonisation de `audit_constant_and_quasi_constant()` avec `is_cell_pre_service_structural_zero()`. |
| [src/derived_layer.py](../../src/derived_layer.py) | • Remplacement de la table `prov_map` dupliquée dans `build_analytical_export_df()` par l'appel unique au moteur centralisé `build_row_primary_verification_columns()`. |
| [ui/components.py](../../ui/components.py) & [pages/strategic_dashboard.py](../../pages/strategic_dashboard.py) | • Qualification explicite dans le bandeau de fiabilité et le KPI 4 : distinction lignes pré-ouverture (exploitation nulle) vs lignes/cellules primaires vérifiées. |
| [pages/data_explorer.py](../../pages/data_explorer.py) | • Ajout dans l'onglet *Qualité & Reconstruction* du tableau exhaustif **Traçabilité au niveau cellule vs niveau ligne** affichant le décompte exact des cellules `ZERO_STRUCTUREL_PRE_OUVERTURE` (`490`) et le contrôle en direct `Valeurs positives classées zéro structurel : 0`.<br>• Ajout des colonnes `Zéros pré-ouv. (cell.)` et `Primaires vérifiées` dans la table de couverture des 12 indicateurs clés. |
| [tests/test_provenance_integrity.py](../../tests/test_provenance_integrity.py) | • Ajout de la suite dédiée de non-régression couvrant les 10 invariants obligatoires (zéros pré-ouverture, vrais zéros post-ouverture, `NaN`, valeurs économiques, interpolations, valeurs négatives, `KPI_Estimes`, intégrité CSV brut). |

---

## 3. Résultats avant et après correction

### 3.1. Synthèse globale sur les 6 724 lignes × 48 colonnes

| Contrôle empirique | Avant correction | Après correction | Statut |
| --- | --- | --- | --- |
| Valeurs numériques positives classées `ZERO_STRUCTUREL_PRE_OUVERTURE` | **227** | **0** | CORRIGÉ |
| Valeurs négatives classées `ZERO_STRUCTUREL_PRE_OUVERTURE` | 0 (risque `<= 0`) | **0** (garde `== 0.0`) | CORRIGÉ |
| Valeurs manquantes (`NaN`) classées `ZERO_STRUCTUREL_PRE_OUVERTURE` | 0 | **0** | CONFORME |
| Colonnes textuelles non opérationnelles classées `ZERO_STRUCTUREL_PRE_OUVERTURE` | **147** (3 col. × 49) | **0** | CORRIGÉ |
| Cellules opérationnelles légitimes à `0,0` avant ouverture | 490 (10 col. × 49) | **490** (10 col. × 49) | CONFORME |
| Lignes pré-ouverture (`Tramway_Casa` + `Busway_Casa`) | 49 (11 + 38) | **49** (`11` + `38`) | CONFORME |
| Vrais zéros post-ouverture (`Nombre_Deces == 0` Nouaceur 2016, etc.) | Préservés | **Préservés** (0 faux positif) | CONFORME |
| Empreinte SHA-256 LF de `mobilite_casa_settat_final.csv` | `77b59f0d…6053e7c` | `77b59f0d…6053e7c` | INTACT |

### 3.2. Nombre exact de cellules corrigées par indicateur

| Indicateur / Colonne | Type | Avant (erronées `ZERO_STRUCTUREL_PRE_OUVERTURE`) | Cellules corrigées | Statut après correction (sur les 49 lignes pré-ouverture) |
| --- | --- | --- | --- | --- |
| `Population_Totale` | Numérique (> 0) | 49 | **49** | `49` × `INTERPOLEE` |
| `IPC_Transport_Base2017` | Numérique (> 0) | 38 | **38** | `38` × `OFFICIELLE_DECLAREE_SANS_DOCUMENT` (+ `11` `NON_APPLICABLE`) |
| `IPC_Carburants_Base2017` | Numérique (> 0) | 38 | **38** | `38` × `OFFICIELLE_DECLAREE_SANS_DOCUMENT` (+ `11` `NON_APPLICABLE`) |
| `PIB_Regional_MDH` | Numérique (> 0) | 26 | **26** | `26` × `BILAN_ANNUEL_DESAGREGE` (+ `23` `NON_APPLICABLE`) |
| `Taux_Activite_Pct` | Numérique (> 0) | 38 | **38** | `38` × `BILAN_ANNUEL_DESAGREGE` (+ `11` `NON_APPLICABLE`) |
| `Taux_Chomage_Pct` | Numérique (> 0) | 38 | **38** | `38` × `BILAN_ANNUEL_DESAGREGE` (+ `11` `NON_APPLICABLE`) |
| **Sous-total cellules numériques positives** | — | **227** | **227** | **0 valeur positive classée zéro structurel** |
| `Capacite_Infra`, `Indicateur_Macro_Officiel`, `Mode_Transport` | Textuel (métadonnées) | 147 (`49 × 3`) | **147** | Provenance de ligne (`OFFICIELLE_DECLAREE_SANS_DOCUMENT`), jamais zéro structurel |

Les **490 cellules** conservant légitimement le statut `ZERO_STRUCTUREL_PRE_OUVERTURE` appartiennent exclusivement aux **10 colonnes d'exploitation** contenant exactement `0,0` sur les 49 lignes pré-ouverture : `Reseau_Km_Reel` (49), `Usagers_ou_Vehicules_Jour_Estime` (49), `Indice_Frequentation_Base100` (49), `Temps_Trajet_Moyen_Min` (49), `Taux_Saturation_Pct` (49), `Tarif_Moyen_MAD` (49), `Voyageurs_Mois` (49), `Nombre_Lignes` (49), `Nombre_Stations` (49), `Nombre_Vehicules_Flotte` (49).

---

## 4. Résultats réellement obtenus aux tests et contrôles qualité

Exécution vérifiée dans l'environnement propre Python `3.12.10` (`pytest 9.2.0`, `ruff`, `Streamlit 1.69.0`) :

- **Tests ciblés (`pytest tests/test_provenance_integrity.py -v`) :** **11 passed, 0 failed**.
- **Suite complète (`pytest tests/ -v --cov=src --cov=ui --cov=pages --cov-report=term-missing`) :** **183 passed, 0 failed, 0 skipped** (`135,57 s`).
- **Couverture de code mesurée :**
  - **Globale (`src` + `ui` + `pages`) :** **87,76 %** (`88 %` arrondi — `10 864` instructions, `1 330` manquées, en hausse par rapport à `87,19 %` / `87,53 %`).
  - `src/provenance.py` : **92 %** (`394` stmts, `33` miss).
  - `src/indicator_registry.py` : **92 %** (`266` stmts, `22` miss).
  - `src/derived_layer.py` : **81 %** (`194` stmts, `37` miss).
  - `pages/data_explorer.py` : **96 %** ; `pages/strategic_dashboard.py` : **97 %** ; `ui/components.py` : **92 %**.
- **Ruff (`python -m ruff check .`) :** **All checks passed!** (`0` erreur).
- **Vérification Playwright Chromium (Page 01 & Page 08) :** rendu sans erreur, bandeau pré-ouverture (`49` lignes) et tableau cellulaire conformes.
- **Intégrité CSV brut :** `mobilite_casa_settat_final.csv` = `6 724 × 48`, SHA-256 LF `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c` strictement inchangé.

---

## 5. Limites résiduelles documentées

1. **Environnements Python locaux :** l'environnement Windows local dispose de Python `3.12.10` et `3.13` (Python `3.11` n'est pas installé sur cette machine) ; le code respecte strictement la compatibilité `>=3.11,<3.13` (`from __future__ import annotations`, aucune API exclusive 3.12+) et la matrice CI GitHub Actions exécute Python `3.11` et `3.12`.
2. **Autres réseaux sans date d'ouverture antérieure à la série :** seul le Tramway (`2012-12`) et le Busway (`2024-03`) disposent d'observations antérieures à leur mise en service dans le CSV actuel (`Autoroute_A3_A31` commence en 2017 après ouverture A3 en 2001). Les règles génériques restent toutefois prêtes pour toute future extension datée ajoutée à `SERVICE_OPENING_DATES`.
3. **Preuves primaires hors RGPH 2024 :** la correction garantit l'exactitude de la classification des zéros structurels et des variables diffusées, sans modifier la part structurelle des séries reconstruites (`93,13 %`) ni fabriquer de documents opérateurs absents.
