# Méthodologie de Reconstruction Historique, Validation Empirique et Traçabilité Scientifique (`v1.2.0`)

**Jeu de données brut immuable :** `mobilite_casa_settat_final.csv` (`6 724 × 48`, SHA-256 LF `77b59f0d9a7b8a2c3606ea8cb1f095b7211a2c0102c65cd2eb8d0dfbe6053e7c`)  
**Couche analytique dérivée réversible :** `src/derived_layer.py` / `data/derived/mobilite_casa_settat_analytique.csv.gz` (`515` taux d'urbanisation recalculés, `0` ligne officielle modifiée)

---

## 1. Problématique & principe d'honnêteté scientifique

Sur les **6 724 observations** mensuelles (`1960–2026`), seules **462 lignes (6,87 %)** sont étiquetées directes (`420`, dont **49 zéros structurels pré-ouverture**) ou calculées sur comptages réels (`42`). Les **6 262 lignes restantes (93,13 %)** proviennent de désagrégations annuelles (`3 252`), d'interpolations (`2 856`) ou de modèles (`154`).

**Principe absolu :** aucune méthode mathématique de reconstruction ne transforme une estimation en observation officielle ni ne remplace le fichier brut `mobilite_casa_settat_final.csv`. Le pipeline produit une couche analytique distincte et réversible, testée en dossier isolé (`tests/test_reconstruction_pipeline_full.py`).

---

## 2. Vérification indépendante du pipeline isolé (`seed = 42`)

La ré-exécution complète du pipeline `run_reconstruction_pipeline(mode="full", seed=42)` en répertoire isolé (sans toucher au CSV brut) confirme à l'identique :
- **112 expériences de validation empirique** reproduites (100 % conformes à `data/reconstruction/reconstruction_validation_results.csv`) ;
- **828 cellules** proposées à la modification dans le candidat isolé ;
- **15 929 entrées** de métadonnées cellulaires générées ;
- **462 / 462 observations officielles protégées bit-à-bit** (`authenticity = 6,8709 %`, `passed = True`) ;
- **Contrôles physiques 100 % conformes** (`0` comptage décimal interdit, `0` négatif, `0` écart TCSP, `0` écart sécurité routière) ;
- **Calibration d'incertitude** : **`2 847 / 13 894` cellules reconstruites (`20,49 %`)** du candidat isolé disposent d'intervalles à 80 % empiriquement calibrés (Moving-Block Bootstrap $b = 3$ ou écart-type a posteriori Kalman RTS) ; les `11 047` autres portent explicitement la mention **`Indisponible (non calibrable)`** (aucun pourcentage arbitraire ±10/±20 % n'est assigné).

---

## 3. Synthèse des 112 expériences empiriques par famille

| Famille (Banc officiel) | Expérience | Méthode de référence | Méthode retenue | sMAPE réf. → retenue | Gain relatif |
| --- | --- | --- | --- | --- | --- |
| **Demande TC (`Bus_Casa`, 72 mois)** | Lacunes (1m, 3m, 6m, 12m) | Linéaire (8,54 %) / PCHIP (9,16 %) | **Kalman RTS saisonnier** | 8,54 % → **5,39 %** | **+37,0 %** |
| **Trafic routier (`Postes Permanents`, 42 mois)** | Désagrégation TMJA (24 mois) | Pro-rata OOS (17,42 %) | **Denton–Cholette neutre** | 17,42 % → **11,13 %** | **+36,1 %** |
| **Trafic routier (`Postes Permanents`)** | Lacunes (1m, 3m, 6m) | Saisonnier (11,08 %) / Linéaire (7,17 %) | **PCHIP** | 7,17 % → **6,95 %** | **+3,0 %** |
| **Sécurité routière (`Grand Casa`, 36 mois)** | Désagrégation Accidents & Décès | Pro-rata 2007 (23,10 %) | **Denton–Cholette neutre + Hamilton** | 23,10 % → **16,76 %** | **+27,4 %** |
| **Sécurité routière (`Grand Casa`)** | Lacunes (1m, 3m, 6m) | Linéaire (26,46 %) | **Kalman RTS non saisonnier + entier** | 26,46 % → **25,45 %** | **+3,8 %** |
| **Démographie (`RGPH`, 10 holdouts intérieurs)** | Leave-One-Interior-Census-Out | PCHIP (sMAPE 11,97 % / MAPE 11,82 %) | **Linéaire** (sMAPE 9,08 %) / **Log-linéaire** (MAPE 9,73 %) | sMAPE 11,97 % → **9,08 %** | **+24,2 %** |
| **Indices économiques (`IPC Transport Casa`, n=116)** | Désagrégation (aux = `IPC_Carburants`) | Pro-rata (1,71 %) | **Chow–Lin** *(non appliqué : IPC déjà direct)* | 1,71 % → **0,61 %** | **+64,3 %** |

---

## 4. Analyse démographique détaillée par territoire (RGPH 1960–2024)

Les 10 tests *leave-one-interior-census-out* sur les 4 territoires multi-recensements confirment que **le classement dépend de la métrique (MAPE vs sMAPE) et du rythme de croissance périurbaine** :
- **Moyenne globale (10 holdouts)** : **Log-linéaire** obtient le plus faible **MAPE (`9,73 %`)** devant Linéaire (`10,11 %`), Log-PCHIP (`11,45 %`) et PCHIP (`11,82 %`), tandis que **Linéaire** obtient le plus faible **sMAPE (`9,08 %`)** devant Log-linéaire (`9,97 %`), Log-PCHIP (`11,33 %`) et PCHIP (`11,97 %`).
- **Par territoire** (détail complet dans [VALIDATION_SCIENTIFIQUE.md](../reports/validation/VALIDATION_SCIENTIFIQUE.md)) :
  - *Grand Casablanca* : Log-PCHIP (`MAPE 1,78 %`) et Linéaire (`2,19 %`) ;
  - *Préfecture de Mohammedia* : Log-linéaire (`0,32 %`) et Log-PCHIP (`0,34 %`) ;
  - *Province de Médiouna* (croissance périurbaine rapide) : Log-linéaire (`17,36 %`) vs PCHIP (`23,92 %`) ;
  - *Province de Nouaceur* (forte accélération post-1994) : Log-linéaire (`23,01 %`) et Linéaire (`23,22 %`, sMAPE `20,74 %`) vs PCHIP (`29,67 %`).

Aucune méthode unique n'est imposée à toutes les familles : chaque choix dépend du banc de validation propre à la famille et des contraintes physiques (entièreté, non-négativité, conservation des bilans annuels et des ancrages RGPH).

---

## 5. Reproductibilité hors-ligne

```bash
python scripts/run_reconstruction_pipeline.py --full
python -m pytest tests/test_reconstruction.py tests/test_reconstruction_pipeline_full.py -v
```
