"""
eval/build_dataset.py
=====================

Builds a Ragas EvaluationDataset of SingleTurnSample objects from the
Honeywell AutoQ ground truth + the cached GraphRAG run results.

Public API
----------
    load_graphrag_dataset() -> tuple[EvaluationDataset, pandas.DataFrame]
    print_dataset_summary(eval_dataset, metadata_df) -> None

Run as a script (`python eval/build_dataset.py`) to load, save the
metadata CSV, and print a summary. Designed to be run from the repo
root.

This module does NOT call any LLM. It is pure data plumbing.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Tuple

import pandas as pd

# Allow running the script directly from the repo root: `python eval/build_dataset.py`.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402

# Ragas 0.2+ API.
try:
    from ragas import EvaluationDataset, SingleTurnSample
except ImportError as e:  # pragma: no cover - surfaced at runtime
    raise ImportError(
        "Ragas is not installed. Install with `pip install -r requirements.txt` "
        "or `pip install 'ragas>=0.2.0'`."
    ) from e


GROUND_TRUTH_PATH = REPO_ROOT / "honeywell_autoq_with_ground_truth.json"
GRAPHRAG_RESULTS_PATH = REPO_ROOT / "graphrag_autoq_results.json"
METADATA_CSV_PATH = EVAL_OUTPUTS_DIR / "graphrag_dataset_metadata.csv"

# AutoQ-synthesized counterparts (produced by eval/auto_q.py +
# eval/run_graphrag_on_queries.py). Same SingleTurnSample shape, so the
# downstream Ragas pipeline does not need to special-case it.
AUTOQ_GROUND_TRUTH_PATH = EVAL_OUTPUTS_DIR / "honeywell_autoq_synthesized.json"
AUTOQ_GRAPHRAG_RESULTS_PATH = EVAL_OUTPUTS_DIR / "graphrag_autoq_synthesized_results.json"
AUTOQ_METADATA_CSV_PATH = EVAL_OUTPUTS_DIR / "graphrag_autoq_dataset_metadata.csv"


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------
def _load_ground_truth(path: Path) -> dict[str, dict]:
    """Return a dict keyed by id -> {class, question, ground_truth}."""
    if not path.exists():
        raise FileNotFoundError(
            f"Ground-truth file not found: {path}. "
            "Make sure honeywell_autoq_with_ground_truth.json is at the repo root."
        )
    raw = json.loads(path.read_text(encoding="utf-8"))
    queries = raw.get("queries", raw if isinstance(raw, list) else [])
    out: dict[str, dict] = {}
    for q in queries:
        qid = q.get("id")
        if not qid:
            continue
        out[qid] = {
            "class": q.get("class"),
            "question": q.get("question"),
            "ground_truth": q.get("ground_truth"),
        }
    return out


def _load_graphrag_results(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(
            f"GraphRAG results file not found: {path}. "
            "Run `python run_autoq_queries.py` first."
        )
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Context normalization
# ---------------------------------------------------------------------------
#
# The existing `run_autoq_queries.py` stringifies the neo4j-graphrag
# RetrieverResult tuples directly via `str(item)`. The result is two entries
# per query inside `retrieved_contexts`:
#   1) "('items', [RetrieverResultItem(content=\"<Record text='...' "
#      "relationships=[...]>\"), ...])"
#   2) "('metadata', {'query_vector': [..3072 floats..], ...})"
#
# Entry (2) is pure noise (the query embedding) and would mislead Ragas. We
# drop it, peel the inner Record texts and relationship strings out of (1),
# decode common escape sequences, and return a list of clean per-chunk
# strings that Ragas can actually evaluate. We do NOT modify the underlying
# JSON file — this normalization lives entirely inside the eval/ package.

_RECORD_BLOCK_RE = re.compile(r"<Record\s+(.*?)>", re.DOTALL)
_TEXT_RE = re.compile(r"text=(['\"])(.*?)\1(?=\s+(?:score|relationships)=|>)", re.DOTALL)
_RELATIONSHIPS_RE = re.compile(r"relationships=(\[.*?\])(?=\s*>)", re.DOTALL)
_ANY_QUOTED_RE = re.compile(r"'((?:\\.|[^'\\])*)'", re.DOTALL)


def _decode_escapes(s: str) -> str:
    """Best-effort decode of doubly-escaped chars produced by repr->json."""
    if not s:
        return s
    return (
        s.replace("\\\\n", "\n")
         .replace("\\\\t", "\t")
         .replace("\\\\r", "\r")
         .replace("\\n", "\n")
         .replace("\\t", "\t")
         .replace("\\r", "\r")
         .replace("\\'", "'")
         .replace('\\"', '"')
    )


def _looks_like_metadata_blob(raw: str) -> bool:
    head = raw.lstrip()[:32]
    return head.startswith("('metadata'") or head.startswith('("metadata"')


def _extract_records(raw: str) -> list[str]:
    """
    Pull each <Record text='...' relationships=[...]> block out of the
    stringified RetrieverResult and return a list of cleaned per-chunk
    strings combining text + (truncated) relationships.
    """
    records = _RECORD_BLOCK_RE.findall(raw)
    out: list[str] = []
    for body in records:
        text_match = _TEXT_RE.search(body)
        rel_match = _RELATIONSHIPS_RE.search(body)
        text_val = _decode_escapes(text_match.group(2)) if text_match else ""
        rel_val = ""
        if rel_match:
            rel_list_str = rel_match.group(1)
            rels = [_decode_escapes(m.group(1)) for m in _ANY_QUOTED_RE.finditer(rel_list_str)]
            rels = [r.strip() for r in rels if r.strip() and r.strip() != " -[]-> "]
            if rels:
                rel_val = " | ".join(rels[:20])  # cap to avoid drowning the chunk text
        if text_val and rel_val:
            out.append(f"{text_val}\n\n[Graph relationships] {rel_val}")
        elif text_val:
            out.append(text_val)
        elif rel_val:
            out.append(f"[Graph relationships] {rel_val}")
    return out


def _normalize_contexts(raw_contexts: list) -> list[str]:
    """Clean a raw `retrieved_contexts` list. See module docstring for shape."""
    cleaned: list[str] = []
    for item in raw_contexts or []:
        if item is None:
            continue
        s = item if isinstance(item, str) else str(item)
        if not s.strip():
            continue
        if _looks_like_metadata_blob(s):
            continue  # drop the giant query-vector metadata blob

        records = _extract_records(s)
        if records:
            cleaned.extend(records)
        else:
            # Fallback: keep the raw string but trim heroic length.
            cleaned.append(s if len(s) <= 4000 else s[:4000] + " ...[truncated]")

    # Dedup while preserving order.
    seen: set[str] = set()
    deduped: list[str] = []
    for c in cleaned:
        key = c.strip()
        if key and key not in seen:
            seen.add(key)
            deduped.append(c)
    return deduped


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def _load_paired_dataset(
    gt_path: Path,
    results_path: Path,
    metadata_csv_path: Path,
    label: str,
) -> Tuple[EvaluationDataset, pd.DataFrame]:
    """
    Internal: load + join `gt_path` with `results_path`, drop bad rows,
    build a Ragas EvaluationDataset, and write a metadata CSV.
    """
    gt = _load_ground_truth(gt_path)
    results = _load_graphrag_results(results_path)

    samples: list[SingleTurnSample] = []
    metadata_rows: list[dict] = []

    dropped_error = 0
    dropped_no_answer = 0
    dropped_no_context = 0
    dropped_no_ground_truth = 0

    raw_ctx_total = 0
    cleaned_ctx_total = 0

    for row in results:
        qid = row.get("id")
        if not qid or qid not in gt:
            dropped_no_ground_truth += 1
            continue

        if row.get("error"):
            dropped_error += 1
            continue

        answer = row.get("graphrag_answer")
        if not answer or not str(answer).strip():
            dropped_no_answer += 1
            continue

        raw_contexts = row.get("retrieved_contexts") or []
        raw_ctx_total += len(raw_contexts)
        contexts = _normalize_contexts(raw_contexts)
        cleaned_ctx_total += len(contexts)
        if not contexts:
            dropped_no_context += 1
            continue

        gt_row = gt[qid]
        ground_truth = gt_row.get("ground_truth")
        if not ground_truth:
            dropped_no_ground_truth += 1
            continue

        sample = SingleTurnSample(
            user_input=row.get("question") or gt_row.get("question") or "",
            retrieved_contexts=contexts,
            response=str(answer),
            reference=str(ground_truth),
        )
        samples.append(sample)
        metadata_rows.append(
            {
                "id": qid,
                "class": gt_row.get("class"),
                "question": row.get("question") or gt_row.get("question") or "",
                "latency_seconds": row.get("latency_seconds"),
                "retrieval_latency_seconds": row.get("retrieval_latency_seconds"),
                "llm_latency_seconds": row.get("llm_latency_seconds"),
                "llm_cost_usd": row.get("llm_cost_usd") or row.get("llm_cost") or 0.0,
                "cached": bool(row.get("cached", False)),
            }
        )

    print(f"[build_dataset:{label}] Drop report:")
    print(f"  - dropped (had error):           {dropped_error}")
    print(f"  - dropped (null/empty answer):   {dropped_no_answer}")
    print(f"  - dropped (no retrieved ctx):    {dropped_no_context}")
    print(f"  - dropped (no ground truth):     {dropped_no_ground_truth}")
    print(f"  - kept:                          {len(samples)}")
    print(
        f"[build_dataset:{label}] Context normalization: "
        f"raw items {raw_ctx_total} -> cleaned chunks {cleaned_ctx_total} "
        f"(metadata-only blobs dropped, RetrieverResultItem texts unwrapped)"
    )

    if not samples:
        raise RuntimeError(
            f"No usable samples after filtering ({label}). "
            f"Inputs: gt={gt_path}, results={results_path}."
        )

    eval_dataset = EvaluationDataset(samples=samples)
    metadata_df = pd.DataFrame(metadata_rows)

    EVAL_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    metadata_df.to_csv(metadata_csv_path, index=False, encoding="utf-8")
    print(f"[build_dataset:{label}] Saved metadata: {metadata_csv_path}")

    return eval_dataset, metadata_df


def load_graphrag_dataset() -> Tuple[EvaluationDataset, pd.DataFrame]:
    """Hand-written 30-question AutoQ set (the original brief deliverable)."""
    return _load_paired_dataset(
        GROUND_TRUTH_PATH,
        GRAPHRAG_RESULTS_PATH,
        METADATA_CSV_PATH,
        label="handwritten",
    )


def load_graphrag_autoq_dataset() -> Tuple[EvaluationDataset, pd.DataFrame]:
    """
    AutoQ-synthesized set produced by eval/auto_q.py +
    eval/run_graphrag_on_queries.py. Same SingleTurnSample shape as
    `load_graphrag_dataset`.
    """
    return _load_paired_dataset(
        AUTOQ_GROUND_TRUTH_PATH,
        AUTOQ_GRAPHRAG_RESULTS_PATH,
        AUTOQ_METADATA_CSV_PATH,
        label="autoq",
    )


def print_dataset_summary(eval_dataset: EvaluationDataset, metadata_df: pd.DataFrame) -> None:
    """Print per-class counts and a single sample for sanity checking."""
    print()
    print("=" * 72)
    print(" GraphRAG Ragas Dataset Summary")
    print("=" * 72)
    print(f"Total samples: {len(eval_dataset)}")
    print()
    print("Per-class counts:")
    counts = metadata_df["class"].value_counts().sort_index()
    for cls, n in counts.items():
        print(f"  {cls:<20} {n}")
    print()
    print("Sample SingleTurnSample (index 0):")
    sample = eval_dataset[0]
    # `sample` is a SingleTurnSample; print its core fields succinctly.
    user_input = getattr(sample, "user_input", "")
    response = getattr(sample, "response", "")
    reference = getattr(sample, "reference", "")
    contexts = getattr(sample, "retrieved_contexts", []) or []
    print(f"  id (from metadata): {metadata_df.iloc[0]['id']}")
    print(f"  class:              {metadata_df.iloc[0]['class']}")
    print(f"  user_input:         {user_input}")
    print(f"  response (head):    {str(response)[:160]}{'...' if len(str(response)) > 160 else ''}")
    print(f"  reference (head):   {str(reference)[:160]}{'...' if len(str(reference)) > 160 else ''}")
    print(f"  retrieved_contexts: {len(contexts)} chunks "
          f"(first chunk head: {contexts[0][:120] if contexts else '<none>'}...)")
    print("=" * 72)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> int:
    eval_dataset, metadata_df = load_graphrag_dataset()
    print_dataset_summary(eval_dataset, metadata_df)
    return 0


if __name__ == "__main__":
    sys.exit(main())
