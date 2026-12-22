# Guide Utilisateur — Mobility Insights Casablanca–Settat (`v1.2.0`)

## 1. Navigation dans la plateforme (8 pages · 4 catégories)

La barre latérale gauche (thème institutionnel Navy) regroupe les **8 pages** en **4 catégories métier**, toutes immédiatement visibles sans bouton « View more » :
- **PILOTAGE & DÉCISION** : `01 — Synthèse & décisions`, `02 — Cartographie SIG`
- **ANALYSE DES MOBILITÉS** : `03 — Réseaux de transport`, `04 — Parc, routes & sécurité`, `05 — Démographie & économie`
- **DATA SCIENCE & PRÉVISION** : `06 — Analyse statistique`, `07 — Prévisions & scénarios`
- **DONNÉES & MÉTHODOLOGIE** : `08 — Données & sources`

Sur tablette (`≤ 768 px`) et mobile (`390 px` / `360 px`), la barre latérale se replie automatiquement et s'ouvre via le bouton en haut à gauche, avec **0 px de débordement horizontal**.

## 2. Filtres globaux et filtres contextuels

- **Filtres globaux persistants** (Pages `01`, `03`, `04`, `05`, `08`) : `Période rapide`, `Plage d'années`, `Famille analytique`, `Mode / Segment`, `Territoire / Zone`, `Fiabilité des données`, `Mois` et exclusion des benchmarks nationaux. Tous les KPI, graphiques, recommandations et exports respectent **strictement** les filtres actifs (aucun élargissement silencieux hors périmètre ; en Page `01`, la comparaison régionale complète est isolée dans un panneau optionnel distinct). Cliquez sur **« Réinitialiser les filtres »** pour revenir aux `6 724` observations.
- **Filtres contextuels dédiés** :
  - **Page `02` (SIG)** : 7 modes de visualisation, 5 fonds de carte dont **« Fond vectoriel local (hors ligne) »** (100 % local sans requête externe), année (`2024` par défaut), mois, territoire, couches activables et tampons euclidiens `400 / 500 / 800 m`.
  - **Page `06` (Statistiques)** : indicateur natif, 3 modes de fiabilité, méthode de corrélation, seuil $\alpha$, segment/zone/mois et sélecteur à la demande des **4 modules directs** (*Profil & Fiabilité*, *Tendances & Saisonnalité*, *Corrélations Brut vs Δ1*, *Tests & Régression*).
  - **Page `07` (Prévisions)** : **7 séries cibles**, fréquence (Mensuelle / Annuelle), mode de fiabilité, horizon (`3`, `6`, `12`, `24`, `60` mois ou `1–5` ans) et sélecteur du modèle affiché mettant à jour dynamiquement le statut de qualification (6 statuts).

## 3. Double export CSV & traçabilité (Page `08`)

La Page `08 — Données, qualité & sources` propose trois téléchargements clairement distincts (encodage UTF-8 BOM compatible Excel) :
1. **Export analytique filtré (55 colonnes)** : valeurs originales traçables + `Taux_Urbanisation_Pct` corrigé + `Taux_Urbanisation_Pct_Source` + `Taux_Urbanisation_Derived_Flag` + `Variation_Mensuelle_Recalculee_Pct` + `Variation_Annuelle_Recalculee_Pct` + `Base_Variation_Recalculee` + `Provenance_Ligne` + `Methode_Effective_Cellule`.
2. **Export brut filtré (48 colonnes)** : strictement limité aux 48 colonnes et valeurs originales sans modification analytique.
3. **Fichier original complet intact** (`mobilite_casa_settat_final.csv`, 6 724 × 48 bit-à-bit inchangé).

Les onglets 2 à 4 de la Page `08` permettent également d'auditer la provenance cellulaire (9 catégories), la validation empirique de la reconstruction (`112` essais), le registre des 18 sources (`SOURCE_REGISTER.csv`), le registre des preuves documentaires (`SOURCE_EVIDENCE_REGISTER.csv`) et la validation des 12 couches SIG.
