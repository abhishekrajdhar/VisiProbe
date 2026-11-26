import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Icon } from "../components/layout/icons";
import { Badge, Bar, Button, cx, Empty, Loading, Note, PageHeader, Panel, RunKind, Select, Stat, StatusBadge, Unavailable } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useSelection } from "../hooks/useSelection";
import { CATEGORY_LABELS, num, OUTCOME_LABELS, pct, runLabel } from "../lib/labels";
import { api, ApiError, type JobBrief, type ModelInfo } from "../services/api";
import { useApp } from "../store/app";

const STAGES = ["sample", "protocol", "evaluate", "metrics"];

export default function Evaluation() {
  const jobs = useApi(() => api.jobs("evaluation"), [], 3000);
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => { if (!open && jobs.data?.length) setOpen((jobs.data.find((j) => ["running", "queued"].includes(j.status)) ?? jobs.data[0]).id); }, [jobs.data, open]);
  return (
    <div>
      <PageHeader eyebrow="03 · Evaluate · model testing control room" title="Test multimodal models on a frozen sample">
        Choose a dataset, a sample and models. The sample and a protocol (dataset hash, prompt, model settings) are frozen before the
        first request, so every model in a job answers the same tasks the same way. Real requests need your confirmation and show a cost
        estimate first; simulated models are pipeline checks and are always labelled.
      </PageHeader>
      <div className="grid gap-4 xl:grid-cols-[400px_minmax(0,1fr)]">
        <NewEvaluation onCreated={(id) => { setOpen(id); jobs.reload(); }} />
        <div className="flex min-w-0 flex-col gap-4">
          <JobList jobs={jobs.data} error={jobs.error} open={open} setOpen={setOpen} />
          {open && <JobDetail id={open} />}
        </div>
      </div>
      <History />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ new evaluation
function NewEvaluation({ onCreated }: { onCreated: (id: string) => void }) {
  const sel = useSelection();
  const sets = useApi(api.evalDatasets, []);
  const [ds, setDs] = useState("");
  const [split, setSplit] = useState("");
  const [size, setSize] = useState(4);
  const [seed, setSeed] = useState(7);
  const [models, setModels] = useState<string[]>(["SIMULATED-oracle"]);
  const [withheld, setWithheld] = useState(true);
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const reg = useApi(() => api.models(size, withheld), [size, withheld]);

  useEffect(() => {
    if (ds || !sets.data?.length) return;
    const pref = sets.data.find((d) => d.key === sel.datasetId) ?? sets.data.find((d) => !d.frozen && !d.precomputed) ?? sets.data[0];
    setDs(pref.key);
  }, [sets.data, ds, sel.datasetId]);
  const chosen = sets.data?.find((d) => d.key === ds);
  useEffect(() => { if (chosen && !chosen.splits.includes(split)) setSplit(chosen.splits[0]); }, [chosen, split]);
  const real = (reg.data ?? []).filter((m) => models.includes(m.name) && !m.simulated);
  const cost = real.reduce((a, m) => a + (m.estimated_cost_usd ?? 0), 0);
  useEffect(() => setConfirm(false), [models.join(), size, withheld]);

  const create = async () => {
    setBusy(true); setMsg(null);
    try {
      const j = await api.createEvaluation({ dataset: ds, split, size, seed, models, image_withheld: withheld, confirm_requests: confirm });
      setMsg({ ok: true, text: `Job ${j.id} started.` });
      onCreated(j.id);
    } catch (e) { setMsg({ ok: false, text: e instanceof ApiError ? e.message : String(e) }); } finally { setBusy(false); }
  };

  return (
    <Panel glass eyebrow="Configure" title="New evaluation" className="h-fit">
      {sets.error && <Unavailable error={sets.error} what="Datasets" />}
      <div className="grid grid-cols-2 gap-3">
        <Select label="Dataset" value={ds} onChange={(e) => setDs(e.target.value)} className="col-span-2">
          {sets.data?.map((d) => <option key={d.key} value={d.key}>{d.label}</option>)}
        </Select>
        {chosen?.note && <div className="col-span-2"><Note>{chosen.note}</Note></div>}
        <Select label="Split" value={split} onChange={(e) => setSplit(e.target.value)}>
          {chosen?.splits.map((s) => <option key={s} value={s}>{s === "test" ? "test (held out)" : "development"}</option>)}
        </Select>
        <label className="flex flex-col gap-1"><span className="eyebrow">Sample size</span>
          <input type="number" min={1} max={2000} value={size} onChange={(e) => setSize(Number(e.target.value))} className="rounded-lg border border-line-strong bg-ink-800 px-2.5 py-2 text-[13.5px] tabular" />
        </label>
        <label className="flex flex-col gap-1"><span className="eyebrow">Sample seed</span>
          <input type="number" value={seed} onChange={(e) => setSeed(Number(e.target.value))} className="rounded-lg border border-line-strong bg-ink-800 px-2.5 py-2 text-[13.5px] tabular" />
        </label>
        <label className="flex items-center gap-2 self-end pb-2 text-[13.5px] text-fg-muted"><input type="checkbox" className="accent-cyan" checked={withheld} onChange={(e) => setWithheld(e.target.checked)} />Also ask with the image withheld</label>
      </div>
      <div className="mt-4 eyebrow mb-2">Models</div>
      {reg.error && <Unavailable error={reg.error} what="The model registry" />}
      <ul className="flex flex-col gap-1.5">
        {reg.data?.map((m: ModelInfo) => {
          const on = models.includes(m.name);
          return (
            <li key={m.name}>
              <label className={cx("flex cursor-pointer items-start gap-2.5 rounded-lg p-2.5 ring-1 ring-inset", !m.available ? "cursor-not-allowed opacity-60 ring-line" : on ? "bg-blue/10 ring-blue/35" : "ring-line hover:bg-white/[0.03]")}>
                <input type="checkbox" disabled={!m.available} checked={on} className="mt-0.5 accent-cyan"
                  onChange={() => setModels(on ? models.filter((x) => x !== m.name) : [...models, m.name])} />
                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-center gap-2"><span className="text-[13.5px] text-fg">{m.label}</span><RunKind simulated={m.simulated} /></span>
                  <span className="mt-0.5 block text-[12.5px] text-fg-dim">
                    {!m.available ? `Not available here: ${m.why_not}` : m.simulated ? "Reads the answer key: tests the pipeline, not a model." : `${m.provider} · ${m.note ?? ""}`}
                  </span>
                </span>
                {m.available && !m.simulated && m.estimated_cost_usd != null && <span className="font-mono text-[12.5px] text-amber">~${m.estimated_cost_usd.toFixed(2)}</span>}
              </label>
            </li>
          );
        })}
      </ul>
      {real.length > 0 && (
        <label className="mt-3 flex items-start gap-2 rounded-lg border border-amber/30 bg-amber/[0.06] p-3 text-[13.5px]">
          <input type="checkbox" className="mt-0.5 accent-amber" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
          <span className="text-[#ffe0b0]">Real requests will be sent to {real.map((m) => m.label).join(", ")}: about <b>${cost.toFixed(2)}</b> estimated
            (from token counts measured in the held-out run; an estimate), plus one check request per model. I confirm.</span>
        </label>
      )}
      <Button className="mt-4 w-full" disabled={busy || !ds || !models.length} onClick={create}>{busy ? "Starting…" : <><Icon.play /> Create job and start</>}</Button>
      {msg && <div className={cx("mt-2 text-[13.5px]", msg.ok ? "text-ok" : "text-bad")}>{msg.text}</div>}
    </Panel>
  );
}

// ------------------------------------------------------------------------------------------------ jobs
function JobList({ jobs, error, open, setOpen }: { jobs: JobBrief[] | null; error: string | null; open: string | null; setOpen: (id: string) => void }) {
  if (error) return <Unavailable error={error} what="Evaluation jobs" />;
  if (!jobs) return <Panel><Loading /></Panel>;
  if (!jobs.length) return <Panel><Empty>No evaluation job yet.</Empty></Panel>;
  return (
    <Panel eyebrow="Jobs" title="Evaluation jobs">
      <div className="flex gap-2 overflow-x-auto pb-1">
        {jobs.map((j) => (
          <button key={j.id} onClick={() => setOpen(j.id)} aria-pressed={open === j.id}
            className={cx("min-w-[240px] max-w-[300px] shrink-0 rounded-lg p-2.5 text-left ring-1 ring-inset", open === j.id ? "bg-blue/12 ring-blue/40" : "ring-line hover:bg-white/[0.03]")}>
            <div className="flex items-center justify-between gap-2"><StatusBadge status={j.status} />{j.precomputed ? <Badge tone="amber">precomputed</Badge> : <Badge tone="ok">your job</Badge>}</div>
            <div className="mt-1.5 line-clamp-2 text-[13.5px] text-fg">{j.title}</div>
            <div className="mt-1 font-mono text-[11.5px] text-fg-dim">{j.id}</div>
          </button>
        ))}
      </div>
    </Panel>
  );
}

function JobDetail({ id }: { id: string }) {
  const [poll, setPoll] = useState(true);
  const job = useApi(() => api.job(id), [id], poll ? 2000 : undefined);
  const j = job.data;
  useEffect(() => { if (j) setPoll(["running", "queued", "cancelling", "created"].includes(j.status)); }, [j?.status]);
  const nav = useNavigate();
  const { setDataset, setResults } = useApp();
  if (job.error && !j) return <Unavailable error={job.error} what="This job" />;
  if (!j) return <Panel><Loading /></Panel>;
  const r = j.result as Record<string, any> | null;
  const cfg = (j.config ?? {}) as Record<string, any>;
  const running = ["running", "queued", "cancelling"].includes(j.status);
  const stageIdx = STAGES.indexOf(j.progress?.stage ?? "");
  const act = async (fn: () => Promise<unknown>) => { try { await fn(); } catch (e) { alert(e instanceof ApiError ? e.message : String(e)); } setPoll(true); job.reload(); };
  return (
    <Panel glass eyebrow={j.precomputed ? "Precomputed demonstration · read-only" : "Live evaluation job"} title={j.title}
      actions={<div className="flex gap-2"><StatusBadge status={j.status} /></div>}>
      <div className="flex flex-col gap-5">
        <div>
          <div className="flex items-center gap-1.5">
            {STAGES.map((s, i) => {
              const done = j.status === "completed" || stageIdx > i, cur = stageIdx === i && running;
              return <div key={s} className="flex flex-1 flex-col gap-1"><div className={cx("h-1.5 rounded-full", done ? "bg-ok" : cur ? "animate-pulse bg-cyan" : "bg-white/[0.08]")} /><span className={cx("font-mono text-[11.5px]", done ? "text-ok" : cur ? "text-cyan" : "text-fg-dim")}>{s}</span></div>;
            })}
          </div>
          {running && j.progress?.total ? <div className="mt-3"><Bar value={j.progress.done} max={j.progress.total} /><div className="mt-1 text-[13px] text-fg-muted tabular">{j.progress.done} of {j.progress.total} requests answered or recorded as failed</div></div> : null}
          {j.error && <div className="mt-3"><Unavailable error={j.error} what="The evaluation" /></div>}
          <div className="mt-4 grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-1.5 text-[13.5px] md:grid-cols-[auto_minmax(0,1fr)_auto_minmax(0,1fr)]">
            <div className="text-fg-dim">Dataset</div><div className="truncate text-fg">{String(cfg.dataset_label ?? cfg.dataset ?? "")}</div>
            <div className="text-fg-dim">Split · sample</div><div className="text-fg">{String(cfg.split)} · {r?.sample ? `${r.sample.size} tasks (requested ${r.sample.requested})` : `${cfg.size} requested`}</div>
            <div className="text-fg-dim">Image withheld control</div><div className="text-fg">{cfg.image_withheld ? "yes" : "no"}</div>
            {r?.sample && <><div className="text-fg-dim">Sample ids sha256</div><div className="truncate font-mono text-[12px] text-fg-muted">{String(r.sample.task_ids_sha256).slice(0, 20)}…</div></>}
            {r?.protocol_sha256 && <><div className="text-fg-dim">Frozen protocol</div><div className="truncate font-mono text-[12px] text-fg-muted">{String(r.protocol_sha256).slice(0, 20)}…</div></>}
          </div>
        </div>
        <div>
          {r?.runs ? (
            <div className="vp-scroll"><table className="vp-table">
              <thead><tr><th>Run</th><th>Kind</th><th className="num">Sent</th><th className="num">Failed</th><th className="num">Overall</th></tr></thead>
              <tbody>
                {Object.entries(r.runs as Record<string, any>).map(([run, v]) => {
                  const lb = (r.leaderboard as any[] | undefined)?.find((x) => x.run_id === run);
                  return (
                    <tr key={run}>
                      <td className="text-fg">{runLabel(run)}</td><td><RunKind simulated={!!v.simulated} /></td>
                      <td className="num">{v.counts?.called ?? "n/a"}{v.counts?.cached ? ` +${v.counts.cached} cached` : ""}</td>
                      <td className={cx("num", v.counts?.errors ? "text-bad" : "")}>{v.counts?.errors ?? 0}</td>
                      <td className="num">{lb ? pct(lb.overall, 0) : "n/a"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table></div>
          ) : <Empty>{running ? "Results appear when the requests are done." : "No results recorded."}</Empty>}
          {r?.problems?.length > 0 && <div className="mt-2"><Note tone="warn">{(r!.problems as string[]).join("; ")}</Note></div>}
          {r?.all_simulated && <div className="mt-2"><Note tone="warn">Every run in this job is SIMULATED (mock provider). These numbers test the pipeline; they are not model results.</Note></div>}
        </div>
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        {running && !j.precomputed && <Button variant="danger" onClick={() => act(() => api.cancelJob(j.id))}><Icon.stop /> Stop</Button>}
        {!running && !j.precomputed && ["cancelled", "interrupted", "failed", "partial"].includes(j.status) && <Button variant="ghost" onClick={() => act(() => api.resumeJob(j.id))}><Icon.play /> Resume</Button>}
        {r?.runs && cfg.dataset && (
          <>
            <Button variant="ghost" onClick={() => { setDataset(String(cfg.dataset)); setTimeout(() => setResults(j.id), 0); nav("/leaderboard"); }}><Icon.trophy /> Open in Leaderboard</Button>
            <Button variant="ghost" onClick={() => { setDataset(String(cfg.dataset)); setTimeout(() => setResults(j.id), 0); nav("/explorer"); }}><Icon.explore /> Inspect replies per task</Button>
          </>
        )}
      </div>
      {r?.runs && <ResponseViewer resultsId={j.id} runs={Object.keys(r.runs)} />}
      {j.log && <details className="mt-4"><summary className="cursor-pointer text-[13px] text-fg-dim hover:text-fg">Log</summary><pre className="mt-2 max-h-64 overflow-auto rounded-lg bg-black/40 p-3 font-mono text-[12px] text-fg-muted">{j.log}</pre></details>}
    </Panel>
  );
}

/** Every request of a run: parsed answer, expected answer, correctness, error. */
function ResponseViewer({ resultsId, runs }: { resultsId: string; runs: string[] }) {
  const [run, setRun] = useState(runs.find((r) => !r.startsWith("SIMULATED")) ?? runs[0]);
  const [only, setOnly] = useState<"" | "false">("");
  const preds = useApi(() => api.predictions(resultsId, run, { correct: only, limit: 200 }), [resultsId, run, only]);
  return (
    <div className="mt-5">
      <div className="mb-2 flex flex-wrap items-end gap-3">
        <div className="eyebrow">Response viewer</div>
        <Select value={run} onChange={(e) => setRun(e.target.value)} aria-label="Run">{runs.map((r) => <option key={r} value={r}>{runLabel(r)}</option>)}</Select>
        <Select value={only} onChange={(e) => setOnly(e.target.value as "" | "false")} aria-label="Filter"><option value="">All replies</option><option value="false">Incorrect only</option></Select>
        {preds.data && <span className="text-[13px] text-fg-dim">{num(preds.data.total)} replies</span>}
      </div>
      {preds.error && <Unavailable error={preds.error} what="Predictions" />}
      <div className="vp-scroll max-h-[380px]">
        <table className="vp-table">
          <thead><tr><th>Task</th><th>Capability</th><th>Parsed answer</th><th>Expected</th><th>Result</th><th className="num">Conf.</th></tr></thead>
          <tbody>
            {preds.data?.items.map((p) => (
              <tr key={p.task_id}>
                <td className="whitespace-nowrap font-mono text-[12.5px]">{p.task_id}</td>
                <td className="text-fg-muted">{CATEGORY_LABELS[p.category] ?? p.category}</td>
                <td className="text-fg">{p.abstain ? <span className="text-[#a99dff]">abstained</span> : String(p.answer ?? "none")}{p.error && <span className="block text-[12px] text-bad">{String(p.error).slice(0, 80)}</span>}</td>
                <td className="text-fg-muted">{p.expected_behavior === "abstain" ? "abstain" : String(p.reference_answer)}</td>
                <td><Badge tone={p.correct ? "ok" : "bad"}>{p.correct ? "correct" : OUTCOME_LABELS[p.outcome] ?? "incorrect"}</Badge></td>
                <td className="num">{p.confidence != null ? Number(p.confidence).toFixed(2) : "n/a"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ historical
function History() {
  const all = useApi(api.results, []);
  const stored = useMemo(() => (all.data ?? []).filter((r) => r.source === "stored"), [all.data]);
  const nav = useNavigate();
  const { setDataset, setResults } = useApp();
  return (
    <section className="mt-6">
      <div className="eyebrow mb-2">Historical evaluations · stored results (not re-run here)</div>
      {all.error && <Unavailable error={all.error} what="Stored results" />}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {stored.map((r) => (
          <Panel key={r.id}>
            <div className="flex flex-wrap items-center gap-1.5">{r.has_real && <RunKind simulated={false} />}{r.has_simulated && <RunKind simulated />}</div>
            <div className="mt-2 text-[13.5px] font-medium text-fg">{r.label}</div>
            <div className="mt-1 font-mono text-[12px] text-fg-dim">{r.path} · made on {r.dataset_id ?? "a dataset not in this checkout"}</div>
            <HistoryStats id={r.id} />
            {r.dataset_id && <Button variant="subtle" className="mt-2 -ml-2" onClick={() => { setDataset(r.dataset_id!); setTimeout(() => setResults(r.id), 0); nav("/leaderboard"); }}>Open in Leaderboard <Icon.chevron width={14} height={14} /></Button>}
          </Panel>
        ))}
      </div>
    </section>
  );
}

function HistoryStats({ id }: { id: string }) {
  const s = useApi(() => api.resultsOne(id), [id]);
  if (!s.data) return s.error ? <div className="mt-2 text-[13px] text-bad">{s.error}</div> : null;
  const rows = s.data.summary.leaderboard.filter((r) => !r.blind);
  return (
    <div className="mt-3 grid grid-cols-2 gap-3">
      <Stat value={String(rows.length)} label="runs (image shown)" />
      <Stat value={rows[0]?.n_scored != null ? num(rows[0].n_scored) : "n/a"} label="tasks per run" tone="violet" />
    </div>
  );
}
