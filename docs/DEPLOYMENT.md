# Guide d'Installation et de Déploiement — Mobility Insights Casablanca–Settat

Application **100 % Python natif & Streamlit**, légère, portable et déployable directement depuis GitHub sur **Streamlit Community Cloud** sans aucune infrastructure supplémentaire.

---

## 1. Installation et exécution locale

### Prérequis
- Python **3.11** ou **3.12**
- `pip` à jour

### Windows (PowerShell)
```powershell
git clone https://github.com/Zakaria-codes/analyse.git
cd analyse
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m streamlit run app.py
```

### Linux / macOS
```bash
git clone https://github.com/Zakaria-codes/analyse.git
cd analyse
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run app.py
```

L'application est accessible localement sur `http://localhost:8501`.

---

## 2. Déploiement sur Streamlit Community Cloud

1. Pousser la branche validée sur GitHub : `https://github.com/Zakaria-codes/analyse`.
2. Se connecter à [share.streamlit.io](https://share.streamlit.io) et cliquer sur **Create app** / **New app**.
3. Renseigner les paramètres suivants :
   - **Repository** : `Zakaria-codes/analyse`
   - **Branch** : `main` (après validation et fusion)
   - **Main file path** : `app.py`
   - **Python version** : `3.12`
4. Déployer. Streamlit Community Cloud installe automatiquement `requirements.txt` et applique `.streamlit/config.toml`.

### Vérification de compatibilité Cloud
- **Chemins relatifs portables** : tous les chemins utilisent `pathlib.Path(__file__).resolve()` (compatibles Windows et Linux, zéro chemin local codé en dur).
- **Données embarquées** : `mobilite_casa_settat_final.csv` (brut en lecture seule), `data/derived/` (couche analytique dérivée v1.2.0 réversible et journalisée), `data/reconstruction/` et les 12 couches `data/geographic/*.geojson` sont inclus directement dans le dépôt (aucun appel API de données au runtime ; seules les tuiles de fond de carte OSM/CartoDB font appel au réseau client avec repli tabulaire local).
- **Gestion mémoire, quota d'upload & cache** : les caches coûteux (`pages/forecasting.py`, `src/statistical_dashboard.py`, `src/section_09_territorial.py`) utilisent des empreintes de contenu SHA-256 (`AUD-046`), `max_entries` bornés et un chargement paresseux des audits lourds (catalogue 13 cibles et prévisions de référence en mode opt-in — `AUD-052`, `AUD-053`). `.streamlit/config.toml` borne `maxUploadSize = 15` Mo en cohérence avec `pages/about.py` (`AUD-058`).
- **Compatibilité plancher / déployé** : `ui/chart_theme.py` adapte automatiquement les signatures de largeur (`width="stretch"` vs `use_container_width=True`) afin de garantir l'absence de `TypeError` depuis `streamlit==1.36.0` jusqu'à `streamlit 1.68+` (`AUD-005`).
- **Secrets** : aucun secret ni clé API n'est requis ; `.streamlit/secrets.toml` et `.env` sont exclus par `.gitignore`.

---

## 3. Tests automatisés & Intégration Continue (GitHub Actions)

### Exécution locale des tests
```bash
python -m pytest tests/ -v
```

### Pipeline CI natif Python (`.github/workflows/ci.yml`)
Exécuté automatiquement sur chaque `push` et `pull_request` (Ubuntu + Python 3.11 & 3.12) :
1. Installation de `requirements.txt` + `requirements-dev.txt`.
2. Vérification statique `ruff` (`E9,F63,F7,F82,F841,F401`) et AST de tous les fichiers Python.
3. Contrôle d'intégrité SHA-256 LF-canonique du dataset brut (`6 724 × 48`, 0 doublon) et de la couche dérivée `data/derived/`.
4. Exécution de la suite complète `pytest` (**155 passed, 0 failed, 0 skipped**, **71 %** de couverture combinée `src/ui/pages`, incluant les 15 contrôles indépendants d'audit et les 14 tests `AppTest` multi-pages) avec `--cov=src --cov=ui --cov=pages --cov-fail-under=50`.
5. Smoke test d'importation (14 pages, 12 couches SIG, `scripts/extract_from_geofabrik.py --dry-run`).

---

## 4. Dépannage (Troubleshooting)

- **Commande `streamlit` bloquée sur Windows** : utiliser systématiquement `python -m streamlit run app.py` et `python -m pytest tests/ -v`.
- **Politique Windows Application Control sur certaines DLL Cython** : les moteurs statistiques et prédictifs basculent automatiquement sur des implémentations mathématiques exactes NumPy/SciPy (sans impact fonctionnel).
- **Port `8501` déjà occupé** : lancer `python -m streamlit run app.py --server.port 8502`.
- **Cache périmé après mise à jour locale** : appuyer sur la touche `C` dans Streamlit ou utiliser le menu *Clear cache*.
