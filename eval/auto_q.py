"""
eval/auto_q.py
==============

AutoQ — automated benchmark query synthesis for GraphRAG.

Inspired by Microsoft's BenchmarkQED:
    https://www.microsoft.com/en-us/research/blog/benchmarkqed-automated-benchmarking-of-rag-systems/

We synthesize a balanced 30-query benchmark spread across the four AutoQ
classes by sampling chunks from the Honeywell knowledge graph (currently
in Aura) and prompting an LLM to author class-appropriate questions plus
grounded reference answers.

Class definitions (verbatim from the BenchmarkQED blog, restated):

    local_specific   - low-level facts about a single entity / chunk
    local_global     - collective answers about a small set of related entities
    global_specific  - specific answers about a high-level category
    global_thematic  - thematic synthesis across the whole corpus

Public API
----------
    synthesize_queries(n_per_class=(8,8,7,7), model="gpt-4o-mini") -> dict

Outputs
-------
    eval_outputs/honeywell_autoq_synthesized.json
        Same shape as honeywell_autoq_with_ground_truth.json:
            {dataset, total_queries, query_classes, queries:[{id,class,question,ground_truth}, ...]}

This module does NOT call the GraphRAG retriever — it only reads chunks
from Aura and writes a query JSON. The downstream
`eval/run_graphrag_on_queries.py` then runs GraphRAG against this set.
"""
from __future__ import annotations

import json
import random
import sys
import time
import traceback
from pathlib import Path
from typing import Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402
from config import OPENAI_API_KEY  # noqa: E402

DOMAIN = "honeywell_products"
OUTPUT_PATH = EVAL_OUTPUTS_DIR / "honeywell_autoq_synthesized.json"

CLASS_NAMES = ("local_specific", "local_global", "global_specific", "global_thematic")
DEFAULT_COUNTS: dict[str, int] = {
    "local_specific": 8,
    "local_global": 8,
    "global_specific": 7,
    "global_thematic": 7,
}


# ---------------------------------------------------------------------------
# Aura access
# ---------------------------------------------------------------------------
def _load_chunks_from_aura() -> list[dict]:
    """Pull every Chunk's text from Aura, plus its incident entity names."""
    from graph import Neo4jClient  # noqa: WPS433

    client = Neo4jClient()
    driver = client()
    try:
        with driver.session() as s:
            rows = s.run(
                """
                MATCH (c:Chunk)
                OPTIONAL MATCH (e {domain: $d})-[:FROM_CHUNK]->(c)
                WITH c, collect(DISTINCT e.name) AS ents
                RETURN elementId(c) AS id, c.text AS text, ents
                ORDER BY c.index, id
                """,
                d=DOMAIN,
            ).data()
    finally:
        client.close()
    chunks: list[dict] = []
    for r in rows:
        text = (r.get("text") or "").strip()
        if not text:
            continue
        ents = [e for e in (r.get("ents") or []) if e]
        chunks.append({"id": r["id"], "text": text, "entities": ents})
    return chunks


# ---------------------------------------------------------------------------
# Prompt templates
# ---------------------------------------------------------------------------
_SYS_PROMPT = (
    "You are an expert benchmark author for retrieval-augmented generation "
    "evaluation. You produce realistic user questions and grounded reference "
    "answers, given source documents. Always reply in strict JSON."
)

_PER_CLASS_INSTRUCTIONS = {
    "local_specific": (
        "Generate ONE *local-specific* question: a low-level factual lookup "
        "about a SINGLE entity or attribute that appears in the source. The "
        "answer must be present verbatim or near-verbatim in the source. "
        "Examples: 'What is the operating temperature range of X?', "
        "'What is the weight of Y?'."
    ),
    "local_global": (
        "Generate ONE *local-global* question: a question whose answer requires "
        "facts from MULTIPLE specific entities or products in the sources. "
        "Examples: 'Which products require a C-wire?', "
        "'Which thermostats run on AA batteries vs 24 VAC?'."
    ),
    "global_specific": (
        "Generate ONE *global-specific* question: a question that asks for a "
        "specific synthesis or comparison across a CATEGORY of products. "
        "Examples: 'Compare the connectivity options across Honeywell's "
        "thermostats.', 'Summarize the power requirements across the catalog.'."
    ),
    "global_thematic": (
        "Generate ONE *global-thematic* question: a question about a high-level "
        "theme, pattern, or design philosophy that emerges across the WHOLE "
        "corpus. Examples: 'What patterns do you see in how Honeywell "
        "approaches product safety?', 'What recurring engineering philosophies "
        "appear across the catalog?'."
    ),
}

_USER_TEMPLATE = """Source document(s):

{sources}

{instruction}

Reply with a single JSON object using EXACTLY these keys:
  "question": string
  "ground_truth": string (a thorough, factually-grounded reference answer drawing only on the source above; if multiple facts apply, list them concisely)

Do not include any other keys, prose, or markdown fences."""


# ---------------------------------------------------------------------------
# LLM call
# ---------------------------------------------------------------------------
def _generate_one(
    client,
    model: str,
    cls: str,
    sources_text: str,
) -> tuple[str, str] | None:
    """Make one synthesis call; return (question, ground_truth) or None on failure."""
    user = _USER_TEMPLATE.format(
        sources=sources_text,
        instruction=_PER_CLASS_INSTRUCTIONS[cls],
    )
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _SYS_PROMPT},
                {"role": "user", "content": user},
            ],
            response_format={"type": "json_object"},
            temperature=0.4,
            max_tokens=500,
        )
        raw = resp.choices[0].message.content or ""
        obj = json.loads(raw)
        q = (obj.get("question") or "").strip()
        gt = (obj.get("ground_truth") or "").strip()
        if not q or not gt:
            return None
        return q, gt
    except Exception as e:  # pragma: no cover - defensive
        print(f"  [auto_q] WARN synthesis call failed for {cls}: {type(e).__name__}: {e}")
        return None


# ---------------------------------------------------------------------------
# Sampling strategies
# ---------------------------------------------------------------------------
def _format_sources(chunks: Sequence[dict]) -> str:
    parts = []
    for i, c in enumerate(chunks, 1):
        ents = ", ".join(c.get("entities") or []) or "(none extracted)"
        parts.append(
            f"--- Chunk {i} (entities: {ents}) ---\n{c['text']}"
        )
    return "\n\n".join(parts)


def _pick_chunks_for_class(cls: str, chunks: list[dict], rng: random.Random) -> list[dict]:
    n = len(chunks)
    if n == 0:
        return []
    if cls == "local_specific":
        return [rng.choice(chunks)]
    if cls == "local_global":
        k = min(3, max(2, n // 3))
        return rng.sample(chunks, min(k, n))
    if cls == "global_specific":
        k = min(5, max(3, n // 2))
        return rng.sample(chunks, min(k, n))
    if cls == "global_thematic":
        k = min(7, n)
        return rng.sample(chunks, k)
    raise ValueError(f"unknown class: {cls}")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def synthesize_queries(
    counts: dict[str, int] | None = None,
    model: str = "gpt-4o-mini",
    seed: int = 42,
) -> dict:
    """Run the full AutoQ synthesis pass and write the output JSON."""
    counts = dict(counts or DEFAULT_COUNTS)

    if not OPENAI_API_KEY or OPENAI_API_KEY.startswith("gsk_"):
        raise RuntimeError(
            "AutoQ needs a real OPENAI_API_KEY (gpt-4o-mini for synthesis). "
            "Update .env and re-run."
        )

    print("=" * 72)
    print(" AutoQ — synthesizing benchmark queries")
    print("=" * 72)

    print("[auto_q] Loading chunks from Aura...")
    chunks = _load_chunks_from_aura()
    if not chunks:
        raise RuntimeError(
            "No Chunk nodes found in Aura. Run `python eval/build_kg_for_aura.py` first."
        )
    print(f"[auto_q] {len(chunks)} chunks loaded.")
    for c in chunks:
        head = c["text"][:80].replace("\n", " ")
        print(f"   - id={c['id'][-6:]:<6}  ents={len(c['entities']):>2}  head={head!r}")

    from openai import OpenAI

    client = OpenAI(api_key=OPENAI_API_KEY)
    rng = random.Random(seed)

    queries: list[dict] = []
    qid = 1
    for cls in CLASS_NAMES:
        target = counts.get(cls, 0)
        if target <= 0:
            continue
        produced = 0
        attempts = 0
        max_attempts = target * 4
        seen_questions: set[str] = set()
        print(f"\n[auto_q] class={cls}  target={target}")
        while produced < target and attempts < max_attempts:
            attempts += 1
            picked = _pick_chunks_for_class(cls, chunks, rng)
            sources_text = _format_sources(picked)
            t0 = time.time()
            result = _generate_one(client, model, cls, sources_text)
            dt = time.time() - t0
            if not result:
                print(f"  attempt {attempts} -> FAIL ({dt:.1f}s)")
                continue
            q, gt = result
            qkey = q.lower().strip()
            if qkey in seen_questions:
                print(f"  attempt {attempts} -> duplicate, skip")
                continue
            seen_questions.add(qkey)

            queries.append(
                {
                    "id": f"AQ{qid:02d}",
                    "class": cls,
                    "question": q,
                    "ground_truth": gt,
                    "source_chunk_ids": [c["id"] for c in picked],
                }
            )
            print(f"  attempt {attempts} -> OK  ({dt:.1f}s)  Q: {q[:80]}{'...' if len(q) > 80 else ''}")
            qid += 1
            produced += 1
        if produced < target:
            print(
                f"  WARN class {cls}: produced only {produced}/{target} after {attempts} attempts."
            )

    out = {
        "dataset": "honeywell_products",
        "synthesizer": f"AutoQ (eval/auto_q.py, model={model})",
        "total_queries": len(queries),
        "source_document": "data/honeywell_products.txt + data/product_catalog.txt (via Aura chunks)",
        "ground_truth_methodology": (
            "Synthesized via gpt-4o-mini given the source chunk(s) for each query class. "
            "Class definitions follow Microsoft BenchmarkQED's AutoQ taxonomy."
        ),
        "query_classes": {
            "local_specific": "Fact lookup within a single product/entity",
            "local_global": "A specific fact that spans multiple products",
            "global_specific": "Synthesis across a category or subset",
            "global_thematic": "Patterns or themes across the entire corpus",
        },
        "queries": queries,
    }

    EVAL_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print()
    print(f"[auto_q] Saved {len(queries)} synthesized queries -> {OUTPUT_PATH}")
    print("=" * 72)
    return out


def main() -> int:
    try:
        synthesize_queries()
        return 0
    except Exception as e:
        print(f"[auto_q] FATAL: {type(e).__name__}: {e}")
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
