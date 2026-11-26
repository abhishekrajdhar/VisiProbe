import { Details, Facts, fint, Hash, mn, isNum, Json, KVGrid, KVRow, LoadGate, Mono, ResultsBanner, RunTag, SelectionGate, SourceLine, StatusPill, Table, useResults } from "../components/results/common";
import { Badge, DatasetKind, Loading, Note, PageHeader, Panel, StatusBadge, Unavailable, ReportLink } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { api, type ResultsSummary } from "../services/api";

type M = Record<string, any>;

export default function Reproducibility() {
  const { sel, res } = useResults();
  const protos = useApi(api.protocols, []);
  const ds = useApi(sel.datasetId ? () => api.dataset(sel.datasetId!) : null, [sel.datasetId]);
  return (
    <div className="flex flex-col gap-5">
      <PageHeader eyebrow="Integrity · reproducibility" title="Reproducibility"
        actions={<><ReportLink id="phase2-audit">Pre-evaluation audit</ReportLink><ReportLink id="security">Security and reliability</ReportLink></>}>
        Everything needed to re-run or audit an evaluation: the frozen protocols and task subsets, what was sent to which model version on which
        tasks, what it cost in tokens, what failed, and the provider smoke checks made before the first request.
      </PageHeader>

      <SelectionGate sel={sel}>
        <LoadGate l={res} what="These results">{(d) => <Manifests d={d} />}</LoadGate>
      </SelectionGate>

      <Panel eyebrow="Frozen before the first request" title="Evaluation protocols">
        {protos.error ? <Unavailable error={protos.error} what="The protocol list" /> : !protos.data ? <Loading label="Loading protocols" /> : (
          <Table rows={protos.data.protocols} rowKey={(p) => p.file} empty="No protocol has been frozen yet. Held-out tasks cannot be sent to a real model until one exists." cols={[
            { key: "f", label: "Protocol", render: (p) => <><Mono className="whitespace-nowrap text-fg">{String(p.file).split("/").pop()}</Mono><div className="mt-0.5 whitespace-nowrap text-[12.5px] text-fg-dim tabular">frozen {String(p.frozen_at ?? "n/a").replace("T", " ")}</div></> },
            { key: "sha", label: "Protocol sha256", render: (p) => <Hash value={p.protocol_sha256} /> },
            { key: "m", label: "Models", render: (p) => (p.models ?? []).map(mn).join(", ") || "n/a" },
            { key: "s", label: "Subset", render: (p) => <Mono className="whitespace-nowrap">{p.subset ?? "n/a"}</Mono> },
            { key: "d", label: "Dataset tasks sha256", render: (p) => <Hash value={p.dataset} /> },
            { key: "c", label: "Pinned code files", render: (p) => ((p.code_files ?? []).length ? <Details summary={`${p.code_files.length} files`}><ul className="font-mono text-[12.5px] text-fg-muted">{p.code_files.map((c: string) => <li key={c}>{c}</li>)}</ul></Details> : <span className="text-fg-dim">none</span>) },
          ]} caption="Each protocol pins the dataset hash, the task subset, the prompt and the hashes of the evaluation source files it was frozen with. The API lists the pinned file names; their hashes are in the protocol files themselves." />
        )}
      </Panel>

      <Panel eyebrow="Fixed samples" title="Task subsets">
        {protos.error ? <Unavailable error={protos.error} what="The subset list" /> : !protos.data ? <Loading label="Loading subsets" /> : (
          <Table rows={protos.data.subsets} rowKey={(s) => s.file} empty="No subset has been drawn." cols={[
            { key: "n", label: "Subset", render: (s) => <><Mono className="text-fg">{s.name ?? "n/a"}</Mono><div><Mono className="text-[11.5px] text-fg-dim">{s.file}</Mono></div></> },
            { key: "sp", label: "Split", render: (s) => (s.split ? <Badge tone={s.split === "test" ? "info" : "amber"}>{s.split}</Badge> : "n/a") },
            { key: "z", label: "Tasks", num: true, render: (s) => fint(s.size) },
            { key: "seed", label: "Seed", num: true, render: (s) => fint(s.seed) },
            { key: "h", label: "Task ids sha256", render: (s) => <Hash value={s.task_ids_sha256} /> },
          ]} />
        )}
      </Panel>

      {sel.datasetId && (
        <Panel eyebrow="Dataset" title={sel.dataset?.label ?? sel.datasetId}>
          {ds.error ? <Unavailable error={ds.error} what="The dataset card" /> : !ds.data ? <Loading label="Loading the dataset card" /> : !ds.data.card ? (
            <Note>No dataset card is stored for this dataset.</Note>
          ) : (
            <>
              <div className="mb-3"><DatasetKind kind={ds.data.kind} /></div>
              <KVGrid>
                {["name", "dataset_version", "config_hash", "base_seed", "base_scenes", "images", "tasks"].map((k) => (
                  <KVRow key={k} k={k.replace(/_/g, " ")} v={ds.data!.card![k] == null ? "n/a" : isNum(ds.data!.card![k]) ? fint(ds.data!.card![k]) : <Mono className="text-fg">{String(ds.data!.card![k])}</Mono>} />
                ))}
              </KVGrid>
              <SourceLine paths={[ds.data.path]} />
            </>
          )}
        </Panel>
      )}
    </div>
  );
}

function Manifests({ d }: { d: ResultsSummary }) {
  const rich = (d.summary?.runs ?? {}) as Record<string, M>;
  const flat = (d.runs ?? {}) as Record<string, M>;
  const ids = [...new Set([...Object.keys(flat), ...Object.keys(rich)])];
  const run = (id: string): M => ({ ...(flat[id] ?? {}), ...(rich[id] ?? {}) });
  const checks = Object.entries(((d.provider_checks as M | null)?.checks ?? {}) as Record<string, M>);
  return (
    <div className="flex flex-col gap-5">
      <ResultsBanner data={d} />
      <Panel eyebrow={`Results · ${d.label}`} title="Run manifests">
        <Table rows={ids} rowKey={(id) => id} empty="No runs recorded in this results folder." cols={[
          { key: "r", label: "Run", render: (id) => <RunTag run={id} simulated={!!run(id).simulated} blind={run(id).blind} split={run(id).split} /> },
          { key: "s", label: "Status", render: (id) => <>{run(id).status ? <StatusBadge status={run(id).status} /> : <span className="text-fg-dim">n/a</span>}{run(id).reason && <div className="mt-1 text-[12.5px] text-fg-dim">{run(id).reason}</div>}</> },
          { key: "v", label: "Version reported by the provider", render: (id) => <Mono>{(run(id).model_versions_reported ?? []).join(", ") || "n/a"}</Mono> },
          { key: "t", label: "Tasks · scored · failed", num: true, render: (id) => `${fint(run(id).n_tasks)} · ${fint(run(id).n_scored)} · ${fint(run(id).n_failed)}` },
          { key: "h", label: "Task ids sha256", render: (id) => <Hash value={run(id).task_ids_sha256} /> },
          { key: "tok", label: "Tokens in / out", num: true, render: (id) => `${fint(run(id).tokens?.input)} / ${fint(run(id).tokens?.output)}` },
          { key: "f", label: "Finished", render: (id) => <span className="whitespace-nowrap tabular">{String(run(id).finished ?? "n/a").replace("T", " ")}</span> },
        ]} />
        <div className="mt-4 flex flex-col gap-2">
          {ids.map((id) => {
            const r = run(id);
            return (
              <Details key={id} summary={<span className="inline-flex flex-wrap items-center gap-2">Full manifest: <Mono className="text-fg">{id}</Mono>{r.simulated ? <Badge tone="warn">simulated</Badge> : null}</span>}>
                <KVGrid>
                  <KVRow k="Provider · model id" v={<Mono className="text-fg">{`${r.provider ?? "n/a"} · ${r.model ?? "n/a"}`}</Mono>} />
                  <KVRow k="Prompt" v={`${r.prompt_version ?? "n/a"}${r.prompt_fingerprint ? ` (${r.prompt_fingerprint})` : ""}`} />
                  <KVRow k="Protocol" v={<Mono className="text-fg">{r.dataset?.protocol ?? "n/a"}</Mono>} />
                  <KVRow k="Dataset" v={r.dataset ? <Mono className="text-fg">{`${r.dataset.root ?? "?"} · config ${r.dataset.config_hash ?? "?"} · v${r.dataset.dataset_version ?? "?"}`}</Mono> : "n/a"} />
                  <KVRow k="Subset" v={r.subset ? <Mono className="text-fg">{`${r.subset.name} · ${r.subset.split} · ${r.subset.size} tasks · seed ${r.subset.seed}`}</Mono> : "none"} />
                  <KVRow k="Split" v={r.split ?? "n/a"} />
                  <KVRow k="Requests: called · cached · errors" v={r.counts ? `${fint(r.counts.called)} · ${fint(r.counts.cached)} · ${fint(r.counts.errors)}` : "n/a"} />
                  <KVRow k="Failures" v={r.failures && Object.keys(r.failures).length ? <Facts value={r.failures} /> : r.failures ? "none" : "n/a"} />
                  <KVRow k="Started" v={r.started ?? "n/a"} />
                  <KVRow k="Finished" v={r.finished ?? "n/a"} />
                  <KVRow k="Image policy" v={r.image_policy ?? "n/a"} />
                  <KVRow k="VisiProbe · Python" v={`${r.visiprobe_version ?? "n/a"} · ${r.python ?? "n/a"}`} />
                  <KVRow k="Rate limit · concurrency" v={`${r.rate_limit_rpm != null ? fint(r.rate_limit_rpm) : "n/a"} rpm · ${r.concurrency ?? "n/a"}`} />
                  <KVRow k="Subset task ids sha256" v={<Mono>{r.subset?.task_ids_sha256 ?? "n/a"}</Mono>} />
                </KVGrid>
                <div className="eyebrow mb-1">Parameters sent</div>
                {r.params ? <Json value={r.params} maxHeight={240} /> : <p className="text-[13.5px] text-fg-dim">None recorded.</p>}
              </Details>
            );
          })}
        </div>
        <SourceLine paths={[d.path ? `${d.path}/runs/` : null, d.path ? `${d.path}/metrics/summary.json` : null]} />
      </Panel>

      <Panel eyebrow="Before the first request" title="Provider smoke checks">
        {!checks.length ? (
          <Note>No provider check is stored with these results{(d.summary?.leaderboard ?? []).every((r) => r.simulated) ? " (simulated runs need none)" : ""}. <Mono>visiprobe check-providers</Mono> sends one small request per model.</Note>
        ) : (
          <div className="flex flex-col gap-4">
            {(d.provider_checks as M)?.prompt_fingerprint && <p className="text-[13.5px] text-fg-muted">Prompt fingerprint checked: <Mono>{(d.provider_checks as M).prompt_fingerprint}</Mono></p>}
            {checks.map(([name, rec]) => (
              <div key={name} className="rounded-lg border border-line p-3">
                <div className="mb-2 flex flex-wrap items-center gap-2 text-[13.5px]">
                  {rec.passed ? <Badge tone="ok">passed</Badge> : <Badge tone="bad">not passed</Badge>}
                  <b className="text-fg">{name}</b>
                  <Mono>{rec.provider} / {rec.model}</Mono>
                  <span className="text-fg-dim tabular">checked {rec.checked_at ?? "n/a"}</span>
                  {rec.simulated && <Badge tone="warn">simulated</Badge>}
                </div>
                <Table dense rows={Object.entries((rec.steps ?? {}) as Record<string, M>)} rowKey={([k]) => k} cols={[
                  { key: "s", label: "Step", render: ([k]) => k.replace(/_/g, " ") },
                  { key: "r", label: "Result", render: ([, v]) => <StatusPill status={v.ok ? "pass" : "fail"} /> },
                  { key: "d", label: "Detail", render: ([, v]) => { const det = Object.fromEntries(Object.entries(v).filter(([a]) => a !== "ok" && a !== "raw_response")); return <Facts value={det.detail ?? det} />; } },
                ]} />
              </div>
            ))}
          </div>
        )}
      </Panel>
      {ids.some((id) => run(id).status === "skipped") && <Note>Runs with status <b>skipped</b> were configured but not run; their reason is stated above and nothing was substituted for them.</Note>}
    </div>
  );
}

