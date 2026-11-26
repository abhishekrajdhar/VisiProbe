import { useState } from "react";
import { CellView, Details, dirOf, KVRow, fciRawPts, fint, fpct, fptsRaw, fsigned, isNum, Json, KofN, Mono, NotRun, ReportGate, SourceLine, StatusPill, Table, Tabs,
  useReport, YesNo, ModelName } from "../components/results/common";
import { Badge, Note, PageHeader, Panel, Stat, Unavailable, ReportLink } from "../components/ui";

type M = Record<string, any>;
type Tab = "order" | "permutation" | "integrity" | "human";

export default function AnswerOrder() {
  const oa = useReport("option_order_audit");
  const ia = useReport("integrity_audit");
  const pr = useReport("permutation_results");
  const ps = useReport("permutation_subset");
  const pm = useReport("permutation_manifest_audit");
  const hr = useReport("human_review_v2");
  const [tab, setTab] = useState<Tab>("order");
  const s = oa.data?.data?.summary as M | undefined;
  const t = ia.data?.data?.tally as M | undefined;
  const sub = ps.data?.data as M | undefined;
  const der = pm.data?.data?.derivation as M | undefined;
  const permRun = !!pr.data?.present;
  const hrRun = !!hr.data?.present;
  return (
    <div className="flex flex-col gap-5">
      <PageHeader eyebrow="Integrity · phase 6" title="Answer Order & Integrity"
        actions={<><ReportLink id="option-order">Option-order audit</ReportLink><ReportLink id="integrity">Integrity report</ReportLink><ReportLink id="permutation-design">Experiment design</ReportLink></>}>
        Is the benchmark free of answer-order shortcuts, and do the stored results hold up to a check of hashes, task ids, leakage and denominators?
        Every number is read from the option-order audit, the integrity audit, the permutation experiment's files and the human-review scorer; nothing is computed in the browser.
      </PageHeader>

      <div className="panel grid grid-cols-2 gap-5 p-5 md:grid-cols-4">
        <Stat value={s ? `${fint(s.yes_no_tasks_with_yes_first)} / ${fint(s.yes_no_tasks)}` : oa.error ? "n/a" : "…"} label="Yes/no tasks list yes first" sub="position and answer word confounded" tone="amber" />
        <Stat value={t ? `${fint(t.pass ?? 0)} pass · ${fint(t.finding ?? 0)} findings` : ia.error ? "n/a" : "…"} label="Integrity checks" sub={t ? `${fint(t.note ?? 0)} notes` : undefined} tone="ok" />
        <Stat value={pr.data ? (permRun ? "run" : "not run") : pr.error ? "n/a" : "…"} label="Balanced permutation" tone={permRun ? "ok" : "bad"}
          sub={sub ? `${fint(sub.size)} ${sub.split} tasks${der ? `, ${fint(der.requests_per_model)} requests per model` : ""}` : undefined} />
        <Stat value={hr.data ? (hrRun ? `${fint(hr.data.data?.usable_reviewers)} reviewers` : "not run") : hr.error ? "n/a" : "…"} label="Blinded human review v2" tone={hrRun ? "ok" : "bad"}
          sub={hrRun ? "scored against the sealed key" : "needs people; no human result exists"} />
      </div>

      <div>
        <Tabs label="Answer order and integrity sections" value={tab} onChange={setTab} tabs={[
          { id: "order", label: "Option order" },
          { id: "permutation", label: "Permutation experiment", badge: pr.data && !permRun ? <Badge tone="bad">not run</Badge> : undefined },
          { id: "integrity", label: "Integrity" },
          { id: "human", label: "Human review", badge: hr.data && !hrRun ? <Badge tone="bad">not run</Badge> : undefined },
        ]} />
        <div role="tabpanel">
          {tab === "order" && <ReportGate r={oa} what="The option-order audit">{(d, rep) => <OptionOrder d={d} path={rep.path} />}</ReportGate>}
          {tab === "permutation" && <Permutation pr={pr} ps={ps} pm={pm} />}
          {tab === "integrity" && <ReportGate r={ia} what="The integrity audit">{(d, rep) => <Integrity d={d} path={rep.path} />}</ReportGate>}
          {tab === "human" && (
            <ReportGate r={hr} what="Blinded human review v2"
              absent={hr.data && (
                <NotRun title="Blinded human review v2">
                  No human result exists: <Mono>{hr.data.path}</Mono> has not been written. The review package (visibility, own answer, ambiguity, wording, then the
                  reference) is prepared under <Mono>{dirOf(hr.data.path)}/kit/</Mono> and needs people to complete it. Nothing on this site stands in for it.
                </NotRun>
              )}>
              {(d, rep) => (
                <Panel title="Blinded human review v2">
                  <Json value={Object.fromEntries(["usable_reviewers", "verdicts", "agreement"].filter((k) => k in d).map((k) => [k, (d as M)[k]]))} />
                  <SourceLine paths={[rep.path]} />
                </Panel>
              )}
            </ReportGate>
          )}
        </div>
      </div>
    </div>
  );
}

function OptionOrder({ d, path }: { d: M; path: string }) {
  const s = d.summary ?? {};
  const rules = Object.entries((d.rules ?? {}) as Record<string, M>);
  const tpl = (n: string): M => d.data?.all_tasks?.templates?.[n] ?? {};
  const held = Object.entries((d.held_out_replies ?? {}) as Record<string, M>);
  const classes = ["fixed_yes_no", "fixed_scale", "question_order", "shuffled"];
  const shuffledRows = held.map(([run, beh]) => ({ run, e: beh?.by_class?.shuffled?.wrong_answers_option_1 as M | undefined })).filter((r) => r.e);
  return (
    <div className="flex flex-col gap-5">
      <Panel eyebrow="Rules" title="How each template orders its options">
        <div className="mb-4 grid grid-cols-1 gap-x-8 gap-y-1 text-[13.5px] md:grid-cols-2">
          <KVRow k="Yes/no tasks listing yes first" v={<KofN k={s.yes_no_tasks_with_yes_first} n={s.yes_no_tasks} />} />
          <KVRow k="Answerable tasks with the reference at position 1" v={<KofN k={s.answerable_reference_at_position_1} n={s.answerable_tasks} />} />
          <KVRow k="Chance of position 1 (answerable)" v={fpct(s.answerable_chance_of_position_1)} />
          <KVRow k="Source code agrees with the rules" v={<YesNo v={s.source_agrees_with_rules} />} />
          <KVRow k="Random-order templates" v={fint((s.random_order_templates ?? []).length)} />
          <KVRow k="Fixed-order templates" v={fint((s.fixed_order_templates ?? []).length)} />
          <KVRow k="Templates in the data without a rule" v={(s.templates_in_data_without_a_rule ?? []).join(", ") || "none"} />
        </div>
        <Table dense rows={rules} rowKey={([n]) => n} cols={[
          { key: "t", label: "Template", render: ([n]) => <span className="whitespace-nowrap font-medium">{String(n).replace(/_/g, " ")}</span> },
          { key: "c", label: "Order rule", render: ([, r]) => <Badge tone={r.class === "shuffled" ? "ok" : "amber"}>{String(r.class).replace(/_/g, " ")}</Badge> },
          { key: "w", label: "Set in", render: ([, r]) => { const [file, fn] = String(r.where ?? "").split(/,\s*/); return <span className="whitespace-nowrap"><Mono className="text-fg">{fn ?? file}</Mono>{fn && <span className="block text-[12px] text-fg-dim">{file.split("/").pop()}</span>}</span>; } },
          { key: "h", label: "How the order is chosen", render: ([, r]) => <span className="text-[13px] text-fg-muted">{r.how}</span> },
          { key: "dl", label: "Distinct option lists", num: true, render: ([n]) => fint(tpl(n).distinct_option_lists) },
          { key: "p1", label: "Reference at position 1", num: true, render: ([n]) => <CellView c={tpl(n).reference_at_position_1 ? { value: tpl(n).reference_at_position_1.rate, n: tpl(n).reference_at_position_1.n, wilson95: tpl(n).reference_at_position_1.wilson95 } : null} /> },
          { key: "ch", label: "Chance", num: true, render: ([n]) => fpct(tpl(n).chance) },
        ]} caption={`Over ${String(d.data?.all_tasks?.label ?? "all tasks")}. Rules are read from the generator source and checked against the stored tasks.`} />
      </Panel>

      <Panel eyebrow="Observational" title="Stored held-out replies, random-order templates">
        <Table rows={shuffledRows} rowKey={(r) => r.run} empty="No held-out replies in the audit." cols={[
          { key: "r", label: "Replies", render: (r) => r.run },
          { key: "k", label: "Wrong answers on option 1", num: true, render: (r) => <KofN k={r.e!.k} n={r.e!.n} showPct={false} /> },
          { key: "e", label: "Expected if position-blind", num: true, render: (r) => fpct(r.e!.expected_if_position_blind, 0) },
          { key: "x", label: "Excess (points)", num: true, render: (r) => (isNum(r.e!.n) && r.e!.n < 5 ? <span className="text-fg-dim">too few</span> : fptsRaw(r.e!.excess_points)) },
          { key: "ci", label: "95% CI (points)", num: true, render: (r) => (isNum(r.e!.n) && r.e!.n < 5 ? <span className="text-fg-dim">too few</span> : <>{fciRawPts(r.e!.ci95_points)} {r.e!.n < 30 && <Badge tone="warn">n&lt;30</Badge>}</>) },
        ]} caption="A wrong answer that ignores position lands on option 1 with probability 1/(k-1) where the order is random. Each task was asked in one order, so this cannot separate position from content in yes/no or scale templates. Cells with fewer than 5 wrong answers are not interpreted." />
        <div className="mt-4">
          <Details summary="First-option rate by order rule, every held-out run">
            <Table dense rows={held.flatMap(([run, beh]) => classes.filter((c) => beh?.by_class?.[c]).map((c) => ({ run, c, g: beh.by_class[c] as M })))} rowKey={(r) => `${r.run}:${r.c}`} cols={[
              { key: "r", label: "Replies", render: (r) => r.run },
              { key: "c", label: "Order rule", render: (r) => r.c.replace(/_/g, " ") },
              { key: "m", label: "Answers matched", num: true, render: (r) => fint(r.g.answers_matched) },
              { key: "f", label: "First-option rate", num: true, render: (r) => <CellView c={r.g.first_option_rate ? { value: r.g.first_option_rate.rate, n: r.g.first_option_rate.n, wilson95: r.g.first_option_rate.wilson95 } : null} /> },
              { key: "e", label: "Expected if position-blind", num: true, render: (r) => fpct(r.g.expected_if_position_blind) },
              { key: "n", label: "Note", render: (r) => <span className="text-[13px] text-fg-dim">{r.g.note ?? ""}</span> },
            ]} />
          </Details>
        </div>
      </Panel>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <Panel eyebrow="Dataset" title="What an image-blind rule could score, per template">
          <Table dense maxHeight={420} rows={Object.entries((d.dataset_language_prior_audit ?? {}) as Record<string, M>)} rowKey={([k]) => k} cols={[
            { key: "t", label: "Template", render: ([k]) => <span className="whitespace-nowrap font-medium">{String(k).replace(/_/g, " ")}</span> },
            { key: "a", label: "Held-out prior accuracy", num: true, render: ([, v]) => fpct(v.held_out_prior_accuracy) },
            { key: "s", label: "Best strategy", render: ([, v]) => v.best_strategy ?? "n/a" },
            { key: "c", label: "Chance", num: true, render: ([, v]) => fpct(v.chance_accuracy) },
            { key: "g", label: "Gain over chance", num: true, render: ([, v]) => fsigned(isNum(v.gain_over_chance) ? v.gain_over_chance * 100 : null, 1) },
            { key: "f", label: "Flagged", render: ([, v]) => (v.flagged ? <Badge tone="warn">flagged</Badge> : <span className="text-fg-dim">no</span>) },
          ]} caption="Gain over chance in points." />
        </Panel>
        <Panel eyebrow="Dataset" title="Position learned on development, tested on test">
          <Table dense maxHeight={420} rows={Object.entries((d.cross_split_position_prior ?? {}) as Record<string, M>)} rowKey={([k]) => k} cols={[
            { key: "t", label: "Template", render: ([k]) => <span className="whitespace-nowrap font-medium">{String(k).replace(/_/g, " ")}</span> },
            { key: "p", label: "Position learned", num: true, render: ([, v]) => fint(v.position_learned_on_dev) },
            { key: "a", label: "Test accuracy", num: true, render: ([, v]) => <CellView c={v.test_accuracy ? { value: v.test_accuracy.rate, n: v.test_accuracy.n, wilson95: v.test_accuracy.wilson95 } : null} /> },
            { key: "c", label: "Chance", num: true, render: ([, v]) => fpct(v.chance) },
            { key: "g", label: "Gain (points)", num: true, render: ([, v]) => fsigned(isNum(v.gain_over_chance) ? v.gain_over_chance * 100 : null, 1) },
          ]} />
        </Panel>
      </div>
      <Panel eyebrow="Prompt and parser" title="How options reach the model and how replies are read">
        <div className="grid grid-cols-1 gap-x-8 gap-y-1 text-[13.5px] md:grid-cols-2">
          {Object.entries((d.prompt_and_parser ?? {}) as Record<string, unknown>).map(([k, v]) => <KVRow key={k} k={k.replace(/_/g, " ")} v={typeof v === "boolean" ? <YesNo v={v} good={false} /> : String(v)} />)}
          {Object.entries((d.overlaps ?? {}) as Record<string, unknown>).map(([k, v]) => <KVRow key={k} k={`overlap: ${k.replace(/_/g, " ")}`} v={fint(v)} />)}
        </div>
        <SourceLine paths={[path]} />
      </Panel>
    </div>
  );
}


type R = { data: { present: boolean; path: string; data: any } | null; error: string | null; loading: boolean };

function Permutation({ pr, ps, pm }: { pr: R; ps: R; pm: R }) {
  if (pr.error) return <Unavailable error={pr.error} what="The permutation results" />;
  const sub = ps.data?.data as M | null | undefined;
  const audit = pm.data?.data as M | null | undefined;
  const designDoc = ps.data?.path ? `${dirOf(ps.data.path)}/DESIGN.md` : null;
  return (
    <div className="flex flex-col gap-5">
      {pr.data && !pr.data.present ? (
        <NotRun title="Balanced permutation experiment">
          <Mono>{pr.data.path}</Mono> does not exist: no model has answered the permuted requests, so no causal effect of option position is measured anywhere on this site.
          The stored design and the request-manifest audit are shown below{designDoc ? <> (design document: <Mono>{designDoc}</Mono>)</> : null}.
        </NotRun>
      ) : pr.data?.present ? <PermutationResults d={pr.data.data} path={pr.data.path} /> : null}

      <Panel eyebrow="Design" title="Development subset for the permutation experiment">
        {ps.error ? <Unavailable error={ps.error} what="The permutation subset" /> : !sub ? <Note>{ps.data ? `Not in this checkout: ${ps.data.path}` : "Loading…"}</Note> : (
          <>
            <div className="mb-4 grid grid-cols-1 gap-x-8 gap-y-1 text-[13.5px] md:grid-cols-2">
              <KVRow k="Subset" v={<Mono>{sub.name}</Mono>} />
              <KVRow k="Split · seed" v={`${sub.split} · ${fint(sub.seed)}`} />
              <KVRow k="Tasks" v={fint(sub.size)} />
              <KVRow k="Base scenes" v={fint(sub.composition?.base_scenes)} />
              <KVRow k="Original requests per model and condition" v={fint(sub.composition?.requests_per_model)} />
              <KVRow k="Roles" v={Object.entries(sub.composition?.by_role ?? {}).map(([k, v]) => `${k} ${v}`).join(" · ") || "n/a"} />
              <KVRow k="Task ids sha256" v={<Mono>{sub.task_ids_sha256}</Mono>} />
              <KVRow k="Dataset tasks sha256" v={<Mono>{sub.dataset_tasks_sha256}</Mono>} />
              <KVRow k="Excluded subsets" v={(sub.excluded_subsets ?? []).join(", ") || "none"} />
              <KVRow k="Overlap with other subsets" v={Object.entries(sub.overlap_with ?? {}).map(([k, v]) => `${k}: ${v} tasks`).join("; ") || "none"} />
              <KVRow k="Shortfalls" v={Object.keys(sub.shortfalls ?? {}).length ? JSON.stringify(sub.shortfalls) : "none"} />
            </div>
            <Table dense rows={Object.entries((sub.design ?? {}) as Record<string, M>)} rowKey={([k]) => k} cols={[
              { key: "c", label: "Cell", render: ([k]) => k.replace(/_/g, " ") },
              { key: "t", label: "Templates", render: ([, v]) => <span className="text-[13px]">{(v.templates ?? []).join(", ")}</span> },
              { key: "n", label: "Tasks drawn", num: true, render: ([, v]) => (isNum(v.per_template) ? `${v.per_template} per template` : isNum(v.per_reference) ? `${v.per_reference} per reference answer` : "n/a") },
              { key: "o", label: "Tasks in subset", num: true, render: ([k]) => fint(sub.composition?.by_order_class?.[k === "yes_no" ? "fixed_yes_no" : k === "scale" ? "fixed_scale" : k]) },
            ]} />
            <SourceLine paths={[ps.data?.path]} />
          </>
        )}
      </Panel>

      <Panel eyebrow="Prepared" title="Request manifest audit">
        {pm.error ? <Unavailable error={pm.error} what="The manifest audit" /> : !audit ? <Note>{pm.data ? `Not in this checkout: ${pm.data.path}` : "Loading…"}</Note> : (
          <>
            {audit.derivation && (
              <div className="mb-4 grid grid-cols-1 gap-x-8 gap-y-1 text-[13.5px] md:grid-cols-2">
                <KVRow k="Models" v={(audit.derivation.models ?? []).join(", ")} />
                <KVRow k="Conditions" v={(audit.derivation.conditions ?? []).join(", ")} />
                <KVRow k="Originals per condition" v={<>{fint(audit.derivation.originals_per_condition)} <span className="text-[12px] text-fg-dim">({audit.derivation.originals_formula})</span></>} />
                <KVRow k="Repeats per condition" v={fint(audit.derivation.repeats_per_condition)} />
                <KVRow k="Requests per model" v={fint(audit.derivation.requests_per_model)} />
                <KVRow k="Requests, all models" v={fint(audit.derivation.requests_all_models)} />
              </div>
            )}
            <Table dense rows={Object.entries((audit.checks ?? {}) as Record<string, M>)} rowKey={([k]) => k} cols={[
              { key: "c", label: "Check", render: ([k]) => k.replace(/^\d+_/, "").replace(/_/g, " ") },
              { key: "p", label: "Result", render: ([, v]) => (v.pass === true ? <StatusPill status="pass" /> : v.pass === false ? <StatusPill status="fail" /> : <span className="text-fg-dim">n/a</span>) },
              { key: "d", label: "Detail", render: ([, v]) => <Details summary="stored detail"><Json value={Object.fromEntries(Object.entries(v).filter(([x]) => x !== "pass"))} maxHeight={260} /></Details> },
            ]} caption="Checks on the prepared request plan and its dry-run records. A failed check is shown as stored; it is not a model result." />
            {audit.manifest_files && (
              <div className="mt-4">
                <Table dense rows={Object.entries(audit.manifest_files as Record<string, M>)} rowKey={([k]) => k} cols={[
                  { key: "f", label: "Manifest file", render: ([k]) => <Mono>{k}</Mono> },
                  { key: "r", label: "Rows / expected", num: true, render: ([, v]) => <>{fint(v.rows)} / {fint(v.expected)} {v.rows !== v.expected && <Badge tone="bad">differs</Badge>}</> },
                  { key: "o", label: "Originals", num: true, render: ([, v]) => fint(v.originals) },
                  { key: "rp", label: "Repeats", num: true, render: ([, v]) => fint(v.repeats) },
                ]} />
              </div>
            )}
            <SourceLine paths={[pm.data?.path]} />
          </>
        )}
      </Panel>
    </div>
  );
}

function PermutationResults({ d, path }: { d: M; path: string }) {
  const rows = Object.entries((d.models ?? {}) as Record<string, M>).flatMap(([run, m]) => ["image", "image_withheld"].flatMap((cond) =>
    Object.entries((m?.[cond]?.by_class ?? {}) as Record<string, M>).map(([cls, g]) => ({ run, cond, cls, g }))));
  return (
    <Panel eyebrow="Results" title="Balanced permutation experiment">
      <Table dense rows={rows} rowKey={(r) => `${r.run}:${r.cond}:${r.cls}`} cols={[
        { key: "m", label: "Model", render: (r) => <ModelName id={r.run} /> },
        { key: "c", label: "Condition", render: (r) => r.cond.replace(/_/g, " ") },
        { key: "l", label: "Option list", render: (r) => r.cls.replace(/_/g, " ") },
        { key: "q", label: "Questions (tasks) in every order", num: true, render: (r) => (r.g.first_option_rate?.n ? `${fint(r.g.first_option_rate.questions)} (${fint(r.g.first_option_rate.tasks)})` : "0") },
        { key: "ch", label: "Answer changed across orders", num: true, render: (r) => (r.g.answer_changed_across_orders?.n ? fpct(r.g.answer_changed_across_orders.rate, 0) : "n/a") },
        { key: "f", label: "First-option rate", num: true, render: (r) => (r.g.first_option_rate?.n ? fpct(r.g.first_option_rate.rate, 0) : "n/a") },
        { key: "e", label: "Expected", num: true, render: (r) => (r.g.first_option_rate?.n ? fpct(r.g.first_option_rate.expected_if_position_blind, 0) : "n/a") },
        { key: "x", label: "Excess (points)", num: true, render: (r) => (r.g.first_option_rate?.n ? fptsRaw(r.g.first_option_rate.excess_points) : "n/a") },
        { key: "ci", label: "95% CI", num: true, render: (r) => (r.g.first_option_rate?.n ? fciRawPts(r.g.first_option_rate.excess_ci95_points) : "n/a") },
        { key: "s", label: "Same option in every order", num: true, render: (r) => (r.g.same_option_in_every_order?.n ? fpct(r.g.same_option_in_every_order.rate, 0) : "n/a") },
      ]} caption="Development tasks only; one run per model. Rates are question-weighted; intervals resample scenes. A position effect is stated only where the interval excludes zero." />
      <SourceLine paths={[path]} />
    </Panel>
  );
}

function Integrity({ d, path }: { d: M; path: string }) {
  const t = d.tally ?? {};
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center gap-2 text-[13.5px]">
        <StatusPill status="pass" /> <span className="tabular text-fg">{fint(t.pass ?? 0)}</span>
        <StatusPill status="finding" /> <span className="tabular text-fg">{fint(t.finding ?? 0)}</span>
        <StatusPill status="note" /> <span className="tabular text-fg">{fint(t.note ?? 0)}</span>
        <span className="ml-2 text-fg-dim">tasks sha256 <Mono>{d.tasks_sha256}</Mono></span>
      </div>
      {Object.entries((d.sections ?? {}) as Record<string, M[]>).map(([sec, checks]) => (
        <Panel key={sec} title={sec}>
          <Table dense rows={checks} rowKey={(c, i) => `${i}:${c.check}`} cols={[
            { key: "c", label: "Check", render: (c) => c.check },
            { key: "s", label: "Status", render: (c) => <StatusPill status={c.status} /> },
            { key: "e", label: "Evidence", render: (c) => <span className="text-[13.5px]">{c.evidence}</span> },
            { key: "d", label: "Detail", render: (c) => (c.detail ? <Details summary="stored detail"><Json value={c.detail} maxHeight={280} /></Details> : <span className="text-fg-dim">none</span>) },
          ]} />
        </Panel>
      ))}
      <Panel eyebrow="Origins" title="Pre-specified results and post-hoc discoveries">
        <Table rows={(d.findings_by_origin ?? []) as M[]} rowKey={(_f, i) => `${i}`} cols={[
          { key: "o", label: "Origin", render: (f) => <Badge tone={f.origin === "pre-specified" ? "ok" : f.origin === "post hoc" ? "warn" : "info"}>{f.origin}</Badge> },
          { key: "f", label: "Finding", render: (f) => f.finding },
          { key: "b", label: "Basis", render: (f) => <span className="text-[13.5px] text-fg-muted">{f.basis}</span> },
        ]} />
        <p className="mt-2 text-[12.5px] text-fg-dim">Post-hoc findings were found while inspecting replies or during the audits; they are reported as such, not as confirmed by a pre-specified test.</p>
        <SourceLine paths={[path]} />
      </Panel>
    </div>
  );
}
