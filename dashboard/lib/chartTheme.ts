/** Dark-theme chart chrome (matches dashboard dark mode) */
export const CHART_DARK = {
  grid: "#27272a",
  axis: "#a1a1aa",
  tick: "#71717a",
  label: "#fafafa",
  primary: "#3b82f6",
  secondary: "#71717a",
  tertiary: "#475569",
  tooltipBg: "#18181b",
  tooltipBorder: "#27272a",
  winRateFill: "#2563eb",
  cursorFill: "rgb(39 39 42 / 0.35)",
} as const;

/** Light-theme chart chrome */
export const CHART_LIGHT = {
  grid: "#e4e4e7",
  axis: "#52525b",
  tick: "#71717a",
  label: "#18181b",
  primary: "#2563eb",
  secondary: "#a1a1aa",
  tertiary: "#d4d4d8",
  tooltipBg: "#ffffff",
  tooltipBorder: "#e4e4e7",
  winRateFill: "#2563eb",
  cursorFill: "rgb(228 228 231 / 0.6)",
} as const;

export type ChartPalette = typeof CHART_DARK | typeof CHART_LIGHT;
