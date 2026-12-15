# Mobility Insights — Casablanca–Settat

Plateforme interactive multipage d'intelligence territoriale, de Business Intelligence et d'analyse statistique dédiée à la mobilité urbaine et régionale dans la région **Casablanca–Settat** (1960–2026).

---

## 1. Architecture multipage (14 pages actives)

L'application utilise `st.navigation` et `st.Page` avec exécution paresseuse par page et filtres globaux persistants (`st.session_state`) :

| Catégorie | Pages actives |
| --- | --- |
| **PILOTAGE STRATÉGIQUE** | `01 — Tableau de bord stratégique` · `02 — Cartographie territoriale` (SIG OSM vérifié) |
| **ANALYSE DES MOBILITÉS** | `03 — Dynamique temporelle` · `04 — Performance comparative` · `05 — Trajectoires historiques` · `06 — Parc, routes & sécurité` · `07 — Démographie & économie` |
| **DATA SCIENCE & INTELLIGENCE PRÉDICTIVE** | `08 — Analyse statistique avancée` (5 pôles / 10 modules) · `09 — Prévisions et intelligence prédictive` (10 modèles, backtesting glissant, IC 80/95 %, projections 2030) *(modules 10, 11 réservés en interne)* |
| **AIDE À LA DÉCISION** | `12 — Synthèse analytique et recommandations` |
| **DONNÉES & TRANSPARENCE** | `13 — Fiabilité et traçabilité` · `14 — Exploration et exportation` · `15 — Méthodologie et sources` · `16 — À propos et contributions du groupe` |

---

## 2. Structure du dépôt

```text
analyse/
├── app.py                        # Point d'entrée multipage (config, design system, navigation, état partagé)
├── mobilite_casa_settat_final.csv# Dataset historique consolidé (1960–2026, 6 724 obs., 48 var., 16 segments)
├── assets/
│   └── styles.css                # Design system CSS centralisé & breakpoints responsive
├── ui/
│   ├── theme.py                  # Design tokens (Navy #132F3E, Teal #0F766E, Amber #C97A1D, DM Sans)
│   ├── chart_theme.py            # Thème Plotly centralisé et utilitaires numériques
│   ├── components.py             # Composants UI réutilisables (headers, KPIs, insight cards, fiabilité, exports)
│   ├── data_context.py           # Chargement mis en cache et nomenclatures
│   ├── filters.py                # Filtres globaux persistants, presets et réinitialisation
│   ├── layouts.py                # Gabarits de pages partagés
│   └── navigation.py             # Navigation groupée st.navigation & architecture réservée
├── pages/                        # 14 pages analytiques modulaires (dont 09 — Prévisions & ML)
├── src/                          # Moteurs SIG, Statistiques (12 modules) & Prévisions (`src/forecasting/`)
├── data/geographic/              # 12 couches GeoJSON OSM vérifiées + territory_mapping.csv + sources.json
├── reports/                      # Audits (statistical_audit.md, ui_ux_audit.md)
├── docs/                         # Documentation méthodologique (STATISTICAL_METHODOLOGY.md, FORECASTING_METHODOLOGY.md)
├── tests/                        # Suite Pytest automatisée (54 tests)
├── CONTRACT.md                   # Contrat d'intégration du moteur statistique
├── GEOGRAPHIC_MODULE.md          # Documentation du module SIG
└── requirements.txt              # Dépendances complètes
```

---

## 3. Installation et lancement

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m streamlit run app.py
```

### Exécution des tests automatisés

```powershell
python -m pytest tests/ -v
```

---

## 4. Sources & Documentation technique

- **18 sources officielles consolidées** : HCP (RGPH, IPC Base 2017), Casa Transports / RATP Dev Casablanca, ONCF / AMMC, ADM, NARSA / METL / DRET, MEE / DGR, Gendarmerie Royale, Wilaya, M'dina Bus / Casabus Alsa / RATC.
- **Documentation détaillée** :
  - `reports/ui_ux_audit.md` — Audit UI/UX avant/après et mesures de performance
  - `reports/statistical_audit.md` — Audit statistique complet du dataset
  - `docs/STATISTICAL_METHODOLOGY.md` — Méthodologie statistique et garde-fous scientifiques
  - `docs/FORECASTING_METHODOLOGY.md` — Méthodologie de prévision, backtesting et incertitude
  - `GEOGRAPHIC_MODULE.md` — Architecture SIG, sources OpenStreetMap et validation spatiale
  - `CONTRACT.md` — Contrat d'intégration backend & UI
