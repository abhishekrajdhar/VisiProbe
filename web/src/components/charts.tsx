// Chart kit (Recharts) in the VisiProbe style. Charts only ever plot values passed in from the API; a missing value is
// drawn as a gap and listed as n/a, never interpolated.
import { fixed } from "../lib/labels";
import type { ReactNode } from "react";
import {
  Bar, BarChart, CartesianGrid, Cell, ErrorBar, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { useApp } from "../store/app";

export const SERIES = ["#8b7cff", "#38d6f5", "#f2a33a", "#3ddc97", "#4f8cff", "#ff6b9e", "#c3ccda", "#ffd166"];
export const MODEL_COLOR: Record<string, string> = {
  "claude-fable-5-2": "#ff6b9e", "claude-opus-5-5": "#8b7cff", "claude-sonnet-5-5": "#4f8cff", "claude-haiku-5-5": "#ffd166",
  "qwen2.5-vl-7b-instruct": "#38d6f5", "gemma-3-4b-it": "#f2a33a", "gemma-3-4b-it-unquantized": "#3ddc97",
};
export const colorFor = (run: string, i: number) => MODEL_COLOR[run.replace(/__blind$/, "")] ?? SERIES[i % SERIES.length];

const axis = { stroke: "rgba(148,163,184,0.35)", tick: { fill: "#9aa6bb", fontSize: 11 }, tickLine: false };

export function ChartFrame({ children, height = 280, caption }: { children: ReactNode; height?: number; caption?: ReactNode }) {
  return (
    <figure className="m-0">
      <div style={{ height }} className="w-full">{children}</div>
      {caption && <figcaption className="mt-2 text-[12.5px] leading-relaxed text-fg-dim">{caption}</figcaption>}
    </figure>
  );
}

function TooltipBox({ active, payload, label, percent }: { active?: boolean; payload?: any[]; label?: string; percent?: boolean }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="glass px-3 py-2 text-[13px]">
      <div className="mb-1 font-medium text-fg">{label}</div>
      {payload.map((p) => {
        const n = p.payload?.[`${p.dataKey}__n`];
        const ci = p.payload?.[`${p.dataKey}__ci`];
        return (
          <div key={p.dataKey} className="flex items-center gap-2 text-fg-muted">
            <span className="h-2 w-2 rounded-full" style={{ background: p.color }} />
            <span className="truncate">{p.name}</span>
            <span className="ml-auto tabular text-fg">{p.value === null || p.value === undefined ? "n/a" : percent ? `${fixed(p.value * 100, 1)}%` : p.value}</span>
            {n !== undefined && <span className="tabular text-fg-dim">n={n}</span>}
            {ci && <span className="tabular text-fg-dim">[{fixed(ci[0] * 100, 0)}, {fixed(ci[1] * 100, 0)}]</span>}
          </div>
        );
      })}
    </div>
  );
}

/**
 * Grouped bars: rows = categories, series = runs. Row objects hold `<series>` value (0-1), optional `<series>__n` and
 * `<series>__ci` ([lo, hi]) for the tooltip and error bars.
 */
export function GroupedBars({ data, series, height = 300, percent = true, domain = [0, 1], errorBars = false, caption }: {
  data: Record<string, any>[]; series: { key: string; name: string; color: string }[]; height?: number; percent?: boolean;
  domain?: [number, number]; errorBars?: boolean; caption?: ReactNode;
}) {
  const reduced = useApp((s) => s.motion) === "reduced";
  return (
    <ChartFrame height={height} caption={caption}>
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: -8 }} barCategoryGap="22%" barGap={3}>
          <CartesianGrid vertical={false} stroke="rgba(148,163,184,0.1)" />
          <XAxis dataKey="label" {...axis} interval={0} />
          <YAxis {...axis} domain={domain} tickFormatter={(v) => (percent ? `${Math.round(v * 100)}%` : String(v))} width={48} />
          <Tooltip cursor={{ fill: "rgba(148,163,184,0.06)" }} content={<TooltipBox percent={percent} />} />
          <Legend wrapperStyle={{ fontSize: 12, color: "#9aa6bb" }} iconType="circle" iconSize={8} />
          {series.map((s) => (
            <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color} radius={[4, 4, 0, 0]} isAnimationActive={!reduced} animationDuration={700}>
              {errorBars && <ErrorBar dataKey={(row: Record<string, any>) => {
                const ci = row[`${s.key}__ci`], v = row[s.key];
                return ci && v != null ? [v - ci[0], ci[1] - v] : [0, 0];
              }} width={4} stroke="rgba(230,236,246,0.55)" strokeWidth={1} />}
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Horizontal bars for a single series (counts or shares), with labels. */
export function HBars({ data, height, color = "#38d6f5", percent = false, caption }: {
  data: { label: string; value: number; color?: string }[]; height?: number; color?: string; percent?: boolean; caption?: ReactNode;
}) {
  const reduced = useApp((s) => s.motion) === "reduced";
  const h = height ?? Math.max(120, data.length * 30 + 30);
  return (
    <ChartFrame height={h} caption={caption}>
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 36, bottom: 4, left: 8 }}>
          <CartesianGrid horizontal={false} stroke="rgba(148,163,184,0.1)" />
          <XAxis type="number" {...axis} tickFormatter={(v) => (percent ? `${Math.round(v * 100)}%` : String(v))} />
          <YAxis type="category" dataKey="label" {...axis} width={190} />
          <Tooltip cursor={{ fill: "rgba(148,163,184,0.06)" }} content={<TooltipBox percent={percent} />} />
          <Bar dataKey="value" name="value" radius={[0, 4, 4, 0]} isAnimationActive={!reduced} label={{ position: "right", fill: "#c9d2e0", fontSize: 11, formatter: (v: any) => (percent ? `${(Number(v) * 100).toFixed(0)}%` : v) }}>
            {data.map((d, i) => <Cell key={i} fill={d.color ?? color} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}
