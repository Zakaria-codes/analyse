# Méthodologie SIG & Intelligence Territoriale — Mobility Insights Casablanca–Settat (`v1.2.0`)

## 1. Sources géographiques vérifiées & licences

Les **12 couches vectorielles GeoJSON** stockées dans `data/geographic/` sont extraites d'**OpenStreetMap / Geofabrik** (`© OpenStreetMap contributors`, licence **ODbL 1.0**) et documentées dans `data/geographic/sources.json`. Aucune coordonnée, station ou limite administrative n'est fabriquée.

### Inventaire des 12 couches validées
- **Limites administratives (3)** : `region.geojson` (Casablanca–Settat), `provinces.geojson` (9 préfectures/provinces), `municipalities.geojson` (communes).
- **Transports collectifs (4)** : `tramway_routes.geojson` (T1–T4), `tramway_stations.geojson`, `busway_routes.geojson` (BW1–BW2), `busway_stations.geojson`.
- **Ferroviaire (2)** : `railway_routes.geojson` (corridor Casa–Settat & réseau régional), `railway_stations.geojson`.
- **Routier & autoroutier (3)** : `highways.geojson` (A3, A31, A1, A5), `highway_nodes.geojson` (échangeurs/péages), `major_roads.geojson`.

---

## 2. Systèmes de coordonnées (CRS) & calculs métriques

- **Affichage cartographique web** : **WGS84 (`EPSG:4326`)**.
- **Calculs métriques (surfaces, linéaires km, densités et tampons 400 m / 500 m / 800 m)** : projection métrique unifiée **UTM Zone 29N (`EPSG:32629`)**.

---

## 3. Garde-fous scientifiques & distinctions explicites

1. **Normalisation territoriale** : les `33` libellés de zones du CSV sont normalisés via `data/geographic/territory_mapping.csv`.
2. **Dates d'ouverture vérifiées vs instantané OSM 2026** :
   - Les ouvertures vérifiées (`Tramway T1` déc. 2012, `T2` janv. 2019, `T3/T4` sept. 2024, `Busway BW1/BW2` mars 2024, `A31` nov. 2025) filtrent temporellement les couches TCSP et autoroutières.
   - Les infrastructures dont la date d'ouverture exacte n'est pas documentée dans OSM (réseau ferroviaire historique, routes N/R, échangeurs) sont **explicitement identifiées comme instantané OSM 2026** (`opening_date_known=False`).
3. **Distinction points/quais OSM vs stations commerciales & voies aller-retour vs linéaire commercial** :
   - Les comptages OSM recensent les **points d'arrêt / quais par sens** (ex. `220` points dont `78` quais OSM Busway contre `42` stations commerciales dans le CSV).
   - Les longueurs OSM cumulent les **voies aller-retour cartographiées** (`1 924,7 km` en 2026 / `1 858,9 km` en 2024), distinctes du linéaire commercial simple voie.
4. **Accessibilité : distance à vol d'oiseau vs réseau piéton** :
   - Les tampons `400 m`, `500 m` et `800 m` représentent exclusivement des **zones tampons théoriques euclidiennes (distance à vol d'oiseau)** en `EPSG:32629`.
   - Aucun temps de marche ni distance sur graphe routier/piéton n'est inventé sans graphe piéton dédié.

---

## 4. Résilience hors ligne (5 fonds de carte dont vectoriel 100 % local)

- **Fonds en ligne Folium (4)** : `Clair (Esri Light Gray)`, `Rue standard (OpenStreetMap)`, `Sombre (Esri Dark Gray)`, `Satellite (Esri World Imagery)` — chacun protégé par un gestionnaire JavaScript `tileerror` affichant proprement un bandeau `#mi-offline-tile-banner` en cas d'indisponibilité des serveurs de tuiles externes (0 exception non gérée).
- **Mode 100 % hors ligne (5e fond)** : **`Fond vectoriel local (hors ligne)`** (`src/geo_visualization.py::build_offline_vector_plotly_map`) rend directement les couches GeoJSON locales en WGS84 via Plotly embarqué dans Streamlit, sans aucune requête réseau ni CDN externe. Les classements territoriaux et analyses spatiales GeoPandas restent également 100 % locaux.
