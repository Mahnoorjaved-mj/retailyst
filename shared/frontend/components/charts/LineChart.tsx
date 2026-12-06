import { useState, type KeyboardEvent, type PointerEvent } from "react";

import { ChartTooltip, LineKey } from "./ChartTooltip";
import { CHART_LINES, seriesColor } from "./palette";
import { niceTicks } from "./scale";
import { useChartWidth } from "./useChartWidth";

export interface LineSeries {
  key: string;
  name: string;
  /** One value per x label. null = no data for that point (the line has a gap). */
  values: (number | null)[];
}

interface LineChartProps {
  /** What the chart shows. Screen readers hear it as the chart's name. */
  title: string;
  xLabels: string[];
  /** Up to eight series. Each keeps its color slot by its place in this list. */
  series: LineSeries[];
  formatValue?: (value: number) => string;
  formatX?: (label: string) => string;
}

const HEIGHT = 280;
const MARGIN = { top: 12, right: 64, bottom: 28, left: 52 };
const LABEL_GAP = 13;

/** The parts of a series between gaps, as SVG path data. */
function linePaths(values: (number | null)[], x: (i: number) => number, y: (v: number) => number) {
  const paths: string[] = [];
  let current = "";
  values.forEach((value, i) => {
    if (value === null) {
      if (current) paths.push(current);
      current = "";
      return;
    }
    current += `${current ? "L" : "M"}${x(i)},${y(value)}`;
  });
  if (current) paths.push(current);
  return paths.filter((d) => d.includes("L"));
}

/** Points with no neighbor on either side would be invisible as a line, so they get a dot. */
function lonePoints(values: (number | null)[]): number[] {
  return values.flatMap((value, i) =>
    value !== null && (values[i - 1] ?? null) === null && (values[i + 1] ?? null) === null
      ? [i]
      : [],
  );
}

function lastIndex(values: (number | null)[]): number {
  for (let i = values.length - 1; i >= 0; i -= 1) if (values[i] !== null) return i;
  return -1;
}

/** Lines over time with a legend, end labels, and a crosshair that reads every series at once. */
export function LineChart({
  title,
  xLabels,
  series,
  formatValue = (value) => String(value),
  formatX = (label) => label,
}: LineChartProps) {
  const [boxRef, width] = useChartWidth();
  const [active, setActive] = useState<number | null>(null);

  const shown = series.slice(0, 8);
  const count = xLabels.length;
  const plotWidth = Math.max(40, width - MARGIN.left - MARGIN.right);
  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const all = shown.flatMap((s) => s.values.filter((v): v is number => v !== null));
  const ticks = niceTicks(Math.max(0, ...all));
  const top = ticks[ticks.length - 1];
  const x = (i: number) =>
    MARGIN.left + (count <= 1 ? plotWidth / 2 : (i / (count - 1)) * plotWidth);
  const y = (value: number) => MARGIN.top + plotHeight - (value / top) * plotHeight;
  const labelEvery = Math.max(1, Math.ceil(count / Math.max(1, Math.floor(plotWidth / 64))));

  // Direct end labels only for a few series, and never two on top of each other.
  const endLabels: { key: string; y: number; text: string; x: number }[] = [];
  if (shown.length <= 4) {
    for (const s of shown) {
      const i = lastIndex(s.values);
      if (i < 0) continue;
      const labelY = y(s.values[i] as number);
      if (endLabels.some((label) => Math.abs(label.y - labelY) < LABEL_GAP)) continue;
      endLabels.push({ key: s.key, y: labelY, x: x(i), text: formatValue(s.values[i] as number) });
    }
  }

  function pick(event: PointerEvent<SVGRectElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const offset = event.clientX - box.left;
    const index = count <= 1 ? 0 : Math.round((offset / plotWidth) * (count - 1));
    setActive(Math.min(count - 1, Math.max(0, index)));
  }

  function handleKey(event: KeyboardEvent<SVGRectElement>) {
    if (count === 0) return;
    let next: number | null = null;
    if (event.key === "ArrowRight") next = Math.min(count - 1, (active ?? -1) + 1);
    if (event.key === "ArrowLeft") next = Math.max(0, (active ?? count) - 1);
    if (event.key === "Home") next = 0;
    if (event.key === "End") next = count - 1;
    if (next === null) return;
    event.preventDefault();
    setActive(next);
  }

  return (
    <div>
      <ul
        className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-700"
        aria-label="Legend"
      >
        {shown.map((s, index) => (
          <li key={s.key} className="flex items-center gap-1.5">
            <LineKey color={seriesColor(index)} />
            {s.name}
          </li>
        ))}
      </ul>
      <div ref={boxRef} className="relative w-full">
        <svg width={width} height={HEIGHT} className="block overflow-visible" aria-hidden>
          {ticks.map((tick) => (
            <g key={tick}>
              <line
                x1={MARGIN.left}
                x2={MARGIN.left + plotWidth}
                y1={y(tick)}
                y2={y(tick)}
                stroke={tick === 0 ? CHART_LINES.baseline : CHART_LINES.grid}
                strokeWidth={1}
              />
              <text
                x={MARGIN.left - 8}
                y={y(tick)}
                dy="0.35em"
                textAnchor="end"
                className="fill-slate-500 text-[11px] tabular-nums"
              >
                {formatValue(tick)}
              </text>
            </g>
          ))}
          {xLabels.map((label, i) =>
            i % labelEvery === 0 ? (
              <text
                key={label}
                x={x(i)}
                y={HEIGHT - 8}
                textAnchor="middle"
                className="fill-slate-500 text-[11px]"
              >
                {formatX(label)}
              </text>
            ) : null,
          )}

          {active !== null && (
            <line
              x1={x(active)}
              x2={x(active)}
              y1={MARGIN.top}
              y2={MARGIN.top + plotHeight}
              stroke={CHART_LINES.baseline}
              strokeWidth={1}
            />
          )}

          {shown.map((s, index) => {
            const color = seriesColor(index);
            const end = lastIndex(s.values);
            const dots = new Set([...lonePoints(s.values), end]);
            if (active !== null && s.values[active] !== null) dots.add(active);
            return (
              <g key={s.key}>
                {linePaths(s.values, x, y).map((d) => (
                  <path
                    key={d}
                    d={d}
                    fill="none"
                    stroke={color}
                    strokeWidth={2}
                    strokeLinejoin="round"
                    strokeLinecap="round"
                  />
                ))}
                {[...dots]
                  .filter((i) => i >= 0)
                  .map((i) => (
                    <circle
                      key={i}
                      cx={x(i)}
                      cy={y(s.values[i] as number)}
                      r={4}
                      fill={color}
                      stroke="#ffffff"
                      strokeWidth={2}
                    />
                  ))}
              </g>
            );
          })}

          {endLabels.map((label) => (
            <text
              key={label.key}
              x={label.x + 9}
              y={label.y}
              dy="0.35em"
              className="fill-slate-600 text-[11px] font-medium tabular-nums"
            >
              {label.text}
            </text>
          ))}
        </svg>

        {/* The hover and keyboard layer covers the whole plot, so readers aim at a month, not a line. */}
        <svg width={width} height={HEIGHT} className="absolute inset-0 block">
          <rect
            role="img"
            tabIndex={0}
            aria-label={`${title}. Use the left and right arrow keys to read each month.`}
            x={MARGIN.left}
            y={MARGIN.top}
            width={plotWidth}
            height={plotHeight}
            fill="transparent"
            className="outline-none focus-visible:stroke-slate-400"
            onPointerMove={pick}
            onPointerLeave={() => setActive(null)}
            onFocus={() => setActive((current) => current ?? 0)}
            onBlur={() => setActive(null)}
            onKeyDown={handleKey}
          />
        </svg>

        {active !== null && count > 0 && (
          <ChartTooltip x={x(active)} y={MARGIN.top} boxWidth={width}>
            <p className="mb-1 text-slate-500">{formatX(xLabels[active])}</p>
            <ul className="space-y-1">
              {shown.map((s, index) => (
                <li key={s.key} className="flex items-center gap-2">
                  <LineKey color={seriesColor(index)} />
                  <span className="font-semibold text-slate-900 tabular-nums">
                    {s.values[active] === null ? "-" : formatValue(s.values[active] as number)}
                  </span>
                  <span className="truncate text-slate-500">{s.name}</span>
                </li>
              ))}
            </ul>
          </ChartTooltip>
        )}
      </div>
      <p className="sr-only" aria-live="polite">
        {active !== null && count > 0
          ? `${formatX(xLabels[active])}: ${shown
              .map(
                (s) =>
                  `${s.name} ${s.values[active] === null ? "no data" : formatValue(s.values[active] as number)}`,
              )
              .join(", ")}`
          : ""}
      </p>
    </div>
  );
}
