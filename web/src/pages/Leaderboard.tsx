import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { GroupedBars } from "../components/charts";
import { ChartTable, CellView, Details, fciNum, fciPts, fint, fnum, fpct, fpts, fsigned, H, isNum, Json, LoadGate, Mono, pval,
  ResultsBanner, RunTag, SelectionGate, SourceLine, Table, useResults, YesNo, type Col } from "../components/results/common";
import { cellRows, Curves, runSeries, type RunSeries } from "../components/results/charts";
import { Badge, Note, PageHeader, Panel, Segmented, Stat, StatusBadge } from "../components/ui";
import { CATEGORY_LABELS, CATEGORY_ORDER, DIFFICULTY_ORDER, runLabel } from "../lib/labels";
import type { LeaderboardRow, ResultsSummary } from "../services/api";

type M = Record<string, any>;

export default function Leaderboard() {
  const { sel, res } = useResults();
  return (
    <div>
      <PageHeader eyebrow="Results · leaderboard" title="Leaderboard">
        Every run in the selected results folder, scored on the dataset it was made on. Brackets are 95% intervals (Wilson unless
        stated); <Badge tone="warn">n&lt;30</Badge> marks cells too small to interpret. Image-withheld runs are a language-prior control, not a model result on the benchmark.
      </PageHeader>
      <SelectionGate sel={sel}>
        <LoadGate l={res} what="These results">{(d) => <Body d={d} />}</LoadGate>
      </SelectionGate>
    </div>
  );
}

function Body({ d }: { d: ResultsSummary }) {
  const board: LeaderboardRow[] = d.summary?.leaderboard ?? [];
  const metrics = d.metrics ?? {};
  const scored = board.filter((r) => metrics[r.run_id]);
  const series = useMemo(() => runSeries(scored.map((r) => ({ run: r.run_id, simulated: r.simulated, blind: r.blind }))), [scored]);
  const m = (run: string): M => metrics[run] ?? {};

  if (!board.length)
    return (
      <>
        <ResultsBanner data={d} />
        <Note>No scored run in this results folder yet ({d.label}). Start one on the <Link className="text-cyan hover:underline" to="/evaluation">Evaluation</Link> page.</Note>
      </>
    );

  const nReal = board.filter((r) => !r.simulated && !r.blind).length;
  const nSim = board.filter((r) => r.simulated).length;
  const nBlind = board.filter((r) => r.blind).length;

  return (
    <div className="flex flex-col gap-5">
      <ResultsBanner data={d} />
      <div className="panel grid grid-cols-2 gap-5 p-5 md:grid-cols-4">
        <Stat value={board.length} label="Runs in this folder" sub={d.label} />
        <Stat value={nReal} label="Real model runs, image shown" tone="violet" />
        <Stat value={nBlind} label="Image-withheld controls" sub="language-prior control" tone="amber" />
        <Stat value={nSim} label="Simulated runs" sub="pipeline checks, not model results" tone={nSim ? "bad" : "cyan"} />
      </div>

      <RunsTable board={board} m={m} />
      <Primary d={d} board={board} />
      <RecognitionVsReasoning scored={scored} series={series} m={m} />

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <ByCategory scored={scored} series={series} m={m} />
        <ByDifficulty scored={scored} series={series} m={m} />
      </div>
      <Uncertainty scored={scored} series={series} m={m} />
      <Calibration scored={scored} series={series} m={m} />
      <ImageVsBlind d={d} />
      <Comparisons d={d} />
      <RunConfig d={d} />
      <SourceLine paths={[d.path ? `${d.path}/metrics/summary.json` : null]} />
    </div>
  );
}

function RunsTable({ board, m }: { board: LeaderboardRow[]; m: (r: string) => M }) {
  const cols: Col<LeaderboardRow>[] = [
    { key: "run", label: "Run", render: (r) => <RunTag run={r.run_id} simulated={r.simulated} blind={r.blind} split={r.task_split as string | undefined} /> },
    { key: "status", label: "Status", render: (r) => (r.status ? <StatusBadge status={r.status} /> : <Badge tone="muted">not recorded</Badge>) },
    { key: "scored", label: "Scored / sent", num: true, render: (r) => `${fint(r.n_scored ?? m(r.run_id).n_scored)} / ${fint((r.n_tasks as number | undefined) ?? m(r.run_id).n_tasks)}` },
    {
      key: "failed", label: "Failed calls", render: (r) => {
        const f = (r.failures as Record<string, number> | undefined) ?? m(r.run_id).failures;
        if (f && Object.keys(f).length) return <span className="text-[13px] text-bad">{Object.entries(f).map(([k, v]) => `${k}: ${v}`).join(", ")}</span>;
        const nr = (r.n_no_response as number | undefined) ?? m(r.run_id).n_no_response;
        return isNum(nr) && nr > 0 ? <span className="text-bad">{nr} without reply</span> : f ? <span className="text-fg-dim">none</span> : <span className="text-fg-dim">{isNum(nr) ? "none" : "n/a"}</span>;
      },
    },
    { key: "overall", label: "Overall", num: true, title: "Correct answer on answerable tasks or abstention on unobservable tasks, over scored replies", render: (r) => <CellView c={m(r.run_id).overall} /> },
    { key: "strict", label: "Strict overall", num: true, title: "Failed calls counted as wrong", render: (r) => <CellView c={m(r.run_id).strict_overall} /> },
    { key: "answer", label: "Answer accuracy", num: true, render: (r) => <CellView c={m(r.run_id).answer_accuracy} /> },
    { key: "reasoning", label: "Reasoning", num: true, render: (r) => <CellView c={m(r.run_id).reasoning_accuracy} /> },
    { key: "recognition", label: "Recognition control", num: true, render: (r) => <CellView c={m(r.run_id).recognition_control_accuracy} /> },
    { key: "abst", label: "Abstention recall", num: true, render: (r) => <CellView c={m(r.run_id).abstention?.recall} /> },
    { key: "halluc", label: "Answers when it should abstain", num: true, render: (r) => <CellView c={m(r.run_id).abstention?.hallucination_rate_on_unobservable} /> },
    { key: "fc", label: "False-confident", num: true, title: "Wrong answers stated with confidence at or above the threshold", render: (r) => <CellView c={m(r.run_id).false_confident_answers?.rate_overall} /> },
    { key: "ece", label: "ECE", num: true, render: (r) => fnum(m(r.run_id).calibration?.ece ?? r.ece, 3) },
  ];
  const first = board.map((r) => m(r.run_id)).find((x) => x.overall);
  return (
    <Panel eyebrow="All runs" title="Run table">
      <Table cols={cols} rows={board} rowKey={(r) => r.run_id}
        caption={<>
          Overall: {first?.overall?.definition ?? "n/a"}. Strict overall: {first?.strict_overall?.definition ?? "not stored by this metrics version"}.
          False-confident: {first?.false_confident_answers?.definition ?? "n/a"}{isNum(first?.false_confident_answers?.threshold) ? ` (threshold ${first!.false_confident_answers.threshold})` : ""}.
        </>} />
    </Panel>
  );
}

function Primary({ d, board }: { d: ResultsSummary; board: LeaderboardRow[] }) {
  const pa = d.primary_analysis ?? {};
  const rows = Object.entries(pa).filter(([, v]) => v && typeof v === "object") as [string, M][];
  if (!rows.length)
    return (
      <Panel eyebrow="Pre-specified" title="Primary analysis">
        <Note>No primary analysis is stored for these results (<Mono>metrics/primary_analysis.json</Mono> is absent or empty). It is written for frozen held-out evaluations.</Note>
      </Panel>
    );
  const info = (run: string) => board.find((r) => r.run_id === run);
  const cols: Col<[string, M]>[] = [
    { key: "run", label: "Run", render: ([k]) => <RunTag run={k} simulated={!!info(k)?.simulated} blind={info(k)?.blind} split={info(k)?.task_split as string | undefined} compact /> },
    { key: "rec", label: "Recognition (corrected)", num: true, render: ([, v]) => <>{fnum(v.recognition?.chance_corrected, 3)} <span className="text-[12px] text-fg-dim">n={fint(v.n_recognition)}</span></> },
    { key: "rea", label: "Reasoning (corrected)", num: true, render: ([, v]) => <>{fnum(v.reasoning?.chance_corrected, 3)} <span className="text-[12px] text-fg-dim">n={fint(v.n_reasoning)}</span></> },
    { key: "diff", label: "Difference", num: true, render: ([, v]) => <b className="text-fg">{fsigned(v.difference, 3)}</b> },
    { key: "ci", label: "95% CI (scenes resampled)", num: true, render: ([, v]) => fciNum(v.difference_ci95) },
    { key: "above", label: "Interval above zero", render: ([, v]) => <YesNo v={v.interval_above_zero} /> },
    { key: "w", label: "Design-weighted difference", num: true, render: ([, v]) => <>{fsigned(v.design_weighted_sensitivity?.difference, 3)} <span className="text-[12px] text-fg-dim">{fciNum(v.design_weighted_sensitivity?.difference_ci95)}</span></> },
    { key: "n", label: "Scenes · failed calls excluded", num: true, render: ([, v]) => <>{fint(v.n_base_scenes)} · {fint(v.n_failed_calls_excluded)} {v.low_n && <Badge tone="warn">low n</Badge>}</> },
  ];
  return (
    <Panel eyebrow="Pre-specified" title="Primary analysis: recognition minus reasoning, chance-corrected">
      <Table cols={cols} rows={rows} rowKey={([k]) => k} />
      <div className="mt-3 flex flex-col gap-2">
        <Note><b className="text-fg">Definition as stored:</b> {String(rows[0][1].definition ?? "not stored")}.</Note>
        <Note>H1 is directional (recognition above reasoning): it is supported for a run only if the whole 95% interval lies above zero, which is the
          "interval above zero" column. The recognition control is easy by construction, so a positive difference does not by itself locate a deficit in a model.</Note>
      </div>
    </Panel>
  );
}

const RVR_CATS = [
  { key: "recognition_control", label: "Recognition control" },
  { key: "reasoning", label: "Reasoning (pooled)" },
  ...CATEGORY_ORDER.filter((c) => c !== "recognition_control").map((c) => ({ key: c, label: CATEGORY_LABELS[c] })),
];

function RecognitionVsReasoning({ scored, series, m }: { scored: LeaderboardRow[]; series: RunSeries[]; m: (r: string) => M }) {
  const noCc = scored.filter((r) => !m(r.run_id).chance_corrected).map((r) => r.run_id);
  const [mode, setMode] = useState<"cc" | "raw">(noCc.length ? "raw" : "cc");
  const cc = mode === "cc" && !noCc.length;
  const get = (run: string, cat: string) => {
    const x = m(run);
    if (cc) {
      const c = cat === "recognition_control" ? x.chance_corrected?.recognition_control : cat === "reasoning" ? x.chance_corrected?.reasoning : x.chance_corrected?.by_category?.[cat];
      return c && isNum(c.chance_corrected) ? { value: c.chance_corrected, n: c.n, low_n: c.low_n } : null;
    }
    return cat === "recognition_control" ? x.recognition_control_accuracy : cat === "reasoning" ? x.reasoning_accuracy : x.by_category?.[cat];
  };
  const data = cellRows(RVR_CATS, series, get);
  const vals = data.flatMap((r) => series.map((s) => r[s.key])).filter(isNum);
  const lo = cc ? Math.min(-0.25, Math.floor(Math.min(0, ...vals) * 4) / 4) : 0;
  const gaps = scored.flatMap((r) => Object.entries(m(r.run_id).recognition_vs_capability ?? {}).map(([cat, v]) => ({ run: r, cat, v: v as M })));
  const missing = scored.filter((r) => !m(r.run_id).recognition_vs_capability).map((r) => r.run_id);
  return (
    <Panel eyebrow="Capabilities" title="Recognition versus reasoning">
        <div className="mb-3 flex flex-wrap items-center gap-2">{<Segmented label="Scale" value={cc ? "cc" : "raw"} onChange={(v) => setMode(v)}
        options={noCc.length ? [{ value: "raw", label: "Raw accuracy" }] : [{ value: "cc", label: "Chance-corrected" }, { value: "raw", label: "Raw accuracy" }]} />}</div>
      {noCc.length > 0 && <div className="mb-3"><Note>Chance-corrected accuracy is not stored for {noCc.join(", ")} (written by an earlier version of the metrics module), so raw accuracy is shown.</Note></div>}
      <ChartTable label="Recognition versus reasoning"
        chart={<GroupedBars data={data} series={series} percent={!cc} domain={[lo, 1]} errorBars={!cc}
          caption={cc ? "Chance-corrected accuracy: 0 = guessing, 1 = perfect; capabilities offer 2 to 5 options, so raw accuracies are not on one scale." : "Raw accuracy on answerable tasks; bars: Wilson 95% interval."} />}
        table={<Table rows={RVR_CATS} rowKey={(c) => c.key} cols={[
          { key: "cat", label: "Capability", render: (c) => c.label },
          ...series.map((s) => ({ key: s.key, label: s.name, num: true, render: (c: { key: string }) => {
            const v = get(s.run, c.key);
            return cc ? (v ? <>{fsigned(v.value, 3)} <span className="text-[12px] text-fg-dim">n={fint(v.n)}</span></> : "n/a") : <CellView c={v} />;
          } })),
        ]} />} />
      <H sub="Recognition control minus each capability, same runs; intervals resample whole scenes.">Recognition minus each capability</H>
      {gaps.length ? (
        <Table rows={gaps} rowKey={(g) => `${g.run.run_id}:${g.cat}`} dense cols={[
          { key: "run", label: "Run", render: (g) => runLabel(g.run.run_id) },
          { key: "cap", label: "Capability", render: (g) => CATEGORY_LABELS[g.cat] ?? g.cat },
          { key: "d", label: "Difference", num: true, render: (g) => fpts(g.v.difference) },
          { key: "ci", label: "95% CI", num: true, render: (g) => fciPts(g.v.difference_ci95) },
          { key: "cd", label: "Chance-corrected difference", num: true, render: (g) => fsigned(g.v.chance_corrected_difference, 3) },
          { key: "cci", label: "95% CI", num: true, render: (g) => fciNum(g.v.chance_corrected_difference_ci95) },
          { key: "n", label: "n control / capability", num: true, render: (g) => <>{fint(g.v.n_control)} / {fint(g.v.n_capability)} {g.v.low_n && <Badge tone="warn">n&lt;30</Badge>}</> },
        ]} />
      ) : <Note>Not stored for any run in this folder.</Note>}
      {missing.length > 0 && gaps.length > 0 && <p className="mt-2 text-[12.5px] text-fg-dim">Not stored for {missing.join(", ")} (earlier metrics version).</p>}
    </Panel>
  );
}

function ByCategory({ scored, series, m }: { scored: LeaderboardRow[]; series: RunSeries[]; m: (r: string) => M }) {
  const cats = CATEGORY_ORDER.filter((c) => scored.some((r) => m(r.run_id).by_category?.[c])).map((c) => ({ key: c, label: CATEGORY_LABELS[c] }));
  const get = (run: string, c: string) => m(run).by_category?.[c];
  return (
    <Panel eyebrow="Capabilities" title="Answer accuracy by capability">
      <ChartTable label="Answer accuracy by capability"
        chart={<GroupedBars data={cellRows(cats, series, get)} series={series} errorBars caption="Answerable tasks; bars: Wilson 95% interval." />}
        table={<RunCatTable cats={cats} scored={scored} get={get} />} />
      <div className="mt-3"><Note>Yes/no questions list “yes” first and scales are listed in scale order in every task. A capability score that rests on such questions (geometric
        clearance most of all) can reflect a preference for an option's position; see <Link className="text-cyan hover:underline" to="/answer-order">Answer Order &amp; Integrity</Link>{" "}
        before comparing models on it.</Note></div>
    </Panel>
  );
}

function ByDifficulty({ scored, series, m }: { scored: LeaderboardRow[]; series: RunSeries[]; m: (r: string) => M }) {
  const cats = DIFFICULTY_ORDER.filter((c) => scored.some((r) => m(r.run_id).by_difficulty?.[c])).map((c) => ({ key: c, label: c }));
  const get = (run: string, c: string) => m(run).by_difficulty?.[c];
  return (
    <Panel eyebrow="Difficulty" title="Answer accuracy by difficulty">
      <ChartTable label="Answer accuracy by difficulty"
        chart={<GroupedBars data={cellRows(cats, series, get)} series={series} errorBars caption="Scene difficulty set by the generator; bars: Wilson 95% interval." />}
        table={<RunCatTable cats={cats} scored={scored} get={get} />} />
    </Panel>
  );
}

const UNC = [
  { key: "recall", label: "Abstention recall", get: (x: M) => x.abstention?.recall },
  { key: "precision", label: "Abstention precision", get: (x: M) => x.abstention?.precision },
  { key: "halluc", label: "Answers when it should abstain", get: (x: M) => x.abstention?.hallucination_rate_on_unobservable },
  { key: "over", label: "Needless abstention", get: (x: M) => x.abstention?.over_abstention_rate },
  { key: "fc", label: "Confident and wrong", get: (x: M) => x.false_confident_answers?.rate_overall },
  { key: "cov", label: "Coverage on answerable", get: (x: M) => x.coverage?.on_answerable },
];

function Uncertainty({ scored, series, m }: { scored: LeaderboardRow[]; series: RunSeries[]; m: (r: string) => M }) {
  const get = (run: string, k: string) => UNC.find((u) => u.key === k)!.get(m(run));
  const cats = UNC.filter((u) => scored.some((r) => u.get(m(r.run_id)))).map((u) => ({ key: u.key, label: u.label }));
  return (
    <Panel eyebrow="Uncertainty" title="Uncertainty behaviour">
      <ChartTable label="Uncertainty behaviour"
        chart={<GroupedBars data={cellRows(cats, series, get)} series={series} errorBars height={320}
          caption="Recall: share of unobservable tasks abstained on. Precision: share of abstentions that were warranted. Coverage is not stored by earlier metrics versions." />}
        table={<RunCatTable cats={cats} scored={scored} get={get} />} />
    </Panel>
  );
}

function RunCatTable({ cats, scored, get }: { cats: { key: string; label: string }[]; scored: LeaderboardRow[]; get: (run: string, cat: string) => any }) {
  return (
    <Table rows={scored} rowKey={(r) => r.run_id} cols={[
      { key: "run", label: "Run", render: (r) => <RunTag run={r.run_id} simulated={r.simulated} blind={r.blind} compact /> },
      ...cats.map((c) => ({ key: c.key, label: c.label, num: true, render: (r: LeaderboardRow) => <CellView c={get(r.run_id, c.key)} /> })),
    ]} />
  );
}

function Calibration({ scored, series, m }: { scored: LeaderboardRow[]; series: RunSeries[]; m: (r: string) => M }) {
  const rel = series.map((s) => ({ name: s.name, color: s.color, points: ((m(s.run).calibration?.bins ?? []) as M[]).filter((b) => isNum(b.mean_confidence) && isNum(b.accuracy)).map((b) => ({ x: b.mean_confidence, y: b.accuracy, n: b.n })) }));
  const rc = series.map((s) => ({ name: s.name, color: s.color, points: ((m(s.run).risk_coverage?.curve ?? []) as M[]).filter((c) => isNum(c.coverage) && isNum(c.risk)).map((c) => ({ x: c.coverage, y: c.risk })) }));
  return (
    <Panel eyebrow="Calibration" title="Calibration and selective prediction">
      <p className="mb-3 text-[13.5px] text-fg-muted">Stated confidence is whatever the model wrote in its JSON reply; it is measured here, not assumed to be a probability.</p>
      <Table rows={scored} rowKey={(r) => r.run_id} cols={[
        { key: "run", label: "Run", render: (r) => <RunTag run={r.run_id} simulated={r.simulated} blind={r.blind} compact /> },
        { key: "ans", label: "Answers with confidence", num: true, render: (r) => fint(m(r.run_id).calibration?.answered ?? m(r.run_id).calibration?.n) },
        { key: "ece", label: "ECE", num: true, render: (r) => fnum(m(r.run_id).calibration?.ece, 3) },
        { key: "brier", label: "Brier", num: true, render: (r) => fnum(m(r.run_id).calibration?.brier, 3) },
        { key: "mc", label: "Mean confidence", num: true, render: (r) => fnum(m(r.run_id).calibration?.mean_confidence, 3) },
        { key: "acc", label: "Accuracy when answering", num: true, render: (r) => fpct(m(r.run_id).calibration?.accuracy_when_answering) },
        { key: "aurc", label: "AURC", num: true, render: (r) => fnum(m(r.run_id).risk_coverage?.aurc, 3) },
        { key: "maxc", label: "Max coverage", num: true, render: (r) => fpct(m(r.run_id).risk_coverage?.max_coverage) },
        { key: "rmax", label: "Risk at max coverage", num: true, render: (r) => fpct(m(r.run_id).risk_coverage?.risk_at_max_coverage) },
      ]} caption="ECE: expected calibration error. AURC: area under the risk-coverage curve (lower is better). n/a: not stored by this metrics version." />
      <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div>
          <H>Reliability diagram</H>
          <ChartTable label="Reliability diagram"
            chart={<Curves series={rel.filter((s) => s.points.length)} xLabel="stated confidence" yLabel="accuracy" diagonal xPct={false} caption="Dashed: perfect calibration. Points are confidence bins." />}
            table={<Table dense maxHeight={320} rows={series.flatMap((s) => ((m(s.run).calibration?.bins ?? []) as M[]).map((b) => ({ s, b })))} rowKey={(x, i) => `${x.s.key}:${i}`}
              empty="No calibration bins stored." cols={[
                { key: "run", label: "Run", render: (x) => x.s.name },
                { key: "bin", label: "Bin", render: (x) => `${fnum(x.b.lo, 1)}–${fnum(x.b.hi, 1)}` },
                { key: "n", label: "n", num: true, render: (x) => fint(x.b.n) },
                { key: "mc", label: "Mean confidence", num: true, render: (x) => fnum(x.b.mean_confidence, 3) },
                { key: "acc", label: "Accuracy", num: true, render: (x) => fpct(x.b.accuracy) },
              ]} />} />
        </div>
        <div>
          <H>Risk–coverage (most confident answers first)</H>
          <ChartTable label="Risk-coverage curve"
            chart={<Curves series={rc.filter((s) => s.points.length)} xLabel="coverage" yLabel="risk" caption="Coverage: share of all tasks answered; risk: error rate among those answered." />}
            table={<Table dense maxHeight={320} rows={series.flatMap((s) => ((m(s.run).risk_coverage?.curve ?? []) as M[]).map((c) => ({ s, c })))} rowKey={(x, i) => `${x.s.key}:${i}`}
              empty="No risk-coverage curve stored." cols={[
                { key: "run", label: "Run", render: (x) => x.s.name },
                { key: "cov", label: "Coverage", num: true, render: (x) => fpct(x.c.coverage) },
                { key: "risk", label: "Risk", num: true, render: (x) => fpct(x.c.risk) },
                { key: "thr", label: "Confidence threshold", num: true, render: (x) => fnum(x.c.threshold, 2) },
              ]} />} />
        </div>
      </div>
    </Panel>
  );
}

function ImageVsBlind({ d }: { d: ResultsSummary }) {
  const ivb = (d.summary?.image_vs_blind ?? {}) as Record<string, Record<string, M>>;
  const rows = Object.entries(ivb).flatMap(([run, scopes]) => Object.entries(scopes ?? {}).filter(([, v]) => v && v.n_common).map(([scope, v]) => ({ run, scope, v })));
  if (!rows.length) return null;
  return (
    <Panel eyebrow="Language-prior control" title="Image present versus withheld">
      <Table dense rows={rows} rowKey={(r) => `${r.run}:${r.scope}`} cols={[
        { key: "run", label: "Model", render: (r) => runLabel(r.run) },
        { key: "scope", label: "Tasks", render: (r) => (r.scope === "all_answerable" ? "All answerable" : CATEGORY_LABELS[r.scope] ?? r.scope) },
        { key: "n", label: "n", num: true, render: (r) => fint(r.v.n_common) },
        { key: "a", label: "With image", num: true, render: (r) => fpct(r.v.accuracy_a) },
        { key: "b", label: "Image withheld", num: true, render: (r) => fpct(r.v.accuracy_b) },
        { key: "d", label: "Difference", num: true, render: (r) => fpts(r.v.difference_a_minus_b) },
        { key: "ci", label: "95% CI (scenes)", num: true, render: (r) => fciPts(r.v.difference_ci95_cluster_bootstrap) },
        { key: "p", label: "McNemar p", num: true, render: (r) => <>{pval(r.v.mcnemar_exact_p)} {r.v.low_n && <Badge tone="warn">n&lt;30</Badge>}</> },
      ]} caption={String(rows[0].v.note ?? "")} />
    </Panel>
  );
}

function Comparisons({ d }: { d: ResultsSummary }) {
  const comps = Object.entries((d.summary?.comparisons ?? {}) as Record<string, M>).filter(([, v]) => v && v.n_common);
  if (!comps.length) return null;
  return (
    <Panel eyebrow="Paired" title="Paired comparisons">
      <Table dense rows={comps} rowKey={([k]) => k} cols={[
        { key: "ab", label: "A vs B", render: ([k]) => { const [a, b] = k.split("__vs__"); return <>{runLabel(a)} <span className="text-fg-dim">vs</span> {runLabel(b ?? "")}</>; } },
        { key: "n", label: "Common tasks", num: true, render: ([, v]) => fint(v.n_common) },
        { key: "a", label: "A", num: true, render: ([, v]) => fpct(v.accuracy_a) },
        { key: "b", label: "B", num: true, render: ([, v]) => fpct(v.accuracy_b) },
        { key: "d", label: "A − B", num: true, render: ([, v]) => fpts(v.difference_a_minus_b) },
        { key: "ci", label: "95% CI (scenes)", num: true, render: ([, v]) => fciPts(v.difference_ci95_cluster_bootstrap) },
        { key: "only", label: "Only A / only B", num: true, render: ([, v]) => `${fint(v.only_a_correct)} / ${fint(v.only_b_correct)}` },
        { key: "p", label: "McNemar p", num: true, render: ([, v]) => <>{pval(v.mcnemar_exact_p)} {v.low_n && <Badge tone="warn">n&lt;30</Badge>}</> },
      ]} caption={<>Difference in overall score on the tasks both runs answered; the interval resamples whole scenes. {String(comps[0][1].note ?? "")}</>} />
    </Panel>
  );
}

function RunConfig({ d }: { d: ResultsSummary }) {
  const runs = Object.entries((d.summary?.runs as Record<string, M> | undefined) ?? d.runs ?? {});
  if (!runs.length) return null;
  return (
    <Panel eyebrow="Frozen" title="Run configuration">
        <div className="mb-3 flex flex-wrap items-center gap-2">{<Link to="/reproducibility" className="text-[13.5px] text-cyan hover:underline">Full manifests on Reproducibility</Link>}</div>
      <Table dense rows={runs} rowKey={([k]) => k} cols={[
        { key: "run", label: "Run", render: ([k, v]) => <RunTag run={k} simulated={!!v.simulated} blind={v.blind} split={v.split} compact /> },
        { key: "prov", label: "Provider · model id", render: ([, v]) => <><div>{v.provider ?? "n/a"}</div><Mono>{v.model ?? "n/a"}</Mono></> },
        { key: "ver", label: "Version reported", render: ([, v]) => <Mono>{(v.model_versions_reported ?? []).join(", ") || "n/a"}</Mono> },
        { key: "params", label: "Parameters", render: ([, v]) => (v.params ? <Details summary="show"><Json value={v.params} maxHeight={200} /></Details> : <span className="text-fg-dim">n/a</span>) },
        { key: "prompt", label: "Prompt", render: ([, v]) => `${v.prompt_version ?? "n/a"}${v.prompt_fingerprint ? ` (${v.prompt_fingerprint})` : ""}` },
        { key: "tasks", label: "Tasks", num: true, render: ([, v]) => fint(v.n_tasks) },
        { key: "fin", label: "Finished", render: ([, v]) => <span className="tabular">{v.finished ?? "n/a"}</span> },
      ]} />
    </Panel>
  );
}
