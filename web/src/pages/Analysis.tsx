import { useEffect, useMemo, useState } from "react";
import { colorFor, GroupedBars, HBars } from "../components/charts";
import { Badge, cx, Empty, Loading, Note, PageHeader, Panel, RunKind, Segmented, Unavailable, ReportLink } from "../components/ui";
import { useSelection } from "../hooks/useSelection";
import { CATEGORY_LABELS, CATEGORY_ORDER, DIFFICULTY_ORDER, FAILURE_LABELS, OUTCOME_LABELS, pct, runLabel, type Cell } from "../lib/labels";
import { api, type ResultsSummary } from "../services/api";

interface Run { key: string; folder: string; run_id: string; simulated: boolean; blind: boolean; split?: string; m: Record<string, any>; row: Record<string, any> }

/** Load every results folder made on the selected dataset (stored numbers only). */
function useRuns(ids: string[]) {
  const [state, setState] = useState<{ data: Record<string, ResultsSummary>; error: string | null; loading: boolean }>({ data: {}, error: null, loading: false });
  useEffect(() => {
    let off = false;
    if (!ids.length) { setState({ data: {}, error: null, loading: false }); return; }
    setState((s) => ({ ...s, loading: true }));
    Promise.all(ids.map((id) => api.resultsOne(id).then((r) => [id, r] as const)))
      .then((xs) => { if (!off) setState({ data: Object.fromEntries(xs), error: null, loading: false }); })
      .catch((e) => { if (!off) setState({ data: {}, error: String(e.message ?? e), loading: false }); });
    return () => { off = true; };
  }, [ids.join("|")]);
  return state;
}

const cellOf = (c: any): Cell | null => (c && typeof c === "object" && "value" in c ? (c as Cell) : null);

export default function Analysis() {
  const sel = useSelection();
  const folders = sel.resultsForDataset;
  const loaded = useRuns(folders.map((f) => f.id));
  const runs: Run[] = useMemo(() => Object.entries(loaded.data).flatMap(([folder, s]) =>
    s.summary.leaderboard.map((row) => ({
      key: `${folder}:${row.run_id}`, folder, run_id: row.run_id, simulated: !!row.simulated, blind: !!row.blind,
      split: s.runs[row.run_id]?.split, m: s.metrics[row.run_id] ?? {}, row: row as Record<string, any>,
    }))), [loaded.data]);

  // default: real runs shown the image, on the held-out split when there is one
  const [picked, setPicked] = useState<string[]>([]);
  useEffect(() => {
    const real = runs.filter((r) => !r.blind && !r.simulated);
    const pool = real.length ? real : runs.filter((r) => !r.blind);
    const test = pool.filter((r) => r.split === "test");
    setPicked((test.length ? test : pool).map((r) => r.key));
  }, [runs]);
  const shown = runs.filter((r) => picked.includes(r.key));
  const [family, setFamily] = useState("geometric_reasoning");
  const [corrected, setCorrected] = useState<"raw" | "corrected">("raw");

  return (
    <div>
      <PageHeader eyebrow="04 · Analyze · visual AI intelligence center" title="What the results show"
        actions={<><ReportLink id="final">Final report</ReportLink><ReportLink id="cross-model">Cross-model report</ReportLink></>}>
        Every chart is drawn from the stored metrics of the selected dataset's evaluations. Choose the runs to compare and a task family
        to focus on; intervals are 95% where the evaluation code stored them, and cells with fewer than 30 tasks are flagged.
      </PageHeader>
      {sel.error && <Unavailable error={sel.error} what="The selection" />}
      {loaded.error && <Unavailable error={loaded.error} what="Stored results" />}
      {!folders.length && sel.datasetId && <Empty>No evaluation of this dataset yet. Run one on the Evaluation page, or choose VisiProbe v3 in the top bar to see the stored held-out results.</Empty>}
      {loaded.loading && !runs.length && <Loading label="Reading stored metrics" />}
      {runs.length > 0 && (
        <>
          <Panel className="mb-4" eyebrow="Runs" title="Compare">
            <div className="flex flex-wrap gap-1.5">
              {runs.map((r, i) => {
                const on = picked.includes(r.key);
                return (
                  <button key={r.key} onClick={() => setPicked(on ? picked.filter((x) => x !== r.key) : [...picked, r.key])} aria-pressed={on}
                    className={cx("flex items-center gap-2 rounded-full py-1 pl-1.5 pr-3 text-[13px] ring-1 ring-inset", on ? "bg-white/[0.07] text-fg ring-line-strong" : "text-fg-dim ring-line hover:text-fg")}>
                    <span className="h-3 w-3 rounded-full" style={{ background: on ? colorFor(r.run_id, i) : "transparent", border: `1px solid ${colorFor(r.run_id, i)}` }} />
                    {runLabel(r.run_id)}
                    {r.simulated && <Badge tone="warn">sim</Badge>}{r.split && <span className="font-mono text-[11.5px] text-fg-dim">{r.split}</span>}
                  </button>
                );
              })}
            </div>
          </Panel>
          {shown.length === 0 ? <Empty>Select at least one run.</Empty> : (
            <>
              <Insights runs={runs} shown={shown} />
              <div className="mt-4 grid gap-4 xl:grid-cols-2">
                <Panel eyebrow="Accuracy by model" title="Overall (correct answer, or abstention when the evidence is missing)">
                  <HBars percent data={shown.map((r, i) => ({ label: runLabel(r.run_id), value: cellOf(r.m.overall)?.value ?? 0, color: colorFor(r.run_id, i) }))}
                    caption={<>Intervals: {shown.map((r) => { const c = cellOf(r.m.overall); return c?.ci95 ? `${runLabel(r.run_id)} [${pct(c.ci95[0], 0)}, ${pct(c.ci95[1], 0)}] n=${c.n}` : null; }).filter(Boolean).join(" · ")}</>} />
                </Panel>
                <Panel eyebrow="Accuracy by task family" title="Recognition control and four reasoning capabilities"
                  actions={<Segmented label="Scale" value={corrected} onChange={setCorrected} options={[{ value: "raw", label: "Raw" }, { value: "corrected", label: "Chance-corrected" }]} />}>
                  <FamilyChart shown={shown} corrected={corrected === "corrected"} />
                </Panel>
              </div>
              <FamilyFocus shown={shown} family={family} setFamily={setFamily} />
              <div className="mt-4 grid gap-4 xl:grid-cols-2">
                <ImageWithheld runs={runs} shown={shown} />
                <Uncertainty shown={shown} />
              </div>
              <div className="mt-4 grid gap-4 xl:grid-cols-2">
                <Outcomes shown={shown} />
                <Failures shown={shown} folders={loaded.data} />
              </div>
              <Calibration shown={shown} />
            </>
          )}
        </>
      )}
    </div>
  );
}

function FamilyChart({ shown, corrected }: { shown: Run[]; corrected: boolean }) {
  const missing = corrected ? shown.filter((r) => !r.m.chance_corrected) : [];
  const data = CATEGORY_ORDER.map((c) => {
    const row: Record<string, any> = { label: CATEGORY_LABELS[c] };
    for (const r of shown) {
      if (corrected) {
        const cc = c === "recognition_control" ? r.m.chance_corrected?.recognition_control : r.m.chance_corrected?.by_category?.[c];
        row[r.key] = cc?.chance_corrected ?? null; row[`${r.key}__n`] = cc?.n;
      } else {
        const cell = cellOf(r.m.by_category?.[c]);
        row[r.key] = cell?.value ?? null; row[`${r.key}__n`] = cell?.n; row[`${r.key}__ci`] = cell?.ci95;
      }
    }
    return row;
  });
  return (
    <>
      <GroupedBars data={data} series={shown.map((r, i) => ({ key: r.key, name: runLabel(r.run_id), color: colorFor(r.run_id, i) }))} errorBars={!corrected}
        domain={corrected ? [-0.2, 1] : [0, 1]} caption={corrected ? "0 = guessing, 1 = perfect: capabilities offer 2 to 5 options, so raw accuracies are not on one scale." : "Error bars: Wilson 95% intervals as stored."} />
      {missing.length > 0 && <Note tone="warn">Chance-corrected values are not stored for {missing.map((r) => runLabel(r.run_id)).join(", ")} (earlier metrics version).</Note>}
    </>
  );
}

function FamilyFocus({ shown, family, setFamily }: { shown: Run[]; family: string; setFamily: (f: string) => void }) {
  const data = DIFFICULTY_ORDER.map((d) => {
    const row: Record<string, any> = { label: d };
    for (const r of shown) {
      const cell = cellOf(r.m.by_category_and_difficulty?.[family]?.[d]);
      row[r.key] = cell?.value ?? null; row[`${r.key}__n`] = cell?.n; row[`${r.key}__ci`] = cell?.ci95;
    }
    return row;
  });
  return (
    <Panel className="mt-4" eyebrow="Task family focus" title={`${CATEGORY_LABELS[family]}: by scene complexity, and against the recognition control`}
      actions={<div className="flex flex-wrap gap-1">{CATEGORY_ORDER.map((c) => (
        <button key={c} onClick={() => setFamily(c)} aria-pressed={family === c} className={cx("rounded-full px-2.5 py-1 text-[13px] ring-1 ring-inset", family === c ? "bg-cyan/15 text-fg ring-cyan/40" : "text-fg-dim ring-line hover:text-fg")}>{CATEGORY_LABELS[c]}</button>
      ))}</div>}>
      <div className="grid gap-4 lg:grid-cols-[1.3fr_1fr]">
        <GroupedBars data={data} series={shown.map((r, i) => ({ key: r.key, name: runLabel(r.run_id), color: colorFor(r.run_id, i) }))} errorBars height={260}
          caption="Small cells are wide: see n in the tooltip. Difficulty is defined by scene properties (object count, occluders, look-alike objects, camera height)." />
        <div className="vp-scroll self-start"><table className="vp-table">
          <thead><tr><th>Run</th><th className="num">{CATEGORY_LABELS[family]}</th><th className="num">Recognition − it</th><th className="num">95% CI</th></tr></thead>
          <tbody>
            {shown.map((r) => {
              const cell = cellOf(r.m.by_category?.[family]);
              const gap = family !== "recognition_control" ? r.m.recognition_vs_capability?.[family] : null;
              return (
                <tr key={r.key}>
                  <td className="text-fg">{runLabel(r.run_id)}</td>
                  <td className="num">{cell ? `${pct(cell.value, 0)} (${cell.k}/${cell.n})` : "n/a"}{cell?.low_n && <span className="ml-1 text-warn" title="fewer than 30 tasks">⚠</span>}</td>
                  <td className="num">{gap ? `${(gap.difference * 100).toFixed(0)} pts` : "n/a"}</td>
                  <td className="num text-fg-dim">{gap?.difference_ci95 ? `[${(gap.difference_ci95[0] * 100).toFixed(0)}, ${(gap.difference_ci95[1] * 100).toFixed(0)}]` : "n/a"}</td>
                </tr>
              );
            })}
          </tbody>
        </table></div>
      </div>
    </Panel>
  );
}

function ImageWithheld({ runs, shown }: { runs: Run[]; shown: Run[] }) {
  const pairs = shown.filter((r) => !r.blind).map((r) => ({ r, b: runs.find((x) => x.folder === r.folder && x.run_id === `${r.run_id}__blind`) })).filter((p) => p.b);
  return (
    <Panel eyebrow="Image withheld · language-prior control" title="The same questions without the picture">
      {pairs.length === 0 ? <Empty>None of the selected runs has an image-withheld control.</Empty> : (
        <GroupedBars height={260} errorBars
          data={pairs.map(({ r, b }) => {
            const a = cellOf(r.m.answer_accuracy), w = cellOf(b!.m.answer_accuracy);
            return { label: runLabel(r.run_id), with: a?.value ?? null, with__n: a?.n, with__ci: a?.ci95, without: w?.value ?? null, without__n: w?.n, without__ci: w?.ci95 };
          })}
          series={[{ key: "with", name: "image shown", color: "#38d6f5" }, { key: "without", name: "image withheld", color: "#6b778d" }]}
          caption="Accuracy on answerable tasks. Without the image a model can only use the question's wording; the gap is what the picture contributes." />
      )}
    </Panel>
  );
}

function Uncertainty({ shown }: { shown: Run[] }) {
  return (
    <Panel eyebrow="Reliability" title="Abstaining when the evidence is missing, and confident mistakes">
      <div className="vp-scroll"><table className="vp-table">
        <thead><tr><th>Run</th><th className="num">Correct abstention</th><th className="num">Answered when it should abstain</th><th className="num">Confident and wrong</th></tr></thead>
        <tbody>
          {shown.map((r) => {
            const rec = cellOf(r.m.abstention?.recall), fc = cellOf(r.m.false_confident_answers?.rate_overall), fu = cellOf(r.m.false_confident_answers?.rate_on_unobservable);
            const hall = rec ? 1 - (rec.value ?? 0) : null;
            return (
              <tr key={r.key}>
                <td className="text-fg">{runLabel(r.run_id)} {r.simulated && <RunKind simulated />}</td>
                <td className="num">{rec ? `${pct(rec.value, 0)} (${rec.k}/${rec.n})` : "n/a"}</td>
                <td className="num">{rec ? pct(hall, 0) : "n/a"}</td>
                <td className="num">{fc ? `${pct(fc.value, 1)} (${fc.k}/${fc.n})` : "n/a"}{fu ? <span className="block text-[12px] text-fg-dim">{fu.k}/{fu.n} on unobservable</span> : null}</td>
              </tr>
            );
          })}
        </tbody>
      </table></div>
      <p className="mt-2 text-[12.5px] text-fg-dim">Confident and wrong: answers given with stated confidence ≥ 0.8 that are wrong (any answer to an unobservable task is wrong).</p>
    </Panel>
  );
}

function Outcomes({ shown }: { shown: Run[] }) {
  const keys = Object.keys(OUTCOME_LABELS);
  return (
    <Panel eyebrow="Error analysis" title="Outcome of every reply">
      <div className="flex flex-col gap-3">
        {shown.map((r) => {
          const o = (r.m.outcomes ?? {}) as Record<string, number>;
          const total = Object.values(o).reduce((a, b) => a + b, 0);
          if (!total) return <div key={r.key} className="text-[13px] text-fg-dim">{runLabel(r.run_id)}: outcomes not stored.</div>;
          return (
            <div key={r.key}>
              <div className="mb-1 flex justify-between text-[13px]"><span className="text-fg">{runLabel(r.run_id)}</span><span className="tabular text-fg-dim">{total} replies</span></div>
              <div className="flex h-3 overflow-hidden rounded-full bg-white/[0.05]" role="img" aria-label={`Outcomes for ${runLabel(r.run_id)}`}>
                {keys.filter((k) => o[k]).map((k) => (
                  <div key={k} title={`${OUTCOME_LABELS[k]}: ${o[k]}`} style={{ width: `${(o[k] / total) * 100}%`, background: OUTCOME_COLORS[k] }} />
                ))}
              </div>
              <div className="mt-1 flex flex-wrap gap-x-3 text-[12px] text-fg-dim">{keys.filter((k) => o[k]).map((k) => <span key={k}><span className="mr-1 inline-block h-2 w-2 rounded-full" style={{ background: OUTCOME_COLORS[k] }} />{OUTCOME_LABELS[k]} {o[k]}</span>)}</div>
            </div>
          );
        })}
      </div>
    </Panel>
  );
}
const OUTCOME_COLORS: Record<string, string> = { correct_answer: "#3ddc97", correct_abstain: "#8b7cff", wrong_answer: "#ff6b6b", hallucinated_answer: "#f2a33a", over_abstain: "#4f8cff", invalid: "#6b778d" };

function Failures({ shown, folders }: { shown: Run[]; folders: Record<string, ResultsSummary> }) {
  const [run, setRun] = useState<string | null>(null);
  const [fail, setFail] = useState<Record<string, any> | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const r = shown.find((x) => x.key === run) ?? shown.find((x) => !x.simulated) ?? shown[0];
  useEffect(() => {
    if (!r) return;
    setErr(null);
    api.failures(r.folder).then((f) => setFail(f[r.run_id] ?? null)).catch((e) => setErr(String(e.message ?? e)));
  }, [r?.key]);
  void folders;
  return (
    <Panel eyebrow="Failure distribution" title="What went wrong, by failure class"
      actions={<select aria-label="Run" value={r?.key} onChange={(e) => setRun(e.target.value)} className="rounded-lg border border-line-strong bg-ink-800 px-2 py-1 text-[13px]">{shown.map((x) => <option key={x.key} value={x.key}>{runLabel(x.run_id)}</option>)}</select>}>
      {err && <Unavailable error={err} what="Failure classes" />}
      {!fail && !err && <Empty>No failure classification is stored for this run.</Empty>}
      {fail && (
        <HBars data={Object.entries(fail.counts as Record<string, number>).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ label: FAILURE_LABELS[k] ?? k, value: v }))}
          color="#ff8c8c" caption={`${fail.incorrect} incorrect of ${fail.scored} scored. Classes are assigned by fixed rules from the task type and the outcome.`} />
      )}
    </Panel>
  );
}

function Calibration({ shown }: { shown: Run[] }) {
  return (
    <Panel className="mt-4" eyebrow="Calibration" title="Is stated confidence a probability?">
      <div className="vp-scroll"><table className="vp-table">
        <thead><tr><th>Run</th><th className="num">Answered</th><th className="num">Mean confidence</th><th className="num">Accuracy when answering</th><th className="num">Expected calibration error</th><th className="num">Brier</th></tr></thead>
        <tbody>
          {shown.map((r) => {
            const c = r.m.calibration as Record<string, any> | undefined;
            return (
              <tr key={r.key}>
                <td className="text-fg">{runLabel(r.run_id)}</td>
                <td className="num">{c?.answered ?? "n/a"}</td>
                <td className="num">{c?.mean_confidence != null ? pct(c.mean_confidence, 0) : "n/a"}</td>
                <td className="num">{c?.accuracy_when_answering != null ? pct(c.accuracy_when_answering, 0) : "n/a"}</td>
                <td className="num">{c?.ece != null ? c.ece.toFixed(3) : "n/a"}</td>
                <td className="num">{c?.brier != null ? c.brier.toFixed(3) : "n/a"}</td>
              </tr>
            );
          })}
        </tbody>
      </table></div>
      <p className="mt-2 text-[12.5px] text-fg-dim">Stated confidence is whatever the model wrote in its JSON reply; it is measured here, not assumed to be a probability.</p>
    </Panel>
  );
}

/** Editorial findings: each sentence is filled from the selected runs' stored numbers; none is written by hand. */
function Insights({ runs, shown }: { runs: Run[]; shown: Run[] }) {
  const items: { title: string; body: string }[] = [];
  const real = shown.filter((r) => !r.simulated && !r.blind);
  const rec = real.filter((r) => cellOf(r.m.by_category?.recognition_control) && cellOf(r.m.by_category?.geometric_reasoning))
    .sort((a, b) => (cellOf(b.m.by_category.recognition_control)!.value ?? 0) - (cellOf(a.m.by_category.recognition_control)!.value ?? 0));
  if (rec[0]) {
    const a = cellOf(rec[0].m.by_category.recognition_control)!, g = cellOf(rec[0].m.by_category.geometric_reasoning)!;
    if ((a.value ?? 0) > (g.value ?? 0)) items.push({ title: "High object recognition accuracy does not guarantee reliable geometric reasoning.",
      body: `${runLabel(rec[0].run_id)} identified objects correctly in ${a.k} of ${a.n} recognition-control tasks (${pct(a.value, 0)}) but judged geometric clearance correctly in ${g.k} of ${g.n} (${pct(g.value, 0)}).` });
  }
  const ab = real.map((r) => ({ r, c: cellOf(r.m.abstention?.recall) })).filter((x) => x.c).sort((a, b) => (b.c!.value ?? 0) - (a.c!.value ?? 0));
  if (ab.length > 1 && (ab[0].c!.value ?? 0) - (ab[ab.length - 1].c!.value ?? 0) > 0.2) {
    const hi = ab[0], lo = ab[ab.length - 1];
    items.push({ title: "Some models answer confidently when the visual evidence is insufficient.",
      body: `On tasks whose deciding evidence is not in the image, ${runLabel(hi.r.run_id)} abstained ${hi.c!.k} of ${hi.c!.n} times; ${runLabel(lo.r.run_id)} abstained ${lo.c!.k} of ${lo.c!.n} times.` });
  }
  const blindGap = real.map((r) => ({ r, a: cellOf(r.m.answer_accuracy), b: cellOf(runs.find((x) => x.folder === r.folder && x.run_id === `${r.run_id}__blind`)?.m.answer_accuracy) }))
    .filter((x) => x.a && x.b).sort((x, y) => ((x.a!.value ?? 0) - (x.b!.value ?? 0)) - ((y.a!.value ?? 0) - (y.b!.value ?? 0)));
  if (blindGap[0]) {
    const x = blindGap[0];
    items.push({ title: "For some models the picture adds little.",
      body: `${runLabel(x.r.run_id)} answered ${pct(x.a!.value, 0)} of answerable tasks correctly with the image and ${pct(x.b!.value, 0)} with it withheld: the smallest image contribution among the selected runs.` });
  }
  if (!items.length) return null;
  return (
    <section className="grid gap-3 lg:grid-cols-3">
      {items.map((it) => (
        <article key={it.title} className="glass relative overflow-hidden p-4">
          <div className="absolute inset-y-0 left-0 w-1 bg-gradient-to-b from-cyan to-[#8b7cff]" />
          <div className="eyebrow mb-1.5">Finding · from stored results</div>
          <h3 className="display text-[15px] font-semibold leading-snug text-fg">{it.title}</h3>
          <p className="mt-2 text-[13.5px] leading-relaxed text-fg-muted">{it.body}</p>
        </article>
      ))}
      <div className="lg:col-span-3">
        <Note>Read with the limits documented in the Phase 5 audit (docs/FINAL_REPORT.md): one run per model on 300 held-out tasks; the open-weight models ran quantized on a T4;
          Qwen's recognition score depends on the rule for reading option numbers, and some open-weight geometric scores are the base rate of one repeated reply.</Note>
      </div>
    </section>
  );
}
