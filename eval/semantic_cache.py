from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np

from eval.llm_factory import build_embeddings

CACHE_PATH = Path(__file__).resolve().parent.parent / "eval_outputs" / "semantic_cache.jsonl"
SIM_THRESHOLD = float(os.environ.get("SEMANTIC_CACHE_THRESHOLD", "0.95"))


def _ensure_cache_dir():
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    if a is None or b is None:
        return 0.0
    da = np.linalg.norm(a)
    db = np.linalg.norm(b)
    if da == 0 or db == 0:
        return 0.0
    return float(np.dot(a, b) / (da * db))


def _load_entries() -> list[dict[str, Any]]:
    if not CACHE_PATH.exists():
        return []
    out = []
    with open(CACHE_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            out.append(json.loads(line))
    return out


def check_cache(question: str, threshold: float | None = None) -> dict | None:
    threshold = threshold or SIM_THRESHOLD
    emb = build_embeddings()
    q_vec = emb.embed_query(question)
    vec = np.array(q_vec, dtype=float)
    entries = _load_entries()
    best = None
    best_score = -1.0
    for e in entries:
        ev = np.array(e.get("embedding", []), dtype=float)
        score = _cosine(vec, ev)
        if score > best_score:
            best_score = score
            best = e
    if best is not None and best_score >= threshold:
        # return cached answer
        return {"answer": best.get("answer"), "contexts": best.get("contexts", []), "score": best_score}
    return None


def store_cache(question: str, answer: str, contexts: list[str], embedding: list[float] | None = None) -> None:
    _ensure_cache_dir()
    emb = build_embeddings()
    vec = embedding if embedding is not None else emb.embed_query(question)
    rec = {
        "question": question,
        "answer": answer,
        "contexts": contexts,
        "embedding": list(map(float, vec)),
    }
    with open(CACHE_PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
