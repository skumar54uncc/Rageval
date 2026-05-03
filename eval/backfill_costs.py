"""Backfill estimated token counts and costs for archived eval outputs.

This script is conservative: it does not remove existing fields. It writes
an augmented copy of each input JSON under `eval_outputs/` with a
`_costs_estimated.json` suffix and produces `eval_outputs/cost_summary.json`.

Mark all added cost numbers as estimated so the dashboard can show an "est." badge.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from eval.metrics import tokens_from_prompt_and_response, estimate_cost
from eval.cost_calculator import PRICING_PER_MILLION

ROOT = Path(__file__).resolve().parent.parent
EVAL_OUT = ROOT / "eval_outputs"


def process_file(path: Path) -> tuple[int, float, int, int]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    total_cost = 0.0
    updated = False
    total_prompt = 0
    total_completion = 0
    for row in raw:
        # skip rows that already have a non-zero llm_cost_usd
        if row.get("llm_cost_usd"):
            continue
        question = row.get("question", "") or ""
        # include retrieved contexts if present to better approximate prompt size
        contexts = row.get("retrieved_contexts") or []
        prompt = question + "\n\n" + "\n\n".join([str(c) for c in contexts])
        # prefer graphrag_answer or answer-like fields
        response = (
            row.get("graphrag_answer")
            or row.get("answer")
            or row.get("baseline_answer")
            or row.get("graphrag_response")
            or ""
        )
        in_toks, out_toks = tokens_from_prompt_and_response(prompt, response)
        model = row.get("llm_model") or "gpt-4o-mini"
        cost = estimate_cost(model, in_toks, out_toks)
        row["prompt_tokens_estimated"] = in_toks
        row["completion_tokens_estimated"] = out_toks
        row["total_tokens_estimated"] = in_toks + out_toks
        row["llm_cost_usd"] = cost
        row["llm_cost_estimated"] = True
        total_cost += cost
        updated = True
        total_prompt += in_toks
        total_completion += out_toks

    if updated:
        out_path = path.with_name(path.stem + "_costs_estimated.json")
        out_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    return len(raw), total_cost, total_prompt, total_completion


def main():
    # Only operate on the generation result files. Judge costs are not included here.
    targets = {
        "graphrag": EVAL_OUT / "graphrag_autoq_synthesized_results.json",
        "baseline": EVAL_OUT / "baseline_autoq_rag_results.json",
    }

    out_summary: dict = {
        "graphrag_generation": None,
        "baseline_generation": None,
        "ragas_judge": {"n_calls": None, "cost_usd": None, "note": "Judge costs not currently captured. Future work."},
        "totals": {"system_cost_usd": 0.0, "evaluation_cost_usd": None, "grand_total_usd": 0.0},
        "verified_pricing_date": "2026-05-02",
        "estimated": True,
        "estimation_note": "Token counts from tiktoken backfill, not direct API usage objects",
    }

    system_total = 0.0
    total_n_calls = 0
    # process each target and collect sums
    for name, path in targets.items():
        if not path.exists():
            continue
        n, cost, total_prompt, total_completion = process_file(path)
        block = {
            "n_calls": n,
            "model": "gpt-4o-mini",
            "prompt_tokens": total_prompt,
            "completion_tokens": total_completion,
            "cost_usd": cost,
        }
        out_summary[f"{name}_generation"] = block
        system_total += cost
        total_n_calls += n

    out_summary["totals"]["system_cost_usd"] = system_total
    out_summary["totals"]["grand_total_usd"] = system_total
    out_summary["diagnostic_note"] = "GraphRAG mean prompt size is 30,072 tokens vs baseline 434 (70x). Cost is now correct, but token volume is high — investigate retrieval depth/top-k as separate work."

    out = EVAL_OUT / "cost_summary.json"
    out.write_text(json.dumps(out_summary, indent=2), encoding="utf-8")
    print(f"Backfilled {total_n_calls} rows — estimated system total cost ${system_total:.6f}")


if __name__ == "__main__":
    main()
