> **Archive historique (v0.3.0 pré-refonte / 2026-12)** — Instantané figé. Pour l'état actuel vérifié des tests et de la couverture, consulter le [README.md](../../README.md) et la CI GitHub Actions.

# Audit UI/UX complet — Mobility Insights Casablanca–Settat (Avant Refonte)

> Audit réalisé sur l'application monolithique initiale (`app.py`, 3 291 lignes, 12 sections séquentielles) avant la refonte multipage sur la branche `feature/ui-ux-redesign`.

## 1. Mesures de référence (Baseline mesurée dans le navigateur)

| Métrique mesurée | Desktop (1440 × 900) | Tablette (768 × 900) | Mobile (390 × 844) |
| --- | --- | --- | --- |
| Temps de rendu initial complet | **6,81 s** | — | — |
| Hauteur totale de défilement | **14 571 px** (~16× écran) | **17 581 px** | **22 600 px** (~27× écran) |
| Graphiques visibles au-dessus de la ligne de flottaison | **0** | **0** | **0** |
| Navigation inter-sections | Absente (scroll linéaire) | Absente | Absente |
| Sections exécutées à chaque rerun | **12 / 12 simultanément** | **12 / 12** | **12 / 12** |

## 2. Problèmes majeurs identifiés

1. **Architecture monolithique & défilement excessif** : toutes les 12 sections (tableaux de bord, séries, sécurité routière, démographie, SIG Folium, 10 onglets statistiques, exploration, méthodologie) sont empilées sur une page unique de 14 571 px. Impossible d'accéder directement à la cartographie ou aux statistiques avancées sans scroller.
2. **Absence de navigation structurée** : la barre latérale (300 px) contient uniquement des filtres et aucune navigation groupée par domaine analytique ni fil d'Ariane (breadcrumbs).
3. **Coût de performance inutile** : chaque modification d'un filtre recalcule simultanément les 12 sections (dont la carte Folium et les 10 onglets statistiques), portant le temps initial à 6,81 s.
4. **Duplication et conflit des filtres** : trois jeux de filtres indépendants coexistent (barre latérale globale `1960–2026`, panneau SIG de la Section 09, panneau statistique de la Section 12 par défaut sur `2000–2026 / Bus_Casa`).
5. **Surcharge au-dessus de la ligne de flottaison** : bannière Hero + paragraphe descriptif redondant + 5 cartes KPI (avec retour à la ligne sur `1960–2026 (67 ans)`) + encart d'avertissement repoussent tout premier graphique hors écran.
6. **Incohérences visuelles inter-modules** :
   - CSS inline de 822 lignes directement dans `app.py` (non centralisé).
   - Section 12 affiche une seconde bannière sombre redondante juste sous son titre `h2`.
   - Les 10 onglets plats de la Section 12 débordent horizontalement même sur écran 1440 px (coupure dès l'onglet 6).
   - Cartes KPI hétérogènes entre les sections historiques, le module SIG et le module statistique.
7. **Dégradation responsive** : à 768 px, la sidebar ouverte laisse seulement 458 px de largeur utile (collision des labels d'axes sur les grilles multi-colonnes et fiches territoire écrasées) ; sur 390 px, les listes d'onglets et tableaux larges nécessitent des ajustements de densité et de paddings.

## 3. Plan de refonte appliqué (`feature/ui-ux-redesign`)

1. **Architecture multipage native (`st.navigation` + `st.Page`)** en 5 catégories métier (13 pages fonctionnelles actives + 3 modules futurs 09/10/11 réservés en interne sans lien mort).
2. **Design System centralisé** (`ui/theme.py`, `assets/styles.css`, `ui/chart_theme.py`, `ui/components.py`) : suppression des 822 lignes de CSS inline, typographie `DM Sans`, palette institutionnelle Navy/Teal/Amber, zéro dégradé décoratif excessif.
3. **Système de filtres globaux & contextuels unifié** (`ui/filters.py`, `st.session_state`) : filtres globaux persistants entre pages, presets rapides, réinitialisation, résumé des filtres actifs, et filtres contextuels uniquement là où ils ont un sens.
4. **Refonte de la page d'accueil (`01 — Tableau de bord stratégique`)** : vue exécutive au-dessus de la ligne de flottaison (4–6 KPIs contextualisés, tendance historique principale, répartition modale, synthèse territoriale, constats clés, fiabilité).
5. **Réorganisation ergonomique des statistiques avancées (`08 — Analyse statistique avancée`)** : regroupement des 10 analyses existantes en **5 pôles thématiques** (*Exploration statistique*, *Relations et dépendances*, *Analyse temporelle*, *Inférence et modélisation*, *Fiabilité et conclusions*) avec 2 sous-onglets propres par pôle — zéro débordement horizontal.
6. **Intégration harmonisée du SIG (`02 — Cartographie territoriale`)** et déplacement des **Contributions du groupe** dans la page dédiée `16 — À propos et contributions du groupe`.
7. **Exécution paresseuse par page** : seule la page active exécute ses calculs et graphiques, réduisant drastiquement le temps de chargement initial et la hauteur de page.

## 4. Résultats mesurés Avant / Après (Validation navigateur réelle)

| Métrique mesurée | Avant (monolithique) | Après (multipage) | Amélioration |
| --- | --- | --- | --- |
| Temps de chargement initial (`1440 × 900`) | **6,81 s** | **2,56 s** | **−62,4 %** |
| Hauteur de page d'accueil (`1440 × 900`) | **14 571 px** | **2 306 px** | **−84,2 %** |
| Graphiques visibles au-dessus de la ligne (`1440 × 900`) | **0** | **2 graphiques** (+ 5 KPIs sur 1 ligne) | Vue exécutive immédiate |
| Pages actives sans erreur Streamlit | 1 page monolithique | **13 / 13 pages (0 erreur)** | Navigation directe par domaine |
| Débordement des onglets statistiques (`1440 px`) | Coupure à l'onglet 6/10 | **0 débordement** (5 pôles × 2 onglets) | Exécution paresseuse par pôle |
| Tablette (`768 × 900`) largeur utile | 458 px (sidebar figée) | **757 px** (repli auto `initial_sidebar_state="auto"`) | **+65 % de largeur utile** |
| Mobile (`390 × 844`) débordement horizontal | Clips internes, 22 600 px | **0 débordement horizontal**, **3 808 px** | **−83,1 % de scroll** |

## 5. Limites inévitables de Streamlit documentées

- **Troncature d'en-tête de groupe `st.navigation`** : les libellés de section très longs dans la barre latérale fixe (~300 px) peuvent être légèrement ellipsés par le composant natif BaseWeb selon la largeur du navigateur.
- **Rechargement serveur sur changement de filtre** : Streamlit réexécute le script de la page active lors d'une interaction widget (mitigé par `@st.cache_data` sur le chargement CSV, les couches SIG, l'audit statistique et l'exécution paresseuse par page et par pôle statistique).

