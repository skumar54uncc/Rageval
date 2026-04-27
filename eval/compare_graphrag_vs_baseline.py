"""
eval/compare_graphrag_vs_baseline.py
====================================

Headline Week 3 deliverable. Joins GraphRAG and Baseline per-question
Ragas scores, computes per-row deltas, classifies each row as a win /
loss / tie per metric, and reports win rate by AutoQ class.

Outputs (under eval_outputs/):
  - graphrag_vs_baseline_perq.csv
  - win_rate_by_class.csv
  - win_rate_overall.csv
  - joint_failures.csv

Win/loss tolerance: |delta| > 0.05.
Win rate is defined as: wins / (wins + losses + ties), per the brief.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402

GRAPHRAG_PERQ = EVAL_OUTPUTS_DIR / "graphrag_ragas_per_question.csv"
BASELINE_PERQ = EVAL_OUTPUTS_DIR / "baseline_ragas_per_question.csv"

OUT_PERQ = EVAL_OUTPUTS_DIR / "graphrag_vs_baseline_perq.csv"
OUT_WIN_BY_CLASS = EVAL_OUTPUTS_DIR / "win_rate_by_class.csv"
OUT_WIN_OVERALL = EVAL_OUTPUTS_DIR / "win_rate_overall.csv"
OUT_JOINT_FAILURES = EVAL_OUTPUTS_DIR / "joint_failures.csv"

WIN_THRESHOLD = 0.05
FAILURE_THRESHOLD = 0.5

METRICS = [
    "faithfulness",
    "answer_relevancy",
    "llm_context_precision_with_reference",
    "context_entity_recall",
]


def _classify(delta: float) -> str:
    if pd.isna(delta):
        return "na"
    if delta > WIN_THRESHOLD:
        return "win"
    if delta < -WIN_THRESHOLD:
        return "loss"
    return "tie"


def main() -> int:
    if not GRAPHRAG_PERQ.exists():
        print(f"ERROR: {GRAPHRAG_PERQ} not found. Run run_ragas_metrics.py first.")
        return 1
    if not BASELINE_PERQ.exists():
        print(f"ERROR: {BASELINE_PERQ} not found. Run run_ragas_on_baseline.py first.")
        return 1

    g = pd.read_csv(GRAPHRAG_PERQ)
    b = pd.read_csv(BASELINE_PERQ)

    print("=" * 72)
    print(" GraphRAG vs Baseline — win rate by AutoQ class")
    print("=" * 72)
    print(f"  GraphRAG rows: {len(g)}")
    print(f"  Baseline rows: {len(b)}")

    if "id" not in g.columns or "id" not in b.columns:
        print("ERROR: per-question CSVs must contain an `id` column for the join.")
        return 1

    rename_map_g = {m: f"graphrag_{m}" for m in METRICS if m in g.columns}
    rename_map_b = {m: f"baseline_{m}" for m in METRICS if m in b.columns}
    g_small = g[["id", "class", "user_input"] + list(rename_map_g.keys())].rename(
        columns=rename_map_g
    )
    b_small = b[["id"] + list(rename_map_b.keys())].rename(columns=rename_map_b)

    merged = g_small.merge(b_small, on="id", how="inner")
    print(f"  Joined rows:   {len(merged)}")

    # Compute deltas + outcomes per metric.
    for m in METRICS:
        gcol = f"graphrag_{m}"
        bcol = f"baseline_{m}"
        if gcol in merged.columns and bcol in merged.columns:
            merged[f"delta_{m}"] = merged[gcol] - merged[bcol]
            merged[f"outcome_{m}"] = merged[f"delta_{m}"].apply(_classify)

    merged.to_csv(OUT_PERQ, index=False, encoding="utf-8")
    print(f"  Saved per-question deltas: {OUT_PERQ}")

    # ---- per-class win rates ----
    win_rate_by_class_rows: list[dict] = []
    for cls, sub in merged.groupby("class", dropna=False):
        row: dict = {"class": cls, "n": len(sub)}
        for m in METRICS:
            outcome_col = f"outcome_{m}"
            if outcome_col not in sub.columns:
                row[m] = float("nan")
                continue
            outcomes = sub[outcome_col]
            wins = int((outcomes == "win").sum())
            losses = int((outcomes == "loss").sum())
            ties = int((outcomes == "tie").sum())
            denom = wins + losses + ties
            row[m] = (wins / denom) if denom > 0 else float("nan")
            row[f"{m}__wins"] = wins
            row[f"{m}__losses"] = losses
            row[f"{m}__ties"] = ties
        win_rate_by_class_rows.append(row)

    win_rate_by_class = pd.DataFrame(win_rate_by_class_rows).sort_values("class")
    win_rate_by_class.to_csv(OUT_WIN_BY_CLASS, index=False, encoding="utf-8")
    print(f"  Saved win rate by class:   {OUT_WIN_BY_CLASS}")

    # ---- overall win rate ----
    overall_rows: list[dict] = []
    for m in METRICS:
        outcome_col = f"outcome_{m}"
        if outcome_col not in merged.columns:
            continue
        outcomes = merged[outcome_col]
        wins = int((outcomes == "win").sum())
        losses = int((outcomes == "loss").sum())
        ties = int((outcomes == "tie").sum())
        denom = wins + losses + ties
        win_rate = (wins / denom) if denom > 0 else float("nan")
        overall_rows.append(
            {
                "metric": m,
                "n": denom,
                "wins": wins,
                "losses": losses,
                "ties": ties,
                "graphrag_win_rate": win_rate,
                "graphrag_mean": merged[f"graphrag_{m}"].mean(),
                "baseline_mean": merged[f"baseline_{m}"].mean(),
                "mean_delta": merged[f"delta_{m}"].mean(),
            }
        )
    overall_df = pd.DataFrame(overall_rows)
    overall_df.to_csv(OUT_WIN_OVERALL, index=False, encoding="utf-8")
    print(f"  Saved overall win rate:    {OUT_WIN_OVERALL}")

    # ---- joint failures: BOTH systems below 0.5 on faithfulness OR answer_relevancy ----
    failure_mask = pd.Series(False, index=merged.index)
    for m in ("faithfulness", "answer_relevancy"):
        gcol = f"graphrag_{m}"
        bcol = f"baseline_{m}"
        if gcol in merged.columns and bcol in merged.columns:
            failure_mask = failure_mask | (
                (merged[gcol] < FAILURE_THRESHOLD) & (merged[bcol] < FAILURE_THRESHOLD)
            )
    joint_failures = merged[failure_mask].copy()
    joint_failures.to_csv(OUT_JOINT_FAILURES, index=False, encoding="utf-8")
    print(f"  Saved joint failures:      {OUT_JOINT_FAILURES}")

    # ---- print summary ----
    print()
    print("Joint failures (both systems < 0.5 on faithfulness OR answer_relevancy):")
    if joint_failures.empty:
        print(f"  (none)  total joint failures: 0")
    else:
        by_class = joint_failures.groupby("class", dropna=False).size()
        for cls, n in by_class.items():
            print(f"  {cls:<20} {n}")
        print(f"  TOTAL                {len(joint_failures)}")

    print()
    print("GraphRAG win rate, by AutoQ class:")
    if win_rate_by_class.empty:
        print("  (no rows)")
    else:
        display_cols = ["class", "n"] + [m for m in METRICS if m in win_rate_by_class.columns]
        with pd.option_context("display.max_columns", None, "display.width", 200, "display.float_format", lambda x: f"{x:.3f}"):
            print(win_rate_by_class[display_cols].to_string(index=False))

    print()
    print("Overall comparison:")
    if overall_df.empty:
        print("  (no rows)")
    else:
        with pd.option_context("display.max_columns", None, "display.width", 200, "display.float_format", lambda x: f"{x:.3f}"):
            print(overall_df.to_string(index=False))

    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
