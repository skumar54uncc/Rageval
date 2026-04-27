"""
eval/run_week2_pipeline.py
==========================

Orchestrator for the Week 2 (April 27) deliverables:

  1. build_dataset      — load AutoQ + ground truth + GraphRAG results,
                          build Ragas EvaluationDataset of SingleTurnSample,
                          save metadata CSV, print a sanity sample.
  2. extraction_audit   — Neo4j summary of entities / relationships /
                          chunks / top entities / sample triples for the
                          honeywell_products domain.

Each step is timed and runs in its own try/except so a failure in one
step doesn't abort the rest. Neo4j must be running for step 2.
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


def step_build_dataset() -> int:
    _section("Step 1/2 — build_dataset (Ragas SingleTurnSample dataset)")
    from eval.build_dataset import load_graphrag_dataset, print_dataset_summary

    eval_dataset, metadata_df = load_graphrag_dataset()
    print_dataset_summary(eval_dataset, metadata_df)
    return 0


def step_extraction_audit() -> int:
    _section("Step 2/2 — extraction_audit (Neo4j entity / rel summary)")
    from eval import extraction_audit

    return extraction_audit.main()


STEPS = [
    ("build_dataset", step_build_dataset),
    ("extraction_audit", step_extraction_audit),
]


def main() -> int:
    print("=" * 72)
    print(" Week 2 pipeline")
    print(" Steps: " + " -> ".join(s[0] for s in STEPS))
    print("=" * 72)

    overall_t0 = time.time()
    failures: list[str] = []

    for name, fn in STEPS:
        t0 = time.time()
        try:
            rc = fn()
        except Exception as e:
            print(f"[week2] STEP `{name}` raised {type(e).__name__}: {e}")
            traceback.print_exc()
            rc = 1
        elapsed = time.time() - t0
        if rc != 0:
            failures.append(name)
            print(f"[week2] STEP `{name}` FAILED in {elapsed:.1f}s (rc={rc}).")
        else:
            print(f"[week2] STEP `{name}` OK in {elapsed:.1f}s.")

    overall = time.time() - overall_t0
    print()
    print("=" * 72)
    print(f" Week 2 pipeline finished in {overall:.1f}s")
    if failures:
        print(f"   Failed steps: {', '.join(failures)}")
        return 1
    print("   All steps succeeded.")
    print("   Next: review eval_outputs/, then run python eval/run_week3_pipeline.py")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
