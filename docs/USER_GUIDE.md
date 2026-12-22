# Guide Utilisateur — Mobility Insights Casablanca–Settat

## 1. Navigation dans la plateforme (14 pages)

La barre latérale gauche (thème institutionnel Navy) regroupe les **14 pages** en 5 catégories métier :
- **PILOTAGE STRATÉGIQUE** (`01` Tableau de bord, `02` Cartographie SIG)
- **ANALYSE DES MOBILITÉS** (`03` Dynamique temporelle, `04` Performance réseaux, `05` Trajectoires historiques, `06` Parc/routes/sécurité, `07` Démographie & économie)
- **DATA SCIENCE & INTELLIGENCE PRÉDICTIVE** (`08` Analyse statistique avancée, `09` Prévisions & ML)
- **AIDE À LA DÉCISION** (`10` Synthèse analytique et recommandations)
- **DONNÉES & TRANSPARENCE** (`11` Fiabilité & qualité, `12` Explorateur & export, `13` Méthodologie & sources, `14` À propos & groupe)

Sur tablette (`≤ 768 px`) et mobile (`≤ 480 px`), la barre latérale se replie automatiquement et s'ouvre via l'icône en haut à gauche.

## 2. Filtres globaux et filtres contextuels

- **Filtres globaux persistants** (Pages `01`, `03`–`07`, `10`–`12`) : `Période rapide` (presets), `Plage d'années`, `Famille analytique`, `Mode / Segment`, `Territoire / Zone`, `Fiabilité des données`, et options calendrier/benchmarks nationaux. Les choix sont conservés en changeant de page. Cliquez sur **« Réinitialiser les filtres »** pour revenir à la base complète (`6 724` observations).
- **Filtres contextuels dédiés** :
  - **Page `02` (SIG)** : mode de visualisation (Infrastructures, Choroplèthe, Demande, Saturation, Sécurité, Démographie, Multimodal), année, territoire, couches activables et fonds de carte.
  - **Page `08` (Statistiques)** : indicateur natif, mode de fiabilité (3 niveaux), méthode de corrélation, seuil $\alpha$ et sélecteur des **5 pôles thématiques**.
  - **Page `09` (Prévisions)** : série cible, fréquence (Mensuelle/Annuelle), mode de fiabilité, horizon (`3`, `6`, `12`, `24`, `60` mois) et bouton explicite **« Lancer / Actualiser les prévisions »**.

## 3. Exports CSV & traçabilité

Toutes les pages analytiques clés (`03`, `04`, `05`, `08`, `09`, `10`, `11`, `12`) disposent de boutons **« Exporter (CSV) »** produisant des fichiers UTF-8 BOM compatibles Microsoft Excel. La Page `12` permet de choisir entre l'**export brut fidèle v1.1.0** (`mobilite_casa_settat_final.csv`) et l'**export analytique dérivé v1.2.0** (`data/derived/`), ainsi que de télécharger les fichiers de support documentaire : métadonnées de provenance et d'incertitude (`15 929` lignes), résultats de validation empirique (`112` tests), journal de consolidation v1.0→v1.1 (`7 870` cellules), et journaux de la couche dérivée (`515` cellules et règles).
