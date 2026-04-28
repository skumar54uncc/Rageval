"""
eval/run_ragas_metrics.py
=========================

Runs the four required Ragas metrics on the GraphRAG evaluation dataset:

  - Faithfulness                          (factual consistency)
  - AnswerRelevancy                       (does the answer address the question)
  - LLMContextPrecisionWithReference      (signal-to-noise in retrieved context)
  - ContextEntityRecall                   (did retriever surface the right entities)

Outputs (under `eval_outputs/`):
  - graphrag_ragas_per_question.csv
  - graphrag_ragas_by_class.csv
  - graphrag_ragas_overall.csv

Judge LLM:    gpt-4o-mini  (read from .env via OPENAI_API_KEY)
Embeddings:   text-embedding-3-small
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402
from eval.build_dataset import load_graphrag_dataset  # noqa: E402
from eval.llm_factory import build_for_ragas, describe  # noqa: E402


METRIC_COLUMNS = [
    "faithfulness",
    "answer_relevancy",
    "llm_context_precision_with_reference",
    "context_entity_recall",
]

PER_QUESTION_CSV = EVAL_OUTPUTS_DIR / "graphrag_ragas_per_question.csv"
BY_CLASS_CSV = EVAL_OUTPUTS_DIR / "graphrag_ragas_by_class.csv"
OVERALL_CSV = EVAL_OUTPUTS_DIR / "graphrag_ragas_overall.csv"

# AutoQ output paths (used when invoked as `main_autoq`).
AUTOQ_PER_QUESTION_CSV = EVAL_OUTPUTS_DIR / "graphrag_autoq_ragas_per_question.csv"
AUTOQ_BY_CLASS_CSV = EVAL_OUTPUTS_DIR / "graphrag_autoq_ragas_by_class.csv"
AUTOQ_OVERALL_CSV = EVAL_OUTPUTS_DIR / "graphrag_autoq_ragas_overall.csv"


def _build_evaluator_llm_and_embeddings():
    """Build the Ragas-wrapped LLM + embeddings via the provider factory."""
    return build_for_ragas()


def _build_metrics():
    from ragas.metrics import (
        Faithfulness,
        AnswerRelevancy,
        LLMContextPrecisionWithReference,
        ContextEntityRecall,
    )

    return [
        Faithfulness(),
        AnswerRelevancy(),
        LLMContextPrecisionWithReference(),
        ContextEntityRecall(),
    ]


def _join_with_metadata(per_q_df: pd.DataFrame, metadata_df: pd.DataFrame) -> pd.DataFrame:
    """
    Join Ragas per-question results with the metadata DataFrame so we can
    slice by AutoQ class. Ragas .to_pandas() does not preserve our custom
    `id` column, so we match on `user_input` (the question text) which is
    unique in our 30-question set.
    """
    left = per_q_df.copy()
    if "user_input" not in left.columns:
        raise RuntimeError(
            "Ragas result frame is missing `user_input`. Cannot join on metadata."
        )
    right = metadata_df[["id", "class", "question", "latency_seconds"]].rename(
        columns={"question": "user_input"}
    )
    merged = left.merge(right, on="user_input", how="left")

    # Move id/class to the front for readability.
    front = ["id", "class", "user_input"]
    other = [c for c in merged.columns if c not in front]
    merged = merged[front + other]
    return merged


def _summarize(per_q_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (by_class_df, overall_df) — mean of metric columns."""
    available_metrics = [m for m in METRIC_COLUMNS if m in per_q_df.columns]
    if not available_metrics:
        empty = pd.DataFrame()
        return empty, empty

    by_class = (
        per_q_df.groupby("class", dropna=False)[available_metrics]
        .mean(numeric_only=True)
        .reset_index()
    )
    by_class["n"] = (
        per_q_df.groupby("class", dropna=False)["user_input"].count().values
    )

    overall = per_q_df[available_metrics].mean(numeric_only=True).to_frame(name="mean").reset_index()
    overall = overall.rename(columns={"index": "metric"})
    overall["n"] = len(per_q_df)

    return by_class, overall


def run_eval(
    *,
    load_fn,
    per_question_csv,
    by_class_csv,
    overall_csv,
    label: str,
) -> int:
    """
    Parameterized core: load a GraphRAG SingleTurnSample dataset, run the
    four required Ragas metrics on it, and persist three CSV summaries.

    Parameters
    ----------
    load_fn : Callable[[], tuple[EvaluationDataset, pd.DataFrame]]
        Either `load_graphrag_dataset` (hand-written set) or
        `load_graphrag_autoq_dataset` (AutoQ synthesized set).
    """
    print("=" * 72)
    print(f" Ragas evaluation — GraphRAG ({label})")
    print("=" * 72)

    eval_dataset, metadata_df = load_fn()
    print(f"[run_ragas_metrics:{label}] Evaluating {len(eval_dataset)} samples...")

    try:
        evaluator_llm, evaluator_embeddings = _build_evaluator_llm_and_embeddings()
    except Exception as e:
        print(f"ERROR building evaluator LLM/embeddings: {e}")
        return 1
    metrics = _build_metrics()

    cfg = describe()
    print(
        f"[run_ragas_metrics:{label}] Metrics: "
        + ", ".join(type(m).__name__ for m in metrics)
    )
    print(
        f"[run_ragas_metrics:{label}] Judge LLM: {cfg['llm_provider']}:{cfg['chat_model']}  "
        f"|  Embeddings: {cfg['embeddings_provider']}:{cfg['embedding_model']}"
    )
    print(
        f"[run_ragas_metrics:{label}] (this can take several minutes — Ragas calls the judge LLM per metric per question)"
    )
    print()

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
        print("Saving an empty per-question CSV with NaN scores so downstream steps don't crash.")
        per_q_df = pd.DataFrame(
            {
                "user_input": metadata_df["question"],
                **{m: pd.NA for m in METRIC_COLUMNS},
            }
        )
        merged = _join_with_metadata(per_q_df, metadata_df)
        merged.to_csv(per_question_csv, index=False, encoding="utf-8")
        return 1
    elapsed = time.time() - t0
    print(f"[run_ragas_metrics:{label}] evaluate() finished in {elapsed:.1f}s")

    try:
        per_q_df = result.to_pandas()
    except Exception as e:
        print(f"ERROR: result.to_pandas() failed: {e}")
        return 1

    merged = _join_with_metadata(per_q_df, metadata_df)
    merged.to_csv(per_question_csv, index=False, encoding="utf-8")
    print(f"[run_ragas_metrics:{label}] Saved per-question scores: {per_question_csv}")

    by_class_df, overall_df = _summarize(merged)
    by_class_df.to_csv(by_class_csv, index=False, encoding="utf-8")
    overall_df.to_csv(overall_csv, index=False, encoding="utf-8")
    print(f"[run_ragas_metrics:{label}] Saved per-class summary:  {by_class_csv}")
    print(f"[run_ragas_metrics:{label}] Saved overall summary:    {overall_csv}")

    print()
    print(f"Per-class mean scores (GraphRAG, {label}):")
    if by_class_df.empty:
        print("  (no metric columns produced)")
    else:
        with pd.option_context("display.max_columns", None, "display.width", 200, "display.float_format", lambda x: f"{x:.3f}"):
            print(by_class_df.to_string(index=False))

    print()
    print(f"Overall mean scores (GraphRAG, {label}):")
    if overall_df.empty:
        print("  (no metric columns produced)")
    else:
        with pd.option_context("display.max_columns", None, "display.width", 200, "display.float_format", lambda x: f"{x:.3f}"):
            print(overall_df.to_string(index=False))

    print("=" * 72)
    return 0


def main() -> int:
    """Hand-written 30-question set (the original brief deliverable)."""
    return run_eval(
        load_fn=load_graphrag_dataset,
        per_question_csv=PER_QUESTION_CSV,
        by_class_csv=BY_CLASS_CSV,
        overall_csv=OVERALL_CSV,
        label="handwritten",
    )


def main_autoq() -> int:
    """AutoQ-synthesized 30-question set."""
    from eval.build_dataset import load_graphrag_autoq_dataset  # local to avoid circular import noise

    return run_eval(
        load_fn=load_graphrag_autoq_dataset,
        per_question_csv=AUTOQ_PER_QUESTION_CSV,
        by_class_csv=AUTOQ_BY_CLASS_CSV,
        overall_csv=AUTOQ_OVERALL_CSV,
        label="autoq",
    )


if __name__ == "__main__":
    sys.exit(main())
