> **Archive historique (v1.2.0-audit / 2026-12-21)** — Instantané figé. Pour l'état actuel vérifié des tests et de la couverture, consulter le [README.md](../../README.md) et la CI GitHub Actions.

# Rapport de Corrections et de Validation Empirique — Mobility Insights Casablanca–Settat

**Référence Git auditée** : `Zakaria-codes/analyse`, commit `487c074fd57fcc9cb0fbeac1f88507d25f07acb3` (`main`)  
**Périmètre traité** : Intégralité des **66 constats d'audit (`AUD-001` à `AUD-066`)** (`5 P0`, `34 P1`, `25 P2`, `2 P3` ; `62 Confirmed`, `3 Suspected risk`, `1 Optional improvement`)  
**Suivi tabulaire détaillé** : [CORRECTION_STATUS.csv](../../CORRECTION_STATUS.csv) (66 identifiants uniques, 0 doublon)  
**Données brutes** : [mobilite_casa_settat_final.csv](../../mobilite_casa_settat_final.csv) strictement préservé en lecture seule (`SHA-256` disque CRLF `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706`, `SHA-256` canonique LF `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`)

---

## 1. Synthèse exécutive et trois verdicts distincts

### État global des 66 constats (`AUD-001` à `AUD-066`)

| Statut final | Nombre | Identifiants |
| --- | :---: | --- |
| **corrigé et vérifié** | **61** | Tous les **5 P0** (`AUD-001` à `AUD-005`), `32 P1`, `22 P2`, `2 P3` (dont `AUD-057`, `AUD-058`, `AUD-064`) |
| **partiellement traité** | **5** | `AUD-006` (P1 — 17 dossiers sources primaires absents du dépôt), `AUD-014` (P2 — résidus immatriculations sans partition primaire NARSA), `AUD-034` (P1 — absence d'archives millésimées *as-of* pour reconstruction temps réel), `AUD-045` (P2 — statut rural `Casablanca - Médiouna - Nouaceur` sans table de passage NARSA), `AUD-062` (P2 — 0 erreur critique `ruff` verrouillée en CI, 260 diagnostics stylistiques mineurs restants) |
| **déjà résolu et vérifié / non reproduit / bloqué / facultatif différé** | **0** | — |
| **Total unique (sans doublon)** | **66** | `AUD-001` à `AUD-066` |

### Verdicts distincts fondés sur preuves d'exécution

| Dimension | Verdict | Justification empirique |
| --- | :---: | --- |
| **1. Démonstration / Soutenance** | **PRÊT (avec réserves orales documentées)** | Les **14 pages**, **27 onglets**, **5 pôles statistiques** et **7 téléchargements CSV** fonctionnent sans exception en navigateur Chromium (`Streamlit 1.68.0` et plancher `1.36.0`), avec **0 px** de débordement sur `1440×950`, `820×1100` et `390×844`, contrastes conformes (`#132F3E` > 13:1), titres `<h1>`/`<h2>` accessibles, temps d'ouverture Page 09 ramené de `34,53 s` à **5,16 s** et Page 10 de `30,19 s` à **7,88 s**. Le présentateur doit énoncer explicitement la part reconstruite (`93,13 %`) et les réserves primaires (Section 9). |
| **2. Usage scientifique** | **PRÊT AVEC RÉSERVES MAJEURES SUR LES SOURCES PRIMAIRES** | Tous les défauts de calcul, agrégation géographique, mélange d'unités, clés de validation, fuites prédictives (`AUD-035`, `AUD-036`, `AUD-040`), découpage par dates entières (`AUD-025`), inférence sur panels autocorrélés (`AUD-024`) et incohérences d'urbanisation (`515` cellules dans la couche dérivée `data/derived/`) sont corrigés et vérifiés par **155 tests (100 % PASS)**. En revanche, l'usage scientifique reste borné par deux faits externes non résolubles localement : **93,13 %** de lignes mensuelles reconstruites/désagrégées et **17 libellés sources sur 18** non adossés à des documents primaires PDF/XLS archivés dans le dépôt (`18` cellules RGPH 2024 seulement vérifiées en externe). |
| **3. Déploiement (Streamlit Community Cloud / Python natif sans Docker)** | **PRÊT** | Démarrage natif propre sans Docker validé ; **155/155 tests PASS** (`71 %` de couverture combinée `src/ui/pages`) ; **0 erreur critique** `ruff` (`E9,F63,F7,F82,F841,F401,B023`) verrouillée dans `.github/workflows/ci.yml` ; compatibilité navigateur confirmée sur `Streamlit 1.68.0` et sur le plancher `Streamlit 1.36.0` (`14/14` pages, `0` `TypeError`) ; `maxUploadSize = 15` Mo aligné avec `pages/about.py` ; caches SIG/population invalidés par empreintes de contenu SHA-256 ; repli tabulaire hors ligne vérifié sans affaiblissement TLS. |

---

## 2. Point de départ, environnement et évolution des indicateurs qualité

| Indicateur de vérification | État initial audité (`487c074`) | État final vérifié (local) |
| --- | --- | --- |
| Tests `pytest` exécutés | `101 passed` (sans pages ni contrats) | **155 passed, 0 failed, 0 skipped** (`72,44 s`) |
| 15 contrôles indépendants d'audit (`test_contracts.py`) | `7 passed / 8 failed` | **15/15 passed** intégrés sans chemin absolu dans `tests/test_audit_contracts.py` |
| Couverture combinée (`src/`, `ui/`, `pages/`) | `51 %` (`0 %` sur les 14 pages) | **71 %** (`10 270` instructions, `pages/` jusqu'à `94 %`) |
| Tests `AppTest` 14 pages + cas limites | Absents | **14/14 pages PASS** + `AUD-049` (colonne manquante) + `AUD-050` (mono-année & 1 ligne) |
| Navigateur Chromium pile courante (`Streamlit 1.68.0`, `pandas 3.1.2`, `plotly 6.9.0`) | Défauts contraste, `h1=0`, Page 09 `34,53 s`, Page 10 `30,19 s` | **14/14 routes, 27/27 onglets, 5/5 pôles, 7/7 CSV, 3 viewports `0 px` overflow**, `h1=1` partout, Page 09 `5,16 s`, Page 10 `7,88 s` |
| Navigateur Chromium plancher (`Streamlit 1.36.0`, `streamlit-folium 0.22.0`, `pandas 2.2.2`, `plotly 5.22.0`) | Crash `TypeError` sur routes `01, 02, 08, 12` | **14/14 pages PASS** (`AppTest 14/14` + Playwright navigation latérale `14/14`, `h1_ok=14`, `0` exception, `0` `TypeError`) |
| Règles critiques `ruff` (`E9,F63,F7,F82,F841,F401,B023`) | `15 F401`, `2 F841` (`n_zones`, `ddr`), `2 B023` | **0 erreur** (`All checks passed!`) |
| `pip check` | Non vérifié sur plancher | **0 conflit** sur `clean_venv` et `floor_venv` |
| `mobilite_casa_settat_final.csv` | Intact (`6 724 × 48`) | **Bit-à-bit intact** (aucune écriture sur le brut ; `mobilite_casa_settat_candidate.csv` absent) |

---

## 3. Analyse forensique du lignage des données

### 3.1 Vérification des fichiers intermédiaires annoncés par l'équipe

La chronologie décrite par l'équipe (`21 416 × 22` et `240 × 17` → `25 803 × 37` → `1 100 × 75` → `61` colonnes → `6 724 × 48`) et les 9 tests historiques ne peuvent pas être confirmés à partir du dépôt : **aucun des 8 artefacts intermédiaires recherchés n'existe ni dans l'espace de travail ni dans l'historique Git complet (`git log --all --name-only`)** :

| Fichier recherché | Présent dans l'espace de travail | Présent dans l'historique Git | Conséquence d'audit |
| --- | :---: | :---: | --- |
| `dataset_2.csv` | Non | Non | Dimensions intermédiaires `21 416 × 22` non vérifiables localement |
| `mobilite_casa_settat_2021_2025_sources_reelles (1).csv` | Non | Non | Identité des valeurs avec le fichier initial `240 × 17` non démontrable |
| `transform_dataset_2.py` / `transform_dataset_2*.py` | Non | Non | Script de passage au format long non auditable |
| `complete_monthly_dataset_2.py` | Non | Non | Script de mensuelisation amont non auditable |
| `optimize_dataset.py` | Non | Non | Sélection `75 → 61 → 48` colonnes non auditable |
| `original_observations_archive.csv` | Non | Non | Liste des 263 observations archivées (dont 230 bilans, 31 RGPH, 1 OSM, 1 RER) non vérifiable |
| `imputation_log.csv` | Non | Non | Journal d'imputation amont absent |
| `column_selection_report.csv` | Non | Non | Justification de sélection de colonnes absente |

### 3.2 Contrôle des 240 lignes (`CONTROLE_240_LIGNES_v1.0_vs_v1.1.csv`) : schéma vs valeurs

Sur les 4 segments historiques en 2021–2025 (`Autoroute_A3_A31`, `Busway_Casa`, `TNR_Casa_Settat`, `Tramway_Casa`), la compatibilité structurelle est totale : les **17 premières colonnes** conservent leur ordre exact et les **240 clés (`60 mois × 4 segments`)** sont intactes.

En revanche, **5 cellules réparties sur 4 lignes de 2025** (toutes étiquetées `Estimee_Modele`, aucune ligne officielle) diffèrent entre `v1.0.0` (`46af447`) et `v1.1.0` (`487c074`) :

| Date | Segment | Zone | Statut | Champ modifié | Valeur `v1.0` (`46af447`) | Valeur `v1.1` (`487c074`) | Explication technique |
| --- | --- | --- | --- | --- | ---: | ---: | --- |
| `2025-01` | `Tramway_Casa` | Casablanca | `Estimee_Modele` | `Usagers_ou_Vehicules_Jour_Estime` | `227 085,7` | `227 085,6` | Arrondi à 0,1 suite réconciliation TCSP 2025 (`0` écart) |
| `2025-03` | `Tramway_Casa` | Casablanca | `Estimee_Modele` | `Usagers_ou_Vehicules_Jour_Estime` | `243 797,8` | `243 797,7` | Arrondi à 0,1 suite réconciliation TCSP 2025 |
| `2025-03` | `Tramway_Casa` | Casablanca | `Estimee_Modele` | `Indice_Frequentation_Base100` | `221,18` | `221,2` | Arrondi à 0,1 du recalcul d'indice dérivé |
| `2025-05` | `Busway_Casa` | Casablanca | `Estimee_Modele` | `Usagers_ou_Vehicules_Jour_Estime` | `68 332,7` | `68 332,6` | Arrondi à 0,1 suite réconciliation TCSP 2025 |
| `2025-12` | `Tramway_Casa` | Casablanca | `Estimee_Modele` | `Indice_Frequentation_Base100` | `223,62` | `223,6` | Arrondi à 0,1 du recalcul d'indice dérivé |

**Distinction méthodologique essentielle** : la compatibilité de schéma et de clés (`17` colonnes, `240` clés) est démontrée, l'identité stricte des valeurs entre `v1.0` et `v1.1` ne l'est que sur `236/240` lignes (écart marginal d'arrondi ≤ `0,1` sur `5` cellules estimées de 2025), et **aucune comparaison `v1.0 ↔ v1.1` ne prouve l'identité avec le fichier initial `mobilite_casa_settat_2021_2025_sources_reelles (1).csv` absent du dépôt**.

### 3.3 Passage aux 30 lignes RGPH étiquetées directes

Dans `mobilite_casa_settat_final.csv`, exactement **30 lignes** du segment `Contexte_Demographique` portent `Statut_Donnee == "Reelle_Officielle"` :

- **1960** (`1` ligne : Grand Casablanca) ; **1971** (`1` : Grand Casablanca) ; **1982** (`1` : Grand Casablanca) ;
- **1994** (`4` : Grand Casablanca, Mohammadia, Nouaceur, Médiouna) ; **2004** (`4` : idem) ;
- **2014** (`10` : Grand Casablanca + les 9 préfectures/provinces Casablanca–Settat) ;
- **2024** (`9` : les 9 préfectures/provinces Casablanca–Settat, sans total régional `Grand Casablanca`).

L'écart apparent entre `31` observations RGPH évoquées pour l'archive amont absente (`original_observations_archive.csv`) et `30` lignes dans la base finale correspond vraisemblablement à une agrégation régionale ou doublon de périmètre non reconduit en 2024, **mais aucune perte de donnée ne peut être présumée ni prouvée en l'absence des clés de l'archive**. Seules **18 cellules RGPH 2024** (populations totales/urbaines des 9 provinces) ont été indépendamment recoupées en vérification externe.

### 3.4 Immutabilité du CSV brut et couche analytique dérivée (`data/derived/`, v1.2.0)

Afin de corriger `AUD-002` et `AUD-009` sans modifier un seul octet de `mobilite_casa_settat_final.csv`, une couche dérivée réversible et reproductible a été créée dans `src/derived_layer.py` et matérialisée sous `data/derived/` :

- `data/derived/mobilite_casa_settat_analytique.csv` : schéma exact `6 724 × 48` ; **515 cellules** de `Taux_Urbanisation_Pct` (toutes issues de lignes `Interpolee`) recalculées par `round(100 * Population_Urbaine / Population_Totale, 2)` ; **0 ligne officielle modifiée** ; écart maximal post-recalcul **`0,010907 pp`** (vs `515/540` écarts > `0,011 pp` dans le brut).
- `data/derived/derived_change_log.csv` : journal exhaustif avant/après des **515 cellules** modifiées.
- `data/derived/derived_provenance.csv` : provenance cellule par cellule (`Calculee_Couche_Derivee_Sur_Interpolee`).
- `data/derived/derived_manifest.json` : empreintes SHA-256 du brut et du dérivé + compteurs d'audit.
- En mémoire, `ui/data_context.py` attache aussi les variations calendaires exactes (`Variation_Mensuelle_Recalculee_Pct`, `Variation_Annuelle_Recalculee_Pct`, `Base_Variation_Recalculee`) sans écraser les colonnes brutes. La page 12 permet de choisir explicitement entre l'**export brut fidèle v1.1.0** et l'**export analytique dérivé v1.2.0**.

---

## 4. Traitement vérifié des cinq défauts critiques P0 (`AUD-001` à `AUD-005`)

| ID | Défaut reproduit (avant) | Correction implémentée (après) | Preuve empirique vérifiée |
| --- | --- | --- | --- |
| **AUD-001** | `Train_Regional_ONCF` 2023 perdait Settat et Ben Slimane (`1 399 675` janv. 2023 ; `17 059 076` annuel, `−15,65 %`). | Déclaration `DISJOINT_ADDITIVE_SEGMENTS = {"Train_Regional_ONCF"}` dans `src/indicator_registry.py` ; somme spatiale par date appliquée aux volumes mensuels ET aux flux journaliers avant pondération calendaire (`src/time_series_analysis.py`, `ui/chart_theme.py`). | `test_rail` & `test_aud001_rail_daily_flow_and_january_2023` PASS : janv. 2023 = **`1 659 404`**, total 2023 = **`20 224 621`** ; contrôles janv. 2020 intacts (`2 486` / `6 335` / `7 302 928`). |
| **AUD-002** | `515/540` couples `Population_Urbaine / Population_Totale` contredisaient `Taux_Urbanisation_Pct` (ex. Grand Casa juil. 1965 : `93,73 %` vs `92,88 %`). | Création de la couche analytique dérivée v1.2.0 (`src/derived_layer.py`, `data/derived/*`) recalculant les 515 cellules interpolées tout en gardant le CSV brut strictement en lecture seule + double export Page 12. | `test_urban` & `test_aud002_aud009...` PASS : `515` recalculées, `0` officielle touchée, écart max `0,010907 pp`, brut `SHA-256` intact (`77b59f0d…`). |
| **AUD-003** | Sur Page 08, `daily_flow` sans filtre segment mélangeait `voyageurs/jour` et `véhicules/jour` (`719` lignes → moyenne `125 714,20`, IC `[116 998 ; 134 430]`). | Application systématique de `has_heterogeneous_units` dans `compute_indicator_descriptive_profile` (`src/descriptive_statistics.py`) bloquant tout agrégat global (`mean=None`, `ci_low=None`) et affichant 2 sous-groupes homogènes séparés dans `src/statistical_dashboard.py`. | `test_aud003_descriptive_profile_blocks_mixed_daily_units` PASS + AppTest/Playwright Page 08 PASS. |
| **AUD-004** | Clé 3-uplet sans indicateur dans `src/reconstruction/{validation,uncertainty,pipeline}.py` attribuant MAE décès `2,583` à `1 200` cellules accidents/blessés. | Migration vers clé 4-uplet `(family, indicator, method, gap_len)` + régénération complète des 3 tables de support par replay propre depuis `original_v1.0.csv` (`seed=42`, `CAND_SHA_MATCH=True`). | `test_death_accuracy_not_accident_accuracy` & `test_aud004...` PASS : `Nombre_Accidents` gap-12 = **`13,833`**, `Nombre_Deces` = **`2,583`**, blessés graves/légers = `NaN` (aucun score non prouvé). |
| **AUD-005** | Crash `TypeError` sur routes `01, 02, 08, 12` sous `Streamlit 1.36.0` (`width='stretch'` passé à des API attendant un entier ou `use_container_width`). | Détection dynamique `_supports_stretch_width()` / `stretch_width_kwargs()` dans `ui/chart_theme.py` + adaptation dans `src/section_09_territorial.py` et `src/statistical_dashboard.py`. | **Plancher `Streamlit 1.36.0` + `streamlit-folium 0.22.0` + `pandas 2.2.2` + `plotly 5.22.0`** : `AppTest 14/14` + Playwright Chromium **`14/14` pages (`h1_ok=14`, `0` exception, `0` `TypeError`)** ; **Pile courante `1.68.0`** : `14/14` routes OK. |

> **Note de packaging observée sur le plancher `1.36.0` (Python 3.12)** : sur PyPI actuel, `pip install streamlit==1.36.0` sans contrainte sur `pyarrow` résout `pyarrow 27.x` qui exige `numpy >= 2.0`. Sur l'environnement de test plancher (`Streamlit 1.36.0`, `streamlit-folium 0.22.0`, `pandas 2.2.2`, `plotly 5.22.0`), l'alignement ABI `numpy 2.x` + `shapely 2.1+` (ou `pyarrow < 19` si `numpy 1.26.4` est forcé) permet le rendu 100 % sans erreur des 14 pages. Note également : sous `Streamlit 1.36.0`, la navigation inter-pages via les liens latéraux (`stSidebarNavLink`) résout les 14 pages sans erreur, alors que le *deep-linking* direct `/slug` coexistant avec un dossier `pages/` constitue une limitation connue de `st.navigation` dans la toute première version `1.36.0` (corrigée dans `Streamlit 1.37+` / `1.68.0` où les 14 URL directes répondent immédiatement).

---

## 5. Synthèse des corrections par lots (`AUD-006` à `AUD-066`) et examen des 3 risques suspectés

- **Lot 1 — Reconstruction & reproductibilité (`AUD-007`, `AUD-008`, `AUD-010`, `AUD-011`, `AUD-012`, `AUD-031`)** :
  - Replay intégral depuis l'archive `v1.0.0` (`46af447`, `seed=42`) validé sans fausse alerte (`AUD-010`, `IMMUT_AFTER immutable=True`, `CAND_SHA_MATCH=True`).
  - Journal exhaustif de **`7 870` cellules** (`3 799` primaires + `91` indices + `2 019` MoM + `1 961` YoY — `AUD-008`), benchmark **`kalman_state_space_nonseasonal`** ajouté (`112` tests dans `reconstruction_validation_results.csv`), longueurs réelles des lacunes RGPH stockées (`{119, 131, 143}` — `AUD-012`), séparation cellule `KPI_Estimes` déc. 2012 Tramway et 42 cellules calculées Postes Permanents (`AUD-007`), traçabilité explicite de la révision `Bus_Casa 2014–2018` (`AUD-031`), et tables `data/reconstruction/*` cohérentes avec le replay (`AUD-011`).
- **Lot 2 — Sources, déduplication économique, ingestion et Page 11/12 (`AUD-006`, `AUD-009`, `AUD-013`, `AUD-014`, `AUD-032`, `AUD-047`–`AUD-051`, `AUD-054`, `AUD-056`)** :
  - `SOURCE_REGISTER.csv` joint **18/18 libellés verbatim** (`6 724/6 724` lignes, `0` orpheline — `AUD-032`) et distingue `Primary_Verified_Cell_Count` (`18` RGPH 2024 vs `0` provisoires — `AUD-006`).
  - Covariables économiques annuelles dédupliquées au grain région-année (`6`, `9` et `8` observations uniques — `AUD-013`).
  - `audit_vehicle_registration_reconciliation` intégré dans `verify_physical_constraints` (`71/120` mois divergents `−3` à `+2` exposés dynamiquement — `AUD-014`, `AUD-051`).
  - Ingestion (`ui/data_context.py` + `app.py`) normalise les dates en `YYYY-MM` avant unicité, rejette les contradictions `Annee/Mois/Trimestre`, et expose les compteurs exacts de quarantaine/coercition (`AUD-047`, `AUD-048`).
  - Page 01 protégée contre l'absence de `Indice_Frequentation_Base100` (`AUD-049`) et contrastes barres corrigés en `#132F3E` extérieur (`AUD-056`) ; Page 08 protégée contre les extraits mono-année / 1 ligne (`AUD-050`) ; Page 12 synchronisée post-recherche avec dimensions exactes `preview_df` (`AUD-054`).
- **Lot 3 — Statistiques, corrélations, régression, bootstrap, multivarié et Page 10 (`AUD-015`–`AUD-030`, `AUD-033`, `AUD-053`)** :
  - Pondération calendaire unifiée (`AUD-015`), zéro pré-ouverture (`AUD-016`), fenêtre commune `2024-03 → 2025-12` classant **TNR (`91,99 %`) > Busway (`74,35 %`)** (`AUD-017`), résolution mixte exact/alias (`AUD-018`), blocage chevauchement explicite parent/enfant (`AUD-019`), blocage CAGR sur rupture territoriale (`AUD-020`), rejet segment incompatible (`AUD-021`), appariement IPC local Casablanca (`116,4` en déc. 2025 — `AUD-022`), propagation des filtres Page 08 (`AUD-023`), lag-1 intra-territoire invariant par permutation + corrélation centrée + suspension p-values iid (`AUD-024`), plis CV internes Ridge/Lasso sur dates calendaires entières (`AUD-025`), block bootstrap univarié respectant les lacunes (`AUD-026`), variance `None` pour singleton (`AUD-027`), audit d'exclusions `7/9` provinces + stabilité LOO ACP + libellés annuels moyens (`AUD-028`, `AUD-033`), unités dynamiques mensuel/annuel (`AUD-029`), courbes nationales discontinues `connectgaps=False` (`AUD-030`).
- **Lot 4 — Prévisions & Page 09 (`AUD-034`–`AUD-042`, `AUD-052`, `AUD-063`)** :
  - Dépistage d'éligibilité sur préfixe d'entraînement uniquement (`AUD-036`), réglage imbriqué par origine (`AUD-035`), séparation `sigma_pretest` (gelé) vs `sigma_fut` (refit production documenté — `AUD-040`), correction des légendes `MASE` vs `Ratio MAE vs Naïf (Test)` (`AUD-037`), porte de qualification opérationnelle + effectifs `k/n` des intervalles (`AUD-038`, `AUD-039`), sensibilité annuelle dès `n = 6` ans (`AUD-041`), `as_of_date` dynamique et retard de publication (`AUD-042`), backend déterministe `gbdt_l2_numpy` par défaut (`AUD-063`), et chargement paresseux opt-in Page 09/10 (`AUD-052`, `AUD-053`).
- **Lot 5 — SIG, accessibilité, outillage, CI et documentation (`AUD-043`–`AUD-046`, `AUD-055`, `AUD-057`–`AUD-066`)** :
  - Séparation ouvertures vérifiées vs couches OSM statiques (`AUD-043`), surface métrique UTM 29N unifiée (`AUD-044`), caches SIG/population empreintés SHA-256 (`AUD-046`), `<h1>` unique et `<h2>` ordonnés sur 14/14 pages (`AUD-055`), `scripts/extract_from_geofabrik.py --dry-run` autonome (`AUD-059`), statuts ADF/KPSS explicites (`AUD-060`), CI renforcée avec `ruff` + `pytest --cov=src --cov=ui --cov=pages --cov-fail-under=50` (`AUD-061`, `AUD-062`), captures PNG rafraîchies (`AUD-065`), `reports/FINAL_RELEASE_AUDIT.md` marqué comme instantané historique remplacé (`AUD-066`).

### Examen explicite des 3 risques suspectés et de l'amélioration facultative

1. **`AUD-045` (*Suspected risk* — `Casablanca - Médiouna - Nouaceur`)** → **partiellement traité** : risque confirmé sur l'absence de preuve primaire de disjonction pour `2016` (`1 416` accidents) et `2017` (`1 816` accidents). Vérifié que `territory_mapping.csv` le garde isolé (`is_province_mappable=False`), que le total régional `Casablanca-Settat` prévaut et que la réserve est documentée dans `KPI_DICTIONARY.md` et `SOURCE_REGISTER.csv` en attente d'une table de passage NARSA.
2. **`AUD-058` (*Suspected risk* — quota téléversement Page 14)** → **corrigé et vérifié** : `.streamlit/config.toml` fixe désormais `maxUploadSize = 15` Mo côté serveur et `pages/about.py` contrôle `f_obj.size` avant toute matérialisation en mémoire (lecture unique `getvalue()` par fichier accepté).
3. **`AUD-064` (*Suspected risk* — dépendance réseau/CDN carte Folium Page 02)** → **corrigé et vérifié** : testé en navigateur dans le sandbox sans accès réseau externe ; Page 02 affiche `0` exception Streamlit, conserve intégralement ses 2 graphiques Plotly et ses tableaux locaux, et affiche une mention explicite de repli tabulaire sans affaiblir TLS.
4. **`AUD-057` (*Optional improvement* — responsive mobile & libellés)** → **corrigé et vérifié** : amélioration traitée (marges légende mobile, retour à la ligne des cartes métriques) avec **0 px** de débordement sur `1440×950`, `820×1100` et `390×844`.

---

## 6. Contrôles arithmétiques indépendants du code de production

Calculs exécutés directement sur `mobilite_casa_settat_final.csv` par un script indépendant (`scratch/run_empirical_audits.py`) sans réutiliser les fonctions applicatives :

| Contrôle indépendant | Résultat brut indépendant | Concordance production |
| --- | --- | --- |
| **Janvier 2020 — Accidents corporels (`Casablanca-Settat`)** | **`2 486`** | Identique (`test_grain` PASS) |
| **Janvier 2020 — Nouvelles immatriculations (`Casablanca-Settat`)** | **`6 335`** | Identique (`test_grain` PASS) |
| **Janvier 2020 — Population régionale (somme des 9 provinces)** | **`7 302 928`** (`9` provinces) | Identique (`test_grain` PASS) |
| **2025 — Voyages combinés TCSP (`Tramway + Busway = TCSP_Casa_Combine`)** | `85 800 000 + 24 200 000 =` **`110 000 000`** (écart mensuel max **`0,0`**) | Identique (`test_monthly_totals` PASS) |
| **Zéros de Nouaceur (`Securite_Routiere` — `Nombre_Deces`)** | **`22`** zéros réels conservés (non assimilés à `NaN` ni pré-ouverture) | Préservés (`0` filtre `> 0` sur sécurité) |
| **Années bissextiles (`2020`, `2024` = 366 j, févr. 29 j vs `2023`, `2025` = 365 j)** | `A3 2020 = 24 813,51`, `A3 2024 = 38 288,09`, `A3 2025 = 42 269,56`, `Tram 2025 = 235 068,48` | Identique dans Pages 04, 08 et SIG (`test_annual_rate`, `test_aud015`) |
| **Train régional ONCF 2023 (somme 3 zones disjointes)** | Janv. 2023 = **`1 659 404`** ; Total 2023 = **`20 224 621`** | Identique (`test_rail`, `test_aud001`) |

---

## 7. Benchmark empirique complet des 13 cibles de prévision (résultats réels)

Toutes les 13 cibles du catalogue (`FORECAST_TARGET_CATALOG`) ont été rejouées avec le pipeline corrigé (éligibilité sur préfixe d'entraînement uniquement, réglage imbriqué, `sigma_pretest` gelé, porte de qualification opérationnelle stricte) en **mensuel (`h = 6`)** et en **annuel (`h = 2`)**, **sans ML (`stat`)** et **avec ML (`all` = + Random Forest & GBDT `gbdt_l2_numpy`)**.

### Synthèse des 4 régimes d'évaluation

| Régime | Cibles éligibles | Exclues | Battent Naïf (Test) | Battent Naïf Sais. (Test) | Battent les 2 références | **Qualifiées opérationnellement** |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Mensuel sans ML (`MS_stat`)** | `13 / 13` | `0` | `8 / 13` | `8 / 13` | **`5 / 13`** | **`2 / 13`** (`IPC Transport`, `IPC Carburants`) |
| **Mensuel avec ML (`MS_all`)** | `13 / 13` | `0` | `8 / 13` | `8 / 13` | **`5 / 13`** | **`1 / 13`** (`IPC Transport` seul ; sur `IPC Carburants`, GBDT choisi en validation fait jeu égal `1,000` avec Naïf sur Test) |
| **Annuel sans ML (`YS_stat`)** | `12 / 13` | `1` (`Busway`, `n=1`) | `2 / 12` | `0 / 12` (N/A) | `2 / 12` (vs Naïf) | **`0 / 12`** |
| **Annuel avec ML (`YS_all`)** | `12 / 13` | `1` (`Busway`, `n=1`) | `2 / 12` | `0 / 12` (N/A) | `2 / 12` (vs Naïf) | **`0 / 12`** |

### Détail mensuel (`MS_stat` et divergences `MS_all`)

| Cible | `n` | Off. (%) | Modèle (`MS_stat`) | `Test sMAPE` | `Test MASE` | `Ratio vs Naïf` | `Ratio vs Sais.` | `IC 80 / 95 %` (`n_test`) | Qualification & motifs clés |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | :---: | --- |
| `ipc_transport_casa` | 116 | 100,0 % | `moving_average` | 3,70 % | 0,901 | **0,994** | **0,844** | `66,7 % / 75,0 %` (`n=12`) | **Qualifié** (réserve couverture 9/12) |
| `ipc_fuel_casa` | 116 | 100,0 % | `sarimax` *(ML: `xgboost`)* | 9,92 % *(10,85 %)* | 0,799 *(0,869)* | **0,920** *(1,000)* | **0,762** *(0,828)* | `66,7 % / 91,7 %` (`n=12`) | **Qualifié sans ML** *(Non qualifié avec ML : `1,000`)* |
| `tramway_passengers` | 157 | 0,6 % | `naive` | 12,81 % | 1,488 | 1,000 | 0,398 | `100 % / 100 %` (`n=12`) | Scénario (99,4 % reconstruit, `= Naïf`) |
| `tnr_passengers` | 84 | 0,0 % | `exponential_smoothing` | 5,08 % | 0,275 | 0,866 | 3,961 | `100 % / 100 %` (`n=12`) | Scénario (100 % reconstruit, battu par Sais.) |
| `bus_passengers` | 216 | 33,3 % | `holt_winters` | 4,63 % | 0,235 | 0,663 | 0,200 | `91,7 % / 100 %` (`n=12`) | Scénario (66,7 % reconstruit, origine `2022-12` −44 mois) |
| `busway_passengers` | 22 | 0,0 % | `exponential_smoothing` | 14,08 % | 0,436 | 0,833 | 1,227 | `25,0 % / 100 %` (`n=4`) | Scénario (`n_test=4 < 6`, 100 % reconstruit, battu Sais.) |
| `highway_a3_traffic` | 108 | 0,0 % | `moving_average` | 9,02 % | 0,872 | 0,634 | 0,930 | `66,7 % / 100 %` (`n=12`) | Scénario (100 % reconstruit) |
| `permanent_posts_traffic` | 84 | 50,0 % | `exponential_smoothing` | 12,24 % | **0,168** | **1,001** | 0,749 | `100 % / 100 %` (`n=12`) | Scénario (**illustration `AUD-037` : `MASE < 1` mais battu par Naïf**, origine `2024-12`) |
| `tramway_saturation` | 156 | 0,0 % | `moving_average` | 17,11 % | 1,259 | 1,153 | 1,986 | `100 % / 100 %` (`n=12`) | Scénario (100 % reconstruit, battu par les 2) |
| `highway_saturation` | 108 | 0,0 % | `moving_average` *(ML: `xgboost`)* | 28,50 % *(11,92 %)* | 1,941 *(0,734)* | 2,333 *(0,883)* | 0,900 *(0,341)* | `33,3 % / 41,7 %` *(75/100 %)* | Scénario (100 % reconstruit ; ML améliore sur historique reconstruit) |
| `new_registrations_region` | 120 | 0,0 % | `exponential_smoothing` | 5,10 % | 0,334 | 1,002 | 2,524 | `100 % / 100 %` (`n=12`) | Scénario (100 % reconstruit, origine `2023-12`, battu par les 2) |
| `population_casablanca` | 132 | 1,5 % | `arima` | 0,02 % | 0,043 | 0,083 | 0,043 | `75,0 % / 83,3 %` (`n=12`) | Scénario (98,5 % interpolé RGPH, ancre sept. 2024) |
| `accidents_grand_casa` | 84 | 42,9 % | `seasonal_naive` | 10,04 % | 1,058 | 0,704 | 1,000 | `91,7 % / 91,7 %` (`n=12`) | Scénario (57,1 % reconstruit, origine `2013-12` −152 mois) |

### Détail annuel (`YS_stat` = `YS_all`, 12 éligibles / 1 exclue)

- **Exclue** : `busway_passengers` (`n = 1 < 6` ans requis).
- **Battent la persistance (`2/12`)** : `population_casablanca` (`holt_winters`, ratio `0,128`, `n_test=2`, 98,5 % interpolé) et `accidents_grand_casa` (`moving_average`, ratio `0,303`, `n_test=1`, origine `2013`).
- **Égalité (`4/12`, ratio `1,000`)** : `bus_passengers` (`n_test=3`), `tramway_saturation` (`n_test=3`), `highway_saturation` (`n_test=2`), `ipc_transport_casa` (`n_test=2`).
- **Battues par la persistance (`6/12`, ratio `> 1,0`)** : `tramway_passengers` (`1,245`, `IC 95 % = 66,7 %` sur `n=3`), `tnr_passengers` (`5,780`, `n=1`), `highway_a3_traffic` (`1,572`, `n=2`), `permanent_posts_traffic` (`2,099`, `n=1`), `ipc_fuel_casa` (`1,018`, `n=2`), `new_registrations_region` (`1,969`, `n=2`).

---

## 8. Preuves d'exécution : tests, navigateur, performance, sécurité et statique

1. **Suite `pytest` + couverture (`clean_venv`, Python 3.12.10)** :
   - Commande : `python -m pytest tests/ -v --cov=src --cov=ui --cov=pages --cov-report=term-missing`
   - Résultat : **`155 passed in 72.44s`** (`0 failed`, `0 skipped`), **couverture globale `71 %`** (`10 270` instructions, `3 011` manquées ; pages critiques : `strategic_dashboard.py` `94 %`, `data_quality.py` `92 %`, `data_explorer.py` `89 %`, `forecasting.py` `83 %`, `indicator_registry.py` `91 %`, `multivariate_analysis.py` `90 %`, `regression_analysis.py` `90 %`).
2. **Playwright Chromium — Pile courante (`Streamlit 1.68.0`, `pandas 3.1.2`, `plotly 6.9.0`)** :
   - **14/14 routes** : `0` exception Streamlit, `h1_count == 1` et `h1_before_h2 == true` sur les 14 routes, `overflow_px == 0` à `1440×950`.
   - **27/27 onglets** (Pages 02, 03, 05, 06, 07, 08, 09, 11) : `0` exception.
   - **5/5 pôles statistiques et 10/10 sous-onglets** (Page 08) : `0` exception.
   - **7/7 boutons de téléchargement CSV** (Page 12) : tous vérifiés avec en-têtes exacts et tailles non nulles (`analytique 48 col. 2,78 Mo`, `aperçu exact 10 col. 1,96 Mo`, `métadonnées 15 929 lignes 8,43 Mo`, `validation 112 tests 24,7 Ko`, `journal v1.0→v1.1 7 870 cellules 2,21 Mo`, `journal dérivé 515 cellules 185,6 Ko`, `provenance dérivée 515 règles 91,7 Ko`) ; recherche dynamique `Busway_Casa` → `48` lignes sans exception.
   - **Responsive (`820×1100` et `390×844`)** : `0` exception et **`0 px` de débordement horizontal** sur toutes les pages testées (`01, 02, 04, 08, 09, 12`).
   - **Performance à froid / à chaud** : Page 09 à froid **`5,157 s`** (vs `34,53 s` audit, **×6,7**), à chaud **`3,930 s`** ; Page 10 à froid **`7,876 s`** (vs `30,194 s` audit, **×3,8**).
   - **Contrastes & captures** : étiquettes de saturation Page 01 en `rgb(19, 47, 62)` (`#132F3E`) ; `assets/images/page01_dashboard_v110.png` et `assets/images/page_09_forecasting.png` régénérés et vérifiés visuellement.
3. **Playwright Chromium & `AppTest` — Plancher (`Streamlit 1.36.0`, `streamlit-folium 0.22.0`, `pandas 2.2.2`, `plotly 5.22.0`)** :
   - `AppTest` : **`14/14` pages PASS (`0` exception)**.
   - Playwright Chromium (navigation latérale) : **`14/14` pages rendues**, `h1_ok = 14`, **`0` exception**, **`0` `TypeError`** (dont routes `01, 02, 08, 12` précédemment en crash).
4. **Analyse statique, outillage et dépendances** :
   - `ruff check app.py src ui pages scripts tests --select E9,F63,F7,F82,F841,F401,B023` : **`All checks passed!`** (`0` erreur).
   - Triage complet `ruff --statistics` (hors règles critiques) : `260` diagnostics stylistiques/complexité non bloquants (`109 RUF046`, `70 C408`, `23 I001`, `17 BLE001` principalement dans les scripts de collecte offline, `8 SIM102`, `8 UP017`, `8 RUF059`, `2 S110` sur `truststore` optionnel dans scripts offline, etc.) — clairement distingués des défauts fonctionnels reproduits.
   - `python scripts/extract_from_geofabrik.py --dry-run` (sans `PYTHONPATH`) : code retour `0`, `[DRY-RUN] Imports OK`.
   - `pip check` : `No broken requirements found.` sur `clean_venv` et `floor_venv`.
   - Démarrage natif sans Docker : validé à de multiples reprises via `python -m streamlit run app.py --server.headless true`.

---

## 9. Sources primaires manquantes et conclusions défendables en soutenance

### Sources primaires manquantes à verser dans une archive documentaire externe

1. **HCP** : fichiers/tableaux bruts IPC Base 2017 (`Casablanca` et `Settat`, 2017–2026 dont `2026-01..2026-08` à reconfirmer), comptes régionaux (`PIB_Regional_MDH` en `%`), enquêtes emploi (`Taux_Chomage_Pct`, `Taux_Activite_Pct`), fascicules RGPH 1960–2014 (seules `18` cellules RGPH 2024 ont été recoupées en externe).
2. **Casa Transports / RATP Dev Casablanca** : bilans annuels officiels Tramway & Busway (dont total `110 M` 2025 = `85,8 M + 24,2 M`), définitions de capacité nominale utilisées pour la saturation.
3. **ONCF / AMMC** : rapports annuels et annuaire régional 2023 (validation du périmètre 3 zones de `Train_Regional_ONCF` et calibration du modèle `TNR_Casa_Settat`).
4. **ADM & MEE/DGR** : rapports financiers ADM, recensement de la circulation A3–A31 et fichiers bruts des postes permanents de comptage (`2018–2024`).
5. **NARSA / METL / MTL / Gendarmerie Royale** : bilans bruts d'immatriculations (partition provinciale expliquant les écarts `−3` à `+2`) et **table de passage urbain/rural** clarifiant le périmètre `Casablanca - Médiouna - Nouaceur` (`2016–2017`, `AUD-045`).
6. **Cour des Comptes / ECI Al Baida / M'dina Bus / Casabus Alsa / Wilaya** : archives sources `Bus_Casa` (en particulier `2014–2018` pour trancher la révision Kalman vs notes PCHIP) et flotte taxis (`2003–2014`), plus les 8 fichiers intermédiaires de construction de l'équipe.

### Ce qui est défendable vs non défendable en soutenance

- **Défendable en soutenance** :
  - L'architecture logicielle multipage (14 pages), la séparation stricte stock/flux/taux, l'anti-double comptage géographique vérifié, la couche analytique dérivée réversible préservant l'immutabilité du brut, et la chaîne complète de validation (155 tests, 71 % de couverture, Playwright sur `1.36.0` et `1.68.0`).
  - Les ordres de grandeur documentés sur les fenêtres comparables (ex. sur `2024-03 → 2025-12`, saturation moyenne TNR `91,99 %` > Busway `74,35 %` ; total TCSP 2025 `110 M` ; janvier 2020 `2 486` accidents, `6 335` immatriculations, `7 302 928` habitants ; rail régional 2023 `20 224 621` voyages selon KPI-01).
  - La démarche critique et honnête en prévision : sur des séries majoritairement reconstruites (`93,13 %`) ou courtes, seuls **2 indicateurs mensuels officiels sans ML** (`IPC Transport`, `IPC Carburants`) satisfont la porte de qualification opérationnelle ; les autres projections sont présentées comme **scénarios conditionnels exploratoires**.
  - L'analyse spatiale métrique UTM 29N sur l'instantané OSM 2026 et la distinction explicite des ouvertures vérifiées (`T1–T4`, `BW1–BW2`) vis-à-vis des géométries statiques.
- **Non défendable en soutenance (à proscrire)** :
  - Présenter les 18 libellés sources comme authentifiés par des documents primaires archivés (seules 18 cellules RGPH 2024 le sont).
  - Présenter la saisonnalité mensuelle reconstruite (`93,13 %`), l'ACP sur `n = 7` provinces ou les prévisions annuelles (`0/12` qualifiées) comme des preuves causales ou des prévisions opérationnelles temps réel.
  - Revendiquer la traçabilité complète du pipeline amont `21 416 → 6 724` tant que les 8 artefacts intermédiaires ne sont pas versés au dépôt.

---

## 10. Bilan sans doublon des 66 identifiants et contrôle des régressions

- **Total traité et consigné dans [CORRECTION_STATUS.csv](../../CORRECTION_STATUS.csv)** : **66 identifiants uniques** (`AUD-001` à `AUD-066`), **0 doublon**, **0 omission**.
- **Répartition par gravité initiale** : `5 P0` (5/5 `corrigé et vérifié`), `34 P1` (`32` `corrigé et vérifié`, `2` `partiellement traité` sur dépendances externes `AUD-006`, `AUD-034`), `25 P2` (`22` `corrigé et vérifié`, `3` `partiellement traité` : `AUD-014`, `AUD-045`, `AUD-062`), `2 P3` (`2/2` `corrigé et vérifié`).
- **Régressions détectées et éliminées avant clôture** :
  1. Un déballage 3-uplet attendu par `tests/test_audit_fixes.py` sur `_fit_ridge_cv_numpy` avait été cassé lors de l'ajout de `fold_dates` → corrigé proprement par paramètre `return_folds: bool = False` (100 % rétrocompatible).
  2. Un décalage de structure (`dict` vs `list[dict]`) sur `homogeneous_subgroups` entre `src/descriptive_statistics.py` et `src/statistical_dashboard.py` a été repéré et aligné avant validation finale.
  3. **0 régression ouverte** : les `101` tests historiques + `54` nouveaux tests de contrats/pages (`155/155`) passent intégralement.
- **Contraintes respectées** : aucun `git commit`, `git push`, déploiement ou publication externe effectué ; `mobilite_casa_settat_final.csv` et le kit de preuves initial strictement intacts ; aucune page supprimée ; aucun affaiblissement TLS.
