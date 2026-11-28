import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { HBars } from "../components/charts";
import { ImageInspector, ObjectList } from "../components/inspection/ImageInspector";
import { SceneViewer } from "../components/inspection/SceneViewer";
import { Badge, cx, Empty, Loading, Note, PageHeader, Panel, ReportLink, Segmented, Select, Stat, Unavailable } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useSelection } from "../hooks/useSelection";
import { CATEGORY_LABELS, EVIDENCE_LABELS, humanize, num, pct } from "../lib/labels";
import { api, type RejectedCandidate, type Task, type ViewPayload } from "../services/api";
import { useApp } from "../store/app";

type Kind = "accepted" | "rejected" | "inspect";
type TaskDetail = { task: Task; view: ViewPayload; evidence_uids: string[]; image: string };
type RejectedDetail = { candidate: RejectedCandidate; view: ViewPayload; concerned_uids: string[]; image: string };
type Detail = TaskDetail | RejectedDetail;
interface Pick { kind: Kind; id: string }

const VERDICT: Record<string, string> = { borderline: "Borderline", ambiguous: "Ambiguous", reference_not_defensible: "Reference not defensible" };

export default function Validation() {
  const sel = useSelection();
  const ds = sel.datasetId;
  const summary = useApi(ds ? () => api.dataset(ds) : null, [ds]);
  const audit = useApi(ds === "v3" ? () => api.report("clearance_validation") : null, [ds]);
  const [kind, setKind] = useState<Kind>("rejected");
  const [pick, setPick] = useState<Pick | null>(null);
  useEffect(() => setPick(null), [ds]);

  const flagged = useMemo(() => {
    const items = (audit.data?.data?.visual_inspection?.items ?? {}) as Record<string, { verdict: string; note: string }>;
    return Object.entries(items).filter(([, v]) => v.verdict in VERDICT).map(([task_id, v]) => ({ task_id, ...v }));
  }, [audit.data]);

  const vr = summary.data?.validation_report;
  const st = summary.data?.selftest;
  const faults = st ? Object.values(st.faults as Record<string, { injected: number; detected: number }>).reduce((a, f) => [a[0] + f.detected, a[1] + f.injected], [0, 0]) : null;

  return (
    <div>
      <PageHeader eyebrow="02 · Validate · visual inspection lab" title="Why each question was kept or rejected"
        actions={ds ? <ReportLink id={`dataset--${ds}`}>Validation report of this dataset</ReportLink> : undefined}>
        The simulator knows every answer exactly. A question is kept only if that answer can also be recovered from the picture
        a model is shown; otherwise it is rejected, with the reason kept. Every reference answer is derived a second, independent way.
      </PageHeader>

      {summary.error && <Unavailable error={summary.error} what="The validation report" />}
      {!summary.data && !summary.error && <Loading label="Reading the validation report" />}
      {summary.data && vr && (
        <div className="mb-6 grid gap-4 xl:grid-cols-[1.25fr_1fr]">
          <Panel glass eyebrow={`${summary.data.label}`} title="Validation at a glance">
            <div className="grid grid-cols-2 gap-5 sm:grid-cols-4">
              <Stat value={num(vr.questions.candidates_generated)} label="candidate questions" sub="from scene geometry and physics" />
              <Stat value={num(vr.questions.passed_validation)} label="passed every check" sub={pct(vr.questions.validation_success_rate)} tone="ok" />
              <Stat value={num(vr.questions.rejected)} label="rejected automatically" sub="reason kept for each" tone="bad" />
              <Stat value={faults ? `${faults[0]}/${faults[1]}` : "n/a"} label="injected faults caught" sub="the validator tested on broken data" tone="amber" />
            </div>
            <div className="mt-5 rounded-xl border border-amber/25 bg-amber/[0.06] p-4">
              <div className="display text-[15px] font-semibold text-[#ffd59a]">The simulator may know something that the image does not reveal.</div>
              <p className="mt-1.5 text-[13.5px] leading-relaxed text-fg-muted">
                A gap measured to the millimetre is useless if its floor is out of view; a support relation is unknowable if the supporting box is hidden.
                VisiProbe compares what the simulator knows with what the rendered pixels show, and drops the question, or expects an abstention, when they differ.
              </p>
            </div>
          </Panel>
          <Panel glass eyebrow="Rejection reasons" title="Why candidates were dropped">
            {Object.keys(summary.data.rejection_reasons).length ? (
              <HBars data={Object.entries(summary.data.rejection_reasons).slice(0, 8).map(([k, v]) => ({ label: humanize(k), value: v }))} color="#ff8c8c"
                caption="Counts over every rejected candidate (a candidate can have more than one reason). Language-prior rebalancing removes valid questions to keep answers balanced." />
            ) : <Empty>No rejected candidates are stored for this dataset.</Empty>}
          </Panel>
        </div>
      )}

      {ds && summary.data && (
        <div className="flex flex-col gap-4">
          <ItemList ds={ds} kind={kind} setKind={(k) => { setKind(k); setPick(null); }} pick={pick} setPick={setPick} flagged={flagged} reasons={Object.keys(summary.data.rejection_reasons)}
            templates={Object.keys(summary.data.counts.by_template)} showInspect={ds === "v3"} />
          <div className="grid gap-4 xl:grid-cols-[minmax(0,1.45fr)_minmax(360px,1fr)]">
            <Inspection ds={ds} pick={pick} flagged={flagged} reasonTexts={summary.data.reason_texts} />
          </div>
        </div>
      )}
    </div>
  );
}

function ItemList({ ds, kind, setKind, pick, setPick, flagged, reasons, templates, showInspect }: {
  ds: string; kind: Kind; setKind: (k: Kind) => void; pick: Pick | null; setPick: (p: Pick) => void; flagged: { task_id: string; verdict: string; note: string }[];
  reasons: string[]; templates: string[]; showInspect: boolean;
}) {
  const [reason, setReason] = useState("");
  const [template, setTemplate] = useState("");
  const [evidence, setEvidence] = useState("");
  const [offset, setOffset] = useState(0);
  useEffect(() => setOffset(0), [kind, reason, template, evidence, ds]);
  const acc = useApi(kind === "accepted" ? () => api.tasks(ds, { template, evidence_condition: evidence, offset, limit: 40 }) : null, [ds, kind, template, evidence, offset]);
  const rej = useApi(kind === "rejected" ? () => api.rejected(ds, { reason, template, offset, limit: 40 }) : null, [ds, kind, reason, template, offset]);
  const page = kind === "accepted" ? acc : rej;
  const total = (page.data as { total?: number } | null)?.total ?? 0;

  useEffect(() => {
    if (pick) return;
    if (kind === "rejected" && rej.data?.items[0]) setPick({ kind, id: rej.data.items[0].source_id });
    if (kind === "accepted" && acc.data?.items[0]) setPick({ kind, id: acc.data.items[0].task_id });
  }, [kind, rej.data, acc.data, pick, setPick]);

  return (
    <Panel className="flex flex-col">
      <div className="flex flex-wrap items-end gap-3">
      <Segmented label="Candidates" value={kind} onChange={(k) => setKind(k)}
        options={[{ value: "rejected", label: "Rejected" }, { value: "accepted", label: "Accepted" }, ...(showInspect ? [{ value: "inspect" as Kind, label: "Needs inspection" }] : [])]} />
      <div className="grid min-w-[280px] flex-1 grid-cols-1 gap-2 sm:grid-cols-2">
        {kind === "rejected" && (
          <Select label="Reason" value={reason} onChange={(e) => setReason(e.target.value)}>
            <option value="">All reasons</option>
            {reasons.map((r) => <option key={r} value={r}>{humanize(r)}</option>)}
          </Select>
        )}
        {kind === "accepted" && (
          <Select label="Evidence" value={evidence} onChange={(e) => setEvidence(e.target.value)}>
            <option value="">All evidence conditions</option>
            {Object.entries(EVIDENCE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
        )}
        {kind !== "inspect" && (
          <Select label="Template" value={template} onChange={(e) => setTemplate(e.target.value)}>
            <option value="">All templates</option>
            {templates.map((t) => <option key={t} value={t}>{humanize(t)}</option>)}
          </Select>
        )}
      </div>
      </div>
      {kind === "inspect" && (
        <Note tone="warn">Flagged by the Phase 5 audit (unblinded, by a model of the same family as one evaluated model). For the blinded human review of the geometric items, see Answer Order &amp; Integrity, Human review.</Note>
      )}
      <div className="mt-3 max-h-[236px] overflow-y-auto pr-1">
        {kind !== "inspect" && page.loading && !page.data && <Loading />}
        {kind !== "inspect" && page.error && <Unavailable error={page.error} what="The list" />}
        <ul className="grid grid-cols-1 gap-1 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
          {kind === "rejected" && rej.data?.items.map((r: RejectedCandidate) => (
            <Row key={r.source_id} active={pick?.id === r.source_id} onClick={() => setPick({ kind, id: r.source_id })}
              title={humanize(r.template)} sub={r.scene_id} badge={<Badge tone="bad">{humanize(r.rejection_reasons[0] ?? r.rejection_stage)}</Badge>} />
          ))}
          {kind === "accepted" && acc.data?.items.map((t: Task) => (
            <Row key={t.task_id} active={pick?.id === t.task_id} onClick={() => setPick({ kind, id: t.task_id })}
              title={humanize(t.template)} sub={`${t.task_id} · ${CATEGORY_LABELS[t.category] ?? t.category}`}
              badge={<Badge tone={t.expected_behavior === "abstain" ? "violet" : "ok"}>{t.expected_behavior === "abstain" ? "abstain" : "accepted"}</Badge>} />
          ))}
          {kind === "inspect" && flagged.map((f) => (
            <Row key={f.task_id} active={pick?.id === f.task_id} onClick={() => setPick({ kind, id: f.task_id })}
              title={f.task_id} sub={f.note.slice(0, 70) + "…"} badge={<Badge tone="warn">{VERDICT[f.verdict]}</Badge>} />
          ))}
        </ul>
      </div>
      {kind !== "inspect" && total > 40 && (
        <div className="mt-2 flex items-center justify-between border-t border-line pt-2 text-[13px] text-fg-muted">
          <button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 40))} className="disabled:opacity-40 hover:text-fg">‹ Prev</button>
          <span className="tabular">{offset + 1}–{Math.min(total, offset + 40)} of {num(total)}</span>
          <button disabled={offset + 40 >= total} onClick={() => setOffset(offset + 40)} className="disabled:opacity-40 hover:text-fg">Next ›</button>
        </div>
      )}
    </Panel>
  );
}

function Row({ active, onClick, title, sub, badge }: { active: boolean; onClick: () => void; title: string; sub: string; badge: ReactNode }) {
  return (
    <li>
      <button onClick={onClick} aria-pressed={active}
        className={cx("w-full rounded-lg px-2.5 py-2 text-left transition-colors", active ? "bg-blue/15 ring-1 ring-inset ring-blue/35" : "hover:bg-white/[0.04]")}>
        <div className="truncate text-[13.5px] text-fg">{title}</div>
        <div className="mt-1 flex items-center justify-between gap-2"><span className="truncate font-mono text-[11.5px] text-fg-dim">{sub}</span>{badge}</div>
      </button>
    </li>
  );
}

function Inspection({ ds, pick, flagged, reasonTexts }: { ds: string; pick: Pick | null; flagged: { task_id: string; verdict: string; note: string }[]; reasonTexts: Record<string, string> }) {
  const reduced = useApp((s) => s.motion) === "reduced";
  const [mode, setMode] = useState<"image" | "scene">("image");
  const [selected, setSelected] = useState<string | null>(null);
  useEffect(() => setSelected(null), [pick?.id]);
  const det = useApi<Detail>(pick ? (): Promise<Detail> => (pick.kind === "rejected" ? api.rejectedOne(ds, pick.id) : api.task(ds, pick.id)) : null, [ds, pick?.id, pick?.kind]);
  const scene = useApi(det.data && mode === "scene" ? () => api.scene(ds, det.data!.view.scene_id.split("_")[0]) : null, [ds, det.data, mode]);

  if (!pick) return <Panel className="xl:col-span-2"><Empty>Select a candidate on the left to inspect it.</Empty></Panel>;
  if (det.error) return <Panel className="xl:col-span-2"><Unavailable error={det.error} what="This candidate" /></Panel>;
  if (!det.data) return <Panel className="xl:col-span-2"><Loading label="Loading the view and its annotation" /></Panel>;

  const view = det.data.view;
  const highlighted = "candidate" in det.data ? det.data.concerned_uids : det.data.evidence_uids;
  const inspect = pick.kind === "inspect" ? flagged.find((f) => f.task_id === pick.id) : undefined;

  return (
    <>
      <Panel className="min-w-0" eyebrow={pick.kind === "rejected" ? "Rejected candidate" : "Benchmark task"} title={view.scene_id}
        actions={<Segmented label="Viewer" value={mode} onChange={setMode} options={[{ value: "image", label: "Image" }, { value: "scene", label: "3D scene" }]} />}>
        <AnimatePresence mode="wait">
          <motion.div key={mode + pick.id} initial={reduced ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
            {mode === "image"
              ? <ImageInspector view={view} image={det.data.image} highlighted={highlighted} selected={selected} onSelect={setSelected} />
              : <SceneViewer view={view} views={scene.data?.views} highlighted={highlighted} selected={selected} onSelect={setSelected} />}
          </motion.div>
        </AnimatePresence>
        <div className="mt-4"><div className="eyebrow mb-2">Objects in this view (from the annotation)</div><ObjectList view={view} highlighted={highlighted} selected={selected} onSelect={setSelected} /></div>
      </Panel>
      <Report det={det.data} view={view} reasonTexts={reasonTexts} inspect={inspect} />
    </>
  );
}

function Report({ det, view, reasonTexts, inspect }: {
  det: Detail; view: ViewPayload; reasonTexts: Record<string, string>;
  inspect?: { verdict: string; note: string };
}) {
  const label = (uid: string) => view.objects.find((o) => o.uid === uid);
  if ("candidate" in det) {
    const c = det.candidate;
    const failed = (Array.isArray(c.failed_checks) ? c.failed_checks : []) as { name: string; detail?: string; reason?: string }[];
    return (
      <Panel glass className="min-w-0">
        <div className="flex items-center gap-2"><Badge tone="bad">Rejected</Badge><span className="font-mono text-[12px] text-fg-dim">at {c.rejection_stage} · {humanize(c.template)}</span></div>
        {c.question && <p className="mt-3 text-[14px] font-medium leading-snug text-fg">{c.question}</p>}
        <div className="mt-3 rounded-lg border border-line bg-black/20 p-3 text-[13.5px]">
          <div className="eyebrow mb-1">Simulator answer · never shown to a model</div>
          <div className="font-mono text-fg">{String(c.reference_answer)}</div>
        </div>
        <div className="mt-4 eyebrow">Why it was rejected</div>
        <ul className="mt-2 flex flex-col gap-2">
          {c.rejection_reasons.map((r) => (
            <li key={r} className="rounded-lg border border-bad/25 bg-bad/[0.06] p-3">
              <div className="text-[13.5px] font-medium text-[#ffb4b4]">{humanize(r)}</div>
              <div className="mt-1 text-[13.5px] leading-relaxed text-fg-muted">{c.reason_texts[r] ?? reasonTexts[r] ?? ""}</div>
            </li>
          ))}
        </ul>
        {c.rejection_detail && <p className="mt-2 text-[13px] text-fg-dim">{c.rejection_detail}</p>}
        {failed.length > 0 && (
          <>
            <div className="mt-4 eyebrow">Checks that failed</div>
            <ul className="mt-2 flex flex-col gap-1 font-mono text-[12.5px]">{failed.map((f, i) => <li key={i} className="text-fg-muted"><span className="text-bad">✕</span> {f.name}{f.detail ? ` · ${f.detail}` : ""}</li>)}</ul>
          </>
        )}
        <KnowsVsShows uids={det.concerned_uids} label={label} />
      </Panel>
    );
  }
  const t = det.task;
  const ev = (t.evidence ?? {}) as Record<string, any>;
  const checks = ((t.validation?.checks ?? []) as { name: string; group: string; passed: boolean; detail?: string }[]);
  const groups = [...new Set(checks.map((c) => c.group))];
  const ic = ev.independent_check as { method: string; answer: unknown } | undefined;
  const named = Object.entries((ev.objects ?? {}) as Record<string, { uid: string; class: string; visibility: number; pixels_visible: number }>);
  return (
    <Panel glass className="min-w-0">
      <div className="flex flex-wrap items-center gap-2">
        {inspect ? <Badge tone="warn">Needs inspection</Badge> : <Badge tone="ok">Accepted</Badge>}
        <Badge tone={t.expected_behavior === "abstain" ? "violet" : "info"}>{t.expected_behavior === "abstain" ? "expects abstention" : "answerable"}</Badge>
        <span className="font-mono text-[12px] text-fg-dim">{t.task_id} · {humanize(t.template)}</span>
      </div>
      {inspect && (
        <div className="mt-3 rounded-lg border border-warn/30 bg-warn/[0.06] p-3 text-[13.5px] leading-relaxed text-[#f4dfa8]">
          <div className="font-medium">Audit verdict: {VERDICT[inspect.verdict]}</div>
          <div className="mt-1 text-fg-muted">{inspect.note}</div>
          <div className="mt-1 text-fg-dim">Unblinded model inspection (Phase 5). The blinded human review of the geometric items is under Answer Order &amp; Integrity.</div>
        </div>
      )}
      <p className="mt-3 text-[14px] font-medium leading-snug text-fg">{t.question}</p>
      <div className="mt-2 flex flex-wrap gap-1.5">{t.options.map((o) => <span key={o} className="rounded-md bg-white/[0.05] px-2 py-1 text-[13px] text-fg-muted ring-1 ring-inset ring-line">{o}</span>)}</div>
      <div className="mt-3 grid grid-cols-2 gap-2 text-[13.5px]">
        <div className="rounded-lg border border-line bg-black/20 p-3"><div className="eyebrow mb-1">Reference · not shown to models</div><div className="font-mono text-fg">{String(t.reference_answer)}</div></div>
        <div className="rounded-lg border border-line bg-black/20 p-3"><div className="eyebrow mb-1">Evidence</div><div className="text-fg">{EVIDENCE_LABELS[t.evidence_condition] ?? t.evidence_condition}</div></div>
      </div>
      {ic && (
        <div className="mt-3 rounded-lg border border-ok/25 bg-ok/[0.05] p-3 text-[13.5px]">
          <div className="eyebrow mb-1 text-ok/80">Second, independent derivation</div>
          <div className="text-fg">{humanize(ic.method)} → <span className="font-mono">{String(ic.answer)}</span> {String(ic.answer) === String(t.reference_answer) ? <span className="text-ok">(agrees)</span> : <span className="text-fg-dim">(see checks)</span>}</div>
          {t.verification_method && <div className="mt-0.5 text-fg-dim">primary: {humanize(t.verification_method)}</div>}
        </div>
      )}
      {named.length > 0 && (
        <>
          <div className="mt-4 eyebrow">Named objects and what the camera sees</div>
          <ul className="mt-2 flex flex-col gap-1.5">
            {named.map(([tag, o]) => (
              <li key={tag} className="flex items-center gap-3 text-[13.5px]">
                <span className="w-10 font-mono text-cyan">{tag}</span>
                <span className="w-24 truncate text-fg-muted">{o.class}</span>
                <div className="flex-1"><div className="h-1.5 rounded-full bg-white/[0.06]"><div className={cx("h-full rounded-full", o.visibility < 0.02 ? "bg-bad" : o.visibility < 0.5 ? "bg-warn" : "bg-ok")} style={{ width: `${Math.max(2, o.visibility * 100)}%` }} /></div></div>
                <span className="w-12 text-right tabular text-fg">{Math.round(o.visibility * 100)}%</span>
              </li>
            ))}
          </ul>
        </>
      )}
      <div className="mt-4 eyebrow">Validation checks ({checks.filter((c) => c.passed).length} of {checks.length} passed)</div>
      <div className="mt-2 max-h-[260px] overflow-y-auto pr-1">
        {groups.map((g) => (
          <div key={g} className="mb-2">
            <div className="font-mono text-[11.5px] uppercase tracking-wider text-fg-dim">{g}</div>
            <ul className="mt-1 flex flex-col gap-0.5 font-mono text-[12.5px]">
              {checks.filter((c) => c.group === g).map((c) => (
                <li key={c.name} className="flex gap-1.5 text-fg-muted"><span className={c.passed ? "text-ok" : "text-bad"}>{c.passed ? "✓" : "✕"}</span><span className="truncate" title={c.detail}>{c.name.replace(`${g}.`, "")}</span></li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </Panel>
  );
}

/** What the simulator knows about the objects a rejected question concerns, against what the image shows of them. */
function KnowsVsShows({ uids, label }: { uids: string[]; label: (uid: string) => ViewPayload["objects"][number] | undefined }) {
  if (!uids.length) return null;
  return (
    <div className="mt-4 grid grid-cols-2 gap-2 text-[13px]">
      <div className="rounded-lg border border-line bg-black/20 p-3">
        <div className="eyebrow mb-1.5">The simulator knows</div>
        {uids.map((u) => { const o = label(u); return o && <div key={u} className="text-fg-muted"><span className="font-mono text-cyan">{o.label}</span> {o.cls}, {o.size.map((v) => v.toFixed(2)).join("×")} m</div>; })}
      </div>
      <div className="rounded-lg border border-line bg-black/20 p-3">
        <div className="eyebrow mb-1.5">The image shows</div>
        {uids.map((u) => { const o = label(u); return o && <div key={u} className="text-fg-muted"><span className="font-mono text-cyan">{o.label}</span> <span className={(o.visibility ?? 1) < 0.02 ? "text-bad" : (o.visibility ?? 1) < 0.5 ? "text-warn" : "text-fg"}>{Math.round((o.visibility ?? 1) * 100)}% visible</span>, {o.pixels_visible ?? 0} px</div>; })}
      </div>
    </div>
  );
}
