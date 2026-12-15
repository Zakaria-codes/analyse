"""
Module de reconstruction historique, validation empirique, réconciliation et incertitude
pour Mobility Insights — Casablanca–Settat.

Ce package améliore la rigueur méthodologique, la cohérence comptable et la traçabilité
des observations reconstruites sans jamais modifier les observations officielles vérifiées
ni gonfler artificiellement le taux d'authenticité du jeu de données.
"""

from src.reconstruction.indicator_registry import (
    OFFICIAL_STATUSES,
    RECONSTRUCTED_STATUSES,
    RECONSTRUCTION_SPECS,
    ReconstructionIndicatorSpec,
    get_reconstruction_spec,
)
from src.reconstruction.provenance import (
    ARCHIVED_ORIGINAL_CSV_SHA256,
    CONSOLIDATED_CSV_SHA256,
    ORIGINAL_CSV_SHA256,
    compute_file_sha256,
    verify_original_dataset_immutability,
)

__all__ = [
    "OFFICIAL_STATUSES",
    "RECONSTRUCTED_STATUSES",
    "RECONSTRUCTION_SPECS",
    "ReconstructionIndicatorSpec",
    "ARCHIVED_ORIGINAL_CSV_SHA256",
    "CONSOLIDATED_CSV_SHA256",
    "ORIGINAL_CSV_SHA256",
    "compute_file_sha256",
    "verify_original_dataset_immutability",
    "get_reconstruction_spec",
]
