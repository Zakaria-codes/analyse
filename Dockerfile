# Image de production — Mobility Insights Casablanca–Settat
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Dépendances système minimales pour GeoPandas / Shapely / PyProj et healthcheck
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl libexpat1 \
    && rm -rf /var/lib/apt/lists/*

# Utilisateur non-root dédié
RUN useradd --create-home --shell /bin/bash appuser
WORKDIR /app

# Installation des dépendances Python
COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip \
    && pip install -r /app/requirements.txt

# Copie des sources, pages, UI, assets, données géographiques et dataset original
COPY app.py /app/app.py
COPY mobilite_casa_settat_final.csv /app/mobilite_casa_settat_final.csv
COPY .streamlit /app/.streamlit
COPY assets /app/assets
COPY ui /app/ui
COPY pages /app/pages
COPY src /app/src
COPY data/geographic /app/data/geographic

RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s --start-period=25s --retries=3 \
    CMD curl --fail http://localhost:8501/_stcore/health || exit 1

CMD ["python", "-m", "streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
