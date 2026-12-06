import { useState } from "react";

import { ChartTooltip } from "./ChartTooltip";
import { CHART_LINES, seriesColor } from "./palette";
import { niceTicks } from "./scale";
import { useChartWidth } from "./useChartWidth";

export interface BarDatum {
  key: string;
  label: string;
  value: number;
}

interface BarChartProps {
  /** What the chart shows. Screen readers hear it as the chart's name. */
  title: string;
  data: BarDatum[];
  /** Name of the measure, shown in the tooltip (for example "Confidence"). */
  valueName: string;
  formatValue?: (value: number) => string;
  /** Fix the end of the axis (for example 100 for percentages). */
  maxValue?: number;
  color?: string;
}

const ROW_HEIGHT = 36;
const BAR_HEIGHT = 20;
const TOP = 8;
const AXIS_BAND = 24;
const VALUE_ROOM = 56;
const RADIUS = 4;

/** A bar with a rounded end at the value and a square end at the zero line. */
function barPath(x0: number, y: number, width: number, height: number): string {
  const r = Math.min(RADIUS, width, height / 2);
  return [
    `M${x0},${y}`,
    `h${width - r}`,
    `a${r},${r} 0 0 1 ${r},${r}`,
    `v${height - 2 * r}`,
    `a${r},${r} 0 0 1 ${-r},${r}`,
    `h${-(width - r)}`,
    "Z",
  ].join(" ");
}

function shorten(label: string, maxChars: number): string {
  return label.length > maxChars ? `${label.slice(0, Math.max(1, maxChars - 1))}…` : label;
}

/** Horizontal bars, one per category, all in one color. Hover or focus a bar for its value. */
export function BarChart({
  title,
  data,
  valueName,
  formatValue = (value) => String(value),
  maxValue,
  color = seriesColor(0),
}: BarChartProps) {
  const [boxRef, width] = useChartWidth();
  const [active, setActive] = useState<number | null>(null);

  const labelWidth = Math.round(Math.min(170, Math.max(90, width * 0.3)));
  const plotLeft = labelWidth + 8;
  const plotWidth = Math.max(40, width - plotLeft - VALUE_ROOM);
  const ticks = niceTicks(maxValue ?? Math.max(0, ...data.map((d) => d.value)));
  const top = ticks[ticks.length - 1];
  const x = (value: number) => plotLeft + (Math.max(0, value) / top) * plotWidth;
  const plotBottom = TOP + data.length * ROW_HEIGHT;
  const height = plotBottom + AXIS_BAND;
  const maxChars = Math.floor(labelWidth / 7);
  const activeDatum = active === null ? null : data[active];

  return (
    <div ref={boxRef} className="relative w-full">
      <svg
        role="group"
        aria-label={title}
        width={width}
        height={height}
        className="block overflow-visible"
      >
        {ticks.map((tick) => (
          <g key={tick} aria-hidden>
            <line
              x1={x(tick)}
              x2={x(tick)}
              y1={TOP}
              y2={plotBottom}
              stroke={tick === 0 ? CHART_LINES.baseline : CHART_LINES.grid}
              strokeWidth={1}
            />
            <text
              x={x(tick)}
              y={plotBottom + 16}
              textAnchor="middle"
              className="fill-slate-500 text-[11px] tabular-nums"
            >
              {formatValue(tick)}
            </text>
          </g>
        ))}

        {data.map((datum, index) => {
          const rowTop = TOP + index * ROW_HEIGHT;
          const barTop = rowTop + (ROW_HEIGHT - BAR_HEIGHT) / 2;
          const barWidth = x(datum.value) - plotLeft;
          const middle = rowTop + ROW_HEIGHT / 2;
          return (
            <g
              key={datum.key}
              tabIndex={0}
              role="img"
              aria-label={`${datum.label}: ${formatValue(datum.value)}`}
              className="outline-none focus-visible:[&>rect]:stroke-slate-400"
              onPointerEnter={() => setActive(index)}
              onPointerLeave={() => setActive(null)}
              onFocus={() => setActive(index)}
              onBlur={() => setActive(null)}
            >
              <rect
                x={0}
                y={rowTop}
                width={width}
                height={ROW_HEIGHT}
                fill="transparent"
                strokeWidth={1}
                rx={4}
              />
              <text
                x={labelWidth}
                y={middle}
                dy="0.35em"
                textAnchor="end"
                className="fill-slate-700 text-xs"
              >
                <title>{datum.label}</title>
                {shorten(datum.label, maxChars)}
              </text>
              {barWidth > 0.5 && (
                <path
                  d={barPath(plotLeft, barTop, barWidth, BAR_HEIGHT)}
                  fill={color}
                  opacity={active === index ? 0.8 : 1}
                />
              )}
              <text
                x={x(datum.value) + 6}
                y={middle}
                dy="0.35em"
                className="fill-slate-700 text-xs font-medium tabular-nums"
              >
                {formatValue(datum.value)}
              </text>
            </g>
          );
        })}
      </svg>

      {activeDatum && active !== null && (
        <ChartTooltip x={x(activeDatum.value)} y={TOP + active * ROW_HEIGHT - 4} boxWidth={width}>
          <p className="text-sm font-semibold text-slate-900">{formatValue(activeDatum.value)}</p>
          <p className="text-slate-500">
            {valueName} · {activeDatum.label}
          </p>
        </ChartTooltip>
      )}
    </div>
  );
}
