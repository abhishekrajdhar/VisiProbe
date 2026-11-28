import { useState } from "react";
import { CellView, Details, dirOf, KVRow, fciRawPts, fint, fpct, fptsRaw, fsigned, isNum, Json, KofN, Mono, NotRun, pval, ReportGate, SourceLine, StatusPill, Table, Tabs,
  useReport, YesNo, ModelName } from "../components/results/common";
import { Badge, Note, PageHeader, Panel, Stat, Unavailable, ReportLink } from "../components/ui";
import { fixed } from "../lib/labels";

type M = Record<string, any>;

// The blinded human review, as the scorer wrote it. Every count is read from its file; nothing is computed here beyond summing a row.
function HumanReview({ d, path }: { d: M; path: string }) {
  const reviewers = Object.entries((d.per_reviewer ?? {}) as Record<string, M>);
  const verdicts = Object.entries((d.verdicts ?? {}) as Record<string, number>);
  const items = Object.keys(d.items ?? {}).length;
  const agreement = Object.values((d.agreement ?? {}) as Record<string, M>);
  const est = (e?: M) => (e && isNum(e.value) ? `${e.value.toFixed(2)}${Array.isArray(e.ci95) ? ` [${e.ci95[0].toFixed(2)}, ${e.ci95[1].toFixed(2)}]` : ""}` : "n/a");
  const rest = (o: M, known: string[]) => Object.entries(o ?? {}).filter(([k]) => !known.includes(k)).reduce((s, [, v]) => s + Number(v), 0);
  const b5 = (d.agreement ?? {}).reference_judgement as M | undefined;
  const kappa = b5?.cohen_kappa ?? b5?.fleiss_kappa;
  const unsupported = verdicts.filter(([k]) => !k.startsWith("supported")).reduce((s, [, n]) => s + Number(n), 0);
  return (
    <Panel eyebrow="Item check · not a human baseline" title="Blinded human review v2">
      <Note tone="warn">{fint(d.usable_reviewers)} reviewers checked the {fint(items)} geometric items of the held-out subset: visibility, their own answer, ambiguity and wording
        first, the reference only afterwards. Two people are a check on items, not a human baseline for the benchmark. With two reviewers an item is “supported” only if both gave the
        reference as their own answer and both judged it correct; a “split” item is a disagreement between two people and does not say which of them is right. Who the reviewers are
        in relation to the project is recorded in <Mono>{dirOf(dirOf(path))}/responses/NOTES.md</Mono>. That they are independent of the project and worked separately is the project
        owner's statement; the stored files do not establish it. This is a check of items and references, not a test of any model.</Note>
      <div className="mt-3">
        <Table dense rows={verdicts} rowKey={([k]) => k} caption="Item verdicts under the rule fixed before any response" cols={[
          { key: "v", label: "Verdict", render: ([k]) => k },
          { key: "n", label: "Items", num: true, render: ([, n]) => fint(n) },
        ]} />
      </div>
      <div className="mt-3">
        <Table dense rows={reviewers} rowKey={([r]) => r} caption="Per reviewer" cols={[
          { key: "r", label: "Reviewer", render: ([r]) => <Mono>{r}</Mono> },
          { key: "i", label: "Items", num: true, render: ([, v]) => fint(v.items_complete) },
          { key: "own", label: "Own answer, answerable items: agrees / another option / cannot tell", render: ([, v]) =>
            `${fint(v.own_answer_outcomes?.agrees ?? 0)} / ${fint(v.own_answer_outcomes?.other_option ?? 0)} / ${fint(v.own_answer_outcomes?.cannot ?? 0)}` },
          { key: "ref", label: "Reference judged correct / incorrect / cannot tell", render: ([, v]) =>
            `${fint(v.reference_judgement?.correct ?? 0)} / ${fint(v.reference_judgement?.incorrect ?? 0)} / ${fint(rest(v.reference_judgement, ["correct", "incorrect"]))}` },
          { key: "s", label: "Median seconds per item", num: true, render: ([, v]) => fint(v.median_seconds_per_item) },
        ]} />
      </div>
      {agreement.length > 0 && (
        <div className="mt-3">
          <Table dense rows={agreement} rowKey={(e) => String(e.label)} caption="Agreement between the reviewers (95% intervals from item-bootstrap draws)" cols={[
            { key: "q", label: "Question", render: (e) => String(e.label) },
            { key: "p", label: "Agreement (share of items)", render: (e) => est(e.percent_agreement) },
            { key: "k", label: "Kappa", render: (e) => est(e.cohen_kappa ?? e.fleiss_kappa) },
            { key: "a", label: "Gwet's AC1", render: (e) => est(e.gwet_ac1) },
          ]} />
        </div>
      )}
      {b5 && isNum(b5.percent_agreement?.value) && isNum(kappa?.value) && (
        <p className="mt-3 text-[13px] leading-relaxed text-fg">The reviewers agree on whether the reference is correct in {fixed(100 * b5.percent_agreement.value, 0)}% of items, with a
          kappa of {kappa.value.toFixed(2)}. {kappa.value < 0.4 ? "That agreement is low, so the verdicts above rest on two people who often disagree." : ""}</p>
      )}
      <p className="mt-3 text-[13px] leading-relaxed text-fg-dim">{unsupported > 0 ? `The ${fint(unsupported)} items not supported by both reviewers stay in the frozen benchmark as they are; they are candidates for adjudication or for a new benchmark version. ` : ""}The frozen benchmark is not
        edited and no score is recomputed without those items. The per-item verdicts, and the comparison with each system's answers made after unblinding, are in the results report beside the file below.</p>
      <SourceLine paths={[path, `${dirOf(path)}/HUMAN_REVIEW_RESULTS.md`]} />
    </Panel>
  );
}
type Tab = "order" | "permutation" | "integrity" | "human";

export default function AnswerOrder() {
  const oa = useReport("option_order_audit");
  const ia = useReport("integrity_audit");
  const pr = useReport("permutation_results");
  const ps = useReport("permutation_subset");
  const pm = useReport("permutation_manifest_audit");
  const probe = useReport("claude_agent_probe");
  const ca = useReport("phase6_claim_audit");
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
        actions={<><ReportLink id="option-order">Option-order audit</ReportLink><ReportLink id="integrity">Integrity report</ReportLink><ReportLink id="permutation-design">Experiment design</ReportLink>{permRun && <ReportLink id="permutation-results">Experiment results</ReportLink>}</>}>
        Is the benchmark free of answer-order shortcuts, and do the stored results hold up to a check of hashes, task ids, leakage and denominators?
        Every number is read from the option-order audit, the integrity audit, the permutation experiment's files and the human-review scorer; nothing is computed in the browser.
      </PageHeader>

      <div className="panel grid grid-cols-2 gap-5 p-5 md:grid-cols-4">
        <Stat value={s ? `${fint(s.yes_no_tasks_with_yes_first)} / ${fint(s.yes_no_tasks)}` : oa.error ? "n/a" : "…"} label="Yes/no tasks list yes first" sub="position and answer word confounded" tone="amber" />
        <Stat value={t ? `${fint(t.pass ?? 0)} pass · ${fint(t.finding ?? 0)} findings` : ia.error ? "n/a" : "…"} label="Integrity checks" sub={t ? `${fint(t.note ?? 0)} notes` : undefined} tone="ok" />
        <Stat value={pr.data ? (permRun ? "run" : "not run") : pr.error ? "n/a" : "…"} label="Balanced permutation" tone={permRun ? "ok" : "bad"}
          sub={sub ? `${fint(sub.size)} ${sub.split} tasks${der ? `, ${fint(der.requests_per_model)} requests per model` : ""}` : undefined} />
        <Stat value={hr.data ? (hrRun ? `${fint(hr.data.data?.usable_reviewers)} reviewers` : "no result") : hr.error ? "n/a" : "…"} label="Blinded human review v2" tone={hrRun ? "ok" : "bad"}
          sub={hrRun ? "scored against the sealed key" : "nothing scored; no human result exists"} />
      </div>

      <div>
        <Tabs label="Answer order and integrity sections" value={tab} onChange={setTab} tabs={[
          { id: "order", label: "Option order" },
          { id: "permutation", label: "Permutation experiment", badge: pr.data && !permRun ? <Badge tone="bad">not run</Badge> : undefined },
          { id: "integrity", label: "Integrity" },
          { id: "human", label: "Human review", badge: hr.data && !hrRun ? <Badge tone="bad">no result</Badge> : undefined },
        ]} />
        <div role="tabpanel">
          {tab === "order" && <ReportGate r={oa} what="The option-order audit">{(d, rep) => <OptionOrder d={d} path={rep.path} />}</ReportGate>}
          {tab === "permutation" && <Permutation pr={pr} ps={ps} pm={pm} probe={probe} ca={ca} />}
          {tab === "integrity" && <ReportGate r={ia} what="The integrity audit">{(d, rep) => <Integrity d={d} path={rep.path} />}</ReportGate>}
          {tab === "human" && (
            <ReportGate r={hr} what="Blinded human review v2"
              absent={hr.data && (
                <NotRun title="Blinded human review v2" label="no result">
                  No human result exists: <Mono>{hr.data.path}</Mono> has not been written, because nothing has been scored. The review package (visibility, own answer,
                  ambiguity, wording, then the reference) is under <Mono>{dirOf(dirOf(hr.data.path))}/kit/</Mono>. Who has been given it and which response files are back is
                  recorded in <Mono>{dirOf(dirOf(hr.data.path))}/responses/NOTES.md</Mono>; a response file is not a result. Nothing on this site stands in for it.
                </NotRun>
              )}>
              {(d, rep) => <HumanReview d={d as M} path={rep.path} />}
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

function Permutation({ pr, ps, pm, probe, ca }: { pr: R; ps: R; pm: R; probe: R; ca: R }) {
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
      ) : pr.data?.present ? <PermutationResults d={pr.data.data} path={pr.data.path} audit={ca.data?.present ? ca.data.data : undefined} auditPath={ca.data?.present ? ca.data.path : undefined} /> : null}
      {probe.data?.present && <ClaudeProbe d={probe.data.data} path={probe.data.path} />}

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

function PermutationResults({ d, path, audit, auditPath }: { d: M; path: string; audit?: M; auditPath?: string }) {
  const rows = Object.entries((d.models ?? {}) as Record<string, M>).flatMap(([run, m]) => ["image", "image_withheld"].flatMap((cond) =>
    Object.entries((m?.[cond]?.by_class ?? {}) as Record<string, M>).map(([cls, g]) => ({ run, cond, cls, g }))));
  // Holm's adjustment over all estimable cells is read from the claim audit's file, never computed here.
  const pe = (audit?.permutation_experiment ?? {}) as M;
  const holm = new Map<string, number>(((pe.primary_cells ?? []) as M[]).filter((c) => c.estimable).map((c) => [`${c.run}:${c.condition}:${c.list}`, c.holm_over_all_estimable_cells]));
  const tiers = { all: pe.cells_estimable, ci: pe.cells_report_interval_excludes_zero, p: pe["of_them_sign_flip_p_below_0.05"], holm: pe["of_them_holm_below_0.05"] };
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
        { key: "p", label: "Sign-flip p", num: true, render: (r) => (r.g.first_option_rate?.n ? pval(r.g.first_option_rate.sign_flip_p) : "n/a") },
        { key: "h", label: "Holm p (all rows)", num: true, render: (r) => pval(holm.get(`${r.run}:${r.cond}:${r.cls}`)) },
        { key: "s", label: "Same option in every order", num: true, render: (r) => (r.g.same_option_in_every_order?.n ? fpct(r.g.same_option_in_every_order.rate, 0) : "n/a") },
      ]} caption="Development tasks only; one run per model; exploratory, not a benchmark score. Rates are question-weighted; intervals resample scenes. A position effect is stated only where the interval excludes zero, and nothing is adjusted for the number of rows." />
      <div className="mt-3 flex flex-col gap-2">
        <Note><b className="text-fg">How to read it.</b> A model whose choice ignores position picks the first-listed option at the expected rate. A rate above it is a preference
          for the first-listed option; a rate below it, with two options, is a preference for the second-listed one. The same question, image, option set, prompt and settings are
          used for every order of a task, so a difference between orders is an effect of the order.</Note>
        {audit && <Note><b className="text-fg">How strong each row is.</b> Three readings, which are not the same set of rows. The experiment's own rule is the interval alone, unadjusted:
          it excludes zero in {fint(tiers.ci)} of {fint(tiers.all)} rows that can be estimated. In {fint(tiers.p)} of those the sign-flip test over scenes also gives p &lt; 0.05,
          and {fint(tiers.holm)} of those stay below 0.05 after Holm's adjustment over all estimable rows (added by the claim audit after the run, not part of the design). Rows
          outside that last group are weaker and exploratory. The test draws 20,000 sign assignments, so the smallest p it can return is 1/20001: a bound, not an exact probability.</Note>}
        <Note><b className="text-fg">What the repeat shows.</b> Each dataset-order request was sent a second time unchanged. Identical replies mean the requests are reproducible;
          the repeat by itself says nothing about why an answer changes between orders.</Note>
        <Note tone="warn"><b className="text-fg">What it changes.</b> Every v3 yes/no question lists “yes” first. Where a model's reply follows the position (the full report
          gives each question type; it is not one rule), its held-out yes/no answers, and the clearance scores and passage error counts built on them, are confounded with option
          position. Those scores are kept as measured. This does not show that a model cannot judge a gap.</Note>
        <Note>Three open-weight configurations took part. Claude Opus 5.5 did not: its arm is configured and switched off.</Note>
      </div>
      <SourceLine paths={[path, auditPath]} />
    </Panel>
  );
}

/** Kept apart on purpose: the agent-harness probe is not the Claude arm of the permutation experiment. */
function ClaudeProbe({ d, path }: { d: M; path: string }) {
  return (
    <Panel eyebrow="Separate · exploratory" title="Claude agent probe (not part of the permutation experiment)">
      <Note tone="warn">Claude Opus 5.5 answered through Claude Code agents, not through the benchmark's API request. These counts are not benchmark results, are not included in the
        table above, and are not comparable with it.</Note>
      <dl className="mt-3">
        <KVRow k="Development tagged-robot tasks, each in both option orders" v={<>{fint(d.tasks)} tasks, {fint(d.requests)} requests, {fint(d.replies)} replies; no repeat</>} />
        <KVRow k="Tasks answered in both orders" v={fint(d.tasks_answered_in_both_orders)} />
        <KVRow k="Same answer in both orders" v={fint(d.of_them_same_answer)} />
        <KVRow k="Changed to the first-listed option" v={fint(d.of_them_changed_to_the_first_listed)} />
        <KVRow k="Changed to the second-listed option" v={fint(d.of_them_changed_to_the_second_listed)} />
      </dl>
      <p className="mt-3 text-[13px] leading-relaxed text-fg-dim">With no repeat, a single changed answer may be ordinary variation; only a consistent direction of the changes would point
        to position. Whatever these counts show, they do not establish option-order robustness, or the lack of it, for the benchmark's API inference path, and they do not replace a
        controlled Claude API permutation experiment.</p>
      <div className="mt-2 flex flex-wrap gap-2"><ReportLink id="claude-probe-results">Probe results</ReportLink><ReportLink id="claude-probe-design">Probe design</ReportLink></div>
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
