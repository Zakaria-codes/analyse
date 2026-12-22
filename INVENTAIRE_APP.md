# INVENTAIRE COMPLET DE L'APPLICATION STREAMLIT — Mobility Insights Casablanca–Settat

> **Périmètre de l'audit** : inventaire exhaustif de **ce que l'utilisateur voit et utilise** dans l'application déployée (`app.py`, 14 pages dans `pages/`, navigation dans `ui/navigation.py`), réalisé **sans aucune modification du code ni des données CSV**.
>
> **Protocole d'observation réelle (reproductible)** :
> - Exécution dans un environnement virtuel **propre** installé exclusivement depuis `requirements.txt` (`streamlit 1.69.0`, `pandas 3.1.2`, `numpy 2.5.5`, `scipy 1.18.1`, `statsmodels 0.15.0`, `plotly 6.9.0`, `folium 0.20.0`, `streamlit-folium 0.28.1`, `geopandas 1.2.1` — **sans `scikit-learn`, sans `xgboost`, sans `prophet`**).
> - **Streamlit AppTest** exécuté sur les **14 pages** avec les filtres par défaut puis **4 combinaisons de filtres** (`2019–2026`, `Mode = Tramway de Casablanca seul`, `Exclure benchmarks nationaux = True`, `Fiabilité = Réelle officielle`), plus tests d'interactions locales (cases benchmarks P03/04/05 avec/sans contradiction sidebar, 5 pôles P08, audit catalogue & sensibilité P09, repères prédictifs P10, fenêtres `2021–2025` et `2024–2026` sur P06). **0 exception Python levée.**
> - **Banc empirique complet ML & Statistiques** : exécution des **13 séries** du catalogue prédictif × **10 modèles** (incluant Random Forest & GBDT/XGBoost NumPy) en fréquences `MS` (toutes observations et officiel seul) et `YS`, ainsi que des **11 paires préconfigurées** de corrélation, de l'ACP/clustering, des 4 régressions et des 12 couches SIG.
> - **Captures visuelles Playwright** en **Desktop 1440×900** (hauteur intégrale) et **Mobile 390×844** (hauteur intégrale) pour **chaque page et chaque onglet** (y compris les 10 modules de la page 08 et les 6 onglets de la page 09) + états filtrés (`inventaire_captures/`). Aucune page ni onglet n'est resté inaccessible.
> - **Fichiers livrés** : `INVENTAIRE_APP.md` (ce rapport), `INVENTAIRE_APP.csv` (264 éléments détaillés, 100 % synchronisés avec les comptages ci-dessous) et le dossier `inventaire_captures/`.

---

## 1. Résumé exécutif

### 1.1 Répartition des 264 éléments inventoriés (Catégorie × Décision)

| Catégorie | GARDER | CORRIGER | SIMPLIFIER | FUSIONNER | SUPPRIMER | DÉPLACER | RENOMMER | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Pages** | 0 | 2 | 3 | 9 | 0 | 0 | 0 | **14** |
| **Onglets & Sections** | 5 | 7 | 18 | 10 | 3 | 3 | 0 | **46** |
| **KPI / Métriques** | 10 | 10 | 8 | 1 | 14 | 0 | 0 | **43** |
| **Graphiques** | 5 | 13 | 9 | 4 | 6 | 0 | 0 | **37** |
| **Tableaux** | 6 | 7 | 11 | 1 | 2 | 3 | 0 | **30** |
| **Filtres** | 9 | 4 | 11 | 0 | 4 | 0 | 0 | **28** |
| **Exports** | 4 | 1 | 3 | 0 | 2 | 2 | 0 | **12** |
| **Textes** | 1 | 7 | 4 | 0 | 1 | 0 | 0 | **13** |
| **Modèles ML & Prévision** | 9 | 0 | 3 | 1 | 8 | 0 | 0 | **21** |
| **Analyses statistiques** | 0 | 2 | 3 | 1 | 1 | 0 | 0 | **7** |
| **Carte / SIG** | 3 | 1 | 1 | 0 | 0 | 0 | 0 | **5** |
| **Navigation & Design** | 0 | 7 | 0 | 0 | 0 | 0 | 1 | **8** |
| **TOTAL** | **52** (19,7 %) | **61** (23,1 %) | **74** (28,0 %) | **27** (10,2 %) | **41** (15,5 %) | **8** (3,0 %) | **1** (0,4 %) | **264** |

- **Répartition par priorité** : **P0 (Critique) = 51** · **P1 (Haute) = 90** · **P2 (Moyenne) = 98** · **P3 (Basse) = 25**.
- **Répartition par effort** : **S (rapide) = 223** (84,5 %) · **M (moyen) = 39** (14,8 %) · **L (structurant) = 2** (0,8 %).

### 1.2 Diagnostic synthétique & gain de lisibilité attendu

L'application dispose d'un **socle scientifique solide** (garde-fous anti-double comptage dans le registre, validation chronologique sans fuite, couches OSM vérifiées en UTM 29N, zéro crash sur les 14 pages). Mais à l'usage réel devant un décideur ou un jury, elle souffre de **quatre défauts majeurs** :

1. **Fragmentation excessive et menu tronqué** : **14 pages** déclenchent le repli natif de Streamlit à 10 pages, **cachant les 4 dernières pages (11 à 14)** derrière un bouton anglais `View 4 more` quasi invisible sur fond bleu marine (`p01_synthese.png`, `p11_provenance_et_methodes.png`), tandis que le titre `MOBILITY INSIGHTS` tombe au milieu de la barre latérale sous la page 10.
2. **Contradictions visibles d'une page à l'autre (voire sur la même page)** : la **Page 10** affirme en Recommandation #1 que la saturation maximale est le **Train TNR Casa–Settat (91,99 % sur fenêtre commune)**, puis affiche 15 lignes plus bas une carte d'insight annonçant **Busway de Casablanca (74,4 %)** — même chiffre biaisé repris en Pages 01 et 04 (`p10_recommandations.png`). De même, les cases locales « Inclure les benchmarks nationaux » (P03/04/05) contredisent silencieusement la case globale « Exclure les benchmarks nationaux » de la sidebar.
3. **Défauts visuels et erreurs d'interprétation concrets** : 7 bandeaux d'alerte empilés en Page 09 écrasant le graphique phare à ~70 px de hauteur (`p09_synthese_predictive.png`) ; 7/11 cartes `st.metric` tronquées sur écran 1440px en Page 08 (`p08_1_synthese_statistique.png`) ; **signe inversé** (`+4,21 M` affiché pour une chute de `-44 %`) sur le test avant/après en Page 08 (`p08_6_tests_dhypotheses.png`) ; graphique de fiabilité écrasé sur 60 px en Page 11 (`p11_provenance_et_methodes.png`) ; Fiche territoire sans CSS en Page 02 ; note `AUD-013` imprimée deux fois de suite en Page 07 (`p07_ipc_transport_carburants_et_indicateurs_.png`) ; 17 identifiants de tickets internes (`AUD-017`, `MI-023`, etc.) exposés au jury.
4. **Complexité ML/Statistique sans gain démontré** : en Page 09, **12 séries sur 13 sont non qualifiées**, **Random Forest** et **SARIMAX** ne sont retenus sur **0/13** séries en base complète, **GBDT/XGBoost** est une boucle CART NumPy de 45 arbres qui fait **2,76× pire que le Naïf** sur le Tramway, et le catalogue inclut une série arrêtée en **2013** (retard 12,7 ans) et la population **interpolée à 98,5 %** (sMAPE artificiel de `0,02 %`).

**Gains attendus après refonte (14 → 8 pages)** :

| Dimension | Avant (observé) | Après (cible) | Gain |
| --- | --- | --- | --- |
| Pages dans le menu latéral | 14 (4 cachées par `View 4 more`) | **8** (100 % visibles au-dessus du pli) | **−43 %** & 0 page cachée |
| Onglets internes (toutes pages) | 35 onglets + 18 expanders | **~20 onglets** (1 seul niveau, sans double radio/tabs) | **−43 %** de clics |
| Modèles prédictifs (P09) | 10 (dont RF/GBDT/SARIMAX sans gain) | **5 modèles statistiques éprouvés** | −50 % complexité, temps ÷ 3 |
| Séries prédictives au catalogue | 13 (dont 2013, 2022, 98,5 % interp.) | **6–7 séries actuelles et défendables** | 0 série indéfendable |
| Hauteur max d'une page (desktop) | 4 245 px (P11) / 4 012 px (P10) | **< 2 200 px** par vue | Lisibilité × 2 |
| Contradictions chiffres/filtres | 5 contradictions majeures prouvées | **0** (source unique de vérité) | Crédibilité jury maximale |

---

## 2. Plan de l'application « AVANT » vs Proposition « APRÈS »

### 2.1 Architecture actuelle « AVANT » (14 pages, 5 catégories)

```text
MOBILITY INSIGHTS — AVANT (14 pages ; Pages 11–14 masquées par « View 4 more »)
├── [1] PILOTAGE STRATÉGIQUE
│   ├── 01 — Tableau de bord (5 KPIs · 3 graphiques · 3 cartes insight · bandeau fiabilité · 2 expanders)
│   └── 02 — Cartographie SIG [ignore filtres globaux]
│       ├── Onglet 1 : Carte interactive & Territoires (5 métriques · Folium · 24 contrôles · Fiche territoire · 2 graphiques · 1 table · 1 expander)
│       ├── Onglet 2 : Analyse spatiale & Accessibilité (4 métriques · 2 tables UTM 29N)
│       └── Onglet 3 : Sources SIG, Validation & Couverture (2 tables 12×7 · 1 expander mapping 33×8)
├── [2] ANALYSE DES MOBILITÉS
│   ├── 03 — Dynamique temporelle (2 cases locales · 4 KPIs · 6 onglets : Flux, Voyageurs, Base 100, Temps, Saturation, Offre · export)
│   ├── 04 — Performance réseaux (1 case locale · 4 KPIs · 2 barres · 1 table 9×12 · export)
│   ├── 05 — Trajectoires historiques (1 case locale · 2 onglets : Fréq/Base 100, Temps/Sat · 1 expander 3 tables + 1 export)
│   ├── 06 — Parc, routes & sécurité (4 KPIs · 3 onglets : Parc/Immat/Taxis, Sécurité routière, Infrastructure classée)
│   └── 07 — Démographie & économie (4 KPIs · 2 onglets : Démographie RGPH, IPC Transport & Carburants)
├── [3] DATA SCIENCE & INTELLIGENCE PR... [LIBELLÉ TRONQUÉ]
│   ├── 08 — Analyse statistique [ignore filtres globaux · 8 filtres locaux · radio 5 pôles × 2 onglets = 10 modules]
│   │   ├── Pôle 1 Exploration : 1. Synthèse statistique | 2. Distributions & variabilité
│   │   ├── Pôle 2 Relations   : 3. Corrélations & dépendances | 8. Analyse multivariée (ACP & Clustering)
│   │   ├── Pôle 3 Temporelle  : 4. Séries temporelles | 5. Saisonnalité
│   │   ├── Pôle 4 Inférence   : 6. Tests d'hypothèses | 7. Régression & facteurs explicatifs
│   │   └── Pôle 5 Fiabilité   : 9. Fiabilité & incertitude | 10. Conclusions statistiques
│   └── 09 — Prévisions & ML [ignore filtres globaux · formulaire 5 contrôles · 13 séries · 10 modèles]
│       └── 6 onglets : Synthèse | Prévision interactive (+2030) | Comparaison modèles | Backtesting | Incertitude | Interprétation
├── [4] AIDE À LA DÉCISION
│   └── 10 — Synthèse & décisions (4 KPIs · reco table + opt-in prévision · expander fenêtre commune · 3 cartes constats · table variations · 8 cartes conclusions)
└── [5] DONNÉES & TRANSPARENCE [MASQUÉ PAR DÉFAUT DERRIÈRE « View 4 more »]
    ├── 11 — Fiabilité & qualité (Haut filtré : 4 KPIs, 1 graphe, 4 tables | Bas non filtré : 4 KPIs, 6 filtres, 3 onglets)
    ├── 12 — Explorateur & export (4 contrôles · 4 KPIs · 1 table 6724×10 · 2 exports principaux + 5 exports support)
    ├── 13 — Méthodologie & sources [ignore filtres globaux] (textes méthodo · 3 callouts · table SOURCE_REGISTER brute en anglais)
    └── 14 — À propos & groupe [ignore filtres globaux] (3 cartes promo · 1 expander liste fichiers dépôt · 1 expander upload éphémère)
```

### 2.2 Architecture proposée « APRÈS » (8 pages, 4 catégories — 100 % visible sans repli)

```text
MOBILITY INSIGHTS — APRÈS (8 pages ; logo en haut via st.logo ; 0 « View more » ; histoire fluide pour le jury)
├── [1] PILOTAGE & DÉCISION
│   ├── 01 — Synthèse & Recommandations  [FUSIONNE ex-01 + ex-10]
│   │   ├── 4 KPIs métier (Réseaux actifs, Tramway 2025, Saturation max fenêtre commune TNR 92,0 %, Fiabilité directe/bilans)
│   │   ├── 2 graphiques phares : Indice Base 100 (annuel) + Saturation comparée sur fenêtre commune (2024-03→2025-12)
│   │   ├── Recommandations prioritaires en cartes lisibles (avec export CSV) + 4–5 constats statistiques corrigés
│   │   └── Expander : 17 jalons d'infrastructure vérifiés
│   └── 02 — Cartographie territoriale (SIG)  [ex-02 simplifiée & réparée]
│       ├── Onglet 1 : Carte interactive OSM (4 modes, 2 fonds, année défaut 2024/2025, Fiche territoire CSS réparée, 1 expander couches)
│       └── Onglet 2 : Analyse spatiale & Accessibilité (densités clarifiées points OSM / voies + tampons 400/500/800 m)
├── [2] ANALYSE DES MOBILITÉS
│   ├── 03 — Réseaux de transport  [FUSIONNE ex-03 + ex-04 + ex-05]
│   │   ├── Sélecteur unique de granularité (Mensuel / Annuel) + 1 contrôle benchmarks unifié dans la sidebar (TCSP Combiné isolé)
│   │   ├── Onglet 1 : Fréquentation & Indice Base 100 (Voyageurs TC séparés du TMJA routier + Base 100)
│   │   ├── Onglet 2 : Saturation & Temps de parcours (Saturation + A3–A31 dynamique et durées fixes en repères)
│   │   ├── Onglet 3 : Comparatif multimodal (ex-P04 nettoyé sans 'None', avec saturation fenêtre commune + variations années pleines)
│   │   └── Onglet 4 : Offre, Flotte & Tarifs (ex-P03 Onglet 6)
│   ├── 04 — Motorisation, routes & sécurité  [ex-06 corrigée]
│   │   └── 3 onglets (Parc & Immatriculations 1965–2023 | Sécurité routière 2007–2020 | Routes classées 2017–2024) avec bandeau de couverture explicite & auto-bascule officiel
│   └── 05 — Contexte démographique & économique  [ex-07 corrigée]
│       └── 2 onglets (Démographie RGPH annotée 2014 | IPC Transport, Carburants & graphique annuel Chômage/PIB/Activité ; note unique)
├── [3] DATA SCIENCE & PRÉVISION
│   ├── 06 — Analyse statistique ciblée  [ex-08 simplifiée : 10 modules → 4 onglets directs, défaut Tramway_Casa]
│   │   ├── Onglet 1 : Profil & Distributions (KPIs non tronqués, Histogramme+KDE, Boxplot multi-modes, Sensibilité fiabilité + Bootstrap)
│   │   ├── Onglet 2 : Tendances, Ruptures & Saisonnalité (Série+MM+Ruptures, STL actif par défaut, Heatmap Année×Mois, Officiel vs Reconstruit ; ADF/ACF en expander)
│   │   ├── Onglet 3 : Corrélations (Brut vs Δ1) (paires valides uniquement, sans paires mécaniques par défaut, marges Plotly corrigées)
│   │   └── Onglet 4 : Tests & Régression exploratoire (signe P2−P1 corrigé, p-value iid grisée si invalide, OLS/Robuste propres)
│   └── 07 — Prévisions & scénarios  [ex-09 simplifiée : 10→5 modèles, 13→6–7 séries, 6→3 onglets, défaut IPC Transport]
│       ├── Onglet 1 : Prévision & Projection 2030 (1 seul bandeau statut, sélecteur modèle, graphique pleine hauteur, table future/2030 en expander)
│       ├── Onglet 2 : Benchmark & Backtesting (tableau 7 colonnes clés, graphe Ratio MAE vs Naïf, rolling-origin + résidus Test)
│       └── Onglet 3 : Fiabilité, Sensibilité & Limites (sensibilité 3 modes opt-in + synthèse interprétative claire)
└── [4] DONNÉES & MÉTHODOLOGIE
    └── 08 — Données, qualité & sources  [FUSIONNE ex-11 + ex-12 + ex-13 + ex-14]
        ├── Onglet 1 : Explorateur & Export CSV (ex-P12 trié du plus récent au plus ancien, 2 exports propres)
        ├── Onglet 2 : Qualité & Reconstruction (ex-P11 synchronisé avec la sidebar, barres lisibles, exports d'audit en expander)
        ├── Onglet 3 : Méthodologie & Sources (ex-P13 + registre unique 19 sources en français + validation SIG ex-P02 + registre 22 indicateurs ex-P08)
        └── Onglet 4 : À propos du projet (ex-P14 concis sans uploader factice ni chemins locaux morts)
```

---

## 3. Vérification factuelle des 10 hypothèses de redondances suspectes

| # | Hypothèse testée | Verdict | Preuves observées en exécution réelle |
| :---: | --- | :---: | --- |
| 1 | Indice Base 100 affiché 3 fois (P01, P03 Onglet 3, P05 Onglet 1) ? | **CONFIRMÉE (4 fois !)** | P01 (`GRA-01`) et P05 Onglet 1 gauche (`GRA-14`) tracent **exactement les mêmes 6 courbes annuelles** pixel pour pixel (`p01_synthese.png` vs `p05_frequentation_annuelle_et_base_100.png`). P03 Onglet 3 (`GRA-08`) trace la version mensuelle, et P08 Onglet 4 (`GRA-27`) recalcule un 4e Base 100 mono-série. |
| 2 | « Saturation maximale », « temps le plus court », « meilleur indice » répétés en P01, P04, P10 ? | **CONFIRMÉE + CONTRADICTION** | Mêmes valeurs exactes (`Busway 74,4 %`, `Busway 24,0 min`, `TNR 53,0 min`, `TNR 126,1 pts`) répétées sur **P01** (cartes insight), **P04** (cartes KPI) et **P10** (cartes constats). Pire : en **P10**, la carte `Busway 74,4 %` contredit directement la Recommandation #1 (`Train TNR 91,99 %` sur fenêtre commune) affichée 15 lignes au-dessus ! |
| 3 | P03, P04 et P05 se recoupent-elles ? Fusion possible ? | **CONFIRMÉE (fusion en 1 page)** | P03 (mensuel), P04 (moyennes) et P05 (annuel) exploitent les mêmes 9–11 segments `TRANSPORT_SEGMENTS`, portent la même case locale benchmarks contradictoire avec la sidebar, et répètent les mêmes 4 indicateurs (Volumes, Base 100, Temps — plat sur 3/4 modes —, Saturation). Une **unique page** « Réseaux de transport » (sélecteur Mensuel/Annuel + onglet Comparatif) remplace avantageusement les 3. |
| 4 | Part officielle / ancrage trop répété (P01, P10, P11 + bandeaux) ? | **CONFIRMÉE + CONFUSION** | Affiché en badge d'en-tête sur les **14 pages** (`Ancrage : 55.2 %`), en bandeau bas sur **8 pages** (`6.9 % / 48.4 % / 44.8 %`), en KPI sur P01 (`55.2 %`), P08 (`6.9 %` ET `28.6 %` sous le même titre !), P09 (`0.6 %` dans 2 onglets), P10 (`6.9 %`), P11 (4 KPIs). Le chiffre `55.2 %` en en-tête de P08/P09 contredit visuellement les alertes `93,1 % reconstruites` juste en dessous. |
| 5 | P10 recalcule-t-elle des prévisions « repères » et variations déjà en P05/P09 ? | **CONFIRMÉE** | P10 inclut une case opt-in (`AUD-053`) relançant le pipeline de P09 sur 2 séries fixes hors filtres globaux (IPC Transport & Tramway), un tableau de variations 1re/dernière année (avec `+552,1 %` biaisé sur Tramway car 2012 n'a qu'1 mois) et les **8 mêmes conclusions automatisées** que P08 Onglet 10. |
| 6 | P06 : 3 sujets distincts et onglets très vides selon la période ? | **CONFIRMÉE** | Sur le preset sidebar `Focus quinquennal (2021–2025)` (`filtre_2021_2025_p06_securite.png`), l'onglet **Sécurité routière est 100 % vide** (couverture 2007–2020), Taxis disparaît (2003–2014) et le graphique provincial Routes est vide (2020 seul). Sur `2024–2026`, 2 onglets sur 3 sont vides. En `Réelle officielle`, **0 graphique** ne s'affiche sur les 3 onglets ! |
| 7 | P07 : KPI « Part du PIB régional » et unité cohérents ? | **NUANCÉE (corrigé mais mal présenté)** | L'unité affichée est **cohérente** (`32.0 % PIB national`, moyenne dédupliquée sur 6 années 2017–2024 : 31,3 % à 32,3 %). En revanche, la carte expose le nom technique erroné `Col. PIB_Regional_MDH (unité % non MDH)` et `AUD-013`, et la note `AUD-013` est **dupliquée deux fois de suite** sous les graphiques IPC (`p07_ipc_transport_carburants_et_indicateurs_.png`). |
| 8 | P09 : combien des 10 modèles ont une vraie valeur ajoutée vs Naïf / Naïf saisonnier ? | **CONFIRMÉE (seuls 4–5 utiles)** | Sur 13 séries MS : **Random Forest = sélectionné 0/13** (2,01× pire que Naïf sur Tramway) ; **SARIMAX = 0/13** (inéligible sur 6/13, 1,52× pire que Naïf en officiel) ; **GBDT/XGBoost** = code NumPy maison (2,76× pire que Naïf sur Tramway, 1,000 sur IPC Carburants). Les 5 modèles utiles sont **Naïf, Naïf saisonnier, Moyenne mobile / SES, Holt-Winters, SARIMA/ARIMA**. |
| 9 | P12 (Explorateur) et P11 (Qualité) : exports ou tableaux en double ? | **CONFIRMÉE (dissociation + doublon)** | P11 visualise `reconstruction_metadata`, `validation_results` et `change_log` **sans bouton d'export**, tandis que P12 propose **5 boutons d'export** pour ces mêmes fichiers (non filtrés) **sans aperçu**. Fusionner P11+P12 résout cette séparation contre-intuitive. |
| 10 | P13 (Méthodologie) et P14 (À propos) : doivent-elles rester deux pages ? | **INFIRMÉE → FUSIONNER** | P13 répète le registre `SOURCE_REGISTER.csv` (en anglais brut) déjà présent en français en P11, et P14 ne contient aucune donnée (3 cartes statiques + liste non cliquable de fichiers repo + uploader éphémère). Les intégrer comme onglets 3 et 4 d'une unique page **Données & Méthodologie** est bien plus propre. |

---

## 4. Inventaire détaillé par catégorie

> Les identifiants `PAG-xx`, `ONG-xx`, `KPI-xx`, `GRA-xx`, `TAB-xx`, `FLT-xx`, `EXP-xx`, `TXT-xx`, `MLM-xx`, `STA-xx`, `SIG-xx`, `NAV-xx` renvoient ligne par ligne à [INVENTAIRE_APP.csv](file:///c:/Users/PREDATOR/Desktop/analyse%20projet/INVENTAIRE_APP.csv).

### 4.1 Pages (14)

| ID | Page actuelle | Public réel | Filtres globaux | Chevauchement majeur | Décision | Justification observée |
| --- | --- | --- | :---: | --- | :---: | --- |
| `PAG-01` | 01 — Tableau de bord stratégique | Décideur / Jury | Oui | P10 (constats), P05 (Base 100), P04 (saturation) | **FUSIONNER** | Bonne page d'accueil ; absorbe le cœur décisionnel de P10 en corrigeant la saturation sur fenêtre commune. |
| `PAG-02` | 02 — Cartographie territoriale | Décideur / Urbaniste / Jury | Non (locaux) | P06/07 (stats prov.), P13 (sources SIG) | **SIMPLIFIER** | Atout visuel majeur (`p02_carte_interactive_et_territoires.png`) ; réparer Fiche territoire CSS, clarifier km/points OSM, défaut 2024/2025, déplacer Onglet 3. |
| `PAG-03` | 03 — Dynamique temporelle | Analyste mobilité | Oui + 2 locaux | P04, P05 | **FUSIONNER** | Fusionne avec P04 + P05 en une page « Réseaux de transport » (bascule Mensuel/Annuel), corrige mélange unités Flux et exclut TCSP Combiné. |
| `PAG-04` | 04 — Performance réseaux | Décideur / Analyste | Oui + 1 local | P01, P03, P05, P10 | **FUSIONNER** | Trop mince seule (2 barres + 1 table pleine de `None`) ; devient l'onglet « Comparatif multimodal » de la page Réseaux. |
| `PAG-05` | 05 — Trajectoires historiques | Décideur / Analyste | Oui + 1 local | P01 (Base 100 identique), P03 | **FUSIONNER** | Simple vue annuelle de P03 (et Base 100 identique à P01) ; absorbée par le sélecteur Mensuel/Annuel de la page Réseaux. |
| `PAG-06` | 06 — Parc, routes & sécurité | Analyste routier | Oui + 3 locaux | P02 (choroplèthes) | **CORRIGER** | Conserver mais afficher la couverture temporelle de chaque onglet (vide sur 2021–2025 pour Sécurité et 0 graphe en officiel). |
| `PAG-07` | 07 — Démographie & économie | Décideur / Économiste | Oui + 1 local | P02 (Pop 2024) | **CORRIGER** | Séries IPC 100 % officielles précieuses ; supprimer la note `AUD-013` en double et ajouter un graphe macro annuel. |
| `PAG-08` | 08 — Analyse statistique | Data Scientist / Jury tech | Non (8 locaux) | P10 (Tab 10 identique), P11 (audit/statuts) | **SIMPLIFIER** | Trop lourde (10 modules / 5 pôles), 7/11 métriques tronquées, signe inversé en tests, collisions Plotly, ACP fragile n=7. Réduire à 4 onglets propres. |
| `PAG-09` | 09 — Prévisions & ML | Data Scientist / Décideur | Non (form.) | P10 (repères) | **SIMPLIFIER** | 7 alertes écrasant le graphe à 70 px, 12/13 séries exploratoires, RF/GBDT/SARIMAX sans gain. Réduire à 5 modèles, 6–7 séries, 3 onglets. |
| `PAG-10` | 10 — Synthèse & décisions | Décideur / Jury | Oui (sauf SIG/ML) | P01, P04, P08 Tab 10, P09 | **FUSIONNER** | 4 012 px, recommandations coupées en table, auto-contradiction Busway vs TNR, 8 insights déjà en P08. Fusionner le cœur utile dans P01. |
| `PAG-11` | 11 — Fiabilité & qualité | Auditeur / Jury | Mixte (Haut oui / Bas non !) | P12 (exports), P13 (sources) | **FUSIONNER** | 4 245 px (record), cachée par `View 4 more`, incohérence filtres haut/bas, graphe bas cassé. Devient l'onglet Qualité de la page Données. |
| `PAG-12` | 12 — Explorateur & export | Analyste / Auditeur | Oui + 4 locaux | P11 (support) | **FUSIONNER** | Première vue sur 1960 pleine de `None`, cachée par `View 4 more`. Devient l'onglet 1 de la page Données & Méthodologie. |
| `PAG-13` | 13 — Méthodologie & sources | Jury / Auditeur | Non | P11 (`SOURCE_REGISTER`) | **FUSIONNER** | Répète le registre sources (en anglais) et contient un bug de virgule (`canoniques corridors`). Devient l'onglet 3 de la page Données. |
| `PAG-14` | 14 — À propos & groupe | Jury | Non | P13 | **FUSIONNER** | Aucune donnée, uploader éphémère inutile, chemins repo morts. Devient un court onglet 4 « À propos » de la page Données. |

### 4.2 Onglets et sections / expanders (46 entrées inventoriées)

| Groupe / Page | Onglets & Expanders observés | Décision dominante | Problème / constat clé observé |
| --- | --- | :---: | --- |
| **P01** (`ONG-01..02`) | Expander 17 jalons (`GARDER`) · Expander Précautions (`SIMPLIFIER`) | GARDER / SIMPLIFIER | Précautions affirme que TCSP Combiné est exclu alors que P03/04/05 l'affichent encore. |
| **P02** (`ONG-03..08`) | Tab 1 Carte (`GARDER`) · Expander Couches (`SIMPLIFIER`) · Expander Corridors (`GARDER`) · Tab 2 Spatial (`CORRIGER`) · Tab 3 Sources SIG (`DÉPLACER`) · Expander Mapping (`DÉPLACER`) | GARDER / DÉPLACER | Tab 3 + Mapping sont de la gouvernance technique (à déplacer en P08 Données). Tab 2 surestime linéaires OSM (~2×). |
| **P03** (`ONG-09..14`) | Tab 1 Flux (`CORRIGER`) · Tab 2 Voyageurs (`FUSIONNER`) · Tab 3 Base 100 (`FUSIONNER`) · Tab 4 Temps (`FUSIONNER`) · Tab 5 Saturation (`FUSIONNER`) · Tab 6 Offre (`GARDER`) | FUSIONNER / CORRIGER | Tab 1 mélange voyageurs/j et véhicules/j ; Tab 4 dédié à 3 lignes plates ; Tab 5 vide en officiel. |
| **P05** (`ONG-15..17`) | Tab 1 Fréq/Base 100 (`FUSIONNER`) · Tab 2 Temps/Sat (`FUSIONNER`) · Expander Tables (`SIMPLIFIER`) | FUSIONNER | Absorbés par le sélecteur Mensuel/Annuel de la page Réseaux ; seul 1/3 tableau annuel a un export CSV. |
| **P06** (`ONG-18..20`) | Tab 1 Parc/Immat/Taxis (`SIMPLIFIER`) · Tab 2 Sécurité (`CORRIGER`) · Tab 3 Routes (`SIMPLIFIER`) | CORRIGER / SIMPLIFIER | Tab 2 vide sur `2021–2025` et en `Réelle officielle` (car défaut Provinces au lieu de Grand Casa). Tab 3 provincial vide hors 2020. |
| **P07** (`ONG-21..22`) | Tab 1 Démographie RGPH (`SIMPLIFIER`) · Tab 2 IPC & Macro (`CORRIGER`) | CORRIGER / SIMPLIFIER | Note `AUD-013` dupliquée 2× dans Tab 2 ; aucun graphique Chômage/PIB/Activité. |
| **P08** (`ONG-23..33`) | 10 tabs (5 pôles) + 4 expanders : Tab 8 ACP/Clustering (`SUPPRIMER`), Tab 10 Conclusions (`SUPPRIMER`), Tabs 1/2/4/5/7/9 (`SIMPLIFIER`), Tabs 3 & 6 (`CORRIGER`), Expanders Registre/Audit (`DÉPLACER`) | SIMPLIFIER / CORRIGER | Double navigation Radio→Tabs lourde ; Tab 8 fragile (n=7) ; Tab 10 = doublon intégral P10 ; Tab 4 bloque STL sur défaut Bus_Casa ; Tab 6 signe inversé. |
| **P09** (`ONG-34..39`) | 6 tabs : Tab 1 Synthèse (`SIMPLIFIER`), Tab 2 Interactive (`FUSIONNER`), Tab 3 Comparaison (`SIMPLIFIER`), Tab 4 Backtesting (`FUSIONNER`), Tab 5 Incertitude (`FUSIONNER`), Tab 6 Interprétation (`FUSIONNER`) | FUSIONNER (6 → 3) | Tab 1 et Tab 2 affichent le même graphique ; Tab 5 répète 3 KPIs de Tab 1 ; 7 bandeaux empilés en Tab 1. |
| **P10** (`ONG-40`) | Expander Fenêtre commune saturation 22 mois (`GARDER` — à promouvoir !) | GARDER | Seul calcul rigoureux de saturation (TNR 91,99 %) caché dans un expander replié pendant que le classement biaisé s'affiche partout ! |
| **P11** (`ONG-41..44`) | Expander Référentiel (`SIMPLIFIER`) · Tab 1 Provenance (`CORRIGER`) · Tab 2 Validation 112 tests (`SIMPLIFIER`) · Tab 3 Consolidation v1.0→v1.1 (`SIMPLIFIER`) | CORRIGER / SIMPLIFIER | Les 3 tabs bas ignorent la sidebar ; 5/6 filtres locaux n'agissent pas sur Tab 2 ; 0 filtre n'agit sur Tab 3. |
| **P14** (`ONG-45..46`) | Expander Livrables (`SIMPLIFIER`) · Expander Dépôt temporaire (`SUPPRIMER`) | SUPPRIMER / SIMPLIFIER | L'uploader éphémère n'a aucune utilité réelle et ne conserve rien. |

### 4.3 KPI / Cartes de métriques (43 entrées — synthèse des décisions clés)

| ID | Page | Libellé & valeur observée (défaut) | Doublon / anomalie observée | Décision |
| --- | --- | --- | --- | :---: |
| `KPI-01`, `KPI-03`, `KPI-18`, `KPI-23` | P01, P06, P08 | `Observations actives (6 724)`, `33 libellés`, `Obs. Parc (2 172) / Routes (240)`, Audit global P08 | Compteurs techniques de lignes CSV déjà dans l'en-tête/sidebar ; aucun sens métier. | **SUPPRIMER** |
| `KPI-02`, `KPI-10`, `KPI-14`, `KPI-37` | P01, P03, P04, P10 | `8 réseaux` (P01/P10) vs **`9 réseaux`** (P03/P04) | Contradiction directe : P03/P04 comptent `TCSP_Casa_Combine` en double ! | **CORRIGER** (unifier à 8) / **SUPPRIMER** doublon P10 |
| `KPI-04`, `KPI-39`, `KPI-41` | P01, P10, P11 | `Ancrage bilans & réel : 55.2 %` (P01) vs `Part officielle & calculée : 6.9 %` (P10) vs `6.25 % + 0.62 % + 48.4 %` (P11) | Apparente contradiction entre 55,2 % et 6,9 % ; répété dans l'en-tête et le bandeau bas. | **SIMPLIFIER / FUSIONNER** (garder la précision P11) |
| `KPI-05` | P01 | `Tramway Casablanca : 85.8 M voy./an (+44.1 % vs 2024)` | Meilleur KPI exécutif de la page d'accueil (période 12 mois contrôlée). | **GARDER** |
| `KPI-07`, `KPI-08`, `KPI-09`, `KPI-38` | P02, P10 | `Stations cartographiées = 220` (P02 & P10) · `Linéaire OSM = 1924.7 km` | Compte 78 quais OSM Busway pour 42 stations et ~2× km double voie ; **figé à 220 sur P10 même filtré !** | **CORRIGER** (P02) / **SUPPRIMER** (P10) |
| `KPI-11`, `KPI-12`, `KPI-13` | P03 | `Indice Base 100 moyen = 104.0`, `Temps moyen = 38.8 min`, `Saturation moyenne = 59.4 %` | **TROMPEURS** : moyennes non pondérées d'indices de bases différentes et mélange urbain (24 min) + corridor 67 km (53 min) ! | **SUPPRIMER** |
| `KPI-15`, `KPI-16`, `KPI-17` | P04 | `Saturation max 74.4 % (Busway)`, `Temps min 24.0 min (Busway)`, `Meilleur indice 126.1 (TNR)` | Triples doublons (P01/P04/P10) + **classement saturation inversé** (TNR 92,0 % sur fenêtre commune) + comparaison urbain vs interurbain. | **CORRIGER** (`KPI-15`) / **SUPPRIMER** (`KPI-16`) |
| `KPI-19`, `KPI-20` | P06 | `Immatriculations 6 182 véh./mois` · `Accidents 2 254.5 /mois` | Accidents chute à `117.8` en officiel (Grand Casa) alors que l'onglet est vide ; `—` sur 2021–2025. | **GARDER** / **CORRIGER** |
| `KPI-21`, `KPI-22` | P07 | `IPC Transport 114.5`, `IPC Carburants 117.1`, `Chômage 11.6 %`, `Part PIB 32.0 % PIB national` | Unité PIB cohérente (`%`) mais jargon interne `AUD-013` et `Col. PIB_Regional_MDH` exposés dans les cartes. | **CORRIGER / SIMPLIFIER** |
| `KPI-25`, `KPI-28`, `KPI-29` | P08 | Moyenne `7 537 732....`, Médiane `8 185 350....`, `MANN WHIT...`, **`Écart +4,214,665.5...`** | **7/11 métriques tronquées en 1440px** + **SIGN BUG** (`+4,21 M` affiché pour une baisse de 9,54 M à 5,33 M !). | **CORRIGER (P0)** |
| `KPI-31..36` | P09 | Modèle retenu, Ratio vs Naïf `1.000`, sMAPE `12.8 %`, IC 95 % `100 %`, Fin horizon `7 641 130.0` + doublons Onglet 5 & `σ₁` | Onglet 5 répète 3 KPIs d'Onglet 1 et expose `Échelle σ₁ (pré-test / prod.) = 897 110.5 / 897 110.5`. | **GARDER** (Onglet 1) / **SUPPRIMER** (Onglet 5) |
| `KPI-42` | P11 | `15 929 cellules`, `7 870 modifiées`, `20.5 % incertitude`, `0 / 0 contrôle direct` | Utile pour l'audit mais **ignore totalement les filtres globaux et locaux** de la page 11. | **SIMPLIFIER** |

### 4.4 Graphiques (37 entrées — anomalies visuelles et doublons majeurs)

| Problème / doublon observé | Graphiques concernés | Preuve visuelle / chiffrée | Décision |
| --- | --- | --- | :---: |
| **Zone de tracé écrasée (~70 px) + collision `Date`/légende** | `GRA-31` (P09), `GRA-01` (P01 mobile), `GRA-24` & `GRA-27` (P08) | `p09_synthese_predictive.png`, `p01_synthese_mobile.png`, `p08_3_correlations_et_dependances.png`, `p08_4_series_temporelles.png` — causé par `textwrap.wrap(..., width=32)` forcé en desktop 1440px. | **CORRIGER (P0)** |
| **Graphique barres horizontales illisible (barres sur ~60 px)** | `GRA-37` (P11 Onglet 1) | `p11_provenance_et_methodes.png` : libellés Y trop longs occupant 85 % de la largeur + ticks `0 2000 4000 6000` superposés. | **CORRIGER (P0)** |
| **Collision de titres entre sous-graphiques** | `GRA-29` (P08 Régression), `GRA-26` (P08 Biplot ACP) | `p08_7_regression_et_facteurs_explicatifs.png` (`Résidus vs Valeurs préditeQ-Q Plot...`) ; `p08_8_analyse_multivariee_acp_et_clustering.png` (5 flèches en tas). | **CORRIGER** (`GRA-29`) / **SUPPRIMER** (`GRA-26`) |
| **Mélange d'unités physiques (voyageurs/j vs véhicules/j) + TCSP Combiné en double comptage** | `GRA-06` (P03 Onglet 1), `GRA-07` (P03 Onglet 2), `GRA-15` (P05 Onglet 1) | `p03_dynamique.png` (10 courbes mêlant TMJA routier et voyageurs TC) ; `p05_frequentation_annuelle_et_base_100.png` (point isolé TCSP Combiné à 110 M). | **CORRIGER (P0)** |
| **Doublons purs entre pages** | `GRA-13` (P04 = `GRA-02` P01), `GRA-14` (P05 = `GRA-01` P01), `GRA-32` (P09 Tab 2 = `GRA-31` Tab 1), `GRA-30` (P08 = `GRA-36` P11) | Exactes mêmes séries/barres affichées 2 à 3 fois. | **SUPPRIMER / FUSIONNER** |
| **3 courbes horizontales constantes présentées en évolution mensuelle & annuelle** | `GRA-09` (P03), `GRA-16` (P05) | Vérification CSV : `Tramway = 26.67` (1 valeur, n=157), `Busway = 24.0` (1 valeur, n=22), `TNR = 53.0` (1 valeur, n=84). Seule `A3–A31` varie (35 valeurs). | **SIMPLIFIER** (`GRA-09`) / **SUPPRIMER** (`GRA-16`) |
| **Défaut de contraste WCAG AA & texte vertical** | `GRA-12` & `GRA-13` (P04), `GRA-19` (P06), `GRA-36` (P11) | Blanc sur ocre `#C97A1D` (3,34:1) oublié en P04 (`p04_performance.png`) ; `1371.1` (P06) et `6.2 %` (P11) pivotés verticalement à 90°. | **CORRIGER** |
| **Histogramme technique de lignes CSV en page d'accueil** | `GRA-03` (P01) | `Couverture de la base par grand domaine` (2 800 Démo vs 996 Mobilité) sans valeur décideur. | **SUPPRIMER** |

### 4.5 Tableaux (30 entrées — synthèse des problèmes observés)

- **Illisibilité majeure (P0)** : `TAB-22` (P10 **Recommandations prioritaires**, 7 colonnes de longues phrases coupées après 6 mots dans `st.dataframe` — à transformer en cartes structurées en Page 01) ; `TAB-23` (P10 **Variations**, affiche `+552,10 %` artificiel sur Tramway en comparant 1 mois de 2012 à 12 mois de 2025 + `0,00` sur temps constants + `None`).
- **Affichage littéral de `None` (P0/P1)** : `TAB-08` (P04 Comparatif : Taxis a 7/8 colonnes `None`, 12 colonnes débordantes), `TAB-13` (P08 Corrélations : `key_x`/`key_y` techniques + colonne `None`), `TAB-29` (P12 Explorateur : ouvre sur 1960 où les 3 colonnes transport par défaut sont 100 % `None` !).
- **Colonnes clés hors écran ou en anglais brut (P1)** : `TAB-19` (P09 Benchmark 18 colonnes masquant `Ratio MAE vs Naïf (Test)` et `Couv. IC 95 %`), `TAB-30` (P13 `SOURCE_REGISTER.csv` en anglais = doublon de `TAB-26` en français en P11, lequel gaspille aussi une colonne quasi dupliquée), `TAB-28` (P11 Validation 112×19 en anglais).
- **Tableaux de grande valeur à conserver** : `TAB-01` (17 jalons vérifiés), `TAB-05` (tampons 400/500/800 m), `TAB-17` (sensibilité 3 modes P08), `TAB-20` (4 folds backtesting P09), `TAB-25` (couverture 12 indicateurs P11), `TAB-08` (P04 une fois nettoyé et enrichi fenêtre commune).

### 4.6 Filtres globaux et locaux (28 entrées) & Matrice de comportement

#### Comportement observé sous les 5 scénarios de filtres (AppTest + Playwright)

| Page | Défaut (6 724 obs.) | Récent `2019–2026` (2 548) | Mono-mode `Tramway` (168) | `Exclure national` (6 304) | `Réelle officielle` (420) |
| --- | --- | --- | --- | --- | --- |
| **01 Tableau de bord** | 3 graphes, Tram 85,8 M | Réagit (7 réseaux, 67,1 % anc.) | Réagit (1 réseau, 85,7 %) | Réagit (8/9 total, 52,4 %) | Réagit (`0.72 M voy. 1 mois` !) |
| **02 Cartographie SIG** | 2 graphes, 7 tables (déf. **2026**) | **IGNORE** la sidebar | **IGNORE** la sidebar | **IGNORE** la sidebar | **IGNORE** la sidebar |
| **03 Dynamique temp.** | 6 graphes, 9 réseaux | Réagit (8 réseaux) | Réagit (1 réseau) | **AUCUN EFFET** (déjà exclu localement !) | Tab Saturation vide (`— %`) |
| **04 Performance** | 2 graphes, 9×12 table | Réagit (8 modes) | Réagit (1 mode) | **AUCUN EFFET** (contradiction case locale !) | 3 modes, saturation absente |
| **05 Trajectoires** | 4 graphes, 3 tables | Réagit | Réagit | **AUCUN EFFET** (contradiction case locale !) | Saturation annuelle vide |
| **06 Parc/Routes/Sécu** | 7 graphes (3 tabs) | 6 graphes (Taxis disparaît) · **`2021–2025` : Tab Sécu VIDE !** | **Page entière VIDE** (`empty_state`) | Réagit (retire national) | **0 GRAPHIQUE** sur les 3 tabs (KPI Acc. = 117,8 !) |
| **07 Démo & Éco** | 3 graphes, 4 KPIs | Réagit (IPC 118,0 / 120,9) | **Page entière VIDE** (`empty_state`) | Réagit (sans changement) | 3 graphes (RGPH limité aux recensements) |
| **08 Analyse stat.** | 10 modules (déf. **Bus_Casa**) | **IGNORE** la sidebar | **IGNORE** la sidebar | **IGNORE** la sidebar | **IGNORE** la sidebar |
| **09 Prévisions & ML** | 6 tabs (déf. Tramway) | **IGNORE** la sidebar | **IGNORE** la sidebar | **IGNORE** la sidebar | **IGNORE** la sidebar (local officiel : **9/13 séries échouent**) |
| **10 Synthèse & déci.** | 3 tables, 11 cartes | Réagit (**sauf SIG = 220 fixe**) | Réagit (**SIG = 220 fixe**) | Réagit (**SIG = 220 fixe**) | 2 tables (**SIG = 220 fixe**) |
| **11 Fiabilité/Qualité** | Haut filtré / **Bas non filtré** | Haut réagit / **Bas figé 15 929** | Haut réagit / **Bas figé 15 929** | Haut réagit / **Bas figé 15 929** | Haut 100 % / **Bas figé 15 929** |
| **12 Explorateur** | 6 724×10 (1960 `None`) | Réagit (2 548) | Réagit (168) | Réagit (6 304) | Réagit (420) |
| **13 & 14 Méthodo/À prop.** | Statiques | **IGNORE** la sidebar | **IGNORE** la sidebar | **IGNORE** la sidebar | **IGNORE** la sidebar |

**Contradictions de filtres prouvées** :
1. **Sidebar `Exclure benchmarks nationaux` (`FLT-08`) vs Cases locales `Inclure benchmarks` (`FLT-15/18/19`)** : lorsque l'utilisateur coche la case sidebar puis coche la case locale sur P03, P04 ou P05, **rien ne s'ajoute** (P04 reste à 9 modes au lieu de 11 ; P05 reste à 49 lignes au lieu de 54) sans aucun avertissement.
2. **Page 11 bi-céphale (`FLT-27`)** : la sidebar filtre le haut de la page mais les 6 filtres locaux du bas l'ignorent totalement — et 5 de ces 6 filtres n'agissent pas sur l'onglet 2, ni aucun sur l'onglet 3.
3. **Page 08 (`FLT-22`)** : le panneau supérieur affiche `Segment = Bus_Casa` pendant que l'onglet 7 Régression utilise son propre sélecteur `Segment Y = Tramway_Casa`, imprimant les deux contradictoirement dans la même légende (`p08_7_regression_et_facteurs_explicatifs.png`).
4. **Sidebar `Territoire / Zone` (`FLT-05`)** : liste 33 libellés bruts dont `Maroc (National)` ET `Morocco (National)` et 4 variantes de Casablanca.

### 4.7 Boutons d'export (28 boutons regroupés en 12 entrées `EXP-01..12`)

- **À conserver** : exports métier agrégés (`EXP-01` séries temporelles, `EXP-02` comparatif réseaux, `EXP-08` recommandations, `EXP-09` couverture/référentiel, `EXP-10` table brute/aperçu après correction de la virgule manquante `'analytique dérivé  CSV'`).
- **À supprimer** : `EXP-06` (`conclusions_statistiques_mobilite.csv` en P08 = doublon exact d'`EXP-08` en P10) et `EXP-12` (upload/re-download éphémère en P14).
- **À déplacer/regrouper** : `EXP-11` (les 5 gros boutons verts de fichiers support en P12, non filtrés, à réunir avec leur aperçu dans un expander d'audit en onglet Qualité).

### 4.8 Textes, notes, bandeaux et alertes (`TXT-01..13`)

- **17 identifiants internes d'audit à purger de l'interface (`TXT-05`)** : `AUD-002`, `AUD-009`, `AUD-013`, `AUD-014`, `AUD-017`, `AUD-023`, `AUD-028`, `AUD-030`, `AUD-031`, `AUD-038`, `AUD-040`, `AUD-043`, `AUD-052`, `AUD-053`, `AUD-063`, `AUD-064`, `MI-008`, `MI-023`, `MI-065` (et références `v1.0 → v1.1` / `v1.2.0` sur les pages grand public).
- **Chiffres codés en dur dans les textes qui deviennent faux sous filtres (`TXT-04`, `TXT-11`)** :
  - P10 L221 : `(6 724 obs.)` figé même si la sélection compte 168 lignes.
  - P09 L122 : `93,1 %` figé en haut de page même quand l'utilisateur sélectionne `IPC Transport (100 % Officiel)`.
  - P08 L37 : `93,13 %` figé + chemin local `reports/STATISTICAL_SENSITIVITY_ANALYSIS.md`.
  - P11 L240 : `462 lignes (6,87 %)` figé même si P11 est filtrée.
  - P02 L753 : `78 points OSM Busway ... contre 42 stations` figé même si l'année choisie est `< 2024` (avant ouverture Busway !).
  - Footer (14 pages) : `16 segments · 48 variables · 18 sources officielles` codé en dur (et qualifie SRC-12 estimé de « source officielle »).
  - P14 : `1960–2026`, `12 couches`, `5 pôles (10 modules)`, `10 modèles` codés en dur.
- **Bugs textuels ponctuels** : note `AUD-013` dupliquée 2× sur P07 (`TXT-07`) ; virgule supprimée dans P13 (`canoniques corridors`, `TXT-12`) ; 7 alertes empilées en P09 (`TXT-08`).

### 4.9 Modèles ML / Prévision & 13 séries du catalogue — Page 09 (`MLM-01..21`)

#### A. Bilan empirique des 10 modèles sur les 13 séries mensuelles (`MS`, toutes obs., venv `requirements.txt`)

| Modèle (`model_key`) | Moteur réel (`requirements.txt`) | Éligible | Sélectionné (MS / YS / Off.) | Bat Naïf (Test) | Bat Naïf Sais. (Test) | Bat LES DEUX | Tramway (défaut) Test sMAPE / Ratio vs Naïf | Décision |
| --- | --- | :---: | :---: | :---: | :---: | :---: | --- | :---: |
| **Naïf (persistance)** | NumPy exact | 13/13 | 1 / 3 / 0 | — | 7/13 | — | 12,81 % · `1,000` (sélectionné) | **GARDER** |
| **Naïf saisonnier** | NumPy exact | 12/13 | 1 / 0 / 1 | 5/13 | — | — | 36,73 % · `2,512` | **GARDER** |
| **Moyenne mobile** | NumPy exact | 13/13 | 3 / 4 / 1 | 6/13 | 9/13 | 4/13 | 16,13 % · `1,238` | **GARDER** |
| **Lissage exp. (SES)** | SciPy bounded | 13/13 | **4** / 3 / 0 | 5/13 | 7/13 | 1/13 | 13,59 % · `1,057` | **GARDER** |
| **Holt-Winters amorti** | SciPy L-BFGS-B | 12/13 | 1 / 2 / 0 | 6/13 | 7/13 | 3/13 | 17,24 % · `1,307` | **GARDER** |
| **ARIMA (CSS)** | SciPy L-BFGS-B | 12/13 | 1 / 0 / 0 | 9/13 | 6/13 | 5/13 | 10,68 % · `0,841` | **FUSIONNER** (avec SARIMA) |
| **SARIMA (CSS)** | SciPy L-BFGS-B | 12/13 | 0 / 0 / 0 | **10/13** | 7/13 | **6/13** | **7,89 % · `0,624`** (meilleur Test !) | **GARDER** |
| **Ridge exogène + AR(1)** (`sarimax`) | NumPy linalg | **7/13** | **0 / 0 / 1** | 2/7 | 3/7 | 2/7 | *Exclu (pas d'exogène 2012)* · En off. IPC : `1,518` | **SUPPRIMER** |
| **Random Forest** | CART NumPy maison (35 arbres) | 12/13 | **0 / 0 / 0** | 5/12 | 6/12 | **1/12** | **27,81 % · `2,013`** (2× pire !) | **SUPPRIMER** |
| **GBDT L2** (`xgboost`) | CART NumPy maison (45 arbres) | 12/13 | 2 / 0 / 1 | 5/12 | 4/12 | **1/12** | **40,24 % · `2,758`** (2,8× pire !) | **SUPPRIMER** |

#### B. Bilan empirique des 13 séries du catalogue prédictif (`MS`, toutes observations)

| Série cible (`id`) | Période continue (n) | Retard vs 2026-08 | Off. (%) | Modèle retenu | Test sMAPE | Ratio vs Naïf / vs Sais. | Statut qualification | Proj. 2030 | Décision |
| --- | --- | :---: | :---: | --- | :---: | :---: | :---: | :---: | :---: |
| **IPC Transport Casa** | `2017-01→2026-08` (116) | **0 m** | **100 %** | Moyenne mobile | **3,7 %** | `0,994` / `0,844` | **QUALIFIÉ (seule 1/13 !)** | Oui | **GARDER (mettre par défaut !)** |
| **IPC Carburants Casa** | `2017-01→2026-08` (116) | **0 m** | **100 %** | GBDT (→ SES) | 10,9 % | `1,000` / `0,828` | Exploratoire (1 crit.) | Oui | **GARDER** |
| **Demande Tramway** | `2012-12→2025-12` (157) | 8 m | 0,6 % | Naïf (SARIMA 7,9 %) | 12,8 % | `1,000` / `0,398` | Exploratoire (2 crit.) | Oui | **GARDER** |
| **Trafic Autoroutes A3–A31** | `2017-01→2025-12` (108) | 8 m | 0,0 % | Moyenne mobile | 9,0 % | `0,634` / `0,930` | Exploratoire (1 crit.) | Oui | **GARDER** |
| **Postes Permanents** | `2018-01→2024-12` (84) | 20 m | **50,0 %** | SES | 12,2 % | `1,001` / `0,749` | Exploratoire (3 crit.) | Oui | **GARDER** |
| **Demande Train TNR** | `2019-01→2025-12` (84) | 8 m | 0,0 % | SES | 5,1 % | `0,866` / `3,961` | Exploratoire (2 crit.) | Oui | **SIMPLIFIER** (mention 100 % modélisé) |
| **Saturation Tramway / A3–A31** | `2013→2025` / `2017→2025` | 8 m | 0,0 % | MM / GBDT | 17,1 / 11,9 % | `1,153` / `0,883` | Exploratoire (3 / 1 crit.) | Oui | **SIMPLIFIER** (redondant avec flux) |
| **Demande Bus Casa** | `2005-01→2022-12` (216) | **44 m** | 33,3 % | Holt-Winters | 4,6 % | `0,663` / `0,200` | Exploratoire (obsolète) | Non | **SUPPRIMER** (arrête en 2022) |
| **Demande Busway** | `2024-03→2025-12` (22) | 8 m | 0,0 % | SES | 14,1 % | `0,833` / `1,227` | Exploratoire (4 crit., n=4 test) | Non | **SUPPRIMER** (trop court) |
| **Immatriculations région** | `2014-01→2023-12` (120) | **32 m** | 0,0 % | SES | 5,1 % | `1,002` / `2,524` | Exploratoire (4 crit.) | Oui (!) | **SUPPRIMER** (obsolète + échoue) |
| **Population Casablanca** | `2014-01→2024-12` (132) | 20 m | **1,5 %** | ARIMA | **0,02 % (!)** | `0,083` / `0,043` | Exploratoire (artificiel) | Oui | **SUPPRIMER** (98,5 % interpolée !) |
| **Accidents Grand Casa** | `2007-01→2013-12` (84) | **152 m** | 42,9 % | Naïf saisonnier | 10,0 % | `0,704` / `1,000` | Exploratoire (12,7 ans retard) | Non | **SUPPRIMER** (prévoit 2014 !) |

### 4.10 Analyses statistiques — Page 08 (`STA-01..07`)

| Module (Onglet P08) | Valeur ajoutée réelle | Risque / défaut observé | Décision |
| --- | --- | --- | :---: |
| **1 & 2. Descriptif & Distributions** | Bonne exploration statistique | 7/11 métriques tronquées en 1440px ; doublon d'audit global ; 4 graphes redondants ; 1 seule boîte dans le boxplot (défaut `Bus_Casa`). | **SIMPLIFIER** (1 onglet, défaut `Tramway_Casa`) |
| **3. Corrélations (Brut vs Δ1 + FDR)** | **Très forte** (prouve que **7/11 paires préconfigurées sont fallacieuses en Δ1**, ex. Pop↔Tramway `+0,834` → `-0,008` !) | **3/11 paires échouent** (`freq_vs_saturation` None, `urbanization_vs_vehicles` None, `registrations_vs_accidents` n=0) ; matrice par défaut inclut paires mécaniques (`r=0,99` et `0,92`) ; collisions visuelles graves. | **CORRIGER** |
| **4 & 5. Séries temp. (STL/ADF/KPSS) & Saisonnalité** | Forte sur Ruptures, Heatmap Année×Mois et Officiel vs Reconstruit | STL **bloqué par défaut** sur `Bus_Casa` (lacune 24m) ; 8 graphes trop denses ; ADF/KPSS/ACF/PACF trop techniques hors expander ; collision titre/axe Y. | **SIMPLIFIER** (1 onglet, ACF/ADF en expander) |
| **6. Tests d'hypothèses** | Pédagogie Shapiro/Levene + taille d'effet | **BUG DE SIGNE** (`+4,21 M` affiché alors que Bus baisse de 9,54 M à 5,33 M !) ; met en gros `p = 1.27e-20` que son propre avertissement déclare non valide ; valeurs tronquées. | **CORRIGER** |
| **7. Régression chronologique** | Honnêteté du split 80/20 et Durbin–Watson | Sur défaut Tramway : RMSE Test (`2,80 M`) = **4,7×** RMSE Train (`0,60 M`), DW = `0,47`, 5 alertes jaunes, **titres résidus superposés**, conflit `Bus_Casa` vs `Tramway_Casa`. | **SIMPLIFIER** (OLS/Robuste + corriger graphes) |
| **8. ACP & Clustering territorial** | **Très faible** | Seulement **7 provinces** (Médiouna & Nouaceur exclues) pour 6 variables, Casablanca singleton, silhouette `0,326`, leave-one-out instable (`70→89 %`), 5 alertes, **biplot illisible**. | **SUPPRIMER** (garder P02 9 provinces) |
| **9 & 10. Fiabilité/Bootstrap & Conclusions** | Sensibilité 3 modes très forte (`+28,6 %` écart Bus) | Module 10 = **doublon exact de P10** ; barres statuts = doublon P11 ; Bootstrap déjà en légende Onglet 1. | **FUSIONNER / SUPPRIMER** Tab 10 |

### 4.11 Carte / SIG — Page 02 (`SIG-01..05`)

- **Points forts à conserver (`GARDER`)** : carte Folium 600 px fluide (~6,3 s, 0 débordement mobile), couches OSM vérifiées (T1–T4, BW1–BW2, ONCF, A3/A31, 9 provinces) avec filtrage temporel d'ouverture, tampons d'accessibilité 400/500/800 m en UTM 29N (25,3 % / 32,5 % de Casablanca) accompagnés d'un avertissement honnête « vol d'oiseau ».
- **Corrections prioritaires (`CORRIGER` / `SIMPLIFIER`)** :
  1. Réparer le CSS cassé de la **Fiche territoire** (`SIG-05` : classes `.insight-card` obsolètes → `.mi-insight-card`).
  2. Changer l'année par défaut de `2026` à **`2024` ou `2025`** (`FLT-11`) pour éviter les bascules silencieuses sur chaque indicateur.
  3. Clarifier les métriques OSM : **Points d'arrêt/quais OSM** (78 Busway ≠ 42 stations CSV) et **linéaires OSM double voie** (143,4 km Tramway ≠ 73,5 km commercial) dans les KPIs, le graphique et le tableau spatial (`KPI-07`, `KPI-08`, `GRA-05`, `TAB-04`).
  4. Simplifier 7 modes → 4 modes, 4 fonds → 2 fonds, et reléguer les couches lourdes sans données CSV (153 communes 328 Ko, 124 échangeurs) hors du panneau principal ; déplacer l'Onglet 3 technique vers Données & Méthodologie.

### 4.12 Navigation et design (`NAV-01..08`)

1. **Menu tronqué à 10 pages (`NAV-01`, P0)** : réduire à **8 pages** fait disparaître le bouton caché `View 4 more` qui rendait les pages 11–14 invisibles.
2. **Marque mal placée (`NAV-02`, P1)** : `MOBILITY INSIGHTS` s'affiche sous la page 10 au lieu du sommet de la sidebar (passer par `st.logo()`).
3. **Catégorie tronquée (`NAV-03`, P1)** : `DATA SCIENCE & INTELLIGENCE PR...` → raccourcir à `DATA SCIENCE & PRÉVISION`.
4. **Wrapping Plotly 32 caractères (`NAV-05`, P0)** : à relever à ~65–75 caractères sur desktop pour supprimer l'écrasement des graphiques et les collisions titre/axe/légende.
5. **Unification `kpi_row` vs `st.metric` (`NAV-06`, P1)** : éliminer les 7/11 troncatures `...` en Page 08.
6. **Transparence filtres globaux (`NAV-07`, P1)** : indiquer clairement dans la sidebar quand une page autonome (SIG, Stats, Prévisions) utilise ses propres filtres locaux.
7. **Nettoyage `None` & franglais (`NAV-08`, P1)** : remplacer tous les `None` littéraux par `—` dans `styled_table` et traduire `Choose options` / supprimer `View 4 more` / `Upload`.
8. **Route accueil (`NAV-04`, P2)** : documenter `/` au lieu de `/tableau-de-bord` qui ouvre une modale `Page not found`.

---

## 5. Liste des FUSIONS proposées

| Destination (« APRÈS ») | Éléments absorbés (« AVANT ») | Ce qui est conservé | Ce qui est éliminé |
| --- | --- | --- | --- |
| **01 — Synthèse & Recommandations** | `PAG-01` (Tableau de bord) + `PAG-10` (Synthèse & recommandations) + `ONG-32` (Conclusions P08) | KPIs métier (Réseaux=8, Tramway 85,8 M, Saturation fenêtre commune TNR 92,0 %, Fiabilité unifiée), courbe Base 100, barres saturation fenêtre commune, recommandations en cartes lisibles (+ export CSV), 4–5 constats corrigés, expander 17 jalons. | Compteurs lignes CSV/33 libellés, graphe couvertures lignes (`GRA-03`), cartes contradictoires `Busway 74,4 %`, KPI SIG figé `220`, case opt-in repères prédictifs (`AUD-053`), doublon 8 insights P08/P10. |
| **03 — Réseaux de transport** | `PAG-03` (Dynamique mensuelle) + `PAG-04` (Performance comparative) + `PAG-05` (Trajectoires annuelles) | 1 sélecteur **Mensuel / Annuel**, 4 onglets propres (Fréquentation & Base 100 avec TC/Route séparés ; Saturation & Temps ; Comparatif multimodal nettoyé avec fenêtre commune & variations années pleines ; Offre/Flotte/Tarifs), 2 exports CSV cohérents. | Triple courbe Base 100, double barres saturation, 3 courbes plates de temps en onglet autonome, KPIs moyennes hétérogènes (`38,8 min`, `104,0 pts`), 3 cases benchmarks contradictoires, double comptage `TCSP_Casa_Combine`. |
| **06 — Analyse statistique ciblée** | 10 onglets / 5 pôles de `PAG-08` → **4 onglets directs** | (1) Profil, Distributions & Sensibilité fiabilité/Bootstrap (défaut `Tramway_Casa`), (2) Tendances, Ruptures, STL & Saisonnalité, (3) Corrélations Brut vs Δ1 + Matrice sans paires mécaniques, (4) Tests (signe corrigé) & Régression OLS/Robuste. | Double navigation Radio→Tabs, audit global dupliqué, ECDF/Quantiles redondants, ACP/Clustering n=7, doublon Tab 10 Conclusions, 3 paires corrélations vides. |
| **07 — Prévisions & scénarios** | 6 onglets de `PAG-09` → **3 onglets** ; ARIMA + SARIMA → 1 représentant par fréquence | (1) Prévision interactive & Projection 2030 (défaut `IPC Transport`, 1 seul bandeau statut), (2) Benchmark (7 colonnes clés) & Backtesting + Résidus, (3) Fiabilité, Sensibilité 3 modes & Interprétation. | Doublon graphe Tab 1/Tab 2, doublon 3 KPIs Tab 5, `Échelle σ₁`, RF / GBDT NumPy / SARIMAX, 5 séries obsolètes ou interpolées. |
| **08 — Données, qualité & sources** | `PAG-11` (Qualité) + `PAG-12` (Explorateur) + `PAG-13` (Méthodologie) + `PAG-14` (À propos) + `ONG-07/08` (SIG sources) + `TAB-10/11` (Registre/Complétude P08) | 4 onglets complets et synchronisés : Explorateur & Export (trié 2026→1960), Qualité & Reconstruction (filtres alignés + exports support en expander), Méthodologie & Sources (registre unique français 19 sources + validation SIG + registre 22 indicateurs), À propos concis. | Doublon `SOURCE_REGISTER.csv` anglais (P13), séparation aperçu P11 / téléchargement P12, 2 tables SIG 12×7 redondantes, uploader éphémère P14, 4 pages cachées derrière `View 4 more`. |

---

## 6. Liste des SUPPRESSIONS proposées (avec conservation de l'information utile)

Conformément à la règle stricte, **aucune information utile n'est perdue** : chaque suppression pointe vers son emplacement unique conservé.

| ID(s) | Élément supprimé | Raison observée | Où l'information utile est conservée |
| --- | --- | --- | --- |
| `ONG-26`, `KPI-27`, `GRA-26`, `TAB-14`, `STA-06` | Module **ACP & Clustering territorial** (P08 Onglet 8) + export clusters | n=7 provinces pour 6 variables, 2 provinces exclues, Casablanca singleton, silhouette 0,326, biplot illisible. | **Page 02 (SIG)** : choroplèthe + classement + tableau spatial complet des **9 provinces** (sans exclusion). |
| `ONG-32`, `EXP-06` | Onglet **10. Conclusions statistiques** + export (P08) | Doublon 100 % identique de la section 5 de P10. | **Page 01 (Synthèse & Recommandations)** : 4–5 constats statistiques corrigés + export CSV unique. |
| `ONG-46`, `EXP-12` | **Dépôt temporaire de documents** (`file_uploader`, P14) | Upload non persistant permettant uniquement de re-télécharger son propre fichier. | **Page 08 > Onglet 4 (À propos)** : présentation structurée de l'équipe et lien vers les livrables du dépôt. |
| `KPI-01`, `KPI-03`, `KPI-18`, `KPI-23` | **Compteurs de lignes CSV / 33 libellés** (P01, P06, P08) | Métriques techniques sans valeur décideur, déjà dans le bandeau périmètre et la sidebar. | **Barre de périmètre actif** (en-tête), **sidebar** et **Page 08 (Qualité & Mapping 33 zones)**. |
| `KPI-11`, `KPI-12`, `KPI-13` | **Moyennes hétérogènes P03** (`Base 100 = 104`, `Temps = 38,8 min`, `Sat. = 59,4 %`) | Agrégats trompeurs mélangeant bases différentes et trajets urbains/interurbains. | **Page 03 (Réseaux > Comparatif multimodal)** : indicateurs détaillés **par réseau** sans moyenne inter-modes fallacieuse. |
| `KPI-16`, `TXT-09` | **Temps le plus court (24 min Busway)** (P04) & **3 cartes Constats P10** | Triples doublons P01/P04/P10 + auto-contradiction Busway 74,4 % vs TNR 92,0 %. | **Page 01 (Saturation fenêtre commune)** & **Page 03 > Comparatif** (temps par mode avec mention urbain vs corridor). |
| `KPI-35`, `KPI-36` | **3 KPIs répétés + `Échelle σ₁`** (P09 Onglet 5) | Répétition d'Onglet 1 + jargon interne `AUD-040` affichant deux valeurs identiques. | **Page 07 > Onglet 1 (Synthèse prédictive)** & note méthodologique sur les intervalles heuristiques. |
| `KPI-37`, `KPI-38`, `KPI-40` | **KPIs doublons P10** (`8 réseaux`, `220 nœuds SIG figé`, `18/18 officielles`) | Doublons de P01, P02 (figé hors filtres) et P11 (libellé inexact). | **Page 01** (`8 réseaux`), **Page 02** (`Points d'arrêt OSM` filtrés par année) et **Page 08 > Qualité** (`18 libellés`). |
| `GRA-03` | **Barres « Couverture par grand domaine »** (P01) | Compte des lignes CSV par famille (2 800 Démo > 996 Mobilité), trompeur en page d'accueil. | **Page 08 > Onglet Qualité** (audit de complétude par segment `16 × 9`). |
| `GRA-13`, `GRA-14`, `GRA-16`, `GRA-30` | **Graphiques doublons** (Sat. P04, Base 100 P05, Temps annuel plat P05, Statuts P08) | Répétitions exactes de P01, P03 et P11 (ou 3 lignes plates constantes). | **Page 01** (Base 100 + Saturation fenêtre commune), **Page 03** (Mensuel/Annuel) et **Page 08 > Qualité** (`GRA-36`). |
| `TAB-30` | **Tableau brut anglais `SOURCE_REGISTER.csv`** (P13) | Doublon brut en anglais du tableau déjà mis en forme en français en P11. | **Page 08 > Onglet Méthodologie & Sources** : registre unique en français (19 sources incluant SIG OSM). |
| `FLT-15`, `FLT-18`, `FLT-19`, `FLT-26` | **3 cases locales benchmarks** (P03/04/05) + **case repères prédictifs** (P10) | Contradiction silencieuse avec la sidebar + recalcul doublon hors filtre de P09. | **Sidebar globale** (unique commutateur « Inclure benchmarks nationaux ») et **Page 07 (Prévisions)**. |
| `MLM-08`, `MLM-09`, `MLM-10` | Modèles **SARIMAX (Ridge)**, **Random Forest CART** et **GBDT NumPy (`xgboost`)** | 0/13 sélection pour RF et SARIMAX ; 2,0× à 2,8× pire que Naïf sur Tramway ; pas de vrai XGBoost dans `requirements.txt`. | **Page 07 (5 modèles statistiques éprouvés)** pour la prévision ; **Page 06 (Corrélations/Régression)** pour les variables exogènes. |
| `MLM-13`, `MLM-14`, `MLM-18`, `MLM-19`, `MLM-20` | **5 séries prédictives** : Bus (2022), Busway (22m), Immatriculations (2023), Population (98,5 % interp.), Accidents (2013) | Séries obsolètes (jusqu'à 12,7 ans de retard), trop courtes (n=22) ou interpolation pure (sMAPE artificiel 0,02 %). | Historiques complets intégralement conservés dans **Page 03 (Réseaux)**, **Page 04 (Motorisation/Sécurité)** et **Page 05 (Démographie)**. |

---

## 7. Éléments TROMPEURS ou CASSÉS à corriger en priorité (P0)

| Rang | ID | Page / Capture | Défaut exact observé | Impact jury / décideur | Action corrective prioritaire |
| :---: | --- | --- | --- | --- | --- |
| **1** | `KPI-15`, `GRA-02`, `TXT-06`, `TXT-09` | P01, P04, **P10** (`p10_recommandations.png`) | **Auto-contradiction sur la saturation max** : P10 Recommandation #1 dit **TNR = 91,99 %** (fenêtre commune), alors que P01, P04 et la carte insight P10 (15 lignes plus bas !) disent **Busway = 74,4 %** (historique non aligné). | **Critique** : contradiction factuelle visible sur une seule capture. | Utiliser la **fenêtre commune (2024-03→2025-12)** partout en P01/P04 et supprimer la carte contradictoire P10. |
| **2** | `KPI-29`, `STA-04` | P08 Tab 6 (`p08_6_tests_dhypotheses.png`) | **Signe inversé sur la comparaison de périodes** : Bus baisse de 9,54 M (2000–2012) à 5,33 M (2013–2022) mais la carte affiche **`Écart de moyennes : +4,214,665.5...`** (`P1 − P2` au lieu de `P2 − P1`) + met en gros `p = 1.27e-20` non valide. | **Critique** : inversion de sens (baisse lue comme hausse). | Calculer `P2 − P1` (`après − avant` = `−4,21 M`) et griser la p-value iid quand invalide. |
| **3** | `NAV-01` | Toutes (`p01_synthese.png`, `p11_provenance_et_methodes.png`) | **Menu tronqué à 10 pages** : Pages 11, 12, 13, 14 disparaissent derrière un bouton `View 4 more` quasi invisible sur fond navy ; aucune page active surlignée quand on est sur P11–P14. | **Critique** : 28 % de l'application cachée à l'ouverture. | Fusionner 14 → **8 pages** (disparition totale du repli). |
| **4** | `FLT-08`, `FLT-15`, `FLT-18`, `FLT-19` | Sidebar + P03, P04, P05 (prouvé AppTest) | **Contradiction silencieuse des filtres benchmarks** : cocher « Exclure benchmarks » en sidebar neutralise silencieusement « Inclure benchmarks » en P03/04/05 ; et le bandeau fiabilité P04 ignore la case (1 164 obs. au lieu de 996). | **Élevé** : comportement imprévisible en démo live. | Un seul commutateur cohérent dans la sidebar + corriger `reliability_banner` P04. |
| **5** | `GRA-31`, `TXT-08`, `NAV-05` | P09 Tab 1 (`p09_synthese_predictive.png`) & P08 (`p08_3`, `p08_4`, `p08_7`) | **Graphiques écrasés & collisions de texte** : 7 alertes empilées + titre Plotly wrappé à 32 car. réduisent le graphe phare P09 à ~70 px utiles ; collisions titres/axes/légendes sur P08 Tabs 3, 4, 7 et P01/P09 mobile. | **Élevé** : aspect visuel cassé sur les pages Data Science phares. | Fusionner les 7 alertes en 1 bandeau dynamique + passer le wrap Plotly à 65–75 car. desktop. |
| **6** | `TAB-22`, `TAB-23` | P10 (`p10_recommandations.png`) | **Recommandations illisibles & variation `+552 %` artificielle** : 7 colonnes de texte coupées dans `st.dataframe` ; variation Tramway `+552,1 %` compare 1 seul mois de 2012 à 12 mois de 2025 ; texte figé `(6 724 obs.)`. | **Élevé** : la page Aide à la décision ne se lit pas et gonfle artificiellement un taux. | Afficher les recommandations en cartes structurées ; calculer les variations sur années pleines (12 mois). |
| **7** | `KPI-11..13`, `GRA-06` | P03 (`p03_dynamique.png`) | **Mélange d'unités physiques** : `Temps moyen = 38.8 min` (mélange urbain 24 min & corridor 67 km), `Base 100 moyen = 104.0`, et `GRA-06` superpose voyageurs/j TC et véhicules/j TMJA + TCSP Combiné sur le même axe Y. | **Élevé** : contredit les règles scientifiques affichées en P13. | Supprimer les 3 KPIs moyennes ; séparer TC et Routier sur `GRA-06` ; exclure TCSP Combiné par défaut. |
| **8** | `MLM-19`, `MLM-20`, `MLM-09`, `MLM-10` | P09 (audit empirique 13×10) | **Séries/modèles indéfendables** : prévoir 2014 sur Accidents (2007–2013), prévoir une droite interpolée à 98,5 % (Population, sMAPE `0,02 %`), et exposer RF/GBDT NumPy qui font `2,0×` et `2,8×` pire que Naïf sur Tramway. | **Élevé** : angle d'attaque immédiat pour un jury Data Science. | Retirer ces 5 séries et RF/GBDT/SARIMAX ; mettre `IPC Transport (100 % Officiel)` par défaut. |
| **9** | `KPI-25`, `GRA-37`, `SIG-05`, `TAB-08`, `TXT-07` | P02, P04, P07, P08, P11 | **Bugs visuels francs** : 7/11 métriques tronquées en P08 (`7 537 732....`) ; graphique P11 bas écrasé sur 60 px ; Fiche territoire P02 sans CSS ; table P04 pleine de `None` ; note `AUD-013` affichée **2 fois** en P07. | **Élevé** : manque de finition immédiatement visible. | Corriger les 5 bugs (tous d'effort `S`, < 1 journée au total !). |
| **10** | `TXT-05`, `TXT-01` | Toutes pages | **17 codes `AUD-xxx`/`MI-xxx` visibles + conflit `55.2 %` vs `93.1 %`** : codes de tickets internes exposés jusque dans les titres/KPIs P01 & P07 ; badge en-tête `55.2 %` contredit l'alerte `93.1 %` en P08/P09. | **Moyen-Élevé** : jargon interne et confusion de lecture. | Purger tous les identifiants `AUD-`/`MI-` de l'UI et retirer le badge `Ancrage` de l'en-tête global. |

---

## 8. Préparation Jury : Top 10 à montrer vs Top 10 que le jury risque de contester

### 8.1 Les 10 éléments les plus importants à montrer lors d'une présentation (parcours 5 min)

1. **Carte interactive SIG OSM + filtrage temporel d'ouverture (`P02 > Onglet 1`)** : voir apparaître T1–T4 (2012–2024), Busway BW1–BW2 (mars 2024) et A31 (nov. 2025) sur les 9 provinces vérifiées OpenStreetMap est immédiatement impressionnant.
2. **Analyse spatiale & tampons d'accessibilité UTM 29N (`P02 > Onglet 2`, `TAB-05`)** : calcul métrique réel (`EPSG:32629`) montrant 25,3 % (400 m) à 32,5 % (500 m) de la Préfecture de Casablanca couverts, avec l'honnêteté méthodologique « vol d'oiseau ≠ isochrone piéton ».
3. **KPI Tramway 2025 (`85,8 M voy./an`, `+44,1 % vs 2024`) & Trajectoire Base 100 (`P01`)** : raconte en 10 secondes la montée en puissance du TCSP et le choc COVID-19 de 2020.
4. **Comparatif de saturation sur fenêtre commune 2024-03 → 2025-12 (`P10 > ONG-40`, à promouvoir en P01)** : démontre une vraie rigueur analytique (comment aligner la période renverse le classement : **Train TNR 92,0 % > Busway 74,4 % > A3–A31 56,0 % > Tramway 53,8 %**).
5. **Évolution mensuelle de la saturation et de l'offre (`P03 > Onglets 5 & 6`)** : montre concrètement le lien entre mise en service T3/T4 (hausse du linéaire et de la flotte) et détente de la saturation Tramway alors que le corridor TNR sature.
6. **Indices officiels HCP IPC Transport & Carburants 2017–2026 (`P07 > Onglet 2`)** : séries 100 % officielles, propres et à jour jusqu'en août 2026, montrant le choc carburants 2022–2023 (>165 Base 2017) sur Casablanca et Settat.
7. **Corrélation brute vs différenciée Δ1 (`P08 > Onglet 3`, `KPI-26`)** : démonstration magistrale de maturité Data Science — montrer en direct qu'une corrélation brute spectaculaire `ρ = +0,834` (Population vs Tramway) tombe à `−0,008` après différenciation (corrélation tendancielle fallacieuse).
8. **Heatmap saisonnière Année × Mois & séparation Officiel vs Reconstruit (`P08 > Onglet 5`)** : prouve que l'équipe distingue ce qui est réellement mesuré de ce qui vient d'un profil saisonnier reconstruit.
9. **Prévision qualifiée sur IPC Transport Casablanca + Backtesting & Résidus (`P09 > Onglets 1, 4`)** : montrer la seule série 100 % officielle qualifiée (sMAPE `3,7 %`, bat Naïf et Naïf Saisonnier) ainsi que le backtesting rolling-origin 4 plis et l'analyse de sensibilité aux 3 modes de fiabilité.
10. **Transparence & traçabilité (`P11` : 4 KPIs fiabilité, contrôle direct `0 décimale / 0 écart TCSP`, et `17 jalons vérifiés` de P01)** : prouve l'intégrité du jeu de données et anticipe toutes les questions critiques sur la qualité des sources.

### 8.2 Les 10 éléments que le jury risque de contester (et comment les désamorcer)

| # | Élément contestable | Question probable du jury | Réalité observée & parade / correction |
| :---: | --- | --- | --- |
| **1** | **Auto-contradiction Saturation (`Busway 74,4 %` vs `TNR 91,99 %`)** | *« Pourquoi votre accueil dit que le Busway est le plus saturé alors que votre recommandation n°1 cite le TNR à 92 % ? »* | Corriger P01 et P04 sur la fenêtre commune `2024-03→2025-12` (22 mois) et supprimer la carte contradictoire P10. |
| **2** | **93,1 % de données reconstruites vs badge « Ancrage : 55,2 % »** | *« Vos données sont-elles fiables à 55 % ou à 6,9 % ? Pourquoi faire du ML mensuel sur du 99,4 % reconstruit ? »* | Clarifier 3 niveaux distincts (`6,9 %` direct mensuel · `48,4 %` bilans annuels officiels désagrégés · `44,8 %` interpolé/modélisé) et ne jamais présenter une prévision sur série reconstruite comme opérationnelle. |
| **3** | **« 10 modèles ML dont XGBoost et Random Forest » en P09** | *« XGBoost est-il vraiment utilisé ? Vos modèles ML battent-ils seulement un modèle Naïf ? »* | Non : `xgboost` n'est pas dans `requirements.txt` (code NumPy maison), RF est sélectionné 0/13 fois et fait 2× pire que Naïf sur Tramway (`2,8×` pour GBDT). **Supprimer RF/GBDT/SARIMAX** et assumer 5 modèles statistiques sobres et honnêtes. |
| **4** | **Prévisions sur Population (98,5 % interpolée) et Accidents (2013)** | *« Vous affichez 0,02 % d'erreur sur la population alors que ce sont des points interpolés, et vous prévoyez 2014 en 2026 ? »* | **Supprimer ces 2 séries** (plus Bus 2022, Busway 22m, Immatriculations 2023) du catalogue prédictif avant toute soutenance. |
| **5** | **Signe inversé `+4,21 M` sur le test avant/après (P08 Tab 6)** | *« Le bus a perdu 44 % de voyageurs entre 2000–2012 et 2013–2022, pourquoi votre test affiche +4,2 millions ? »* | Bug réel (`mean_a - mean_b` au lieu de `mean_b - mean_a`). Corriger immédiatement en `P2 − P1` et ne pas sur-mettre en avant une p-value iid `1.27e-20` non valide. |
| **6** | **ACP et K-Means sur 7 provinces (P08 Tab 8)** | *« Faire une ACP à 6 variables et 3 clusters sur 7 provinces (dont Casablanca seule et 2 provinces exclues), est-ce statistiquement sérieux ? »* | Non (`silhouette = 0,326`, biplot illisible). **Supprimer le module ACP/Clustering** et renvoyer à la comparaison transparente des 9 provinces en Page 02 SIG. |
| **7** | **Linéaires OSM (~2× commercial) & 78 points Busway vs 42 stations (P02)** | *« Pourquoi votre SIG indique 143 km de tramway et 78 stations Busway alors que Casa Transports exploite ~73 km et 42 stations ? »* | OSM additionne les deux sens de circulation et les quais aller/retour. Renommer explicitement en **Points/quais OSM** et **Linéaire de voies OSM (aller-retour)** et ne pas calculer `Population / station` sans cette précision. |
| **8** | **Variation Tramway `+552,1 %` (P10) & CAGR Busway `+34,7 %/an` (P08/P10)** | *« Le tramway a-t-il vraiment fait ×6,5 ? Et un CAGR sur 22 mois de lancement Busway a-t-il un sens ? »* | `+552 %` compare déc. 2012 (1 seul mois d'ouverture) à 2025 ; Busway n'a que 22 mois (0 % officiel). Restreindre les variations aux années pleines (12 mois) et exiger ≥ 3 ans pour un CAGR. |
| **9** | **Absence d'archives primaires PDF & colonne `PIB_Regional_MDH` en `%`** | *« Vos « 18 sources officielles » incluent un modèle TNR non vérifié et aucun fichier brut HCP/NARSA n'est archivé ? »* | Assumer la transparence déjà présente dans `SOURCE_REGISTER.csv`, remplacer « 18 sources officielles » par « 18 sources consolidées (dont 1 modélisée) » et retirer le nom brut `PIB_Regional_MDH` des cartes KPI. |
| **10** | **Pages 11–14 cachées (`View 4 more`), codes `AUD-xxx`, `None` & uploader P14** | *« Où est passée votre méthodologie dans le menu ? Que signifie `AUD-017` ? À quoi sert le bouton Upload en page 14 ? »* | Fusionner en **8 pages** (0 repli), purger les 17 codes `AUD-`/`MI-`, corriger `None → —` et supprimer l'uploader éphémère P14. |

---

## 9. Feuille de route en étapes ordonnées (Quick wins d'abord)

Chaque étape est ordonnée par ratio impact/effort et assortie d'un **critère de validation directement observable dans l'application**.

### Vague 1 — Quick wins critiques : crédibilité & bugs visibles (Effort : 1–2 jours, que des `S`)

| Étape | Actions (IDs CSV) | Critère de validation visible dans l'application |
| :---: | --- | --- |
| **1.1** | **Éliminer les contradictions de saturation** (`KPI-15`, `GRA-02`, `TXT-06`, `TXT-09`, `ONG-40`) : afficher le classement sur **fenêtre commune (2024-03→2025-12 : TNR 92,0 % > Busway 74,4 %)** en Page 01 et en Comparatif ; supprimer la carte `Busway 74,4 %` de P10. | Sur P01, P04 et P10, le réseau le plus saturé est **identique** (`Train TNR Casa–Settat · 92,0 %`, fenêtre `2024-03 → 2025-12`). |
| **1.2** | **Corriger les 5 bugs visuels et mathématiques P0** : (a) signe `P2 − P1` en P08 Tab 6 (`KPI-29`), (b) note `AUD-013` dupliquée en P07 (`TXT-07`), (c) Fiche territoire CSS en P02 (`SIG-05`), (d) `None → —` dans `styled_table` + virgule bouton P12/P13 (`NAV-08`, `EXP-10`, `TXT-12`), (e) étiquettes raccourcies sur le graphe bas P11 (`GRA-37`). | P08 Tab 6 affiche **`−4,21 M`** pour la baisse Bus ; P07 n'affiche qu'1 seule note ; la Fiche territoire P02 a une carte blanche bordée ; aucun `None` littéral dans P04/P10/P12 ; les barres P11 occupent ≥ 60 % de la largeur. |
| **1.3** | **Réparer le thème Plotly & les troncatures KPI** (`NAV-05`, `NAV-06`, `GRA-31`, `GRA-24`, `GRA-29`) : porter le wrap titre à ~70 car. sur desktop, corriger le chevauchement des titres de résidus P08, passer les 6 métriques P08 en 2×3 ou `kpi_row` formaté en M/k, supprimer les codes `AUD-xxx`/`MI-xxx` de l'UI (`TXT-05`). | Sur `1440×900`, le graphe principal P09 fait ≥ 320 px de zone de tracé sans collision `Date`/légende ; 0 métrique tronquée (`...`) en P08 Tab 1 ; 0 occurrence de `AUD-` ou `MI-` visible dans l'interface. |
| **1.4** | **Unifier les filtres benchmarks & corriger le bandeau P04** (`FLT-08`, `FLT-15`, `FLT-18`, `FLT-19`, `TXT-03`) : supprimer les 3 cases locales benchmarks et garder 1 seul contrôle cohérent dans la sidebar ; corriger `reliability_banner` P04. | Activer/désactiver les benchmarks dans la sidebar change immédiatement le nombre de modes (8 ↔ 10 hors TCSP) et le bandeau de fiabilité de manière identique partout. |

### Vague 2 — Épuration Data Science & Prévisions (Effort : 2–3 jours)

| Étape | Actions (IDs CSV) | Critère de validation visible dans l'application |
| :---: | --- | --- |
| **2.1** | **Nettoyer le catalogue & les modèles de la Page Prévisions** (`MLM-08..10`, `MLM-13..14`, `MLM-18..20`, `TXT-08`, `TAB-19`) : retirer RF, GBDT NumPy, SARIMAX et les 5 séries obsolètes/interpolées ; mettre **`IPC Transport Casablanca (100 % Officiel)`** en série par défaut ; fusionner les 7 alertes en 1 bandeau synthétique ; limiter le benchmark à 7 colonnes clés et tracer le Ratio MAE vs Naïf. | À l'ouverture de Prévisions : série par défaut `IPC Transport` (statut **Qualifié**), 1 seul bandeau d'information, 5 modèles affichés, toutes les colonnes du tableau benchmark visibles sans scroll horizontal, temps de calcul < 3 s. |
| **2.2** | **Restructurer la Page Prévisions de 6 → 3 onglets** (`ONG-34..39`, `GRA-32`, `KPI-35..36`) : (1) Prévision & 2030, (2) Benchmark & Backtesting, (3) Fiabilité & Interprétation. | Exactement 3 onglets en Prévisions, zéro graphique ou KPI dupliqué entre onglets. |
| **2.3** | **Simplifier la Page Statistiques de 10 modules / 5 pôles → 4 onglets directs** (`PAG-08`, `ONG-23..33`, `STA-01..07`) : passer le segment par défaut de `Bus_Casa` à `Tramway_Casa` (débloque STL), retirer ACP/Clustering (`ONG-26`), retirer le doublon Tab 10 (`ONG-32`) et les 3 paires de corrélation vides/constantes, retirer les paires mécaniques de la matrice par défaut, traduire les placeholders `Choose options`. | Plus de radio 5 pôles : 4 onglets directs ; STL s'affiche dès l'ouverture de l'onglet Temps sans message d'erreur de lacune ; toutes les paires de corrélation du menu déroulant produisent un calcul valide. |

### Vague 3 — Consolidations majeures d'architecture : 14 → 8 pages (Effort : 3–4 jours)

| Étape | Actions (IDs CSV) | Critère de validation visible dans l'application |
| :---: | --- | --- |
| **3.1** | **Fusionner P03 + P04 + P05 → Page 03 « Réseaux de transport »** (`PAG-03..05`, `GRA-06`, `KPI-10..14`) : sélecteur Mensuel/Annuel, séparation TC (voy.) vs Routier (véh./j), exclusion par défaut de `TCSP_Casa_Combine`, 4 onglets propres (Fréquentation & Base 100, Saturation & Temps, Comparatif multimodal, Offre & Tarifs), variations sur années pleines uniquement. | 1 seule page Réseaux ; compteur cohérent à **8 réseaux régionaux** ; aucune courbe mêlant voyageurs et véhicules sur un même axe Y ; plus de `+552 %` artificiel. |
| **3.2** | **Fusionner P01 + P10 → Page 01 « Synthèse & Recommandations »** (`PAG-01`, `PAG-10`, `TAB-22`, `GRA-03`, `KPI-01`, `KPI-03`) : 4 KPIs métier, 2 graphiques phares (Base 100 + Saturation fenêtre commune), recommandations rendues en cartes lisibles (sans scroll horizontal) + 4–5 constats statistiques corrigés + expander 17 jalons. | Toutes les recommandations sont 100 % lisibles sans défilement horizontal sur 1440px et 390px ; aucun chiffre codé en dur (`6 724 obs.`) ne reste figé sous filtre. |
| **3.3** | **Fusionner P11 + P12 + P13 + P14 → Page 08 « Données, qualité & sources »** (`PAG-11..14`, `ONG-07..08`, `ONG-46`, `FLT-27`, `TAB-26/29/30`) : 4 onglets (Explorateur trié 2026→1960, Qualité synchronisée avec la sidebar + exports support en expander, Méthodologie & Registre unique français 19 sources + validation SIG + registre indicateurs, À propos concis sans uploader). | **8 pages exactement dans la sidebar**, 100 % visibles sans bouton `View more` ; Explorateur affiche des données 2025–2026 renseignées dès la ligne 1 ; filtrer la sidebar met à jour les métriques de l'onglet Qualité. |

### Vague 4 — Polissage SIG, Contexte & Navigation (Effort : 1–2 jours)

| Étape | Actions (IDs CSV) | Critère de validation visible dans l'application |
| :---: | --- | --- |
| **4.1** | **Polir la Page 02 SIG** (`PAG-02`, `FLT-10..14`, `KPI-07..08`, `GRA-04..05`, `TAB-04`) : année par défaut `2024` ou `2025`, libellés explicites `Points d'arrêt OSM` et `Linéaire de voies OSM (aller-retour)`, formatage des nombres du classement (`3 218 036`), 4 modes + 2 fonds, 153 communes en option avancée. | Le titre de la carte affiche l'année réellement représentée sans bascule cachée ; les étiquettes de population n'affichent plus `.0` ; la distinction OSM vs commercial est lisible dans le libellé même des KPIs. |
| **4.2** | **Clarifier P04 (ex-P06) & P05 (ex-P07)** (`PAG-06`, `PAG-07`, `ONG-19`, `GRA-19..22`) : bandeau de couverture temporelle par onglet en P04, auto-bascule Grand Casa en mode officiel Sécurité, barres horizontales Accidents, ajout d'un graphique annuel Chômage/PIB/Activité en P05, annotation de la réforme 2014 en Démographie. | Sous le filtre `Réelle officielle`, l'onglet Sécurité affiche les 36 obs. Grand Casa au lieu d'être vide ; sous `2021–2025`, la couverture `2007–2020` est annoncée d'emblée ; l'onglet Éco affiche bien les indicateurs macro annuels. |
| **4.3** | **Finaliser la Sidebar & l'en-tête global** (`NAV-02..04`, `NAV-07`, `TXT-01..02`, `TXT-04`) : placer la marque en haut via `st.logo()`, raccourcir les 4 titres de catégories (zéro troncature), ajouter une note explicative dans la sidebar sur les pages à filtres locaux (02, 06, 07), retirer le badge `Ancrage 55.2 %` de l'en-tête global, n'afficher la barre `Périmètre actif` que si un filtre est modifié, rendre le footer dynamique. | Zéro troncature dans la sidebar sur 1440px ; marque visible tout en haut ; pas de contradiction `55,2 %` vs `93,1 %` ; passage fluide de la page 01 à la page 08 en présentation jury. |

---

## 10. Index des captures réalisées (`inventaire_captures/`)

Toutes les captures ont été produites en conditions réelles dans le venv propre (`requirements.txt`) avec Playwright en **Desktop (`1440×900`, pleine hauteur)** et **Mobile (`390×844`, pleine hauteur)** :

- **Page 01 (Tableau de bord)** : `p01_synthese.png`, `p01_synthese_mobile.png`, `p01_synthese_expanders.png`
- **Page 02 (SIG — 3 onglets)** : `p02_carte_interactive_et_territoires[_mobile].png`, `p02_analyse_spatiale_et_accessibilite[_mobile].png`, `p02_sources_sig_validation_et_couverture[_mobile].png`
- **Page 03 (Dynamique — 6 onglets)** : `p03_flux_journaliers[_mobile].png`, `p03_voyageurs_mensuels[_mobile].png`, `p03_indice_base_100[_mobile].png`, `p03_temps_de_trajet[_mobile].png`, `p03_taux_de_saturation[_mobile].png`, `p03_offre_flotte_et_tarifs[_mobile].png`
- **Page 04 (Performance)** : `p04_performance[_mobile].png`
- **Page 05 (Trajectoires — 2 onglets)** : `p05_frequentation_annuelle_et_base_100[_mobile].png`, `p05_temps_de_trajet_et_saturation_annuels[_mobile].png`
- **Page 06 (Parc, Routes & Sécurité — 3 onglets)** : `p06_parc_automobile_immatriculations_et_taxi[_mobile].png`, `p06_securite_routiere_accidents_et_victimes[_mobile].png`, `p06_infrastructure_routiere_classee[_mobile].png`
- **Page 07 (Démographie & Économie — 2 onglets)** : `p07_demographie_urbanisation_et_menages_rgph[_mobile].png`, `p07_ipc_transport_carburants_et_indicateurs_[_mobile].png`
- **Page 08 (Analyse statistique — 5 pôles × 2 onglets = 10 modules)** : `p08_1_synthese_statistique[_mobile].png` à `p08_10_conclusions_statistiques[_mobile].png`
- **Page 09 (Prévisions & ML — 6 onglets)** : `p09_synthese_predictive[_mobile].png`, `p09_prevision_interactive[_mobile].png`, `p09_comparaison_des_modeles[_mobile].png`, `p09_backtesting_et_performances[_mobile].png`, `p09_incertitude_et_fiabilite[_mobile].png`, `p09_interpretation_des_resultats[_mobile].png`
- **Page 10 (Synthèse & Recommandations)** : `p10_recommandations[_mobile].png`, `p10_recommandations_expanders.png`
- **Page 11 (Fiabilité & Qualité — 3 onglets)** : `p11_provenance_et_methodes[_mobile].png`, `p11_validation_empirique_112_tests[_mobile].png`, `p11_consolidation_v1_0_to_v1_1_archive_docum[_mobile].png`
- **Page 12 (Explorateur & Export)** : `p12_explorateur[_mobile].png`
- **Page 13 (Méthodologie & Sources)** : `p13_methodologie[_mobile].png`
- **Page 14 (À propos & Groupe)** : `p14_a_propos[_mobile].png`, `p14_a_propos_expanders.png`
- **Combinaisons de filtres** : `filtre_2021_2025_p01.png`, `filtre_2021_2025_p06_securite.png`, `filtre_benchmarks_p04.png`, `filtre_tramway_seul_p04.png`
