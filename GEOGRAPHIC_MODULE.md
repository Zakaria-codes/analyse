# Module SIG & Intelligence Territoriale — Section 09

## 1. Architecture du module géographique

```text
data/geographic/
├── boundaries/
│   ├── region.geojson           # Limite régionale Casablanca–Settat (ISO MA-06)
│   ├── provinces.geojson        # 9 préfectures et provinces (admin_level 5)
│   └── municipalities.geojson   # Communes / municipalités (admin_level 8)
├── transport/
│   ├── tramway_routes.geojson   # Tramway de Casablanca T1–T4
│   ├── tramway_stations.geojson # Stations Tramway dédupliquées
│   ├── busway_routes.geojson    # Busway de Casablanca BW1–BW2
│   ├── busway_stations.geojson  # Stations Busway dédupliquées
│   ├── railway_routes.geojson   # Voies ferrées ONCF (Casablanca–Settat)
│   ├── railway_stations.geojson # Gares & haltes ferroviaires ONCF
│   ├── highways.geojson         # Autoroutes ADM (A3, A31, A1, A5)
│   ├── highway_nodes.geojson    # Échangeurs & gares de péage
│   └── major_roads.geojson      # Routes nationales & régionales structurantes
├── territory_mapping.csv        # Correspondance canonique des 33 zones CSV <-> GeoJSON
└── sources.json                 # Registre des sources, dates de collecte, licences et limites

src/
├── geo_loader.py                # Chargement local mis en cache (@st.cache_data)
├── geo_validation.py            # Validation CRS WGS84, géométries, emprise & jointures
├── geo_processing.py            # Jointures CSV <-> GeoJSON, métriques UTM 29N & buffers
├── geo_visualization.py         # Cartes Folium (7 modes, 4 fonds) & graphiques Plotly
└── section_09_territorial.py    # Interface Streamlit de la Section 09

scripts/
└── collect_geographic_data.py   # Pipeline réutilisable de collecte Overpass API (OSM)

tests/
└── test_geographic_data.py      # Suite automatisée Pytest de validation géospatiale
```

## 2. Systèmes de coordonnées (CRS)

- **Sortie web & fichiers GeoJSON** : `WGS84 (EPSG:4326)`
- **Calculs métriques (surfaces km², longueurs km, densités, zones tampons 400 m / 500 m / 800 m)** : `UTM Zone 29N (EPSG:32629)`

## 3. Garanties scientifiques & limites documentées

- **Aucune coordonnée inventée** : l'ensemble des limites, tracés et stations provient d'OpenStreetMap via l'API Overpass (licence ODbL 1.0) et est stocké localement pour éviter tout appel API lors des interactions Streamlit.
- **Respect des dates d'ouverture officielles** : aucune ligne (T1 2012, T2 2019, T3/T4 sept. 2024, BW1/BW2 mars 2024, A31 nov. 2025) n'est affichée avant sa mise en service vérifiée. Les géométries OSM reflètent le réseau actuel filtré par année d'ouverture.
- **Anti-double comptage** : exclusion des benchmarks nationaux (`Maroc (National)`, `Morocco (National)`) et du segment composite `TCSP_Casa_Combine` dans les agrégations territoriales et réseaux.
- **Granularité respectée** : aucune statistique régionale n'est affectée artificiellement à une station ou un tronçon individuel ; les accidents étant agrégés par province dans le CSV, aucune heatmap ponctuelle factice n'est générée.
- **Accessibilité** : les zones tampons de `400 m`, `500 m` et `800 m` sont explicitement présentées comme des approximations euclidiennes à vol d'oiseau (et non des isochrones piétons sur graphe de voirie).

## 4. Rafraîchissement des données et tests

```powershell
# Re-collecter les couches géographiques OpenStreetMap (optionnel, déjà mises en cache)
python scripts/collect_geographic_data.py

# Exécuter les tests géographiques automatisés
pytest tests/test_geographic_data.py -v

# Lancer l'application
python -m streamlit run app.py
```
