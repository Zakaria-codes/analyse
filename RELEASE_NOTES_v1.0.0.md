# Release Notes — Mobility Insights Casablanca–Settat `v1.0.0` (Release Candidate)

**Branche** : `feature/final-project-release`
**Statut** : Prêt pour validation finale, fusion vers `main` et tag `v1.0.0` (après autorisation explicite).

---

## Points forts de la version `v1.0.0`

1. **Plateforme multipage complète de 14 pages (`01` à `14`)** : navigation structurée en 5 catégories métier, fil d'Ariane uniforme, zéro page vide ni lien mort.
2. **Performance & Ergonomie validées** : temps de rendu initial réduit de `6,81 s` à `2,56 s` (−62,4 %), hauteur d'accueil réduite de `14 571 px` à `2 306 px` (−84,2 %), 0 débordement horizontal sur `1920`, `1440`, `1366`, `768` et `390 px`.
3. **Rigueur scientifique & transparence** :
   - Dataset original `mobilite_casa_settat_final.csv` (`6 724 × 48`) conservé intact.
   - Transparence intégrale sur la part non directe (**93,13 %** mixte/interpolée/estimée vs **6,87 %** officielle directe).
   - 12 couches SIG OpenStreetMap vérifiées (WGS84 / UTM 29N) avec filtrage par date d'ouverture.
   - 5 pôles statistiques (10 modules) + 10 modèles de prévision chronologique évalués par Train/Validation/Backtesting/Test intact avec calibration d'incertitude strictement pré-test.
4. **Industrialisation & Qualité** :
   - **55 / 55 tests Pytest réussis** (0 échec, 0 warning).
   - Workflow CI GitHub Actions Python natif (`.github/workflows/ci.yml`, Python 3.11 & 3.12).
   - Prêt pour déploiement natif sur **Streamlit Community Cloud** (empreinte mémoire pic `20,1 Mo`, assets `3,73 Mo`, aucun secret externe).
   - Documentation technique complète, rapport académique (21 sections) et plan de soutenance.

## Limites connues & points de vigilance

- **Fiabilité des données historiques** : 93,13 % des lignes mensuelles sont reconstruites ou interpolées ; les prévisions et tests statistiques doivent être interprétés comme indicatifs sur ces segments.
- **Compatibilité Windows Application Control** : lorsque certains binaires Cython tiers (`_stl.pyd`, `_conventional.pyd`, `scikit-learn`, `xgboost`) sont bloqués par l'OS, les moteurs exacts en NumPy/SciPy prennent le relais automatiquement sous leur dénomination exacte (`GBDT régularisé L2`).
- **Déploiement Cloud** : prêt pour connexion directe sur Streamlit Community Cloud (`app.py`, `requirements.txt`, `.streamlit/config.toml`) ; aucun déploiement public effectué sans votre autorisation explicite.
