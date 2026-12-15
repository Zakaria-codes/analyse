# Release Notes — Mobility Insights Casablanca–Settat `v1.1.0`

**Date :** 2026-12-15  
**Branche :** `feature/final-consolidated-release` (candidat de publication v1.1.0, prêt pour fusion sur `main`)

---

## Synthèse de la version `v1.1.0`

La version `v1.1.0` finalise la plateforme **Mobility Insights — Casablanca–Settat** autour d'**un jeu de données de production unique consolidé** (`mobilite_casa_settat_final.csv`), issu d'un audit forensique complet, d'un banc de **106 expériences empiriques sur données officielles** et d'une **consolidation sélective rigoureuse**.

### Points clés

1. **Jeu de données unique consolidé (`mobilite_casa_settat_final.csv`)** :
   - Dimensions strictement préservées : `6 724 lignes × 48 colonnes` (`0` doublon, `0` valeur infinie).
   - Empreinte SHA-256 archivée v1.0.0 : `319a51493e65956644e8a98e065da75d8efdc348588f48228b879bac3202ca46`.
   - Empreinte SHA-256 consolidée v1.1.0 : `af24a1f1e5bcd97c3cb699017d8cb8118a42811c4a5f897a85e6e6fb2ed33706`.
   - **462 / 462 observations officielles préservées bit-à-bit** — taux d'authenticité strictement inchangé à **6,87 %**.
   - **3 799 modifications primaires acceptées** (validation directe sur séries officielles ou réconciliation comptable exacte) + **4 071 KPI dépendants synchronisés** (`Usagers_Jour`, `Indice_Base100`, `Variation_Mensuelle_Pct`, `Variation_Annuelle_Pct`).
   - **Rejet explicite** des transferts non validés (`Tramway 2013–2024`, `Autoroute_A3_A31`, `ADM`, `ONCF National`, et `209` modifications de `Taux_Saturation_Pct`).
   - **0 violation physique ou comptable** : `1 490 → 0` comptages décimaux interdits, `91 → 0` sommes annuelles non entières, `0,40 → 0,00` écart régional sécurité routière, `520 → 0` voyageurs d'écart mensuel TCSP 2025.

2. **Architecture à jeu de données unique (14 pages)** :
   - Suppression du CSV candidat temporaire de l'arbre de production (`data/reconstruction/mobilite_casa_settat_candidate.csv`, préservé dans l'historique Git) et de tous les sélecteurs temporaires Original/Candidat dans les pages `08`, `09` et `12`.
   - Conservation des 3 fichiers de support documentaire et de traçabilité (`reconstruction_metadata.csv` : `15 929` cellules ; `reconstruction_validation_results.csv` : `106` tests ; `reconstruction_change_log.csv` : `3 799` modifications).

3. **Fiabilité statistique et prédictive renforcée** :
   - Élimination de la corrélation artificielle `Accidents vs Décès` (`r = +0,824 → -0,256`).
   - Backtesting rolling-origin aligné sur fin d'année civile (décembre) pour les séries reconstruites, calibration hybride pré-test et parcimonie renforcée : `Tramway` `MASE 2,798 → 1,488` (`IC 95 % : 66,7 % → 100 %`), `A3–A31` `IC 95 % : 8,3 % → 91,7 %`, `Bus` `MASE 1,107 → 0,235`, `IPC Transport (100 % officiel)` inchangé (`0,901`).

4. **Validation QA & déploiement natif sans Docker** :
   - **67 / 67 tests Pytest réussis** (`12,15 s`).
   - **14 / 14 pages** et **5 / 5 résolutions** validées en navigateur réel (`0` exception, `0` erreur console, `0` débordement horizontal).
   - Empreinte Cloud légère (`86,7 Mo` pic mémoire Python, `12,61 Mo` d'assets totaux, `0` fichier Docker).
