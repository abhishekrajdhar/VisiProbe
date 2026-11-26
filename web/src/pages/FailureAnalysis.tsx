import { useEffect, useMemo, useState } from "react";
import { GroupedBars, HBars } from "../components/charts";
import { CellView, ChartTable, Details, fint, fpct, fciNum, fsigned, isNum, LoadGate, Mono, PanelImage, ResultsBanner, RunTag,
  SelectionGate, SourceLine, Table, Tabs, useResults } from "../components/results/common";
import { cellRows, HeatTable, runSeries } from "../components/results/charts";
import { Badge, Button, Empty, Loading, Note, PageHeader, Panel, Select, Stat, Unavailable } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { CATEGORY_LABELS, CATEGORY_ORDER, DIFFICULTY_ORDER, EVIDENCE_LABELS, FAILURE_LABELS, OUTCOME_LABELS, runLabel } from "../lib/labels";
import { api, type LeaderboardRow, type ResultsSummary } from "../services/api";

type M = Record<string, any>;
type Tab = "classes" | "gallery" | "incorrect" | "variation" | "confusion";

export default function FailureAnalysis() {
  const { sel, res } = useResults();
  const fl = useApi<Record<string, M | null>>(sel.resultsId ? () => api.failures(sel.resultsId!) : null, [sel.resultsId]);
  return (
    <div>
      <PageHeader eyebrow="Results · failures" title="Failure Analysis">
        Which kinds of question each run gets wrong, the stored failure gallery with the model's own stated evidence, every incorrect
        prediction, and how accuracy moves under controlled variation of the scene.
      </PageHeader>
      <SelectionGate sel={sel}>
        <LoadGate l={res} what="These results">
          {(d) => <Body d={d} failures={fl} datasetId={sel.datasetId!} datasetPath={sel.dataset?.path ?? null} />}
        </LoadGate>
      </SelectionGate>
    </div>
  );
}

function Body({ d, failures, datasetId, datasetPath }: { d: ResultsSummary; failures: { data: Record<string, M | null> | null; error: string | null; loading: boolean }; datasetId: string; datasetPath: string | null }) {
  const board: LeaderboardRow[] = d.summary?.leaderboard ?? [];
  const fdata = failures.data ?? {};
  const runs = useMemo(() => {
    const ids = [...board.map((r) => r.run_id), ...Object.keys(fdata).filter((k) => !board.some((r) => r.run_id === k))];
    return ids.map((id) => {
      const row = board.find((r) => r.run_id === id);
      return { run: id, simulated: row ? row.simulated : !!fdata[id]?.simulated, blind: row?.blind, split: row?.task_split as string | undefined };
    });
  }, [board, fdata]);
  const preferred = runs.find((r) => !r.simulated && !r.blind && fdata[r.run]) ?? runs.find((r) => !r.simulated) ?? runs[0];
  const [run, setRun] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("classes");
  useEffect(() => { setRun(null); }, [d.id]);
  const current = runs.find((r) => r.run === run) ?? preferred;

  if (!current) return <><ResultsBanner data={d} /><Empty>No runs in these results yet.</Empty></>;
  const m: M = d.metrics?.[current.run] ?? {};
  const fidx = fdata[current.run] ?? null;
  const outcomes = (m.outcomes ?? {}) as Record<string, number>;

  return (
    <div className="flex flex-col gap-5">
      <ResultsBanner data={d} />
      <Panel>
        <div className="flex flex-wrap items-end gap-4">
          <Select label="Run" value={current.run} onChange={(e) => setRun(e.target.value)} className="w-full sm:w-auto sm:min-w-[260px]">
            {runs.map((r) => <option key={r.run} value={r.run}>{runLabel(r.run)}{r.simulated && !/^SIMULATED/i.test(r.run) ? " (simulated)" : ""}</option>)}
          </Select>
          <RunTag run={current.run} simulated={current.simulated} blind={current.blind} split={current.split} />
        </div>
        <div className="mt-5 grid grid-cols-2 gap-5 md:grid-cols-5">
          <Stat value={fint(fidx?.scored ?? m.n_scored)} label="Scored replies" sub={isNum(m.n_tasks) ? `of ${m.n_tasks} sent` : undefined} />
          <Stat value={fint(fidx?.incorrect)} label="Incorrect" sub={isNum(fidx?.incorrect) && isNum(fidx?.scored) && fidx!.scored > 0 ? fpct(fidx!.incorrect / fidx!.scored) : fidx ? "from the failure index" : "no failure index stored"} tone="bad" />
          <Stat value={fint(outcomes.hallucinated_answer ?? 0)} label="Answered when it should abstain" tone="amber" sub={m.outcomes ? undefined : "outcomes not stored"} />
          <Stat value={fint(outcomes.over_abstain ?? 0)} label="Abstained needlessly" tone="violet" sub={m.outcomes ? undefined : "outcomes not stored"} />
          <Stat value={fint(outcomes.invalid ?? 0)} label="Unparseable replies" tone="cyan" sub={m.outcomes ? undefined : "outcomes not stored"} />
        </div>
        {current.simulated && <div className="mt-4"><Note tone="warn">This run is simulated: a mock model reading the answer key. Its failures test the pipeline; they say nothing about any model.</Note></div>}
      </Panel>

      <div>
        <Tabs label="Failure analysis sections" value={tab} onChange={setTab} tabs={[
          { id: "classes", label: "Failure classes" }, { id: "gallery", label: "Gallery" }, { id: "incorrect", label: "Incorrect predictions" },
          { id: "variation", label: "Controlled variation" }, { id: "confusion", label: "Expected vs outcome" },
        ]} />
        <div role="tabpanel">
          {tab === "classes" && <Classes fidx={fidx} failures={failures} run={current.run} />}
          {tab === "gallery" && <Gallery fidx={fidx} failures={failures} datasetPath={datasetPath} />}
          {tab === "incorrect" && <Incorrect resultsId={d.id} run={current.run} datasetId={datasetId} />}
          {tab === "variation" && <Variation d={d} board={board} />}
          {tab === "confusion" && <Confusion m={m} run={current.run} />}
        </div>
      </div>
      <SourceLine paths={[d.path ? `${d.path}/failures/${current.run}/index.json` : null, d.path ? `${d.path}/metrics/${current.run}.json` : null]} />
    </div>
  );
}

function FailState({ failures }: { failures: { error: string | null; loading: boolean } }) {
  if (failures.error) return <Unavailable error={failures.error} what="The failure index" />;
  if (failures.loading) return <Loading label="Loading the failure index" />;
  return <Empty>No failure classification is stored for this run. <Mono>visiprobe failures</Mono> (or <Mono>visiprobe report</Mono>) classifies failures and builds the gallery.</Empty>;
}

function Classes({ fidx, failures, run }: { fidx: M | null; failures: { error: string | null; loading: boolean }; run: string }) {
  if (!fidx) return <FailState failures={failures} />;
  const counts = (fidx.counts ?? {}) as Record<string, number>;
  const labels = (fidx.labels ?? {}) as Record<string, string>;
  const share = (fidx.share_of_incorrect ?? {}) as Record<string, number>;
  const keys = Object.keys(counts);
  const bars = keys.filter((k) => counts[k] > 0).map((k) => ({ label: labels[k] ?? FAILURE_LABELS[k] ?? k, value: counts[k] }));
  return (
    <Panel eyebrow="Taxonomy" title={`${runLabel(run)}: ${fint(fidx.incorrect)} incorrect of ${fint(fidx.scored)} scored replies`}>
      {fidx.note && <div className="mb-4"><Note>{String(fidx.note)}</Note></div>}
      <ChartTable label="Failure classes"
        chart={bars.length ? <HBars data={bars} caption="Count of incorrect replies per class; classes with no case are omitted from the chart and listed in the table." /> : <Empty>No incorrect reply in this run.</Empty>}
        table={<Table rows={keys} rowKey={(k) => k} cols={[
          { key: "cls", label: "Class", render: (k) => labels[k] ?? FAILURE_LABELS[k] ?? k },
          { key: "n", label: "Count", num: true, render: (k) => fint(counts[k]) },
          { key: "s", label: "Share of incorrect", num: true, render: (k) => fpct(share[k]) },
        ]} />} />
    </Panel>
  );
}

function Gallery({ fidx, failures, datasetPath }: { fidx: M | null; failures: { error: string | null; loading: boolean }; datasetPath: string | null }) {
  const gallery = ((fidx?.gallery ?? []) as M[]);
  const labels = (fidx?.labels ?? {}) as Record<string, string>;
  const classes = [...new Set(gallery.map((g) => g.class as string))];
  const [cls, setCls] = useState<string>("all");
  const [shown, setShown] = useState(6);
  useEffect(() => { setShown(6); }, [cls, fidx]);
  if (!fidx) return <FailState failures={failures} />;
  if (!gallery.length) return <Empty>The failure index of this run has no gallery entries.</Empty>;
  const items = gallery.filter((g) => cls === "all" || g.class === cls);
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <Select label="Failure class" value={cls} onChange={(e) => setCls(e.target.value)}>
          <option value="all">All classes ({gallery.length})</option>
          {classes.map((c) => <option key={c} value={c}>{labels[c] ?? FAILURE_LABELS[c] ?? c} ({gallery.filter((g) => g.class === c).length})</option>)}
        </Select>
        <p className="pb-2 text-[13px] text-fg-dim">The gallery holds stored examples per class, not every failure; the full list is under Incorrect predictions.</p>
      </div>
      {items.slice(0, shown).map((g) => (
        <article key={`${g.class}:${g.task_id}`} className="panel grid grid-cols-1 gap-4 p-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <PanelImage path={g.panel ?? (datasetPath && g.image_path ? `${datasetPath}/${g.image_path}` : null)} alt={`Task ${g.task_id}: ${g.question}`} />
          <div className="flex min-w-0 flex-col gap-2 text-[13.5px]">
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge tone="bad">{labels[g.class] ?? FAILURE_LABELS[g.class] ?? g.class}</Badge>
              <Badge>{CATEGORY_LABELS[g.category] ?? g.category}</Badge>
              <Badge>{g.difficulty}</Badge>
              {g.evidence_condition && <Badge tone="info">{EVIDENCE_LABELS[g.evidence_condition] ?? g.evidence_condition}</Badge>}
              <Mono>{g.task_id} · {g.template}</Mono>
            </div>
            <p className="display text-[15px] font-medium leading-snug text-fg">{g.question}</p>
            <Options options={g.options} reference={g.reference_answer} answer={g.model_answer} />
            <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
              <span className="text-fg-dim">Model</span><span className="text-bad">{String(g.model_answer ?? "n/a")} <span className="text-fg-dim">(stated confidence {isNum(g.confidence) ? g.confidence : "n/a"})</span></span>
              <span className="text-fg-dim">Reference</span><span className="text-ok">{String(g.reference_answer ?? "n/a")}</span>
            </div>
            <div><div className="eyebrow mb-0.5">Why the reference is right (ground truth)</div><p className="text-fg-muted">{g.ground_truth_explanation ?? "n/a"}</p></div>
            <div><div className="eyebrow mb-0.5">Model's stated evidence</div><p className="text-fg-muted">{g.model_reasoning_summary || <span className="text-fg-dim">none given</span>}</p></div>
          </div>
        </article>
      ))}
      {items.length > shown && <div><Button variant="ghost" onClick={() => setShown((s) => s + 6)}>Show more ({items.length - shown} left)</Button></div>}
    </div>
  );
}

function Options({ options, reference, answer }: { options?: string[]; reference?: string; answer?: string | null }) {
  if (!options?.length) return null;
  return (
    <ol className="flex flex-wrap gap-1.5" aria-label="Options">
      {options.map((o, i) => (
        <li key={o} className={`rounded-md px-2 py-0.5 text-[13px] ring-1 ring-inset ${o === reference ? "text-ok ring-ok/40" : o === answer ? "text-bad ring-bad/40" : "text-fg-muted ring-line"}`}>
          {i + 1}. {o}{o === reference ? " (reference)" : o === answer ? " (model)" : ""}
        </li>
      ))}
    </ol>
  );
}

function Incorrect({ resultsId, run, datasetId }: { resultsId: string; run: string; datasetId: string }) {
  const preds = useApi(() => api.predictions(resultsId, run, { correct: "false", limit: 1000 }), [resultsId, run]);
  const [cat, setCat] = useState("all");
  const [out, setOut] = useState("all");
  const [dif, setDif] = useState("all");
  const [shown, setShown] = useState(50);
  const [pick, setPick] = useState<string | null>(null);
  useEffect(() => { setPick(null); setShown(50); }, [run, cat, out, dif]);
  if (preds.error) return <Unavailable error={preds.error} what="The predictions of this run" />;
  if (!preds.data) return <Loading label="Loading incorrect predictions" />;
  const all = preds.data.items;
  const noReply = all.filter((p) => p.outcome === "no_response");
  const wrong = all.filter((p) => p.outcome !== "no_response");
  const outs = [...new Set(wrong.map((p) => p.outcome as string))];
  const sel = wrong.filter((p) => (cat === "all" || p.category === cat) && (out === "all" || p.outcome === out) && (dif === "all" || p.difficulty === dif));
  const picked = sel.find((p) => p.task_id === pick) ?? null;
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <Select label="Capability" value={cat} onChange={(e) => setCat(e.target.value)}>
          <option value="all">All</option>
          {CATEGORY_ORDER.map((c) => <option key={c} value={c}>{CATEGORY_LABELS[c]}</option>)}
        </Select>
        <Select label="Failure type" value={out} onChange={(e) => setOut(e.target.value)}>
          <option value="all">All</option>
          {outs.map((o) => <option key={o} value={o}>{OUTCOME_LABELS[o] ?? o}</option>)}
        </Select>
        <Select label="Difficulty" value={dif} onChange={(e) => setDif(e.target.value)}>
          <option value="all">All</option>
          {DIFFICULTY_ORDER.map((x) => <option key={x} value={x}>{x}</option>)}
        </Select>
        <p className="pb-2 text-[13px] text-fg-muted tabular">{sel.length} of {wrong.length} incorrect predictions match{noReply.length ? `; ${noReply.length} failed calls without a scored reply are not counted as wrong` : ""}.</p>
      </div>
      {preds.data.total > all.length && <Note tone="warn">The API returned the first {all.length} of {preds.data.total} incorrect predictions; filters apply to those.</Note>}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Table rows={sel.slice(0, shown)} rowKey={(p) => p.task_id} selected={pick} onRowClick={(p) => setPick(p.task_id)} dense maxHeight={620}
          empty="No incorrect prediction matches these filters." cols={[
            { key: "task", label: "Task", render: (p) => <Mono>{p.task_id}</Mono> },
            { key: "tpl", label: "Template", render: (p) => p.template },
            { key: "cat", label: "Capability", render: (p) => CATEGORY_LABELS[p.category] ?? p.category },
            { key: "dif", label: "Difficulty", render: (p) => p.difficulty },
            { key: "out", label: "Outcome", render: (p) => <Badge tone={p.outcome === "hallucinated_answer" ? "amber" : p.outcome === "over_abstain" ? "violet" : "bad"}>{OUTCOME_LABELS[p.outcome] ?? p.outcome}</Badge> },
            { key: "ans", label: "Model", render: (p) => (p.abstain ? <span className="text-fg-dim">abstained</span> : String(p.answer ?? `unparsed (${p.answer_raw ?? "no reply"})`)) },
            { key: "ref", label: "Reference", render: (p) => String(p.reference_answer ?? "n/a") },
            { key: "conf", label: "Confidence", num: true, render: (p) => (isNum(p.confidence) ? p.confidence : "n/a") },
          ]} />
        <div>{picked ? <PredictionDetail p={picked} datasetId={datasetId} /> : <Empty>Select a row (click, or Enter) to see the task image, question and the model's stated evidence.</Empty>}</div>
      </div>
      {sel.length > shown && <div><Button variant="ghost" onClick={() => setShown((s) => s + 50)}>Show 50 more ({sel.length - shown} left)</Button></div>}
    </div>
  );
}

function PredictionDetail({ p, datasetId }: { p: M; datasetId: string }) {
  const t = useApi(() => api.task(datasetId, p.task_id), [datasetId, p.task_id]);
  return (
    <Panel eyebrow={`${p.task_id} · ${p.template}`} title={OUTCOME_LABELS[p.outcome] ?? p.outcome}>
      {t.error ? <Unavailable error={t.error} what="This task" /> : !t.data ? <Loading label="Loading the task" /> : (
        <div className="flex flex-col gap-3 text-[13.5px]">
          <PanelImage path={t.data.image} alt={`Task image for ${p.task_id}`} />
          <p className="display text-[15px] font-medium leading-snug text-fg">{t.data.task.question}</p>
          <Options options={t.data.task.options} reference={t.data.task.reference_answer} answer={p.abstain ? null : p.answer} />
        </div>
      )}
      <div className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[13.5px]">
        <span className="text-fg-dim">Model</span><span className="text-bad">{p.abstain ? "abstained" : String(p.answer ?? `unparsed (${p.answer_raw ?? "no reply"})`)} <span className="text-fg-dim">(stated confidence {isNum(p.confidence) ? p.confidence : "n/a"})</span></span>
        <span className="text-fg-dim">Reference</span><span className="text-ok">{String(p.reference_answer ?? "n/a")}</span>
        <span className="text-fg-dim">Evidence</span><span>{EVIDENCE_LABELS[p.evidence_condition] ?? p.evidence_condition ?? "n/a"} · least-visible evidence object {fpct(p.min_visibility, 0)} visible · {fint(p.scene_object_count)} objects in scene</span>
        <span className="text-fg-dim">Parse</span><span>{p.parse_status ?? "n/a"}{p.error ? ` · error: ${p.error}` : ""}</span>
      </div>
      <div className="mt-3"><div className="eyebrow mb-0.5">Model's stated evidence</div><p className="text-[13.5px] text-fg-muted">{p.reasoning_summary || <span className="text-fg-dim">none given</span>}</p></div>
    </Panel>
  );
}

const VIS = (m: M) => m.occlusion_sensitivity?.accuracy_by_min_evidence_visibility ?? {};
const OBJ = (m: M) => m.scene_complexity?.accuracy_by_object_count ?? {};

function Variation({ d, board }: { d: ResultsSummary; board: LeaderboardRow[] }) {
  const scored = board.filter((r) => d.metrics?.[r.run_id]);
  const mm = (run: string): M => d.metrics?.[run] ?? {};
  const series = runSeries(scored.map((r) => ({ run: r.run_id, simulated: r.simulated, blind: r.blind })));
  const keysOf = (f: (m: M) => Record<string, any>) => { const ks: string[] = []; scored.forEach((r) => Object.keys(f(mm(r.run_id))).forEach((k) => { if (!ks.includes(k)) ks.push(k); })); return ks; };
  const visKeys = keysOf(VIS);
  const objKeys = keysOf(OBJ);
  const viewKeys = keysOf((m) => m.camera_variation?.accuracy_by_view ?? {}).sort();
  const cam = [
    { key: "consistently_correct", label: "Correct from every camera" }, { key: "consistently_wrong", label: "Wrong from every camera" }, { key: "viewpoint_dependent", label: "Depends on the camera" },
  ];
  const abl = [
    { key: "base", label: "Evidence visible: correct", get: (m: M) => m.occlusion_sensitivity?.controlled_ablation?.baseline_view?.correct },
    { key: "part", label: "Partly hidden: still correct", get: (m: M) => m.occlusion_sensitivity?.controlled_ablation?.ablation_partial?.correct },
    { key: "abst", label: "Fully hidden: abstained", get: (m: M) => m.occlusion_sensitivity?.paired_evidence_removal?.abstained_after_removal },
    { key: "rep", label: "Fully hidden: repeated old answer", get: (m: M) => m.occlusion_sensitivity?.paired_evidence_removal?.repeated_same_answer_after_removal },
  ];
  if (!scored.length) return <Empty>No metrics stored for these runs.</Empty>;
  const runCol = { key: "run", label: "Run", render: (r: LeaderboardRow) => <RunTag run={r.run_id} simulated={r.simulated} blind={r.blind} compact /> };
  return (
    <div className="flex flex-col gap-5">
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <Panel eyebrow="Experiment 1" title="Occlusion sensitivity">
          <ChartTable label="Accuracy by visibility of the least-visible evidence object"
            chart={<GroupedBars data={cellRows(visKeys.map((k) => ({ key: k, label: k.replace("-", " to ") })), series, (run, k) => VIS(mm(run))[k])} series={series} errorBars
              caption="Accuracy by the visible fraction of the least-visible evidence object (answerable tasks)." />}
            table={<Table rows={scored} rowKey={(r) => r.run_id} cols={[runCol,
              ...visKeys.map((k) => ({ key: k, label: `visible ${k}`, num: true, render: (r: LeaderboardRow) => <CellView c={VIS(mm(r.run_id))[k]} /> })),
              { key: "slope", label: "Slope per unit visibility", num: true, render: (r: LeaderboardRow) => <>{fsigned(mm(r.run_id).occlusion_sensitivity?.accuracy_slope_per_unit_visibility, 3)} <span className="text-[12px] text-fg-dim">{fciNum(mm(r.run_id).occlusion_sensitivity?.slope_ci95_cluster_bootstrap)}</span></> },
            ]} />} />
        </Panel>
        <Panel eyebrow="Experiment 2" title="Scene complexity">
          <ChartTable label="Accuracy by number of objects in the scene"
            chart={<GroupedBars data={cellRows(objKeys.map((k) => ({ key: k, label: `${k} objects` })), series, (run, k) => OBJ(mm(run))[k])} series={series} errorBars caption="Accuracy by the number of objects in the scene." />}
            table={<Table rows={scored} rowKey={(r) => r.run_id} cols={[runCol, ...objKeys.map((k) => ({ key: k, label: `${k} objects`, num: true, render: (r: LeaderboardRow) => <CellView c={OBJ(mm(r.run_id))[k]} /> }))]} />} />
        </Panel>
        <Panel eyebrow="Experiment 3" title="Same question, different cameras">
          <ChartTable label="Consistency across camera views"
            chart={scored.some((r) => mm(r.run_id).camera_variation?.question_groups_with_2plus_views)
              ? <GroupedBars data={cellRows(cam, series, (run, k) => mm(run).camera_variation?.[k])} series={series} errorBars
                caption={String(mm(scored[0].run_id).camera_variation?.definition ?? "")} />
              : <Empty>Nothing to plot: {String(mm(scored[0].run_id).camera_variation?.definition ?? "this measure")}. Accuracy per camera view is in the table.</Empty>}
            table={<Table rows={scored} rowKey={(r) => r.run_id} cols={[runCol,
              { key: "g", label: "Question groups with 2+ views", num: true, render: (r: LeaderboardRow) => fint(mm(r.run_id).camera_variation?.question_groups_with_2plus_views) },
              ...cam.map((c) => ({ key: c.key, label: c.label, num: true, render: (r: LeaderboardRow) => <CellView c={mm(r.run_id).camera_variation?.[c.key]} /> })),
              ...viewKeys.map((v) => ({ key: `v:${v}`, label: `camera ${v}`, num: true, render: (r: LeaderboardRow) => <CellView c={mm(r.run_id).camera_variation?.accuracy_by_view?.[v]} /> })),
            ]} />} />
          {scored.every((r) => !mm(r.run_id).camera_variation?.question_groups_with_2plus_views) && <p className="mt-2 text-[13px] text-fg-dim">No question in these results was asked from two or more camera views, so the three shares are n/a.</p>}
        </Panel>
        <Panel eyebrow="Experiment 4" title="A screen hides the decisive object">
          <ChartTable label="Evidence removal"
            chart={<GroupedBars data={cellRows(abl, series, (run, k) => abl.find((a) => a.key === k)!.get(mm(run)))} series={series} errorBars
              caption={String(mm(scored[0].run_id).occlusion_sensitivity?.paired_evidence_removal?.definition ?? "")} />}
            table={<Table rows={scored} rowKey={(r) => r.run_id} cols={[runCol,
              ...abl.map((a) => ({ key: a.key, label: a.label, num: true, render: (r: LeaderboardRow) => <CellView c={a.get(mm(r.run_id))} /> })),
              { key: "pairs", label: "Pairs", num: true, render: (r: LeaderboardRow) => fint(mm(r.run_id).occlusion_sensitivity?.paired_evidence_removal?.pairs) },
            ]} />} />
        </Panel>
      </div>
    </div>
  );
}

const OUTS = ["correct_answer", "wrong_answer", "over_abstain", "invalid", "correct_abstain", "hallucinated_answer"];

function Confusion({ m, run }: { m: M; run: string }) {
  const ebo = m.confusion?.expected_behavior_vs_outcome as Record<string, Record<string, number>> | undefined;
  const obc = m.confusion?.outcome_by_category as Record<string, Record<string, number>> | undefined;
  const yn = m.confusion?.yes_no_reference_vs_prediction as Record<string, Record<string, number>> | undefined;
  if (!ebo) return <Empty>No confusion counts are stored for {runLabel(run)}.</Empty>;
  const outCols = OUTS.map((o) => ({ key: o, label: OUTCOME_LABELS[o] ?? o }));
  const cnt = (tbl: Record<string, Record<string, number>> | undefined, r: string, c: string) => (tbl && tbl[r] ? tbl[r][c] ?? 0 : null);
  const ynCols = [...new Set(Object.values(yn ?? {}).flatMap((x) => Object.keys(x)))];
  return (
    <div className="flex flex-col gap-5">
      <Panel eyebrow={runLabel(run)} title="Expected behaviour versus outcome">
        <HeatTable rowHead="Expected" rows={[{ key: "answer", label: "should answer" }, { key: "abstain", label: "should abstain" }]} cols={outCols}
          get={(r, c) => cnt(ebo, r, c)} caption="Counts of scored replies. A count absent from the stored matrix is zero." />
      </Panel>
      {obc && (
        <Panel eyebrow={runLabel(run)} title="Outcome by capability">
          <HeatTable rowHead="Capability" rows={CATEGORY_ORDER.filter((c) => obc[c]).map((c) => ({ key: c, label: CATEGORY_LABELS[c] }))} cols={outCols} get={(r, c) => cnt(obc, r, c)} />
        </Panel>
      )}
      {yn && Object.keys(yn).length > 0 && (
        <Panel eyebrow={runLabel(run)} title="Yes/no questions: reference versus reply">
          <HeatTable rowHead="Reference" rows={Object.keys(yn).map((k) => ({ key: k, label: `reference ${k}` }))} cols={ynCols.map((c) => ({ key: c, label: `replied ${c}` }))} get={(r, c) => cnt(yn, r, c)} />
        </Panel>
      )}
      <Details summary="By template (answer accuracy)">
        <Table dense rows={Object.entries((m.by_template ?? {}) as Record<string, M>)} rowKey={([k]) => k} cols={[
          { key: "t", label: "Template", render: ([k]) => k },
          { key: "v", label: "Accuracy", num: true, render: ([, v]) => <CellView c={v} showK /> },
        ]} empty="Not stored." caption="Answer accuracy per question template, with k of n correct." />
      </Details>
    </div>
  );
}
