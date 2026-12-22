# Accessibilité piétonne — Casablanca

## Objectif

Compléter les buffers euclidiens existants (400/500/800 m à vol d'oiseau) par
une analyse fondée sur les distances de plus court chemin dans un réseau viaire
piéton OpenStreetMap (OSM). Le périmètre initial est Casablanca.

## Installation

La dépendance `osmnx` est déclarée dans `requirements.txt`. Depuis
l'environnement Python du projet :

```powershell
python -m pip install -r requirements.txt
python scripts/collect_pedestrian_network.py
```

L'extraction nécessite une connexion Internet et interroge les services
OpenStreetMap/Nominatim. Elle est exécutée manuellement, jamais au démarrage
de Streamlit. Le graphe GraphML et son fichier de métadonnées sont écrits dans
`data/geographic/pedestrian/`.

## Tests

Dans l'environnement Conda ou Python choisi pour le projet, installez les
dépendances de développement (dont `pytest`) puis lancez les tests ciblés :

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest tests/test_pedestrian_accessibility.py -v
```

## Méthode

- Extraction du réseau `walk` OSM pour Casablanca.
- Projection métrique en EPSG:32629.
- Accrochage de chaque station au nœud piéton le plus proche.
- Calcul des distances par Dijkstra sur les longueurs d'arêtes OSM.
- Budgets temporels par défaut : 5, 10 et 15 minutes, à 4,5 km/h.
- Comptage des nœuds atteignables et des liens physiques atteignables dans
  chaque budget. Les arcs réciproques d'un même lien OSM sont comptés une
  seule fois à partir de leurs identifiants `osmid`; les voies OSM parallèles
  entre les mêmes nœuds restent distinctes. Le routage reste directionnel.
- Géométrie de service cartographique : tampon des segments accessibles.

Le calcul exige un graphe projeté avec des unités métriques. Les graphes
GraphML dont le CRS source est différent sont reprojetés au chargement vers
EPSG:32629. Les couches de stations sont reprojetées vers le CRS du graphe
avant leur concaténation. Chaque feature station reste dans les résultats,
y compris les géométries invalides ou non ponctuelles.

### Critère explicite de couverture spatiale

Le périmètre d'écran est une **approximation géométrique** : l'enveloppe convexe
des coordonnées des nœuds du graphe, tamponnée de 500 m dans le CRS métrique.
Ce n'est ni une frontière officielle OSM, ni la limite d'une extraction
administrative, ni une preuve que le réseau piéton est continu ou exhaustif.
Une enveloppe convexe peut recouvrir des espaces sans voie cartographiée et
relier géométriquement des composantes séparées.

- `within_graph_coverage` : point dans le périmètre et nœud le plus proche à
  500 m ou moins. Le calcul Dijkstra est alors exécuté; cela ne garantit pas
  une desserte piétonne réelle ou la complétude du graphe.
- `suspicious_snap_distance` : point dans le périmètre, mais nœud le plus
  proche à plus de 500 m. La distance de snap est une distance géométrique
  point-nœud, pas une distance de marche. La ligne est conservée et les comptes
  de réseau restent manquants jusqu'à vérification.
- `outside_graph_coverage` : point hors périmètre du graphe local. La ligne est
  conservée, mais les données de réseau locales ne permettent pas d'en déduire
  l'accessibilité. Les comptes sont manquants, jamais remplacés par des zéros.
- `invalid_geometry` et `unsupported_geometry` : géométrie conservée, mais
  non routée; ses comptes sont manquants.

La carte distingue les stations : vert (dans le périmètre, snap ≤500 m),
orange (dans le périmètre, snap >500 m) et rouge (hors périmètre, résultat
réseau non disponible). La légende qualifie explicitement le polygone
« approximation : convex hull des nœuds + buffer 500 m ». Les couches de
statut sont indépendantes et peuvent être activées/désactivées; les tooltips
et fenêtres d'information donnent le nom, le mode, l'identifiant, la distance
de snap et le statut. Les géométries invalides ne peuvent être placées de façon
fiable sur la carte; les géométries valides non ponctuelles sont tracées en gris.

Les métriques par mode incluent toutes les features sources. Les résultats
inconnus restent manquants dans les tableaux (`—`), pas convertis en zéro.
Les comptes de nœuds/liens sont dédupliqués par station seulement. Les zones de
marche entre stations pouvant se chevaucher, la somme de plusieurs lignes
n'est pas un nombre de nœuds/liens uniques régionaux.

Pour les couches locales chargées par `src.geo_loader.load_all_layers` et le
GraphML local, la validation réelle du 21 décembre 2026 classe :

| Mode | Dans l'enveloppe + snap ≤500 m | Snap suspect | Hors enveloppe / réseau N/D | Total |
|---|---:|---:|---:|---:|
| Tramway | 109 | 0 | 0 | 109 |
| Busway | 68 | 4 | 6 | 78 |
| Railway | 8 | 0 | 25 | 33 |

Ces effectifs sont un contrôle des fichiers locaux et du graphe observés, pas
une mesure de desserte réelle. Les géométries invalides/non ponctuelles, si
présentes dans une autre version des données, apparaissent dans des catégories
supplémentaires du tableau.

Les quatre snaps Busway suspendus sont Jardin Errahma (1 035,5 m), Arrahma
(1 610,4 m), Oued Sebou (2 161,0 m) et Pharmacie Mosquée Rahma (936,7 m).
Les six Busway hors emprise sont Les Ecoles, Oulad Ahmed, La Ferme,
Ouled Azzouz (Terminus) et deux features « Station Inov » (OSM IDs distincts);
leurs snaps vont de 2 261,7 à 3 051,2 m. Les 25 gares hors emprise ont des
snaps de 3 600,4 m (Bouskoura) à 93 529,8 m (Machraa Ben Abbou). Ces distances
indiquent l'écart au nœud du graphe le plus proche, pas une distance de marche.

### Éléments mesurés sur les données locales — 21 décembre 2026

Le calcul a chargé `data/geographic/pedestrian/casablanca_walk.graphml`
(77 743 432 octets), puis les trois GeoJSON utilisés par la section
territoriale. Il a conservé les 220 stations sources.

| Entrée | Compte / CRS | Validité et emprise |
|---|---|---|
| Graphe piéton | 56 450 nœuds, 169 832 arcs dirigés; EPSG:32629, mètres | Emprise nœuds WGS84 : lon. -7,750295 à -7,455542; lat. 33,488862 à 33,642886 |
| Stations Tramway | 109; EPSG:4326 | 109 points finis, aucune géométrie nulle/vide/invalide |
| Stations Busway | 78; EPSG:4326 | 78 points finis, aucune géométrie nulle/vide/invalide |
| Gares Railway | 33; EPSG:4326 | 33 points finis, aucune géométrie nulle/vide/invalide |

Le convex hull des nœuds, augmenté de 500 m, couvre environ 300,28 km² dans
EPSG:32629. Il demeure une approximation de l'emprise du graphe, pas une
frontière administrative ou une preuve de couverture complète de Casablanca.
Les gares ont une emprise beaucoup plus large (lon. -8,510559 à -7,097722;
lat. 32,653185 à 33,790228), ce qui explique que l'extrait piéton local ne
permette pas de les router toutes.

Le graphe est fortement connexe : une composante fortement connexe contient
les 56 450 nœuds, sans nœud isolé; les 185 stations classées dans l'enveloppe
se calent sur cette composante. Cela établit la connectivité topologique du
fichier OSM chargé, pas l'absence de barrières, de fermetures ou de défauts
d'étiquetage dans le monde réel. Les longueurs `length` sont métriques : sur
63 520 arêtes ayant une géométrie, le rapport longueur stockée / longueur
géométrique projetée est compris entre 0,998 et 1,0028 (médiane 1,0003).

La vitesse appliquée est 4,5 km/h : les budgets de marche sont donc 375 m,
750 m et 1 125 m, respectivement. Les nombres ci-dessous sont les médianes
par station parmi les seules stations routables; ils ne sont pas des totaux
régionaux uniques et les périmètres se chevauchent.

| Mode (stations routables) | 5 min : nœuds / liens médians | 10 min : nœuds / liens médians | 15 min : nœuds / liens médians |
|---|---:|---:|---:|
| Tramway (109) | 80 / 102 | 332 / 468 | 780 / 1 139 |
| Busway (68) | 105 / 138,5 | 394,5 / 560 | 914,5 / 1 324,5 |
| Railway (8) | 34 / 43 | 169 / 233 | 477,5 / 663 |

Une station Busway classée dans l'enveloppe n'a aucun nœud atteignable à
5 minutes : son snap est compris dans le seuil de couverture de 500 m, mais
excède le budget de 375 m. Elle a des résultats aux budgets de 10 et 15
minutes. Les 4 stations Busway suspectes, les 6 Busway hors emprise et les 25
gares hors emprise restent conservées sans comptes réseau, et non comptées
comme ayant une accessibilité nulle.

Une comparaison exploratoire de 26 paires de stations voisines (jusqu'à 10
par mode) a comparé la distance euclidienne directe avec le trajet Dijkstra
entre les nœuds accrochés, auquel on ajoute les deux distances géométriques de
snap. Les 26 paires étaient joignables dans les deux sens dans ce graphe; le
rapport trajet estimé / vol d'oiseau variait de 1,037 à 18,018 (médiane 1,912).
Ce petit échantillon n'est pas un facteur de détour généralisable; les
distances de snap sont des connecteurs euclidiens estimés, pas des cheminements
piétons observés.

L'audit a détecté 585 paires de nœuds non ordonnées portant plusieurs
identités `osmid` (638 paires avaient plus de deux arcs dirigés). Le comptage
antérieur par seule paire de nœuds fusionnait des voies OSM parallèles. Il est
maintenant corrigé : les arcs réciproques d'une même identité OSM sont
dédupliqués, tandis que des identités OSM distinctes sont comptées séparément.
Le résultat est protégé par un test de non-régression.

La fonction de calcul d'accessibilité a pris 6,28 s; le processus complet de
validation (chargement, vérification, calculs de comparaison inclus) a pris
45,48 s et atteint un pic d'ensemble résident d'environ 1 180,7 Mio sur
Windows. Il s'agit de mesures du script d'audit, pas d'une mesure de latence
Streamlit.

La géométrie corridor a aussi été calculée sur la station réelle « Boulevard
Bahmad » : `build_station_service_area` retourne des polygones non vides et
valides à 5, 10 et 15 minutes (aires respectives 85 990,6 m², 459 112,4 m² et
1 242 738,4 m²). Pour la gare d'El Jadida, hors emprise, la fonction retourne
une `GeometryCollection` vide, sans buffer euclidien de remplacement. Ces
polygones restent des corridors cartographiques bufferisés, et non des
isochrones exactes.

**Conclusion de validation :** les calculs réseau ont été exécutés sur le
GraphML OSM réel et les couches locales réelles. Cela valide le fonctionnement
informatique sur ces fichiers, mais pas l'accessibilité réelle sur le terrain,
la sécurité des itinéraires, l'accès aux quais, ni l'exhaustivité OSM.

### Périmètre d'étude à considérer

Le graphe actuel est local à Casablanca et ne couvre pas toute la région
Casablanca-Settat. Si l'objectif est d'inclure toutes les 220 stations des trois
couches (notamment les gares régionales), une enveloppe de planification
possible est l'enveloppe convexe des stations, étendue de 1 125 m (distance
théorique maximale à 15 minutes à 4,5 km/h). Cette enveloppe représente environ
10 087 km², avec des limites approximatives EPSG:32629 de
`(544484, 3612365)` à `(679149, 3741540)`. Elle est une proposition de cadrage,
pas une recommandation de téléchargement ni une affirmation que toute cette
surface doit être étudiée. Un nouveau téléchargement OSM nécessite une
définition et validation préalable du périmètre souhaité.

## Interprétation et limites

Les distances réseau sont plus pertinentes que les buffers euclidiens pour
étudier les cheminements, mais elles restent conditionnées par l'exhaustivité
et le balisage OSM (accès piéton, barrières, passages, escaliers, travaux).
La vitesse de 4,5 km/h est une hypothèse paramétrable, pas une mesure terrain.

Les polygones produits par `build_station_service_area` sont des corridors
tamponnés autour des arêtes accessibles. Ils ne sont pas des isochrones exactes,
ne représentent pas la population couverte et ne doivent pas être présentés
comme une couverture réelle sans validation complémentaire.
Si aucun segment orienté n'est accessible depuis la station dans le budget,
la fonction renvoie une géométrie vide au lieu d'un tampon euclidien de secours.

Les résultats ne doivent pas être comparés à des années historiques : le graphe
OSM décrit le réseau cartographié au moment de l'extraction. La géométrie
historique du réseau piéton n'est pas reconstruite. Une station rouge signifie
« données réseau locales hors de l'emprise de calcul », pas « zéro accessibilité
réelle »; une station verte signifie « calcul réseau possible », pas « accès
garanti ». La validation de la connectivité, de la sécurité, des obstacles, des
accès aux quais et de l'exhaustivité doit être menée séparément.

## Licence et provenance

Données © OpenStreetMap contributors, licence ODbL 1.0. Conserver l'attribution
OSM et le fichier de métadonnées avec chaque extraction. Respecter les
conditions d'utilisation des services de géocodage et de téléchargement.
