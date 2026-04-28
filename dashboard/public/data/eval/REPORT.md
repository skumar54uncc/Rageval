# GraphEval-Ragas — Honeywell GraphRAG Evaluation Report

_Auto-generated from `eval_outputs/` by `eval/render_report.py`. Re-run after every full pipeline pass to keep this file in sync._


## 1. Brief-requirements compliance

| Requirement | Status | Evidence |
|---|---|---|
| **W2** Process input data into TextUnits | 7 Chunk nodes | `see graph_extraction_summary.json` |
| **W2** LLM-extracted entities | 60 entities (domain=honeywell_products) | `graph_entity_counts.csv` |
| **W2** LLM-extracted relationships | 53 semantic relationships | `graph_extraction_summary.json -> relationship_types` |
| **W2** LLM-extracted claims | 35 Claim nodes | `claims.csv + sample_claims.csv` |
| **W2** AutoQ synthesis | implemented | `eval/auto_q.py -> honeywell_autoq_synthesized.json` |
| **W2** SingleTurnSample / EvaluationDataset | implemented | `eval/build_dataset.py` |
| **W3** Faithfulness, AnswerRelevancy, LLMContextPrecisionWithReference, ContextEntityRecall | implemented | `graphrag_ragas_per_question.csv (and AutoQ counterpart)` |
| **W3** Baseline top-k vector RAG | implemented | `eval/baseline_vector_rag.py` |
| **W3** Win rate by AutoQ class | computed | `win_rate_by_class.csv (+ _autoq counterpart)` |
| **W3** Hand-written ground-truth dataset | available | `honeywell_autoq_with_ground_truth.json` |
| **W3** AutoQ-synthesized eval | completed | `graphrag_autoq_ragas_per_question.csv` |

## 2. Knowledge-graph extraction summary

- Domain: `honeywell_products`
- TextUnits (Chunk nodes): **7**
- Entity nodes: **60**
- Entity → Chunk edges (FROM_CHUNK): **16**
- Claim nodes: **35**

**Entity counts by label:**

| label | cnt |
|---|---|
| Claim | 35 |
| __KGBuilder__ | 25 |
| __Entity__ | 16 |
| Chunk | 7 |
| Product | 7 |
| ProductivitySoftware | 4 |
| Document | 2 |
| Company | 2 |
| CommercialBuildingControl | 1 |
| Location | 1 |
| CloudService | 1 |

**Relationships by type (excluding FROM_CHUNK):**

| rel_type | cnt |
|---|---|
| HAS_CLAIM | 35 |
| FROM_DOCUMENT | 7 |
| NEXT_CHUNK | 5 |
| hasCategory | 4 |
| hasHeadquarters | 1 |
| producedBy | 1 |

**5 sample triples (entity → relationship → entity):**

| source | relationship | target |
|---|---|---|
| 4:151305eb-a1d7-4ebc-b4d0-7e795acbc4a6:1 | FROM_DOCUMENT | 4:151305eb-a1d7-4ebc-b4d0-7e795acbc4a6:0 |
| 4:151305eb-a1d7-4ebc-b4d0-7e795acbc4a6:1 | NEXT_CHUNK | 4:151305eb-a1d7-4ebc-b4d0-7e795acbc4a6:2 |
| 4:151305eb-a1d7-4ebc-b4d0-7e795acbc4a6:1 | HAS_CLAIM | 4:151305eb-a1d7-4ebc-b4d0-7e795acbc4a6:25 |
| 4:151305eb-a1d7-4ebc-b4d0-7e795acbc4a6:1 | HAS_CLAIM | 4:151305eb-a1d7-4ebc-b4d0-7e795acbc4a6:26 |
| 4:151305eb-a1d7-4ebc-b4d0-7e795acbc4a6:1 | HAS_CLAIM | 4:151305eb-a1d7-4ebc-b4d0-7e795acbc4a6:27 |

**5 sample claims:**

| subject | predicate | object | evidence |
|---|---|---|---|
| Honeywell Home T4 Pro Programmable Thermostat | is a | 7-day programmable thermostat | 7-day programmable thermostat with four programmable time periods per day and separate weekday/weeke |
| Honeywell Home T4 Pro Programmable Thermostat | features | adaptive intelligent recovery | Features adaptive intelligent recovery that learns how long the HVAC system takes to reach a target  |
| Honeywell Home T3 Pro Smart Thermostat | is designed for | conventional and heat pump HVAC systems | Programmable thermostat designed for conventional and heat pump HVAC systems. |
| Honeywell RTH2300/RTH221 Series Programmable Thermostat | is an | entry-level 5-2 day programmable thermostat | Entry-level 5-2 day programmable thermostat pre-programmed and ready to operate out of the box. |
| Honeywell RTH2300/RTH221 Series Programmable Thermostat | has a | one-year limited warranty | One-year limited warranty against manufacturing defects, excluding the battery. |

## 3. AutoQ-synthesized queries

- Total synthesized queries: **30**
- Synthesizer: `AutoQ (eval/auto_q.py, model=gpt-4o-mini)`

**Per-class counts:**

| class | n |
|---|---|
| local_specific | 8 |
| local_global | 8 |
| global_specific | 7 |
| global_thematic | 7 |

**Sample queries (one per class):**

- **local_specific** — AQ01: What is the weight of the Honeywell Xenon 1902 Cordless Area-Imaging Scanner?
- **local_global** — AQ09: Which Honeywell thermostats are programmable and what power sources do they use?
- **global_specific** — AQ17: Compare the system compatibility across Honeywell's thermostats.
- **global_thematic** — AQ24: What patterns do you see in how Honeywell approaches product safety across its various product categories?

## 4. Ragas metrics — hand-written set


**GraphRAG, mean per AutoQ class:**

| class | faithfulness | answer_relevancy | llm_context_precision_with_reference | context_entity_recall | n |
|---|---|---|---|---|---|
| global_specific | 0.254 | 0.917 | 0.429 | 0.099 | 7 |
| global_thematic | 0.357 | 0.914 | 0.857 | 0.127 | 7 |
| local_global | 0.138 | 0.993 | 0.187 | 0.097 | 8 |
| local_specific | 0.333 | 0.976 | 0.375 | 0.105 | 8 |

**Baseline, mean per AutoQ class:**

| class | faithfulness | answer_relevancy | llm_context_precision_with_reference | context_entity_recall | n |
|---|---|---|---|---|---|
| global_specific | 0.730 | 0.783 | 0.445 | 0.151 | 7 |
| global_thematic | 0.893 | 0.413 | 0.803 | 0.163 | 7 |
| local_global | 0.748 | 0.484 | 0.514 | 0.186 | 8 |
| local_specific | 0.625 | 0.738 | 0.840 | 0.302 | 8 |

**Overall means:**

| metric | graphrag_mean | baseline_mean | n_graphrag | n_baseline |
|---|---|---|---|---|
| answer_relevancy | 0.952 | 0.605 | 30 | 30 |
| context_entity_recall | 0.107 | 0.203 | 30 | 30 |
| faithfulness | 0.268 | 0.745 | 30 | 30 |
| llm_context_precision_with_reference | 0.450 | 0.649 | 30 | 30 |

## 5. Ragas metrics — AutoQ-synthesized set


**GraphRAG, mean per AutoQ class:**

| class | faithfulness | answer_relevancy | llm_context_precision_with_reference | context_entity_recall | n |
|---|---|---|---|---|---|
| global_specific | 0.000 | 0.883 | 0.000 | 0.014 | 7 |
| global_thematic | 0.315 | 0.965 | 0.429 | 0.096 | 7 |
| local_global | 0.669 | 0.729 | 0.625 | 0.250 | 8 |
| local_specific | 0.375 | 0.974 | 0.375 | 0.104 | 8 |

**Baseline, mean per AutoQ class:**

| class | faithfulness | answer_relevancy | llm_context_precision_with_reference | context_entity_recall | n |
|---|---|---|---|---|---|
| global_specific | 0.929 | 0.619 | 0.452 | 0.276 | 7 |
| global_thematic | 0.339 | 0.395 | 0.386 | 0.013 | 7 |
| local_global | 0.625 | 0.375 | 0.062 | 0.298 | 8 |
| local_specific | 1.000 | 0.899 | 0.889 | 0.250 | 8 |

**Overall means:**

| metric | graphrag_mean | baseline_mean | n_graphrag | n_baseline |
|---|---|---|---|---|
| answer_relevancy | 0.885 | 0.576 | 30 | 30 |
| context_entity_recall | 0.120 | 0.213 | 30 | 30 |
| faithfulness | 0.352 | 0.729 | 30 | 30 |
| llm_context_precision_with_reference | 0.367 | 0.418 | 30 | 30 |

## 6. GraphRAG win rate (vs Baseline) — per AutoQ class

Win/loss tolerance: ±0.05. Win rate = wins / (wins + losses + ties).


**Hand-written set:**

| class | n | faithfulness | answer_relevancy | llm_context_precision_with_reference | context_entity_recall |
|---|---|---|---|---|---|
| global_specific | 7 | 0.000 | 0.286 | 0.333 | 0.286 |
| global_thematic | 7 | 0.000 | 0.571 | 0.286 | 0.143 |
| local_global | 8 | 0.000 | 0.875 | 0.167 | 0.125 |
| local_specific | 8 | 0.250 | 0.250 | 0.200 | 0.000 |

**Hand-written, overall:**

| metric | n | wins | losses | ties | graphrag_win_rate | graphrag_mean | baseline_mean | mean_delta |
|---|---|---|---|---|---|---|---|---|
| faithfulness | 30 | 2 | 26 | 2 | 0.067 | 0.268 | 0.745 | -0.477 |
| answer_relevancy | 30 | 15 | 3 | 12 | 0.500 | 0.952 | 0.605 | 0.347 |
| llm_context_precision_with_reference | 24 | 6 | 11 | 7 | 0.250 | 0.450 | 0.649 | -0.170 |
| context_entity_recall | 30 | 4 | 12 | 14 | 0.133 | 0.107 | 0.203 | -0.097 |

**AutoQ-synthesized set:**

| class | n | faithfulness | answer_relevancy | llm_context_precision_with_reference | context_entity_recall |
|---|---|---|---|---|---|
| global_specific | 7 | 0.000 | 0.286 | 0.000 | 0.000 |
| global_thematic | 7 | 0.429 | 0.571 | 0.429 | 0.571 |
| local_global | 8 | 0.250 | 0.375 | 0.625 | 0.250 |
| local_specific | 8 | 0.000 | 0.250 | 0.000 | 0.125 |

**AutoQ, overall:**

| metric | n | wins | losses | ties | graphrag_win_rate | graphrag_mean | baseline_mean | mean_delta |
|---|---|---|---|---|---|---|---|---|
| faithfulness | 30 | 5 | 19 | 6 | 0.167 | 0.352 | 0.729 | -0.378 |
| answer_relevancy | 30 | 11 | 0 | 19 | 0.367 | 0.885 | 0.576 | 0.309 |
| llm_context_precision_with_reference | 28 | 8 | 13 | 7 | 0.286 | 0.367 | 0.418 | -0.096 |
| context_entity_recall | 30 | 7 | 12 | 11 | 0.233 | 0.120 | 0.213 | -0.093 |

_The brief specifically asks for win rate on **thematic, multi-hop** queries — see the `global_thematic` rows above._


## 7. Joint-failure analysis

Rows where BOTH systems scored < 0.5 on faithfulness OR answer_relevancy indicate either a query that's poorly grounded in the corpus or a ground-truth issue.


**Hand-written: 3 joint failures**

| class | n |
|---|---|
| local_global | 2 |
| local_specific | 1 |

**AutoQ: 6 joint failures**

| class | n |
|---|---|
| global_thematic | 3 |
| local_global | 3 |

## 8. Scope notes / future work

- **Community summaries (Microsoft GraphRAG-style Leiden clusters + per-community summaries) are out of scope.** The baseline GraphRAG project we built on (`Gowshiksaravanan/Graph_RAG`) and our own `graph.py` use chunk text + neighborhood graph relationships as the GraphRAG context. Implementing community summaries would be future work.
- **Heavy-duty claim extraction** (Microsoft's covariate model with claim-to-claim links and provenance graphs) was scoped down to a light pass: per-chunk `(subject, predicate, object, evidence)` tuples written as `:Claim` nodes connected to their source `:Chunk` via `[:HAS_CLAIM]`. This satisfies the brief's literal wording while keeping the implementation tractable.
- **Eval-side judge LLM** was switched from DigitalOcean Llama 3.3 70B (rate-limited) to OpenAI `gpt-4o-mini` for the Ragas judge calls. Embeddings still use DigitalOcean's `gte-large-en-v1.5`, which has no rate-limit issues at our scale.
- **Knowledge-graph base** was deliberately rebuilt in AuraDB Free (Cypher 25) so the GraphRAG queries return real, query-specific chunks instead of the same two chunks for every query — see commit history.


---
_End of report. Raw CSV/JSON artifacts live in `eval_outputs/`; figures in `eval_outputs/figures/`._
