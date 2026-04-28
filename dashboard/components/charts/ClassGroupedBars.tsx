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
import { useTheme } from "next-themes";

import { METRIC_LABELS } from "@/lib/metrics";
import type { ByClassRow } from "@/lib/types";
import { useChartThemeColors } from "@/hooks/use-chart-theme";

const GR_FAITH = "#2563eb";
const BL_FAITH = "#52525b";
const BL_FAITH_LIGHT = "#94a3b8";
const GR_REL = "#60a5fa";
const BL_REL = "#71717a";
const BL_REL_LIGHT = "#a1a1aa";

export function ClassGroupedBars({ rows }: { rows: ByClassRow[] }) {
  const { resolvedTheme } = useTheme();
  const CHART = useChartThemeColors();
  const light = resolvedTheme === "light";
  const bFaithCol = light ? BL_FAITH_LIGHT : BL_FAITH;
  const bRelCol = light ? BL_REL_LIGHT : BL_REL;

  const data = rows.map((r) => ({
    label: r.class.replace(/_/g, " "),
    gFaith: r.scores.graphrag.faithfulness ?? 0,
    bFaith: r.scores.baseline.faithfulness ?? 0,
    gRel: r.scores.graphrag.answer_relevancy ?? 0,
    bRel: r.scores.baseline.answer_relevancy ?? 0,
  }));

  return (
    <div className="h-[320px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ left: 4, top: 4, bottom: 4, right: 8 }}>
          <CartesianGrid stroke={CHART.grid} strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="label"
            tick={{ fill: CHART.tick, fontSize: 11 }}
            tickLine={false}
            axisLine={{ stroke: CHART.grid }}
            interval={0}
          />
          <YAxis
            domain={[0, 1]}
            tick={{ fill: CHART.tick, fontSize: 11 }}
            tickLine={false}
            axisLine={false}
            width={32}
          />
          <Tooltip
            cursor={{ fill: CHART.cursorFill }}
            contentStyle={{
              background: CHART.tooltipBg,
              border: `1px solid ${CHART.tooltipBorder}`,
              borderRadius: 6,
              fontSize: 11,
              fontFamily: "var(--font-mono), ui-monospace, monospace",
            }}
          />
          <Legend
            wrapperStyle={{ fontSize: 11, paddingTop: 8, color: CHART.tick }}
            iconType="square"
          />
          <Bar
            dataKey="gFaith"
            name={`GraphRAG · ${METRIC_LABELS.faithfulness}`}
            fill={GR_FAITH}
            maxBarSize={16}
            radius={[2, 2, 0, 0]}
          />
          <Bar
            dataKey="bFaith"
            name={`Baseline · ${METRIC_LABELS.faithfulness}`}
            fill={bFaithCol}
            maxBarSize={16}
            radius={[2, 2, 0, 0]}
          />
          <Bar
            dataKey="gRel"
            name={`GraphRAG · ${METRIC_LABELS.answer_relevancy}`}
            fill={GR_REL}
            maxBarSize={16}
            radius={[2, 2, 0, 0]}
          />
          <Bar
            dataKey="bRel"
            name={`Baseline · ${METRIC_LABELS.answer_relevancy}`}
            fill={bRelCol}
            maxBarSize={16}
            radius={[2, 2, 0, 0]}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
