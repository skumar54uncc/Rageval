"use client";

import React, { useState } from "react";
import type { DashboardSnapshot } from "@/lib/types";

export function PerRequestTable({ snapshot }: { snapshot: DashboardSnapshot }) {
  const raw = (snapshot as any).rawGraphResults || [];
  const [expandedId, setExpandedId] = useState<string | null>(null);

  if (!raw.length) {
    return (
      <div className="text-center py-8 text-sm text-zinc-500 dark:text-zinc-400">
        No per-request data available. Run eval/run_week3_pipeline.py to generate results.
      </div>
    );
  }

  // Check if any row has cost data
  const hasCostData = raw.some((r: any) => (r.llm_cost_usd || 0) > 0);

  const toggleExpand = (id: string) => {
    setExpandedId(expandedId === id ? null : id);
  };

  return (
    <div>
      {!hasCostData && (
        <div className="mb-4 p-3 rounded-md bg-amber-50 dark:bg-amber-950 border border-amber-200 dark:border-amber-800">
          <p className="text-xs text-amber-700 dark:text-amber-300">
            <strong>Note:</strong> Cost data not found. Run <code className="font-mono">python eval/backfill_costs.py</code> to estimate and backfill costs from existing results.
          </p>
        </div>
      )}
      <div className="overflow-x-auto">
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="border-b border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-900">
              <th className="text-left px-4 py-3 font-semibold text-zinc-900 dark:text-white">ID</th>
              <th className="text-left px-4 py-3 font-semibold text-zinc-900 dark:text-white">Class</th>
              <th className="text-left px-4 py-3 font-semibold text-zinc-900 dark:text-white">Question (truncated)</th>
              <th className="text-right px-4 py-3 font-semibold text-zinc-900 dark:text-white">Retr (ms)</th>
              <th className="text-right px-4 py-3 font-semibold text-zinc-900 dark:text-white">LLM (ms)</th>
              <th className="text-right px-4 py-3 font-semibold text-zinc-900 dark:text-white">Total (ms)</th>
              <th className="text-right px-4 py-3 font-semibold text-zinc-900 dark:text-white">Tokens</th>
              <th className="text-right px-4 py-3 font-semibold text-zinc-900 dark:text-white">Cost</th>
              <th className="text-center px-4 py-3 font-semibold text-zinc-900 dark:text-white">Cached</th>
            </tr>
          </thead>
          <tbody>
            {raw.map((row: any, idx: number) => {
              const retrieval = (row.retrieval_latency_seconds || 0) * 1000;
              const llm_time = (row.llm_latency_seconds || 0) * 1000;
              const total = (row.latency_seconds || 0) * 1000;
              const cost = row.llm_cost_usd || 0;
              const totalTokens = (row.total_tokens_estimated || row.prompt_tokens_estimated || 0) +
                (row.completion_tokens_estimated || 0);
              const question = row.question || row.user_input || "";
              const truncatedQ = question.length > 60 ? question.substring(0, 60) + "..." : question;
              const isExpanded = expandedId === row.id;

              return (
                <React.Fragment key={idx}>
                  <tr
                    className="border-b border-zinc-100 dark:border-zinc-800 hover:bg-zinc-50 dark:hover:bg-zinc-900 cursor-pointer"
                    onClick={() => toggleExpand(row.id)}
                  >
                    <td className="px-4 py-3 font-mono text-xs text-zinc-700 dark:text-zinc-300">{row.id}</td>
                    <td className="px-4 py-3 text-xs text-zinc-600 dark:text-zinc-400">{row.class}</td>
                    <td className="px-4 py-3 text-xs text-zinc-600 dark:text-zinc-400 max-w-xs truncate">
                      {truncatedQ}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs text-zinc-700 dark:text-zinc-300">
                      {retrieval > 0 ? retrieval.toFixed(1) : "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs text-zinc-700 dark:text-zinc-300">
                      {llm_time > 0 ? llm_time.toFixed(1) : "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-zinc-900 dark:text-white">
                      {total > 0 ? total.toFixed(1) : "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs text-zinc-600 dark:text-zinc-400">
                      {totalTokens > 0 ? totalTokens.toLocaleString() : "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs text-zinc-700 dark:text-zinc-300">
                      {cost > 0 ? `$${cost.toFixed(6)}` : cost === 0 ? "$0.000000" : "—"}
                    </td>
                    <td className="px-4 py-3 text-center">
                      {row.cached ? (
                        <span className="inline-flex items-center justify-center w-5 h-5 rounded bg-green-100 dark:bg-green-900 text-green-700 dark:text-green-300 text-xs font-bold">
                          ✓
                        </span>
                      ) : (
                        <span className="text-zinc-400 dark:text-zinc-600">—</span>
                      )}
                    </td>
                  </tr>
                  {isExpanded && (
                    <tr className="bg-zinc-50 dark:bg-zinc-900 border-b border-zinc-100 dark:border-zinc-800">
                      <td colSpan={9} className="px-4 py-4">
                        <div className="space-y-2">
                          <div>
                            <div className="text-xs font-semibold text-zinc-700 dark:text-zinc-300 mb-1">
                              Full Question
                            </div>
                            <div className="text-xs text-zinc-600 dark:text-zinc-400 p-2 bg-white dark:bg-zinc-950 rounded border border-zinc-200 dark:border-zinc-700">
                              {question}
                            </div>
                          </div>
                          {row.graphrag_answer && (
                            <div>
                              <div className="text-xs font-semibold text-zinc-700 dark:text-zinc-300 mb-1">
                                Answer
                              </div>
                              <div className="text-xs text-zinc-600 dark:text-zinc-400 p-2 bg-white dark:bg-zinc-950 rounded border border-zinc-200 dark:border-zinc-700 max-h-32 overflow-y-auto">
                                {row.graphrag_answer}
                              </div>
                            </div>
                          )}
                          {row.error && (
                            <div className="text-xs font-semibold text-red-600 dark:text-red-400">
                              Error: {row.error}
                            </div>
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
