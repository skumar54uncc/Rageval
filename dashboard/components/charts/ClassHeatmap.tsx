"use client";

import { METRIC_KEYS, METRIC_LABELS } from "@/lib/metrics";
import type { WinByClassRow } from "@/lib/types";

function clamp01(x: number | null): number | null {
  if (x === null || Number.isNaN(x)) return null;
  return Math.min(1, Math.max(0, x));
}

export function ClassHeatmap({ rows }: { rows: WinByClassRow[] }) {
  const metrics = METRIC_KEYS;

  return (
    <div className="overflow-auto">
      <table className="w-full min-w-[520px] border-collapse text-xs">
        <thead>
          <tr className="border-b border-zinc-200 dark:border-zinc-800">
            <th
              scope="col"
              className="sticky left-0 z-10 bg-zinc-50 py-3 pl-0 pr-3 text-left text-[11px] font-medium uppercase tracking-wide text-zinc-500 dark:bg-zinc-950 dark:text-zinc-500"
            >
              Class
            </th>
            {metrics.map((m) => (
              <th
                key={m}
                scope="col"
                className="px-2 py-3 text-center text-[11px] font-medium leading-tight text-zinc-500 dark:text-zinc-500"
              >
                {METRIC_LABELS[m]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.class} className="border-b border-zinc-200/90 dark:border-zinc-800/80">
              <th
                scope="row"
                className="sticky left-0 z-10 whitespace-nowrap bg-zinc-50 py-2.5 pr-3 text-left font-mono text-[11px] font-normal text-zinc-700 dark:bg-zinc-950 dark:text-zinc-300"
              >
                {r.class.replace(/_/g, " ")}
              </th>
              {metrics.map((m) => {
                const v = clamp01(r.metrics[m].winRate);
                let cellCls =
                  "rounded border border-zinc-200 bg-zinc-100 px-2 py-2 text-center font-mono text-[11px] tabular-nums text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400";

                if (v !== null) {
                  // Sequential blue scale: 0% = very light gray, 100% = strong blue
                  if (v < 0.1)
                    cellCls =
                      "rounded border border-zinc-300 bg-zinc-50 px-2 py-2 text-center font-mono text-[11px] tabular-nums text-zinc-700 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-400";
                  else if (v < 0.25)
                    cellCls =
                      "rounded border border-blue-100 bg-blue-50 px-2 py-2 text-center font-mono text-[11px] tabular-nums text-blue-700 dark:border-blue-900/50 dark:bg-blue-950/30 dark:text-blue-300";
                  else if (v < 0.5)
                    cellCls =
                      "rounded border border-blue-300 bg-blue-100 px-2 py-2 text-center font-mono text-[11px] tabular-nums text-blue-800 dark:border-blue-700/60 dark:bg-blue-900/40 dark:text-blue-200";
                  else if (v < 0.75)
                    cellCls =
                      "rounded border border-blue-500 bg-blue-300 px-2 py-2 text-center font-mono text-[11px] tabular-nums text-blue-900 dark:border-blue-600 dark:bg-blue-700/60 dark:text-blue-50";
                  else
                    cellCls =
                      "rounded border border-blue-700 bg-blue-600 px-2 py-2 text-center font-mono text-[11px] tabular-nums text-white dark:border-blue-600 dark:bg-blue-600 dark:text-white";
                }

                return (
                  <td key={m} className="px-2 py-2">
                    <div
                      className={cellCls}
                      title={
                        v === null ? "n/a" : `${(v * 100).toFixed(0)}% GraphRAG wins`
                      }
                    >
                      {v === null ? "—" : `${(v * 100).toFixed(0)}%`}
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-3 text-[11px] leading-relaxed text-zinc-500 dark:text-zinc-600">
        Sequential blue scale: light gray = low win rate, strong blue = high win rate. GraphRAG dominates on multi-hop queries (global thematic, local global), trails on single-fact lookups (local specific).
      </p>
      {rows.length === 0 && (
        <p className="mt-4 text-sm text-zinc-500">No rows in synced CSV.</p>
      )}
    </div>
  );
}
