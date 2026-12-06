/**
 * Colors for chart series, in a fixed order. The first five were checked for color-blind
 * safety on a white surface (neighbor pairs stay apart for every common type of color
 * blindness). Give each series the next slot in order and never reuse a slot: past eight
 * series, group the rest or split the chart.
 */
export const SERIES_COLORS = [
  "#2a78d6", // blue
  "#eb6834", // orange
  "#1baf7a", // aqua
  "#eda100", // yellow
  "#e87ba4", // magenta
  "#008300", // green
  "#6250d6", // violet
  "#e34948", // red
] as const;

/** Thin chart lines: gridlines and the zero line. */
export const CHART_LINES = {
  grid: "#e2e8f0",
  baseline: "#cbd5e1",
} as const;

/** The color for series number `index` (0-based). Grey once the eight slots are used up. */
export function seriesColor(index: number): string {
  return SERIES_COLORS[index] ?? "#94a3b8";
}
