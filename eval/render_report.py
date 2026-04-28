"""
eval/render_report.py
=====================

Read the artifacts in `eval_outputs/` and emit a brief-compliant
`eval_outputs/REPORT.md` covering the Week 2 + Week 3 deliverables.

Sections:
  1. Brief-requirements compliance checklist
  2. Knowledge-graph extraction summary (TextUnits, entities, relationships, claims)
  3. AutoQ synthesis: queries by class, sample queries
  4. Ragas metrics — hand-written set
  5. Ragas metrics — AutoQ set
  6. GraphRAG vs Baseline win rate, per-class (both sets)
  7. Joint failure analysis
  8. Scope notes / future work

Outputs
-------
    eval_outputs/REPORT.md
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

OUT_PATH = EVAL_OUTPUTS_DIR / "REPORT.md"

# Source artifacts (any may be missing — render gracefully).
GRAPH_SUMMARY_JSON = EVAL_OUTPUTS_DIR / "graph_extraction_summary.json"
CLAIMS_CSV = EVAL_OUTPUTS_DIR / "claims.csv"
AUTOQ_QUERIES_JSON = EVAL_OUTPUTS_DIR / "honeywell_autoq_synthesized.json"

# Hand-written set
HW_GR_BY_CLASS = EVAL_OUTPUTS_DIR / "graphrag_ragas_by_class.csv"
HW_GR_OVERALL = EVAL_OUTPUTS_DIR / "graphrag_ragas_overall.csv"
HW_BL_BY_CLASS = EVAL_OUTPUTS_DIR / "baseline_ragas_by_class.csv"
HW_BL_OVERALL = EVAL_OUTPUTS_DIR / "baseline_ragas_overall.csv"
HW_WIN_BY_CLASS = EVAL_OUTPUTS_DIR / "win_rate_by_class.csv"
HW_WIN_OVERALL = EVAL_OUTPUTS_DIR / "win_rate_overall.csv"
HW_JOINT = EVAL_OUTPUTS_DIR / "joint_failures.csv"

# AutoQ set
AQ_GR_BY_CLASS = EVAL_OUTPUTS_DIR / "graphrag_autoq_ragas_by_class.csv"
AQ_GR_OVERALL = EVAL_OUTPUTS_DIR / "graphrag_autoq_ragas_overall.csv"
AQ_BL_BY_CLASS = EVAL_OUTPUTS_DIR / "baseline_autoq_ragas_by_class.csv"
AQ_BL_OVERALL = EVAL_OUTPUTS_DIR / "baseline_autoq_ragas_overall.csv"
AQ_WIN_BY_CLASS = EVAL_OUTPUTS_DIR / "win_rate_by_class_autoq.csv"
AQ_WIN_OVERALL = EVAL_OUTPUTS_DIR / "win_rate_overall_autoq.csv"
AQ_JOINT = EVAL_OUTPUTS_DIR / "joint_failures_autoq.csv"

METRICS = [
    "faithfulness",
    "answer_relevancy",
    "llm_context_precision_with_reference",
    "context_entity_recall",
]


def _maybe_read_csv(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    try:
        return pd.read_csv(path)
    except Exception:
        return None


def _maybe_read_json(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _df_to_md(df: pd.DataFrame, float_fmt: str = "{:.3f}") -> str:
    if df is None or df.empty:
        return "_(no data)_"
    formatted = df.copy()
    for col in formatted.columns:
        if pd.api.types.is_float_dtype(formatted[col]):
            formatted[col] = formatted[col].map(
                lambda v: "—" if pd.isna(v) else float_fmt.format(v)
            )
    try:
        return formatted.to_markdown(index=False)
    except ImportError:
        # tabulate is missing — write a plain pipe table.
        cols = list(formatted.columns)
        lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
        for _, row in formatted.iterrows():
            lines.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
        return "\n".join(lines)


def _present(path: Path) -> str:
    return "yes" if path.exists() else "no"


def _render_overall(gr_overall: pd.DataFrame | None, bl_overall: pd.DataFrame | None) -> str:
    """Merge the two `*_overall.csv` files (each: metric, mean, n) into one tidy table."""
    if gr_overall is None or bl_overall is None:
        return "_(missing CSV — re-run eval/run_week3_pipeline.py)_"
    g = gr_overall.rename(columns={"mean": "graphrag_mean", "n": "n_graphrag"})
    b = bl_overall.rename(columns={"mean": "baseline_mean", "n": "n_baseline"})
    merged = g.merge(b, on="metric", how="outer")
    cols = [c for c in ("metric", "graphrag_mean", "baseline_mean", "n_graphrag", "n_baseline") if c in merged.columns]
    return _df_to_md(merged[cols])


def _section_header(level: int, title: str) -> str:
    return f"\n{'#' * level} {title}\n"


def _compliance_rows() -> list[tuple[str, str, str]]:
    """Return list of (requirement, status, evidence) tuples."""
    has_handwritten_gt = (REPO_ROOT / "honeywell_autoq_with_ground_truth.json").exists()
    has_autoq = AUTOQ_QUERIES_JSON.exists()
    has_handwritten_eval = HW_GR_BY_CLASS.exists()
    has_autoq_eval = AQ_GR_BY_CLASS.exists()
    has_baseline = (EVAL_OUTPUTS_DIR / "baseline_rag_results.json").exists()
    has_winrate = HW_WIN_BY_CLASS.exists() or AQ_WIN_BY_CLASS.exists()
    has_claims = CLAIMS_CSV.exists()
    summary = _maybe_read_json(GRAPH_SUMMARY_JSON) or {}
    n_entities = summary.get("total_entity_nodes", 0)
    n_chunks = summary.get("total_chunks", 0)
    n_rels = sum(r.get("cnt", 0) for r in (summary.get("relationship_types") or []))
    n_claims = summary.get("total_claims", 0)
    return [
        (
            "**W2** Process input data into TextUnits",
            f"{n_chunks} Chunk nodes",
            "see graph_extraction_summary.json",
        ),
        (
            "**W2** LLM-extracted entities",
            f"{n_entities} entities (domain=honeywell_products)",
            "graph_entity_counts.csv",
        ),
        (
            "**W2** LLM-extracted relationships",
            f"{n_rels} semantic relationships",
            "graph_extraction_summary.json -> relationship_types",
        ),
        (
            "**W2** LLM-extracted claims",
            f"{n_claims} Claim nodes" if has_claims else "missing",
            "claims.csv + sample_claims.csv",
        ),
        (
            "**W2** AutoQ synthesis",
            "implemented" if has_autoq else "missing",
            "eval/auto_q.py -> honeywell_autoq_synthesized.json",
        ),
        (
            "**W2** SingleTurnSample / EvaluationDataset",
            "implemented",
            "eval/build_dataset.py",
        ),
        (
            "**W3** Faithfulness, AnswerRelevancy, LLMContextPrecisionWithReference, ContextEntityRecall",
            "implemented" if has_handwritten_eval else "missing",
            "graphrag_ragas_per_question.csv (and AutoQ counterpart)",
        ),
        (
            "**W3** Baseline top-k vector RAG",
            "implemented" if has_baseline else "missing",
            "eval/baseline_vector_rag.py",
        ),
        (
            "**W3** Win rate by AutoQ class",
            "computed" if has_winrate else "missing",
            "win_rate_by_class.csv (+ _autoq counterpart)",
        ),
        (
            "**W3** Hand-written ground-truth dataset",
            "available" if has_handwritten_gt else "missing",
            "honeywell_autoq_with_ground_truth.json",
        ),
        (
            "**W3** AutoQ-synthesized eval",
            "completed" if has_autoq_eval else "not run",
            "graphrag_autoq_ragas_per_question.csv",
        ),
    ]


def render() -> str:
    out: list[str] = []
    out.append("# GraphEval-Ragas — Honeywell GraphRAG Evaluation Report\n")
    out.append(
        "_Auto-generated from `eval_outputs/` by `eval/render_report.py`. "
        "Re-run after every full pipeline pass to keep this file in sync._\n"
    )

    # 1. Compliance
    out.append(_section_header(2, "1. Brief-requirements compliance"))
    rows = _compliance_rows()
    out.append(
        "| Requirement | Status | Evidence |\n|---|---|---|\n"
        + "\n".join(f"| {r} | {s} | `{e}` |" for r, s, e in rows)
    )

    # 2. KG extraction
    out.append(_section_header(2, "2. Knowledge-graph extraction summary"))
    summary = _maybe_read_json(GRAPH_SUMMARY_JSON)
    if summary:
        out.append(f"- Domain: `{summary.get('domain', 'honeywell_products')}`")
        out.append(f"- TextUnits (Chunk nodes): **{summary.get('total_chunks', 0)}**")
        out.append(f"- Entity nodes: **{summary.get('total_entity_nodes', 0)}**")
        out.append(f"- Entity → Chunk edges (FROM_CHUNK): **{summary.get('total_from_chunk_edges', 0)}**")
        out.append(f"- Claim nodes: **{summary.get('total_claims', 0)}**")
        out.append("\n**Entity counts by label:**\n")
        ents_df = pd.DataFrame(summary.get("entity_labels") or [])
        out.append(_df_to_md(ents_df))
        out.append("\n**Relationships by type (excluding FROM_CHUNK):**\n")
        rels_df = pd.DataFrame(summary.get("relationship_types") or [])
        out.append(_df_to_md(rels_df))
        triples = summary.get("sample_triples") or []
        if triples:
            out.append("\n**5 sample triples (entity → relationship → entity):**\n")
            out.append(_df_to_md(pd.DataFrame(triples)))
        claims_sample = summary.get("sample_claims") or []
        if claims_sample:
            out.append("\n**5 sample claims:**\n")
            cdf = pd.DataFrame(claims_sample)
            if "evidence" in cdf.columns:
                cdf["evidence"] = cdf["evidence"].astype(str).str.slice(0, 100)
            out.append(_df_to_md(cdf))
    else:
        out.append("_(graph_extraction_summary.json not found — run eval/run_week2_pipeline.py)_")

    # 3. AutoQ synthesis
    out.append(_section_header(2, "3. AutoQ-synthesized queries"))
    autoq = _maybe_read_json(AUTOQ_QUERIES_JSON)
    if autoq:
        qs = autoq.get("queries", [])
        per_class: dict[str, int] = {}
        for q in qs:
            per_class[q.get("class", "?")] = per_class.get(q.get("class", "?"), 0) + 1
        out.append(f"- Total synthesized queries: **{len(qs)}**")
        out.append(f"- Synthesizer: `{autoq.get('synthesizer', '?')}`")
        out.append("\n**Per-class counts:**\n")
        out.append(_df_to_md(pd.DataFrame([per_class]).T.reset_index().rename(columns={"index": "class", 0: "n"})))
        out.append("\n**Sample queries (one per class):**\n")
        seen_classes: set[str] = set()
        for q in qs:
            if q.get("class") in seen_classes:
                continue
            seen_classes.add(q.get("class"))
            out.append(f"- **{q.get('class')}** — {q.get('id')}: {q.get('question')}")
    else:
        out.append("_(honeywell_autoq_synthesized.json not found — run eval/run_week2_pipeline.py)_")

    # 4. Hand-written eval
    out.append(_section_header(2, "4. Ragas metrics — hand-written set"))
    hw_gr_by = _maybe_read_csv(HW_GR_BY_CLASS)
    hw_bl_by = _maybe_read_csv(HW_BL_BY_CLASS)
    hw_gr_overall = _maybe_read_csv(HW_GR_OVERALL)
    hw_bl_overall = _maybe_read_csv(HW_BL_OVERALL)
    out.append("\n**GraphRAG, mean per AutoQ class:**\n")
    out.append(_df_to_md(hw_gr_by))
    out.append("\n**Baseline, mean per AutoQ class:**\n")
    out.append(_df_to_md(hw_bl_by))
    out.append("\n**Overall means:**\n")
    out.append(_render_overall(hw_gr_overall, hw_bl_overall))

    # 5. AutoQ eval
    out.append(_section_header(2, "5. Ragas metrics — AutoQ-synthesized set"))
    aq_gr_by = _maybe_read_csv(AQ_GR_BY_CLASS)
    aq_bl_by = _maybe_read_csv(AQ_BL_BY_CLASS)
    aq_gr_overall = _maybe_read_csv(AQ_GR_OVERALL)
    aq_bl_overall = _maybe_read_csv(AQ_BL_OVERALL)
    out.append("\n**GraphRAG, mean per AutoQ class:**\n")
    out.append(_df_to_md(aq_gr_by))
    out.append("\n**Baseline, mean per AutoQ class:**\n")
    out.append(_df_to_md(aq_bl_by))
    out.append("\n**Overall means:**\n")
    out.append(_render_overall(aq_gr_overall, aq_bl_overall))

    # 6. Win rate
    out.append(_section_header(2, "6. GraphRAG win rate (vs Baseline) — per AutoQ class"))
    out.append("Win/loss tolerance: ±0.05. Win rate = wins / (wins + losses + ties).\n")

    out.append("\n**Hand-written set:**\n")
    hw_win = _maybe_read_csv(HW_WIN_BY_CLASS)
    if hw_win is not None:
        cols_present = ["class", "n"] + [m for m in METRICS if m in hw_win.columns]
        out.append(_df_to_md(hw_win[cols_present]))
    else:
        out.append("_(missing)_")

    out.append("\n**Hand-written, overall:**\n")
    out.append(_df_to_md(_maybe_read_csv(HW_WIN_OVERALL)))

    out.append("\n**AutoQ-synthesized set:**\n")
    aq_win = _maybe_read_csv(AQ_WIN_BY_CLASS)
    if aq_win is not None:
        cols_present = ["class", "n"] + [m for m in METRICS if m in aq_win.columns]
        out.append(_df_to_md(aq_win[cols_present]))
    else:
        out.append("_(missing)_")

    out.append("\n**AutoQ, overall:**\n")
    out.append(_df_to_md(_maybe_read_csv(AQ_WIN_OVERALL)))

    out.append(
        "\n_The brief specifically asks for win rate on **thematic, multi-hop** queries — "
        "see the `global_thematic` rows above._\n"
    )

    # 7. Joint failures
    out.append(_section_header(2, "7. Joint-failure analysis"))
    out.append(
        "Rows where BOTH systems scored < 0.5 on faithfulness OR answer_relevancy "
        "indicate either a query that's poorly grounded in the corpus or a "
        "ground-truth issue.\n"
    )
    for label, csv in (("Hand-written", HW_JOINT), ("AutoQ", AQ_JOINT)):
        df = _maybe_read_csv(csv)
        if df is None:
            out.append(f"\n**{label}:** _(file missing)_\n")
        elif df.empty:
            out.append(f"\n**{label}:** 0 joint failures.\n")
        else:
            counts = df.groupby("class", dropna=False).size().reset_index(name="n")
            out.append(f"\n**{label}: {len(df)} joint failures**\n")
            out.append(_df_to_md(counts))

    # 8. Scope notes
    out.append(_section_header(2, "8. Scope notes / future work"))
    out.append(
        "- **Community summaries (Microsoft GraphRAG-style Leiden clusters + per-community summaries) "
        "are out of scope.** The baseline GraphRAG project we built on (`Gowshiksaravanan/Graph_RAG`) "
        "and our own `graph.py` use chunk text + neighborhood graph relationships as the GraphRAG context. "
        "Implementing community summaries would be future work.\n"
        "- **Heavy-duty claim extraction** (Microsoft's covariate model with claim-to-claim links and "
        "provenance graphs) was scoped down to a light pass: per-chunk `(subject, predicate, object, evidence)` "
        "tuples written as `:Claim` nodes connected to their source `:Chunk` via `[:HAS_CLAIM]`. This satisfies "
        "the brief's literal wording while keeping the implementation tractable.\n"
        "- **Eval-side judge LLM** was switched from DigitalOcean Llama 3.3 70B (rate-limited) to OpenAI "
        "`gpt-4o-mini` for the Ragas judge calls. Embeddings still use DigitalOcean's `gte-large-en-v1.5`, "
        "which has no rate-limit issues at our scale.\n"
        "- **Knowledge-graph base** was deliberately rebuilt in AuraDB Free (Cypher 25) so the GraphRAG "
        "queries return real, query-specific chunks instead of the same two chunks for every query — "
        "see commit history.\n"
    )

    out.append(
        "\n---\n_End of report. Raw CSV/JSON artifacts live in `eval_outputs/`; figures in "
        "`eval_outputs/figures/`._\n"
    )
    return "\n".join(out)


def main() -> int:
    EVAL_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    md = render()
    OUT_PATH.write_text(md, encoding="utf-8")
    print(f"[render_report] wrote {OUT_PATH} ({len(md)} chars)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
