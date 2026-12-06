import { useState, type KeyboardEvent, type PointerEvent } from "react";

import { ChartTooltip, LineKey } from "@shared/components/charts/ChartTooltip";
import { CHART_LINES, seriesColor } from "@shared/components/charts/palette";
import { niceTicks } from "@shared/components/charts/scale";
import { useChartWidth } from "@shared/components/charts/useChartWidth";

import { shortDay, units } from "../format";
import type { ForecastPoint } from "../types";

interface ForecastChartProps {
  title: string;
  history: { date: string; value: number }[];
  forecast: ForecastPoint[];
}

interface Point {
  date: string;
  sold: number | null;
  value: number | null;
  low: number | null;
  high: number | null;
}

const HEIGHT = 300;
const MARGIN = { top: 12, right: 24, bottom: 28, left: 52 };
const PAST = seriesColor(0);
const AHEAD = seriesColor(1);

/** Past sales (line), the forecast (dashed line) and its low-high band (shaded). */
export function ForecastChart({ title, history, forecast }: ForecastChartProps) {
  const [boxRef, width] = useChartWidth();
  const [active, setActive] = useState<number | null>(null);

  const points: Point[] = [
    ...history.map((h) => ({ date: h.date, sold: h.value, value: null, low: null, high: null })),
    ...forecast.map((f) => ({
      date: f.date,
      sold: null,
      value: f.value,
      low: f.low,
      high: f.high,
    })),
  ];
  // The forecast line starts at the last real day, so the two lines join.
  if (history.length && forecast.length) {
    const last = points[history.length - 1];
    points[history.length - 1] = { ...last, value: last.sold, low: last.sold, high: last.sold };
  }
  const count = points.length;
  const plotWidth = Math.max(40, width - MARGIN.left - MARGIN.right);
  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const max = Math.max(0, ...points.flatMap((p) => [p.sold ?? 0, p.high ?? 0, p.value ?? 0]));
  const ticks = niceTicks(max);
  const top = ticks[ticks.length - 1];
  const x = (i: number) =>
    MARGIN.left + (count <= 1 ? plotWidth / 2 : (i / (count - 1)) * plotWidth);
  const y = (v: number) => MARGIN.top + plotHeight - (v / top) * plotHeight;
  const labelEvery = Math.max(1, Math.ceil(count / Math.max(1, Math.floor(plotWidth / 64))));

  const path = (key: "sold" | "value") =>
    points
      .map((p, i) => (p[key] === null ? null : `${x(i)},${y(p[key] as number)}`))
      .filter(Boolean)
      .map((xy, i) => `${i === 0 ? "M" : "L"}${xy}`)
      .join("");
  const bandPoints = points.map((p, i) => ({ i, p })).filter(({ p }) => p.low !== null);
  const band =
    bandPoints.length > 1
      ? `M${bandPoints.map(({ i, p }) => `${x(i)},${y(p.high as number)}`).join("L")}L${[
          ...bandPoints,
        ]
          .reverse()
          .map(({ i, p }) => `${x(i)},${y(p.low as number)}`)
          .join("L")}Z`
      : "";
  const todayX = history.length ? x(history.length - 1) : null;

  function pick(event: PointerEvent<SVGRectElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const index =
      count <= 1 ? 0 : Math.round(((event.clientX - box.left) / plotWidth) * (count - 1));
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

  const current = active !== null ? points[active] : null;

  return (
    <div>
      <ul
        className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-700"
        aria-label="Legend"
      >
        <li className="flex items-center gap-1.5">
          <LineKey color={PAST} />
          Sold
        </li>
        <li className="flex items-center gap-1.5">
          <LineKey color={AHEAD} />
          Forecast
        </li>
        <li className="flex items-center gap-1.5">
          <svg aria-hidden width="16" height="10">
            <rect width="16" height="10" rx="2" fill={AHEAD} opacity={0.18} />
          </svg>
          Likely range (low to high)
        </li>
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
              />
              <text
                x={MARGIN.left - 8}
                y={y(tick)}
                dy="0.35em"
                textAnchor="end"
                className="fill-slate-500 text-[11px] tabular-nums"
              >
                {units(tick)}
              </text>
            </g>
          ))}
          {points.map((p, i) =>
            i % labelEvery === 0 ? (
              <text
                key={p.date}
                x={x(i)}
                y={HEIGHT - 8}
                textAnchor="middle"
                className="fill-slate-500 text-[11px]"
              >
                {shortDay(p.date)}
              </text>
            ) : null,
          )}
          {todayX !== null && (
            <line
              x1={todayX}
              x2={todayX}
              y1={MARGIN.top}
              y2={MARGIN.top + plotHeight}
              stroke={CHART_LINES.baseline}
              strokeDasharray="3 3"
            />
          )}
          {band && <path d={band} fill={AHEAD} opacity={0.18} />}
          <path d={path("sold")} fill="none" stroke={PAST} strokeWidth={2} strokeLinejoin="round" />
          <path
            d={path("value")}
            fill="none"
            stroke={AHEAD}
            strokeWidth={2}
            strokeDasharray="6 4"
            strokeLinejoin="round"
          />
          {active !== null && (
            <line
              x1={x(active)}
              x2={x(active)}
              y1={MARGIN.top}
              y2={MARGIN.top + plotHeight}
              stroke={CHART_LINES.baseline}
            />
          )}
        </svg>
        <svg width={width} height={HEIGHT} className="absolute inset-0 block">
          <rect
            role="img"
            tabIndex={0}
            aria-label={`${title}. Use the left and right arrow keys to read each day.`}
            x={MARGIN.left}
            y={MARGIN.top}
            width={plotWidth}
            height={plotHeight}
            fill="transparent"
            className="outline-none focus-visible:stroke-slate-400"
            onPointerMove={pick}
            onPointerLeave={() => setActive(null)}
            onFocus={() => setActive((value) => value ?? 0)}
            onBlur={() => setActive(null)}
            onKeyDown={handleKey}
          />
        </svg>
        {current && active !== null && (
          <ChartTooltip x={x(active)} y={MARGIN.top} boxWidth={width}>
            <p className="mb-1 text-slate-500">{shortDay(current.date)}</p>
            {current.sold !== null && (
              <p>
                Sold: <span className="font-semibold text-slate-900">{units(current.sold)}</span>
              </p>
            )}
            {current.value !== null && current.sold === null && (
              <>
                <p>
                  Forecast:{" "}
                  <span className="font-semibold text-slate-900">{units(current.value)}</span>
                </p>
                <p className="text-slate-500">
                  Range {units(current.low)} to {units(current.high)}
                </p>
              </>
            )}
          </ChartTooltip>
        )}
      </div>
      <p className="sr-only" aria-live="polite">
        {current
          ? current.sold !== null
            ? `${shortDay(current.date)}: sold ${units(current.sold)}`
            : `${shortDay(current.date)}: forecast ${units(current.value)}, range ${units(current.low)} to ${units(current.high)}`
          : ""}
      </p>
    </div>
  );
}
