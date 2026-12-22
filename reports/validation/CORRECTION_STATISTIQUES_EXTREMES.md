# Rapport de Correction — Extrêmes Globaux et Détection d'Anomalies (Tukey)

> **Projet :** Mobility Insights — Casablanca–Settat (`v1.2.0`)  
> **Périmètre :** Statistiques descriptives, extrêmes globaux (min/max), méthode de Tukey (`1,5 × IQR`), constats automatiques, cartes KPI, recommandations et exports CSV.  
> **Environnement vérifié :** Python `3.12.10`, Streamlit `1.69.0`, Pytest `9.2.0`, Ruff (`0` erreur).  
> **Intégrité du CSV brut :** `mobilite_casa_settat_final.csv` strictement intact (`6 724 × 48`, empreinte SHA-256 LF `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`).

---

## 1. Cause exacte du défaut principal

Dans [src/statistical_insights.py](../../src/statistical_insights.py) (anciennes lignes `354–383`), la génération du constat statistique automatique sur le taux de saturation effectuait :

```python
outliers = clean_sat[(vals < q1 - 1.5 * iqr) | (vals > q3 + 1.5 * iqr)]
max_row = outliers.loc[outliers["_value"].idxmax()]
# ...
f"Maximum observé : {max_row['_value']:.1f} % ({_seg_label(str(max_row['Segment']))}, {max_row['_date'].strftime('%Y-%m')})."
```

Le code cherchait donc le maximum **dans le seul sous-ensemble des observations atypiques (`outliers`)** au lieu de le calculer sur **l'ensemble des observations valides du périmètre filtré**. Dès qu'une sélection ne contenait qu'une ou plusieurs **anomalies basses** (sans anomalie haute), `outliers["_value"].idxmax()` renvoyait la valeur atypique basse la plus élevée et l'étiquetait à tort comme **`Maximum observé`**.

**Reproduction exacte sur Tramway de Casablanca — Année 2025 (`n = 12` mois) :**
- Données réelles : `54,3 ; 58,8 ; 58,3 ; 57,5 ; 58,0 ; 58,4 ; 56,0 ; 47,0 ; 56,1 ; 56,7 ; 55,1 ; 59,0 %` (`Estimee_Modele`, `0 %` direct).
- Paramètres réels : moyenne = **`56,27 %`** (`56,3 %`), médiane = **`57,1 %`**, `Q1 = 55,775 %`, `Q3 = 58,325 %`, `IQR = 2,55 %`, écart-type = **`3,28 %`**, bornes de Tukey `[51,95 % ; 62,15 %]`, minimum global = **`47 %`** (`août 2025`), maximum global = **`59 %`** (`décembre 2025`), `1` valeur atypique basse (`47 %`, août 2025) et `0` valeur atypique haute.
- **Ancien texte erroné :** *« La règle de Tukey (1,5 × IQR) identifie 1 point(s) extrême(s) (intervalle nominal [52.0 % ; 62.1 %]). Maximum observé : 47.0 % (Tramway de Casablanca, 2025-08). »*

---

## 2. Incohérences similaires détectées lors de l'audit complet

L'audit systématique de tous les modules statistiques, pages Streamlit et exports a révélé **5 incohérences connexes** :

1. **18 couples segment × année historiquement inversés dans `src/statistical_insights.py` :** le même bug affichait l'anomalie basse d'août comme « Maximum observé » pour **Tramway** (`2013–2019`, `2021–2023`, `2025` : 11 années), **Busway** (`2025` : `69,2 %` au lieu de `86,9 %`) et **TNR** (`2019`, `2021–2025` : 6 années, ex. `77,2 %` au lieu de `97,0 %` en 2025).
2. **Base complète (`1960–2026`) :** le texte d'anomalies masquait le minimum global (`10,2 %`, Tramway avril 2020), ne séparait pas les `10` anomalies basses des `28` anomalies hautes, et n'indiquait ni la valeur manquante (`1` en déc. 2012) ni les `49` zéros structurels pré-ouverture exclus.
3. **Libellés de cartes KPI ambigus sur Page 01 ([pages/strategic_dashboard.py](../../pages/strategic_dashboard.py)) et Page 03 ([pages/temporal_dynamics.py](../../pages/temporal_dynamics.py)) :**
   - Sur Page 01, la carte KPI affichait **`Saturation max (comparée) = 56.3 %`** même lorsqu'un seul réseau (`Tramway 2025`) était sélectionné — alors que `56,3 %` est la **moyenne** (et le max réel `59 %`), créant trois valeurs contradictoires (`56,3 %`, `47,0 %`, `59,0 %`) sur la même page.
   - Sur Page 03, les cartes de moyenne inter-réseaux portaient le libellé `Saturation max (fenêtre commune)` / `Saturation maximale` au lieu de `Saturation moy. max`.
4. **Absence d'un bloc dédié Extrêmes globaux & Tukey sur Page 06 ([src/statistical_dashboard.py](../../src/statistical_dashboard.py)) et gestion des ex æquo sur les séries temporelles ([src/time_series_analysis.py](../../src/time_series_analysis.py)) :** Module 1 n'exposait pas explicitement les extrêmes globaux et anomalies Tukey basses/hautes avec export CSV ; Module 2 (`idxmax` / `idxmin`) ne signalait pas les ex æquo éventuels.
5. **Contrôle Tukey non borné sur `n < 4` et absence de séparation bas/haut dans [src/statistical_validation.py](../../src/statistical_validation.py) :** `Extrêmes (IQR)` agrégeait anomalies basses et hautes et évaluait Tukey même sur petits effectifs (`n < 4`). De plus, `_cached_stat_insights` sur Page 01 passait toujours `reliability_mode="all_observations"` au lieu d'aligner le contrôle cellulaire sur le filtre de fiabilité actif.

---

## 3. Fichiers modifiés et corrections appliquées

| Fichier | Corrections implémentées |
| --- | --- |
| [src/descriptive_statistics.py](../../src/descriptive_statistics.py) | Ajout du moteur centralisé `analyze_extremes_and_tukey_anomalies()`, des 6 catégories normalisées (`VALEUR_MINIMALE_GLOBALE`, `VALEUR_MAXIMALE_GLOBALE`, `VALEUR_ATYPIQUE_BASSE`, `VALEUR_ATYPIQUE_HAUTE`, `VALEUR_STRUCTURELLE`, `VALEUR_MANQUANTE`), du formateur français `format_fr_metric_value()` et du générateur dynamique `format_extremes_and_tukey_summary_fr()` gérant l'ensemble des 15 cas limites (vide, `n=1`, `n=2`, `n<4`, constante, `IQR=0`, manquants, négatifs, ex æquo min/max, anomalies basses/hautes/mixtes, dates non consécutives, zéros pré-ouverture). |
| [src/statistical_insights.py](../../src/statistical_insights.py) | Ajout de `analyze_filtered_indicator_extremes()` (strict respect des filtres actifs, comptage explicite des manquants et zéros structurels avant exclusion des calculs actifs). Remplacement intégral du bloc #8 par le moteur centralisé ; propagation des paramètres `segments`, `zones`, `months` ; nettoyage du texte sur événement documenté absent dans le bloc ruptures. |
| [pages/strategic_dashboard.py](../../pages/strategic_dashboard.py) | Alignement complet KPI 3 (`Saturation moyenne` avec sous-texte `Min 47 % · Max 59 %` en mode unique ; `Saturation moy. max (comparée)` en multi-modes), recommandation saturation (moyenne + min/max globaux datés), constats automatiques et export CSV. Alignement du `reliability_mode` de `_cached_stat_insights` sur les statuts sélectionnés en barre latérale. |
| [src/statistical_dashboard.py](../../src/statistical_dashboard.py) | Intégration en Module 1 du bandeau `Extrêmes globaux & anomalies Tukey` (même moteur que Page 01) + tableau de classification et export CSV (`extremes_anomalies_tukey_*.csv`). Affichage explicite des ex æquo en Module 2 (`Maximum global` / `Minimum global`). |
| [src/time_series_analysis.py](../../src/time_series_analysis.py) | Enrichissement de `compute_time_series_metrics()` avec `peak_dates_all`, `n_peak_ties`, `trough_dates_all`, `n_trough_ties` sans casser les clés existantes. |
| [src/statistical_validation.py](../../src/statistical_validation.py) | Ajout de la garde `len(clean) >= 4 and iqr > 1e-12` et séparation des colonnes `Atypiques bas (IQR)` et `Atypiques hauts (IQR)` en complément de `Extrêmes (IQR)`. |
| [pages/temporal_dynamics.py](../../pages/temporal_dynamics.py) | Correction des libellés KPI en `Saturation moy. max (fenêtre commune)` / `Saturation moy. max`. |
| [tests/test_extremes_and_tukey.py](../../tests/test_extremes_and_tukey.py) | Nouvelle suite de 11 tests de non-régression couvrant tous les scénarios obligatoires, les 18 couples segment×année historiques, la concordance UI Page 01 & Page 06 via `AppTest`, les exports CSV et l'empreinte SHA-256 du CSV brut. |

---

## 4. Résultats avant et après correction

L'ensemble des `29` cas de contrôle (21 cas réels + 8 cas synthétiques) est consigné dans [VALIDATION_STATISTIQUES_EXTREMES.csv](VALIDATION_STATISTIQUES_EXTREMES.csv) (**`29 / 29 CONFORME`**).

| Cas de contrôle | Avant correction | Après correction (texte réel généré) |
| --- | --- | --- |
| **Tramway 2025** (`n=12`, 100 % estimé) | `Maximum observé : 47.0 % (Tramway de Casablanca, 2025-08)` · KPI `Saturation max = 56.3 %` | **KPI :** `Saturation moyenne = 56.3 %` (`Min 47 % · Max 59 % · 12 mois actifs`) · **Constat :** *« La saturation moyenne atteint 56,3 % sur les 12 mois de l'année 2025 (médiane : 57,1 % ; Q1–Q3 : 55,8 %–58,3 % ; IQR : 2,5 % ; écart-type : 3,3 %). Le minimum global est de 47 % en août 2025 et le maximum global est de 59 % en décembre 2025. La méthode de Tukey (1,5 × IQR ; bornes [52 % ; 62,1 %]) identifie 1 valeur atypique basse : 47 % en août 2025, sans valeur atypique haute. »* |
| **Busway 2025** (`n=12`) | `Maximum observé : 69.2 % (2025-08)` | Moyenne `82,8 %` · Minimum global **`69,2 %`** (`août 2025`) · Maximum global **`86,9 %`** (`décembre 2025`) · `1` valeur atypique basse (`69,2 %`), sans valeur atypique haute |
| **TNR 2025** (`n=12`) | `Maximum observé : 77.2 % (2025-08)` | Moyenne `92,5 %` · Minimum global **`77,2 %`** (`août 2025`) · Maximum global **`97 %`** (`décembre 2025`) · `1` valeur atypique basse (`77,2 %`), sans valeur atypique haute |
| **Base complète** (`n=370`, `49` pré-ouv., `1` manq.) | `38 point(s) extrême(s). Maximum observé : 97.0 %` (min global, manquants et séparation bas/haut absents) | Moyenne `59,4 %` · Minimum global **`10,2 %`** (`Tramway, avril 2020`) · Maximum global **`97 %`** (`TNR, décembre 2025`) · **`10` anomalies basses + `28` anomalies hautes** · `49` zéros pré-ouverture exclus · `1` valeur manquante signalée |
| **Tramway août 2025** (`n=1`) | Aucun constat descriptif (`len < 12`) | Observation unique `47 %` (`août 2025`) · minimum = maximum = moyenne ; écart-type et Tukey non applicables (`n = 1`) |
| **Busway 2021** (`0` active, `12` pré-ouv.) | Aucun constat statistique dédié | Période pré-ouverture : `12` zéros structurels exclus des calculs d'exploitation active ; aucun min/max ni anomalie calculé ; aucune mention erronée « estimée/reconstruite » |

---

## 5. Tests et contrôles réellement exécutés

1. **Tests ciblés (`tests/test_extremes_and_tukey.py`) :** **`11 passed, 0 failed`** en `9,49 s` (incluant `AppTest` réel sur Page 01 et Page 06 vérifiant le HTML rendu pour `Tramway 2025`, la concordance avec `insights_to_dataframe()` et l'empreinte SHA-256).
2. **Suite complète du projet :** `python -m pytest tests/ -q --cov=src --cov=ui --cov=pages --cov-report=term-missing --cov-fail-under=50`
   - Résultat : **`202 passed, 0 failed, 0 skipped`** en `182,37 s`.
   - **Couverture combinée (`src/ + ui/ + pages/`) : `88,27 %`** (`11 913` instructions) :
     - `src/statistical_validation.py` : **`97 %`**
     - `pages/strategic_dashboard.py` : **`96 %`**
     - `src/statistical_insights.py` : **`94 %`**
     - `src/descriptive_statistics.py` : **`92 %`**
     - `src/statistical_dashboard.py` : **`78 %`**
3. **Qualité statique (`ruff check .`) :** **`All checks passed!`** (`0` erreur).
4. **Intégrité du fichier brut :** `mobilite_casa_settat_final.csv` strictement inchangé (`77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`).

---

## 6. Limites restantes assumées

1. **Sensibilité de Tukey sur séries saisonnières courtes (`n = 12`) :** sur un seul exercice mensuel (12 mois), un creux saisonnier normal (ex. août pour Tramway, Busway et TNR) peut passer sous `Q1 - 1,5 × IQR` lorsque les 11 autres mois sont très concentrés. L'application le signale explicitement comme **valeur atypique statistique** sans jamais le supprimer ni en déduire automatiquement une anomalie de collecte ou une cause métier.
2. **Séries majoritairement modélisées (`100 %` pour le taux de saturation) :** les profils mensuels de saturation étant issus de modèles capacitaires et de bilans désagrégés, chaque constat rappelle explicitement la part estimée/reconstruite et la nécessité de comptages terrain en heure de pointe.
3. **Échelle de regroupement multi-réseaux :** lorsque plusieurs réseaux de capacités hétérogènes sont analysés ensemble dans un seul périmètre de saturation, la règle de Tukey reflète aussi les écarts inter-réseaux (ex. TNR vs Tramway) ; le filtrage par réseau reste recommandé pour isoler les variations intra-réseau.
