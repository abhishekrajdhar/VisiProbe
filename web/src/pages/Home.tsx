import { AnimatePresence, motion } from "framer-motion";
import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { CameraRig, type Shot } from "../components/3d/CameraRig";
import { Stage } from "../components/3d/Stage";
import { Icon } from "../components/layout/icons";
import { MODEL_COLOR } from "../components/charts";
import { Badge, Button, cx, Pulse, RunKind } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { MODEL_LABELS, num, pct } from "../lib/labels";
import { HomeWarehouse, STAGES } from "../scenes/warehouse/HomeWarehouse";
import { api, type LeaderboardRow } from "../services/api";
import { useApp } from "../store/app";

const STAGE_INFO: Record<string, { text: string; detail: string; to: string; action: string }> = {
  generate: {
    text: "Create synthetic warehouse scenes and visual questions.",
    detail: "Procedural 3D scenes, physics-checked, rendered from several cameras; questions written from the scene's own geometry.",
    to: "/factory", action: "Open Task Factory",
  },
  validate: {
    text: "Independently verify that answers are supported by image evidence.",
    detail: "Every reference answer is derived twice, and a question is kept only if the camera can actually show its answer.",
    to: "/validation", action: "Open Validation lab",
  },
  evaluate: {
    text: "Test multimodal AI models and score their responses.",
    detail: "A sample and a protocol are frozen before the first request, so every model answers the same tasks the same way.",
    to: "/evaluation", action: "Open Evaluation",
  },
  analyze: {
    text: "Reveal strengths, weaknesses, and reliability insights.",
    detail: "Recognition against reasoning, abstention when the evidence is missing, consistency across views, option order.",
    to: "/analysis", action: "Open Analysis",
  },
};


const INTRO: Shot = { position: [0.6, 7.2, 13.5], target: [0, 1.1, -12] };
const shotFor = (id: string): Shot => {
  const s = STAGES.find((x) => x.id === id)!;
  return { position: [s.x + (s.x < 0 ? 3.6 : -3.6), 2.7, s.z + 5.2], target: [s.x, 0.8, s.z - 0.4] };
};

export default function Home() {
  const ov = useApi(api.overview, [], 10000);
  const [active, setActive] = useState<string | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const reduced = useApp((s) => s.motion) === "reduced";
  const nav = useNavigate();

  const real: LeaderboardRow[] = useMemo(() => (ov.data?.real_results ?? []).filter((r) => !r.blind && !r.simulated), [ov.data]);
  const bars = useMemo(() => real.filter((r) => r.overall !== null).map((r) => ({ label: r.run_id, value: r.overall as number, color: MODEL_COLOR[r.run_id] ?? "#9aa6bb" })), [real]);
  const shot = active ? shotFor(active) : INTRO;
  const focus = active ?? hovered;
  const b = ov.data?.benchmark;

  // insights computed from the stored held-out results (no number is typed in by hand)
  const insights = useMemo(() => {
    const out: string[] = [];
    // the model with the best recognition score (the Phase 5 audit showed some open-weight geometric scores are the base
    // rate of one repeated reply, so the largest gap is not used to headline the finding)
    const gap = real.filter((r) => r.recognition_control != null && r.geometric_reasoning != null).sort((a, c) => (c.recognition_control! - a.recognition_control!));
    if (gap[0]) out.push(`${MODEL_LABELS[gap[0].run_id] ?? gap[0].run_id}: ${pct(gap[0].recognition_control, 0)} on recognising objects, ${pct(gap[0].geometric_reasoning, 0)} on geometric clearance. High object recognition accuracy does not guarantee reliable geometric reasoning.`);
    const ab = real.filter((r) => r.abstention_recall != null).sort((a, c) => (c.abstention_recall! - a.abstention_recall!));
    if (ab.length > 1) out.push(`When the deciding evidence is not in the image, ${MODEL_LABELS[ab[0].run_id] ?? ab[0].run_id} abstains on ${pct(ab[0].abstention_recall, 0)} of such tasks and ${MODEL_LABELS[ab[ab.length - 1].run_id] ?? ab[ab.length - 1].run_id} on ${pct(ab[ab.length - 1].abstention_recall, 0)}. Some models answer confidently when visual evidence is insufficient.`);
    return out;
  }, [real]);

  return (
    <div className="relative h-full w-full">
      <Stage camera={{ position: INTRO.position, fov: 42, near: 0.1, far: 140 }}>
        <HomeWarehouse active={active} onSelect={(id) => setActive((a) => (a === id ? null : id))} analyzeBars={bars} hovered={hovered} setHovered={setHovered} />
        <CameraRig shot={shot} minDistance={2} maxDistance={30} />
      </Stage>

      {/* soft scrims so text over the scene stays legible (they do not block the 3D view's pointer events) */}
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(820px_460px_at_16%_24%,rgba(4,6,11,0.78),transparent_72%)]" />
      <div aria-hidden className="pointer-events-none absolute inset-x-0 bottom-0 h-72 bg-gradient-to-t from-ink-950/85 to-transparent" />

      {/* hero */}
      <AnimatePresence>
        {!active && (
          <motion.section initial={reduced ? false : { opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.7, delay: reduced ? 0 : 0.25 }}
            className="pointer-events-none absolute left-4 top-24 z-10 max-w-[560px] sm:left-8 lg:top-28">
            <div className="eyebrow mb-3 text-cyan/90">The visual AI reasoning lab</div>
            <h1 className="display bg-gradient-to-b from-white to-[#a9c2e8] bg-clip-text text-5xl font-bold tracking-[0.06em] text-transparent sm:text-6xl">VISIPROBE</h1>
            <p className="mt-3 text-lg leading-snug text-fg sm:text-xl">A Synthetic Visual Task Factory for Evaluating Multimodal AI.</p>
            <p className="mt-2 font-mono text-[13.5px] tracking-[0.18em] text-fg-muted">GENERATE. VALIDATE. EVALUATE. DISCOVER.</p>
            <div className="pointer-events-auto mt-6 flex flex-wrap gap-3">
              <Button onClick={() => nav("/evaluation")}><Icon.play /> Start New Evaluation</Button>
              <Button variant="ghost" onClick={() => nav("/factory")}><Icon.factory /> Explore Task Factory</Button>
            </div>
            <p className="pointer-events-auto mt-5 max-w-[470px] text-[13.5px] leading-relaxed text-fg-muted">
              Built around one application: a warehouse robot that has to judge what is where, what hides what and whether it fits, before it moves.{" "}
              <Link to="/reports/application" className="inline-flex items-center gap-1 font-medium text-cyan hover:text-white">Why these tasks, and why errors matter <Icon.chevron width={13} height={13} /></Link>
            </p>
          </motion.section>
        )}
      </AnimatePresence>

      {/* stage selector (works without hover: buttons, keyboard) */}
      <aside className="absolute right-3 top-[72px] z-10 w-[min(380px,calc(100%-24px))] sm:right-6">
        <div className="glass p-3">
          <div className="eyebrow mb-2 px-1 text-cyan/80">The pipeline · select a stage</div>
          <ol className="flex flex-col gap-1">
            {STAGES.map((s) => (
              <li key={s.id}>
                <button onClick={() => setActive((a) => (a === s.id ? null : s.id))} onMouseEnter={() => setHovered(s.id)} onMouseLeave={() => setHovered(null)}
                  aria-pressed={active === s.id}
                  className={cx("flex w-full items-start gap-3 rounded-xl px-3 py-2.5 text-left transition-colors",
                    active === s.id ? "bg-cyan/10 ring-1 ring-inset ring-cyan/45" : focus === s.id ? "bg-white/[0.06]" : "hover:bg-white/[0.04]")}>
                  <span className={cx("mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg font-mono text-[12px] ring-1 ring-inset",
                    active === s.id ? "bg-cyan/20 text-cyan ring-cyan/50" : "text-cyan ring-cyan/25")}>{s.num}</span>
                  <span className="min-w-0">
                    <span className="display block text-[14px] font-semibold tracking-[0.12em] text-fg">{s.title}</span>
                    <span className="mt-0.5 block text-[12.5px] leading-snug text-fg-muted">{STAGE_INFO[s.id].text}</span>
                  </span>
                </button>
              </li>
            ))}
          </ol>
          <AnimatePresence mode="wait">
            {focus && (
              <motion.div key={focus} initial={reduced ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.25 }}
                className="mt-3 border-t border-line px-1 pt-3">
                <p className="text-[13.5px] leading-relaxed text-fg-muted">{STAGE_INFO[focus].detail}</p>
                <StagePreview id={focus} />
                <Link to={STAGE_INFO[focus].to} className="mt-3 inline-flex items-center gap-1.5 text-[13.5px] font-medium text-cyan hover:text-white">
                  {STAGE_INFO[focus].action} <Icon.chevron width={14} height={14} />
                </Link>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </aside>

      {/* live numbers */}
      <section className="absolute inset-x-3 bottom-3 z-10 grid items-stretch gap-3 sm:inset-x-6 sm:bottom-5 md:grid-cols-2 xl:grid-cols-[1.15fr_1fr_1.25fr]">
        <div className="glass p-4">
          <div className="eyebrow mb-3 flex items-center justify-between">Frozen benchmark and its validation {b && <Badge tone="info">v3</Badge>}</div>
          {b ? (
            <div className="grid grid-cols-3 gap-x-4 gap-y-3">
              <MiniStat v={num(b.base_scenes)} l="scenes" />
              <MiniStat v={num(b.images)} l="rendered images" />
              <MiniStat v={num(b.tasks)} l="validated tasks" accent />
              <MiniStat v={num(b.candidates)} l="candidate questions" />
              <MiniStat v={pct(b.validation_success_rate, 1)} l="passed every check" />
              <MiniStat v={b.faults_detected != null ? `${b.faults_detected}/${b.faults_injected}` : "n/a"} l="injected faults caught" accent />
            </div>
          ) : <Missing error={ov.error} what="dataset_v3 is not in this checkout" />}
        </div>
        <div className="glass p-4">
          <div className="eyebrow mb-3 flex items-center justify-between">Overall accuracy · 300 held-out tasks <RunKind simulated={false} /></div>
          {real.length ? (
            <ul className={cx("flex flex-col", real.length > 5 ? "gap-1.5" : "gap-2.5")}>
              {real.map((r) => (
                <li key={r.run_id} className="grid grid-cols-[minmax(0,10.5rem)_1fr_3.2rem] items-center gap-x-3 text-[13px]">
                  <span className="truncate text-fg">{MODEL_LABELS[r.run_id] ?? r.run_id}</span>
                  <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]" aria-hidden>
                    <div className="h-full rounded-full" style={{ width: `${Math.max(0, Math.min(1, r.overall ?? 0)) * 100}%`, background: MODEL_COLOR[r.run_id] ?? "#9aa6bb" }} />
                  </div>
                  <span className="tabular text-right text-fg">{pct(r.overall, 1)}</span>
                </li>
              ))}
            </ul>
          ) : <Missing error={ov.error} what="No stored real results" />}
        </div>
        <div className="glass p-4 md:col-span-2 xl:col-span-1">
          <div className="eyebrow mb-3 flex items-center justify-between">
            Findings · from stored results
            {ov.data && <span className="flex items-center gap-1.5 font-mono text-[11.5px] normal-case tracking-normal text-fg-dim">
              {ov.data.jobs.running > 0 ? <><Pulse /><span className="text-cyan">{ov.data.jobs.running} job(s) running</span></> : `${ov.data.jobs.total} jobs, none running`}
            </span>}
          </div>
          {insights.length ? <ul className="flex flex-col gap-2.5 text-[13px] leading-relaxed text-fg-muted">{insights.map((t) => <li key={t} className="border-l-2 border-cyan/50 pl-3">{t}</li>)}</ul> : <Missing error={ov.error} what="No findings without results" />}
        </div>
      </section>
    </div>
  );
}

function MiniStat({ v, l, accent }: { v: string; l: string; accent?: boolean }) {
  return <div><div className={cx("display tabular text-[22px] font-semibold leading-none", accent ? "text-cyan" : "text-fg")}>{v}</div><div className="mt-1.5 text-[12.5px] leading-snug text-fg-muted">{l}</div></div>;
}

function Missing({ error, what }: { error: string | null; what?: string }) {
  return <div className="text-[13px] text-fg-dim">{error ? <span className="text-bad">Unavailable: {error}</span> : what ?? "Loading…"}</div>;
}

/** A small real preview per stage, from the API (nothing decorative pretends to be data). */
function StagePreview({ id }: { id: string }) {
  const ov = useApi(api.overview, []);
  const d = ov.data;
  if (!d) return null;
  const gens = d.datasets.filter((x) => x.kind === "generated" || x.kind === "demo");
  const rows: [string, string][] =
    id === "generate" ? [["Datasets available", String(d.datasets.length)], ["Generated or demo datasets", String(gens.length)], ["Frozen benchmark scenes", d.benchmark ? num(d.benchmark.base_scenes) : "n/a"]]
    : id === "validate" ? [["Candidates (v3)", d.benchmark ? num(d.benchmark.candidates) : "n/a"], ["Rejected automatically", d.benchmark ? num(d.benchmark.rejected) : "n/a"], ["Image-blind guesser vs chance", d.benchmark?.blind_prior != null ? `${pct(d.benchmark.blind_prior)} vs ${pct(d.benchmark.chance)}` : "n/a"]]
    : id === "evaluate" ? [["Results folders", String(d.results.length)], ["With real model runs", String(d.results.filter((r) => r.has_real).length)], ["Simulated pipeline checks", String(d.results.filter((r) => r.has_simulated).length)]]
    : [["Real held-out runs", String(d.real_results.filter((r) => !r.blind).length)], ["Image-withheld controls", String(d.real_results.filter((r) => r.blind).length)], ["Jobs recorded", String(d.jobs.total)]];
  return (
    <dl className="mt-3 grid grid-cols-1 gap-1 rounded-lg bg-black/20 p-2.5">
      {rows.map(([k, v]) => <div key={k} className="flex justify-between gap-3 text-[13px]"><dt className="text-fg-dim">{k}</dt><dd className="tabular text-fg">{v}</dd></div>)}
    </dl>
  );
}
