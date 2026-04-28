import { METRIC_LABELS } from "./metrics";
import type { DashboardSnapshot } from "./types";

export type Insight = {
  title: string;
  body: string;
  tone: "positive" | "negative" | "neutral" | "warning";
};

function fmt(n: number | null | undefined, d = 3) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return n.toFixed(d);
}

export function buildInsights(s: DashboardSnapshot): Insight[] {
  const out: Insight[] = [];
  const deltas = new Map(
    s.winOverall.map((w) => [w.metric, w.mean_delta]),
  );
  const wins = new Map(
    s.winOverall.map((w) => [w.metric, w.graphrag_win_rate]),
  );

  const rel = wins.get("answer_relevancy") ?? 0;
  if (rel >= 0.5) {
    out.push({
      title: "Stronger answer alignment on this slice",
      body: `Answer relevancy wins land at ${fmt(rel, 2)} of questions (GraphRAG vs baseline with tie band). That usually means your graph-conditioned answers track the user question more directly than flat retrieval on this benchmark.`,
      tone: "positive",
    });
  } else {
    out.push({
      title: "Answer relevancy mixed or behind",
      body: `GraphRAG’s win rate on answer relevancy is ${fmt(rel, 2)}. Review low-scoring rows in the per-question table — often prompt drift, empty retrieval, or ontology gaps.`,
      tone: "warning",
    });
  }

  const faithDelta = deltas.get("faithfulness");
  if (faithDelta !== undefined && faithDelta !== null && faithDelta < 0) {
    out.push({
      title: "Faithfulness gap vs vector baseline",
      body: `Mean faithfulness delta is ${fmt(faithDelta, 3)} (GraphRAG − baseline). GraphRAG can score lower here when the compose step paraphrases beyond supported graph context. Cross-check with retrieval quality and claim coverage.`,
      tone: "negative",
    });
  }

  const cer = wins.get("context_entity_recall");
  if (cer !== undefined && cer < 0.35) {
    out.push({
      title: "Entity grounding is the limiting factor",
      body: `Context entity recall win rate is ${fmt(cer, 2)} — the retriever may not be surfacing the same named entities the judge expects. Improving entity linking and community summaries tends to move this metric first.`,
      tone: "warning",
    });
  }

  const thematic = s.byClass.find((r) => r.class === "global_thematic");
  if (thematic) {
    const g = thematic.scores.graphrag.llm_context_precision_with_reference;
    const b = thematic.scores.baseline.llm_context_precision_with_reference;
    if (g !== null && b !== null && g > b) {
      out.push({
        title: "Thematic queries: context precision uplift",
        body: `For class “global_thematic”, GraphRAG shows higher context precision (${fmt(g, 3)} vs ${fmt(b, 3)}), consistent with multi-hop / summary-style questions benefiting from graph-organized context.`,
        tone: "positive",
      });
    }
  }

  if (s.jointFailures.length > 0) {
    out.push({
      title: "Joint failure zone",
      body: `${s.jointFailures.length} question(s) scored low on dual rubric checks in the offline report. These are systemic data or task issues — not just GraphRAG regressions.`,
      tone: "neutral",
    });
  }

  if (s.kg?.total_claims) {
    out.push({
      title: "KG surface area",
      body: `Extraction audit shows ${s.kg.total_claims} extracted claim(s) and ${s.kg.total_chunks ?? "—"} chunk(s) in Neo4j — the dashboard is reading the same summary JSON used in the eval report.`,
      tone: "neutral",
    });
  }

  // Fallback if very few insights
  if (out.length < 3) {
    out.push({
      title: "How to read P95 vs thematic win-rate",
      body:
        "Use the class breakdown to see where GraphRAG should win theoretically (multi-hop, thematic). If win rates regress there, prioritize community summaries & entity resolution next — not embedding k.",
      tone: "neutral",
    });
  }

  return out.slice(0, 6);
}

export function executiveHeadline(s: DashboardSnapshot): string {
  const ar = s.winOverall.find((w) => w.metric === "answer_relevancy");
  const f = s.winOverall.find((w) => w.metric === "faithfulness");
  const parts: string[] = [];
  if (ar) parts.push(`${METRIC_LABELS.answer_relevancy}: ${fmt(ar.graphrag_mean, 3)} (GR) vs ${fmt(ar.baseline_mean, 3)} (baseline)`);
  if (f) parts.push(`${METRIC_LABELS.faithfulness}: ${fmt(f.graphrag_mean, 3)} vs ${fmt(f.baseline_mean, 3)}`);
  return parts.join(" · ");
}
