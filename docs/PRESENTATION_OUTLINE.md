# Plan de Soutenance & Scénario de Démonstration — Mobility Insights Casablanca–Settat (`v1.2.0`)

> Durée recommandée : **15 minutes de présentation** + **5 minutes de démonstration en direct** + **Questions/Réponses**.

## 1. Structure du diaporama (12 diapositives)

1. **Titre & contexte** : Mobility Insights — Casablanca–Settat (`1960–2026`, `v1.2.0`, **8 pages / 4 catégories**, jeu de données brut immuable `6 724 × 48`, 18 sources référencées).
2. **Enjeux régionaux** : 1re région économique et démographique du Maroc (`7 688 967` hab. vérifiés au RGPH 2024 HCP, `31,3–32,3 %` du PIB national) et essor TCSP / rail / autoroutes.
3. **Transparence des données & provenance cellulaire en 9 catégories (`src/provenance.py`)** : `6,87 %` brut (`462` lignes dont `49` zéros pré-ouverture séparés, soit `6,14 %` directes actives) vs `93,13 %` non directes ; **18 cellules RGPH 2024** vérifiées à l'habitant près ; blocages externes documentés honnêtement dans `SOURCE_EVIDENCE_REGISTER.csv`.
4. **Couche dérivée réversible & reconstruction validée** : CSV brut strictement préservé (`SHA-256 LF 77b59f0d...`), `515` taux d'urbanisation recalculés sur lignes interpolées, **112 expériences empiriques** reproduites en dossier isolé (`Kalman RTS`, `Denton–Cholette`, `Chow–Lin`, `Linéaire`/`Log-linéaire` vs `PCHIP`), `20,49 %` d'intervalles calibrés et le reste marqué `non calibrable`.
5. **Architecture 8 pages & performance** : `app.py` (`st.navigation`, 4 catégories 100 % visibles), chargement paresseux Page `06` (**16 → 2 graphiques Plotly**, **−84 %** de calcul serveur initial), déploiement natif Streamlit Community Cloud (`constraints-py312.txt`).
6. **Pilotage stratégique strictement filtré (Page 01)** : suppression totale de tout repli hors filtres, comptage des réseaux réellement en service (`Busway + 2021 = 0`), saturation comparée sur fenêtre commune dynamique (`22` / `12` / `1` mois).
7. **Intelligence territoriale SIG (Page 02)** : 12 couches OSM, 9 provinces, `220` points/quais OSM, `1 858,9 km` en 2024 (`1 924,7 km` en 2026), UTM 29N, tampons euclidiens `400–800 m` et **mode vectoriel local 100 % hors ligne**.
8. **Analyse statistique ciblée (Page 06)** : 4 modules directs ; exemple clé `Immatriculations ↔ Accidents` sur les 3 années réellement communes (`2016, 2017, 2020` : brut `+0,868`, $\Delta_1$ `+0,356`, intra-territoire `+0,027`) et sensibilité Tramway honnêtement qualifiée *non concluante*.
9. **Prévisions chronologiques sans fuite (Page 07)** : 6 modèles MS / 5 YS exposés sur 7 séries cibles (sur 10 modèles / 13 séries du moteur), **qualification dynamique en 6 statuts** liée au modèle affiché et à l'horizon.
10. **Honnêteté prédictive multi-périodes** : contre-épreuve 4 fenêtres IPC Transport (`1,402`, `2,292`, `1,000`, `0,994` → ratio agrégé `1,252`, statut **Scénario exploratoire**), séries reconstruites en **Scénario rétrospectif conditionnel**, `0` série annuelle qualifiée.
11. **Qualité logicielle, CI & validation E2E** : **172 / 172 tests Pytest** verts (couverture combinée > **87 %**), **0 erreur `ruff check .`**, CI GitHub Actions Python 3.11 & 3.12 réparée, **8/8 pages** et **7/7 viewports** (`1920` à `360 px`) validés à `0 px` de débordement dans Chromium.
12. **Audit indépendant avant/après, limites scientifiques assumées & perspectives**.

## 2. Scénario de démonstration en direct (5 minutes)

1. **Page `01 — Synthèse & Recommandations`** (45 s) : présenter les 4 KPIs, filtrer sur `Busway` + `2021` pour démontrer `0 réseau en service` et `12 zéros pré-ouverture`, puis réinitialiser.
2. **Page `02 — Cartographie SIG`** (60 s) : naviguer sur la carte des infrastructures 2024, basculer sur **« Fond vectoriel local (hors ligne) »** pour illustrer la résilience sans réseau, puis ouvrir l'onglet *Analyse spatiale* (`UTM 29N`, tampons `400/500/800 m`).
3. **Page `06 — Analyse statistique`** (60 s) : montrer le verdict de sensibilité *Comparaison non concluante* sur Tramway (Module 1), puis passer au Module 3 *Corrélations* (`Immatriculations ↔ Accidents`, `2016, 2017 et 2020`, brut vs $\Delta_1$ vs intra-territoire).
4. **Page `07 — Prévisions & scénarios`** (75 s) : afficher `IPC Transport — Casablanca`, montrer le bandeau dynamique *Scénario exploratoire* et la contre-épreuve 4 fenêtres dans l'onglet *Benchmark & Backtesting*, puis changer le modèle affiché pour observer la mise à jour dynamique du statut.
5. **Page `08 — Données, qualité & sources`** (60 s) : comparer l'**Export brut (48 col.)** et l'**Export analytique (55 col. avec variations recalculées)**, puis montrer le registre des preuves documentaires (`SOURCE_EVIDENCE_REGISTER.csv`) dans l'onglet *Méthodologie & Sources*.
