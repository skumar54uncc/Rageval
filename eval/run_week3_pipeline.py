"""
eval/run_week3_pipeline.py
==========================

Orchestrator for the Week 3 (May 1) deliverables. Runs the dual
benchmark: hand-written set + AutoQ-synthesized set.

Steps:
  1. baseline_vector_rag           — hand-written queries, top-k baseline
  2. baseline_vector_rag (AutoQ)   — synthesized queries, top-k baseline
  3. run_ragas_metrics             — Ragas on GraphRAG, hand-written
  4. run_ragas_metrics (AutoQ)     — Ragas on GraphRAG, synthesized
  5. run_ragas_on_baseline         — Ragas on Baseline, hand-written
  6. run_ragas_on_baseline (AutoQ) — Ragas on Baseline, synthesized
  7. compare                       — win rate vs baseline, hand-written
  8. compare (AutoQ)               — win rate vs baseline, synthesized
  9. visualize_results             — figures (uses hand-written CSVs by default)

Each step runs in its own try/except so a failure in one step doesn't
abort the rest.
"""
from __future__ import annotations

import sys
import time
import traceback
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402

# Path constants used by the AutoQ baseline step.
AUTOQ_QUERIES = EVAL_OUTPUTS_DIR / "honeywell_autoq_synthesized.json"
AUTOQ_BASELINE_OUTPUT = EVAL_OUTPUTS_DIR / "baseline_autoq_rag_results.json"


def _section(title: str) -> None:
    print()
    print("#" * 72)
    print(f"# {title}")
    print("#" * 72)


def step_baseline_handwritten() -> int:
    _section("Step 1/9 — baseline_vector_rag (hand-written set)")
    from eval import baseline_vector_rag

    return baseline_vector_rag.main([])


def step_baseline_autoq() -> int:
    _section("Step 2/9 — baseline_vector_rag (AutoQ set)")
    from eval import baseline_vector_rag

    if not AUTOQ_QUERIES.exists():
        print(
            f"[week3] {AUTOQ_QUERIES} not found — run Week 2 (eval/run_week2_pipeline.py) first. Skipping."
        )
        return 1
    return baseline_vector_rag.main(
        [
            "--queries",
            str(AUTOQ_QUERIES),
            "--output",
            str(AUTOQ_BASELINE_OUTPUT),
        ]
    )


def step_ragas_graphrag_handwritten() -> int:
    _section("Step 3/9 — run_ragas_metrics (GraphRAG, hand-written)")
    from eval import run_ragas_metrics

    return run_ragas_metrics.main()


def step_ragas_graphrag_autoq() -> int:
    _section("Step 4/9 — run_ragas_metrics (GraphRAG, AutoQ)")
    from eval import run_ragas_metrics

    return run_ragas_metrics.main_autoq()


def step_ragas_baseline_handwritten() -> int:
    _section("Step 5/9 — run_ragas_on_baseline (Baseline, hand-written)")
    from eval import run_ragas_on_baseline

    return run_ragas_on_baseline.main()


def step_ragas_baseline_autoq() -> int:
    _section("Step 6/9 — run_ragas_on_baseline (Baseline, AutoQ)")
    from eval import run_ragas_on_baseline

    return run_ragas_on_baseline.main_autoq()


def step_compare_handwritten() -> int:
    _section("Step 7/9 — compare_graphrag_vs_baseline (hand-written)")
    from eval import compare_graphrag_vs_baseline

    return compare_graphrag_vs_baseline.main()


def step_compare_autoq() -> int:
    _section("Step 8/9 — compare_graphrag_vs_baseline (AutoQ)")
    from eval import compare_graphrag_vs_baseline

    return compare_graphrag_vs_baseline.main_autoq()


def step_visualize() -> int:
    _section("Step 9/9 — visualize_results (figures)")
    from eval import visualize_results

    return visualize_results.main()


STEPS = [
    ("baseline_handwritten", step_baseline_handwritten),
    ("baseline_autoq", step_baseline_autoq),
    ("ragas_graphrag_handwritten", step_ragas_graphrag_handwritten),
    ("ragas_graphrag_autoq", step_ragas_graphrag_autoq),
    ("ragas_baseline_handwritten", step_ragas_baseline_handwritten),
    ("ragas_baseline_autoq", step_ragas_baseline_autoq),
    ("compare_handwritten", step_compare_handwritten),
    ("compare_autoq", step_compare_autoq),
    ("visualize_results", step_visualize),
]


def main() -> int:
    print("=" * 72)
    print(" Week 3 pipeline (dual eval: hand-written + AutoQ)")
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
    print("   Run python eval/render_report.py to produce eval_outputs/REPORT.md.")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
