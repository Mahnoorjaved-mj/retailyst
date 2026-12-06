import type { ReactNode } from "react";

interface ChartTooltipProps {
  /** Position inside the chart box, in pixels. */
  x: number;
  y: number;
  /** Width of the chart box, so the tooltip flips to the left near the right edge. */
  boxWidth: number;
  children: ReactNode;
}

const TOOLTIP_WIDTH = 220;

/** A small card that follows the hovered or focused mark. It never holds the only copy of a value. */
export function ChartTooltip({ x, y, boxWidth, children }: ChartTooltipProps) {
  const left = x + 12 + TOOLTIP_WIDTH > boxWidth ? Math.max(0, x - 12 - TOOLTIP_WIDTH) : x + 12;
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute z-10 rounded-md border border-slate-200 bg-white px-3 py-2 text-xs shadow-md"
      style={{ left, top: Math.max(0, y), width: TOOLTIP_WIDTH }}
    >
      {children}
    </div>
  );
}

/** A short stroke in the series color, used as a key in tooltips and legends. */
export function LineKey({ color }: { color: string }) {
  return (
    <svg aria-hidden width="16" height="8" className="shrink-0">
      <line x1="1" y1="4" x2="15" y2="4" stroke={color} strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}
