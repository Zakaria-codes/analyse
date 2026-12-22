# Guide d'Installation et de Déploiement — Mobility Insights Casablanca–Settat (`v1.2.0`)

Application **100 % Python natif & Streamlit**, sans Docker, portable et déployable directement depuis GitHub sur **Streamlit Community Cloud**.

---

## 1. Installation et exécution locale

### Prérequis
- Python **3.11** ou **3.12** (`requires-python = ">=3.11,<3.13"` dans `pyproject.toml`)
- `pip` à jour

### Windows (PowerShell)
```powershell
git clone https://github.com/Zakaria-codes/analyse.git
cd analyse
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Option reproductible figée (Python 3.12 vérifié) :
# pip install -r requirements.txt -c constraints-py312.txt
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
2. Se connecter à [share.streamlit.io](https://share.streamlit.io) et cliquer sur **Create app**.
3. Renseigner les paramètres suivants :
   - **Repository** : `Zakaria-codes/analyse`
   - **Branch** : `main`
   - **Main file path** : `app.py`
   - **Python version** : `3.12`
4. Déployer. Streamlit Community Cloud installe automatiquement `requirements.txt` et applique `.streamlit/config.toml`.

### Vérification de compatibilité Cloud & mode hors ligne
- **Chemins relatifs portables** : tous les chemins utilisent `pathlib.Path(__file__).resolve()` (compatibles Windows et Linux).
- **Données embarquées** : `mobilite_casa_settat_final.csv` (brut en lecture seule), `data/derived/` (`.csv.gz`), `data/reconstruction/` (`.csv.gz` + `.csv`), `SOURCE_REGISTER.csv`, `SOURCE_EVIDENCE_REGISTER.csv` et les 12 couches `data/geographic/*.geojson` sont inclus dans le dépôt.
- **Mode SIG hors ligne** : si les tuiles externes (Esri / OSM) sont indisponibles, la carte Folium affiche un bandeau d'avertissement gracieux (`tileerror`), et le mode **« Fond vectoriel local (hors ligne) »** bascule sur une carte vectorielle Plotly 100 % locale sans aucune requête réseau externe.
- **Gestion mémoire & performances** : caches `@st.cache_data` empreintés SHA-256 à `max_entries` bornés, chargement paresseux des 4 modules de la Page `06` (**2 graphiques Plotly** au 1er rendu au lieu de 16), pic RSS mesuré compatible avec les limites Community Cloud.
- **Compatibilité Streamlit** : `ui/chart_theme.py` s'adapte de `streamlit==1.36.0` jusqu'à `streamlit 1.69+`.
- **Secrets** : aucun secret ni clé API n'est requis ; `.streamlit/secrets.toml` et `.env` sont exclus par `.gitignore`.

---

## 3. Tests automatisés & Intégration Continue (GitHub Actions)

### Exécution locale complète
```bash
python -m ruff check .
python -m pip check
python -m pytest tests/ -v --cov=src --cov=ui --cov=pages --cov-report=term-missing
```

### Pipeline CI natif Python (`.github/workflows/ci.yml`)
Exécuté automatiquement sur chaque `push` et `pull_request` (Ubuntu + matrice Python **3.11** & **3.12**) :
1. Installation de `requirements.txt` + `requirements-dev.txt` et vérification `python -m pip check`.
2. Vérification statique complète `python -m ruff check .` (alignée sur `pyproject.toml` : `E9,F63,F7,F82,F841,F401,B023`) et compilation AST de tous les modules Python.
3. Contrôle d'intégrité SHA-256 LF-canonique du dataset brut (`77b59f0d...`, `6 724 × 48`, 0 doublon) et de la couche dérivée `data/derived/`.
4. Exécution complète `pytest` (**202 passed, 0 failed, 0 skipped**, couverture combinée **88,27 %**) avec `--cov=src --cov=ui --cov=pages --cov-fail-under=70`.
5. Smoke test complet : contrôle des **8 pages uniques / 4 catégories / 1 page par défaut / 8 scripts existants**, invariant `Busway + 2021 == 0 réseau en service`, exécution réelle `AppTest.from_file("app.py")`, 12 couches SIG et `scripts/extract_from_geofabrik.py --dry-run`.

---

## 4. Dépannage

- **Windows PowerShell** : utiliser `python -m streamlit run app.py` et `python -m pytest tests/ -v`.
- **Port `8501` occupé** : lancer `python -m streamlit run app.py --server.port 8502`.
- **Cache périmé** : touche `C` dans Streamlit ou menu *Clear cache*.
