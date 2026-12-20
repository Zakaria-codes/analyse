#!/usr/bin/env python
"""
Pipeline CLI exécutable de reconstruction historique, validation empirique et comparaison.

Exemples d'utilisation :
  python scripts/run_reconstruction_pipeline.py --audit-only
  python scripts/run_reconstruction_pipeline.py --validate-methods
  python scripts/run_reconstruction_pipeline.py --generate-candidate
  python scripts/run_reconstruction_pipeline.py --compare
  python scripts/run_reconstruction_pipeline.py --full
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.reconstruction.pipeline import run_reconstruction_pipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pipeline scientifique de reconstruction historique — Mobility Insights Casablanca–Settat"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--audit-only", action="store_true", help="Exécute uniquement l'audit de référence (Phase 1).")
    group.add_argument("--validate-methods", action="store_true", help="Exécute le banc de validation empirique (Phase 4).")
    group.add_argument("--generate-candidate", action="store_true", help="Génère le dataset candidat et ses métadonnées (Phases 5–8).")
    group.add_argument("--compare", action="store_true", help="Compare original vs candidat et évalue la sensibilité statistique (Phases 9–10).")
    group.add_argument("--full", action="store_true", help="Exécute l'intégralité du pipeline (défaut).")
    parser.add_argument("--csv", default="mobilite_casa_settat_final.csv", help="Chemin du CSV d'entrée immuable (v1.0.0 archivé ou v1.1.0 consolidé).")
    parser.add_argument("--output-dir", default="data/reconstruction/staging", help="Dossier de sortie isolé (staging) des fichiers reconstruits.")
    parser.add_argument("--reports-dir", default="reports/staging", help="Dossier de sortie isolé (staging) des rapports Markdown.")
    parser.add_argument("--seed", type=int, default=42, help="Graine aléatoire déterministe.")
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    args = parse_args()
    if args.audit_only:
        mode = "audit-only"
    elif args.validate_methods:
        mode = "validate-methods"
    elif args.generate_candidate:
        mode = "generate-candidate"
    elif args.compare:
        mode = "compare"
    else:
        mode = "full"

    out = run_reconstruction_pipeline(
        original_csv=args.csv,
        output_dir=args.output_dir,
        reports_dir=args.reports_dir,
        mode=mode,
        seed=args.seed,
    )
    print(f"Pipeline terminé avec succès (mode={mode}).")
    if "candidate" in out:
        c = out["candidate"]
        print(f"  - Observations officielles préservées : {c['preservation_check']['official_rows_count']} ({c['preservation_check']['authenticity_pct_after']:.2f} %)")
        print(f"  - Cellules modifiées : {len(c['change_log_df'])}")
        print(f"  - Entrées métadonnées : {len(c['metadata_df'])}")
        print(f"  - Conformité physique candidat : {c['physical_candidate']['all_passed']}")
    if "comparison" in out:
        print(f"  - Recommandation : {out['comparison']['recommendation']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
