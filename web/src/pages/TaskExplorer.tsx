import { useEffect, useState } from "react";
import { ImageInspector } from "../components/inspection/ImageInspector";
import { SceneViewer } from "../components/inspection/SceneViewer";
import { Badge, Button, cx, Empty, Loading, Note, PageHeader, Panel, RunKind, Segmented, Select, Unavailable } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useSelection } from "../hooks/useSelection";
import { CATEGORY_LABELS, DIFFICULTY_ORDER, EVIDENCE_LABELS, humanize, num, OUTCOME_LABELS, runLabel } from "../lib/labels";
import { api, type Task } from "../services/api";

export default function TaskExplorer() {
  const sel = useSelection();
  const ds = sel.datasetId;
  const [f, setF] = useState({ category: "", difficulty: "", evidence_condition: "", split: "", q: "" });
  const [offset, setOffset] = useState(0);
  const [taskId, setTaskId] = useState<string | null>(null);
  useEffect(() => { setOffset(0); setTaskId(null); }, [ds, f.category, f.difficulty, f.evidence_condition, f.split, f.q]);
  const list = useApi(ds ? () => api.tasks(ds, { ...f, offset, limit: 30 }) : null, [ds, f.category, f.difficulty, f.evidence_condition, f.split, f.q, offset]);
  useEffect(() => { if (!taskId && list.data?.items[0]) setTaskId(list.data.items[0].task_id); }, [list.data, taskId]);

  return (
    <div>
      <PageHeader eyebrow="Results · task explorer" title="Any task, with every model's reply">
        Filter the selected dataset, open a task to see exactly what a model was shown, the reference behind a reveal, the evidence, and
        the replies stored in the selected results.
      </PageHeader>
      <Panel className="mb-4">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
          <Select label="Capability" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>
            <option value="">All</option>{Object.entries(CATEGORY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
          <Select label="Difficulty" value={f.difficulty} onChange={(e) => setF({ ...f, difficulty: e.target.value })}>
            <option value="">All</option>{DIFFICULTY_ORDER.map((d) => <option key={d} value={d}>{d}</option>)}
          </Select>
          <Select label="Evidence" value={f.evidence_condition} onChange={(e) => setF({ ...f, evidence_condition: e.target.value })}>
            <option value="">All</option>{Object.entries(EVIDENCE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
          <Select label="Split" value={f.split} onChange={(e) => setF({ ...f, split: e.target.value })}>
            <option value="">All</option><option value="dev">Development</option><option value="test">Test (held out)</option>
          </Select>
          <label className="col-span-2 flex flex-col gap-1">
            <span className="eyebrow">Search question or id</span>
            <input value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} placeholder="e.g. robot, gap, task_00003"
              className="rounded-lg border border-line-strong bg-ink-800 px-2.5 py-2 text-[13.5px] text-fg outline-none focus:border-cyan/60" />
          </label>
        </div>
      </Panel>
      {!ds && <Loading />}
      {list.error && <Unavailable error={list.error} what="The task list" />}
      <div className="grid gap-4 xl:grid-cols-[320px_minmax(0,1fr)]">
        <Panel className="flex max-h-[880px] flex-col">
          <div className="eyebrow mb-2">{list.data ? `${num(list.data.total)} matching tasks` : "Tasks"}</div>
          <ul className="min-h-0 flex-1 overflow-y-auto pr-1">
            {list.data?.items.map((t: Task) => (
              <li key={t.task_id}>
                <button onClick={() => setTaskId(t.task_id)} aria-pressed={taskId === t.task_id}
                  className={cx("mb-1 w-full rounded-lg px-2.5 py-2 text-left", taskId === t.task_id ? "bg-blue/15 ring-1 ring-inset ring-blue/35" : "hover:bg-white/[0.04]")}>
                  <div className="line-clamp-2 text-[13.5px] text-fg">{t.question}</div>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5 font-mono text-[11.5px] text-fg-dim">
                    {t.task_id} · {CATEGORY_LABELS[t.category] ?? t.category} · {t.difficulty}
                    {t.expected_behavior === "abstain" && <Badge tone="violet">abstain</Badge>}
                  </div>
                </button>
              </li>
            ))}
          </ul>
          {list.data && list.data.total > 30 && (
            <div className="mt-2 flex items-center justify-between border-t border-line pt-2 text-[13px] text-fg-muted">
              <button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 30))} className="disabled:opacity-40">‹ Prev</button>
              <span className="tabular">{offset + 1}–{Math.min(list.data.total, offset + 30)}</span>
              <button disabled={offset + 30 >= list.data.total} onClick={() => setOffset(offset + 30)} className="disabled:opacity-40">Next ›</button>
            </div>
          )}
        </Panel>
        {ds && taskId ? <TaskDetail ds={ds} taskId={taskId} resultsId={sel.resultsId} /> : <Panel><Empty>Choose a task.</Empty></Panel>}
      </div>
    </div>
  );
}

function TaskDetail({ ds, taskId, resultsId }: { ds: string; taskId: string; resultsId: string | null }) {
  const det = useApi(() => api.task(ds, taskId), [ds, taskId]);
  const replies = useApi(resultsId ? () => api.replies(resultsId, ds, taskId) : null, [resultsId, ds, taskId]);
  const [mode, setMode] = useState<"image" | "scene">("image");
  const [reveal, setReveal] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  useEffect(() => { setReveal(false); setSelected(null); }, [taskId]);
  if (det.error) return <Unavailable error={det.error} what="This task" />;
  if (!det.data) return <Panel><Loading /></Panel>;
  const { task: t, view } = det.data;
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <div className="grid gap-4 2xl:grid-cols-[minmax(0,1.4fr)_minmax(340px,1fr)]">
        <Panel eyebrow={`${t.task_id} · ${humanize(t.template)}`} title={view.scene_id}
          actions={<Segmented label="Viewer" value={mode} onChange={setMode} options={[{ value: "image", label: "Image" }, { value: "scene", label: "3D scene" }]} />}>
          {mode === "image"
            ? <ImageInspector view={view} image={det.data.image} highlighted={det.data.evidence_uids} selected={selected} onSelect={setSelected} defaultBoxes={false}
                caption="What a model receives is the plain image (boxes off) and the question with its options." />
            : <SceneViewer view={view} highlighted={det.data.evidence_uids} selected={selected} onSelect={setSelected} />}
        </Panel>
        <Panel glass>
          <div className="flex flex-wrap gap-1.5">
            <Badge tone="info">{CATEGORY_LABELS[t.category] ?? t.category}</Badge><Badge>{t.difficulty}</Badge>
            <Badge tone={t.expected_behavior === "abstain" ? "violet" : "ok"}>{EVIDENCE_LABELS[t.evidence_condition] ?? t.evidence_condition}</Badge>
            <Badge>{t.split === "test" ? "held-out test" : "development"}</Badge>
          </div>
          <p className="mt-3 text-[15px] font-medium leading-snug text-fg">{t.question}</p>
          <ol className="mt-3 flex flex-col gap-1.5">
            {t.options.map((o, i) => (
              <li key={o} className={cx("flex gap-2 rounded-md px-2.5 py-1.5 text-[13.5px] ring-1 ring-inset", reveal && String(t.reference_answer) === o ? "bg-ok/10 text-fg ring-ok/40" : "text-fg-muted ring-line")}>
                <span className="font-mono text-fg-dim">{i + 1})</span>{o}
              </li>
            ))}
          </ol>
          <div className="mt-3 flex items-center gap-3">
            <Button variant="ghost" onClick={() => setReveal((r) => !r)}>{reveal ? "Hide reference" : "Reveal reference answer"}</Button>
            {reveal && <span className="text-[13.5px]">Reference: <span className="font-mono text-ok">{t.expected_behavior === "abstain" ? "abstain (evidence not in the image)" : String(t.reference_answer)}</span></span>}
          </div>
          {reveal && t.verification_method && <p className="mt-2 text-[13px] text-fg-dim">Derived by {humanize(t.verification_method)}; {t.validation?.n_checks ?? (t.validation?.checks as unknown[] | undefined)?.length ?? "n/a"} validation checks passed.</p>}
        </Panel>
      </div>
      <Panel eyebrow="Model responses to this task" title="Stored replies in the selected results">
        {!resultsId && <Empty>No results were made on this dataset yet. Run an evaluation of it on the Evaluation page.</Empty>}
        {replies.error && <Unavailable error={replies.error} what="Replies" />}
        {replies.data && !replies.data.matched && <Note tone="warn">{replies.data.reason}</Note>}
        {replies.data?.matched && replies.data.replies.length === 0 && <Empty>No run in the selected results answered this task (it was not in their sample).</Empty>}
        <div className="grid gap-3 lg:grid-cols-2">
          {replies.data?.replies.map((r) => (
            <div key={r.run} className="rounded-xl border border-line bg-black/20 p-3.5">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={r.prediction.correct ? "ok" : "bad"}>{r.prediction.correct ? "correct" : OUTCOME_LABELS[r.prediction.outcome] ?? "incorrect"}</Badge>
                <span className="text-[13.5px] font-medium text-fg">{runLabel(r.run)}</span>
                <RunKind simulated={r.simulated} />
              </div>
              <div className="mt-2 text-[13.5px] text-fg-muted">
                {r.prediction.abstain ? "abstained" : <>answered <span className="font-mono text-fg">{String(r.prediction.answer)}</span></>}
                {r.prediction.confidence != null && <span className="text-fg-dim"> · stated confidence {Number(r.prediction.confidence).toFixed(2)}</span>}
                {r.latency_s != null && <span className="text-fg-dim"> · {r.latency_s.toFixed(1)} s</span>}
              </div>
              {r.prediction.reasoning_summary && <p className="mt-1.5 text-[13.5px] leading-relaxed text-fg-dim">“{String(r.prediction.reasoning_summary)}”</p>}
              {r.error && <p className="mt-1.5 text-[13px] text-bad">Request failed: {r.error.slice(0, 200)} (stored, not scored as wrong)</p>}
              {r.response_text && (
                <details className="mt-2"><summary className="cursor-pointer text-[13px] text-fg-dim hover:text-fg">Raw reply</summary>
                  <pre className="mt-1.5 max-h-48 overflow-auto rounded-lg bg-black/40 p-2.5 font-mono text-[12px] text-fg-muted">{r.response_text.slice(0, 3000)}</pre>
                </details>
              )}
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
