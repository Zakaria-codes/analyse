# Méthodologie SIG & Intelligence Territoriale — Mobility Insights Casablanca–Settat

## 1. Sources géographiques vérifiées & licences

Toutes les couches vectorielles stockées dans `data/geographic/` sont extraites de données **OpenStreetMap / Geofabrik** vérifiées (licence **ODbL 1.0**, `© OpenStreetMap contributors`) et enregistrées dans `data/geographic/sources.json` (URLs, dates de collecte, licences, couverture). Aucune coordonnée, station ou limite administrative n'est inventée ni approximée par ligne droite.

### Inventaire des 12 couches GeoJSON validées
- **Limites administratives** : `region.geojson` (Casablanca–Settat), `provinces.geojson` (9 provinces/préfectures), `municipalities.geojson` (communes).
- **Transports collectifs** : `tramway_routes.geojson` (T1–T4), `tramway_stations.geojson`, `busway_routes.geojson` (BW1–BW2), `busway_stations.geojson`.
- **Ferroviaire** : `railway_routes.geojson` (corridor Casa–Settat & réseau régional), `railway_stations.geojson` (Casa-Port, Casa-Voyageurs, L'Oasis, Bouskoura, Berrechid, Settat, Mohammedia, El Jadida, etc.).
- **Routier & autoroutier** : `highways.geojson` (A3, A31), `highway_nodes.geojson` (échangeurs/péages), `major_roads.geojson` (routes nationales & régionales).

## 2. Systèmes de coordonnées (CRS) & calculs spatiaux

- **Affichage cartographique web (Folium)** : **WGS84 (`EPSG:4326`)**.
- **Calculs métriques (surfaces, longueurs kilométriques, densités et tampons d'accessibilité 400 m / 500 m / 800 m)** : projection métrique **UTM Zone 29N (`EPSG:32629`)**.

## 3. Jointures territoriales & garde-fous scientifiques

- Normalisation canonique des `33` libellés de zones du CSV via `data/geographic/territory_mapping.csv`.
- **Filtrage temporel des infrastructures** : aucune ligne de Tramway (T1 déc. 2012, T2 jan. 2019, T3/T4 sept. 2024) ni de Busway (BW1/BW2 mars 2024) n'est affichée comme opérationnelle avant sa date d'ouverture vérifiée.
- **Limites explicitement affichées** :
  1. Les tracés géographiques reflètent la géométrie **actuelle** du réseau OpenStreetMap, et non des relevés historiques géométriques année par année.
  2. Les indicateurs régionaux ou de corridor ne sont jamais attribués individuellement aux stations sans comptages par station.
  3. Les tampons d'accessibilité 400 m, 500 m et 800 m constituent des **approximations à vol d'oiseau (euclidiennes)** et non des isochrones piétonnes sur graphe routier.

## 4. Architecture du module SIG & rafraîchissement

```text
data/geographic/
├── boundaries/ (region.geojson, provinces.geojson, municipalities.geojson)
├── transport/  (tramway_*, busway_*, railway_*, highways.geojson, highway_nodes.geojson, major_roads.geojson)
├── territory_mapping.csv   # Correspondance canonique des 33 zones CSV <-> GeoJSON
└── sources.json            # Registre des sources, dates de collecte, licences et limites

src/
├── geo_loader.py           # Chargement local mis en cache avec empreinte SHA-256
├── geo_validation.py       # Validation CRS WGS84, géométries, emprise & jointures
├── geo_processing.py       # Jointures CSV <-> GeoJSON, métriques UTM 29N unifiées & buffers
├── geo_visualization.py    # Cartes Folium (7 modes, 4 fonds) & graphiques Plotly
└── section_09_territorial.py
```

```powershell
# Vérification à sec de l'extracteur Geofabrik (sans écriture ni PYTHONPATH requis)
python scripts/extract_from_geofabrik.py --dry-run

# Re-collecte Overpass optionnelle & suite de tests géographiques
python scripts/collect_geographic_data.py
python -m pytest tests/test_geographic_data.py -v
```
