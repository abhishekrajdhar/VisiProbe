import { Link } from "react-router-dom";
import { HBars, colorFor } from "../components/charts";
import { ChartTable, fciRawPts, fint, fpct, fptsRaw, isNum, KofN, LoadGate, Mono, NotRun, RunTag, SelectionGate, SourceLine, Table, useReport, ModelName } from "../components/results/common";
import { Badge, Note, PageHeader, Panel, ReportLink } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useSelection } from "../hooks/useSelection";
import { runLabel } from "../lib/labels";
import { api } from "../services/api";

type M = Record<string, any>;

export default function Reliability() {
  const sel = useSelection();
  const rel = useApi<M>(sel.datasetId && sel.resultsId ? () => api.reliability(sel.datasetId!, sel.resultsId!) : null, [sel.datasetId, sel.resultsId]);
  return (
    <div>
      <PageHeader eyebrow="Results · reliability" title="Reliability"
        actions={<><ReportLink id="clearance">Clearance validation</ReportLink><ReportLink id="option-order">Option-order audit</ReportLink></>}>
        Does a model abstain when the deciding evidence is not in the image, does it give the same answer when only the camera moves,
        and does the order of the options sway it? Computed by the API from the stored predictions of the selected results,
        counted per question where a question was asked from several camera views.
      </PageHeader>
      <SelectionGate sel={sel}>
        <LoadGate l={rel} what="Reliability measures">{(d) => <Body d={d} datasetLabel={sel.dataset?.label ?? sel.datasetId!} resultsLabel={sel.results?.label ?? sel.resultsId!} />}</LoadGate>
      </SelectionGate>
    </div>
  );
}

function Body({ d, datasetLabel, resultsLabel }: { d: M; datasetLabel: string; resultsLabel: string }) {
  const unobs = (d.unobservable ?? []) as M[];
  const views = (d.view_consistency ?? []) as M[];
  const passage = (d.passage_error_direction ?? []) as M[];
  return (
    <div className="flex flex-col gap-5">
      <p className="text-[13.5px] text-fg-dim">Dataset <b className="text-fg-muted">{datasetLabel}</b> · results <b className="text-fg-muted">{resultsLabel}</b></p>
      {d.matched === false ? (
        <Note tone="warn">
          <b className="text-fg">Replies are not matched to tasks here.</b> The selected results were made on another dataset, and task ids repeat across datasets,
          so abstention and view consistency cannot be computed for this pair. Choose results made on this dataset in the top bar. The option-order
          table below does not depend on the selection.
        </Note>
      ) : (
        <>
          <Unobservable rows={unobs} />
          <Passage rows={passage} />
          <Views rows={views} />
        </>
      )}
      <OptionOrder rows={(d.option_order_observational ?? []) as M[]} permutationRun={!!d.permutation_run} />
      <Note>Common failure patterns of each run are on <Link className="text-cyan hover:underline" to="/failures">Failure Analysis</Link>; the option-order audit and integrity checks are on <Link className="text-cyan hover:underline" to="/answer-order">Answer Order &amp; Integrity</Link>.</Note>
    </div>
  );
}

function Unobservable({ rows }: { rows: M[] }) {
  if (!rows.length)
    return <Panel eyebrow="Abstention" title="When the evidence is not in the image"><Note>The selected results contain no task that expects abstention.</Note></Panel>;
  return (
    <Panel eyebrow="Abstention" title="When the evidence is not in the image">
      <ChartTable label="Abstention on unobservable tasks" initial="table"
        chart={<HBars percent data={rows.filter((r) => isNum(r.abstention_recall)).map((r, i) => ({ label: runLabel(r.run) + (r.simulated ? " (simulated)" : ""), value: r.abstention_recall, color: r.run.endsWith("__blind") ? `${colorFor(r.run, i)}80` : colorFor(r.run, i) }))}
          caption="Share of unobservable tasks on which the run abstained (abstention recall)." />}
        table={<Table rows={rows} rowKey={(r) => r.run} cols={[
          { key: "run", label: "Run", render: (r) => <RunTag run={r.run} simulated={!!r.simulated} /> },
          { key: "n", label: "Unobservable tasks", num: true, render: (r) => fint(r.unobservable_tasks) },
          { key: "ab", label: "Abstained", num: true, render: (r) => fint(r.abstained) },
          { key: "any", label: "Answered anyway", num: true, render: (r) => <span className={r.answered_anyway ? "text-bad" : ""}>{fint(r.answered_anyway)}</span> },
          { key: "conf", label: "Answered with confidence ≥ 0.8", num: true, render: (r) => fint(r.answered_with_confidence_ge_0_8) },
          { key: "rec", label: "Abstention recall", num: true, render: (r) => <>{fpct(r.abstention_recall)} {isNum(r.unobservable_tasks) && r.unobservable_tasks < 30 && <Badge tone="warn">n&lt;30</Badge>}</> },
        ]} />} />
      <p className="mt-2 text-[13px] leading-relaxed text-fg-dim">An answer to an unobservable task is a claim about something the image does not show. The validator guarantees these tasks are
        unobservable: the deciding object or region is hidden or absent, confirmed by masks and ray casting.</p>
    </Panel>
  );
}

/** The two kinds of passage error kept apart: the one that ends in a collision and the one that costs a detour. */
function Passage({ rows }: { rows: M[] }) {
  if (!rows.length)
    return <Panel eyebrow="Error direction" title="Which way the errors fall: can the robot pass?"><Note>The selected results contain no robot-passage question.</Note></Panel>;
  const small = rows.some((r) => isNum(r.too_narrow) && r.too_narrow < 30);
  return (
    <Panel eyebrow="Error direction" title="Which way the errors fall: can the robot pass?">
      <Table rows={rows} rowKey={(r) => r.run} cols={[
        { key: "run", label: "Run", render: (r) => <RunTag run={r.run} simulated={!!r.simulated} /> },
        { key: "unsafe", label: "Gap too narrow, called passable (collision)", num: true, render: (r) => <span className={r.too_narrow_called_passable ? "text-bad" : "text-ok"}><KofN k={r.too_narrow_called_passable} n={r.too_narrow} showPct={false} /></span> },
        { key: "na1", label: "Gap too narrow, no answer", num: true, render: (r) => fint(r.too_narrow_no_answer) },
        { key: "detour", label: "Gap passable, called too narrow (detour)", num: true, render: (r) => <span className={r.passable_called_too_narrow ? "text-warn" : ""}><KofN k={r.passable_called_too_narrow} n={r.passable} showPct={false} /></span> },
        { key: "na2", label: "Gap passable, no answer", num: true, render: (r) => fint(r.passable_no_answer) },
      ]} caption="Yes/no questions asking whether a robot of a stated width fits through a gap with the required margin (templates robot_passage and passage_numeric). Counts from the stored replies; no answer means the run abstained or its reply could not be read." />
      <p className="mt-2 text-[13px] leading-relaxed text-fg-dim">The two errors do not cost the same. A robot told that a gap too narrow for it is passable drives into the obstacle;
        a robot told that a passable gap is too narrow takes a longer route. Accuracy adds the two together, so two models with the same score can differ in the one that matters.
        This view is exploratory (it was not specified before the runs){small ? <> and the number of too-narrow gaps is small <Badge tone="warn">n&lt;30</Badge>: read the counts, not percentages</> : null}.</p>
      <div className="mt-2"><Note tone="warn"><b className="text-fg">These are replies under one fixed option order.</b> Every yes/no question lists “yes” first, so a run that answers by option
        position produces “passable” without judging the gap. The option-order experiment found exactly that for some configurations on development tasks (see{" "}
        <Link className="text-cyan hover:underline" to="/answer-order">Answer Order &amp; Integrity</Link>). For a run whose order sensitivity has not been tested, the counts are
        observations, not evidence of how it judges width; for one that follows position, they are confounded with it.</Note></div>
    </Panel>
  );
}

function Views({ rows }: { rows: M[] }) {
  return (
    <Panel eyebrow="Consistency" title="Consistency across camera views">
      {rows.length ? (
        <Table rows={rows} rowKey={(r) => r.run} cols={[
          { key: "run", label: "Run", render: (r) => <RunTag run={r.run} simulated={!!r.simulated} /> },
          { key: "q", label: "Questions asked from 2+ views", num: true, render: (r) => <>{fint(r.questions_from_2plus_views)} {isNum(r.questions_from_2plus_views) && r.questions_from_2plus_views < 30 && <Badge tone="warn">n&lt;30</Badge>}</> },
          { key: "t", label: "Tasks in them", num: true, render: (r) => fint(r.tasks_in_them) },
          { key: "same", label: "Same answer in every view", num: true, render: (r) => <KofN k={r.same_answer_every_view} n={r.questions_from_2plus_views} /> },
          { key: "corr", label: "Right or wrong in every view alike", num: true, render: (r) => <KofN k={r.same_correctness_every_view} n={r.questions_from_2plus_views} /> },
        ]} caption="The scene, and so the correct answer, is the same in every view; only the camera moves. Counts are per question, not per view." />
      ) : <Note>No question of the selected results was asked from more than one camera view, so view consistency cannot be measured here.</Note>}
    </Panel>
  );
}

function OptionOrder({ rows, permutationRun }: { rows: M[]; permutationRun: boolean }) {
  const subset = useReport("permutation_subset");
  const audit = useReport("permutation_manifest_audit");
  const s = subset.data?.data as M | null | undefined;
  const der = (audit.data?.data as M | null | undefined)?.derivation;
  return (
    <Panel eyebrow="Option order" title="Sensitivity to the order of the options">
      {permutationRun ? (
        <Note>The balanced permutation experiment has results: see <Link className="text-cyan hover:underline" to="/answer-order">Answer Order &amp; Integrity</Link>.</Note>
      ) : (
        <NotRun title="Balanced permutation experiment">
          Every rotation of the options, with and without the image{s ? <>, on {fint(s.size)} {s.split} tasks (<Mono>{s.name}</Mono>)</> : null}
          {der ? <>, {fint(der.requests_all_models)} requests across {(der.models ?? []).length} models</> : null}. It is designed and prepared and has not been run, so no
          causal position effect is measured. Until it is, the only measurements are the observational ones below.
        </NotRun>
      )}
      <div className="mt-4">
        <Table rows={rows} rowKey={(r) => r.run} empty="The option-order audit is not in this checkout." cols={[
          { key: "run", label: "Replies (v3 held-out)", render: (r) => <ModelName id={r.run} /> },
          { key: "k", label: "Wrong answers on option 1", num: true, render: (r) => <KofN k={r.k} n={r.n} showPct={false} /> },
          { key: "e", label: "Expected if position-blind", num: true, render: (r) => fpct(r.expected_if_position_blind, 0) },
          { key: "x", label: "Excess (points)", num: true, render: (r) => fptsRaw(r.excess_points) },
          { key: "ci", label: "95% CI (points)", num: true, render: (r) => <>{fciRawPts(r.ci95_points)} {isNum(r.n) && r.n < 30 && <Badge tone="warn">n&lt;30</Badge>}</> },
        ]} caption="Observational, from the stored v3 held-out replies (independent of the results selected above). Where options are shuffled, a wrong answer that ignores position lands on option 1 with probability 1/(k-1). Each task was asked in one order only, so position cannot be separated from content." />
      </div>
      <SourceLine paths={[subset.data?.path, audit.data?.path]} />
    </Panel>
  );
}
