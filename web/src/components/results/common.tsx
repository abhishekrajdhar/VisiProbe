// Shared building blocks for the results and integrity pages. Every number they print is passed in from an API
// response; a missing value is printed as "n/a", never replaced by an estimate.
import { useId, useState, type KeyboardEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../../hooks/useApi";
import { useSelection } from "../../hooks/useSelection";
import { fixed, runLabel } from "../../lib/labels";
import { api, imageUrl, type LeaderboardRow, type Report, type ResultsSummary } from "../../services/api";
import { Badge, cx, Empty, Loading, Note, RunKind, Segmented, Unavailable } from "../ui";

// ------------------------------------------------------------------------------------------------ formatting
export const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

/** Percent of a 0-1 share. */
export const fpct = (v: unknown, d = 1) => (isNum(v) ? `${fixed(v * 100, d)}%` : "n/a");
/** A 0-1 difference as signed percentage points. */
export const fpts = (v: unknown, d = 1) => (isNum(v) ? `${v >= 0 ? "+" : ""}${fixed(v * 100, d)} pts` : "n/a");
/** A value already in points (e.g. excess_points). */
export const fptsRaw = (v: unknown, d = 1) => (isNum(v) ? `${v >= 0 ? "+" : ""}${fixed(v, d)}` : "n/a");
/** The API sends non-finite stored values (an unbounded interval end, for example) as "Infinity" / "-Infinity". */
const inf = (v: unknown) => (v === "Infinity" ? "∞" : v === "-Infinity" ? "−∞" : null);
export const fnum = (v: unknown, d = 2) => (isNum(v) ? fixed(v, d) : inf(v) ?? "n/a");
export const fsigned = (v: unknown, d = 2) => (isNum(v) ? `${v >= 0 ? "+" : ""}${fixed(v, d)}` : inf(v) ?? "n/a");
export const fint = (v: unknown) => (isNum(v) ? v.toLocaleString("en-US") : "n/a");
export const pval = (v: unknown) => (!isNum(v) ? "n/a" : v < 0.0001 ? "<0.0001" : v < 0.01 ? v.toFixed(4) : v.toFixed(3));

const asCi = (ci: unknown): [number, number] | null =>
  Array.isArray(ci) && ci.length >= 2 && isNum(ci[0]) && isNum(ci[1]) ? [ci[0], ci[1]] : null;

/** Interval of a 0-1 quantity, as percentages. */
export const fciPct = (ci: unknown, d = 0) => {
  const c = asCi(ci);
  return c ? `[${fixed(c[0] * 100, d)}, ${fixed(c[1] * 100, d)}]` : "n/a";
};
/** Interval of a 0-1 difference, as signed points. */
export const fciPts = (ci: unknown, d = 1) => {
  const c = asCi(ci);
  return c ? `[${fptsRaw(c[0] * 100, d)}, ${fptsRaw(c[1] * 100, d)}]` : "n/a";
};
/** Interval already in points. */
export const fciRawPts = (ci: unknown, d = 1) => {
  const c = asCi(ci);
  return c ? `[${fptsRaw(c[0], d)}, ${fptsRaw(c[1], d)}]` : "n/a";
};
export const fciNum = (ci: unknown, d = 2, signed = true) => {
  if (Array.isArray(ci) && ci.length >= 2 && (inf(ci[0]) || inf(ci[1])) && (isNum(ci[0]) || inf(ci[0])) && (isNum(ci[1]) || inf(ci[1])))
    return `[${signed ? fsigned(ci[0], d) : fnum(ci[0], d)}, ${signed ? fsigned(ci[1], d) : fnum(ci[1], d)}]`;
  const c = asCi(ci);
  return c ? `[${signed ? fsigned(c[0], d) : fnum(c[0], d)}, ${signed ? fsigned(c[1], d) : fnum(c[1], d)}]` : "n/a";
};
export const ciOf = (c: any): [number, number] | null => asCi(c?.ci95) ?? asCi(c?.wilson95) ?? null;
export const bytes = (b: unknown) => (!isNum(b) ? "n/a" : b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : b >= 1e3 ? `${(b / 1e3).toFixed(1)} kB` : `${b} B`);
export const human = (s: unknown) => String(s ?? "").replace(/_/g, " ");

/** A stored metric cell {value, n, k?, ci95?, low_n?} (or {accuracy, ...} in a few reports). */
export interface MetricCell { value?: number | null; accuracy?: number | null; n?: number; k?: number | null; ci95?: number[] | null; wilson95?: number[] | null; low_n?: boolean }
export const cellVal = (c: any): number | null => (c && isNum(c.value) ? c.value : c && isNum(c.accuracy) ? c.accuracy : isNum(c) ? c : null);
export const isLowN = (c: any) => !!c && (c.low_n === true || (c.low_n === undefined && isNum(c.n) && c.n < 30));

export function LowN({ n }: { n?: number }) {
  return <Badge tone="warn" title={`Fewer than 30 samples${isNum(n) ? ` (n=${n})` : ""}: do not interpret this cell`}>n&lt;30</Badge>;
}

/** Percent with its 95% interval, sample size and a small-sample flag. */
export function CellView({ c, digits = 1, showN = true, showK = false }: { c: any; digits?: number; showN?: boolean; showK?: boolean }) {
  const v = cellVal(c);
  if (v === null) return <span className="text-fg-dim">n/a</span>;
  const ci = ciOf(c);
  return (
    <span className="inline-flex flex-col items-end gap-0.5 whitespace-nowrap tabular">
      <span className="inline-flex items-center gap-1.5 font-medium text-fg">{isLowN(c) && <LowN n={c?.n} />}{fpct(v, digits)}</span>
      {(ci || isNum(c?.n)) && (
        <span className="text-[12px] text-fg-dim">
          {ci && fciPct(ci)}{ci && (showK || showN) && isNum(c?.n) ? " · " : ""}
          {showK && isNum(c?.k) && isNum(c?.n) ? `${c.k}/${c.n}` : showN && isNum(c?.n) ? `n=${c.n}` : ""}
        </span>
      )}
    </span>
  );
}

/** The same metric cell written inline, for use inside a sentence. */
export function CellInline({ c, digits = 1 }: { c: any; digits?: number }) {
  const v = cellVal(c);
  if (v === null) return <span className="text-fg-dim">n/a</span>;
  const ci = ciOf(c);
  return <span className="whitespace-nowrap tabular"><b className="font-medium text-fg">{fpct(v, digits)}</b>{ci && <span className="text-fg-dim"> {fciPct(ci)}</span>}{isNum(c?.n) && <span className="text-fg-dim"> n={c.n}</span>}</span>;
}

/** "k of n" with an optional percentage. */
export function KofN({ k, n, showPct = true }: { k: unknown; n: unknown; showPct?: boolean }) {
  if (!isNum(k) || !isNum(n)) return <span className="text-fg-dim">n/a</span>;
  return <span className="tabular">{k} of {n}{showPct && n > 0 && <span className="ml-1 text-[12px] text-fg-dim">({fpct(k / n, 0)})</span>}</span>;
}

export function YesNo({ v, good = true }: { v: unknown; good?: boolean }) {
  if (v === true) return <Badge tone={good ? "ok" : "warn"}>yes</Badge>;
  if (v === false) return <Badge tone={good ? "bad" : "muted"}>no</Badge>;
  return <span className="text-fg-dim">n/a</span>;
}

// ------------------------------------------------------------------------------------------------ table
export interface Col<T> {
  key: string; label: ReactNode; num?: boolean; title?: string; className?: string;
  render: (row: T, i: number) => ReactNode;
}

export function Table<T>({ cols, rows, caption, empty = "Nothing to show.", maxHeight, rowKey, onRowClick, selected, dense }: {
  cols: Col<T>[]; rows: T[]; caption?: ReactNode; empty?: ReactNode; maxHeight?: number; rowKey?: (r: T, i: number) => string;
  onRowClick?: (r: T, i: number) => void; selected?: string | null; dense?: boolean;
}) {
  if (!rows.length) return <Empty>{empty}</Empty>;
  return (
    <div>
      <div className="vp-scroll" style={maxHeight ? { maxHeight } : undefined}>
        <table className={cx("vp-table", dense && "[&_td]:py-1.5 [&_th]:py-2")}>
          <thead>
            <tr>{cols.map((c) => <th key={c.key} title={c.title} className={cx(c.num && "num", c.className)}>{c.label}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((r, i) => {
              const k = rowKey ? rowKey(r, i) : String(i);
              const isSel = selected != null && k === selected;
              return (
                <tr key={k} onClick={onRowClick ? () => onRowClick(r, i) : undefined}
                  onKeyDown={onRowClick ? (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onRowClick(r, i); } } : undefined}
                  tabIndex={onRowClick ? 0 : undefined} aria-selected={onRowClick ? isSel : undefined}
                  className={cx(onRowClick && "cursor-pointer", isSel && "[&>td]:bg-blue/10")}>
                  {cols.map((c) => <td key={c.key} className={cx(c.num && "num", c.className)}>{c.render(r, i)}</td>)}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {caption && <p className="mt-2.5 max-w-[110ch] text-[13px] leading-relaxed text-fg-dim">{caption}</p>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ tabs, toggles
export function Tabs<T extends string>({ tabs, value, onChange, label }: {
  tabs: { id: T; label: ReactNode; badge?: ReactNode }[]; value: T; onChange: (v: T) => void; label: string;
}) {
  const base = useId();
  const onKey = (e: KeyboardEvent<HTMLButtonElement>, i: number) => {
    const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const next = tabs[(i + d + tabs.length) % tabs.length];
    onChange(next.id);
    document.getElementById(`${base}-${next.id}`)?.focus();
  };
  return (
    <div role="tablist" aria-label={label} className="sticky top-0 z-20 -mx-1 mb-5 flex flex-wrap gap-1.5 rounded-xl border border-line bg-ink-900/90 p-1.5 backdrop-blur">
      {tabs.map((t, i) => (
        <button key={t.id} id={`${base}-${t.id}`} role="tab" aria-selected={value === t.id} tabIndex={value === t.id ? 0 : -1}
          onClick={() => onChange(t.id)} onKeyDown={(e) => onKey(e, i)}
          className={cx("flex items-center gap-2 rounded-lg px-3.5 py-2 text-[13.5px] font-medium transition-colors",
            value === t.id ? "bg-blue/20 text-fg ring-1 ring-inset ring-blue/40" : "text-fg-muted hover:bg-white/[0.05] hover:text-fg")}>
          {t.label}{t.badge}
        </button>
      ))}
    </div>
  );
}

/** A chart with a table of the same numbers one click away (keyboard reachable; no hover needed). */
export function ChartTable({ chart, table, label, initial = "chart" }: { chart: ReactNode; table: ReactNode; label: string; initial?: "chart" | "table" }) {
  const [view, setView] = useState<"chart" | "table">(initial);
  return (
    <div>
      <div className="mb-2 flex justify-end">
        <Segmented label={`${label}: view`} value={view} onChange={setView} options={[{ value: "chart", label: "Chart" }, { value: "table", label: "Table" }]} />
      </div>
      <div role="region" aria-label={`${label} (${view})`}>{view === "chart" ? chart : table}</div>
    </div>
  );
}

export function Details({ summary, children, open }: { summary: ReactNode; children: ReactNode; open?: boolean }) {
  return (
    <details open={open} className="group rounded-lg border border-line bg-white/[0.02]">
      <summary className="cursor-pointer select-none px-3 py-2 text-[13.5px] font-medium text-fg-muted hover:text-fg">{summary}</summary>
      <div className="border-t border-line p-3">{children}</div>
    </details>
  );
}

export function Json({ value, maxHeight = 320 }: { value: unknown; maxHeight?: number }) {
  return (
    <pre className="overflow-auto rounded-lg bg-black/30 p-3 font-mono text-[12.5px] leading-relaxed text-fg-muted" style={{ maxHeight }}>
      {JSON.stringify(value, null, 2)}
    </pre>
  );
}

export const Mono = ({ children, className }: { children: ReactNode; className?: string }) => (
  <code className={cx("font-mono text-[12.5px] text-fg-muted", className)}>{children}</code>
);

/** A long hash shown by its first characters on one line; the full value is in the tooltip and is what gets copied. */
export function Hash({ value, keep = 16 }: { value: unknown; keep?: number }) {
  if (value == null || value === "") return <span className="text-fg-dim">n/a</span>;
  const v = String(value);
  return (
    <span title={v} className="inline-flex items-baseline whitespace-nowrap font-mono text-[12.5px] text-fg-muted">
      <span aria-hidden>{v.length > keep ? `${v.slice(0, keep)}…` : v}</span>
      <span className="sr-only">{v}</span>
    </span>
  );
}

/** A stored record shown as labelled facts instead of a raw JSON string (nested one level; long values shortened, full text on hover). */
export function Facts({ value }: { value: unknown }) {
  if (value == null || value === "") return null;
  if (typeof value !== "object") return <span className="text-[13.5px] text-fg-muted">{String(value)}</span>;
  const flat: [string, string][] = [];
  const walk = (v: unknown, prefix: string, depth: number) => {
    if (v !== null && typeof v === "object" && !Array.isArray(v) && depth < 2) {
      for (const [k, x] of Object.entries(v as Record<string, unknown>)) walk(x, prefix ? `${prefix} · ${human(k)}` : human(k), depth + 1);
    } else if (v !== undefined) {
      flat.push([prefix, v === null ? "none" : typeof v === "object" ? JSON.stringify(v) : String(v)]);
    }
  };
  walk(value, "", 0);
  if (!flat.length) return null;
  return (
    <dl className="flex flex-wrap gap-x-5 gap-y-1.5">
      {flat.map(([k, v]) => (
        <div key={k} className="flex min-w-0 items-baseline gap-1.5 text-[13px]">
          {k && <dt className="shrink-0 text-fg-dim">{k}</dt>}
          <dd className="min-w-0 font-mono text-[12.5px] text-fg-muted" title={v.length > 120 ? v : undefined}>{v.length > 120 ? `${v.slice(0, 117)}…` : v}</dd>
        </div>
      ))}
    </dl>
  );
}

/** A model or run shown by its readable name; the stored id stays available as a tooltip. */
export function ModelName({ id }: { id: unknown }) {
  const raw = String(id ?? "");
  const name = runLabel(raw);
  return <span title={name === raw ? undefined : `id: ${raw}`} className="font-medium text-fg">{name}</span>;
}
export const mn = (id: unknown) => runLabel(String(id ?? ""));

export function H({ children, sub }: { children: ReactNode; sub?: ReactNode }) {
  return (
    <div className="mb-3 mt-7 first:mt-0">
      <h4 className="display text-[15.5px] font-semibold text-fg">{children}</h4>
      {sub && <p className="mt-1 max-w-[100ch] text-[13.5px] leading-relaxed text-fg-muted">{sub}</p>}
    </div>
  );
}

/** Banner for a stored experiment that has not been run: never shown as a zero. */
export function NotRun({ title = "Not run", label = "not run", children }: { title?: string; label?: string; children: ReactNode }) {
  return (
    <div role="status" className="rounded-xl border border-bad/30 bg-bad/5 p-4 text-[13.5px] leading-relaxed">
      <div className="mb-1 flex items-center gap-2"><Badge tone="bad">{label}</Badge><span className="font-medium text-fg">{title}</span></div>
      <div className="text-fg-muted">{children}</div>
    </div>
  );
}

export function StatusPill({ status }: { status: string }) {
  const tone = status === "pass" ? "ok" : status === "finding" ? "warn" : status === "fail" ? "bad" : "info";
  return <Badge tone={tone}>{status}</Badge>;
}

// ------------------------------------------------------------------------------------------------ images
export function PanelImage({ path, alt, className }: { path: string | null | undefined; alt: string; className?: string }) {
  const [failed, setFailed] = useState(false);
  if (!path) return <Empty>No image stored for this item.</Empty>;
  if (failed) return <Empty>The image <Mono>{path}</Mono> could not be loaded.</Empty>;
  return (
    <img src={imageUrl(path)} alt={alt} loading="lazy" onError={() => setFailed(true)}
      className={cx("w-full rounded-lg border border-line bg-black/30 object-contain", className)} />
  );
}

// ------------------------------------------------------------------------------------------------ runs
/** Language-prior control: the same model asked the same questions without the image. */
export const isBlindRun = (run: string, blind?: boolean) => !!blind || run.endsWith("__blind");

export function RunTag({ run, simulated, blind, split, compact }: { run: string; simulated: boolean; blind?: boolean; split?: string | null; compact?: boolean }) {
  const b = isBlindRun(run, blind);
  return (
    <span className="inline-flex flex-col gap-1">
      <span className="font-medium text-fg">{runLabel(run)}</span>
      <span className="flex flex-wrap items-center gap-1">
        <RunKind simulated={simulated} />
        {b && <Badge tone="muted" title="The image was withheld: this run measures what the model answers from the question text alone">image withheld · language-prior control</Badge>}
        {split && split !== "test" && <Badge tone="amber" title="Development split: debugging, not a held-out benchmark result">{split} split · not held-out</Badge>}
        {!compact && <Mono className="text-[11.5px] text-fg-dim">{run}</Mono>}
      </span>
    </span>
  );
}

/** States plainly what kind of results are on screen: simulated, mixed, development split, incomplete, not run. */
export function ResultsBanner({ data }: { data: ResultsSummary }) {
  const board: LeaderboardRow[] = data.summary?.leaderboard ?? [];
  const real = board.filter((r) => !r.simulated);
  const sim = board.filter((r) => r.simulated);
  const notRun = (data.summary?.not_run as any[] | undefined) ?? [];
  const devOnly = real.filter((r) => r.held_out === false || (r.task_split != null && r.task_split !== "test"));
  const broken = real.filter((r) => (r.status && r.status !== "completed") || ((r.n_no_response as number) ?? 0) > 0);
  const checks = (data.provider_checks as any)?.checks ?? {};
  const failedChecks = Object.entries(checks).filter(([, v]: [string, any]) => v && v.passed === false);
  const out: ReactNode[] = [];
  if (board.length && !real.length)
    out.push(<Note key="sim" tone="warn"><b className="text-fg">Simulated outputs only.</b> {String(data.summary?.warning ?? "")} The runs below come from the built-in mock provider, which reads the answer key: they show that the evaluation software works and are not model results.</Note>);
  else if (sim.length)
    out.push(<Note key="mixed">Runs labelled <b>Simulated</b> come from the mock provider (a pipeline check that reads the answer key) and are shown for reference only. They are not model results.</Note>);
  if (devOnly.length)
    out.push(<Note key="dev" tone="warn"><b className="text-fg">Development-split results, not held-out:</b> {devOnly.map((r) => `${r.run_id} (${r.n_tasks ?? "?"} tasks${r.subset ? `, subset ${r.subset}` : ""})`).join(", ")}. These runs debug requests, parsing and settings before a protocol is frozen; they are not benchmark findings.</Note>);
  if (broken.length)
    out.push(<Note key="broken" tone="warn"><b className="text-fg">Incomplete real runs:</b> {broken.map((r) => `${r.run_id}: status ${r.status ?? "unknown"}, ${r.n_no_response ?? 0} of ${r.n_tasks ?? "?"} tasks without a scored reply`).join("; ")}. Failed calls are excluded from accuracy and never counted as wrong answers; the strict score counts them as wrong.</Note>);
  if (notRun.length)
    out.push(<Note key="notrun"><b className="text-fg">Configured but not run:</b> {notRun.map((r) => `${r.run_id} (${r.reason})`).join("; ")}. Nothing was substituted for them.</Note>);
  if (failedChecks.length && !board.length)
    out.push(<Note key="checks">Provider smoke checks not passed: {failedChecks.map(([k]) => k).join(", ")}.</Note>);
  return out.length ? <div className="mb-5 flex flex-col gap-2">{out}</div> : null;
}

// ------------------------------------------------------------------------------------------------ data gates
export function useResults() {
  const sel = useSelection();
  const res = useApi<ResultsSummary>(sel.resultsId ? () => api.resultsOne(sel.resultsId!) : null, [sel.resultsId]);
  return { sel, res };
}

type Sel = ReturnType<typeof useSelection>;

/** Shown until a dataset and results made on it are selected. */
export function SelectionGate({ sel, children }: { sel: Sel; children: ReactNode }) {
  if (sel.error) return <Unavailable error={sel.error} what="The list of datasets and results" />;
  if (sel.loading && !sel.datasets.length) return <Loading label="Loading datasets and results" />;
  if (!sel.datasetId) return <Empty>Choose a dataset in the top bar.</Empty>;
  if (!sel.resultsId)
    return (
      <Empty>
        No evaluation has been made on <b className="text-fg">{sel.dataset?.label ?? sel.datasetId}</b> yet. Results are shown only for the dataset they
        were made on, because task ids repeat across datasets. Run one on the <Link className="text-cyan hover:underline" to="/evaluation">Evaluation</Link> page,
        or choose another dataset in the top bar.
      </Empty>
    );
  return <>{children}</>;
}

export function LoadGate<T>({ l, what, children }: { l: { data: T | null; error: string | null; loading: boolean }; what: string; children: (d: T) => ReactNode }) {
  if (l.error) return <Unavailable error={l.error} what={what} />;
  if (!l.data) return <Loading label={`Loading ${what.toLowerCase()}`} />;
  return <>{children(l.data)}</>;
}

/** A stored report: loading, error, absent (with its path) or present. */
export function ReportGate<T = any>({ r, what, absent, children }: {
  r: { data: Report<T> | null; error: string | null; loading: boolean }; what: string; absent?: ReactNode; children: (d: T, rep: Report<T>) => ReactNode;
}) {
  if (r.error) return <Unavailable error={r.error} what={what} />;
  if (!r.data) return <Loading label={`Loading ${what.toLowerCase()}`} />;
  if (!r.data.present || r.data.data == null)
    return <>{absent ?? <Empty>{what} is not in this checkout: <Mono>{r.data.path}</Mono> does not exist.</Empty>}</>;
  return <>{children(r.data.data, r.data)}</>;
}

export const useReport = <T = any,>(name: string) => useApi<Report<T>>(() => api.report<T>(name), [name]);

export const dirOf = (p: string) => p.slice(0, Math.max(0, p.lastIndexOf("/")));

export function SourceLine({ paths }: { paths: (string | null | undefined)[] }) {
  const ps = paths.filter(Boolean) as string[];
  if (!ps.length) return null;
  return <p className="mt-3 text-[12px] leading-relaxed text-fg-dim">Source: {ps.map((p, i) => <span key={p}>{i > 0 && ", "}<Mono className="text-[12px] text-fg-dim">{p}</Mono></span>)}</p>;
}

/** Key-value row that wraps long hashes and paths instead of widening the page. */
export function KVRow({ k, v }: { k: ReactNode; v: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-white/[0.05] py-1.5 text-[13.5px]">
      <span className="min-w-0 text-fg-muted">{k}</span>
      <span className="min-w-0 text-right font-medium text-fg tabular [overflow-wrap:anywhere]">{v}</span>
    </div>
  );
}

export const KVGrid = ({ children }: { children: ReactNode }) => <div className="mb-4 grid grid-cols-1 gap-x-8 gap-y-0 md:grid-cols-2">{children}</div>;
