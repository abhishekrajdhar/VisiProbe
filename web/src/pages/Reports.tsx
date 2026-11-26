// The written reports of the project (Markdown files the pipeline and the audits produced), in a reading layout:
// a grouped library on the left, the report in the middle, its sections on the right. Text is shown exactly as stored.
import { Children, isValidElement, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import { Link, useNavigate, useParams } from "react-router-dom";
import remarkGfm from "remark-gfm";
import { Badge, cx, Empty, Loading, PageHeader, Unavailable } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { api, imageUrl, type DocumentBrief } from "../services/api";

const slug = (s: string) => s.toLowerCase().replace(/[`*_~]/g, "").replace(/[^a-z0-9\s-]/g, "").trim().replace(/\s+/g, "-").slice(0, 80);
const textOf = (n: ReactNode): string =>
  typeof n === "string" || typeof n === "number" ? String(n) : Array.isArray(n) ? n.map(textOf).join("") : isValidElement(n) ? textOf((n.props as { children?: ReactNode }).children) : "";

/** Resolve a path written relative to the report's own folder into a repository-relative path. */
function resolvePath(dir: string, href: string): string {
  const parts = (href.startsWith("/") ? href.slice(1) : `${dir}/${href}`).split("/");
  const out: string[] = [];
  for (const p of parts) {
    if (p === "..") out.pop();
    else if (p && p !== ".") out.push(p);
  }
  return out.join("/");
}

const readingMinutes = (md: string) => Math.max(1, Math.round(md.split(/\s+/).length / 220));

export default function Reports() {
  const { id } = useParams();
  const nav = useNavigate();
  const list = useApi(api.documents, []);
  const docs = list.data ?? [];
  const current = id ?? docs.find((d) => d.id === "final" && d.present)?.id ?? docs.find((d) => d.present)?.id ?? null;
  const groups = useMemo(() => {
    const g: Record<string, DocumentBrief[]> = {};
    for (const d of docs) (g[d.group] ??= []).push(d);
    return Object.entries(g);
  }, [docs]);
  const [filter, setFilter] = useState("");
  const match = (d: DocumentBrief) => !filter || `${d.title} ${d.about} ${d.group}`.toLowerCase().includes(filter.toLowerCase());

  return (
    <div>
      <PageHeader eyebrow="Library · written reports" title="Reports">
        Every report the pipeline and the audits wrote, shown as stored: the final report, the per-model reports with their figures,
        the independent audit, the answer-order and integrity work, and the engineering audits.
      </PageHeader>
      {list.error && <Unavailable error={list.error} what="The report library" />}
      {!list.data && !list.error && <Loading label="Loading the report library" />}
      {list.data && (
        <div className="grid gap-6 lg:grid-cols-[290px_minmax(0,1fr)]">
          <aside className="lg:sticky lg:top-0 lg:max-h-[calc(100vh-150px)] lg:self-start lg:overflow-y-auto lg:pr-1">
            <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filter reports" aria-label="Filter reports"
              className="mb-3 w-full rounded-lg border border-line-strong bg-ink-800 px-3 py-2 text-[13.5px] text-fg outline-none placeholder:text-fg-dim focus:border-cyan/60" />
            <nav aria-label="Reports" className="flex flex-col gap-4">
              {groups.map(([g, items]) => items.some(match) && (
                <div key={g}>
                  <div className="eyebrow mb-1.5 px-1">{g}</div>
                  <ul className="flex flex-col gap-0.5">
                    {items.filter(match).map((d) => (
                      <li key={d.id}>
                        <button onClick={() => nav(`/reports/${d.id}`)} aria-current={current === d.id ? "page" : undefined} disabled={!d.present}
                          className={cx("w-full rounded-lg px-3 py-2 text-left transition-colors disabled:opacity-50",
                            current === d.id ? "bg-blue/15 ring-1 ring-inset ring-blue/40" : "hover:bg-white/[0.04]")}>
                          <div className={cx("text-[13.5px] leading-snug", current === d.id ? "font-medium text-fg" : "text-fg-muted")}>{d.title}</div>
                          {!d.present && <div className="mt-0.5 text-[12px] text-bad">not in this checkout</div>}
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </nav>
          </aside>
          {current ? <Reader key={current} id={current} docs={docs} /> : <Empty>No report is available in this checkout.</Empty>}
        </div>
      )}
    </div>
  );
}

function Reader({ id, docs }: { id: string; docs: DocumentBrief[] }) {
  const doc = useApi(() => api.document(id), [id]);
  const top = useRef<HTMLDivElement>(null);
  useEffect(() => { top.current?.scrollIntoView({ block: "start" }); }, [id]);
  const md = doc.data?.markdown ?? "";
  const dir = doc.data?.dir ?? "";
  const toc = useMemo(() => {
    const out: { level: number; text: string; id: string }[] = [];
    let fence = false;
    for (const line of md.split("\n")) {
      if (/^```/.test(line)) fence = !fence;
      const m = !fence && /^(#{2,3})\s+(.+?)\s*#*$/.exec(line);
      if (m) out.push({ level: m[1].length, text: m[2].replace(/[`*_]/g, ""), id: slug(m[2]) });
    }
    return out;
  }, [md]);
  const byPath = useMemo(() => Object.fromEntries(docs.map((d) => [d.path, d.id])), [docs]);

  if (doc.error) return <Unavailable error={doc.error} what="This report" />;
  if (!doc.data) return <div className="panel p-6"><Loading label="Loading the report" /></div>;
  if (!doc.data.present || doc.data.markdown == null)
    return <Empty><b className="text-fg">{doc.data.title}</b> is not in this checkout: <code className="font-mono text-[12.5px]">{doc.data.path}</code> does not exist.</Empty>;

  const heading = (Tag: "h2" | "h3") => ({ children }: { children?: ReactNode }) => <Tag id={slug(textOf(children))}>{children}</Tag>;
  return (
    <div ref={top} className="grid min-w-0 gap-6 2xl:grid-cols-[minmax(0,1fr)_230px] scroll-mt-4">
      <article className="panel min-w-0 px-6 py-7 sm:px-10 sm:py-9">
        <div className="mb-6 flex flex-wrap items-center gap-2 border-b border-line pb-5">
          <Badge tone="info">{doc.data.group}</Badge>
          <span className="font-mono text-[12px] text-fg-dim">{doc.data.path}</span>
          <span className="ml-auto text-[12.5px] text-fg-dim">about {readingMinutes(md)} min read</span>
        </div>
        <div className="vp-prose">
          <ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml
            components={{
              h2: heading("h2"), h3: heading("h3"),
              table: ({ children }) => <div className="vp-scroll"><table>{children}</table></div>,
              img: ({ src, alt }) => {
                const s = String(src ?? "");
                if (/^(https?:|data:)/.test(s)) return <span className="text-fg-dim">[external image not loaded: {alt}]</span>;
                return <img src={imageUrl(resolvePath(dir, s))} alt={alt ?? ""} loading="lazy" />;
              },
              a: ({ href, children }) => {
                const h = String(href ?? "");
                if (h.startsWith("#")) return <a href={h}>{children}</a>;
                if (/^https?:/.test(h)) return <a href={h} target="_blank" rel="noreferrer noopener">{children}</a>;
                const target = byPath[resolvePath(dir, h.split("#")[0])];
                return target ? <Link to={`/reports/${target}`}>{children}</Link> : <span title={`${h} (a file in the repository)`} className="text-fg">{Children.toArray(children)}</span>;
              },
            }}>
            {md}
          </ReactMarkdown>
        </div>
      </article>
      {toc.length > 2 && (
        <nav aria-label="On this page" className="hidden 2xl:block">
          <div className="sticky top-0 max-h-[calc(100vh-150px)] overflow-y-auto pr-1">
            <div className="eyebrow mb-2">On this page</div>
            <ul className="flex flex-col gap-0.5 border-l border-line">
              {toc.map((t, i) => (
                <li key={`${t.id}-${i}`}>
                  <a href={`#${t.id}`} onClick={(e) => { e.preventDefault(); document.getElementById(t.id)?.scrollIntoView({ behavior: "smooth", block: "start" }); }}
                    className={cx("-ml-px block border-l border-transparent py-1 text-[12.5px] leading-snug text-fg-dim hover:border-cyan hover:text-fg", t.level === 3 ? "pl-6" : "pl-3 text-fg-muted")}>
                    {t.text}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        </nav>
      )}
    </div>
  );
}
