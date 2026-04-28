"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useChartThemeColors } from "@/hooks/use-chart-theme";

type Row = { metric: string; graphrag: number; baseline: number };

export function MetricCompareChart({ data }: { data: Row[] }) {
  const CHART = useChartThemeColors();

  return (
    <div className="h-[300px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          margin={{ top: 8, right: 12, left: 0, bottom: 64 }}
          barGap={2}
        >
          <CartesianGrid stroke={CHART.grid} strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="metric"
            tick={{ fill: CHART.tick, fontSize: 11 }}
            interval={0}
            angle={-35}
            textAnchor="end"
            height={68}
            tickLine={false}
            axisLine={{ stroke: CHART.grid }}
          />
          <YAxis
            domain={[0, 1]}
            tick={{ fill: CHART.tick, fontSize: 11 }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(v) => v.toFixed(1)}
            width={36}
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
            labelStyle={{ color: CHART.label, marginBottom: 4 }}
            formatter={(value: number, name: string) => [value.toFixed(3), name]}
          />
          <Legend
            wrapperStyle={{ fontSize: 12, paddingTop: 12, color: CHART.tick }}
          />
          <Bar
            dataKey="graphrag"
            name="GraphRAG"
            fill={CHART.primary}
            maxBarSize={28}
            radius={[2, 2, 0, 0]}
          />
          <Bar
            dataKey="baseline"
            name="Baseline RAG"
            fill={CHART.secondary}
            maxBarSize={28}
            radius={[2, 2, 0, 0]}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
