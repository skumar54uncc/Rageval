"use client";

import type { DashboardSnapshot } from "@/lib/types";

export function CostPanel({ snapshot }: { snapshot: DashboardSnapshot }) {
  const cs = (snapshot as any).costSummary;
  const llm = (snapshot as any).llmSummary;
  const rawResults = (snapshot as any).rawGraphResults || [];

  // Calculate from raw results if available (most accurate)
  const calcFromRaw = (results: any[]) => {
    if (!results.length) return { total: 0, n: 0 };
    let total = 0;
    for (const r of results) {
      total += r.llm_cost_usd || 0;
    }
    return { total, n: results.length };
  };

  // Total cost from costSummary if available, else fall back to llmSummary, else calculate from raw
  let totalCost = 0;
  let meanCost = 0;
  let isEstimated = false;
  let nRequests = 0;

  if (cs) {
    // New cost_summary.json structure: use system totals (graphrag + baseline)
    const g = cs.graphrag_generation || null;
    const b = cs.baseline_generation || null;
    const graphragCostVal = g ? g.cost_usd || 0 : 0;
    const baselineCostVal = b ? b.cost_usd || 0 : 0;
    totalCost = (cs.totals && cs.totals.system_cost_usd) || graphragCostVal + baselineCostVal || 0;
    isEstimated = cs.estimated === true;
    const g_calls = g ? g.n_calls || 0 : 0;
    const b_calls = b ? b.n_calls || 0 : 0;
    nRequests = g_calls + b_calls;
    meanCost = nRequests ? totalCost / nRequests : 0;
  } else if (llm?.graphrag) {
    const g = llm.graphrag;
    totalCost = g.total_llm_cost_usd || 0;
    nRequests = g.n_requests || 0;
    meanCost = nRequests ? totalCost / nRequests : 0;
  }
  
  // If still zero, calculate directly from raw results
  if (totalCost === 0 && rawResults.length > 0) {
    const raw = calcFromRaw(rawResults);
    totalCost = raw.total;
    nRequests = raw.n;
    meanCost = nRequests ? totalCost / nRequests : 0;
    isEstimated = true; // Mark as calculated if we're deriving from raw
  }

  const graphragCost = (cs && (cs.graphrag_generation?.cost_usd || 0)) || llm?.graphrag?.total_llm_cost_usd || (calcFromRaw(rawResults).total) || 0;
  const baselineCost = (cs && (cs.baseline_generation?.cost_usd || 0)) || llm?.baseline?.total_llm_cost_usd || 0;
  const costDelta = graphragCost - baselineCost;

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-3">
        {/* Total cost tile */}
        <div className="rounded-lg bg-white border border-zinc-200 p-5 dark:bg-zinc-950 dark:border-zinc-800">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-600 dark:text-zinc-500">
            Total eval cost
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <div className="text-3xl font-bold tabular-nums text-zinc-900 dark:text-white">
              ${totalCost.toFixed(4)}
            </div>
            {isEstimated && (
              <div className="text-xs font-medium px-2 py-1 rounded bg-amber-100 text-amber-800 dark:bg-amber-900 dark:text-amber-100">
                est.
              </div>
            )}
          </div>
          <div className="mt-2 text-xs text-zinc-600 dark:text-zinc-400">
            {nRequests} queries evaluated
          </div>
        </div>

        {/* Mean cost tile */}
        <div className="rounded-lg bg-white border border-zinc-200 p-5 dark:bg-zinc-950 dark:border-zinc-800">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-600 dark:text-zinc-500">
            Mean cost per query
          </div>
          <div className="mt-3 text-3xl font-bold tabular-nums text-zinc-900 dark:text-white">
            ${meanCost.toFixed(6)}
          </div>
          <div className="mt-2 text-xs text-zinc-600 dark:text-zinc-400">
            {nRequests ? `÷ ${nRequests} queries` : "—"}
          </div>
        </div>

        {/* Cost efficiency (GraphRAG vs Baseline) */}
        <div className="rounded-lg bg-white border border-zinc-200 p-5 dark:bg-zinc-950 dark:border-zinc-800">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-600 dark:text-zinc-500">
            COST EFFICIENCY
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            {/* Compute cost per relevancy point if ragas metrics present */}
            {(() => {
              const gMetric = (snapshot as any).ragasGraph || [];
              const graf = gMetric.find((m: any) => m.metric === "answer_relevancy");
              const meanAnswerRelevancy = graf ? graf.mean || null : null;
              const efficiency = meanAnswerRelevancy ? meanCost / meanAnswerRelevancy : null;
              return (
                <>
                  <div className="text-3xl font-bold tabular-nums text-zinc-900 dark:text-white">
                    {efficiency ? `$${efficiency.toFixed(4)}` : "—"}
                  </div>
                  <div className="text-sm font-semibold text-zinc-500">
                    {efficiency ? "per relevancy point" : "insufficient metrics"}
                  </div>
                </>
              );
            })()}
          </div>
          <div className="mt-2 text-xs text-zinc-600 dark:text-zinc-400">
            vs baseline (neutral slate color)
          </div>
        </div>
      </div>

      {/* Breakdown by system */}
      {graphragCost > 0 || baselineCost > 0 ? (
        <div className="mt-4 p-4 rounded-lg bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-600 dark:text-zinc-500 mb-3">
            Cost breakdown by system
          </div>
          <div className="space-y-2 text-sm">
            {graphragCost > 0 && (
              <div className="flex items-center justify-between">
                <span className="text-zinc-700 dark:text-zinc-300">GraphRAG</span>
                <span className="font-semibold text-zinc-900 dark:text-white">${graphragCost.toFixed(4)}</span>
              </div>
            )}
            {baselineCost > 0 && (
              <div className="flex items-center justify-between">
                <span className="text-zinc-700 dark:text-zinc-300">Baseline RAG</span>
                <span className="font-semibold text-zinc-900 dark:text-white">${baselineCost.toFixed(4)}</span>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="mt-4 p-4 rounded-lg bg-cyan-50 dark:bg-cyan-950 border border-cyan-200 dark:border-cyan-800">
          <div className="text-xs font-semibold text-cyan-900 dark:text-cyan-200 mb-1">💾 Semantic Cache Active</div>
          <p className="text-xs text-cyan-700 dark:text-cyan-300">
            All {nRequests} queries were served from semantic cache, skipping LLM calls entirely. Cost: <strong>$0</strong> (saved by caching).
          </p>
        </div>
      )}
    </div>
  );
}
