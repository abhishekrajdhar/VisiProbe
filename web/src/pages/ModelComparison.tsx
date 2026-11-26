import { useState } from "react";
import { GroupedBars, MODEL_COLOR, SERIES } from "../components/charts";
import { ClearanceView } from "../components/results/Clearance";
import { CellInline, CellView, ChartTable, Details, fciNum, fciPts, fint, fnum, fpct, fpts, fsigned, H, isNum, Json, Mono, pval, ReportGate, SourceLine, Table, useReport, YesNo, type Col, ModelName, mn } from "../components/results/common";
import { cellRows, type RunSeries } from "../components/results/charts";
import { Badge, Note, PageHeader, Panel, RunKind, Select, Stat, Unavailable, ReportLink } from "../components/ui";
import { CATEGORY_LABELS } from "../lib/labels";

type M = Record<string, any>;

const color = (label: string, i: number) => MODEL_COLOR[label] ?? SERIES[i % SERIES.length];

export default function ModelComparison() {
  const cm = useReport("cross_model");
  const clr = useReport("clearance");
  const gal = useReport<M[]>("geometric_gallery");
  const q = useReport("quantization_clearance");
  return (
    <div className="flex flex-col gap-5">
      <PageHeader eyebrow="Results · comparison" title="Model Comparison"
        actions={<><ReportLink id="cross-model">Cross-model report</ReportLink><ReportLink id="gemma-configurations">Gemma configurations</ReportLink></>}>
        Models on the same task ids against a reference: paired statistics with intervals that resample whole scenes, then the geometric
        clearance investigation. Read from the stored cross-model report; it does not depend on the results selected in the top bar, and nothing here is computed in the browser.
      </PageHeader>
      <ReportGate r={cm} what="The cross-model comparison">{(d, rep) => <CrossModel d={d} path={rep.path} />}</ReportGate>
      <Panel eyebrow="Exploratory" title="Geometric clearance">
        <ReportGate r={clr} what="The clearance analysis">
          {(c, rep) => (
            <>
              <ClearanceView clr={c} gallery={gal.data?.present ? gal.data.data : null} colors={Object.fromEntries((c.models ?? []).map((m: string, i: number) => [m, color(m, i)]))} />
              {gal.error && <div className="mt-3"><Unavailable error={gal.error} what="The geometric gallery" /></div>}
              {gal.data && !gal.data.present && <p className="mt-3 text-[13px] text-fg-dim">No geometric gallery stored (<Mono>{gal.data.path}</Mono>).</p>}
              <SourceLine paths={[rep.path, gal.data?.present ? gal.data.path : null]} />
            </>
          )}
        </ReportGate>
      </Panel>
      <Panel eyebrow="Inference configuration" title="Gemma 3 4B: 4-bit against bf16 on the clearance items">
        <ReportGate r={q} what="The Gemma quantization clearance analysis">
          {(c, rep) => (
            <>
              <div className="mb-3"><Note>The two Gemma runs differ in weight format and in compute precision. Their comparison is an inference-configuration comparison,
                not a quantization effect (see <Mono>experiments/phase5_validation/PRECISION.md</Mono>).</Note></div>
              <ClearanceView clr={c} />
              <SourceLine paths={[rep.path]} />
            </>
          )}
        </ReportGate>
      </Panel>
    </div>
  );
}

const SUMMARY_COLS: [string, string][] = [
  ["Overall", "overall"], ["Recognition", "recognition"], ["Spatial", "spatial_reasoning"], ["Physical", "physical_reasoning"], ["Occlusion", "occlusion_reasoning"],
  ["Geometric", "geometric_reasoning"], ["Correct abstention", "correct_abstention"], ["False confident (lower is better)", "false_confident"], ["Image withheld, answerable", "image_withheld_answerable"],
];
const CAP_CATS = [
  { key: "recognition", label: "Recognition" }, { key: "spatial_reasoning", label: "Spatial" }, { key: "physical_reasoning", label: "Physical" },
  { key: "occlusion_reasoning", label: "Occlusion" }, { key: "geometric_reasoning", label: "Geometric" }, { key: "correct_abstention", label: "Abstention" },
];

function CrossModel({ d, path }: { d: M; path: string }) {
  const rows: M[] = d.summary ?? [];
  const models: M[] = d.models ?? [];
  const sim = (label: string) => { const m = models.find((x) => x.label === label); return m?.provider === "mock" || /^SIMULATED/i.test(label); };
  const missing = rows.filter((r) => !r.n_tasks);
  const incomplete = rows.filter((r) => r.n_tasks && !r.complete);
  const ran = rows.filter((r) => r.n_tasks);
  const series: RunSeries[] = ran.map((r, i) => ({ key: `s${i}`, run: r.label, name: mn(r.label), color: color(r.label, i) }));
  const pairs = Object.keys(d.pairs ?? {});
  const [pick, setPick] = useState<string>(pairs[0] ?? "");
  const notCompared = Object.entries((d.not_compared ?? {}) as Record<string, unknown>);
  const cols: Col<M>[] = [
    { key: "m", label: "Model", render: (r) => <span className="flex flex-col gap-1"><ModelName id={r.label} /><span className="flex gap-1"><RunKind simulated={sim(r.label)} />{r.label === d.reference && <Badge tone="info">reference</Badge>}</span></span> },
    { key: "s", label: "Scored / sent", num: true, render: (r) => (r.n_tasks ? `${fint(r.n_scored)} / ${fint(r.n_tasks)}` : <Badge tone="bad">not run</Badge>) },
    ...SUMMARY_COLS.map(([name, key]) => ({ key, label: name, num: true, render: (r: M) => (r.n_tasks ? <CellView c={r[key]} /> : "") })),
  ];
  return (
    <>
      {missing.length > 0 && <Note tone="warn"><b className="text-fg">Not evaluated:</b> {missing.map((r) => `${mn(r.label)}: ${String(d.context?.not_run?.[r.label] ?? "no results")}`).join("; ")}. Nothing was substituted.</Note>}
      {incomplete.length > 0 && <Note tone="warn"><b className="text-fg">Incomplete runs:</b> {incomplete.map((r) => `${mn(r.label)}: ${r.n_scored} of ${r.n_tasks} tasks scored`).join("; ")}. Rates are over the scored tasks of each model.</Note>}
      {notCompared.length > 0 && <Note tone="warn"><b className="text-fg">Not compared:</b> {notCompared.map(([k, v]) => `${k}: ${typeof v === "string" ? v : JSON.stringify(v)}`).join("; ")}.</Note>}
      {d.no_causal_claim && <Note><b className="text-fg">No causal claim.</b> {String(d.no_causal_claim)}</Note>}

      <Panel eyebrow={`Reference: ${d.reference}`} title="Results per model">
        <Table rows={rows} rowKey={(r) => r.label} cols={cols} caption={`Brackets: Wilson 95% interval. Confident means stated confidence at or above ${fnum(d.threshold, 1)}. Generated ${d.generated ?? "n/a"} with ${fint(d.bootstrap_samples)} bootstrap samples.`} />
        {ran.length > 0 && (
          <div className="mt-5">
            <ChartTable label="Accuracy by capability and correct abstention" initial="chart"
              chart={<GroupedBars data={cellRows(CAP_CATS, series, (m, k) => ran.find((r) => r.label === m)?.[k])} series={series} errorBars caption="Accuracy by capability and correct abstention; bars: Wilson 95% interval. The table view repeats the table above for these columns." />}
              table={<Table dense rows={ran} rowKey={(r) => r.label} cols={[{ key: "m", label: "Model", render: (r) => <ModelName id={r.label} /> }, ...CAP_CATS.map((c) => ({ key: c.key, label: c.label, num: true, render: (r: M) => <CellView c={r[c.key]} /> }))]} />} />
          </div>
        )}
        <div className="mt-4">
          <Details summary="How each model was run: checkpoint, revision, quantization, hardware, versions">
            <Table dense rows={models} rowKey={(m) => m.label} cols={[
              { key: "m", label: "Model", render: (m) => <><div><ModelName id={m.label} /></div><Mono>{m.provider} · {m.model}</Mono></> },
              { key: "v", label: "Version reported", render: (m) => <Mono>{(m.model_versions_reported ?? []).join(", ") || "n/a"}</Mono> },
              { key: "st", label: "Status", render: (m) => `${m.status ?? "n/a"} · ${fint(m.n_scored)}/${fint(m.n_tasks)} · ${fint(m.n_failed)} failed` },
              { key: "p", label: "Protocol", render: (m) => <><Mono>{m.protocol_file ?? "n/a"}</Mono><div><Mono className="text-[11.5px] text-fg-dim">{m.protocol_sha256 ?? ""}</Mono></div></> },
              { key: "h", label: "Prompt · task ids", render: (m) => <Mono>{m.prompt_fingerprint ?? "n/a"} · {m.task_ids_sha256 ?? "n/a"}</Mono> },
              { key: "pc", label: "Provider check", render: (m) => (m.provider_check ? <YesNo v={m.provider_check.passed} /> : <span className="text-fg-dim">n/a</span>) },
              { key: "j", label: "Details", render: (m) => <Details summary="params, model details, inference"><Json value={{ params: m.params, model_details: m.model_details, local_inference: m.local_inference, provider_check: m.provider_check, failures: m.failures }} /></Details> },
            ]} />
          </Details>
        </div>
      </Panel>

      {pairs.length > 0 && (
        <Panel eyebrow="Paired statistics" title={`Paired comparison with ${mn(d.reference)}`}>
        <div className="mb-3 flex flex-wrap items-center gap-2">{<Select aria-label="Model compared with the reference" value={pick} onChange={(e) => setPick(e.target.value)}>{pairs.map((p) => <option key={p} value={p}>{mn(p)}</option>)}</Select>}</div>
          {d.pairs[pick] && <Pair comp={d.pairs[pick]} reference={d.reference} other={pick} />}
        </Panel>
      )}
      <SourceLine paths={[path]} />
    </>
  );
}

function Pair({ comp, reference, other }: { comp: M; reference: string; other: string }) {
  const aId = comp.a?.label ?? reference, bId = comp.b?.label ?? other;
  const a = mn(aId), b = mn(bId);
  const o = comp.overall ?? {};
  const v = comp.verdict ?? {};
  const fc = comp.false_confident ?? {};
  const hp = comp.secondary_family_holm_adjusted_p ?? {};
  const cats = Object.keys(comp.by_capability ?? {});
  const series: RunSeries[] = [{ key: "a", run: aId, name: a, color: color(aId, 0) }, { key: "b", run: bId, name: b, color: color(bId, 1) }];
  const capData = cats.map((k) => {
    const c = comp.by_capability[k];
    return { label: CATEGORY_LABELS[k] ?? k, a: c?.a?.value ?? null, a__n: c?.a?.n, a__ci: c?.a?.ci95, b: c?.b?.value ?? null, b__n: c?.b?.n, b__ci: c?.b?.ci95 };
  });
  const scopes: [string, M | undefined, number | undefined][] = [
    ...cats.map((k) => [CATEGORY_LABELS[k] ?? k, comp.by_capability[k], hp[k]] as [string, M, number | undefined]),
    ["Reasoning, pooled", comp.reasoning, hp.reasoning], ["Abstained on unobservable tasks", comp.abstention_on_unobservable, hp.abstention_on_unobservable],
    ["Answerable tasks", comp.answerable, undefined], ["All tasks", o, undefined], ["All tasks, failed calls as wrong", comp.overall_strict_failures_as_wrong, undefined],
  ];
  const rv = comp.recognition_vs_reasoning ?? {};
  const ivb = comp.image_vs_blind ?? {};
  const t = o.table ?? {};
  const ag = comp.agreement ?? {};
  const disc: M[] = [...((comp.discordant_tasks?.only_a_correct ?? []) as M[]).map((r): M => ({ ...r, winner: a })), ...((comp.discordant_tasks?.only_b_correct ?? []) as M[]).map((r): M => ({ ...r, winner: b }))];
  return (
    <div className="flex flex-col gap-4">
      {comp.comparability?.problems?.length > 0 && <Note tone="warn"><b className="text-fg">The two runs differ in ways that matter:</b> {comp.comparability.problems.join("; ")}</Note>}
      {comp.comparability?.simulated && <Note tone="warn"><b className="text-fg">Simulated.</b> At least one of the two runs comes from the mock provider: a software test, not a finding.</Note>}
      <div className="grid grid-cols-2 gap-5 md:grid-cols-4">
        <Stat value={fpct(o.a?.value)} label={a} sub={`${fint(o.a?.k)} of ${fint(o.a?.n)} tasks`} tone="violet" />
        <Stat value={fpct(o.b?.value)} label={b} sub={`${fint(o.b?.k)} of ${fint(o.b?.n)} tasks`} tone="cyan" />
        <Stat value={fpts(o.difference_a_minus_b)} label="Difference, A minus B" sub={`95% CI ${fciPts(o.difference_ci95_cluster_bootstrap)}`} tone="amber" />
        <Stat value={`${fint(t.only_a_correct)} / ${fint(t.only_b_correct)}`} label="Tasks only A / only B got right" sub={`permutation p ${pval(o.cluster_permutation_p)} · McNemar p ${pval(o.mcnemar_exact_p)}`} />
      </div>
      <Note><b className="text-fg">Primary result: {String(v.statement ?? "n/a")}.</b> Rule fixed in advance: {String(v.rule ?? "n/a")}.</Note>
      {isNum(fc.n) && fc.n > 0 && (
        <p className="text-[13.5px] text-fg-muted">False confident answers (lower is better): {a} <CellInline c={fc.a} />, {b} <CellInline c={fc.b} />; difference {fpts(fc.difference_a_minus_b)},
          95% CI {fciPts(fc.difference_ci95_cluster_bootstrap)}, permutation p {pval(fc.cluster_permutation_p)}.</p>
      )}
      <ChartTable label="Accuracy by capability, paired"
        chart={<GroupedBars data={capData} series={series} errorBars caption="Answerable tasks; bars: Wilson 95% interval." />}
        table={<Table dense rows={capData} rowKey={(r) => r.label} cols={[{ key: "c", label: "Capability", render: (r) => r.label },
          { key: "a", label: a, num: true, render: (r) => <CellView c={{ value: r.a, n: r.a__n, ci95: r.a__ci }} /> }, { key: "b", label: b, num: true, render: (r) => <CellView c={{ value: r.b, n: r.b__n, ci95: r.b__ci }} /> }]} />} />
      <Table dense rows={scopes.filter(([, x]) => x)} rowKey={([n]) => n} cols={[
        { key: "s", label: "Scope", render: ([n]) => n },
        { key: "n", label: "Tasks", num: true, render: ([, x]) => fint(x!.n) },
        { key: "a", label: a, num: true, render: ([, x]) => <CellView c={x!.a} /> },
        { key: "b", label: b, num: true, render: ([, x]) => <CellView c={x!.b} /> },
        { key: "d", label: "Difference", num: true, render: ([, x]) => (x!.n ? fpts(x!.difference_a_minus_b) : "n/a") },
        { key: "ci", label: "95% CI (scenes)", num: true, render: ([, x]) => fciPts(x!.difference_ci95_cluster_bootstrap) },
        { key: "o", label: "Only A / only B", num: true, render: ([, x]) => (x!.table ? `${x!.table.only_a_correct} / ${x!.table.only_b_correct}` : "n/a") },
        { key: "pp", label: "Permutation p", num: true, render: ([, x]) => pval(x!.cluster_permutation_p) },
        { key: "h", label: "Holm-adjusted p", num: true, render: ([, , h]) => (isNum(h) ? pval(h) : "") },
        { key: "mc", label: "McNemar p", num: true, render: ([, x]) => <>{pval(x!.mcnemar_exact_p)} {x!.low_n && <Badge tone="warn">n&lt;30</Badge>}</> },
      ]} caption="A row counts as a difference only if its interval excludes zero. Different point estimates alone are not evidence of a difference." />

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div>
          <H>Recognition versus reasoning (chance-corrected)</H>
          <Table dense rows={(["a", "b"] as const).filter((k) => rv[k])} rowKey={(k) => k} cols={[
            { key: "m", label: "Model", render: (k) => (k === "a" ? a : b) },
            { key: "r", label: "Recognition", num: true, render: (k) => fsigned(rv[k].recognition?.chance_corrected, 3) },
            { key: "re", label: "Reasoning", num: true, render: (k) => fsigned(rv[k].reasoning?.chance_corrected, 3) },
            { key: "g", label: "Gap", num: true, render: (k) => fsigned(rv[k].difference, 3) },
            { key: "ci", label: "95% CI", num: true, render: (k) => fciNum(rv[k].difference_ci95) },
            { key: "z", label: "Above zero", render: (k) => <YesNo v={rv[k].interval_above_zero} /> },
          ]} />
          {rv.difference_of_gaps_a_minus_b && <p className="mt-2 text-[13px] text-fg-dim">Difference between the two gaps (A minus B): {fsigned(rv.difference_of_gaps_a_minus_b.value, 3)}, 95% CI {fciNum(rv.difference_of_gaps_a_minus_b.ci95_cluster_bootstrap)}. {String(rv.difference_of_gaps_a_minus_b.definition ?? "")}</p>}
        </div>
        <div>
          <H>Image present versus withheld</H>
          <Table dense rows={(["a", "b"] as const).filter((k) => ivb[k]?.n_common)} rowKey={(k) => k} empty="No image-withheld runs for this pair." cols={[
            { key: "m", label: "Model", render: (k) => (k === "a" ? a : b) },
            { key: "n", label: "Tasks", num: true, render: (k) => fint(ivb[k].n_common) },
            { key: "w", label: "With image", num: true, render: (k) => fpct(ivb[k].accuracy_a) },
            { key: "wo", label: "Without image", num: true, render: (k) => fpct(ivb[k].accuracy_b) },
            { key: "d", label: "Difference", num: true, render: (k) => fpts(ivb[k].difference_a_minus_b) },
            { key: "ci", label: "95% CI", num: true, render: (k) => fciPts(ivb[k].difference_ci95_cluster_bootstrap) },
          ]} />
          {ivb.difference_of_image_benefits_a_minus_b && <p className="mt-2 text-[13px] text-fg-dim">Difference of image benefits (A minus B): {fpts(ivb.difference_of_image_benefits_a_minus_b.value)}, 95% CI {fciPts(ivb.difference_of_image_benefits_a_minus_b.ci95_cluster_bootstrap)}. {String(ivb.difference_of_image_benefits_a_minus_b.definition ?? "")}</p>}
        </div>
      </div>

      <div>
        <H>Task-level view</H>
        <div className="max-w-xl">
          <Table dense rows={[[`${a} correct`, t.both_correct, t.only_a_correct], [`${a} wrong`, t.only_b_correct, t.both_wrong]] as [string, number, number][]} rowKey={(r) => r[0]} cols={[
            { key: "r", label: "", render: (r) => r[0] }, { key: "c", label: `${b} correct`, num: true, render: (r) => fint(r[1]) }, { key: "w", label: `${b} wrong`, num: true, render: (r) => fint(r[2]) },
          ]} />
        </div>
        <p className="mt-2 text-[13px] text-fg-dim">Same correctness on {fpct(ag.same_correctness)} of tasks (Cohen's kappa {fsigned(ag.cohens_kappa_of_correctness, 2)}); same answer on {fpct(ag.same_answer)};
          {" "}{fint(ag.errors_shared)} errors shared out of {fint(ag.errors_a)} ({a}) and {fint(ag.errors_b)} ({b}).</p>
      </div>
      <Details summary={`Discordant tasks (${disc.length})`}>
        <Table dense maxHeight={420} rows={disc} rowKey={(r, i) => `${r.task_id}:${i}`} cols={[
          { key: "t", label: "Task", render: (r) => <Mono>{r.task_id}</Mono> }, { key: "w", label: "Only correct", render: (r) => r.winner },
          { key: "c", label: "Capability", render: (r) => CATEGORY_LABELS[r.category] ?? r.category }, { key: "tp", label: "Template", render: (r) => r.template },
          { key: "ref", label: "Reference", render: (r) => String(r.reference_answer) }, { key: "aa", label: a, render: (r) => String(r.answer_a) }, { key: "bb", label: b, render: (r) => String(r.answer_b) },
        ]} />
      </Details>
      {comp.by_template && (
        <Details summary="By template">
          <Table dense rows={Object.entries(comp.by_template as Record<string, M>)} rowKey={([k]) => k} cols={[
            { key: "t", label: "Template", render: ([k]) => k }, { key: "n", label: "Tasks", num: true, render: ([, x]) => fint(x.n) },
            { key: "a", label: `${a} correct`, num: true, render: ([, x]) => fint(x.a_correct) }, { key: "b", label: `${b} correct`, num: true, render: ([, x]) => fint(x.b_correct) },
            { key: "o", label: "Only A / only B", num: true, render: ([, x]) => `${fint(x.only_a_correct)} / ${fint(x.only_b_correct)}` },
          ]} caption="Exploratory; per-template cells are small." />
        </Details>
      )}
      {comp.plan && (
        <Details summary="Analysis plan (fixed before the comparison)">
          <div className="flex flex-col gap-2 text-[13.5px] text-fg-muted">
            <p><b className="text-fg">Primary:</b> {String(comp.plan.primary)}</p>
            <p><b className="text-fg">Decision rule:</b> {String(comp.plan.decision_rule)}</p>
            {Array.isArray(comp.plan.secondary) && <div><b className="text-fg">Secondary:</b><ul className="ml-5 list-disc">{comp.plan.secondary.map((s: string) => <li key={s}>{s}</li>)}</ul></div>}
            {Array.isArray(comp.plan.exploratory) && <div><b className="text-fg">Exploratory:</b><ul className="ml-5 list-disc">{comp.plan.exploratory.map((s: string) => <li key={s}>{s}</li>)}</ul></div>}
            {comp.plan.failures && <p><b className="text-fg">Failed calls:</b> {String(comp.plan.failures)}</p>}
          </div>
        </Details>
      )}
    </div>
  );
}

