"use client";

import type { DashboardSnapshot } from "@/lib/types";

export function CacheStatsPanel({ snapshot }: { snapshot: DashboardSnapshot }) {
  const llm = (snapshot as any).llmSummary;
  const raw = (snapshot as any).rawGraphResults || [];

  // Count cached queries
  const cachedCount = raw.filter((r: any) => r.cached === true).length;
  const totalQueries = raw.length;
  const cacheHitRate = totalQueries ? ((cachedCount / totalQueries) * 100).toFixed(1) : "0";

  // Get cache stats from llmSummary if available
  const graphragCacheHits = llm?.graphrag?.cached_hits || 0;
  const baselineCacheHits = llm?.baseline?.cached_hits || 0;

  if (cachedCount === 0 && graphragCacheHits === 0 && baselineCacheHits === 0) {
    return null; // Don't show if no cache activity
  }

  return (
    <div className="rounded-lg bg-gradient-to-br from-cyan-50 to-blue-50 dark:from-cyan-950 dark:to-blue-950 border border-cyan-200 dark:border-cyan-800 p-5">
      <div className="flex items-center justify-between mb-3">
        <div className="text-xs font-semibold uppercase tracking-wide text-cyan-900 dark:text-cyan-200">
          Semantic caching stats
        </div>
        <div className="text-2xl">💾</div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        {/* Cached queries */}
        <div>
          <div className="text-2xl font-bold tabular-nums text-cyan-700 dark:text-cyan-300">{cachedCount}</div>
          <div className="text-xs text-cyan-600 dark:text-cyan-400 mt-1">
            Cached queries ({cacheHitRate}% of {totalQueries})
          </div>
        </div>

        {/* GraphRAG cache hits */}
        {graphragCacheHits > 0 && (
          <div>
            <div className="text-2xl font-bold tabular-nums text-cyan-700 dark:text-cyan-300">{graphragCacheHits}</div>
            <div className="text-xs text-cyan-600 dark:text-cyan-400 mt-1">GraphRAG cache hits</div>
          </div>
        )}

        {/* Baseline cache hits */}
        {baselineCacheHits > 0 && (
          <div>
            <div className="text-2xl font-bold tabular-nums text-cyan-700 dark:text-cyan-300">{baselineCacheHits}</div>
            <div className="text-xs text-cyan-600 dark:text-cyan-400 mt-1">Baseline cache hits</div>
          </div>
        )}
      </div>

      <p className="mt-3 text-xs text-cyan-700 dark:text-cyan-300 italic">
        Repeated questions skip the LLM entirely, reducing latency & cost. Semantic cache maintained in JSONL format.
      </p>
    </div>
  );
}
