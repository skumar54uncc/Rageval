"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { METRIC_LABELS } from "@/lib/metrics";
import type { WinOverallRow } from "@/lib/types";
import { useChartThemeColors } from "@/hooks/use-chart-theme";

export function WinRateBars({ rows }: { rows: WinOverallRow[] }) {
  const CHART = useChartThemeColors();

  const data = rows.map((r) => ({
    metric: METRIC_LABELS[r.metric as keyof typeof METRIC_LABELS] ?? r.metric,
    rate: Math.max(0, Math.min(1, r.graphrag_win_rate)),
  }));

  return (
    <div className="h-[280px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          layout="vertical"
          margin={{ left: 4, right: 28, top: 8, bottom: 8 }}
        >
          <CartesianGrid stroke={CHART.grid} strokeDasharray="3 3" horizontal={false} />
          <XAxis
            type="number"
            domain={[0, 1]}
            tick={{ fill: CHART.tick, fontSize: 11 }}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            type="category"
            dataKey="metric"
            width={132}
            tick={{ fill: CHART.tick, fontSize: 11 }}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            cursor={{ fill: CHART.cursorFill }}
            contentStyle={{
              background: CHART.tooltipBg,
              border: `1px solid ${CHART.tooltipBorder}`,
              borderRadius: 6,
              fontSize: 12,
              fontFamily: "var(--font-mono), ui-monospace, monospace",
            }}
            formatter={(v: number) => [`${(v * 100).toFixed(1)}%`, "GraphRAG win rate"]}
          />
          <Bar
            dataKey="rate"
            fill={CHART.winRateFill}
            maxBarSize={18}
            radius={[0, 3, 3, 0]}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
