import { motion } from "framer-motion";
import type { ReactNode, SelectHTMLAttributes, ButtonHTMLAttributes } from "react";
import { useApp } from "../store/app";

export const cx = (...xs: (string | false | null | undefined)[]) => xs.filter(Boolean).join(" ");

// ------------------------------------------------------------------------------------------------ badges
type Tone = "ok" | "bad" | "warn" | "info" | "violet" | "amber" | "muted";
const TONES: Record<Tone, string> = {
  ok: "text-[#3ddc97] bg-[#3ddc97]/10 ring-[#3ddc97]/30",
  bad: "text-[#ff6b6b] bg-[#ff6b6b]/10 ring-[#ff6b6b]/30",
  warn: "text-[#f5c451] bg-[#f5c451]/10 ring-[#f5c451]/30",
  info: "text-[#38d6f5] bg-[#38d6f5]/10 ring-[#38d6f5]/30",
  violet: "text-[#a99dff] bg-[#8b7cff]/12 ring-[#8b7cff]/35",
  amber: "text-[#f2a33a] bg-[#f2a33a]/10 ring-[#f2a33a]/30",
  muted: "text-fg-muted bg-white/5 ring-white/10",
};

export function Badge({ tone = "muted", children, title }: { tone?: Tone; children: ReactNode; title?: string }) {
  return (
    <span title={title} className={cx("inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 font-mono text-[10.5px] font-medium uppercase tracking-wider ring-1 ring-inset whitespace-nowrap", TONES[tone])}>
      {children}
    </span>
  );
}

/** How a model run was produced. Simulated runs are never shown without this label. */
export function RunKind({ simulated }: { simulated: boolean }) {
  return simulated ? (
    <Badge tone="warn" title="Mock model that reads the answer key: a pipeline check, not a model result">Simulated</Badge>
  ) : (
    <Badge tone="violet" title="Real model inference (stored replies)">Real model</Badge>
  );
}

export function DatasetKind({ kind }: { kind: string }) {
  const m: Record<string, [Tone, string, string]> = {
    frozen: ["info", "Frozen benchmark", "VisiProbe v3: versioned by hash, never regenerated here"],
    sample: ["muted", "Sample", "Ships with the repository"],
    generated: ["ok", "Generated", "Created by a Task Factory job in your workspace"],
    demo: ["amber", "Precomputed demo", "Built in advance for the demonstration; read-only"],
    external: ["muted", "External", "From VISIPROBE_DATASET"],
  };
  const [tone, label, title] = m[kind] ?? ["muted", kind, kind];
  return <Badge tone={tone} title={title}>{label}</Badge>;
}

export function StatusBadge({ status }: { status: string }) {
  const m: Record<string, [Tone, string]> = {
    completed: ["ok", "completed"], partial: ["warn", "finished with problems"], failed: ["bad", "failed"], running: ["info", "running"],
    queued: ["info", "queued"], cancelling: ["warn", "stopping"], cancelled: ["bad", "cancelled"], interrupted: ["bad", "interrupted"],
    created: ["muted", "not started"],
  };
  const [tone, label] = m[status] ?? ["muted", status];
  return <Badge tone={tone}>{status === "running" && <Pulse />}{label}</Badge>;
}

export const Pulse = () => <span className="inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-current" />;

// ------------------------------------------------------------------------------------------------ layout
export function Panel({ children, className, title, eyebrow, actions, glass }: {
  children: ReactNode; className?: string; title?: ReactNode; eyebrow?: string; actions?: ReactNode; glass?: boolean;
}) {
  return (
    <section className={cx(glass ? "glass" : "panel", "p-4 sm:p-5", className)}>
      {(title || eyebrow || actions) && (
        <header className="mb-3 flex items-start justify-between gap-3">
          <div>
            {eyebrow && <div className="eyebrow mb-1">{eyebrow}</div>}
            {title && <h3 className="display text-[15px] font-semibold text-fg">{title}</h3>}
          </div>
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

export function PageHeader({ eyebrow, title, children, actions }: { eyebrow: string; title: string; children?: ReactNode; actions?: ReactNode }) {
  const reduced = useApp((s) => s.motion) === "reduced";
  return (
    <motion.header initial={reduced ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45, ease: "easeOut" }}
      className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        <div className="eyebrow mb-2 text-cyan/80">{eyebrow}</div>
        <h1 className="display text-3xl font-semibold text-fg sm:text-[34px]">{title}</h1>
        {children && <div className="mt-2 text-[14.5px] leading-relaxed text-fg-muted">{children}</div>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </motion.header>
  );
}

export function Stat({ value, label, sub, tone }: { value: ReactNode; label: string; sub?: ReactNode; tone?: "cyan" | "violet" | "amber" | "ok" | "bad" }) {
  const color = { cyan: "text-cyan", violet: "text-[#a99dff]", amber: "text-amber", ok: "text-ok", bad: "text-bad" }[tone ?? "cyan"];
  return (
    <div className="min-w-0">
      <div className={cx("display tabular text-2xl font-semibold leading-tight sm:text-[28px]", color)}>{value}</div>
      <div className="mt-1 text-[12.5px] font-medium text-fg">{label}</div>
      {sub && <div className="mt-0.5 text-[11.5px] text-fg-dim">{sub}</div>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ states
export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 py-8 text-sm text-fg-muted">
      <span className="relative flex h-3 w-3"><span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-cyan/50" /><span className="relative inline-flex h-3 w-3 rounded-full bg-cyan" /></span>
      {label}…
    </div>
  );
}

/** Shown instead of numbers when the API cannot provide them: never a placeholder value. */
export function Unavailable({ error, what = "This data" }: { error: string | null; what?: string }) {
  return (
    <div role="alert" className="rounded-xl border border-bad/30 bg-bad/5 p-4 text-sm">
      <div className="font-medium text-bad">{what} is unavailable</div>
      <div className="mt-1 text-fg-muted">{error ?? "The API returned nothing."}</div>
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-xl border border-dashed border-line-strong p-5 text-sm text-fg-muted">{children}</div>;
}

export function Note({ children, tone = "info" }: { children: ReactNode; tone?: "info" | "warn" }) {
  return (
    <div className={cx("rounded-xl border p-3.5 text-[13px] leading-relaxed", tone === "warn" ? "border-warn/30 bg-warn/5 text-[#f4dfa8]" : "border-cyan/20 bg-cyan/5 text-fg-muted")}>
      {children}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ controls
export function Button({ variant = "primary", className, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" | "subtle" }) {
  const v = {
    primary: "bg-gradient-to-b from-[#5b9bff] to-[#3f78f0] text-white shadow-[0_8px_24px_-10px_rgba(79,140,255,0.8)] hover:from-[#6aa6ff] hover:to-[#4a84ff]",
    ghost: "bg-white/[0.04] text-fg ring-1 ring-inset ring-line-strong hover:bg-white/[0.08]",
    subtle: "bg-transparent text-fg-muted hover:text-fg hover:bg-white/[0.05]",
    danger: "bg-bad/15 text-bad ring-1 ring-inset ring-bad/40 hover:bg-bad/25",
  }[variant];
  return (
    <button {...rest} className={cx("inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-[13px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-45", v, className)} />
  );
}

export function Select({ label, className, children, ...rest }: SelectHTMLAttributes<HTMLSelectElement> & { label?: string }) {
  return (
    <label className={cx("flex min-w-0 flex-col gap-1", className)}>
      {label && <span className="eyebrow">{label}</span>}
      <select {...rest} className="min-w-0 rounded-lg border border-line-strong bg-ink-800 px-2.5 py-2 text-[13px] text-fg outline-none focus:border-cyan/60">
        {children}
      </select>
    </label>
  );
}

export function Segmented<T extends string>({ value, options, onChange, label }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void; label?: string }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-lg bg-white/[0.04] p-0.5 ring-1 ring-inset ring-line">
      {options.map((o) => (
        <button key={o.value} role="radio" aria-checked={value === o.value} onClick={() => onChange(o.value)}
          className={cx("rounded-md px-2.5 py-1.5 text-[12px] font-medium transition-colors", value === o.value ? "bg-white/10 text-fg shadow-sm" : "text-fg-muted hover:text-fg")}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Bar({ value, tone = "cyan", max = 1 }: { value: number | null; tone?: string; max?: number }) {
  const w = value === null ? 0 : Math.max(0, Math.min(1, value / max)) * 100;
  const color = { cyan: "bg-cyan", violet: "bg-[#8b7cff]", amber: "bg-amber", ok: "bg-ok", bad: "bg-bad", blue: "bg-blue" }[tone] ?? "bg-cyan";
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/[0.06]">
      <div className={cx("h-full rounded-full transition-[width] duration-700", color)} style={{ width: `${w}%` }} />
    </div>
  );
}

export function KV({ k, v }: { k: ReactNode; v: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-white/[0.05] py-1.5 text-[13px]">
      <span className="text-fg-muted">{k}</span>
      <span className="text-right font-medium text-fg tabular">{v}</span>
    </div>
  );
}
