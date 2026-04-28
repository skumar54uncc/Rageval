# `eval/` — GraphEval-Ragas evaluation harness

This package implements the Week 2 + Week 3 GraphEval-Ragas brief on
top of the existing GraphRAG pipeline. It is **purely additive** — it
does NOT modify `app.py`, `graph.py`, `config.py`,
`run_autoq_queries.py`, or any of the original AutoQ JSON / CSV files.

All artifacts are written to `eval_outputs/` at the repo root.

## Why this exists

- **Week 2** — process Honeywell text into TextUnits + entities +
  relationships + claims; implement AutoQ to synthesize benchmark
  queries; build a Ragas `EvaluationDataset` of `SingleTurnSample`
  objects.
- **Week 3** — run four Ragas metrics (Faithfulness, AnswerRelevancy,
  LLMContextPrecisionWithReference, ContextEntityRecall) on GraphRAG,
  build a top-k vector RAG baseline, run the same four metrics on it,
  compare per-question, compute win rate by AutoQ class, and export a
  pandas DataFrame plus a brief-compliant report.

## Prereqs

1. `pip install -r requirements.txt`.
2. A running Neo4j (Aura Free / Docker / Desktop) with `NEO4J_URI`,
   `NEO4J_USERNAME`, `NEO4J_PASSWORD` in `.env`.
3. A chat LLM + embeddings provider — see [Provider configuration](#provider-configuration) below.
4. If the Aura instance is empty, run the one-time `eval/build_kg_for_aura.py`
   to build the Honeywell knowledge graph (entities + relationships + chunks).

## Pipeline at a glance

```
            ┌────────────────────────────────────────────────────────────┐
            │ data/honeywell_products.txt + product_catalog.txt          │
            └────────────────────┬───────────────────────────────────────┘
                                 │  build_kg_for_aura.py  (one-time)
                                 ▼
                    ┌──────────────────────────┐
                    │ Aura KG (Cypher 25)      │
                    │  • Chunk (TextUnits)     │
                    │  • Entity / Product / .. │
                    │  • semantic relationships│
                    │  • :Claim ←extract_claims│
                    └──────┬─────────┬─────────┘
                           │         │
              auto_q.py    │         │   honeywell_autoq_queries.json
        (synth 30 queries) │         │   (hand-written, w/ ground_truth)
                           ▼         ▼
       run_graphrag_on_queries.py    run_autoq_queries.py
                  │                            │
                  ▼                            ▼
   graphrag_autoq_synthesized        graphrag_autoq_results.json
       _results.json                            │
                  │                            │
                  └──────── build_dataset.py ──┤
                                               ▼
                            Ragas EvaluationDataset (SingleTurnSample×30)
                                               │
                                run_ragas_metrics.py (4 metrics)
                                run_ragas_on_baseline.py (4 metrics)
                                               │
                              compare_graphrag_vs_baseline.py
                                               │
                                  visualize_results.py + render_report.py
```

## Provider configuration

`eval/llm_factory.py` reads `.env` and builds the chat LLM +
embeddings without touching any protected file.

### Recommended (current default) — OpenAI chat + DigitalOcean embeddings

```bash
# .env
LLM_PROVIDER=openai
EMBEDDINGS_PROVIDER=digitalocean

OPENAI_API_KEY=sk-...
OPENAI_CHAT_MODEL=gpt-4o-mini

DO_API_KEY=sk-do-...
DO_BASE_URL=https://inference.do-ai.run/v1
DO_EMBEDDING_MODEL=gte-large-en-v1.5
```

OpenAI `gpt-4o-mini` matches the original brief and avoids the per-minute
rate limits we hit on DigitalOcean Llama-70B during long Ragas runs.
DigitalOcean's `gte-large-en-v1.5` is a free, reliable 1024-dim embedder
that handles both the baseline RAG vector store and Ragas embedding-based
metrics.

### Alternative — DigitalOcean for everything (free)

```bash
LLM_PROVIDER=digitalocean
EMBEDDINGS_PROVIDER=digitalocean
DO_API_KEY=sk-do-...
DO_CHAT_MODEL=llama3.3-70b-instruct
DO_EMBEDDING_MODEL=gte-large-en-v1.5
```

Watch out: long Ragas runs may hit DO per-minute rate limits with this
config; some rows will get NaN scores. Re-running usually clears it.

### Alternative — Groq chat + free local HuggingFace embeddings

```bash
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_...
EMBEDDINGS_PROVIDER=huggingface
HF_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

> **Important caveat about the GraphRAG-side scripts.**
> `run_autoq_queries.py` at the repo root and `graph.py` are protected
> from modification and hardcode OpenAI (`text-embedding-3-large`,
> `gpt-4o-mini`). They cannot be re-run on Groq or DigitalOcean.
> Whatever provider configuration you pick for `eval/`, you still need a
> real OpenAI key for the GraphRAG cache refresh + `eval/build_kg_for_aura.py`.

## Pre-flight check

Run this any time the environment changes; it only makes a couple of cheap calls:

```bash
python eval/_check_all.py
```

It verifies (1) Aura connection + auth, (2) DigitalOcean chat + embeddings,
(3) OpenAI chat + embeddings.

## Week 2

```bash
python eval/run_week2_pipeline.py
```

Runs:

1. **build_dataset (hand-written)** — joins ground truth + GraphRAG
   outputs, drops bad rows, builds a Ragas `EvaluationDataset`, prints a
   sanity sample.
2. **extraction_audit** — connects to Neo4j and summarises the extracted
   entities / relationships / chunks / claims for the
   `honeywell_products` domain.
3. **extract_claims** — light claims extraction over Aura's chunks
   (per-chunk `(subject, predicate, object, evidence)` tuples written
   as `:Claim` nodes attached to their source `:Chunk`).
4. **auto_q** — synthesizes a fresh 30-query AutoQ benchmark with
   LLM-generated ground truth, balanced across the 4 query classes.
5. **run_graphrag_on_queries** — drives GraphRAG against the AutoQ set,
   producing `graphrag_autoq_synthesized_results.json` (parallel to the
   hand-written `graphrag_autoq_results.json` cache).
6. **build_dataset (AutoQ)** — second `EvaluationDataset` built from the
   AutoQ-synthesized queries.

## Week 3

```bash
python eval/run_week3_pipeline.py
python eval/render_report.py     # produces eval_outputs/REPORT.md
```

The Week 3 orchestrator runs a **dual eval** — every step happens twice,
once for the hand-written set and once for the AutoQ set:

1. baseline RAG (hand-written) → `baseline_rag_results.json`
2. baseline RAG (AutoQ) → `baseline_autoq_rag_results.json`
3. Ragas on GraphRAG (hand-written) → `graphrag_ragas_*.csv`
4. Ragas on GraphRAG (AutoQ) → `graphrag_autoq_ragas_*.csv`
5. Ragas on Baseline (hand-written) → `baseline_ragas_*.csv`
6. Ragas on Baseline (AutoQ) → `baseline_autoq_ragas_*.csv`
7. compare GraphRAG vs Baseline (hand-written) → `win_rate_by_class.csv`
8. compare GraphRAG vs Baseline (AutoQ) → `win_rate_by_class_autoq.csv`
9. visualize_results → 3 PNGs (computed on the hand-written set)

Each step is wrapped in its own `try/except` so a failure in one step
doesn't abort the rest.

## Output files

All paths below are relative to the repo root.

### Knowledge-graph artifacts

| Path | Produced by | What it is |
|---|---|---|
| `eval_outputs/honeywell_ontology.ttl` | `eval/build_kg_for_aura.py` | Generated RDF ontology used to constrain LLM extraction. |
| `eval_outputs/graph_extraction_summary.json` | `extraction_audit.py` | Aura summary: entities, relationships, chunks, claims, top entities, sample triples + claims. |
| `eval_outputs/graph_entity_counts.csv` | `extraction_audit.py` | Flat entity-label counts. |
| `eval_outputs/sample_triples.csv` | `extraction_audit.py` | 5 sample (entity → rel → entity) triples. |
| `eval_outputs/sample_claims.csv` | `extraction_audit.py` | 5 sample `(subject, predicate, object, evidence)` claims. |
| `eval_outputs/claims.csv` | `extract_claims.py` | All extracted claim tuples with their source chunk id. |

### Datasets / queries

| Path | Produced by | What it is |
|---|---|---|
| `eval_outputs/honeywell_autoq_synthesized.json` | `auto_q.py` | 30 AutoQ-synthesized queries with LLM-authored ground truth. |
| `eval_outputs/graphrag_autoq_synthesized_results.json` | `run_graphrag_on_queries.py` | GraphRAG answers + retrieved contexts for the AutoQ set. |
| `eval_outputs/graphrag_dataset_metadata.csv` | `build_dataset.py` | id / class / question / latency for the hand-written set. |
| `eval_outputs/graphrag_autoq_dataset_metadata.csv` | `build_dataset.py` | Same shape, AutoQ set. |

### Ragas results — hand-written set

| Path | Produced by |
|---|---|
| `eval_outputs/graphrag_ragas_per_question.csv` | `run_ragas_metrics.py` |
| `eval_outputs/graphrag_ragas_by_class.csv` | `run_ragas_metrics.py` |
| `eval_outputs/graphrag_ragas_overall.csv` | `run_ragas_metrics.py` |
| `eval_outputs/baseline_ragas_per_question.csv` | `run_ragas_on_baseline.py` |
| `eval_outputs/baseline_ragas_by_class.csv` | `run_ragas_on_baseline.py` |
| `eval_outputs/baseline_ragas_overall.csv` | `run_ragas_on_baseline.py` |
| `eval_outputs/graphrag_vs_baseline_perq.csv` | `compare_graphrag_vs_baseline.py` |
| `eval_outputs/win_rate_by_class.csv` | `compare_graphrag_vs_baseline.py` |
| `eval_outputs/win_rate_overall.csv` | `compare_graphrag_vs_baseline.py` |
| `eval_outputs/joint_failures.csv` | `compare_graphrag_vs_baseline.py` |

### Ragas results — AutoQ set (mirrors above with `_autoq` suffix)

| Path |
|---|
| `eval_outputs/graphrag_autoq_ragas_per_question.csv` |
| `eval_outputs/graphrag_autoq_ragas_by_class.csv` |
| `eval_outputs/graphrag_autoq_ragas_overall.csv` |
| `eval_outputs/baseline_autoq_ragas_per_question.csv` |
| `eval_outputs/baseline_autoq_ragas_by_class.csv` |
| `eval_outputs/baseline_autoq_ragas_overall.csv` |
| `eval_outputs/graphrag_vs_baseline_autoq_perq.csv` |
| `eval_outputs/win_rate_by_class_autoq.csv` |
| `eval_outputs/win_rate_overall_autoq.csv` |
| `eval_outputs/joint_failures_autoq.csv` |

### Final reportable artifacts

| Path | Produced by |
|---|---|
| `eval_outputs/REPORT.md` | `eval/render_report.py` |
| `eval_outputs/figures/fig_metrics_by_class.png` | `eval/visualize_results.py` |
| `eval_outputs/figures/fig_winrate_heatmap.png` | `eval/visualize_results.py` |
| `eval_outputs/figures/fig_latency_comparison.png` | `eval/visualize_results.py` |

## Configuration knobs

| Setting | Value | Where |
|---|---|---|
| Chat LLM provider / model | from `.env` (`LLM_PROVIDER`, `OPENAI_CHAT_MODEL` / `GROQ_MODEL` / `DO_CHAT_MODEL`) | `llm_factory.py` |
| Embeddings provider / model | from `.env` (`EMBEDDINGS_PROVIDER`, `OPENAI_EMBEDDING_MODEL` / `HF_EMBEDDING_MODEL` / `DO_EMBEDDING_MODEL`) | `llm_factory.py` |
| Baseline chunk size / overlap | 500 / 50 | `baseline_vector_rag.py` |
| Baseline top-k | 5 | `baseline_vector_rag.py` |
| GraphRAG domain (Neo4j) | `honeywell_products` | `extraction_audit.py` |
| AutoQ class counts | 8 / 8 / 7 / 7 (local_specific / local_global / global_specific / global_thematic) | `auto_q.py` |
| Claims per chunk | up to 5 | `extract_claims.py` |
| Win/loss tolerance | ±0.05 | `compare_graphrag_vs_baseline.py` |
| Joint-failure threshold | < 0.5 on faithfulness OR answer_relevancy | `compare_graphrag_vs_baseline.py` |

## Setting up Neo4j AuraDB Free (one-time)

1. Sign up at <https://console.neo4j.io>. Create a **Free** instance.
2. Save the auto-generated password — you only see it once.
3. Update `.env` (note: on Aura Cypher 25 instances, the username is the
   instance ID, not the literal `neo4j`):

   ```
   NEO4J_URI=neo4j+s://xxxxxxxx.databases.neo4j.io
   NEO4J_USERNAME=xxxxxxxx
   NEO4J_PASSWORD=<the long generated password>
   NEO4J_DATABASE=xxxxxxxx
   ```

4. Build the Honeywell KG into Aura (no Streamlit required):

   ```bash
   python eval/build_kg_for_aura.py
   ```

5. (Optional) Refresh the hand-written GraphRAG cache:

   ```bash
   python run_autoq_queries.py
   ```

> Aura Free auto-pauses after ~3 days of inactivity and is auto-deleted
> after 14 days. Run a quick `RETURN 1` from the Aura console to keep it warm.

## Files this harness will NOT touch

- `app.py`, `graph.py`, `config.py`, `run_autoq_queries.py`
- `honeywell_autoq_queries.json`
- `honeywell_autoq_with_ground_truth.json` / `.csv`
- `graphrag_autoq_results.json`
- The repo-level `README.md` and `KNOWLEDGE_BASE.md`

## Out of scope (and why)

- **Microsoft GraphRAG-style community summaries** (Leiden clustering +
  per-community LLM summaries). The baseline GraphRAG project we built
  on doesn't produce them, and `graph.py` uses chunk text +
  neighborhood relationships as the GraphRAG context. We document this
  explicitly in `REPORT.md`.
- **Heavy-duty claims** (Microsoft's covariate model with claim-to-claim
  links and provenance graphs). We chose a light per-chunk
  `(subject, predicate, object, evidence)` pass that satisfies the
  brief's literal wording while staying tractable.
