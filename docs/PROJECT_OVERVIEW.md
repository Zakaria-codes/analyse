# Vue d'ensemble du projet — Mobility Insights Casablanca–Settat (`v1.2.0`)

## 1. Mission & positionnement

**Mobility Insights — Casablanca–Settat** est une plateforme décisionnelle multipage de **8 pages réparties en 4 catégories** construite en Python et Streamlit pour explorer, cartographier, analyser statistiquement et projeter les dynamiques de mobilité urbaine et interurbaine dans la région Casablanca–Settat sur la période **1960–2026**.

## 2. Périmètre couvert

- **Périmètre géographique** : les 9 préfectures et provinces canoniques de la région Casablanca–Settat (`Casablanca`, `Mohammedia`, `El Jadida`, `Settat`, `Berrechid`, `Benslimane`, `Nouaceur`, `Médiouna`, `Sidi Bennour`), leurs corridors métropolitains (TNR, A3–A31) et les benchmarks nationaux de cadrage (ONCF, ADM) strictement isolés par défaut.
- **Périmètre thématique (16 segments · 6 724 observations · 48 colonnes originales)** :
  1. *Mobilité & Réseaux Régionaux* : Tramway, Busway, TCSP Combiné (exclu des cumuls), Bus urbain, Taxis, Train TNR, Train régional ONCF, Autoroutes A3–A31, Postes permanents de comptage routier.
  2. *Benchmarks Nationaux* : Train National ONCF, Autoroutes Nationales ADM.
  3. *Parc Auto, Routes & Sécurité* : Parc automobile & immatriculations, Réseau routier classé, Sécurité routière.
  4. *Contexte Démographique & Économique* : Démographie intercensitaire RGPH (1960–2024, 18 cellules RGPH 2024 vérifiées HCP), IPC Transport & Carburants (HCP Base 2017, 2017–2026).

## 3. Quatre piliers fonctionnels (8 pages)

1. **Pilotage & Décision** : `01 — Synthèse & Recommandations` (strictement alignée sur les filtres actifs, réseaux réellement en service, saturation sur fenêtre commune dynamique) et `02 — Cartographie territoriale (SIG)` (12 couches OpenStreetMap, UTM 29N, mode vectoriel local hors ligne).
2. **Analyse des Mobilités** : `03 — Réseaux de transport`, `04 — Motorisation, routes & sécurité`, `05 — Contexte démographique & économique`.
3. **Data Science & Prévision** : `06 — Analyse statistique ciblée` (4 modules directs à chargement paresseux) et `07 — Prévisions et scénarios` (6 modèles MS / 5 YS exposés sur 7 séries cibles, qualification dynamique en 6 statuts, contre-épreuve 4 fenêtres IPC).
4. **Données & Méthodologie** : `08 — Données, qualité & sources` (double export Brut 48 col. / Analytique 55 col., téléchargement brut immuable, provenance cellulaire 9 catégories, registre des preuves documentaires).
