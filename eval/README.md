# `eval/` — Ragas evaluation harness

This package adds the Week 2 + Week 3 evaluation work on top of the
existing GraphRAG pipeline. It is **purely additive** — it does NOT
modify `app.py`, `graph.py`, `config.py`, `run_autoq_queries.py`, or any
of the original AutoQ JSON / CSV files.

All artifacts are written to `eval_outputs/` at the repo root.

## Why this exists

- **Week 2 (Apr 27)**: build a Ragas `EvaluationDataset` of
  `SingleTurnSample` objects from the cached GraphRAG run, and surface
  the entity / relationship extraction work the GraphRAG pipeline did
  inside Neo4j.
- **Week 3 (May 1)**: run 4 Ragas metrics on GraphRAG, build a
  vanilla top-k vector RAG baseline, run the same 4 metrics on the
  baseline, compare on a per-question basis, and compute win rate by
  AutoQ class.

## Prereqs

1. `pip install -r requirements.txt`.
2. A running Neo4j (Aura Free / Docker / Desktop) with `NEO4J_URI`,
   `NEO4J_USERNAME`, `NEO4J_PASSWORD` in `.env`.
3. A chat LLM + embeddings provider — see [Provider configuration](#provider-configuration) below.
4. `graphrag_autoq_results.json` exists at the repo root (i.e. you've
   already run `python run_autoq_queries.py` against an Honeywell KG).

## Provider configuration

The `eval/` harness is provider-agnostic. `eval/llm_factory.py` reads
`.env` and builds the chat LLM + embeddings without touching any
protected file.

### Default (Path A) — Groq chat + free local HuggingFace embeddings

Recommended for low-cost / no-OpenAI runs. First run downloads the
embedding model (~80 MB) to `~/.cache/huggingface/`.

```bash
# .env
GROQ_API_KEY=gsk_your_groq_key
LLM_PROVIDER=groq
GROQ_MODEL=llama-3.3-70b-versatile
EMBEDDINGS_PROVIDER=huggingface
HF_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2

NEO4J_URI=neo4j+s://xxxxx.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=...
```

### Path B — Groq chat + OpenAI embeddings

```bash
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_...
EMBEDDINGS_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

### Path C — Pure OpenAI

```bash
LLM_PROVIDER=openai
EMBEDDINGS_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_CHAT_MODEL=gpt-4o-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

> **Important caveat about the existing GraphRAG side.** The
> `run_autoq_queries.py` runner and `graph.py` are protected from
> modification and hardcode OpenAI (`text-embedding-3-large`,
> `gpt-4o-mini`). They cannot be re-run on Groq. The `eval/` harness
> only consumes the cached `graphrag_autoq_results.json`, so as long
> as that file exists you can run the full eval pipeline on Groq.

## Pre-flight check

Run this any time the environment changes; it makes no LLM calls:

```bash
python eval/_preflight.py
```

## Week 2

```bash
python eval/run_week2_pipeline.py
```

Runs:

1. `build_dataset` — joins ground truth + GraphRAG outputs, drops bad
   rows, builds the Ragas `EvaluationDataset`, prints a sanity sample.
2. `extraction_audit` — connects to Neo4j and summarises the
   extracted entities / relationships / chunks for the
   `honeywell_products` domain.

## Week 3

```bash
python eval/run_week3_pipeline.py
```

Runs (each step in its own `try/except`):

1. `baseline_vector_rag` — builds (or reuses) a Chroma vector store
   over the Honeywell `data/` files and answers all 30 AutoQ questions
   with top-5 retrieval + `gpt-4o-mini`. Use `--no-skip-if-exists` to
   force a re-run.
2. `run_ragas_metrics` — Ragas eval on GraphRAG.
3. `run_ragas_on_baseline` — Ragas eval on the baseline.
4. `compare_graphrag_vs_baseline` — per-row deltas, win/loss/tie
   classification (tolerance ±0.05), per-class win rates, joint failure
   scan.
5. `visualize_results` — 3 PNGs in `eval_outputs/figures/`.

## Output files

All paths below are relative to the repo root.

| Path | Produced by | What it is |
| --- | --- | --- |
| `eval_outputs/graphrag_dataset_metadata.csv` | `build_dataset.py` | id / class / question / latency for the 30 surviving GraphRAG rows. |
| `eval_outputs/graph_extraction_summary.json` | `extraction_audit.py` | Neo4j summary (label counts, rel counts, top entities, sample triples). |
| `eval_outputs/graph_entity_counts.csv` | `extraction_audit.py` | Flat entity-label counts. |
| `eval_outputs/sample_triples.csv` | `extraction_audit.py` | 5 sample (entity → rel → entity) triples. |
| `eval_outputs/baseline_rag_results.json` | `baseline_vector_rag.py` | Per-question baseline answers + retrieved contexts + latency. |
| `eval_outputs/graphrag_ragas_per_question.csv` | `run_ragas_metrics.py` | Per-question Ragas scores for GraphRAG. |
| `eval_outputs/graphrag_ragas_by_class.csv` | `run_ragas_metrics.py` | Mean Ragas scores grouped by AutoQ class. |
| `eval_outputs/graphrag_ragas_overall.csv` | `run_ragas_metrics.py` | Overall mean Ragas scores. |
| `eval_outputs/baseline_ragas_*.csv` | `run_ragas_on_baseline.py` | Same shape as above, for the baseline. |
| `eval_outputs/graphrag_vs_baseline_perq.csv` | `compare_graphrag_vs_baseline.py` | Joined per-question scores + deltas + outcome (win/loss/tie). |
| `eval_outputs/win_rate_by_class.csv` | `compare_graphrag_vs_baseline.py` | rows = AutoQ class, cols = metric, values = GraphRAG win rate. |
| `eval_outputs/win_rate_overall.csv` | `compare_graphrag_vs_baseline.py` | Overall win rate per metric. |
| `eval_outputs/joint_failures.csv` | `compare_graphrag_vs_baseline.py` | Rows where BOTH systems scored < 0.5 on faithfulness OR answer_relevancy. |
| `eval_outputs/figures/fig_metrics_by_class.png` | `visualize_results.py` | Grouped bar chart, GraphRAG vs Baseline. |
| `eval_outputs/figures/fig_winrate_heatmap.png` | `visualize_results.py` | Win-rate heatmap, red→white→green centered at 0.5. |
| `eval_outputs/figures/fig_latency_comparison.png` | `visualize_results.py` | Latency box plot, faceted by AutoQ class. |

## Configuration knobs

| Setting | Value | Where |
| --- | --- | --- |
| Chat LLM provider / model | from `.env` (`LLM_PROVIDER`, `GROQ_MODEL` / `OPENAI_CHAT_MODEL`) | `llm_factory.py` |
| Embeddings provider / model | from `.env` (`EMBEDDINGS_PROVIDER`, `HF_EMBEDDING_MODEL` / `OPENAI_EMBEDDING_MODEL`) | `llm_factory.py` |
| Baseline chunk size / overlap | 500 / 50 | `baseline_vector_rag.py` |
| Baseline top-k | 5 | `baseline_vector_rag.py` |
| GraphRAG domain (Neo4j) | `honeywell_products` | `extraction_audit.py` |
| Win/loss tolerance | ±0.05 | `compare_graphrag_vs_baseline.py` |
| Joint-failure threshold | < 0.5 on faithfulness OR answer_relevancy | `compare_graphrag_vs_baseline.py` |

## Setting up Neo4j AuraDB Free (one-time)

If you don't already have a running Neo4j:

1. Sign up at <https://console.neo4j.io>. Create a **Free** instance
   (the AuraDB Free tier; not the trial).
2. When the instance is created, the console will show a one-time
   password and let you download a `.env`-style credentials file. Save
   the password — you won't see it again.
3. Update your `.env` at the repo root:

   ```
   NEO4J_URI=neo4j+s://xxxxxxxx.databases.neo4j.io
   NEO4J_USERNAME=neo4j
   NEO4J_PASSWORD=<the long generated password>
   ```

   The `neo4j+s://` scheme (TLS-secured routing) is the right one for
   Aura — don't use `bolt://` for Aura.
4. The Aura instance starts empty. **Rebuild the Honeywell knowledge
   graph** by launching the Streamlit app (`streamlit run app.py`) and
   using the sidebar to ingest `data/honeywell_products.txt` with the
   domain `honeywell_products`. That repopulates the entities,
   relationships, and Chunk nodes that `extraction_audit.py` reads.
5. (Optional) Re-run `python run_autoq_queries.py` to refresh
   `graphrag_autoq_results.json` against the new Aura instance.

> Aura Free auto-pauses after ~3 days of inactivity and is auto-deleted
> after 14 days of inactivity. Run a quick `MATCH (n) RETURN count(n)`
> from the Aura console occasionally if you want to keep it warm.

## Files this harness will NOT touch

- `app.py`, `graph.py`, `config.py`, `run_autoq_queries.py`
- `honeywell_autoq_queries.json`
- `honeywell_autoq_with_ground_truth.json` / `.csv`
- `graphrag_autoq_results.json`
- The repo-level `README.md` and `KNOWLEDGE_BASE.md`
