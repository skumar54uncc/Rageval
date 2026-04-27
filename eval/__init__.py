"""
eval/ package — Ragas evaluation harness for the Honeywell GraphRAG pipeline.

This package is intentionally additive: it does NOT modify any of the original
GraphRAG modules (app.py, graph.py, config.py, run_autoq_queries.py) and does
not modify any of the source data or result JSON/CSV files at the repo root.

Outputs are written to eval_outputs/ at the repo root.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_OUTPUTS_DIR = REPO_ROOT / "eval_outputs"
EVAL_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
