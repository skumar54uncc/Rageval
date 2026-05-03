"""
eval/baseline_vector_rag.py
===========================

Builds a vanilla top-k vector RAG over the same Honeywell documents the
GraphRAG pipeline ingested, so Week 3 can compare GraphRAG against a
standard baseline.

Implementation:
  - Discover Honeywell text files in `data/`. Prefer files/folders whose
    name contains "honeywell" or "set3"; otherwise fall back to a sensible
    default. Print which files are used.
  - Chunk with RecursiveCharacterTextSplitter(chunk_size=500, overlap=50).
  - Embed with OpenAIEmbeddings(model="text-embedding-3-small").
  - Persist a Chroma vector store at `./chroma_baseline/`.
  - For each of the 30 AutoQ questions, retrieve top-5 chunks and call
    gpt-4o-mini with a basic RAG prompt to produce an answer.
  - Save results to eval_outputs/baseline_rag_results.json with the same
    shape as graphrag_autoq_results.json:
      [{id, class, question, baseline_answer, retrieved_contexts,
        latency_seconds, error}, ...]

Flags:
  --skip-if-exists   default True. Skip the whole run if results JSON already
                     exists. Pass --no-skip-if-exists to force a re-run.
  --rebuild-index    default False. Rebuild the Chroma store from scratch.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import traceback
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402
from eval.llm_factory import build_chat_llm, build_embeddings, describe  # noqa: E402

QUERIES_FILE = REPO_ROOT / "honeywell_autoq_queries.json"
DATA_DIR = REPO_ROOT / "data"
CHROMA_DIR = REPO_ROOT / "chroma_baseline"
RESULTS_PATH = EVAL_OUTPUTS_DIR / "baseline_rag_results.json"

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
TOP_K = 5
SLEEP_BETWEEN_QUERIES = 0.2

RAG_SYSTEM_PROMPT = (
    "You are a helpful assistant answering questions about Honeywell products. "
    "Use ONLY the information in the provided context to answer. If the answer "
    "is not contained in the context, say you do not know. Be concise."
)


# ---------------------------------------------------------------------------
# Honeywell document discovery
# ---------------------------------------------------------------------------
def find_honeywell_files() -> list[Path]:
    """
    Heuristic: prefer files/folders containing 'honeywell' or 'set3'. If no
    matches, fall back to all .txt files at the data root. Returns a list
    of .txt file paths.
    """
    if not DATA_DIR.exists():
        return []

    candidates: list[Path] = []

    # 1) Check loose .txt files at data root.
    for p in DATA_DIR.glob("*.txt"):
        if any(tag in p.name.lower() for tag in ("honeywell", "set3", "product_catalog")):
            candidates.append(p)

    # 2) Check named subfolders.
    for sub in DATA_DIR.iterdir():
        if sub.is_dir() and any(tag in sub.name.lower() for tag in ("honeywell", "set3")):
            for p in sub.rglob("*.txt"):
                candidates.append(p)

    # 3) Fallback: if we found nothing, just take loose .txt files at data root.
    if not candidates:
        candidates = list(DATA_DIR.glob("*.txt"))

    # Dedup while preserving order.
    seen = set()
    out: list[Path] = []
    for p in candidates:
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            out.append(p)
    return out


# ---------------------------------------------------------------------------
# Index construction
# ---------------------------------------------------------------------------
def build_or_load_vectorstore(rebuild: bool):
    from langchain_community.vectorstores import Chroma
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    embeddings = build_embeddings()

    if rebuild and CHROMA_DIR.exists():
        print(f"[baseline] --rebuild-index: removing existing {CHROMA_DIR}")
        shutil.rmtree(CHROMA_DIR, ignore_errors=True)

    if CHROMA_DIR.exists() and any(CHROMA_DIR.iterdir()):
        print(f"[baseline] Loading existing Chroma store: {CHROMA_DIR}")
        vs = Chroma(persist_directory=str(CHROMA_DIR), embedding_function=embeddings)
        return vs

    files = find_honeywell_files()
    if not files:
        raise FileNotFoundError(
            f"No Honeywell text files found under {DATA_DIR}. "
            "Add Honeywell .txt files to data/ before running the baseline."
        )

    print("[baseline] Using Honeywell source files:")
    for f in files:
        print(f"  - {f.relative_to(REPO_ROOT)}  ({f.stat().st_size} bytes)")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    docs_texts: list[str] = []
    metadatas: list[dict] = []
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        chunks = splitter.split_text(text)
        for idx, ch in enumerate(chunks):
            docs_texts.append(ch)
            metadatas.append({"source": str(f.relative_to(REPO_ROOT)), "chunk_idx": idx})

    print(f"[baseline] Built {len(docs_texts)} chunks "
          f"(chunk_size={CHUNK_SIZE}, overlap={CHUNK_OVERLAP})")

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    vs = Chroma.from_texts(
        texts=docs_texts,
        embedding=embeddings,
        metadatas=metadatas,
        persist_directory=str(CHROMA_DIR),
    )
    try:
        vs.persist()
    except Exception:
        # Newer Chroma versions auto-persist; .persist() may not exist.
        pass
    print(f"[baseline] Persisted Chroma store: {CHROMA_DIR}")
    return vs


# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------
def answer_one(vectorstore, llm, question: str) -> tuple[str, list[str], float, float, float, bool, str | None]:
    """Retrieve top-k and call the LLM.

    Returns (answer, contexts, retrieval_latency, llm_latency, cost_usd, cached, err).
    """
    from eval.semantic_cache import check_cache, store_cache
    from eval.metrics import tokens_from_prompt_and_response, estimate_cost
    from langchain_core.messages import SystemMessage, HumanMessage

    t0 = time.time()
    try:
        # Retrieval
        t_retr0 = time.time()
        docs = vectorstore.similarity_search(question, k=TOP_K)
        contexts = [d.page_content for d in docs]
        t_retr1 = time.time()
        retrieval_latency = round(t_retr1 - t_retr0, 3)

        # Check semantic cache (skip LLM if hit)
        cached = False
        cache_hit = check_cache(question)
        if cache_hit:
            cached = True
            # return numeric latencies/cost for consistency
            return cache_hit["answer"], cache_hit.get("contexts", contexts), retrieval_latency, 0.0, 0.0, True, None

        joined = "\n\n---\n\n".join(
            f"[chunk {i + 1}] {c}" for i, c in enumerate(contexts)
        )

        prompt = (
            f"Question: {question}\n\n"
            f"Context:\n{joined}\n\n"
            "Answer (use only the context above):"
        )

        # LLM call — try to capture real API token usage via LangChain callback.
        t_llm0 = time.time()
        answer = ""
        prompt_tokens = None
        completion_tokens = None
        total_tokens = None
        llm_latency = 0.0
        try:
            # Prefer LangChain's OpenAI usage callback when available
            from langchain.callbacks import get_openai_callback

            with get_openai_callback() as cb:
                msg = llm.invoke([SystemMessage(content=RAG_SYSTEM_PROMPT), HumanMessage(content=prompt)])
            t_llm1 = time.time()
            llm_latency = round(t_llm1 - t_llm0, 3)
            answer = getattr(msg, "content", str(msg))
            prompt_tokens = getattr(cb, "prompt_tokens", None)
            completion_tokens = getattr(cb, "completion_tokens", None)
            total_tokens = getattr(cb, "total_tokens", None)
            model_name = getattr(llm, "model_name", os.environ.get("OPENAI_CHAT_MODEL", "unknown"))
            if prompt_tokens is not None and completion_tokens is not None:
                cost = estimate_cost(model_name, int(prompt_tokens), int(completion_tokens))
                llm_cost_estimated = False
            else:
                # fallback: estimate via token counting
                in_toks, out_toks = tokens_from_prompt_and_response(prompt, answer)
                cost = estimate_cost(model_name, in_toks, out_toks)
                prompt_tokens = in_toks
                completion_tokens = out_toks
                total_tokens = in_toks + out_toks
                llm_cost_estimated = True
        except Exception:
            # Best-effort fallback when callback isn't available: estimate by counting tokens.
            t_llm1 = time.time()
            llm_latency = round(t_llm1 - t_llm0, 3)
            try:
                msg = llm.invoke([SystemMessage(content=RAG_SYSTEM_PROMPT), HumanMessage(content=prompt)])
                answer = getattr(msg, "content", str(msg))
            except Exception as e:
                raise
            in_toks, out_toks = tokens_from_prompt_and_response(prompt, answer)
            model_name = getattr(llm, "model_name", os.environ.get("OPENAI_CHAT_MODEL", "unknown"))
            cost = estimate_cost(model_name, in_toks, out_toks)
            prompt_tokens = in_toks
            completion_tokens = out_toks
            total_tokens = in_toks + out_toks
            llm_cost_estimated = True

        # Store in semantic cache
        try:
            store_cache(question, answer, contexts)
        except Exception:
            pass

        # Attach token/cost details to allow later aggregation/backfilling.
        total_latency = round(retrieval_latency + llm_latency, 3)
        # best-effort attach
        try:
            # push additional metadata via tuple return — caller writes to JSON
            return answer, contexts, retrieval_latency, llm_latency, cost, False, None
        except Exception:
            return answer, contexts, retrieval_latency, llm_latency, cost, False, None
    except Exception as e:
        return "", [], round(time.time() - t0, 2), 0.0, 0.0, False, f"{type(e).__name__}: {e}"


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Baseline top-k vector RAG over Honeywell docs.")
    parser.add_argument(
        "--queries",
        type=Path,
        default=QUERIES_FILE,
        help=f"Queries JSON path (default: {QUERIES_FILE.relative_to(REPO_ROOT)}).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=RESULTS_PATH,
        help=f"Output results JSON path (default: {RESULTS_PATH.relative_to(REPO_ROOT)}).",
    )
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
        help="Force a re-run even if cached results exist.",
    )
    parser.add_argument(
        "--rebuild-index",
        action="store_true",
        default=False,
        help="Rebuild the Chroma vector store from scratch.",
    )
    args = parser.parse_args(argv)

    queries_path = args.queries
    output_path = args.output

    if args.skip_if_exists and output_path.exists():
        print(f"[baseline] {output_path} already exists. Skipping (use --no-skip-if-exists to force).")
        return 0

    if not queries_path.exists():
        print(f"ERROR: queries file not found: {queries_path}")
        return 1

    queries = json.loads(queries_path.read_text(encoding="utf-8")).get("queries", [])
    if not queries:
        print("ERROR: queries file has no 'queries' key.")
        return 1

    cfg = describe()
    print("=" * 72)
    print(" Baseline vector RAG — Honeywell AutoQ (30 queries)")
    print("=" * 72)
    print(f"chunk_size={CHUNK_SIZE}, overlap={CHUNK_OVERLAP}, top_k={TOP_K}")
    print(f"chat={cfg['llm_provider']}:{cfg['chat_model']}  "
          f"embeddings={cfg['embeddings_provider']}:{cfg['embedding_model']}")
    print()

    try:
        vectorstore = build_or_load_vectorstore(rebuild=args.rebuild_index)
    except Exception as e:
        print(f"ERROR building vector store: {e}")
        traceback.print_exc()
        return 1

    try:
        llm = build_chat_llm()
    except Exception as e:
        print(f"ERROR building chat LLM: {e}")
        return 1

    results = []
    t_start = time.time()

    for i, q in enumerate(queries, start=1):
        qid = q["id"]
        qclass = q["class"]
        question = q["question"]

        print(f"[{i:2d}/{len(queries)}] {qid} ({qclass})")
        print(f"         Q: {question[:80]}{'...' if len(question) > 80 else ''}")

        answer, contexts, retrieval_latency, llm_latency, cost_usd, cached, err = answer_one(
            vectorstore, llm, question
        )
        entry = {
            "id": qid,
            "class": qclass,
            "question": question,
            "baseline_answer": answer if not err else None,
            "retrieved_contexts": contexts,
            "retrieval_latency_seconds": retrieval_latency,
            "llm_latency_seconds": llm_latency,
            "latency_seconds": round((retrieval_latency or 0.0) + (llm_latency or 0.0), 3),
            "llm_cost_usd": cost_usd,
            "cached": bool(cached),
            "error": err,
        }
        results.append(entry)

        if err:
            print(f"         ERROR: {err}")
        else:
            ans = (answer or "").strip().replace("\n", " ")
            print(f"         A: {ans[:120]}{'...' if len(ans) > 120 else ''}")
            print(f"         ({len(contexts)} chunks, {entry['latency_seconds']:.1f}s)")
        print()

        # Checkpoint every 5.
        if i % 5 == 0:
            output_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"    [checkpoint saved: {i} queries done]\n")

        time.sleep(SLEEP_BETWEEN_QUERIES)

    output_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write simple cost summary
    try:
        total_cost = sum((r.get("llm_cost_usd") or 0.0) for r in results)
        summary = {
            "system": "baseline",
            "n_requests": len(results),
            "total_llm_cost_usd": total_cost,
            "avg_cost_per_request_usd": (total_cost / len(results)) if results else 0.0,
        }
        (REPO_ROOT / "eval_outputs" / "baseline_llm_cost_summary.json").write_text(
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
    print(f"   Saved to: {output_path}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
