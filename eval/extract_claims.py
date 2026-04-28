"""
eval/extract_claims.py
======================

Light claims extraction over the Honeywell knowledge graph in Aura.

For each `Chunk` node tied to the `honeywell_products` domain, prompt
gpt-4o-mini to extract up to 5 atomic claim tuples of the form
(subject, predicate, object, evidence). Each claim is written into
Aura as:

    (chunk:Chunk)-[:HAS_CLAIM]->(:Claim {
        subject, predicate, object, evidence, domain
    })

This is a deliberate light pass: it satisfies the brief's wording
("entities, relationships, AND claims") without trying to replicate
Microsoft GraphRAG's heavyweight covariate model.

Idempotency
-----------
On every run, all `:Claim` nodes for the target domain are deleted
before re-extracting, so the output is always consistent with the
current set of chunks.

Outputs
-------
    eval_outputs/claims.csv
"""
from __future__ import annotations

import json
import sys
import time
import traceback
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402
from config import OPENAI_API_KEY  # noqa: E402

DOMAIN = "honeywell_products"
OUTPUT_CSV = EVAL_OUTPUTS_DIR / "claims.csv"
DEFAULT_MODEL = "gpt-4o-mini"
MAX_CLAIMS_PER_CHUNK = 5

_SYS_PROMPT = (
    "You are an information-extraction system. Given a text chunk you "
    "produce a list of atomic factual claims as JSON. Every claim must be "
    "directly supported by the chunk text. Return strict JSON only."
)

_USER_TEMPLATE = """Chunk text:

\"\"\"{chunk_text}\"\"\"

Extract up to {max_claims} atomic claims that are explicitly supported by the chunk.
Each claim has four fields:
  - subject:   the named entity, product, or concept the claim is about
  - predicate: a short verb phrase
  - object:    the value, attribute, or related entity
  - evidence:  a short verbatim quote from the chunk that supports the claim

Reply with a single JSON object:
  {{"claims": [{{"subject": "...", "predicate": "...", "object": "...", "evidence": "..."}}, ...]}}

Do not invent claims that are not supported by the chunk text. If the chunk
contains fewer than {max_claims} clearly stated facts, return only those.
Do not include any keys other than "claims" and do not wrap in markdown."""


def _connect():
    from graph import Neo4jClient  # noqa: WPS433

    return Neo4jClient()


def _fetch_chunks(driver) -> list[dict]:
    with driver.session() as s:
        rows = s.run(
            """
            MATCH (c:Chunk)
            OPTIONAL MATCH (e {domain: $d})-[:FROM_CHUNK]->(c)
            WITH c, count(e) AS ent_count
            RETURN elementId(c) AS id, c.text AS text, ent_count
            ORDER BY c.index, id
            """,
            d=DOMAIN,
        ).data()
    return [r for r in rows if (r.get("text") or "").strip()]


def _delete_existing_claims(driver) -> int:
    with driver.session() as s:
        rec = s.run(
            "MATCH (cl:Claim {domain: $d}) DETACH DELETE cl RETURN count(*) AS deleted",
            d=DOMAIN,
        ).single()
    return int(rec["deleted"]) if rec else 0


def _write_claims(driver, chunk_id: str, claims: list[dict]) -> int:
    if not claims:
        return 0
    cypher = """
    MATCH (c:Chunk) WHERE elementId(c) = $cid
    UNWIND $claims AS cl
    CREATE (c)-[:HAS_CLAIM]->(:Claim {
        subject:   cl.subject,
        predicate: cl.predicate,
        object:    cl.object,
        evidence:  cl.evidence,
        domain:    $d
    })
    """
    with driver.session() as s:
        s.run(cypher, cid=chunk_id, claims=claims, d=DOMAIN)
    return len(claims)


def _extract_for_chunk(client, model: str, chunk_text: str) -> list[dict]:
    """Single LLM call. Returns a list of claim dicts with the 4 keys."""
    user = _USER_TEMPLATE.format(chunk_text=chunk_text, max_claims=MAX_CLAIMS_PER_CHUNK)
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": _SYS_PROMPT},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object"},
        temperature=0,
        max_tokens=900,
    )
    raw = resp.choices[0].message.content or ""
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        return []
    items = obj.get("claims") or []
    cleaned: list[dict] = []
    for it in items[:MAX_CLAIMS_PER_CHUNK]:
        if not isinstance(it, dict):
            continue
        rec = {
            "subject": str(it.get("subject", "")).strip(),
            "predicate": str(it.get("predicate", "")).strip(),
            "object": str(it.get("object", "")).strip(),
            "evidence": str(it.get("evidence", "")).strip(),
        }
        if rec["subject"] and rec["predicate"] and rec["object"]:
            cleaned.append(rec)
    return cleaned


def main(model: str = DEFAULT_MODEL) -> int:
    if not OPENAI_API_KEY or OPENAI_API_KEY.startswith("gsk_"):
        print("ERROR: extract_claims needs a real OPENAI_API_KEY. Update .env.")
        return 1

    print("=" * 72)
    print(f" extract_claims — domain={DOMAIN}, model={model}")
    print("=" * 72)

    try:
        client_n4j = _connect()
        driver = client_n4j()
    except Exception as e:
        print(f"ERROR connecting to Neo4j: {e}")
        return 1

    try:
        deleted = _delete_existing_claims(driver)
        if deleted:
            print(f"[claims] deleted {deleted} existing Claim nodes (idempotent reset)")

        chunks = _fetch_chunks(driver)
        if not chunks:
            print("[claims] No Chunk nodes found in Aura. Run eval/build_kg_for_aura.py first.")
            return 1
        print(f"[claims] {len(chunks)} chunks to process.")

        from openai import OpenAI

        client = OpenAI(api_key=OPENAI_API_KEY)

        all_rows: list[dict] = []
        total_written = 0
        for i, ch in enumerate(chunks, 1):
            text = ch["text"]
            head = text[:60].replace("\n", " ")
            t0 = time.time()
            try:
                claims = _extract_for_chunk(client, model, text)
            except Exception as e:
                print(f"  [{i}/{len(chunks)}] FAIL {type(e).__name__}: {e}")
                continue
            written = _write_claims(driver, ch["id"], claims)
            total_written += written
            print(
                f"  [{i}/{len(chunks)}] chunk={ch['id'][-6:]}  ents={ch['ent_count']:>2}  "
                f"claims={written}  ({time.time()-t0:.1f}s)  head={head!r}"
            )
            for cl in claims:
                all_rows.append({"chunk_id": ch["id"], **cl})

        EVAL_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
        if all_rows:
            pd.DataFrame(all_rows).to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
        else:
            pd.DataFrame(columns=["chunk_id", "subject", "predicate", "object", "evidence"]).to_csv(
                OUTPUT_CSV, index=False, encoding="utf-8"
            )

        print()
        print(f"[claims] Total claims written: {total_written}")
        print(f"[claims] CSV: {OUTPUT_CSV}")
        print("=" * 72)
        return 0
    except Exception as e:
        print(f"FATAL: {type(e).__name__}: {e}")
        traceback.print_exc()
        return 1
    finally:
        try:
            client_n4j.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
