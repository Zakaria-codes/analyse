# Plan de Soutenance & Scénario de Démonstration — Mobility Insights Casablanca–Settat (v1.1.0)

> Durée recommandée : **15 minutes de présentation** + **5 minutes de démonstration en direct** + **Questions/Réponses**.

## 1. Structure du diaporama (12 diapositives)

1. **Titre & contexte** : Mobility Insights — Casablanca–Settat (`1960–2026`, `v1.1.0`, 14 pages, jeu de données unique consolidé `6 724 × 48`, 18 sources).
2. **Problématique & enjeux régionaux** : dynamique de la 1re région économique du Maroc (`7,69 M` hab. au RGPH 2024) et fragmentation des données de mobilité.
3. **Audit & consolidation sélective du dataset (v1.0 → v1.1 + couche dérivée v1.2)** : transparence absolue (**6,87 %** officielles préservées bit-à-bit, **93,13 %** reconstruites), banc de **112 expériences empiriques** sur 5 séries officielles (`Kalman RTS`, `Denton–Cholette`, `Chow–Lin`, `PCHIP`, `Linéaire`), **7 870 entrées** au journal v1.0→v1.1 (`3 799` primaires + `4 071` dérivées) + couche analytique dérivée réversible (`data/derived/`, `515` taux d'urbanisation recalculés sur lignes interpolées), `0` comptage décimal interdit (vs `1 490`), `0` écart TCSP 2025 (vs `520`).
4. **Garde-fous Data Engineering & incertitude** : registre centralisé, stock vs flux, anti-double comptage TCSP/national, provenance cellule par cellule (`15 929` entrées) et `3 615` intervalles d'incertitude empiriquement calibrés.
5. **Architecture logicielle multipage** : `app.py` (`st.navigation`, 14 pages), un seul chargeur de production (`ui/data_context.py`), `src/` (SIG, Statistiques, Forecasting, Reconstruction), CI GitHub Actions et déploiement natif Streamlit Community Cloud (sans Docker, pic RAM `86,7 Mo`).
6. **Pilotage stratégique & BI** : vue exécutive Page `01` et cohérence visuelle (`DM Sans`, Navy/Teal/Amber).
7. **Intelligence territoriale SIG (Page 02)** : 12 couches OSM vérifiées, 9 provinces, `220` stations, `1 924,7 km`, filtrage par dates d'ouverture et tampons euclidiens `400–800 m`.
8. **Analyse statistique avancée (Page 08)** : 5 pôles / 10 modules (FDR, corrélations brutes vs $\Delta_1$, STL, ADF/KPSS, tests d'hypothèses, régressions, ACP/clustering) + exemple concret d'artefact corrigé (`Accidents vs Décès` `r = +0,824 → -0,256`).
9. **Intelligence prédictive & ML (Page 09)** : 10 modèles, zéro data leakage, backtesting aligné sur fin d'année civile (décembre), calibration hybride pré-test et parcimonie scientifique.
10. **Résultats prédictifs vérifiés** : `IPC Transport (100 % officiel, Test MASE 0,901)`, `Tramway (MASE 2,798 → 1,488 ; IC 95 % 100 %)`, `A3–A31 (IC 95 % 8,3 % → 91,7 %)`, `Bus (MASE 1,107 → 0,235)`, `Busway (n=22, garde-fou baselines)`.
11. **Qualité logicielle & validation complète** : **155 / 155 tests Pytest** verts (**71 %** de couverture combinée `src/ui/pages`, **0 erreur** critique `ruff` — voir [README.md](../README.md) et la CI), validation navigateur Playwright sur **14/14 pages** (pile courante `Streamlit 1.68.0` et plancher `Streamlit 1.36.0`, `0` exception, `0` débordement horizontal).
12. **Limites scientifiques, perspectives & conclusion**.

## 2. Scénario de démonstration en direct (5 minutes)

1. **Page `01 — Tableau de bord stratégique`** (45 s) : présenter les 5 KPIs, les graphiques exécutifs, changer `Période rapide` → `2012–2026`, vérifier la persistance sur `04 — Performance réseaux`, puis cliquer sur `Réinitialiser les filtres`.
2. **Page `02 — Cartographie SIG`** (60 s) : basculer entre `Carte des infrastructures` et `Choroplèthe`, illustrer le filtrage temporel pré-ouverture et l'onglet `Analyse spatiale` (tampons `400/500/800 m`).
3. **Page `08 — Analyse statistique avancée`** (60 s) : ouvrir le pôle *Relations et dépendances* (corrélation brute vs $\Delta_1$), puis ouvrir l'encart *Sensibilité à la reconstruction*.
4. **Page `09 — Prévisions & ML`** (75 s) : exécuter `Demande Tramway` (montrer l'avertissement *Projection exploratoire*, la règle de parcimonie et l'onglet `Incertitude et fiabilité` avec l'audit *Vintage-Aware*), puis comparer avec `IPC Transport (100 % Officiel)`.
5. **Page `11 — Fiabilité & qualité` & `12 — Exploration & export`** (60 s) : montrer la sous-section d'audit (provenance cellule par cellule, `112` tests de validation, contrôles physiques dynamiques) et les exports (brut fidèle v1.1.0 ou analytique dérivé v1.2.0 + fichiers de traçabilité) sur Page 12.
