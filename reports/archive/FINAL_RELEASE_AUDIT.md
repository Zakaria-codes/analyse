> **Archive historique (v1.1.0 / 2026-12-15)** — Instantané figé. Pour l'état actuel vérifié des tests et de la couverture, consulter le [README.md](../../README.md) et la CI GitHub Actions.

# Audit Final de Publication — Mobility Insights Casablanca–Settat v1.1.0 (Instantané historique archivé)

> [!WARNING]
> **INSTANTANÉ HISTORIQUE ARCHIVÉ (`AUD-066`) — REMPLACÉ PAR `RAPPORT_CORRECTIONS.md` ET `CORRECTION_STATUS.csv`.**  
> Ce document reflète l'évaluation historique datée du `2026-12-15` sur la révision v1.1.0 initiale. Un audit indépendant ultérieur (66 constats `AUD-001` à `AUD-066`) a mis en évidence des écarts non couverts par cette grille initiale (dont 5 P0 et le socle minimal Streamlit 1.36.0). Ne pas utiliser ce document seul comme attestation de mise en production ; se référer à [`RAPPORT_CORRECTIONS.md`](./RAPPORT_CORRECTIONS.md) et [`CORRECTION_STATUS.csv`](../../CORRECTION_STATUS.csv).

> **Date d'audit initial :** 2026-12-15 · **Branche initiale :** `feature/final-consolidated-release`  
> **Verdict historique (obsolète) :** PRÊT POUR VALIDATION UTILISATEUR & PUBLICATION v1.1.0 (révisé par l'audit ultérieur `AUD-001`–`AUD-066`).

---

## Grille complète d'acceptation (24 critères — Phase 19)

| # | Critère d'acceptation | Statut | Preuve vérifiée |
| --- | --- | --- | --- |
| 1 | Un seul jeu de données de production faisant foi (`mobilite_casa_settat_final.csv`) | **PASSED** | CSV candidat temporaire supprimé (`git rm`), `load_candidate_dataset` supprimé, SHA-256 `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706`. |
| 2 | 6 724 clés d'observation uniques préservées | **PASSED** | `shape = (6724, 48)`, `0` doublon exact, `0` doublon `(Date, Segment, Zone)`. |
| 3 | 48 colonnes exactes (noms, ordre, types) préservées | **PASSED** | Vérifié dans `tests/test_reconstruction.py::test_schema_and_observation_keys_intact`. |
| 4 | Observations officielles vérifiées strictement inchangées | **PASSED** | `462 / 462` lignes (`420 Reelle_Officielle` + `42 Calculee_Donnees_Reelles`) bit-à-bit identiques à l'archive v1.0.0 (`319a5149...`). |
| 5 | Modifications de reconstruction scientifiquement justifiées | **PASSED** | Consolidation sélective : 5 groupes directement validés/réconciliés acceptés (`3 799` cellules primaires) ; 4 transferts non validés (`Tramway 2013–2024`, `A3–A31`, `ADM`, `ONCF National`, `209` saturations) rejetés. |
| 6 | Provenance précise au niveau ligne et indicateur | **PASSED** | `data/reconstruction/reconstruction_metadata.csv` (`15 929` cellules, 0 doublon) + `reconstruction_change_log.csv` (`3 799` lignes). |
| 7 | KPI dépendants recalculés sans incohérence | **PASSED** | `Usagers_Jour` (248), `Indice_Base100` (91), `Variation_Mensuelle_Pct` (2 019), `Variation_Annuelle_Pct` (1 961) synchronisés ; `0` `Inf`, `0` division par zéro. |
| 8 | Réconciliation historique (annuelle, géographique, TCSP) | **PASSED** | `Securite_Routiere` : `0` somme non entière (vs 91), écart géo `0,0` (vs `0,4`) ; TCSP 2025 : écart mensuel `0,0` (vs `520`). |
| 9 | Aucune valeur physique invalide | **PASSED** | `0` décimale sur comptage entier (vs `1 490`), `0` négatif, `0` hors bornes `%`, `0` violation pré-ouverture. |
| 10 | Aucune revendication d'authenticité infondée | **PASSED** | Taux d'authenticité strictement inchangé à **6,87 %** avant et après consolidation ; limitation de 93,13 % affichée partout. |
| 11 | Exactement 14 pages fonctionnelles en 5 catégories | **PASSED** | Pages `01` à `14` vérifiées en navigateur réel (`0` exception Streamlit, `0` page vide/future). |
| 12 | Analyse statistique validée sur le dataset consolidé | **PASSED** | 5 pôles fonctionnels, `29` tests statistiques réussis, sensibilité documentée (`Accidents vs Décès` : `r = +0,824 → -0,256`). |
| 13 | Analyse prédictive validée sans détérioration | **PASSED** | `IPC Casa` `0,901`, `Tramway` `2,798 → 1,488`, `A3–A31` `IC95 8,3 % → 91,7 %`, `Bus` `1,107 → 0,235`, backtesting aligné décembre. |
| 14 | Module SIG validé (12 couches, 9 provinces, licences) | **PASSED** | `10/10` tests SIG réussis + carte Folium interactive vérifiée sur Page 02 (`1440×900`). |
| 15 | Exports CSV fonctionnels (données + métadonnées support) | **PASSED** | Vérifiés sur Page 12 (`mobilite_casa_settat_final_filtre.csv` + 3 fichiers de traçabilité). |
| 16 | Cohérence UI/UX & responsive design (5 résolutions) | **PASSED** | `0` débordement horizontal sur `1920×1080`, `1440×900`, `1366×768`, `768×1024`, `390×844` ; design system `#132F3E`/`#0F766E`/`#C97A1D` uniforme. |
| 17 | Suite de tests automatisés exécutée | **PASSED** | `67 passed, 0 failed, 0 skipped` (`12,15 s`). |
| 18 | Problèmes critiques et majeurs résolus | **PASSED** | `0` bug critique/majeur ouvert ; `0` référence obsolète au candidat dans `app.py`/`pages/`/`ui/`. |
| 19 | Dépendances vérifiées (`requirements.txt`) | **PASSED** | `streamlit>=1.36.0` (support `st.navigation`/`st.Page`) et 14 autres dépendances vérifiées et compatibles Windows/Linux. |
| 20 | Configuration GitHub Actions vérifiée | **PARTIALLY VERIFIED** | Workflow `.github/workflows/ci.yml` inspecté et enrichi (SHA-256 consolidé + absence candidat + pytest-cov sur Python 3.11/3.12) ; exécution distante non déclenchée avant `push` autorisé (`NOT VERIFIED` sur runner GitHub distant). |
| 21 | Documentation technique & README à jour | **PASSED** | `README.md`, `docs/*`, `reports/*`, `CHANGELOG.md`, `RELEASE_NOTES_v1.1.0.md` alignés sur la v1.1.0 unique. |
| 22 | Rapport académique français (25 sections) & plan de soutenance | **PASSED** | `docs/ACADEMIC_REPORT.md` (25 chapitres) et `docs/PRESENTATION_OUTLINE.md` mis à jour avec résultats et captures réels. |
| 23 | Prêt pour déploiement natif Streamlit Community Cloud | **PASSED** | Entrée `app.py`, chemins relatifs, `12,61 Mo` d'assets, `86,7 Mo` pic RAM, aucun secret requis. |
| 24 | Exclusion stricte de Docker / conteneurs | **PASSED** | `0` fichier Dockerfile / docker-compose / .dockerignore / Kubernetes dans le dépôt. |
