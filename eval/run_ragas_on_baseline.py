"""
eval/run_ragas_on_baseline.py
=============================

Runs the same 4 Ragas metrics on the baseline vector RAG outputs.

Inputs:
  - eval_outputs/baseline_rag_results.json   (from baseline_vector_rag.py)
  - honeywell_autoq_with_ground_truth.json   (ground truth)

Outputs (under eval_outputs/):
  - baseline_ragas_per_question.csv
  - baseline_ragas_by_class.csv
  - baseline_ragas_overall.csv

Judge LLM:    gpt-4o-mini
Embeddings:   text-embedding-3-small
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402
from eval.llm_factory import describe  # noqa: E402
from eval.run_ragas_metrics import (  # noqa: E402
    METRIC_COLUMNS,
    _build_evaluator_llm_and_embeddings,
    _build_metrics,
    _join_with_metadata,
    _summarize,
)

GROUND_TRUTH_PATH = REPO_ROOT / "honeywell_autoq_with_ground_truth.json"
BASELINE_RESULTS_PATH = EVAL_OUTPUTS_DIR / "baseline_rag_results.json"

PER_QUESTION_CSV = EVAL_OUTPUTS_DIR / "baseline_ragas_per_question.csv"
BY_CLASS_CSV = EVAL_OUTPUTS_DIR / "baseline_ragas_by_class.csv"
OVERALL_CSV = EVAL_OUTPUTS_DIR / "baseline_ragas_overall.csv"


def _load_baseline_dataset():
    """Load baseline_rag_results.json + ground truth, filter, build EvaluationDataset."""
    from ragas import EvaluationDataset, SingleTurnSample

    if not BASELINE_RESULTS_PATH.exists():
        raise FileNotFoundError(
            f"{BASELINE_RESULTS_PATH} not found. "
            "Run `python eval/baseline_vector_rag.py` first."
        )
    if not GROUND_TRUTH_PATH.exists():
        raise FileNotFoundError(f"{GROUND_TRUTH_PATH} not found.")

    raw_gt = json.loads(GROUND_TRUTH_PATH.read_text(encoding="utf-8"))
    gt = {q["id"]: q for q in raw_gt.get("queries", [])}

    raw = json.loads(BASELINE_RESULTS_PATH.read_text(encoding="utf-8"))

    samples: list[SingleTurnSample] = []
    metadata_rows: list[dict] = []

    dropped_error = 0
    dropped_no_answer = 0
    dropped_no_context = 0
    dropped_no_gt = 0

    for row in raw:
        qid = row.get("id")
        if not qid or qid not in gt:
            dropped_no_gt += 1
            continue
        if row.get("error"):
            dropped_error += 1
            continue
        answer = row.get("baseline_answer")
        if not answer or not str(answer).strip():
            dropped_no_answer += 1
            continue
        contexts = row.get("retrieved_contexts") or []
        contexts = [str(c) for c in contexts if c is not None and str(c).strip()]
        if not contexts:
            dropped_no_context += 1
            continue
        gt_row = gt[qid]
        ground_truth = gt_row.get("ground_truth")
        if not ground_truth:
            dropped_no_gt += 1
            continue
        samples.append(
            SingleTurnSample(
                user_input=row.get("question") or gt_row.get("question") or "",
                retrieved_contexts=contexts,
                response=str(answer),
                reference=str(ground_truth),
            )
        )
        metadata_rows.append(
            {
                "id": qid,
                "class": gt_row.get("class"),
                "question": row.get("question") or gt_row.get("question") or "",
                "latency_seconds": row.get("latency_seconds"),
            }
        )

    print("[run_ragas_on_baseline] Drop report:")
    print(f"  - dropped (had error):           {dropped_error}")
    print(f"  - dropped (null/empty answer):   {dropped_no_answer}")
    print(f"  - dropped (no retrieved ctx):    {dropped_no_context}")
    print(f"  - dropped (no ground truth):     {dropped_no_gt}")
    print(f"  - kept:                          {len(samples)}")

    if not samples:
        raise RuntimeError("No usable baseline samples after filtering.")

    return EvaluationDataset(samples=samples), pd.DataFrame(metadata_rows)


def main() -> int:
    print("=" * 72)
    print(" Ragas evaluation — Baseline vector RAG (Honeywell AutoQ)")
    print("=" * 72)

    eval_dataset, metadata_df = _load_baseline_dataset()
    print(f"[run_ragas_on_baseline] Evaluating {len(eval_dataset)} samples...")

    try:
        evaluator_llm, evaluator_embeddings = _build_evaluator_llm_and_embeddings()
    except Exception as e:
        print(f"ERROR building evaluator LLM/embeddings: {e}")
        return 1
    metrics = _build_metrics()

    cfg = describe()
    print("[run_ragas_on_baseline] Metrics: " + ", ".join(type(m).__name__ for m in metrics))
    print(
        f"[run_ragas_on_baseline] Judge LLM: {cfg['llm_provider']}:{cfg['chat_model']}  "
        f"|  Embeddings: {cfg['embeddings_provider']}:{cfg['embedding_model']}"
    )

    from ragas import evaluate

    t0 = time.time()
    try:
        result = evaluate(
            dataset=eval_dataset,
            metrics=metrics,
            llm=evaluator_llm,
            embeddings=evaluator_embeddings,
            show_progress=True,
        )
    except Exception as e:
        print(f"FATAL: ragas.evaluate() failed: {type(e).__name__}: {e}")
        per_q_df = pd.DataFrame(
            {
                "user_input": metadata_df["question"],
                **{m: pd.NA for m in METRIC_COLUMNS},
            }
        )
        merged = _join_with_metadata(per_q_df, metadata_df)
        merged.to_csv(PER_QUESTION_CSV, index=False, encoding="utf-8")
        return 1
    elapsed = time.time() - t0
    print(f"[run_ragas_on_baseline] evaluate() finished in {elapsed:.1f}s")

    try:
        per_q_df = result.to_pandas()
    except Exception as e:
        print(f"ERROR: result.to_pandas() failed: {e}")
        return 1

    merged = _join_with_metadata(per_q_df, metadata_df)
    merged.to_csv(PER_QUESTION_CSV, index=False, encoding="utf-8")
    print(f"[run_ragas_on_baseline] Saved per-question scores: {PER_QUESTION_CSV}")

    by_class_df, overall_df = _summarize(merged)
    by_class_df.to_csv(BY_CLASS_CSV, index=False, encoding="utf-8")
    overall_df.to_csv(OVERALL_CSV, index=False, encoding="utf-8")
    print(f"[run_ragas_on_baseline] Saved per-class summary:  {BY_CLASS_CSV}")
    print(f"[run_ragas_on_baseline] Saved overall summary:    {OVERALL_CSV}")

    print()
    print("Per-class mean scores (Baseline):")
    if by_class_df.empty:
        print("  (no metric columns produced)")
    else:
        with pd.option_context("display.max_columns", None, "display.width", 200, "display.float_format", lambda x: f"{x:.3f}"):
            print(by_class_df.to_string(index=False))

    print()
    print("Overall mean scores (Baseline):")
    if overall_df.empty:
        print("  (no metric columns produced)")
    else:
        with pd.option_context("display.max_columns", None, "display.width", 200, "display.float_format", lambda x: f"{x:.3f}"):
            print(overall_df.to_string(index=False))

    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
