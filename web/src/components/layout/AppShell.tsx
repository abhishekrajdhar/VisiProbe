import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { api } from "../../services/api";
import { useApi } from "../../hooks/useApi";
import { useSelection } from "../../hooks/useSelection";
import { useApp, type Quality } from "../../store/app";
import { cx, DatasetKind, RunKind, Segmented } from "../ui";
import { Icon, type IconName } from "./icons";

export const NAV: { group: string; items: { to: string; label: string; icon: IconName; hint: string }[] }[] = [
  {
    group: "Lab",
    items: [
      { to: "/", label: "Home", icon: "home", hint: "The warehouse and the pipeline" },
      { to: "/reports", label: "Reports", icon: "book", hint: "Every written report, in a reading layout" },
    ],
  },
  {
    group: "Pipeline",
    items: [
      { to: "/factory", label: "Task Factory", icon: "factory", hint: "01 Generate scenes and questions" },
      { to: "/validation", label: "Validation", icon: "validate", hint: "02 Why each question was kept or rejected" },
      { to: "/evaluation", label: "Evaluation", icon: "evaluate", hint: "03 Test models on a frozen sample" },
      { to: "/analysis", label: "Analysis", icon: "analyze", hint: "04 What the results show" },
    ],
  },
  {
    group: "Results",
    items: [
      { to: "/leaderboard", label: "Leaderboard", icon: "trophy", hint: "Every run on the selected dataset" },
      { to: "/comparison", label: "Model Comparison", icon: "compare", hint: "Paired statistics on the same tasks" },
      { to: "/explorer", label: "Task Explorer", icon: "explore", hint: "Any task, with every model's reply" },
      { to: "/reliability", label: "Reliability", icon: "shield", hint: "Abstention and view consistency" },
      { to: "/failures", label: "Failure Analysis", icon: "alert", hint: "Failure classes and gallery" },
    ],
  },
  {
    group: "Integrity",
    items: [
      { to: "/answer-order", label: "Answer Order & Integrity", icon: "shuffle", hint: "Option-order audit, integrity checks" },
      { to: "/audit", label: "Independent Audit", icon: "audit", hint: "Phase 5: reproduced numbers, ablations" },
      { to: "/reproducibility", label: "Reproducibility", icon: "repro", hint: "Frozen protocols, run manifests" },
      { to: "/export", label: "Export", icon: "export", hint: "Archives with verified checksums" },
    ],
  },
];

function Brand({ compact }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <svg width="30" height="30" viewBox="0 0 64 64" aria-hidden><rect width="64" height="64" rx="14" fill="#0b1120" stroke="rgba(148,163,184,0.25)" /><path d="M14 22 32 12l18 10v20L32 52 14 42z" fill="none" stroke="#38d6f5" strokeWidth="3.5" strokeLinejoin="round" /><path d="M14 22l18 10 18-10M32 32v20" fill="none" stroke="#7c8cff" strokeWidth="3" strokeLinejoin="round" /><circle cx="32" cy="32" r="4" fill="#f2a33a" /></svg>
      {!compact && (
        <div className="leading-tight">
          <div className="display text-[15px] font-bold tracking-[0.18em] text-fg">VISIPROBE</div>
          <div className="whitespace-nowrap font-mono text-[10px] uppercase tracking-[0.12em] text-fg-dim">Visual AI reasoning lab</div>
        </div>
      )}
    </div>
  );
}

function Nav({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Main" className="flex flex-col gap-5">
      {NAV.map((g) => (
        <div key={g.group}>
          <div className="eyebrow mb-1.5 px-3">{g.group}</div>
          <ul className="flex flex-col gap-0.5">
            {g.items.map((it) => {
              const I = Icon[it.icon];
              return (
                <li key={it.to}>
                  <NavLink to={it.to} end={it.to === "/"} onClick={onNavigate} title={it.hint}
                    className={({ isActive }) => cx("group flex items-center gap-3 rounded-lg px-3 py-2 text-[13.5px] transition-colors",
                      isActive ? "bg-gradient-to-r from-blue/20 to-transparent text-fg ring-1 ring-inset ring-blue/25" : "text-fg-muted hover:bg-white/[0.04] hover:text-fg")}>
                    <I className="shrink-0 opacity-90" />
                    <span className="truncate">{it.label}</span>
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function ContextBar() {
  const sel = useSelection();
  const health = useApi(api.health, [], 15000);
  const selectCls = "w-full min-w-[110px] truncate rounded-lg border border-line-strong bg-ink-800/90 py-1.5 pl-2.5 pr-7 text-[13.5px] text-fg hover:border-cyan/50";
  return (
    <div className="flex min-w-0 items-center gap-x-5 gap-y-2">
      <label className="flex min-w-0 max-w-[420px] flex-1 items-center gap-2">
        <span className="eyebrow hidden xl:inline">Dataset</span>
        <select aria-label="Dataset" value={sel.datasetId ?? ""} onChange={(e) => sel.setDataset(e.target.value)} className={selectCls}>
          {sel.datasets.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}
        </select>
        <span className="hidden md:inline-flex">{sel.dataset && <DatasetKind kind={sel.dataset.kind} />}</span>
      </label>
      <span className="hidden h-5 w-px bg-line-strong md:block" />
      <label className="flex min-w-0 max-w-[420px] flex-1 items-center gap-2">
        <span className="eyebrow hidden xl:inline">Results</span>
        <select aria-label="Results" value={sel.resultsId ?? ""} onChange={(e) => sel.setResults(e.target.value || null)} className={selectCls}>
          {sel.resultsForDataset.length === 0 && <option value="">No evaluation of this dataset yet</option>}
          {sel.resultsForDataset.map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}
        </select>
        {sel.results && (
          <span className="hidden gap-1 md:flex">
            {sel.results.has_real && <RunKind simulated={false} />}
            {sel.results.has_simulated && <RunKind simulated />}
          </span>
        )}
      </label>
      <div className="ml-auto flex shrink-0 items-center gap-2">
        <DisplayMenu />
        <span title={health.data ? `Connected to the VisiProbe API, version ${health.data.version}` : health.error ?? "checking"}
          className={cx("flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-mono text-[11.5px] ring-1 ring-inset",
            health.data ? "text-ok ring-ok/30" : health.error ? "text-bad ring-bad/40" : "text-fg-dim ring-line")}>
          <span className={cx("h-2 w-2 rounded-full", health.data ? "bg-ok shadow-[0_0_8px_#3ddc97]" : health.error ? "bg-bad" : "bg-fg-dim")} />
          {health.data ? `v${health.data.version}` : health.error ? "API offline" : "…"}
        </span>
      </div>
    </div>
  );
}

/** Rendering quality and motion, tucked into one menu so the top bar stays on a single line. */
function DisplayMenu() {
  const { quality, setQuality, motion: m, setMotion } = useApp();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [open]);
  const qLabel = { high: "High", balanced: "Balanced", low: "Light" }[quality];
  return (
    <div ref={ref} className="relative">
      <button onClick={() => setOpen((o) => !o)} aria-haspopup="dialog" aria-expanded={open} title={`3D quality: ${qLabel}${m === "reduced" ? ", motion off" : ""}`}
        className={cx("flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-[13px] ring-1 ring-inset transition-colors", open ? "bg-white/10 text-fg ring-line-strong" : "text-fg-muted ring-line hover:text-fg")}>
        <Icon.layers width={15} height={15} /> <span className="hidden sm:inline">Display</span>
      </button>
      {open && (
        <div role="dialog" aria-label="Display settings" className="glass absolute right-0 top-[calc(100%+8px)] z-50 w-[300px] p-4">
          <div className="eyebrow mb-2">3D rendering quality</div>
          <Segmented label="Rendering quality" value={quality} onChange={(q: Quality) => setQuality(q)}
            options={[{ value: "high", label: "High" }, { value: "balanced", label: "Balanced" }, { value: "low", label: "Light" }]} />
          <p className="mt-2 text-[12.5px] leading-relaxed text-fg-dim">High adds soft glow and finer shadows. Light turns shadows off for weaker graphics hardware.</p>
          <div className="eyebrow mb-2 mt-4">Motion</div>
          <Segmented label="Motion" value={m} onChange={setMotion} options={[{ value: "full", label: "Animated" }, { value: "reduced", label: "Still" }]} />
          <p className="mt-2 text-[12.5px] leading-relaxed text-fg-dim">Still stops ambient animation and makes camera moves instant.</p>
        </div>
      )}
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  const immersive = loc.pathname === "/";
  const reduced = useApp((s) => s.motion) === "reduced";
  useEffect(() => setOpen(false), [loc.pathname]);

  return (
    <div className="flex h-full min-h-0">
      {/* rail (desktop) */}
      <aside className="hidden w-[256px] shrink-0 flex-col gap-6 border-r border-line bg-ink-900/85 px-3 py-5 backdrop-blur lg:flex">
        <div className="px-2"><Brand /></div>
        <div className="min-h-0 flex-1 overflow-y-auto pr-1"><Nav /></div>
        <div className="mx-1 rounded-lg border border-line bg-white/[0.02] px-3 py-2.5 text-[12px] leading-relaxed text-fg-dim">
          Every number comes from stored VisiProbe files or a job you started. Simulated runs are always labelled.
        </div>
      </aside>

      {/* drawer (tablet / phone) */}
      <AnimatePresence>
        {open && (
          <motion.div className="fixed inset-0 z-50 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <div className="absolute inset-0 bg-black/60" onClick={() => setOpen(false)} />
            <motion.aside initial={{ x: -280 }} animate={{ x: 0 }} exit={{ x: -280 }} transition={{ type: "spring", damping: 30, stiffness: 300 }}
              className="absolute inset-y-0 left-0 w-[270px] overflow-y-auto border-r border-line bg-ink-900 px-3 py-5">
              <div className="mb-6 px-2"><Brand /></div>
              <Nav onNavigate={() => setOpen(false)} />
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className={cx("z-30 border-b border-line px-4 py-2.5 sm:px-6 lg:px-8", immersive ? "absolute left-0 right-0 top-0 border-transparent bg-gradient-to-b from-ink-950/85 to-transparent lg:left-[256px]" : "bg-ink-900/70 backdrop-blur")}>
          <div className="flex items-center gap-3">
            <button className="rounded-lg p-2 text-fg-muted ring-1 ring-line hover:text-fg lg:hidden" aria-label="Open navigation" onClick={() => setOpen(true)}><Icon.menu /></button>
            <div className="lg:hidden"><Brand compact /></div>
            <div className="min-w-0 flex-1"><ContextBar /></div>
          </div>
        </header>
        <main className={cx("min-h-0 flex-1", immersive ? "relative overflow-hidden" : "overflow-y-auto")}>
          <AnimatePresence mode="wait">
            <motion.div key={loc.pathname} className={immersive ? "h-full" : "mx-auto w-full max-w-[1440px] px-4 py-7 sm:px-6 lg:px-8"}
              initial={reduced ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={reduced ? undefined : { opacity: 0 }} transition={{ duration: 0.25 }}>
              {children}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
