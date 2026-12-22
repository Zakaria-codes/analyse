# Performance Avant / Après — Mobility Insights Casablanca–Settat (`v1.2.0`)

Toutes les mesures ci-dessous ont été exécutées empiriquement dans un environnement Python **3.12.10** propre (`Streamlit 1.69.0`, `constraints-py312.txt`) et dans **Chromium (Playwright)** sur le poste d'audit. Aucun chiffre n'est estimé ou extrapolé.

---

## 1. Optimisation majeure : Page `06 — Analyse statistique ciblée`

Avant remédiation (commit `8033cf4`), la Page 06 utilisait `st.tabs(...)` sur ses 4 onglets, forçant Streamlit à calculer et sérialiser **simultanément les 4 modules et 16 graphiques Plotly dès le 1er chargement**. Après conversion en sélecteur de module à la demande (`st.radio`) + construction à la demande des courbes ECDF/quantiles :

| Métrique (Page 06 — défaut `Tramway_Casa`) | Avant (commit `8033cf4`, avide) | Après (`v1.2.0`, chargement paresseux) | Gain mesuré |
| --- | :---: | :---: | :---: |
| **Graphiques Plotly construits au 1er rendu** | `16` | **`2`** | **−87,5 %** |
| **Temps de calcul serveur Python initial (Module 1 vs 4 modules)** | `1 086,4 ms` | **`174,3 ms`** | **−84,0 %** (`−912,1 ms`) |
| **Chargement navigateur Chromium (cold → warm)** | Non paresseux | `5 049 ms` → **`4 215 ms`** | **−16,5 %** en cache chaud |
| **Codes internes exposés (`Tramway_Casa`)** | Présents | **`0`** (`MODE_NAMES`) | Éliminé |

---

## 2. Temps d'exécution backend, efficacité du cache & consommation mémoire

Mesures Python isolées (`scratch/measure_perf_and_demo.py`, `tracemalloc` + `WorkingSet64` Windows) :

| Opération | Temps froid (ms) | Temps chaud / caché (ms) | Gain cache | Mémoire / Détail |
| --- | ---: | ---: | :---: | --- |
| Lecture CSV brut (`6 724 × 48`) | `18,64 ms` | — | — | `RSS` base Python : `193,6 Mo` |
| Application couche dérivée (`apply_derived_analytical_layer`) | `627,42 ms` | Mise en cache `@st.cache_data` | 1× par session | Pic `tracemalloc` : `9,65 Mo` ; `RSS` : `218,1 Mo` |
| Construction export analytique (`6 724 × 54`) | `24,24 ms` | — | — | UTF-8 BOM prêt à l'export |
| Chargement des **12 couches SIG GeoJSON** (`load_all_layers`) | `78,36 ms` | **`10,61 ms`** | **−86,5 %** (`7,4×`) | `RSS` après SIG : `232,2 Mo` |
| Pipeline complet de reconstruction isolé (`seed=42`, 112 essais) | `3 950 ms` | Hors-ligne (CLI) | — | `462/462` officielles intactes |
| **RSS fin de session analytique complète (CSV + SIG + 7 pipelines ML)** | — | — | — | **`249,4 Mo`** (compatible Streamlit Community Cloud) |

---

## 3. Latence du moteur de prévision (7 séries UI · 6 modèles statistiques · horizon 12 mois)

| Série cible (`MS`, `horizon = 12`) | Modèles évalués | Modèle retenu (Val) | Latence mesurée (ms) |
| --- | :---: | --- | ---: |
| `ipc_transport_casa` | 6 | Moyenne mobile | **`445,3 ms`** |
| `ipc_fuel_casa` | 6 | Moyenne mobile | **`493,2 ms`** |
| `tnr_passengers` | 6 | Lissage exponentiel (SES) | **`496,1 ms`** |
| `permanent_posts_traffic` | 6 | Lissage exponentiel (SES) | **`520,6 ms`** |
| `highway_a3_traffic` | 6 | Moyenne mobile | **`536,3 ms`** |
| `tramway_passengers` | 6 | Naïf (persistance) | **`651,8 ms`** |
| `tramway_saturation` | 6 | Moyenne mobile | **`696,8 ms`** |
| **Moyenne des 7 séries UI** | **6** | — | **`548,6 ms`** (< 0,7 s par série) |

---

## 4. Temps de rendu navigateur (Playwright Chromium) & validation 7 viewports

### 4.1 Les 8 pages en Desktop (`1440 × 900`) et Mobile (`390 × 844`)

| Page | Desktop `1440×900` (ms) | Plotly (Desktop) | Mobile `390×844` (ms) | Exceptions / Erreurs JS | Débordement H (px) |
| --- | ---: | :---: | ---: | :---: | :---: |
| `01 — Synthèse & Recommandations` | `5 483,5 ms` | 2 | `6 272,0 ms` | `0 / 0` | `0 px` |
| `02 — Cartographie territoriale (SIG)` | `7 181,4 ms` *(incl. 3 s tuiles)* | 2 + Folium | `8 010,8 ms` *(incl. 2 s tuiles)* | `0 / 0` | `0 px` |
| `03 — Réseaux de transport` | `3 324,6 ms` | 8 | `6 065,9 ms` | `0 / 0` | `0 px` |
| `04 — Motorisation, routes & sécurité` | `4 736,8 ms` | 7 | `5 805,5 ms` | `0 / 0` | `0 px` |
| `05 — Contexte démographique & économique` | `3 385,7 ms` | 4 | `5 494,2 ms` | `0 / 0` | `0 px` |
| `06 — Analyse statistique ciblée` | `5 049,4 ms` (`4 215,4 ms` chaud) | **2** *(vs 16 avant)* | `5 953,0 ms` | `0 / 0` | `0 px` |
| `07 — Prévisions et scénarios` | `5 615,1 ms` | 5 | `5 144,8 ms` | `0 / 0` | `0 px` |
| `08 — Données, qualité & sources` | `5 098,7 ms` | 2 | `7 307,8 ms` | `0 / 0` | `0 px` |

*(Les temps Chromium incluent l'initialisation complète du bundle React/Streamlit + 2 cycles de stabilité de `0,45 s` chacun dans `wait_streamlit_hydrated`.)*

### 4.2 Matrice responsive sur les 7 résolutions demandées

| Résolution | Page 01 — Débordement | Page 07 — Débordement | Exceptions | Statut |
| --- | :---: | :---: | :---: | :---: |
| `1920 × 1080` (Full HD) | `0 px` | `0 px` | `0` | CONFORME |
| `1440 × 900` (Laptop large) | `0 px` | `0 px` | `0` | CONFORME |
| `1366 × 768` (Laptop standard) | `0 px` | `0 px` | `0` | CONFORME |
| `1024 × 768` (Tablette paysage) | `0 px` | `0 px` | `0` | CONFORME |
| `768 × 1024` (Tablette portrait) | `0 px` | `0 px` | `0` | CONFORME |
| `390 × 844` (Smartphone standard) | `0 px` | `0 px` | `0` | CONFORME |
| `360 × 800` (Smartphone étroit) | `0 px` | `0 px` | `0` | CONFORME |

### 4.3 Résilience SIG hors ligne (Page 02)
- Blocage de tous les serveurs de tuiles externes (`arcgisonline.com`, `tile.openstreetmap.org`, `cartocdn.com`) dans Chromium : **`exceptions = 0`**, **`page_errors = 0`** (vs erreur JS `Event` avant correction), **`metrics_visible = True`**, option **`Fond vectoriel local (hors ligne)`** disponible et testée unitairement (`Plotly` local 100 % sans réseau).
