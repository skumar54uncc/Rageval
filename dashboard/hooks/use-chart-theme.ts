"use client";

import { useMemo } from "react";
import { useTheme } from "next-themes";

import type { ChartPalette } from "@/lib/chartTheme";
import { CHART_DARK, CHART_LIGHT } from "@/lib/chartTheme";

/** Resolved palette for Recharts · defaults to dark while theme hydrates. */
export function useChartThemeColors(): ChartPalette {
  const { resolvedTheme } = useTheme();
  return useMemo(() => {
    if (resolvedTheme === "light") return CHART_LIGHT;
    return CHART_DARK;
  }, [resolvedTheme]);
}
