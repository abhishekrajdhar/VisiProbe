// Geometric clearance investigation (evaluation/clearance.py output), shared by the comparison views.
import { useState } from "react";
import { GroupedBars, SERIES } from "../charts";
import { Badge, Empty, Note, Select } from "../ui";
import { CellView, ChartTable, fciPts, fint, fnum, fpts, H, isNum, Mono, PanelImage, pval, Table, ModelName } from "./common";
import { cellRows, type RunSeries } from "./charts";

type M = Record<string, any>;

const BY = [
  { key: "by_gap_to_requirement_ratio", title: "Passability accuracy by gap / requirement (1x is the threshold)" },
  { key: "by_alignment_with_line_of_sight", title: "Passability accuracy by alignment of the gap with the line of sight" },
  { key: "by_gap_width", title: "Passability accuracy by actual gap width" },
  { key: "by_view", title: "Passability accuracy by camera view" },
  { key: "by_pair_visibility", title: "Passability accuracy by visibility of the two objects" },
  { key: "by_apparent_gap_length", title: "Passability accuracy by apparent gap length in the image" },
  { key: "by_camera_distance", title: "Passability accuracy by camera distance" },
];

export function ClearanceView({ clr, gallery, colors }: { clr: M; gallery?: M[] | null; colors?: Record<string, string> }) {
  const models: string[] = clr.models ?? [];
  const pm = (m: string): M => clr.per_model?.[m] ?? {};
  const series: RunSeries[] = models.map((m, i) => ({ key: `s${i}`, run: m, name: m, color: colors?.[m] ?? SERIES[i % SERIES.length] }));
  const flags = Object.keys(clr.flag_definitions ?? {});
  return (
    <div className="flex flex-col gap-4">
      {clr.note && <Note tone="warn">{String(clr.note)}</Note>}
      <Note tone="warn">Scores measured with one fixed option order: “yes” is listed first in every passability question and scales are listed in scale order. They are kept as measured.
        Where a model's reply follows the position of the options (tested on development tasks, Answer Order &amp; Integrity), its passability figures and any ranking against another
        model are confounded with that position and are not a clean comparison of geometric ability.</Note>
      <div className="flex flex-wrap gap-x-6 gap-y-1 text-[13.5px] text-fg-muted tabular">
        <span>Clearance tasks: <b className="text-fg">{fint(clr.n_clearance_tasks)}</b></span>
        <span>Answerable: <b className="text-fg">{fint(clr.n_answerable)}</b></span>
        <span>Passability, answerable: <b className="text-fg">{fint(clr.n_passage_answerable)}</b></span>
        <span>Gap-size bins, answerable: <b className="text-fg">{fint(clr.n_gap_bin_answerable)}</b></span>
        <span>Potentially ambiguous: <b className="text-fg">{fint(clr.n_potentially_ambiguous)}</b></span>
      </div>
      <Table rows={models} rowKey={(m) => m} cols={[
        { key: "m", label: "Model", render: (m) => <ModelName id={m} /> },
        { key: "all", label: "All clearance, answerable", num: true, render: (m) => <CellView c={pm(m).all_clearance_answerable} /> },
        { key: "acc", label: "Passability correct", num: true, render: (m) => <CellView c={pm(m).passability?.accuracy} /> },
        { key: "ff", label: "False fail (wide enough, said no)", num: true, render: (m) => <CellView c={pm(m).passability?.false_fail} /> },
        { key: "fp", label: "False pass (too narrow, said yes)", num: true, render: (m) => <CellView c={pm(m).passability?.false_pass} /> },
        { key: "bins", label: "Clearance bins correct", num: true, render: (m) => <CellView c={pm(m).clearance_bins?.accuracy} /> },
        { key: "nw", label: "Placed narrower / wider", num: true, render: (m) => `${fint(pm(m).clearance_bins?.placed_in_a_narrower_bin)} / ${fint(pm(m).clearance_bins?.placed_in_a_wider_bin)}` },
        { key: "tw", label: "Same gap asked twice, answered differently", num: true, render: (m) => `${fint(pm(m).same_gap_asked_twice?.different_answers)} of ${fint(pm(m).same_gap_asked_twice?.pairs)}` },
      ]} />

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        {BY.filter((b) => models.some((m) => pm(m)[b.key])).map((b) => {
          const labels: string[] = [];
          models.forEach((m) => Object.keys(pm(m)[b.key] ?? {}).forEach((x) => { if (!labels.includes(x)) labels.push(x); }));
          const cats = labels.map((x) => ({ key: x, label: x }));
          const get = (m: string, x: string) => pm(m)[b.key]?.[x];
          return (
            <div key={b.key}>
              <H>{b.title}</H>
              <ChartTable label={b.title}
                chart={<GroupedBars data={cellRows(cats, series, get)} series={series} errorBars height={260} caption="Bars: Wilson 95% interval. Most cells hold fewer than 30 items." />}
                table={<Table dense rows={cats} rowKey={(c) => c.key} cols={[{ key: "x", label: "Bin", render: (c) => c.label },
                  ...models.map((m, i) => ({ key: `m${i}`, label: m, num: true, render: (c: { key: string }) => <CellView c={get(m, c.key)} /> }))]} />} />
            </div>
          );
        })}
      </div>

      {flags.length > 0 && (
        <>
          <H sub={<>An item is flagged when a fixed rule says the benchmark itself may make it hard: {Object.entries(clr.flag_definitions).map(([k, v], i) => <span key={k}>{i > 0 && "; "}<i>{k.replace(/_/g, " ")}</i>: {String(v)}{isNum(clr.flag_counts?.[k]) ? ` (${clr.flag_counts[k]} items)` : ""}</span>)}.</>}>
            Model errors versus potentially ambiguous items
          </H>
          <Table rows={models} rowKey={(m) => m} cols={[
            { key: "m", label: "Model", render: (m) => <ModelName id={m} /> },
            { key: "c", label: "Error rate, unflagged items", num: true, render: (m) => <CellView c={pm(m).clear_versus_potentially_ambiguous?.clear_items?.error_rate} /> },
            { key: "p", label: "Error rate, flagged items", num: true, render: (m) => <CellView c={pm(m).clear_versus_potentially_ambiguous?.potentially_ambiguous_items?.error_rate} /> },
            ...flags.map((f) => ({ key: f, label: `${f.replace(/_/g, " ")} (flagged)`, num: true, render: (m: string) => <CellView c={pm(m).by_flag?.[f]?.flagged} /> })),
            { key: "t", label: "Errors near threshold", num: true, render: (m) => `${fint(pm(m).threshold?.errors_near_threshold)} of ${fint(pm(m).threshold?.errors)}` },
          ]} />
        </>
      )}

      {clr.paired && <Paired p={clr.paired} />}
      {clr.versus_reference && <VersusReference vr={clr.versus_reference} />}
      <Note>These flags come from measurement and from an inspection by an AI model. A flag marks an item as potentially ambiguous, nothing more. Two reviewers have checked the
        geometric items of the frozen benchmark's held-out subset; their verdicts are under Answer Order &amp; Integrity, Human review.</Note>
      {gallery && gallery.length > 0 && <GeometricGallery gallery={gallery} />}
    </div>
  );
}

function Paired({ p }: { p: M }) {
  const ea = p.error_attribution ?? {};
  const len = (x: unknown) => (Array.isArray(x) ? x.length : isNum(x) ? x : null);
  return (
    <div>
      <H>Paired: {p.a} against {p.b}</H>
      <Table dense rows={["passability", "all_clearance"].filter((k) => p[k])} rowKey={(k) => k} cols={[
        { key: "s", label: "Scope", render: (k) => k.replace(/_/g, " ") },
        { key: "n", label: "Items", num: true, render: (k) => fint(p[k].n) },
        { key: "a", label: String(p.a), num: true, render: (k) => <CellView c={p[k].a} /> },
        { key: "b", label: String(p.b), num: true, render: (k) => <CellView c={p[k].b} /> },
        { key: "d", label: "Difference", num: true, render: (k) => fpts(p[k].difference_a_minus_b) },
        { key: "ci", label: "95% CI (scenes)", num: true, render: (k) => fciPts(p[k].difference_ci95_cluster_bootstrap) },
        { key: "x", label: "Excludes zero", render: (k) => (p[k].ci_excludes_zero ? <Badge tone="ok">yes</Badge> : <Badge>no</Badge>) },
        { key: "p", label: "Permutation p", num: true, render: (k) => pval(p[k].cluster_permutation_p) },
      ]} />
      <p className="mt-2 text-[13.5px] text-fg-muted">
        Missed by both: <b className="text-fg">{fint(len(ea.missed_by_both))}</b> ({fint(len(ea.missed_by_both_and_flagged))} flagged). Missed only by {p.a}: <b className="text-fg">{fint(len(ea.missed_only_by_a))}</b>.
        Missed only by {p.b}: <b className="text-fg">{fint(len(ea.missed_only_by_b))}</b>. {ea.reading ? `${String(ea.reading)}.` : ""}
      </p>
    </div>
  );
}

function VersusReference({ vr }: { vr: M }) {
  const rows = Object.entries((vr.models ?? {}) as Record<string, M>);
  return (
    <div>
      <H>Against {vr.reference}, passability items scored by every model ({fint(vr.n_items_scored_by_all)})</H>
      <p className="mb-2 text-[13.5px] text-fg-muted">Missed by every model: <b className="text-fg">{fint((vr.missed_by_every_model ?? []).length)}</b> ({fint((vr.missed_by_every_model_and_flagged ?? []).length)} flagged). {vr.reading ? `${String(vr.reading)}.` : ""}</p>
      <Table dense rows={rows} rowKey={([m]) => m} cols={[
        { key: "m", label: "Model", render: ([m]) => <ModelName id={m} /> },
        { key: "n", label: "Items", num: true, render: ([, r]) => fint(r.passability?.n) },
        { key: "a", label: String(vr.reference), num: true, render: ([, r]) => <CellView c={r.passability?.a} /> },
        { key: "b", label: "Model", num: true, render: ([, r]) => <CellView c={r.passability?.b} /> },
        { key: "d", label: "Difference", num: true, render: ([, r]) => fpts(r.passability?.difference_a_minus_b) },
        { key: "ci", label: "95% CI (scenes)", num: true, render: ([, r]) => fciPts(r.passability?.difference_ci95_cluster_bootstrap) },
        { key: "p", label: "Permutation p", num: true, render: ([, r]) => pval(r.passability?.cluster_permutation_p) },
        { key: "both", label: "Missed by both", num: true, render: ([, r]) => fint((r.missed_by_both ?? []).length) },
        { key: "ro", label: "Only reference missed", num: true, render: ([, r]) => fint((r.missed_only_by_reference ?? []).length) },
        { key: "mo", label: "Only model missed", num: true, render: ([, r]) => fint((r.missed_only_by_model ?? []).length) },
      ]} />
    </div>
  );
}

function GeometricGallery({ gallery }: { gallery: M[] }) {
  const [i, setI] = useState(0);
  const g = gallery[Math.min(i, gallery.length - 1)];
  if (!g) return <Empty>No gallery items.</Empty>;
  const models = Object.keys(g.answers ?? {});
  return (
    <div>
      <H sub="Clearance items at least one model got wrong. The yellow line in each panel is the measured gap.">Gallery: {gallery.length} items</H>
      <Select label="Item" value={String(i)} onChange={(e) => setI(Number(e.target.value))} className="mb-3 max-w-xl">
        {gallery.map((x, k) => <option key={x.task_id + k} value={k}>{x.task_id} · {x.template}{isNum(x.ratio) ? ` · ratio ${fnum(x.ratio, 2)}` : ""} · flags: {(x.flags ?? []).join(", ") || "none"}</option>)}
      </Select>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <PanelImage path={g.panel} alt={`Clearance item ${g.task_id}`} />
        <div className="text-[13.5px]">
          <div className="mb-2 flex flex-wrap gap-1.5"><Mono>{g.task_id}</Mono><Badge>{g.template}</Badge>{(g.flags ?? []).map((f: string) => <Badge key={f} tone="warn">{f.replace(/_/g, " ")}</Badge>)}</div>
          <div className="mb-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 tabular">
            <span className="text-fg-dim">Reference</span><span className="text-ok">{String(g.reference_answer)}</span>
            <span className="text-fg-dim">Measured gap</span><span>{isNum(g.gap_m) ? `${fnum(g.gap_m, 2)} m` : "n/a"}</span>
            <span className="text-fg-dim">Gap / requirement</span><span>{isNum(g.ratio) ? fnum(g.ratio, 2) : "n/a"}</span>
          </div>
          <Table dense rows={models} rowKey={(m) => m} cols={[
            { key: "m", label: "Model", render: (m) => <ModelName id={m} /> },
            { key: "a", label: "Answer", render: (m) => String(g.answers[m]) },
            { key: "c", label: "Correct", render: (m) => (g.correct?.[m] ? <Badge tone="ok">yes</Badge> : <Badge tone="bad">no</Badge>) },
          ]} />
        </div>
      </div>
    </div>
  );
}
