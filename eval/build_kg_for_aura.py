"""
eval/build_kg_for_aura.py
=========================

Non-interactive driver that rebuilds the Honeywell knowledge graph in
the active Neo4j instance (e.g. AuraDB Free) without going through the
Streamlit UI in `app.py`.

It reuses ONLY the exported helpers from `app.py` and `graph.py`; it
does NOT modify any protected file.

Steps:
  1. Read Honeywell .txt files from `data/`.
  2. Generate the RDF ontology with one LLM call (POML template).
  3. Validate / parse the TTL with rdflib.
  4. Convert the ontology to a GraphSchema.
  5. Call `build_knowledge_graph` (from graph.py) which uses
     `neo4j_graphrag.SimpleKGPipeline` to extract entities + write to Neo4j.
  6. Tag the new nodes with domain="honeywell_products" so
     `query_graph_rag` and `extraction_audit.py` can find them.

Run (uses OPENAI_API_KEY from .env, requires Aura URI/USER/PASS to be set):

    python eval/build_kg_for_aura.py

Estimated spend: ~$0.05 of OpenAI tokens (gpt-4o-mini + text-embedding-3-large).
Wall time: ~2-4 minutes depending on extraction LLM calls.
"""
from __future__ import annotations

import sys
import time
import traceback
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from config import OPENAI_API_KEY  # noqa: E402  (also loads .env)

# Public helpers from the existing app/graph modules — NOT modified.
from app import (  # noqa: E402
    call_prompt_1a,
    validate_ttl,
    build_document_block,
    count_tokens,
)
from graph import (  # noqa: E402
    Neo4jClient,
    ontology_to_schema,
    build_knowledge_graph,
    tag_new_nodes_with_domain,
)

DOMAIN = "honeywell_products"
GEN_MODEL = "gpt-4o-mini"
HONEYWELL_FILES = [
    REPO_ROOT / "data" / "honeywell_products.txt",
    REPO_ROOT / "data" / "product_catalog.txt",
]


def _section(title: str) -> None:
    print()
    print("=" * 72)
    print(f" {title}")
    print("=" * 72)


def main() -> int:
    if not OPENAI_API_KEY:
        print("ERROR: OPENAI_API_KEY missing from .env.")
        return 1
    if OPENAI_API_KEY.startswith("gsk_"):
        print("ERROR: OPENAI_API_KEY looks like a Groq key (gsk_...). The KG build needs a real OpenAI key.")
        return 1

    # ---- Step 1: Read Honeywell text -----------------------------------------
    _section("Step 1/6 — Loading Honeywell source documents")
    docs: list[dict] = []
    for p in HONEYWELL_FILES:
        if not p.exists():
            print(f"  WARN  missing file: {p}")
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if not text.strip():
            continue
        tokens = count_tokens(text)
        docs.append({"name": p.name, "text": text, "tokens": tokens})
        print(f"  OK    {p.name:<28} {len(text):>6} chars   ~{tokens} tokens")
    if not docs:
        print("ERROR: no Honeywell text files found under data/.")
        return 1
    total_tokens = sum(d["tokens"] for d in docs)
    print(f"  Total: {len(docs)} docs, {total_tokens} tokens")

    # ---- Step 2: Generate ontology -------------------------------------------
    _section(f"Step 2/6 — Generating ontology via {GEN_MODEL} (single pass)")
    from openai import OpenAI

    client = OpenAI(api_key=OPENAI_API_KEY)
    doc_block = build_document_block(docs)
    t0 = time.time()
    try:
        ttl_string = call_prompt_1a(client, GEN_MODEL, doc_block)
    except Exception as e:
        print(f"  FAIL ontology generation: {type(e).__name__}: {e}")
        traceback.print_exc()
        return 1
    print(f"  ontology TTL produced in {time.time()-t0:.1f}s, {len(ttl_string)} chars")

    # ---- Step 3: Validate TTL with rdflib ------------------------------------
    _section("Step 3/6 — Validating TTL with rdflib")
    is_valid, parsed_or_err = validate_ttl(ttl_string)
    if not is_valid:
        print(f"  FAIL TTL parse error: {parsed_or_err}")
        print("  (Ontology is invalid; running it through the validation prompt would require additional LLM calls. "
              "For this dataset the single-pass ontology has been reliable; if this fails, re-run via the Streamlit app.)")
        # Save the raw ontology for debugging
        debug_path = REPO_ROOT / "eval_outputs" / "ontology_failed.ttl"
        debug_path.parent.mkdir(exist_ok=True)
        debug_path.write_text(ttl_string, encoding="utf-8")
        print(f"  saved bad TTL to {debug_path}")
        return 1
    ttl_string = parsed_or_err
    print("  OK TTL valid.")

    # Save the ontology so it's reproducible / inspectable.
    onto_path = REPO_ROOT / "eval_outputs" / "honeywell_ontology.ttl"
    onto_path.parent.mkdir(exist_ok=True)
    onto_path.write_text(ttl_string, encoding="utf-8")
    print(f"  saved -> {onto_path}")

    # ---- Step 4: Ontology -> GraphSchema -------------------------------------
    _section("Step 4/6 — Converting ontology to neo4j-graphrag GraphSchema")
    schema = ontology_to_schema(ttl_string)
    print(
        f"  schema: {len(schema.node_types)} node types, "
        f"{len(schema.relationship_types)} relationship types, "
        f"{len(schema.patterns)} patterns"
    )

    # ---- Step 5: Build KG (this is the longest step) -------------------------
    _section(f"Step 5/6 — Building knowledge graph in Neo4j (LLM: {GEN_MODEL})")
    print("  This step:")
    print("    - splits each doc into 2500-token chunks (FixedSizeSplitter)")
    print("    - runs gpt-4o-mini extraction per chunk (constrained by ontology)")
    print("    - embeds each chunk with text-embedding-3-large")
    print("    - writes everything into Neo4j as Chunk + entity nodes + relationships")
    print()

    try:
        client_n4j = Neo4jClient()
        driver = client_n4j()
    except Exception as e:
        print(f"  FAIL connecting to Neo4j: {e}")
        return 1

    def on_doc_complete(done: int, total: int, name: str) -> None:
        print(f"  [{done}/{total}] finished extracting from: {name}")

    t0 = time.time()
    try:
        build_knowledge_graph(driver, schema, docs, GEN_MODEL, on_complete=on_doc_complete)
    except Exception as e:
        print(f"  FAIL KG build: {type(e).__name__}: {e}")
        traceback.print_exc()
        try:
            client_n4j.close()
        except Exception:
            pass
        return 1
    elapsed = time.time() - t0
    print(f"  OK KG build finished in {elapsed:.1f}s")

    # ---- Step 6: Tag domain --------------------------------------------------
    _section(f"Step 6/6 — Tagging untagged nodes with domain={DOMAIN!r}")
    try:
        tagged = tag_new_nodes_with_domain(driver, DOMAIN)
        print(f"  OK tagged {tagged} nodes.")
    except Exception as e:
        print(f"  FAIL tagging: {type(e).__name__}: {e}")
        client_n4j.close()
        return 1

    # ---- Verification --------------------------------------------------------
    _section("Verification — node + relationship counts in Aura")
    try:
        with driver.session() as s:
            entities = s.run(
                "MATCH (n {domain: $d}) RETURN count(n) AS c", d=DOMAIN
            ).single()["c"]
            chunks = s.run("MATCH (c:Chunk) RETURN count(c) AS c").single()["c"]
            rels = s.run(
                """
                MATCH (a)-[r]->(b)
                WHERE (a.domain = $d OR b.domain = $d) AND type(r) <> 'FROM_CHUNK'
                RETURN count(r) AS c
                """,
                d=DOMAIN,
            ).single()["c"]
            from_chunk = s.run(
                "MATCH (e {domain: $d})-[r:FROM_CHUNK]->(c:Chunk) RETURN count(r) AS c",
                d=DOMAIN,
            ).single()["c"]
        print(f"  Entities (domain={DOMAIN}):       {entities}")
        print(f"  Chunk nodes:                       {chunks}")
        print(f"  Semantic relationships:            {rels}")
        print(f"  FROM_CHUNK edges (entity->chunk):  {from_chunk}")
    except Exception as e:
        print(f"  WARN verification queries failed: {e}")
    finally:
        try:
            client_n4j.close()
        except Exception:
            pass

    print()
    print("=" * 72)
    print(" KG build complete. Next:")
    print("   1) python run_autoq_queries.py     (refresh GraphRAG cache)")
    print("   2) python eval/run_week2_pipeline.py")
    print("   3) python eval/run_week3_pipeline.py")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
