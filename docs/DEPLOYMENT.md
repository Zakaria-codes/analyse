# Guide de Déploiement — Mobility Insights Casablanca–Settat

## 1. Déploiement local (Windows PowerShell / Linux / macOS)

### Prérequis
- Python **3.11** ou **3.12**
- `pip` à jour

### Procédure Windows PowerShell
```powershell
git clone https://github.com/Zakaria-codes/analyse.git
cd analyse
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m streamlit run app.py
```

### Procédure Linux / macOS
```bash
git clone https://github.com/Zakaria-codes/analyse.git
cd analyse
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run app.py
```

L'application démarre sur `http://localhost:8501`.

---

## 2. Déploiement conteneurisé (Docker)

Le dépôt inclut un `Dockerfile` de production (image `python:3.12-slim`, utilisateur non-root `appuser`, `HEALTHCHECK` intégré sur `/_stcore/health`, inclusion de `mobilite_casa_settat_final.csv` et des 12 couches `data/geographic/`) et un `.dockerignore` excluant tests, rapports et fichiers temporaires.

```bash
# Construction de l'image
docker build -t mobility-insights-casa:1.0.0 .

# Lancement du conteneur
docker run --rm -p 8501:8501 --name mobility-insights mobility-insights-casa:1.0.0
```

> **Note de vérification hôte** : `Docker version 29.9.2` est détecté sur le poste de développement ; aucun déploiement public ni registre distant n'a été poussé sans autorisation explicite.

---

## 3. Déploiement sur Streamlit Community Cloud

1. Pousser la branche validée sur GitHub (`https://github.com/Zakaria-codes/analyse`).
2. Ouvrir [share.streamlit.io](https://share.streamlit.io) et cliquer sur **New app**.
3. Configurer :
   - **Repository** : `Zakaria-codes/analyse`
   - **Branch** : `main` (après validation et fusion de la release)
   - **Main file path** : `app.py`
   - **Python version** : `3.12`
4. `requirements.txt` contient l'ensemble des dépendances obligatoires (`streamlit`, `pandas`, `numpy`, `scipy`, `statsmodels`, `scikit-learn`, `plotly`, `folium`, `streamlit-folium`, `geopandas`, `shapely`, `pyproj`, `branca`, `requests`, `pytest`).
5. Aucune clé API ni secret externe n'est requis pour le fonctionnement complet de la plateforme (les données CSV et GeoJSON sont embarquées localement).

---

## 4. Intégration continue (GitHub Actions)

Le workflow `.github/workflows/ci.yml` s'exécute automatiquement sur chaque `push` et `pull_request` (matrice Python 3.11 et 3.12) :
1. Vérification de la syntaxe AST de l'ensemble des fichiers Python.
2. Contrôle d'intégrité du CSV (`6 724 × 48`, 0 doublon).
3. Exécution complète de la suite `pytest` avec couverture (`--cov=src --cov=ui`).
4. Smoke test d'importation (14 pages, 12 couches SIG, audit prédictif).
