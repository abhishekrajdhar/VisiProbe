// Chart helpers for the results pages, in the style of components/charts.tsx. Values come from API responses only;
// a missing value is a gap in the chart and "n/a" in the table, never interpolated.
import type { ReactNode } from "react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartFrame, colorFor } from "../charts";
import { runLabel } from "../../lib/labels";
import { useApp } from "../../store/app";
import { cellVal, ciOf, fpct, isBlindRun, isNum } from "./common";

export interface RunSeries { key: string; run: string; name: string; color: string }

/** One series per run with a key Recharts can use (run ids contain dots, which Recharts reads as paths). */
export function runSeries(runs: { run: string; simulated?: boolean; blind?: boolean }[]): RunSeries[] {
  return runs.map((r, i) => {
    const base = colorFor(r.run, i);
    const blind = isBlindRun(r.run, r.blind);
    // image-withheld runs share their model's hue, drawn translucent so the two bars stay distinguishable
    return { key: `s${i}`, run: r.run, name: runLabel(r.run) + (r.simulated && !/^SIMULATED/i.test(r.run) ? " (simulated)" : ""), color: blind ? `${base}80` : base };
  });
}

/** Rows for GroupedBars: one per category, one value per series, with n and the 95% interval for the tooltip and error bars. */
export function cellRows(cats: { key: string; label: string }[], series: RunSeries[], get: (run: string, cat: string) => any) {
  return cats.map((c) => {
    const row: Record<string, any> = { label: c.label };
    for (const s of series) {
      const cell = get(s.run, c.key);
      const v = cellVal(cell);
      row[s.key] = v;
      if (cell && isNum(cell.n)) row[`${s.key}__n`] = cell.n;
      const ci = ciOf(cell);
      if (ci) row[`${s.key}__ci`] = ci;
    }
    return row;
  });
}

export interface CurveSeries { name: string; color: string; points: { x: number; y: number; n?: number }[] }

function CurveTip({ active, payload, xLabel, yLabel, xPct, yPct }: { active?: boolean; payload?: any[]; xLabel: string; yLabel: string; xPct?: boolean; yPct?: boolean }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="glass px-3 py-2 text-[12px]">
      {payload.map((p, i) => (
        <div key={i} className="flex items-center gap-2 text-fg-muted">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color }} />
          <span className="truncate">{p.name}</span>
          <span className="ml-auto tabular text-fg">{xLabel} {xPct ? fpct(p.payload.x, 0) : p.payload.x?.toFixed?.(2)} · {yLabel} {yPct ? fpct(p.payload.y) : p.payload.y?.toFixed?.(2)}</span>
          {isNum(p.payload.n) && <span className="tabular text-fg-dim">n={p.payload.n}</span>}
        </div>
      ))}
    </div>
  );
}

/** Lines over a numeric x axis (reliability diagram, risk-coverage curve). */
export function Curves({ series, xLabel, yLabel, height = 300, diagonal, xPct = true, yPct = true, caption }: {
  series: CurveSeries[]; xLabel: string; yLabel: string; height?: number; diagonal?: boolean; xPct?: boolean; yPct?: boolean; caption?: ReactNode;
}) {
  const reduced = useApp((s) => s.motion) === "reduced";
  const axis = { stroke: "rgba(148,163,184,0.35)", tick: { fill: "#9aa6bb", fontSize: 11 }, tickLine: false };
  return (
    <ChartFrame height={height} caption={caption}>
      <ResponsiveContainer>
        <LineChart margin={{ top: 8, right: 12, bottom: 18, left: -4 }}>
          <CartesianGrid stroke="rgba(148,163,184,0.1)" />
          <XAxis type="number" dataKey="x" domain={[0, 1]} {...axis} tickFormatter={(v) => (xPct ? `${Math.round(v * 100)}%` : String(v))}
            label={{ value: xLabel, position: "insideBottom", offset: -10, fill: "#6b778d", fontSize: 11 }} />
          <YAxis type="number" domain={[0, 1]} {...axis} width={48} tickFormatter={(v) => (yPct ? `${Math.round(v * 100)}%` : String(v))} />
          {diagonal && <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="rgba(230,236,246,0.35)" strokeDasharray="4 4" />}
          <Tooltip content={<CurveTip xLabel={xLabel} yLabel={yLabel} xPct={xPct} yPct={yPct} />} />
          <Legend wrapperStyle={{ fontSize: 12, color: "#9aa6bb", paddingTop: 8 }} iconType="circle" iconSize={8} verticalAlign="top" />
          {series.map((s) => (
            <Line key={s.name} data={s.points} dataKey="y" name={s.name} stroke={s.color} strokeWidth={2} type="linear"
              dot={s.points.length <= 20 ? { r: 3, fill: s.color, strokeWidth: 0 } : false} isAnimationActive={!reduced} connectNulls={false} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** A count matrix drawn as a table whose cells are shaded by count; the numbers are always printed. */
export function HeatTable({ rows, cols, get, rowHead, caption }: {
  rows: { key: string; label: string }[]; cols: { key: string; label: string }[]; get: (r: string, c: string) => number | null; rowHead: string; caption?: ReactNode;
}) {
  const all = rows.flatMap((r) => cols.map((c) => get(r.key, c.key))).filter(isNum);
  const max = Math.max(1, ...all);
  return (
    <div>
      <div className="overflow-x-auto rounded-lg border border-line">
        <table className="vp-table">
          <thead><tr><th>{rowHead}</th>{cols.map((c) => <th key={c.key} className="num">{c.label}</th>)}</tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key}>
                <td className="font-medium">{r.label}</td>
                {cols.map((c) => {
                  const v = get(r.key, c.key);
                  return (
                    <td key={c.key} className="num" style={isNum(v) && v > 0 ? { background: `rgba(56,214,245,${(0.08 + 0.42 * (v / max)).toFixed(3)})` } : undefined}>
                      {isNum(v) ? (v === 0 ? <span className="text-fg-dim">0</span> : v) : <span className="text-fg-dim">n/a</span>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {caption && <p className="mt-2 text-[11.5px] leading-relaxed text-fg-dim">{caption}</p>}
    </div>
  );
}
