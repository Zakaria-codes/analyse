# Audit Final Indépendant — Mobility Insights Casablanca–Settat (`v1.2.0`)

**Date de l'audit post-remédiation :** 22 décembre 2026  
**Référence de comparaison :** Audit initial indépendant du 22 décembre 2026 (`main / 8033cf4`, note initiale **`75 / 100`**)  
**Environnement d'exécution vérifié :** Python `3.12.10` propre (`constraints-py312.txt`, `Streamlit 1.69.0`), Playwright Chromium, GitHub Actions CI configurée pour Python `3.11` & `3.12`  
**Intégrité du CSV brut `mobilite_casa_settat_final.csv` :** strictement intact (`6 724 × 48`, SHA-256 LF `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`)

---

## 1. Verdict final neutre & tableau de notation Avant / Après

### Note finale indépendante : **`89 / 100`** *(+14 points vs `75 / 100` initial)*

> **Verdict :** **PRÊT AVEC RÉSERVES SCIENTIFIQUES STRUCTURELLES (`READY WITH LIMITATIONS`)**.  
> **Pourquoi la note s'établit honnêtement à `89 / 100` et non `≥ 90 / 100` :** 100 % des défauts logiciels, filtres, KPI, exports CSV, statistiques, SIG hors ligne, UI/UX, CI et documentaires (`P0` et `P1`) ont été corrigés et vérifiés empiriquement. Toutefois, conformément à l'exigence de priorité absolue à l'honnêteté scientifique, **11 points de pénalité structurelle sont délibérément maintenus** : **−5 points** sur les sources (93,13 % d'observations non directes et absence de documents primaires mensuels opérateurs), **−3 points** sur le pouvoir prédictif réel (instabilité multi-périodes des IPC face au Naïf, 0 série annuelle qualifiable, 5/7 séries reconstruites), **−1 point** sur l'incertitude non calibrable de 79,51 % des cellules reconstruites, **−1 point** sur les limites d'inférence statistique sur données reconstruites, **−0,5 point** sur la staticité OSM 2026 / tampons euclidiens, et **−0,5 point** sur l'absence locale de l'interpréteur Python 3.11 (couvert par la matrice CI).

| # | Critère d'évaluation | Barème | Note Avant (`8033cf4`) | Note Après (`v1.2.0`) | Écart | Justification factuelle & pénalités maintenues |
| :---: | --- | :---: | :---: | :---: | :---: | --- |
| 1 | **Sources et fiabilité des données** | `/15` | `9` | **`10`** | `+1` | `+1` : provenance cellulaire en 9 catégories (`src/provenance.py`), `KPI_Estimes` strict, séparation des 49 zéros pré-ouverture, `SOURCE_EVIDENCE_REGISTER.csv` (18 cellules RGPH 2024 vérifiées à l'habitant près + jalons T1–T4/BW1–BW2/A31 + totaux ONCF), suppression des libellés ambigus. **−5 pts maintenus** : `93,13 %` de données non directes et absence persistante d'archives PDF/XLS mensuelles opérateurs (`BLOQUÉ PAR SOURCE EXTERNE`). |
| 2 | **Data Engineering et reconstruction** | `/15` | `14` | **`14`** | `0` | Pipeline isolé 100 % reproductible (`112/112` essais, `462/462` officielles protégées, `0` violation physique), exports centralisés (`src/derived_layer.py`), analyse démographique territoriale publiée, SHA-256 intact. **−1 pt maintenu** : incertitude empiriquement calibrable sur seulement `20,49 %` (`2 847 / 13 894`) des cellules reconstruites (les autres étant honnêtement marquées non calibrables). |
| 3 | **Exactitude des KPI et filtres** | `/15` | `10` | **`15`** | `+5` | **Tous les écarts reproductibles éliminés et prouvés** : suppression du repli `df_full` (`len < 24`) en Page 01, comptage réel des réseaux en service (`Busway + 2021 = 0`), fenêtre commune dynamique (`22`/`12`/`1` mois), double export Brut/Analytique vérifié par téléchargement réel Chromium (`7/7 CONFORME`), et **16/16 invariants KPI** conformes (`VALIDATION_KPI.csv`). |
| 4 | **Analyse statistique** | `/10` | `8` | **`9`** | `+1` | Corrélations appariées strictes (`Immatriculations ↔ Accidents` : `2016, 2017 et 2020`, `36` mois communs, triple lecture `+0,868 / +0,356 / +0,027`, mention `max-de-4`) et critères de suffisance sur la sensibilité (Tramway 1 mois direct → `Comparaison non concluante`). **−1 pt maintenu** : limite structurelle d'inférence sur séries majoritairement reconstruites (`93,13 %`). |
| 5 | **Prévisions et validation prédictive** | `/15` | `10` | **`12`** | `+2` | Suppression de `"Qualifié"` en dur, qualification dynamique en **6 statuts** liée au modèle affiché (`sel_m`) + horizon + fraîcheur, intégration en direct de la contre-épreuve 4 fenêtres IPC (`1,402 / 2,292 / 1,000 / 0,994` → agrégé `1,252` classant IPC Transport en `Scénario exploratoire`), métrique de biais ajoutée. **−3 pts maintenus** : gain prédictif réel faible/instable face au Naïf, `0/7` série annuelle qualifiable, `5/7` séries reconstruites conditionnelles et intervalles heuristiques. |
| 6 | **Cartographie SIG** | `/10` | `9` | **`9,5`** | `+0,5` | Ajout d'un **mode vectoriel local 100 % hors ligne** (`Plotly` sur GeoJSON locaux WGS84) + garde JS `tileerror` sur Folium (`0` erreur JS dans Chromium tuiles bloquées) + clarifications points/quais, voies aller-retour et dates inconnues. **−0,5 pt maintenu** : géométries OSM millésime 2026 statiques et tampons euclidiens à vol d'oiseau sans graphe piéton. |
| 7 | **Architecture, code et tests** | `/10` | `8` | **`9,5`** | `+1,5` | CI `.github/workflows/ci.yml` réparée (8 pages, 4 catégories, 1 défaut, smoke `AppTest`, `pip check`), `ruff check .` = **0 erreur**, suite portée à **172 passed / 0 failed**, couverture relevée de **`74,37 %` → `87,19 %`** (`pipeline.py` `0→94 %`, `validation.py` `19→98 %`, `filters.py` `44→85 %`), `constraints-py312.txt` vérifié. **−0,5 pt maintenu** : ré-exécution locale effectuée sous Python `3.12.10` uniquement (Python `3.11` absent de ce poste Windows, couvert par la matrice GitHub Actions). |
| 8 | **Interface UI/UX** | `/5` | `4` | **`5`** | `+1` | Chargement paresseux Page 06 (`16 → 2` graphiques Plotly, **−87,5 %** ; calcul serveur **−84,0 %**), libellés IPC non tronqués à `390 px`, zéro code interne `Tramway_Casa`, zéro `inf`/`NaN`/`None`, **8/8 pages** et **7/7 viewports** (`1920` à `360 px`) à **`0 px` de débordement** dans Chromium. |
| 9 | **Documentation** | `/5` | `3` | **`5`** | `+2` | 100 % de la documentation active alignée sur les **8 pages / 4 catégories**, distinction claire moteur vs UI, 16 captures réelles desktop/mobile actualisées, 0 lien brisé, 15 livrables complets et vérifiables. |
| — | **TOTAL** | **`/100`** | **`75 / 100`** | **`89 / 100`** | **`+14`** | **Plateforme académique et exploratoire de haut niveau, scientifiquement honnête ; usage décisionnel budgétaire/dimensionnement toujours conditionné à l'acquisition de données primaires mensuelles opérateurs.** |

---

## 2. Rapport de couverture réel (`pytest --cov=src --cov=ui --cov=pages`)

Exécution réelle sur Python `3.12.10` (`pytest 9.2.0`, `pytest-cov 7.1.0`, durée `111,82 s`) : **`172 passed, 0 failed, 0 skipped`**.

| Indicateur global | Avant (`8033cf4`) | Après (`v1.2.0`) | Évolution |
| --- | :---: | :---: | :---: |
| Tests exécutés & réussis | `150 passed` | **`172 passed`** (`0 failed`, `0 skipped`) | **`+22` tests** |
| Instructions couvertes (`src/ui/pages`) | `74,37 %` | **`87,19 %`** (`9 246 / 10 605`, `1 359` manquées) | **`+12,82 pts`** |
| `src/reconstruction/pipeline.py` | `0 %` | **`94 %`** (`431` stmts, `28` missed) | **`+94 pts`** |
| `src/reconstruction/validation.py` | `19 %` | **`98 %`** (`330` stmts, `8` missed) | **`+79 pts`** |
| `src/reconstruction/audit.py` | `0 %` | **`97 %`** (`125` stmts, `4` missed) | **`+97 pts`** |
| `src/reconstruction/comparison.py` | `0 %` | **`95 %`** (`83` stmts, `4` missed) | **`+95 pts`** |
| `src/reconstruction/method_selection.py` | `0 %` | **`97 %`** (`72` stmts, `2` missed) | **`+97 pts`** |
| `src/reconstruction/sensitivity.py` | `0 %` | **`94 %`** (`98` stmts, `6` missed) | **`+94 pts`** |
| `src/reconstruction/provenance.py` | `54 %` | **`83 %`** (`107` stmts, `18` missed) | **`+29 pts`** |
| `ui/filters.py` | `44 %` | **`85 %`** (`210` stmts, `32` missed) | **`+41 pts`** |
| `ui/navigation.py` | `80 %` | **`100 %`** (`25` stmts, `0` missed) | **`+20 pts`** |
| `src/provenance.py` *(nouveau)* | — | **`86 %`** (`158` stmts, `22` missed) | Nouveau |
| `pages/strategic_dashboard.py` | — | **`91 %`** (`220` stmts, `19` missed) | Renforcé |
| `pages/data_explorer.py` | — | **`95 %`** (`253` stmts, `12` missed) | Renforcé |
| `pages/forecasting.py` | — | **`85 %`** (`240` stmts, `35` missed) | Renforcé |
| `src/forecasting/backtesting.py` | — | **`95 %`** (`390` stmts, `21` missed) | Renforcé |
| `src/statistical_insights.py` | — | **`99 %`** (`143` stmts, `1` missed) | Renforcé |

*(Seul module sous 70 % : `src/time_series_analysis.py` à `68 %`, lié aux branches de repli sans `statsmodels` et cas limites de décomposition — sans aucune exclusion artificielle du périmètre de couverture.)*

---

## 3. Synthèse des vérifications empiriques

- **Qualité statique & dépendances** : `python -m ruff check .` = **`0` erreur** ; `python -m pip check` = **`No broken requirements found.`**
- **Invariants KPI (`VALIDATION_KPI.csv`)** : **`16 / 16 CONFORME`**.
- **Exports CSV (`VALIDATION_EXPORTS.csv`)** : **`7 / 7 CONFORME`** (vérifiés par téléchargement réel Chromium sur Page 08).
- **Prévisions (`BENCHMARK_PREVISIONS.csv`)** : `27` évaluations (`7` MS@12m, `7` YS@3y, `IPC@24m`, `4` fenêtres IPC Transport + `4` fenêtres IPC Carburants + `4` origines historiques antérieures).
- **Playwright Chromium E2E (`PERFORMANCE_AVANT_APRES.md`)** : **8/8 pages** en Desktop `1440×900` et Mobile `390×844` (`0` exception, `0` erreur JS, `0 px` débordement), **7/7 viewports** (`1920` à `360 px`) à `0 px` débordement, Page 06 passée de `16 → 2` graphiques Plotly initiaux (`−87,5 %`), Page 02 hors ligne à `0` erreur JS.
- **Documentation & liens** : `0` lien Markdown relatif brisé sur tous les fichiers racine et `docs/`.

---

## 4. Inventaire des problèmes et limites restant à résoudre

| ID | Type | Priorité | Description factuelle | Action requise pour levée complète | Statut |
| --- | --- | :---: | --- | --- | :---: |
| `REM-01` | Source externe | Haute (scientifique) | **93,13 %** (`6 262 / 6 724`) d'observations non directes ; absence de PDF/tableaux primaires mensuels opérateurs (Casa Transports mensuel, TNR, MEE/DGR brut, NARSA provincial, extraction brute HCP IPC `2017–2026`, Bus/Taxis). | Obtenir et archiver (selon licences) les exports primaires officiels auprès de Casa Transports, HCP, ONCF, ADM, MEE/DGR et NARSA. | `BLOQUÉ PAR SOURCE EXTERNE` |
| `REM-02` | Source externe | Moyenne | Divergence publique à arbitrer sur le bilan 2025 Tramway+Busway (`110 M` dans le CSV vs ~`76 M` cités dans certains documents EEP) et statut rural exact de `Casablanca - Médiouna - Nouaceur` en sécurité routière. | Vérification sur rapport annuel officiel Casa Transports 2025 et table de passage NARSA / Gendarmerie Royale. | `BLOQUÉ PAR SOURCE EXTERNE` |
| `REM-03` | Prévision | Moyenne (scientifique) | Pouvoir prédictif faible/instable sur les séries IPC face au Naïf (`ratio agrégé 1,252` sur 4 fenêtres pour IPC Transport ; `0,999` pour IPC Carburants) ; `0/7` série annuelle qualifiable (`n_test ≤ 3`) ; intervalles 80/95 % heuristiques. | Intégrer des variables explicatives mensuelles officielles exogènes (prix internationaux pétrole/carburants, offre km-places mensuelle réelle) et accumuler de nouvelles observations directes indépendantes *out-of-time*. | `BLOQUÉ PAR SOURCE EXTERNE` |
| `REM-04` | Reconstruction | Moyenne (scientifique) | Seules `20,49 %` (`2 847 / 13 894`) des cellules reconstruites du candidat disposent d'intervalles empiriquement calibrables. | Disposer de bancs mensuels directs supplémentaires sur `Tramway`, `A3–A31`, `TNR` et `Immatriculations` pour calibrer les résidus empiriques. | `BLOQUÉ PAR SOURCE EXTERNE` |
| `REM-05` | SIG | Basse (scientifique) | Géométries OpenStreetMap reflétant uniquement l'instantané 2026 (pas d'historique géométrique annuel) et tampons d'accessibilité euclidiens (`400–800 m` vol d'oiseau). | Exploiter des snapshots OSM historiques et un moteur de routage piéton sur graphe réel (`OSRM` / `Valhalla` / `OSMnx` hors-ligne) pour des isochrones temps de marche. | `BLOQUÉ PAR SOURCE EXTERNE` |
| `REM-06` | Environnement CI | Basse (technique) | Ré-exécution locale de la suite `172` tests validée sous Python `3.12.10` uniquement (Python `3.11` non installé sur le poste Windows local). | Déclencher le workflow `.github/workflows/ci.yml` sur GitHub Actions (matrice `3.11` et `3.12`) après autorisation explicite de commit/push. | `À VÉRIFIER` *(en CI distante après push autorisé)* |
