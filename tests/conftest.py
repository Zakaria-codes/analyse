"""Fixtures Pytest partagées pour la suite automatisée Mobility Insights."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

DATA_PATH = Path(__file__).resolve().parents[1] / "mobilite_casa_settat_final.csv"


@pytest.fixture(scope="session")
def real_df() -> pd.DataFrame:
    """Charge une seule fois le jeu de données brut immuable pour les tests en lecture seule."""
    return pd.read_csv(DATA_PATH, low_memory=False)
