"""
eval/run_week3_pipeline.py
==========================

Orchestrator for the Week 3 (May 1) deliverables:

  1. baseline_vector_rag           — build/load Chroma over Honeywell docs,
                                     run 30 questions through top-k vector RAG.
  2. run_ragas_metrics             — Ragas eval on GraphRAG outputs.
  3. run_ragas_on_baseline         — Ragas eval on baseline outputs.
  4. compare_graphrag_vs_baseline  — win rate by class + joint failure scan.
  5. visualize_results             — 3 PNGs in eval_outputs/figures/.

Each step is timed and runs in its own try/except so a failure in one
step doesn't abort the rest. Neo4j is NOT directly required for these
steps (only the cached GraphRAG results are used).
"""

from __future__ import annotations

import sys
import time
import traceback
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _section(title: str) -> None:
    print()
    print("#" * 72)
    print(f"# {title}")
    print("#" * 72)


def step_baseline_vector_rag() -> int:
    _section("Step 1/5 — baseline_vector_rag (build + run 30 queries)")
    from eval import baseline_vector_rag

    # Use the default --skip-if-exists True so re-runs don't redo embeddings.
    return baseline_vector_rag.main([])


def step_run_ragas_metrics() -> int:
    _section("Step 2/5 — run_ragas_metrics (GraphRAG)")
    from eval import run_ragas_metrics

    return run_ragas_metrics.main()


def step_run_ragas_on_baseline() -> int:
    _section("Step 3/5 — run_ragas_on_baseline (Baseline)")
    from eval import run_ragas_on_baseline

    return run_ragas_on_baseline.main()


def step_compare() -> int:
    _section("Step 4/5 — compare_graphrag_vs_baseline (win rate)")
    from eval import compare_graphrag_vs_baseline

    return compare_graphrag_vs_baseline.main()


def step_visualize() -> int:
    _section("Step 5/5 — visualize_results (3 PNGs)")
    from eval import visualize_results

    return visualize_results.main()


STEPS = [
    ("baseline_vector_rag", step_baseline_vector_rag),
    ("run_ragas_metrics", step_run_ragas_metrics),
    ("run_ragas_on_baseline", step_run_ragas_on_baseline),
    ("compare_graphrag_vs_baseline", step_compare),
    ("visualize_results", step_visualize),
]


def main() -> int:
    print("=" * 72)
    print(" Week 3 pipeline")
    print(" Steps: " + " -> ".join(s[0] for s in STEPS))
    print("=" * 72)

    overall_t0 = time.time()
    failures: list[str] = []

    for name, fn in STEPS:
        t0 = time.time()
        try:
            rc = fn()
        except Exception as e:
            print(f"[week3] STEP `{name}` raised {type(e).__name__}: {e}")
            traceback.print_exc()
            rc = 1
        elapsed = time.time() - t0
        if rc != 0:
            failures.append(name)
            print(f"[week3] STEP `{name}` FAILED in {elapsed:.1f}s (rc={rc}). Continuing.")
        else:
            print(f"[week3] STEP `{name}` OK in {elapsed:.1f}s.")

    overall = time.time() - overall_t0
    print()
    print("=" * 72)
    print(f" Week 3 pipeline finished in {overall:.1f}s")
    if failures:
        print(f"   Failed steps: {', '.join(failures)}")
        return 1
    print("   All steps succeeded.")
    print("   Open eval_outputs/figures/ to view the 3 plots.")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
