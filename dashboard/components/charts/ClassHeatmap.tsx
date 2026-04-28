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
                  if (v >= 0.55)
                    cellCls =
                      "rounded border border-emerald-200 bg-emerald-50 px-2 py-2 text-center font-mono text-[11px] tabular-nums text-emerald-900 dark:border-emerald-900/80 dark:bg-emerald-950/50 dark:text-emerald-200/95";
                  else if (v <= 0.45)
                    cellCls =
                      "rounded border border-rose-200 bg-rose-50 px-2 py-2 text-center font-mono text-[11px] tabular-nums text-rose-900 dark:border-rose-900/70 dark:bg-rose-950/40 dark:text-rose-200/95";
                  else
                    cellCls =
                      "rounded border border-zinc-200 bg-zinc-100 px-2 py-2 text-center font-mono text-[11px] tabular-nums text-zinc-800 dark:border-zinc-700/70 dark:bg-zinc-900 dark:text-zinc-300";
                }

                return (
                  <td key={m} className="px-2 py-2">
                    <div
                      className={cellCls}
                      title={
                        v === null ? "n/a" : `${(v * 100).toFixed(0)}% GraphRAG wins (normalized)`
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
        Cell = GraphRAG win rate (&gt;55% favorable, &lt;45% unfavorable, vs tie band).
      </p>
      {rows.length === 0 && (
        <p className="mt-4 text-sm text-zinc-500">No rows in synced CSV.</p>
      )}
    </div>
  );
}
