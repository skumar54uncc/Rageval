"""
eval/extraction_audit.py
========================

Surfaces the entity / relationship extraction work that the GraphRAG
pipeline already performed in Neo4j for the `honeywell_products` domain.

Week 2 brief explicitly asks for "TextUnits + entities + relationships +
claims" as a deliverable, so this script:

  - counts nodes per label (entities + chunks)
  - counts relationships per type
  - counts text units (Chunk nodes)
  - lists the top 20 most-connected entities by degree
  - lists 5 sample triples (entity --rel--> entity)

Outputs (under `eval_outputs/`):
  - graph_extraction_summary.json
  - graph_entity_counts.csv
  - sample_triples.csv

If Neo4j is not reachable, prints a clear error message and exits with
code 1 (without crashing with a stack trace).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402

DOMAIN = "honeywell_products"

SUMMARY_JSON = EVAL_OUTPUTS_DIR / "graph_extraction_summary.json"
ENTITY_COUNTS_CSV = EVAL_OUTPUTS_DIR / "graph_entity_counts.csv"
SAMPLE_TRIPLES_CSV = EVAL_OUTPUTS_DIR / "sample_triples.csv"
SAMPLE_CLAIMS_CSV = EVAL_OUTPUTS_DIR / "sample_claims.csv"


def _print_neo4j_error(detail: str) -> None:
    print()
    print("=" * 72)
    print(" Neo4j connection failed")
    print("=" * 72)
    print("This script needs your Neo4j database to be running so it can read")
    print("the extracted entities, relationships and chunks for the domain")
    print(f"`{DOMAIN}`.")
    print()
    print("To fix:")
    print("  1. Open Neo4j Desktop and START your local database.")
    print("  2. Confirm .env has correct NEO4J_URI / NEO4J_USERNAME / NEO4J_PASSWORD.")
    print("  3. Re-run: python eval/extraction_audit.py")
    print()
    print(f"Detail: {detail}")
    print("=" * 72)


def _print_table(title: str, headers: list[str], rows: list[list]) -> None:
    print()
    print(title)
    if not rows:
        print("  (no rows)")
        return
    widths = [len(h) for h in headers]
    for r in rows:
        for i, c in enumerate(r):
            widths[i] = max(widths[i], len(str(c)))
    fmt = "  " + "  ".join("{:<" + str(w) + "}" for w in widths)
    print(fmt.format(*headers))
    print("  " + "  ".join("-" * w for w in widths))
    for r in rows:
        print(fmt.format(*[str(c) for c in r]))


def main() -> int:
    EVAL_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    try:
        from graph import Neo4jClient  # noqa: WPS433 (intentional local import)
    except Exception as e:  # pragma: no cover - defensive
        _print_neo4j_error(f"could not import Neo4jClient from graph.py: {e}")
        return 1

    try:
        client = Neo4jClient()
        driver = client()
    except Exception as e:
        _print_neo4j_error(str(e))
        return 1

    summary: dict = {"domain": DOMAIN}

    try:
        with driver.session() as session:
            # ---- node label counts (entities only, by domain) ----
            entity_label_rows = session.run(
                """
                MATCH (n {domain: $domain})
                UNWIND labels(n) AS lbl
                RETURN lbl AS label, count(*) AS cnt
                ORDER BY cnt DESC
                """,
                domain=DOMAIN,
            ).data()

            # ---- chunk count (Chunk nodes are NOT tagged with `domain` in this pipeline) ----
            chunk_count_rec = session.run(
                "MATCH (c:Chunk) RETURN count(c) AS cnt"
            ).single()
            chunk_count = chunk_count_rec["cnt"] if chunk_count_rec else 0

            # ---- relationships per type, anchored to domain entities ----
            # Filter so at least one endpoint is in the target domain. Excludes the
            # FROM_CHUNK plumbing edge which is a structural artifact, not a
            # real semantic relationship.
            rel_rows = session.run(
                """
                MATCH (a)-[r]->(b)
                WHERE (a.domain = $domain OR b.domain = $domain)
                  AND type(r) <> 'FROM_CHUNK'
                RETURN type(r) AS rel_type, count(*) AS cnt
                ORDER BY cnt DESC
                """,
                domain=DOMAIN,
            ).data()

            from_chunk_rec = session.run(
                """
                MATCH (e {domain: $domain})-[r:FROM_CHUNK]->(c:Chunk)
                RETURN count(r) AS cnt
                """,
                domain=DOMAIN,
            ).single()
            from_chunk_count = from_chunk_rec["cnt"] if from_chunk_rec else 0

            # ---- top-20 most-connected entities ----
            top_entities_rows = session.run(
                """
                MATCH (n {domain: $domain})
                OPTIONAL MATCH (n)-[r]-()
                WHERE type(r) <> 'FROM_CHUNK'
                WITH n, count(r) AS degree
                RETURN coalesce(n.name, n.id, elementId(n)) AS name,
                       labels(n) AS labels,
                       degree
                ORDER BY degree DESC
                LIMIT 20
                """,
                domain=DOMAIN,
            ).data()

            # ---- 5 sample triples ----
            sample_triple_rows = session.run(
                """
                MATCH (a {domain: $domain})-[r]->(b {domain: $domain})
                WHERE type(r) <> 'FROM_CHUNK'
                RETURN coalesce(a.name, a.id, elementId(a)) AS source,
                       type(r) AS relationship,
                       coalesce(b.name, b.id, elementId(b)) AS target
                LIMIT 5
                """,
                domain=DOMAIN,
            ).data()

            total_entity_nodes_rec = session.run(
                "MATCH (n {domain: $domain}) RETURN count(n) AS cnt",
                domain=DOMAIN,
            ).single()
            total_entity_nodes = (
                total_entity_nodes_rec["cnt"] if total_entity_nodes_rec else 0
            )

            # ---- claims (light pass written by eval/extract_claims.py) ------
            claim_count_rec = session.run(
                "MATCH (cl:Claim {domain: $domain}) RETURN count(cl) AS cnt",
                domain=DOMAIN,
            ).single()
            claim_count = claim_count_rec["cnt"] if claim_count_rec else 0

            sample_claim_rows = session.run(
                """
                MATCH (c:Chunk)-[:HAS_CLAIM]->(cl:Claim {domain: $domain})
                RETURN cl.subject   AS subject,
                       cl.predicate AS predicate,
                       cl.object    AS object,
                       cl.evidence  AS evidence
                LIMIT 5
                """,
                domain=DOMAIN,
            ).data()
    except Exception as e:
        _print_neo4j_error(f"Cypher query failed: {e}")
        try:
            client.close()
        except Exception:
            pass
        return 1

    try:
        client.close()
    except Exception:
        pass

    summary["total_entity_nodes"] = total_entity_nodes
    summary["total_chunks"] = chunk_count
    summary["total_from_chunk_edges"] = from_chunk_count
    summary["total_claims"] = claim_count
    summary["entity_labels"] = entity_label_rows
    summary["relationship_types"] = rel_rows
    summary["top_entities_by_degree"] = top_entities_rows
    summary["sample_triples"] = sample_triple_rows
    summary["sample_claims"] = sample_claim_rows

    SUMMARY_JSON.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    pd.DataFrame(entity_label_rows).to_csv(ENTITY_COUNTS_CSV, index=False, encoding="utf-8")
    pd.DataFrame(sample_triple_rows).to_csv(SAMPLE_TRIPLES_CSV, index=False, encoding="utf-8")
    pd.DataFrame(sample_claim_rows).to_csv(SAMPLE_CLAIMS_CSV, index=False, encoding="utf-8")

    print("=" * 72)
    print(" Graph extraction audit — domain:", DOMAIN)
    print("=" * 72)
    print(f"Total entity nodes (domain={DOMAIN}): {total_entity_nodes}")
    print(f"Total Chunk nodes (text units):       {chunk_count}")
    print(f"Total FROM_CHUNK edges (entity->chunk): {from_chunk_count}")
    print(f"Total Claim nodes (light pass):        {claim_count}")

    _print_table(
        "Entity counts by label:",
        ["label", "count"],
        [[r["label"], r["cnt"]] for r in entity_label_rows],
    )

    _print_table(
        "Relationships by type (excluding FROM_CHUNK):",
        ["relationship", "count"],
        [[r["rel_type"], r["cnt"]] for r in rel_rows],
    )

    _print_table(
        "Top 20 most-connected entities:",
        ["name", "labels", "degree"],
        [
            [r["name"], "/".join(r["labels"] or []), r["degree"]]
            for r in top_entities_rows
        ],
    )

    _print_table(
        "Sample triples (5):",
        ["source", "relationship", "target"],
        [[r["source"], r["relationship"], r["target"]] for r in sample_triple_rows],
    )

    _print_table(
        "Sample claims (5):",
        ["subject", "predicate", "object", "evidence"],
        [
            [
                r["subject"],
                r["predicate"],
                r["object"],
                (r["evidence"] or "")[:60] + ("..." if len(r["evidence"] or "") > 60 else ""),
            ]
            for r in sample_claim_rows
        ],
    )

    print()
    print("Saved:")
    print(f"  - {SUMMARY_JSON}")
    print(f"  - {ENTITY_COUNTS_CSV}")
    print(f"  - {SAMPLE_TRIPLES_CSV}")
    print(f"  - {SAMPLE_CLAIMS_CSV}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
