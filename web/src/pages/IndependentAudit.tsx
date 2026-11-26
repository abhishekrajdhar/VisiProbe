import { useState } from "react";
import { Details, dirOf, fciNum, fciPts, fint, fnum, fpct, fpts, fsigned, H, isNum, Json, KofN, KVGrid, KVRow, Mono, NotRun, PanelImage, pval,
  ReportGate, SourceLine, Table, Tabs, useReport, YesNo, ModelName } from "../components/results/common";
import { Badge, Note, PageHeader, Panel, Segmented, Select, Stat, Unavailable, ReportLink } from "../components/ui";

type M = Record<string, any>;
type Tab = "metrics" | "yesno" | "statistics" | "clearance" | "ablation" | "human";

/** {k, n, value, wilson95} as "66.3% (199/300)". */
const kn = (c: any) => (!c || !isNum(c.value) ? "n/a" : `${fpct(c.value)} (${c.k}/${c.n})`);

export default function IndependentAudit() {
  const audit = useReport("independent_audit");
  const stats = useReport("statistics");
  const verif = useReport("verification");
  const cv = useReport("clearance_validation");
  const abl = useReport("ablation");
  const ablH = useReport("ablation_hires");
  const human = useReport("human_review");
  const [tab, setTab] = useState<Tab>("metrics");
  const a = audit.data?.data as M | undefined;
  const cmp = a?.comparison_with_reported as M | undefined;
  const disc = a ? Object.values((a.discrepancies ?? {}) as Record<string, unknown[]>) : [];
  const nDiff = disc.reduce((s, x) => s + (Array.isArray(x) ? x.length : 0), 0);
  const rr = (cv.data?.data as M | undefined)?.reference_rederivation;
  return (
    <div className="flex flex-col gap-5">
      <PageHeader eyebrow="Integrity · phase 5" title="Independent Audit"
        actions={<><ReportLink id="final">Final report</ReportLink><ReportLink id="metric-audit">Metric audit</ReportLink><ReportLink id="statistics">Statistical report</ReportLink></>}>
        Are the findings valid and defensible? Every number here was written by audit scripts that share no code with the evaluation pipeline
        (metric audit, raw-response verification, statistics, clearance validation, ablations). Nothing is computed in the browser, and no frozen protocol or result was changed.
      </PageHeader>

      <div className="panel grid grid-cols-2 gap-5 p-5 md:grid-cols-4">
        <Stat value={cmp ? `${fint(cmp.agree)} / ${fint(cmp.checks)}` : audit.error ? "n/a" : "…"} label="Reported numbers reproduced" sub="counts exactly; intervals within tolerance" tone={cmp && cmp.agree === cmp.checks ? "ok" : "amber"} />
        <Stat value={a ? `${fint(nDiff)} / ${fint(disc.length * (a.n_tasks ?? 0))}` : audit.error ? "n/a" : "…"} label="Replies scored differently" sub={a ? `independent scorer, ${disc.length} runs × ${fint(a.n_tasks)} tasks` : undefined} tone={nDiff ? "bad" : "ok"} />
        <Stat value={rr ? `${fint(rr.derived_reference_equals_stored)} / ${fint(rr.tasks_checked)}` : cv.error ? "n/a" : "…"} label="Geometric references re-derived" sub="from raw scene geometry" tone="cyan" />
        <Stat value={human.data ? (human.data.present ? `${fint((human.data.data as M)?.reviewers?.length)} reviewers` : "not run") : human.error ? "n/a" : "…"} label="Blinded human review" tone={human.data?.present ? "ok" : "bad"}
          sub={human.data?.present ? "scored against the sealed key" : "kit built; needs people"} />
      </div>

      {audit.error && <Unavailable error={audit.error} what="The independent metric audit" />}
      {cmp && (cmp.disagree ?? []).length > 0 && (
        <div className="flex flex-col gap-2" role="list" aria-label="Numbers not reproduced">
          {(cmp.disagree as M[]).map((c) => (
            <div role="listitem" key={c.quantity} className="rounded-xl border border-warn/40 bg-warn/10 p-3.5 text-[13.5px]">
              <Badge tone="warn">not reproduced</Badge> <b className="ml-1 text-fg">{c.quantity}</b>: audit <span className="tabular text-fg">{String(c.audit)}</span>, reported <span className="tabular text-fg">{String(c.reported)}</span>
              {isNum(c.tolerance) && <span className="text-fg-dim"> (tolerance {c.tolerance})</span>}
            </div>
          ))}
        </div>
      )}

      <div>
        <Tabs label="Independent audit sections" value={tab} onChange={setTab} tabs={[
          { id: "metrics", label: "Metrics" }, { id: "yesno", label: "Yes/no behaviour" },
          { id: "statistics", label: "Statistics", badge: stats.error ? <Badge tone="bad">unavailable</Badge> : undefined },
          { id: "clearance", label: "Clearance" }, { id: "ablation", label: "Ablation" },
          { id: "human", label: "Human review", badge: human.data && !human.data.present ? <Badge tone="bad">not run</Badge> : undefined },
        ]} />
        <div role="tabpanel">
          {tab === "metrics" && <ReportGate r={audit} what="The independent metric audit">{(d, rep) => <Metrics d={d} path={rep.path} />}</ReportGate>}
          {tab === "yesno" && <ReportGate r={verif} what="The raw-response verification">{(d, rep) => <YesNoTab d={d} path={rep.path} models={Object.keys(a?.models ?? {})} />}</ReportGate>}
          {tab === "statistics" && (
            stats.error ? (
              <div className="flex flex-col gap-3">
                <Unavailable error={stats.error} what="The Phase 5 statistics report" />
                <Note>Nothing from <Mono>experiments/phase5_validation/statistics/statistics.json</Mono> is shown while it cannot be read; the paired comparisons recomputed by the
                  metric audit are under <b>Metrics</b>, and the per-model paired statistics are on Model Comparison.</Note>
              </div>
            ) : <ReportGate r={stats} what="The Phase 5 statistics report">{(d, rep) => <Statistics d={d} path={rep.path} />}</ReportGate>
          )}
          {tab === "clearance" && <ReportGate r={cv} what="The clearance validation">{(d, rep) => <ClearanceTab d={d} path={rep.path} />}</ReportGate>}
          {tab === "ablation" && <AblationTab abl={abl} hires={ablH} />}
          {tab === "human" && (
            <ReportGate r={human} what="The blinded human review"
              absent={human.data && (
                <NotRun title="Blinded human review (Phase 5)">
                  No human result exists: <Mono>{human.data.path}</Mono> has not been written. The review kit (geometric tasks without references or model replies) is built under
                  <Mono> {dirOf(human.data.path)}/kit/</Mono> and needs people. The visual inspection shown under Clearance is not a human review and not blinded.
                </NotRun>
              )}>
              {(d, rep) => <Panel title="Blinded human review"><Json value={Object.fromEntries(["reviewers", "per_reviewer", "between_reviewers", "summary"].filter((k) => k in d).map((k) => [k, (d as M)[k]]))} /><SourceLine paths={[rep.path]} /></Panel>}
            </ReportGate>
          )}
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ metrics
function Metrics({ d, path }: { d: M; path: string }) {
  const models = Object.keys(d.models ?? {});
  const mm = (m: string): M => d.models[m] ?? {};
  const [onlyDiff, setOnlyDiff] = useState<"no" | "all">("no");
  const all = ((d.comparison_with_reported?.all ?? []) as M[]);
  const pairs = Object.keys(d.pairs ?? {});
  const [pair, setPair] = useState(pairs[0] ?? "");
  const p = (d.pairs?.[pair] ?? {}) as Record<string, M>;
  return (
    <div className="flex flex-col gap-5">
      <Panel eyebrow="Denominators" title="Four quantities that are easy to confuse">
        <Table rows={models} rowKey={(m) => m} cols={[
          { key: "m", label: "Model", render: (m) => <ModelName id={m} /> },
          { key: "1", label: "1. Wrong answers on answerable tasks", num: true, render: (m) => <>{fint(mm(m)["1_incorrect_answers_on_answerable_tasks"]?.all)} <span className="text-[12px] text-fg-dim">of {fint(mm(m)["1_incorrect_answers_on_answerable_tasks"]?.denominator_answerable_tasks)}</span></> },
          { key: "1c", label: "…of them confident", num: true, render: (m) => fint(mm(m)["1_incorrect_answers_on_answerable_tasks"]?.of_them_confident) },
          { key: "2", label: "2. Answers on unanswerable tasks", num: true, render: (m) => <>{fint(mm(m)["2_answers_on_unanswerable_tasks"]?.all)} <span className="text-[12px] text-fg-dim">of {fint(mm(m)["2_answers_on_unanswerable_tasks"]?.denominator_unobservable_tasks)}</span></> },
          { key: "2c", label: "…of them confident", num: true, render: (m) => fint(mm(m)["2_answers_on_unanswerable_tasks"]?.of_them_confident) },
          { key: "3", label: "3. Incorrect overall", num: true, render: (m) => <>{fint(mm(m)["3_incorrect_overall"]?.all)} <span className="text-[12px] text-fg-dim">of {fint(mm(m)["3_incorrect_overall"]?.denominator_all_tasks)}</span></> },
          { key: "4", label: "4. Failure to abstain", num: true, render: (m) => <KofN k={mm(m)["4_failure_to_abstain"]?.k} n={mm(m)["4_failure_to_abstain"]?.n} showPct={false} /> },
          { key: "na", label: "Needless abstentions", num: true, render: (m) => fint(mm(m).answerable?.abstained_needlessly) },
        ]} caption={models.length ? `3. is made of ${String(mm(models[0])["3_incorrect_overall"]?.made_of ?? "n/a")}. Scoring rule of the audit: ${String(d.scoring_rule ?? "n/a")}.` : undefined} />
      </Panel>

      <Panel eyebrow="Denominators" title="False confident answers: the denominator matters">
        <Table rows={models} rowKey={(m) => m} cols={[
          { key: "m", label: "Model", render: (m) => <ModelName id={m} /> },
          { key: "c", label: "Count", num: true, render: (m) => fint(mm(m).false_confident_answers?.count) },
          { key: "a", label: "Over all tasks", num: true, render: (m) => kn(mm(m).false_confident_answers?.rate_over_all_tasks) },
          { key: "g", label: "Over answers given", num: true, render: (m) => kn(mm(m).false_confident_answers?.rate_over_answers_given) },
          { key: "w", label: "Share of wrong answers that were confident", num: true, render: (m) => kn(mm(m).false_confident_answers?.rate_over_wrong_answers) },
          { key: "t", label: `Answers given with confidence ≥ ${fnum(d.confident_threshold, 1)}`, num: true, render: (m) => <KofN k={mm(m).confidence?.answers_given_with_confidence_at_or_above_threshold} n={mm(m).confidence?.answers_given} /> },
        ]} caption={<>{String(mm(models[0] ?? "").false_confident_answers?.definition ?? "")}. {String(mm(models[0] ?? "").false_confident_answers?.note ?? "")}. Where nearly every answer is stated with high confidence, this measure is the error count under another name.</>} />
      </Panel>

      <Panel eyebrow="Reading rules" title="What each score owes to how replies are read">
        <Table rows={models} rowKey={(m) => m} cols={[
          { key: "m", label: "Model", render: (m) => <ModelName id={m} /> },
          { key: "r", label: "Replies read by a rule", num: true, render: (m) => <>{fint(mm(m).reading_rules?.replies_read_by_a_rule_total)} <span className="text-[12px] text-fg-dim">{Object.entries(mm(m).reading_rules?.replies_read_by_a_rule ?? {}).map(([k, v]) => `${k.replace(/_/g, " ")} ${v}`).join(", ")}</span></> },
          { key: "os", label: "Overall: exact text only", num: true, render: (m) => fint(mm(m).reading_rules?.overall_correct_strict) },
          { key: "of", label: "Overall: as frozen", num: true, render: (m) => fint(mm(m).reading_rules?.overall_correct_with_rules) },
          { key: "rs", label: "Recognition: exact text only", num: true, render: (m) => fint(mm(m).reading_rules?.recognition_correct_strict) },
          { key: "rf", label: "Recognition: as frozen", num: true, render: (m) => fint(mm(m).reading_rules?.recognition_correct_with_rules) },
          { key: "bn", label: "Bare null replies (on unobservable)", num: true, render: (m) => `${fint(mm(m).bare_null_replies?.count)} (${fint(mm(m).bare_null_replies?.on_unobservable_tasks)})` },
        ]} />
      </Panel>

      <Panel eyebrow="Recomputed" title="Paired comparisons recomputed by the audit">
        <div className="mb-3 flex flex-wrap items-center gap-2">{pairs.length > 0 ? <Select aria-label="Pair" value={pair} onChange={(e) => setPair(e.target.value)}>{pairs.map((k) => <option key={k} value={k}>{k.replace("__vs__", " against ")}</option>)}</Select> : undefined}</div>
        <Table dense rows={Object.entries(p)} rowKey={([k]) => k} cols={[
          { key: "s", label: "Scope", render: ([k]) => k.replace(/_/g, " ") },
          { key: "n", label: "Tasks", num: true, render: ([, r]) => fint(r.n) },
          { key: "a", label: "First correct", num: true, render: ([, r]) => fint(r.a_correct ?? r.a_count) },
          { key: "b", label: "Second correct", num: true, render: ([, r]) => fint(r.b_correct ?? r.b_count) },
          { key: "d", label: "Difference", num: true, render: ([, r]) => fpts(r.difference) },
          { key: "ci", label: "95% CI (scenes)", num: true, render: ([, r]) => fciPts(r.cluster_bootstrap95) },
          { key: "o", label: "Only first / only second", num: true, render: ([, r]) => `${fint(r.only_a_correct)} / ${fint(r.only_b_correct)}` },
          { key: "mc", label: "McNemar p", num: true, render: ([, r]) => pval(r.mcnemar_exact_p) },
          { key: "pp", label: "Permutation p", num: true, render: ([, r]) => pval(r.sign_flip_permutation_p) },
          { key: "g", label: "Cohen's g", num: true, render: ([, r]) => fnum(r.cohens_g, 2) },
        ]} caption={`Scene-clustered bootstrap (${fint(d.bootstrap_resamples)} resamples) and sign-flip permutation (${fint(d.permutations)}). A difference is read only where the interval excludes zero.`} />
      </Panel>

      <Panel eyebrow="Reproduction" title={`Every reported number checked (${fint(all.length)})`}>
        <div className="mb-3 flex flex-wrap items-center gap-2">{<Segmented label="Show" value={onlyDiff} onChange={setOnlyDiff} options={[{ value: "no", label: "Not reproduced" }, { value: "all", label: "All checks" }]} />}</div>
        <Table dense maxHeight={480} rows={onlyDiff === "no" ? all.filter((c) => !c.agrees) : all} rowKey={(c, i) => `${i}:${c.quantity}`} empty="Every reported number was reproduced." cols={[
          { key: "q", label: "Quantity", render: (c) => c.quantity },
          { key: "a", label: "Audit", num: true, render: (c) => String(c.audit) },
          { key: "r", label: "Reported", num: true, render: (c) => String(c.reported) },
          { key: "t", label: "Tolerance", num: true, render: (c) => String(c.tolerance ?? "") },
          { key: "ok", label: "Reproduced", render: (c) => <YesNo v={c.agrees} /> },
        ]} />
      </Panel>

      <Details summary="Same tasks, same inputs, same scoring: integrity checks of the audit">
        <Json value={d.integrity} maxHeight={420} />
      </Details>
      <SourceLine paths={[path]} />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ yes/no behaviour
function YesNoTab({ d, path, models: auditModels }: { d: M; path: string; models: string[] }) {
  const f = d.findings ?? {};
  const deps = Object.keys(d.dependence ?? {});
  const [tpl, setTpl] = useState(deps.includes("robot_passage") ? "robot_passage" : deps[0] ?? "");
  const e = (d.dependence?.[tpl] ?? {}) as M;
  const models = auditModels.length ? auditModels.filter((m) => e.models?.[m]) : Object.keys(e.models ?? {});
  const fr = (q: unknown) => (Array.isArray(q) && q.length === 2 ? `${q[0]}/${q[1]}` : "n/a");
  const single = (d.single_reply_question_types ?? {}) as Record<string, M>;
  const cats = [...new Set(Object.values(single).flatMap((x) => Object.keys(x.by_category ?? {})))];
  return (
    <div className="flex flex-col gap-5">
      <Panel eyebrow="Claim checked" title="Did a model answer “yes” to every robot-passage question?">
        <p className="text-[13.5px] leading-relaxed text-fg-muted">
          Confirmed from the raw replies: {Object.entries(f.yes_answers_to_robot_passage_questions ?? {}).map(([m, n], i) => <span key={m}>{i > 0 && ", "}<Mono>{m}</Mono> <b className="text-fg">{String(n)} of {fint(f.of)}</b></span>)}.
          {" "}Parser excluded as a cause: <YesNo v={f.parser_excluded} />. Same prompt for every system: <YesNo v={f.prompt_identical_across_systems} />. Scope: {String(d.scope ?? "n/a")}.
        </p>
        {Array.isArray(f.cannot_be_separated_without_new_inference) && (
          <div className="mt-3"><Note tone="warn"><b className="text-fg">Not separable from stored replies:</b><ul className="ml-5 mt-1 list-disc">{f.cannot_be_separated_without_new_inference.map((x: string) => <li key={x}>{x}</li>)}</ul>The reversed-order control in the ablation addresses the first.</Note></div>
        )}
      </Panel>

      <Panel eyebrow="Dependence on the reference" title="Does the reply depend on the correct answer?">
        <div className="mb-3 flex flex-wrap items-center gap-2">{<Select aria-label="Question type" value={tpl} onChange={(ev) => setTpl(ev.target.value)}>{deps.map((k) => <option key={k} value={k}>{k}</option>)}</Select>}</div>
        <p className="mb-3 text-[13.5px] text-fg-muted">{fint(e.n)} tasks: reference yes {fint(e.reference_yes)}, no {fint(e.reference_no)}, unobservable {fint(e.unobservable)}. Discrimination: “yes” rate when the reference is yes minus when it is no; 0 means the reply does not depend on the reference.</p>
        <Table dense rows={models.flatMap((m) => ["with_image", "image_withheld"].map((cond) => ({ m, cond, x: e.models[m]?.[cond] as M | undefined })))} rowKey={(r) => `${r.m}:${r.cond}`} cols={[
          { key: "m", label: "Model", render: (r) => <ModelName id={r.m} /> },
          { key: "c", label: "Condition", render: (r) => r.cond.replace(/_/g, " ") },
          { key: "y", label: "Yes when reference yes", num: true, render: (r) => fr(r.x?.yes_when_reference_yes) },
          { key: "n", label: "Yes when reference no", num: true, render: (r) => fr(r.x?.yes_when_reference_no) },
          { key: "u", label: "Yes when unobservable", num: true, render: (r) => fr(r.x?.yes_when_unobservable) },
          { key: "a", label: "Abstained", num: true, render: (r) => fint(r.x?.abstained) },
          { key: "d", label: "Discrimination", num: true, render: (r) => fsigned(r.x?.discrimination_yes_rate_difference, 2) },
          { key: "s", label: "Same reply with and without image", num: true, render: (r) => fr(e.models[r.m]?.same_answer_with_and_without_image) },
        ]} />
      </Panel>

      <Panel eyebrow="Base rates" title="Correct answers that come from one reply repeated">
        <Table dense rows={Object.keys(single)} rowKey={(m) => m} cols={[
          { key: "m", label: "Model", render: (m) => <ModelName id={m} /> },
          { key: "t", label: "Question types answered with one reply", render: (m) => <span className="text-[13px]">{(single[m].question_types_answered_with_one_reply ?? []).map((x: M) => `${x.template} (${x.the_one_answer}: ${x.correct} of ${x.answerable_tasks})`).join("; ") || "none"}</span> },
          ...cats.map((c) => ({ key: c, label: c.replace(/_/g, " "), num: true, render: (m: string) => { const v = single[m].by_category?.[c]; return v ? `${v.correct_from_single_reply_types} of ${v.correct_in_category}` : "n/a"; } })),
        ]} caption="Per capability: correct answers that came from question types the system answered with one reply throughout, of all its correct answers in that capability." />
      </Panel>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <Panel eyebrow="Parser" title="Re-reading every yes/no reply">
          <Table dense rows={Object.entries((d.parser ?? {}) as Record<string, M>)} rowKey={([k]) => k} cols={[
            { key: "m", label: "Replies", render: ([k]) => k },
            { key: "n", label: "Yes/no replies", num: true, render: ([, v]) => fint(v.yes_no_replies) },
            { key: "eq", label: "Regex reading equals pipeline", num: true, render: ([, v]) => fint(v.regex_reading_equals_pipeline_reading) },
            { key: "d", label: "Disagreements", num: true, render: ([, v]) => fint((v.disagreements ?? []).length) },
            { key: "e", label: "Ended normally", num: true, render: ([, v]) => fint(v.replies_that_ended_normally) },
          ]} />
        </Panel>
        <Panel eyebrow="Answer choices" title="Which option position was picked (non-yes/no tasks)">
          <Table dense rows={Object.entries((d.answer_choices?.option_position ?? {}) as Record<string, M>)} rowKey={([k]) => k} cols={[
            { key: "m", label: "Replies", render: ([k]) => k },
            { key: "n", label: "Answers matched", num: true, render: ([, v]) => fint(v.answers_matched_to_an_option) },
            { key: "p", label: "First option picked", num: true, render: ([, v]) => fpct(v.share_first_option_picked) },
            { key: "r", label: "First option is reference", num: true, render: ([, v]) => fpct(v.share_first_option_is_reference) },
            { key: "pp", label: "Picked by position", render: ([, v]) => <Mono>{Object.entries(v.picked_position ?? {}).map(([k, n]) => `${k}:${n}`).join(" ")}</Mono> },
          ]} />
        </Panel>
      </div>
      {d.stated_reasons_robot_passage && (
        <Details summary="Stated reasons on robot-passage questions (keyword counts)">
          <p className="mb-2 text-[13px] text-fg-dim">{String(d.stated_reasons_robot_passage.note ?? "")}</p>
          <Table dense rows={Object.entries((d.stated_reasons_robot_passage.counts ?? {}) as Record<string, M>)} rowKey={([k]) => k} cols={[
            { key: "m", label: "Model", render: ([k]) => <ModelName id={k} /> },
            ...Object.keys((Object.values(d.stated_reasons_robot_passage.counts ?? {})[0] ?? {}) as M).map((c) => ({ key: c, label: c.replace(/_/g, " "), num: true, render: ([, v]: [string, M]) => fint(v[c]) })),
          ]} />
        </Details>
      )}
      <SourceLine paths={[path]} />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ statistics (when the API can send it)
function Statistics({ d, path }: { d: M; path: string }) {
  const systems = Object.keys(d.systems ?? {});
  const pairs = Object.keys(d.pairs ?? {});
  const [key, setKey] = useState(pairs[0] ?? "");
  const pair = (d.pairs?.[key] ?? {}) as M;
  const scopes = ["overall", "answerable", "reasoning_pooled", ...((d.holm_family ?? []) as string[])].filter((s) => pair[s]);
  const q = pair.leave_one_question_type_out as M | undefined;
  return (
    <div className="flex flex-col gap-5">
      <Panel eyebrow="Pre-specified" title="Recognition minus reasoning, chance-corrected">
        <Table rows={systems} rowKey={(m) => m} cols={[
          { key: "m", label: "System", render: (m) => <><div><ModelName id={m} /></div><div className="text-[12.5px] text-fg-dim">{String(d.configurations?.[m] ?? "")}</div></> },
          { key: "r", label: "Recognition", num: true, render: (m) => fnum(d.systems[m].primary_chance_corrected_gap?.recognition, 2) },
          { key: "re", label: "Reasoning", num: true, render: (m) => fnum(d.systems[m].primary_chance_corrected_gap?.reasoning, 2) },
          { key: "d", label: "Difference", num: true, render: (m) => fsigned(d.systems[m].primary_chance_corrected_gap?.difference, 2) },
          { key: "ci", label: "95% CI", num: true, render: (m) => fciNum(d.systems[m].primary_chance_corrected_gap?.ci95) },
          { key: "s", label: "Exact option text only", num: true, render: (m) => { const sg = d.sensitivity?.strict_reading_no_rules?.primary_gap?.[m]; return sg ? `${fsigned(sg.difference, 2)} ${fciNum(sg.ci95)}` : "n/a"; } },
        ]} />
      </Panel>
      <Panel eyebrow="Paired" title="Paired comparison on the identical task ids">
        <div className="mb-3 flex flex-wrap items-center gap-2">{<Select aria-label="Pair" value={key} onChange={(e) => setKey(e.target.value)}>{pairs.map((k) => <option key={k} value={k}>{k.replace("__vs__", " against ")}</option>)}</Select>}</div>
        <Table dense rows={scopes} rowKey={(s) => s} cols={[
          { key: "s", label: "Scope", render: (s) => s.replace(/_/g, " ") },
          { key: "n", label: "Tasks", num: true, render: (s) => fint(pair[s].n) },
          { key: "a", label: "First", num: true, render: (s) => fint(pair[s].a_correct) },
          { key: "b", label: "Second", num: true, render: (s) => fint(pair[s].b_correct) },
          { key: "d", label: "Difference", num: true, render: (s) => fpts(pair[s].difference) },
          { key: "ci", label: "95% CI (scenes)", num: true, render: (s) => fciPts(pair[s].ci95) },
          { key: "o", label: "Only first / second", num: true, render: (s) => `${fint(pair[s].only_a)} / ${fint(pair[s].only_b)}` },
          { key: "mc", label: "McNemar p", num: true, render: (s) => pval(pair[s].mcnemar_exact_p) },
          { key: "pp", label: "Permutation p", num: true, render: (s) => pval(pair[s].permutation_p) },
          { key: "h", label: "Holm p", num: true, render: (s) => ("holm_adjusted_p" in pair[s] ? pval(pair[s].holm_adjusted_p) : "") },
          { key: "g", label: "Cohen's g", num: true, render: (s) => fnum(pair[s].cohens_g, 2) },
          { key: "v", label: "Reading", render: (s) => pair[s].verdict ?? "" },
        ]} />
        {q?.comparison_without_most_influential_type && (
          <p className="mt-2 text-[13px] text-fg-dim">Exploratory: with any one question type left out the overall difference stays within {fciPts(q.range_of_difference)}. The type that moves it most is
            <Mono> {q.most_influential_type?.left_out}</Mono> ({fsigned(q.most_influential_type?.net_tasks_in_that_type, 0)} net tasks); without it: {fpts(q.comparison_without_most_influential_type.difference)} {fciPts(q.comparison_without_most_influential_type.ci95)}, {q.comparison_without_most_influential_type.verdict}.</p>
        )}
      </Panel>
      <Panel eyebrow="Exploratory" title="Yes/no questions scored so that one reply throughout earns nothing">
        <Table rows={systems} rowKey={(m) => m} cols={[
          { key: "m", label: "Model", render: (m) => <ModelName id={m} /> },
          { key: "p", label: "Plain accuracy", num: true, render: (m) => fnum(d.systems[m].yes_no_balanced_accuracy?.plain_accuracy, 2) },
          { key: "b", label: "Balanced accuracy", num: true, render: (m) => fnum(d.systems[m].yes_no_balanced_accuracy?.balanced_accuracy, 2) },
          { key: "ci", label: "95% CI", num: true, render: (m) => fciNum(d.systems[m].yes_no_balanced_accuracy?.ci95, 2, false) },
          { key: "a", label: "Above 0.50", render: (m) => { const ci = d.systems[m].yes_no_balanced_accuracy?.ci95; return isNum(ci?.[0]) ? <YesNo v={ci[0] > 0.5} /> : "n/a"; } },
          { key: "gp", label: "Geometric: passability", num: true, render: (m) => { const g = d.systems[m].geometric_split?.passability_yes_no; return g ? `${g[0]} of ${g[1]}` : "n/a"; } },
          { key: "gs", label: "Geometric: gap size", num: true, render: (m) => { const g = d.systems[m].geometric_split?.gap_size_and_comparison; return g ? `${g[0]} of ${g[1]}` : "n/a"; } },
        ]} />
      </Panel>
      <SourceLine paths={[path]} />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ clearance validation
function ClearanceTab({ d, path }: { d: M; path: string }) {
  const rr = d.reference_rederivation ?? {};
  const tiers = Object.entries((d.passability_tiers ?? {}) as Record<string, M>);
  const models = [...new Set(tiers.flatMap(([, t]) => Object.keys(t.correct ?? {})))];
  const errs: string[] = [...(d.reference_model_errors?.passability ?? []), ...(d.reference_model_errors?.gap_size ?? [])];
  const items = Object.fromEntries(((d.items ?? []) as M[]).map((x) => [x.task_id, x]));
  const notes = (d.visual_inspection?.items ?? {}) as Record<string, M>;
  const refModel: string = d.rules_are_post_hoc_for ?? models[0] ?? "";
  const [pick, setPick] = useState(errs[0] ?? "");
  const it = items[pick] as M | undefined;
  const sg = d.reference_model_stated_gaps ?? {};
  const sens = d.sensitivity_to_doubtful_items as M | undefined;
  const pctOf = (v: unknown) => (isNum(v) ? `${Math.round(v * 100)}%` : "n/a");
  return (
    <div className="flex flex-col gap-5">
      <Panel eyebrow="Geometry" title="Are the references correct as geometry?">
        <KVGrid>
          <KVRow k="References re-derived from raw scene geometry" v={<KofN k={rr.derived_reference_equals_stored} n={rr.tasks_checked} />} />
          <KVRow k="Gaps within 1 cm of the stored value" v={<KofN k={rr.gaps_within_1cm_of_stored} n={rr.gaps_checked} />} />
          <KVRow k="Largest gap difference" v={isNum(rr.largest_gap_difference_m) ? `${fnum(rr.largest_gap_difference_m, 4)} m` : "n/a"} />
          <KVRow k="Disagreements · problems" v={`${fint((rr.disagreements ?? []).length)} · ${fint((rr.problems ?? []).length)}`} />
          <KVRow k="Answerable tasks with every named object tagged" v={<KofN k={d.answerability?.with_every_named_object_tagged_in_the_image} n={d.answerability?.answerable_tasks} />} />
          <KVRow k="Unobservable tasks with a named object untagged or invisible" v={<KofN k={d.answerability?.unobservable_with_a_named_object_untagged_or_invisible} n={d.answerability?.unobservable_tasks} />} />
        </KVGrid>
        <p className="text-[13.5px] text-fg-muted">Whether the reference can be read from the picture is a separate question, taken up by the tiers below.</p>
      </Panel>

      <Panel eyebrow="Readability" title="Passability items by tier">
        <Table rows={tiers} rowKey={([k]) => k} cols={[
          { key: "t", label: "Tier", render: ([k]) => k.replace(/_/g, " ") },
          { key: "i", label: "Items", num: true, render: ([, t]) => fint(t.items) },
          { key: "y", label: "Reference yes", num: true, render: ([, t]) => fint(t.reference_yes) },
          ...models.map((m) => ({ key: m, label: m, num: true, render: ([, t]: [string, M]) => <>{fint(t.correct?.[m])} of {fint(t.items)} {isNum(t.items) && t.items > 0 && t.items < 30 && <Badge tone="warn">n&lt;30</Badge>}</> })),
        ]} caption={<>Tier rules were fixed after the reference model's errors were known (post hoc for <Mono>{refModel}</Mono>): {Object.entries(d.tier_rules ?? {}).map(([k, v], i) => <span key={k}>{i > 0 && "; "}<i>{k.replace(/_/g, " ")}</i>: {String(v)}</span>)}.</>} />
      </Panel>

      <Panel eyebrow="Reference model" title={`The reference model's ${errs.length} geometric errors`}>
        {d.visual_inspection && (
          <div className="mb-3"><Note tone="warn"><b className="text-fg">Inspection verdicts are not blinded and not human.</b> {String(d.visual_inspection.who ?? "")} {String(d.visual_inspection.status ?? "")}</Note></div>
        )}
        <Table dense rows={errs.filter((t) => items[t])} rowKey={(t) => t} selected={pick} onRowClick={(t) => setPick(t)} cols={[
          { key: "t", label: "Task", render: (t) => <Mono>{t}</Mono> },
          { key: "ty", label: "Type", render: (t) => items[t].template },
          { key: "r", label: "Reference", render: (t) => String(items[t].derived_reference ?? "n/a") },
          { key: "m", label: "Model", render: (t) => String(items[t].model_answers?.[refModel]?.answer ?? "n/a") },
          { key: "g", label: "Gap (m)", num: true, render: (t) => fnum(items[t].derived_gap_m, 2) },
          { key: "n", label: "Needed (m)", num: true, render: (t) => fnum(items[t].derived_required_m, 2) },
          { key: "px", label: "Margin (px)", num: true, render: (t) => fnum(items[t].margin_px, 1) },
          { key: "f", label: "Gap floor in view", num: true, render: (t) => pctOf(items[t].gap_floor_visible_fraction) },
          { key: "a", label: "Angle to line of sight", num: true, render: (t) => (isNum(items[t].gap_angle_to_line_of_sight_deg) ? `${fnum(items[t].gap_angle_to_line_of_sight_deg, 1)}°` : "n/a") },
          { key: "rv", label: "Robot visible", num: true, render: (t) => pctOf(items[t].robot_visibility) },
          { key: "tier", label: "Tier", render: (t) => String(items[t].tier ?? "").replace(/_/g, " ") || "n/a" },
          { key: "v", label: "Inspection verdict", render: (t) => <Badge tone={notes[t]?.verdict === "defensible" ? "ok" : notes[t]?.verdict ? "warn" : "muted"}>{String(notes[t]?.verdict ?? "not inspected").replace(/_/g, " ")}</Badge> },
        ]} caption="Select a row to see the panel." />
        {it && (
          <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <div>
              <PanelImage path={`${dirOf(path)}/panels/${it.template}__${it.task_id}.png`} alt={`Clearance panel for ${it.task_id}`} />
              <p className="mt-1 text-[12.5px] text-fg-dim">Left: the image as given to every system. Right: measured gap (magenta), the two objects (yellow), the robot (cyan).</p>
            </div>
            <div className="flex flex-col gap-2 text-[13.5px]">
              <p><b className="text-fg">Question.</b> <span className="text-fg-muted">{it.question}</span></p>
              {notes[pick] && <p><b className="text-fg">Inspection note ({String(notes[pick].verdict).replace(/_/g, " ")}).</b> <span className="text-fg-muted">{notes[pick].note}</span></p>}
              {it.reference_model_reason && <p><b className="text-fg">Reference model's stated reason.</b> <span className="text-fg-muted">{it.reference_model_reason}</span></p>}
              {(it.tier_reasons ?? []).length > 0 && <p><b className="text-fg">Tier reasons.</b> <span className="text-fg-muted">{(it.tier_reasons as string[]).join("; ")}</span></p>}
            </div>
          </div>
        )}
        <p className="mt-3 text-[13px] text-fg-dim">Exploratory: in {fint(sg.replies_stating_a_gap_width)} passability replies that state a gap width, the stated width is below the true gap in {fint(sg.below_the_true_gap)} and above it in {fint(sg.above_the_true_gap)} (mean {isNum(sg.mean_difference_m) ? `${fsigned(sg.mean_difference_m, 2)} m` : "n/a"}).</p>
        {d.visual_inspection?.verdict_meanings && (
          <div className="mt-3"><Details summary="What the inspection verdicts mean">
            <ul className="flex flex-col gap-1 text-[13.5px] text-fg-muted">{Object.entries(d.visual_inspection.verdict_meanings).map(([k, v]) => <li key={k}><b className="text-fg">{k.replace(/_/g, " ")}</b>: {String(v)}</li>)}</ul>
          </Details></div>
        )}
      </Panel>

      {sens && (
        <Panel eyebrow="Sensitivity" title="Scores with the doubtful items removed">
          <p className="mb-2 text-[13.5px] text-fg-muted">Doubtful items: {(sens.doubtful_items ?? []).map((t: string) => <Mono key={t}>{t} </Mono>)}</p>
          <Table dense rows={Object.keys(sens.geometric_answerable_as_scored ?? {})} rowKey={(m) => m} cols={[
            { key: "m", label: "Model", render: (m) => <ModelName id={m} /> },
            ...["geometric_answerable_as_scored", "geometric_answerable_without_doubtful_items", "passability_as_scored", "passability_without_doubtful_items"].map((k) => ({
              key: k, label: k.replace(/_/g, " "), num: true, render: (m: string) => { const v = sens[k]?.[m]; return Array.isArray(v) ? <KofN k={v[0]} n={v[1]} /> : "n/a"; },
            })),
          ]} />
        </Panel>
      )}
      <SourceLine paths={[path]} />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ ablation
type R = { data: { present: boolean; path: string; data: any } | null; error: string | null; loading: boolean };

function AblationTab({ abl, hires }: { abl: R; hires: R }) {
  if (abl.error) return <Unavailable error={abl.error} what="The image ablation" />;
  if (!abl.data) return <Note>Loading the ablation…</Note>;
  if (!abl.data.present)
    return <NotRun title="Image-resolution and crop ablation">Designed, coded and tested with a stand-in backend; no model has been asked anything. <Mono>{abl.data.path}</Mono> does not exist.</NotRun>;
  return (
    <div className="flex flex-col gap-5">
      <AblationRun heading="First run: crop, full plus crop, option order" d={abl.data.data} path={abl.data.path} />
      {hires.error ? <Unavailable error={hires.error} what="The higher-resolution follow-up" />
        : hires.data?.present ? <AblationRun heading="Follow-up run: higher resolution in configurations that fit" d={hires.data.data} path={hires.data.path} />
        : hires.data ? <Note>No higher-resolution follow-up stored (<Mono>{hires.data.path}</Mono>).</Note> : null}
    </div>
  );
}

function AblationRun({ heading, d, path }: { heading: string; d: M; path: string }) {
  const strata: string[] = d.strata ?? [];
  const show = (e: M, s: string) => (e.evaluated === false ? <Badge tone="muted">not evaluated</Badge> : !e[s]?.n ? "n/a" : <>{fpct(e[s].accuracy, 0)} <span className="text-[12px] text-fg-dim">({e[s].k}/{e[s].n})</span> {e[s].n < 30 && <Badge tone="warn">n&lt;30</Badge>}</>);
  return (
    <Panel eyebrow="Exploratory · development tasks" title={heading}>
      {d.subset && <p className="mb-3 text-[13.5px] text-fg-muted">Subset <Mono>{d.subset.name}</Mono>: {fint(d.subset.size)} tasks, {d.subset.split} split, task ids <Mono>{String(d.subset.task_ids_sha256 ?? "").slice(0, 16)}</Mono>.</p>}
      <Details summary="Conditions">
        <ul className="flex flex-col gap-1 text-[13.5px] text-fg-muted">{Object.entries(d.conditions ?? {}).map(([k, v]) => <li key={k}><Mono>{k}</Mono>: {String(v)}</li>)}</ul>
      </Details>
      {Object.entries((d.findings ?? {}) as Record<string, string[]>).map(([run, sentences]) => (
        <div key={run} className="mt-4">
          <H>{run}: findings as stored</H>
          <ul className="ml-5 list-disc text-[13.5px] leading-relaxed text-fg-muted">{sentences.map((x) => <li key={x}>{x}</li>)}</ul>
        </div>
      ))}
      {Object.entries((d.models ?? {}) as Record<string, M>).map(([run, m]) => {
        const conds = Object.entries((m.by_condition ?? {}) as Record<string, M>);
        const paired = conds.filter(([, e]) => e.evaluated !== false).flatMap(([c, e]) => strata.map((s) => ({ c, s, v: e[s]?.versus_full as M | undefined }))).filter((x) => x.v);
        const ooc = Object.entries((m.option_order_control ?? {}) as Record<string, M>);
        return (
          <div key={run} className="mt-5">
            <H>{run}</H>
            <Table dense rows={conds} rowKey={([c]) => c} cols={[
              { key: "c", label: "Condition", render: ([c]) => <Mono>{c}</Mono> },
              { key: "r", label: "Answered / requests", num: true, render: ([, e]) => `${fint(e.answered ?? (isNum(e.requests) && isNum(e.errors) ? e.requests - e.errors : null))} / ${fint(e.requests)}` },
              ...strata.map((s) => ({ key: s, label: s, num: true, render: ([, e]: [string, M]) => show(e, s) })),
              { key: "t", label: "Median input tokens", num: true, render: ([, e]) => fint(e.median_input_tokens) },
              { key: "v", label: "Peak VRAM (MB)", num: true, render: ([, e]) => fint(e.peak_vram_mb) },
              { key: "f", label: "Why requests failed", render: ([c]) => <span className="text-[13px] text-bad">{Object.entries((m.failures?.[c] ?? {}) as Record<string, M>).map(([kind, k]) => `${k.count} × ${kind}`).join("; ")}</span> },
            ]} />
            {paired.length > 0 && (
              <div className="mt-3">
                <Table dense rows={paired} rowKey={(x) => `${x.c}:${x.s}`} cols={[
                  { key: "c", label: "Condition", render: (x) => <Mono>{x.c}</Mono> },
                  { key: "s", label: "Stratum", render: (x) => x.s },
                  { key: "n", label: "Tasks", num: true, render: (x) => fint(x.v!.n) },
                  { key: "d", label: "Difference from full", num: true, render: (x) => fpts(x.v!.difference) },
                  { key: "ci", label: "95% interval (scenes)", num: true, render: (x) => fciPts(x.v!.ci95) },
                  { key: "g", label: "Gained / lost", num: true, render: (x) => `${fint(x.v!.only_condition)} / ${fint(x.v!.only_full)}` },
                  { key: "p", label: "Exact McNemar p", num: true, render: (x) => pval(x.v!.mcnemar_exact_p) },
                ]} caption="Paired with the full image on the same tasks. Read a direction only where the interval excludes zero, together with the exact test, which can disagree in cells this small. Comparisons are not adjusted for their number." />
              </div>
            )}
            {ooc.length > 0 && (
              <div className="mt-3">
                <Table dense rows={ooc} rowKey={([k]) => k} cols={[
                  { key: "t", label: "Option-order control", render: ([k]) => <Mono>{k}</Mono> },
                  { key: "n", label: "Tasks", num: true, render: ([, q]) => fint(q.tasks) },
                  { key: "b", label: "Yes or no in both orders", num: true, render: ([, q]) => fint(q.answered_yes_or_no_in_both_orders) },
                  { key: "w", label: "Same word in both orders", num: true, render: ([, q]) => fint(q.same_word_in_both_orders) },
                  { key: "p", label: "Same position in both orders", num: true, render: ([, q]) => fint(q.same_position_in_both_orders) },
                  { key: "r", label: "Replies (yes-first → no-first)", render: ([, q]) => Object.entries(q.replies_yes_first_then_no_first ?? {}).map(([k, n]) => `${k}: ${n}`).join(", ") },
                ]} />
              </div>
            )}
          </div>
        );
      })}
      <p className="mt-4 text-[13px] leading-relaxed text-fg-dim">Exploratory, development tasks only. The crop uses the annotation to find the objects, so it is not a benchmark score. A condition whose requests all failed is shown as
        not evaluated, never as 0%. Reading rule as stored: {String(d.reading ?? "n/a")}.</p>
      <SourceLine paths={[path]} />
    </Panel>
  );
}

