"""
eval/run_graphrag_on_queries.py
===============================

Parameterized GraphRAG runner. Functionally identical to the protected
`run_autoq_queries.py` at the repo root, but accepts any input query
JSON path so it can be reused for the AutoQ-synthesized set without
modifying any protected file.

The output JSON keeps the same schema as `graphrag_autoq_results.json`
so the downstream Ragas pipeline does not need to special-case it:

    [
      {
        "id": "...",
        "class": "...",
        "question": "...",
        "graphrag_answer": "...",
        "retrieved_contexts": [<stringified RetrieverResult tuples>],
        "error": null,
        "latency_seconds": 5.2
      },
      ...
    ]

Usage
-----
    python eval/run_graphrag_on_queries.py \
        --queries eval_outputs/honeywell_autoq_synthesized.json \
        --output  eval_outputs/graphrag_autoq_synthesized_results.json

Both `--queries` and `--output` default to the AutoQ paths so the
pipeline can call it with no args.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402

DOMAIN = "honeywell_products"
GEN_MODEL = "gpt-4o-mini"
SLEEP_BETWEEN_QUERIES = 1.0
DEFAULT_QUERIES = EVAL_OUTPUTS_DIR / "honeywell_autoq_synthesized.json"
DEFAULT_OUTPUT = EVAL_OUTPUTS_DIR / "graphrag_autoq_synthesized_results.json"


def _load_queries(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"queries file not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    queries = raw.get("queries") if isinstance(raw, dict) else raw
    if not queries:
        raise ValueError(f"queries file has no 'queries' key or is empty: {path}")
    return queries


def _run_one(driver, question: str) -> dict[str, Any]:
    from graph import query_graph_rag  # noqa: WPS433

    try:
        result = query_graph_rag(driver, question, GEN_MODEL, DOMAIN)
        # Match run_autoq_queries.py's normalization shape: store the
        # raw retriever_result repr as a context entry. eval/build_dataset.py
        # will normalize it on the way into Ragas.
        if isinstance(result, dict):
            answer = result.get("answer") or result.get("response") or str(result)
            raw_ctx = (
                result.get("context")
                or result.get("retriever_result")
                or result.get("contexts")
                or []
            )
            retrieval_latency = result.get("retrieval_latency")
            llm_latency = result.get("llm_latency")
            llm_cost = result.get("llm_cost_usd") or 0.0
            cached = bool(result.get("cached"))
        else:
            answer = getattr(result, "answer", None) or str(result)
            raw_ctx = getattr(result, "retriever_result", None) or []
        contexts: list[str] = []
        # query_graph_rag returns {"answer", "context"} where `context` is
        # the RetrieverResult itself. Stringify the same way the existing
        # runner does so build_dataset's normalizer handles both feeds.
        if raw_ctx:
            try:
                # RetrieverResult exposes .items + .metadata via tuple iter
                for item in raw_ctx:
                    contexts.append(str(item))
            except TypeError:
                contexts = [str(raw_ctx)]
        return {"answer": answer, "contexts": contexts, "error": None, "retrieval_latency": retrieval_latency, "llm_latency": llm_latency, "llm_cost_usd": llm_cost, "cached": cached}
    except Exception as e:
        return {
            "answer": None,
            "contexts": [],
            "error": f"{type(e).__name__}: {e}",
            "retrieval_latency": None,
            "llm_latency": None,
            "llm_cost_usd": 0.0,
            "cached": False,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run GraphRAG against an arbitrary query JSON.")
    parser.add_argument("--queries", type=Path, default=DEFAULT_QUERIES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--skip-if-exists",
        dest="skip_if_exists",
        action="store_true",
        default=True,
        help="Skip the run if --output already exists (default).",
    )
    parser.add_argument(
        "--no-skip-if-exists",
        dest="skip_if_exists",
        action="store_false",
    )
    args = parser.parse_args(argv)

    if args.skip_if_exists and args.output.exists():
        print(f"[graphrag-runner] {args.output} already exists. Skipping.")
        print("                  (use --no-skip-if-exists to force a re-run)")
        return 0

    queries = _load_queries(args.queries)

    print("=" * 72)
    print(f" GraphRAG runner: {len(queries)} queries from {args.queries.name}")
    print(f" Domain: {DOMAIN}  |  Model: {GEN_MODEL}")
    print("=" * 72)

    try:
        from graph import Neo4jClient

        client = Neo4jClient()
        driver = client()
    except Exception as e:
        print(f"ERROR: could not connect to Neo4j: {e}")
        return 1

    results: list[dict[str, Any]] = []
    t_start = time.time()
    try:
        for i, q in enumerate(queries, 1):
            qid = q.get("id", f"Q{i:02d}")
            qclass = q.get("class", "")
            question = q.get("question", "")
            print(f"[{i:2d}/{len(queries)}] {qid} ({qclass})")
            print(f"         Q: {question[:80]}{'...' if len(question) > 80 else ''}")

            t0 = time.time()
            out = _run_one(driver, question)
            elapsed = time.time() - t0

            entry = {
                "id": qid,
                "class": qclass,
                "question": question,
                "graphrag_answer": out["answer"],
                "retrieved_contexts": out["contexts"],
                "error": out["error"],
                "retrieval_latency_seconds": out.get("retrieval_latency"),
                "llm_latency_seconds": out.get("llm_latency"),
                "latency_seconds": round(elapsed, 2),
                "llm_cost_usd": out.get("llm_cost_usd", 0.0),
                "cached": bool(out.get("cached", False)),
            }
            results.append(entry)

            if out["error"]:
                print(f"         ERROR: {out['error']}")
            else:
                ans = (out["answer"] or "").strip().replace("\n", " ")
                print(f"         A: {ans[:120]}{'...' if len(ans) > 120 else ''}")
                print(f"         ({len(out['contexts'])} ctx items, {entry['latency_seconds']:.1f}s)")
                if entry.get("retrieval_latency_seconds") is not None:
                    print(f"         (retrieval: {entry['retrieval_latency_seconds']:.3f}s, llm: {entry['llm_latency_seconds'] or 0.0:.3f}s)")
                if entry.get("llm_cost_usd"):
                    print(f"         (llm cost: ${entry['llm_cost_usd']:.6f})")
            print()

            if i % 5 == 0:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(
                    json.dumps(results, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
                print(f"    [checkpoint saved: {i} queries done]\n")

            time.sleep(SLEEP_BETWEEN_QUERIES)
    except Exception as e:
        print(f"FATAL during run: {type(e).__name__}: {e}")
        traceback.print_exc()
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(results, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        try:
            driver.close()
        except Exception:
            pass

    # Write simple cost summary for GraphRAG
    try:
        total_cost = sum((r.get("llm_cost_usd") or 0.0) for r in results)
        summary = {
            "system": "graphrag",
            "n_requests": len(results),
            "total_llm_cost_usd": total_cost,
            "avg_cost_per_request_usd": (total_cost / len(results)) if results else 0.0,
        }
        (REPO_ROOT / "eval_outputs" / "graphrag_llm_cost_summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except Exception:
        pass

    n_ok = sum(1 for r in results if not r["error"])
    n_err = len(results) - n_ok
    elapsed = time.time() - t_start

    print("=" * 72)
    print(f" DONE in {elapsed/60:.1f} min")
    print(f"   Success: {n_ok}/{len(results)}")
    print(f"   Errors:  {n_err}/{len(results)}")
    print(f"   Saved to: {args.output}")
    print("=" * 72)
    return 0 if n_err == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
