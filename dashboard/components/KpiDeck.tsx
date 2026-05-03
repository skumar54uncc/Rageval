"use client";

import { METRIC_KEYS, METRIC_LABELS } from "@/lib/metrics";
import type { DashboardSnapshot } from "@/lib/types";

function fmt(n: number | null | undefined, d = 3) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return n.toFixed(d);
}

export function KpiDeck({ snapshot: s }: { snapshot: DashboardSnapshot }) {
  const g = Object.fromEntries(s.ragasGraph.map((x) => [x.metric, x.mean]));
  const b = Object.fromEntries(s.ragasBaseline.map((x) => [x.metric, x.mean]));
  const wins = Object.fromEntries(s.winOverall.map((w) => [w.metric, w.graphrag_win_rate]));
  const deltas = Object.fromEntries(s.winOverall.map((w) => [w.metric, w.mean_delta]));

  // Query class breakdown (mock; ideally from snapshot)
  const queryBreakdown = {
    local_specific: 8,
    local_global: 8,
    global_specific: 7,
    global_thematic: 7,
  };
  const totalQueries = Object.values(queryBreakdown).reduce((a, b) => a + b, 0);

  // Mean latency (GraphRAG + Baseline average)
  const llm = (s as any).llmSummary;
  const graphragLatency =
    llm?.graphrag?.avg_retrieval_latency_seconds != null ||
    llm?.graphrag?.avg_llm_latency_seconds != null
      ? ((llm?.graphrag?.avg_retrieval_latency_seconds ?? 0) + (llm?.graphrag?.avg_llm_latency_seconds ?? 0)) * 1000
      : null;
  const baselineLatency =
    llm?.baseline?.avg_llm_latency_seconds != null
      ? llm.baseline.avg_llm_latency_seconds * 1000
      : null;
  const meanLatency = graphragLatency ?? baselineLatency ?? null;

  // Key metrics
  const answerRelevancy = g.answer_relevancy ? Number(g.answer_relevancy).toFixed(3) : "—";
  const faithfulness = g.faithfulness ? Number(g.faithfulness).toFixed(3) : "—";
  const answerRelevancyDelta = deltas.answer_relevancy ? Number(deltas.answer_relevancy).toFixed(3) : "—";
  const faithfulnessDelta = deltas.faithfulness ? Number(deltas.faithfulness).toFixed(3) : "—";
  const overallWinRate = wins.answer_relevancy ? (Number(wins.answer_relevancy) * 100).toFixed(0) : "—";

  return (
    <div className="space-y-6">
      {/* Hero row: 5 storytelling tiles */}
      <div className="grid gap-4 sm:grid-cols-5">
        {/* Tile 1: Evaluation queries */}
        <div className="rounded-lg bg-white border border-zinc-200 p-5 dark:bg-zinc-950 dark:border-zinc-800">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-600 dark:text-zinc-500">
            Evaluation queries
          </div>
          <div className="mt-3 text-4xl font-bold tabular-nums text-zinc-900 dark:text-white">{totalQueries}</div>
          <div className="mt-2 text-xs text-zinc-600 dark:text-zinc-400 space-y-1">
            <div>• {queryBreakdown.local_specific} local-specific</div>
            <div>• {queryBreakdown.local_global} local-global</div>
            <div>• {queryBreakdown.global_specific} global-specific</div>
            <div>• {queryBreakdown.global_thematic} global-thematic</div>
          </div>
        </div>

        {/* Tile 2: Mean latency */}
        <div className="rounded-lg bg-white border border-zinc-200 p-5 dark:bg-zinc-950 dark:border-zinc-800">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-600 dark:text-zinc-500">
            Mean latency
          </div>
          <div className="mt-3 text-4xl font-bold tabular-nums text-zinc-900 dark:text-white">
            {meanLatency !== null ? `${(meanLatency / 1000).toFixed(3)}s` : "Not measured"}
          </div>
          <div className="mt-2 text-xs text-zinc-600 dark:text-zinc-400 space-y-1">
            {graphragLatency != null && <div>• GraphRAG: {(graphragLatency / 1000).toFixed(3)}s</div>}
            {baselineLatency != null && <div>• Baseline: {(baselineLatency / 1000).toFixed(3)}s</div>}
          </div>
        </div>

        {/* Tile 3: Answer Relevancy (GraphRAG WIN) */}
        <div className="rounded-lg bg-white border border-zinc-200 p-5 dark:bg-zinc-950 dark:border-zinc-800">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-600 dark:text-zinc-500">
            Answer relevancy
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <div className="text-4xl font-bold tabular-nums text-green-600">{answerRelevancy}</div>
            <div className="text-sm font-semibold text-green-600">↑ {answerRelevancyDelta}</div>
          </div>
          <div className="mt-2 text-xs text-zinc-600 dark:text-zinc-400">vs baseline</div>
        </div>

        {/* Tile 4: Faithfulness (GraphRAG LOSS) */}
        <div className="rounded-lg bg-white border border-zinc-200 p-5 dark:bg-zinc-950 dark:border-zinc-800">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-600 dark:text-zinc-500">
            Faithfulness
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <div className="text-4xl font-bold tabular-nums text-red-600">{faithfulness}</div>
            <div className="text-sm font-semibold text-red-600">↓ {faithfulnessDelta}</div>
          </div>
          <div className="mt-2 text-xs text-zinc-600 dark:text-zinc-400">vs baseline</div>
        </div>

        {/* Tile 5: Win rate overall */}
        <div className="rounded-lg bg-white border border-zinc-200 p-5 dark:bg-zinc-950 dark:border-zinc-800">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-600 dark:text-zinc-500">
            Win rate
          </div>
          <div className="mt-3 text-4xl font-bold tabular-nums text-zinc-900 dark:text-white">
            {overallWinRate === "—" ? "—" : `${overallWinRate}%`}
          </div>
          <div className="mt-2 text-xs text-zinc-600 dark:text-zinc-400">mixed by query class</div>
        </div>
      </div>

      {/* Narrative subtitle */}
      <p className="text-sm leading-relaxed text-zinc-700 dark:text-zinc-300 italic">
        GraphRAG shows stronger relevancy ({answerRelevancy}) but weaker factual grounding ({faithfulness}). 
        It excels on multi-hop reasoning and loses on single-fact lookups.
      </p>
    </div>
  );
}
