# Plan de Soutenance & Scénario de Démonstration — Mobility Insights Casablanca–Settat

> Durée recommandée : **15 minutes de présentation** + **5 minutes de démonstration en direct** + **Questions/Réponses**.

## 1. Structure du diaporama (12 diapositives)

1. **Titre & contexte** : Mobility Insights — Casablanca–Settat (`1960–2026`, 14 pages, 6 724 obs., 18 sources).
2. **Problématique & enjeux régionaux** : explosion de la mobilité dans la 1re région économique du Maroc et fragmentation des données.
3. **Construction & audit du dataset** : 6 724 × 48, 0 doublon, transparence sur les **93,13 %** de données mixtes/interpolées/estimées vs **6,87 %** officielles directes.
4. **Garde-fous Data Engineering** : registre centralisé de 22 indicateurs, stock vs flux, anti-double comptage TCSP/national, neutralisation broadcast macro.
5. **Architecture logicielle multipage** : diagramme Mermaid (`app.py`, `ui/`, `pages/` 01–14, `src/`, `src/forecasting/`, CI GitHub Actions + Streamlit Community Cloud).
6. **Pilotage stratégique & BI** : vue exécutive Page 01 (gains mesurés : chargement −62,4 %, scroll −84,2 %).
7. **Intelligence territoriale SIG (Page 02)** : 12 couches OSM vérifiées, 220 stations, 1 924,7 km, filtrage temporel d'ouverture, buffers UTM 29N à vol d'oiseau.
8. **Analyse statistique avancée (Page 08)** : 5 pôles / 10 modules (FDR, corrélations brutes vs $\Delta_1$, STL, ADF/KPSS, tests d'hypothèses, régressions chronologiques, ACP/clustering sur 9 provinces).
9. **Intelligence prédictive & ML (Page 09)** : 10 modèles, zéro data leakage, Train/Val/Backtest/Test intact, incertitude 80/95 %, projections 2030.
10. **Résultats empiriques honnêtes** : comparaison `IPC Transport (100 % officiel, Test MASE 0,83–0,90)` vs `Tramway` (chocs structurels) vs `Busway` (blocage automatique des modèles complexes sur $n=22$).
11. **Qualité logicielle, tests & déploiement** : 55 tests `pytest` verts, validation navigateur 5 résolutions, GitHub Actions CI Python natif et déploiement direct Streamlit Community Cloud.
12. **Limites scientifiques, perspectives & conclusion**.

## 2. Scénario de démonstration en direct (5 minutes)

1. **Page `01 — Tableau de bord stratégique`** (45 s) : montrer les 5 KPIs, les 2 graphiques au-dessus de la ligne, changer `Période rapide` → `2012–2026` et vérifier la persistance des filtres sur `04 — Performance réseaux`, puis cliquer sur `Réinitialiser les filtres`.
2. **Page `02 — Cartographie SIG`** (60 s) : basculer entre `Carte des infrastructures` et `Choroplèthe`, activer une couche Tramway/Busway, montrer le filtrage par date d'ouverture et l'onglet `Analyse spatiale` (tampons UTM 29N).
3. **Page `08 — Analyse statistique avancée`** (60 s) : illustrer le sélecteur des 5 pôles (ex. *Relations et dépendances* : corrélation brute vs $\Delta_1$ + ACP provinciale).
4. **Page `09 — Prévisions & ML`** (75 s) : montrer `Demande Tramway` (courbes Historique / Validation / Test / Futur + IC 80/95 % + projection 2030), puis basculer sur `IPC Transport (100 % Officiel)` et `Busway (série courte)` pour démontrer les garde-fous scientifiques en direct.
5. **Page `10 — Synthèse & décisions` & `11 — Fiabilité`** (45 s) : montrer les recommandations chiffrées exportables en CSV et l'inventaire des 18 sources officielles.
