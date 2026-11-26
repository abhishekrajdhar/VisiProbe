import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { SceneViewer } from "../components/inspection/SceneViewer";
import { Icon } from "../components/layout/icons";
import { Badge, Button, cx, DatasetKind, Empty, KV, Loading, Note, PageHeader, Panel, Segmented, Select, Stat, StatusBadge, Unavailable } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useSelection } from "../hooks/useSelection";
import { CATEGORY_LABELS, CLASS_LABELS, humanize, num, pct } from "../lib/labels";
import { api, ApiError, imageUrl, type DatasetBrief, type JobBrief, type ViewPayload } from "../services/api";
import { useApp } from "../store/app";

const STAGES = ["generate", "assemble", "revalidate", "faults", "integrity"];

export default function TaskFactory() {
  const sel = useSelection();
  const [source, setSource] = useState<"dataset" | "lab">("dataset");
  const [viewDs, setViewDs] = useState<string | null>(null);
  const jobs = useApi(() => api.jobs("generation"), [], 4000);

  // default viewport dataset: the newest generated dataset, else the demo, else the frozen benchmark
  useEffect(() => {
    if (viewDs || !sel.datasets.length) return;
    const pick = sel.datasets.find((d) => d.kind === "generated") ?? sel.datasets.find((d) => d.kind === "demo") ?? sel.datasets[0];
    setViewDs(pick.id);
  }, [sel.datasets, viewDs]);

  return (
    <div>
      <PageHeader eyebrow="01 · Generate · task factory" title="Build a synthetic visual benchmark"
        actions={<Segmented label="Viewport source" value={source} onChange={setSource} options={[{ value: "dataset", label: "Dataset scenes" }, { value: "lab", label: "Live scene from a seed" }]} />}>
        Configure procedural warehouse scenes, generate them as a job, and inspect every scene in 3D: the same objects at the same
        positions the renderer used, seen from the exact cameras that produced the images.
      </PageHeader>
      <div className="grid gap-4 2xl:grid-cols-[minmax(0,1fr)_420px] xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="min-w-0">
          {source === "dataset"
            ? <DatasetViewport datasets={sel.datasets} dsId={viewDs} setDs={setViewDs} />
            : <LabViewport />}
        </div>
        <ConfigPanel onCreated={() => jobs.reload()} />
      </div>
      <JobsSection jobs={jobs.data} error={jobs.error} reload={jobs.reload} onInspect={(id) => { setSource("dataset"); setViewDs(id); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ viewports
function DatasetViewport({ datasets, dsId, setDs }: { datasets: DatasetBrief[]; dsId: string | null; setDs: (id: string) => void }) {
  const scenes = useApi(dsId ? () => api.scenes(dsId) : null, [dsId]);
  const [scene, setScene] = useState<string | null>(null);
  useEffect(() => setScene(null), [dsId]);
  useEffect(() => { if (!scene && scenes.data?.length) setScene(scenes.data[0].base_scene_id); }, [scenes.data, scene]);
  const detail = useApi(dsId && scene ? () => api.scene(dsId, scene) : null, [dsId, scene]);
  const ds = datasets.find((d) => d.id === dsId);
  const idx = scenes.data?.findIndex((s) => s.base_scene_id === scene) ?? -1;
  return (
    <Panel glass>
      <div className="mb-3 flex flex-wrap items-end gap-3">
        <Select label="Dataset" value={dsId ?? ""} onChange={(e) => setDs(e.target.value)} className="min-w-[240px]">
          {datasets.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}
        </Select>
        {ds && <DatasetKind kind={ds.kind} />}
        <div className="flex items-end gap-2">
          <Select label="Base scene" value={scene ?? ""} onChange={(e) => setScene(e.target.value)}>
            {scenes.data?.map((s) => <option key={s.base_scene_id} value={s.base_scene_id}>{s.base_scene_id} · {s.difficulty} · {s.object_count} objects</option>)}
          </Select>
          <Button variant="ghost" aria-label="Previous scene" disabled={idx <= 0} onClick={() => scenes.data && setScene(scenes.data[idx - 1].base_scene_id)}>‹</Button>
          <Button variant="ghost" aria-label="Next scene" disabled={!scenes.data || idx >= scenes.data.length - 1} onClick={() => scenes.data && setScene(scenes.data[idx + 1].base_scene_id)}>›</Button>
        </div>
        {scenes.data && <span className="ml-auto font-mono text-[12px] text-fg-dim">{num(scenes.data.length)} base scenes</span>}
      </div>
      {scenes.error && <Unavailable error={scenes.error} what="The scene list" />}
      {detail.error && <Unavailable error={detail.error} what="This scene" />}
      {!detail.data && !detail.error && <Loading label="Rebuilding the scene from its annotation" />}
      {detail.data && <SceneWorkspace views={detail.data.views} meta={detail.data.manifest} source="dataset" />}
    </Panel>
  );
}

function LabViewport() {
  const [seed, setSeed] = useState(4242);
  const [difficulty, setDifficulty] = useState("medium");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<Record<string, any> | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const run = async () => {
    setBusy(true); setErr(null);
    try { setRes(await api.sceneLab(seed, difficulty)); } catch (e) { setErr(e instanceof ApiError ? e.message : String(e)); } finally { setBusy(false); }
  };
  const views: ViewPayload[] | null = res?.ok ? (res.views as ViewPayload[]) : null;
  return (
    <Panel glass>
      <div className="mb-3 flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1"><span className="eyebrow">Random seed</span>
          <input type="number" min={0} max={1e9} value={seed} onChange={(e) => setSeed(Number(e.target.value))} className="w-32 rounded-lg border border-line-strong bg-ink-800 px-2.5 py-2 text-[13.5px]" />
        </label>
        <Select label="Complexity" value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
          <option value="easy">easy</option><option value="medium">medium</option><option value="hard">hard</option>
        </Select>
        <Button onClick={run} disabled={busy}>{busy ? <><span className="h-3 w-3 animate-spin rounded-full border-2 border-white/30 border-t-white" /> Generating…</> : <><Icon.cube /> Generate scene</>}</Button>
        <span className="text-[13px] text-fg-dim">Built live in memory (about 8 s): generator, physics check, render, ground truth, validation. Nothing is written to any dataset.</span>
      </div>
      {err && <Unavailable error={err} what="The live scene" />}
      {res && !res.ok && <Note tone="warn">The generator could not produce a valid scene for this seed ({String(res.status)}). Try another seed.</Note>}
      {!res && !busy && <Empty>Choose a seed and press Generate scene. The same seed always gives the same scene.</Empty>}
      {busy && !res && <Loading label="Generating, checking physics, rendering five views, validating questions" />}
      {views && <SceneWorkspace views={views} meta={{ seed: res!.seed, difficulty: res!.difficulty, physics_backend: res!.physics_backend }} source="lab" />}
    </Panel>
  );
}

/** 3D scene + camera switcher (one button per rendered view) + object inspector + per-view questions (live scenes). */
function SceneWorkspace({ views, meta, source }: { views: ViewPayload[]; meta: Record<string, any> | null; source: "dataset" | "lab" }) {
  const ordered = useMemo(() => [...views].sort((a, b) => (a.variant === b.variant ? a.view.localeCompare(b.view) : a.variant === "camera" ? -1 : 1)), [views]);
  const [vi, setVi] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  useEffect(() => { setVi(0); setSelected(null); }, [views]);
  const view = ordered[Math.min(vi, ordered.length - 1)];
  const obj = view.objects.find((o) => o.uid === selected);
  const imgSrc = (v: ViewPayload) => (source === "lab" ? v.image : imageUrl(v.image));
  const reduced = useApp((s) => s.motion) === "reduced";
  const tasks = source === "lab" ? ((view as unknown as { tasks: Record<string, any>[] }).tasks ?? []) : [];
  return (
    <div className="flex flex-col gap-3">
      <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_260px]">
        <SceneViewer view={view} views={ordered} selected={selected} onSelect={setSelected} />
        <div className="flex flex-col gap-2">
          <div className="eyebrow">Rendered view {view.scene_id}</div>
          <img src={imgSrc(view)} alt={`Rendered image ${view.scene_id}`} className="w-full rounded-lg border border-line" />
          <div className="text-[12.5px] text-fg-dim">The image this camera produced. "Camera view" in 3D lines up with it.</div>
          {obj ? (
            <div className="rounded-lg border border-cyan/30 bg-cyan/[0.05] p-3">
              <div className="flex items-center justify-between"><span className="font-mono text-[13.5px] text-cyan">{obj.label}</span><Badge tone="info">{CLASS_LABELS[obj.cls] ?? obj.cls}</Badge></div>
              <div className="mt-2">
                <KV k="Position (m)" v={obj.center.map((v) => v.toFixed(2)).join(", ")} />
                <KV k="Size (m)" v={obj.size.map((v) => v.toFixed(2)).join(" × ")} />
                <KV k="Yaw" v={`${((obj.yaw * 180) / Math.PI).toFixed(0)}°`} />
                {obj.color_name && <KV k="Colour" v={obj.color_name} />}
                <KV k="Visible in this view" v={obj.visibility !== undefined ? pct(obj.visibility, 0) : "n/a"} />
                {obj.distance_to_camera !== undefined && <KV k="Distance to camera" v={`${obj.distance_to_camera.toFixed(2)} m`} />}
              </div>
            </div>
          ) : <div className="rounded-lg border border-dashed border-line-strong p-3 text-[13px] text-fg-dim">Click an object in the 3D view to inspect its stored position, size and visibility.</div>}
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="eyebrow mr-1">Cameras</span>
        {ordered.map((v, i) => (
          <button key={v.scene_id} onClick={() => setVi(i)} aria-pressed={vi === i}
            className={cx("group flex items-center gap-2 rounded-lg p-1 pr-2.5 ring-1 ring-inset transition-colors", vi === i ? "bg-cyan/10 ring-cyan/40" : "ring-line hover:bg-white/[0.04]")}>
            <img src={imgSrc(v)} alt="" className="h-9 w-12 rounded object-cover" loading="lazy" />
            <span className="text-left leading-tight">
              <span className="block font-mono text-[12px] text-fg">{v.view}</span>
              <span className="block text-[11.5px] text-fg-dim">{v.variant === "camera" ? "camera" : "evidence ablation"}{v.tasks !== undefined && typeof v.tasks === "number" ? ` · ${v.tasks} tasks` : ""}</span>
            </span>
          </button>
        ))}
        {meta && <span className="ml-auto font-mono text-[12px] text-fg-dim">{Object.entries(meta).filter(([k]) => ["seed", "difficulty", "object_count", "physics_backend", "split"].includes(k)).map(([k, v]) => `${humanize(k)} ${v}`).join(" · ")}</span>}
      </div>
      {source === "lab" && (
        <div>
          <div className="eyebrow mb-2">Questions generated for this view ({tasks.length}) · validated live</div>
          <div className="grid max-h-[320px] gap-2 overflow-y-auto pr-1 md:grid-cols-2">
            {tasks.map((t, i) => (
              <div key={i} className={cx("rounded-lg border p-3 text-[13.5px]", t.validation_status === "passed" ? "border-ok/25 bg-ok/[0.04]" : "border-bad/25 bg-bad/[0.04]")}>
                <div className="flex items-center gap-2"><Badge tone={t.validation_status === "passed" ? "ok" : "bad"}>{t.validation_status === "passed" ? "accepted" : "rejected"}</Badge><span className="font-mono text-[11.5px] text-fg-dim">{humanize(t.template)} · {CATEGORY_LABELS[t.category] ?? t.category}</span></div>
                {t.question && <p className="mt-1.5 text-fg">{t.question}</p>}
                {t.validation_status === "passed"
                  ? <p className="mt-1 text-fg-dim">Reference (not shown to models): <span className="font-mono text-fg-muted">{String(t.reference_answer)}</span> · {humanize(t.evidence_condition ?? "")}</p>
                  : <p className="mt-1 text-[#ffb4b4]">Rejected at {t.rejection_stage}: {(t.rejection_reasons ?? []).map(humanize).join(", ")}</p>}
              </div>
            ))}
          </div>
        </div>
      )}
      {reduced && <span className="sr-only">Reduced motion: camera moves are instant.</span>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ configuration
function ConfigPanel({ onCreated }: { onCreated: () => void }) {
  const opts = useApi(api.factoryOptions, []);
  const [form, setForm] = useState<Record<string, any> | null>(null);
  const [plan, setPlan] = useState<{ ok: boolean; problems?: string[]; plan?: Record<string, any> } | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);
  useEffect(() => { if (opts.data && !form) setForm({ ...opts.data.defaults, scenes: 2, name: "my-warehouse-benchmark" }); }, [opts.data, form]);
  useEffect(() => {
    if (!form) return;
    const t = window.setTimeout(() => api.factoryPlan(form).then(setPlan).catch((e) => setPlan({ ok: false, problems: [String(e.message ?? e)] })), 250);
    return () => window.clearTimeout(t);
  }, [form]);
  if (opts.error) return <Unavailable error={opts.error} what="Generation settings" />;
  if (!opts.data || !form) return <Panel><Loading /></Panel>;
  const o = opts.data, L = o.limits ?? {};
  const set = (k: string, v: unknown) => setForm({ ...form, [k]: v });
  const toggle = (k: string, item: string) => set(k, (form[k] as string[]).includes(item) ? (form[k] as string[]).filter((x) => x !== item) : [...(form[k] as string[]), item]);
  const create = async () => {
    setBusy(true); setMsg(null);
    try {
      const j = await api.createGeneration(form);
      setMsg({ tone: "ok", text: `Job ${j.id} created and started.` });
      onCreated();
    } catch (e) {
      setMsg({ tone: "bad", text: e instanceof ApiError ? e.message : String(e) });
    } finally { setBusy(false); }
  };
  const num_ = (k: string, label: string, hint?: string) => (
    <label className="flex flex-col gap-1"><span className="eyebrow">{label}</span>
      <input type="number" value={form[k]} onChange={(e) => set(k, e.target.value === "" ? "" : Number(e.target.value))}
        min={L[k]?.[0]} max={L[k]?.[1]} className="rounded-lg border border-line-strong bg-ink-800 px-2.5 py-2 text-[13.5px] tabular" />
      {hint && <span className="text-[11.5px] text-fg-dim">{hint}</span>}
    </label>
  );
  return (
    <Panel glass eyebrow="Configure" title="New generation job" className="h-fit">
      <div className="grid grid-cols-2 gap-3">
        <label className="col-span-2 flex flex-col gap-1"><span className="eyebrow">Dataset name</span>
          <input value={form.name} onChange={(e) => set("name", e.target.value)} className="rounded-lg border border-line-strong bg-ink-800 px-2.5 py-2 text-[13.5px]" />
        </label>
        {num_("seed", "Random seed", "same seed, same scenes")}
        {num_("scenes", "Base scenes", L.scenes ? `${L.scenes[0]} to ${L.scenes[1]}` : undefined)}
        {num_("camera_views", "Cameras per scene", L.camera_views ? `${L.camera_views[0]} to ${L.camera_views[1]}` : undefined)}
        {num_("workers", "Parallel workers")}
      </div>
      <div className="mt-4">
        <div className="eyebrow mb-1.5">Scene complexity (cycled over scenes)</div>
        <div className="flex flex-wrap gap-1.5">{o.difficulties.map((d) => <Chip key={d} on={(form.difficulties as string[]).includes(d)} onClick={() => toggle("difficulties", d)}>{d}</Chip>)}</div>
      </div>
      <div className="mt-4">
        <div className="eyebrow mb-1.5">Task families</div>
        <div className="flex flex-wrap gap-1.5">{Object.entries(o.families).map(([k, v]) => <Chip key={k} on={(form.families as string[]).includes(k)} onClick={() => toggle("families", k)}>{v}</Chip>)}</div>
      </div>
      <div className="mt-4 flex flex-col gap-2 text-[13.5px]">
        <label className="flex items-start gap-2"><input type="checkbox" className="mt-0.5 accent-cyan" checked={!!form.unobservable} onChange={(e) => set("unobservable", e.target.checked)} />
          <span><span className="text-fg">Unobservable-evidence tasks</span><span className="block text-[12.5px] text-fg-dim">Extra renders with the deciding object hidden; the correct response is to abstain.</span></span></label>
        <label className="flex items-start gap-2"><input type="checkbox" className="mt-0.5 accent-cyan" checked={!!form.fault_injection} onChange={(e) => set("fault_injection", e.target.checked)} />
          <span><span className="text-fg">Fault-injection test</span><span className="block text-[12.5px] text-fg-dim">Deliberately corrupt copies of the data to prove the validator catches them.</span></span></label>
      </div>
      <div className="mt-4 rounded-lg border border-line bg-black/25 p-3 text-[13.5px]">
        {!plan && <span className="text-fg-dim">Checking the configuration…</span>}
        {plan && !plan.ok && <ul className="flex flex-col gap-1 text-[#ffb4b4]">{plan.problems?.map((p) => <li key={p}>{p}</li>)}</ul>}
        {plan?.ok && plan.plan && (
          <div className="grid grid-cols-3 gap-3">
            <Stat value={num(plan.plan.images_expected)} label="images" sub={`${plan.plan.views_per_scene} views per scene`} />
            <Stat value={`~${Math.round(plan.plan.estimated_seconds)} s`} label="estimate" sub="on this machine" tone="violet" />
            <div className="min-w-0"><div className="truncate font-mono text-[15px] font-medium leading-[30px] text-amber">{String(plan.plan.config_hash).slice(0, 8)}</div><div className="mt-2 text-[13.5px] font-medium text-fg">config hash</div><div className="mt-0.5 text-[12.5px] text-fg-dim">seed {plan.plan.seed}</div></div>
          </div>
        )}
      </div>
      <Button className="mt-4 w-full" onClick={create} disabled={busy || !plan?.ok}>{busy ? "Creating…" : <><Icon.play /> Create job and start</>}</Button>
      {msg && <div className={cx("mt-2 text-[13.5px]", msg.tone === "ok" ? "text-ok" : "text-bad")}>{msg.text}</div>}
    </Panel>
  );
}

function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button onClick={onClick} aria-pressed={on} className={cx("rounded-full px-2.5 py-1 text-[13px] ring-1 ring-inset transition-colors", on ? "bg-blue/20 text-fg ring-blue/45" : "text-fg-dim ring-line hover:text-fg")}>
      {children}
    </button>
  );
}

// ------------------------------------------------------------------------------------------------ jobs
function JobsSection({ jobs, error, reload, onInspect }: { jobs: JobBrief[] | null; error: string | null; reload: () => void; onInspect: (datasetJobId: string) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => { if (!open && jobs?.length) setOpen((jobs.find((j) => ["running", "queued"].includes(j.status)) ?? jobs[0]).id); }, [jobs, open]);
  const groups = useMemo(() => ({
    live: (jobs ?? []).filter((j) => !j.precomputed && ["running", "queued", "cancelling", "created"].includes(j.status)),
    previous: (jobs ?? []).filter((j) => !j.precomputed && !["running", "queued", "cancelling", "created"].includes(j.status)),
    demo: (jobs ?? []).filter((j) => j.precomputed),
  }), [jobs]);
  return (
    <section className="mt-6 grid gap-4 xl:grid-cols-[360px_minmax(0,1fr)]">
      <Panel eyebrow="Jobs" title="Generation jobs">
        {error && <Unavailable error={error} what="The job list" />}
        {!jobs && !error && <Loading />}
        {(["live", "previous", "demo"] as const).map((g) => groups[g].length > 0 && (
          <div key={g} className="mb-3">
            <div className="eyebrow mb-1.5">{g === "live" ? "Live now" : g === "previous" ? "Previously generated" : "Precomputed demonstration"}</div>
            <ul className="flex flex-col gap-1">
              {groups[g].map((j) => (
                <li key={j.id}>
                  <button onClick={() => setOpen(j.id)} aria-pressed={open === j.id} className={cx("w-full rounded-lg px-2.5 py-2 text-left", open === j.id ? "bg-blue/15 ring-1 ring-inset ring-blue/35" : "hover:bg-white/[0.04]")}>
                    <div className="flex items-center justify-between gap-2"><span className="truncate text-[13.5px] text-fg">{j.title}</span><StatusBadge status={j.status} /></div>
                    <div className="mt-0.5 font-mono text-[11.5px] text-fg-dim">{j.id}</div>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
        {jobs && jobs.length === 0 && <Empty>No generation job yet. Configure one above.</Empty>}
      </Panel>
      {open ? <JobDetail id={open} reloadList={reload} onInspect={onInspect} /> : <Panel><Empty>Select a job.</Empty></Panel>}
    </section>
  );
}

function JobDetail({ id, reloadList, onInspect }: { id: string; reloadList: () => void; onInspect: (id: string) => void }) {
  const [poll, setPoll] = useState(true);
  const job = useApi(() => api.job(id), [id], poll ? 2000 : undefined);
  const nav = useNavigate();
  const setDataset = useApp((s) => s.setDataset);
  const j = job.data;
  useEffect(() => { if (j) setPoll(["running", "queued", "cancelling", "created"].includes(j.status)); }, [j?.status]);
  if (job.error && !j) return <Unavailable error={job.error} what="This job" />;
  if (!j) return <Panel><Loading /></Panel>;
  const r = j.result as Record<string, any> | null;
  const stageIdx = STAGES.indexOf(j.progress?.stage ?? "");
  const act = async (fn: () => Promise<unknown>) => { try { await fn(); } catch (e) { alert(e instanceof ApiError ? e.message : String(e)); } job.reload(); reloadList(); setPoll(true); };
  const running = ["running", "queued", "cancelling"].includes(j.status);
  return (
    <Panel glass eyebrow={j.precomputed ? "Precomputed demonstration · read-only" : "Generation job"} title={j.title}
      actions={<div className="flex items-center gap-2"><StatusBadge status={j.status} />{j.precomputed && <Badge tone="amber">precomputed</Badge>}</div>}>
      <div className="font-mono text-[12px] text-fg-dim">{j.id} · created {j.created_at}</div>
      <div className="mt-3">
        <div className="flex items-center gap-1.5">
          {STAGES.map((s, i) => {
            const done = j.status === "completed" || (stageIdx > i);
            const cur = stageIdx === i && running;
            return (
              <div key={s} className="flex flex-1 flex-col gap-1">
                <div className={cx("h-1.5 rounded-full", done ? "bg-ok" : cur ? "animate-pulse bg-cyan" : "bg-white/[0.08]")} />
                <span className={cx("font-mono text-[11.5px]", done ? "text-ok" : cur ? "text-cyan" : "text-fg-dim")}>{s}</span>
              </div>
            );
          })}
        </div>
        <div className="mt-2 text-[13.5px] text-fg-muted">{j.status === "completed" ? "All stages finished." : j.progress?.message}{running && j.progress?.total ? ` (${j.progress.done} of ${j.progress.total})` : ""}</div>
      </div>
      {j.error && <div className="mt-3"><Unavailable error={j.error} what="The job" /></div>}
      {r && (
        <>
          <div className="mt-5 grid grid-cols-2 gap-x-6 gap-y-5 sm:grid-cols-3">
            <Stat value={num(r.images)} label="images" sub={`${r.scenes?.ok} of ${r.scenes?.requested} scenes`} />
            <Stat value={num(r.candidates)} label="candidates" />
            <Stat value={num(r.accepted_tasks)} label="accepted tasks" tone="ok" />
            <Stat value={num(r.rejected)} label="rejected" sub={pct(r.acceptance_rate)} tone="bad" />
            <Stat value={pct(r.observability_failure_rate, 1)} label="rejected for observability" tone="amber" />
            <Stat value={faultTotals(r.fault_injection)} label="injected faults caught" sub={r.fault_injection ? `${r.fault_injection.clean_controls_rejected ?? 0} clean controls rejected` : undefined} tone="violet" />
          </div>
          {r.integrity && (
            <div className="mt-4 flex flex-wrap gap-1.5">
              {Object.entries(r.integrity as Record<string, any>).map(([k, v]) => {
                const pass = typeof v === "object" ? v?.ok ?? v?.passed : v;
                return <Badge key={k} tone={pass ? "ok" : "bad"}>{pass ? "✓" : "✕"} {humanize(k)}</Badge>;
              })}
            </div>
          )}
          {r.problems?.length > 0 && <div className="mt-3"><Note tone="warn">Problems recorded: {(r.problems as string[]).join("; ")}</Note></div>}
        </>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        {running && !j.precomputed && <Button variant="danger" onClick={() => act(() => api.cancelJob(j.id))}><Icon.stop /> Stop</Button>}
        {!running && !j.precomputed && ["cancelled", "interrupted", "failed", "partial", "created"].includes(j.status) && <Button variant="ghost" onClick={() => act(() => api.resumeJob(j.id))}><Icon.play /> Resume</Button>}
        {["completed", "partial"].includes(j.status) && (
          <>
            <Button variant="ghost" onClick={() => onInspect(j.id)}><Icon.cube /> Inspect scenes in 3D</Button>
            <Button variant="ghost" onClick={() => { setDataset(j.id); nav("/validation"); }}><Icon.validate /> Open in Validation</Button>
            <Button variant="ghost" onClick={() => { setDataset(j.id); nav("/evaluation"); }}><Icon.evaluate /> Evaluate a model on it</Button>
          </>
        )}
      </div>
      {j.log && (
        <details className="mt-4" open={running}>
          <summary className="cursor-pointer text-[13px] text-fg-dim hover:text-fg">Log</summary>
          <pre className="mt-2 max-h-64 overflow-auto rounded-lg bg-black/40 p-3 font-mono text-[12px] leading-relaxed text-fg-muted">{j.log}</pre>
        </details>
      )}
    </Panel>
  );
}

/** Sum of the per-kind fault-injection counts the job stored ({kind: {injected, detected}}), or "off" when not run. */
function faultTotals(fi: Record<string, any> | null | undefined): string {
  if (!fi) return "off";
  const kinds = Object.values(fi).filter((v): v is { injected: number; detected: number } => typeof v === "object" && v !== null && "injected" in v);
  if (!kinds.length) return "n/a";
  return `${kinds.reduce((a, k) => a + k.detected, 0)}/${kinds.reduce((a, k) => a + k.injected, 0)}`;
}
