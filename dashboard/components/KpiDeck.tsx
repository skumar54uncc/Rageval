"use client";

import { METRIC_KEYS, METRIC_LABELS } from "@/lib/metrics";
import type { DashboardSnapshot } from "@/lib/types";

function fmt(n: number | null | undefined, d = 3) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return n.toFixed(d);
}

export function KpiDeck({ snapshot: s }: { snapshot: DashboardSnapshot }) {
  const g = Object.fromEntries(s.ragasGraph.map((x) => [x.metric, x.mean]));
  const wins = Object.fromEntries(s.winOverall.map((w) => [w.metric, w.graphrag_win_rate]));
  const deltas = Object.fromEntries(s.winOverall.map((w) => [w.metric, w.mean_delta]));

  const stats = [
    {
      label: "Faithfulness (GraphRAG mean)",
      value: fmt(g.faithfulness),
      meta: `Δ baseline ${fmt(deltas.faithfulness)} · win rate ${fmt(wins.faithfulness)}`,
    },
    {
      label: METRIC_LABELS.answer_relevancy,
      value: fmt(g.answer_relevancy),
      meta: `Δ ${fmt(deltas.answer_relevancy)} · wins ${fmt(wins.answer_relevancy)}`,
    },
    {
      label: "Context precision (LLM w/ reference)",
      value: fmt(g.llm_context_precision_with_reference),
      meta: `Δ ${fmt(deltas.llm_context_precision_with_reference)}`,
    },
    {
      label: "Entity recall — win rate",
      value: fmt(wins.context_entity_recall, 2),
      meta: `Across ${METRIC_KEYS.length} Ragas metrics · see comparison grid below`,
    },
  ];

  return (
    <div className="grid gap-px overflow-hidden rounded-md border border-zinc-200 bg-zinc-200 dark:border-zinc-800 dark:bg-zinc-800 sm:grid-cols-2 lg:grid-cols-4">
      {stats.map((k) => (
        <div key={k.label} className="bg-white px-4 py-4 dark:bg-zinc-950">
          <p className="text-[11px] font-medium uppercase tracking-wide text-zinc-500 dark:text-zinc-500">
            {k.label}
          </p>
          <p className="mt-2 font-mono text-2xl font-semibold tabular-nums tracking-tight text-zinc-900 dark:text-zinc-50">
            {k.value}
          </p>
          <p className="mt-2 text-[11px] leading-relaxed text-zinc-600 dark:text-zinc-500">
            {k.meta}
          </p>
        </div>
      ))}
    </div>
  );
}
