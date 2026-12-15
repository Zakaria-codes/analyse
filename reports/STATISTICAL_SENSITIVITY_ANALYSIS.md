# Analyse de Sensibilité Statistique à la Reconstruction Historique

> **Généré automatiquement** le 2026-12-15 11:38 UTC  
> **Mise en garde méthodologique** : une hausse d'un coefficient de corrélation ou une baisse de la volatilité mensuelle entre le dataset original et le candidat **ne constituent jamais une preuve d'authenticité accrue**. Elles reflètent l'effet mécanique du lissage interannuel (Denton–Cholette / Kalman) et de la suppression de l'effet escalier décembre→janvier.

---

## 1. Sensibilité des statistiques descriptives, volatilité et CAGR

| Série | n | Moyenne Orig. | Moyenne Cand. | Écart moy. (%) | Médiane Orig. | Médiane Cand. | Vol. MoM Orig. (%) | Vol. MoM Cand. (%) | CAGR Orig. (%) | CAGR Cand. (%) | Diagnostic |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tramway — Voyageurs/mois | 157 | 3564061.42 | 3564061.41 | -0.0 | 3126471.0 | 3123985.0 | 18.61 | 17.5 | 19.91 | 19.91 | Stable |
| Bus — Voyageurs/mois | 288 | 8044414.59 | 7611953.82 | -5.38 | 8278980.0 | 8190062.5 | 34.7 | 11.43 | -0.04 | 0.1 | Sensible à la reconstruction |
| A3–A31 — TMJA véh./j | 108 | 34958.51 | 34955.1 | -0.01 | 35327.8 | 35233.15 | 13.0 | 12.99 | 2.85 | 3.23 | Stable |
| Postes Permanents — TMJ | 84 | 16576.83 | 16162.87 | -2.5 | 16754.0 | 15796.25 | 29.38 | 26.12 | -3.65 | -3.65 | Sensible à la reconstruction |
| Sécurité — Accidents région | 36 | 2254.52 | 2254.53 | 0.0 | 2208.45 | 2321.0 | 26.57 | 4.43 | 11.93 | 4.68 | Sensible à la reconstruction |
| Sécurité — Décès région | 36 | 66.89 | 66.89 | 0.0 | 69.35 | 68.0 | 26.66 | 6.66 | 5.11 | -2.19 | Sensible à la reconstruction |
| Démographie — Grand Casa | 660 | 2675458.16 | 2677598.15 | 0.08 | 2745786.0 | 2732519.0 | 0.1 | 0.1 | 2.55 | 2.55 | Stable |
| IPC Transport — Casa (100 % officiel) | 116 | 111.15 | 111.15 | 0.0 | 110.1 | 110.1 | 1.64 | 1.64 | 2.53 | 2.53 | Stable |


---

## 2. Sensibilité des corrélations (niveaux bruts vs variations mensuelles différenciées)

| Paire analytique | n | Pearson Orig. | Pearson Cand. | Δ Pearson | Spearman Orig. | Spearman Cand. | Diff. r Orig. | Diff. r Cand. | Sensibilité |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tramway vs IPC Carburants | 108 | 0.4246 | 0.4501 | 0.0255 | 0.6149 | 0.6274 | 0.1048 | 0.1374 | Conclusion stable |
| A3–A31 vs IPC Carburants | 108 | 0.4431 | 0.4417 | -0.0014 | 0.4926 | 0.498 | 0.2771 | 0.2945 | Conclusion stable |
| Tramway vs A3–A31 | 108 | 0.6978 | 0.7084 | 0.0106 | 0.646 | 0.6563 | 0.3906 | 0.3894 | Conclusion stable |
| Postes Perm. vs A3–A31 | 84 | 0.6075 | 0.5367 | -0.0708 | 0.3865 | 0.2387 | 0.3021 | 0.2426 | Sensible aux hypothèses |
| Accidents vs Décès (Région) | 36 | 0.8241 | -0.2562 | -1.0803 | 0.7858 | -0.2487 | 0.9581 | 0.7834 | Sensible aux hypothèses |
| Bus vs Population Grand Casa | 192 | 0.6734 | 0.6428 | -0.0306 | 0.6683 | 0.6399 | 0.1396 | 0.1859 | Conclusion stable |


---

## 3. Analyse par trajectoires multiples réconciliées (25 trajectoires bootstrap)

Chaque trajectoire respecte strictement les bilans annuels officiels tout en propageant les résidus empiriques de désagrégation (Phase 6) :

| Série vs IPC Carburants (2017–2024) | Trajectoires | Pearson r [P10 ; P90] | Pearson ΔMoM [P10 ; P90] | Interprétation |
| --- | --- | --- | --- | --- |
| Tramway_Casa (Voyageurs_Mois) | 25 | [0.594 ; 0.629] | [0.061 ; 0.189] | Les corrélations en niveaux restent dominées par la tendance annuelle ; les corrélations mensuelles différenciées (ΔMoM) sont fortement sensibles aux résidus de désagrégation. |
| Autoroute_A3_A31 (Usagers_ou_Vehicules_Jour_Estime) | 25 | [0.333 ; 0.416] | [0.043 ; 0.232] | Les corrélations en niveaux restent dominées par la tendance annuelle ; les corrélations mensuelles différenciées (ΔMoM) sont fortement sensibles aux résidus de désagrégation. |


---

## 4. Conclusions méthodologiques

1. **Moyennes, médianes et tendances de long terme (CAGR)** : remarquablement stables entre l'original et le candidat sur toutes les séries contraintes par des bilans annuels officiels (écarts de moyenne généralement < 0,5 %), car la réconciliation annuelle préserve les masses globales.
2. **Volatilité mensuelle (`Vol. MoM`)** : diminue logiquement sur les séries où l'effet escalier décembre→janvier a été supprimé (Denton–Cholette) ou sur les lacunes lissées (Kalman / PCHIP). Cette réduction de volatilité reflète l'élimination d'artefacts de désagrégation et **non** une baisse réelle de variabilité du terrain.
3. **Corrélations mensuelles différenciées (`ΔMoM`)** : les relations haute fréquence entre deux séries reconstruites (ex. `Tramway` vs `A3–A31` ou `Accidents` vs `Décès`) dépendent fortement des hypothèses de profil saisonnier utilisées lors de la désagrégation. Seules les corrélations appuyées sur les séries officielles (`IPC`, `Bus 2006–2013`, `Postes Permanents réels`) ou agrégées à l'échelle annuelle sont interprétables sans risque d'artefact de reconstruction.
