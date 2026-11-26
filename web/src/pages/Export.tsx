import { useEffect, useState } from "react";
import { bytes, fint, KVRow, Mono } from "../components/results/common";
import { Badge, Button, DatasetKind, Loading, Note, PageHeader, Panel, RunKind, Select, Unavailable } from "../components/ui";
import { useSelection } from "../hooks/useSelection";
import { ApiError, api, downloadUrl } from "../services/api";

type Built = Awaited<ReturnType<typeof api.exportArchive>>;
type State = { busy: boolean; result: Built | null; error: string | null; key: string | null };
const idle: State = { busy: false, result: null, error: null, key: null };


export default function ExportPage() {
  const sel = useSelection();
  const [ds, setDs] = useState<string>("");
  const [rs, setRs] = useState<string>("");
  const [dsState, setDsState] = useState<State>(idle);
  const [rsState, setRsState] = useState<State>(idle);
  useEffect(() => { if (!ds && sel.datasetId) setDs(sel.datasetId); }, [sel.datasetId, ds]);
  useEffect(() => { if (!rs && (sel.resultsId || sel.allResults[0])) setRs(sel.resultsId ?? sel.allResults[0].id); }, [sel.resultsId, sel.allResults, rs]);

  const build = async (kind: "dataset" | "results", key: string, set: (s: State) => void) => {
    set({ busy: true, result: null, error: null, key });
    try {
      const result = await api.exportArchive(kind, key);
      set({ busy: false, result, error: null, key });
    } catch (e) {
      set({ busy: false, result: null, error: e instanceof ApiError ? e.message : String(e), key });
    }
  };

  const dataset = sel.datasets.find((d) => d.id === ds) ?? null;
  const results = sel.allResults.find((r) => r.id === rs) ?? null;

  return (
    <div className="flex flex-col gap-5">
      <PageHeader eyebrow="Integrity · export" title="Export">
        Build a zip archive of a dataset or of an evaluation. Each archive carries a README and a SHA256SUMS file, and the API re-reads it and checks every
        checksum before it is offered for download. Credentials and lock files are never included.
      </PageHeader>
      {sel.error && <Unavailable error={sel.error} what="The list of datasets and results" />}
      {sel.loading && !sel.datasets.length ? <Loading label="Loading datasets and results" /> : (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
          <Panel eyebrow="Dataset archive" title="Tasks, rejections, validation report and images">
            <div className="flex flex-wrap items-end gap-3">
              <Select label="Dataset" value={ds} onChange={(e) => { setDs(e.target.value); setDsState(idle); }} className="w-full sm:w-auto sm:min-w-[280px]">
                {sel.datasets.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}
              </Select>
              <Button onClick={() => build("dataset", ds, setDsState)} disabled={!ds || dsState.busy}>{dsState.busy ? "Building…" : "Build archive"}</Button>
            </div>
            {dataset && (
              <div className="mt-3 flex flex-wrap items-center gap-2 text-[13.5px] text-fg-muted">
                <DatasetKind kind={dataset.kind} />
                <span className="tabular">{fint(dataset.tasks)} tasks · {fint(dataset.images)} images · {fint(dataset.base_scenes)} scenes</span>
                {dataset.kind === "demo" && <span>Built in advance for the demonstration; read-only.</span>}
              </div>
            )}
            <p className="mt-3 text-[13px] text-fg-dim">The frozen v3 benchmark is versioned by its own hash; if the API refuses to export it, its message is shown here as returned.</p>
            <Outcome state={dsState} kind="dataset" />
          </Panel>

          <Panel eyebrow="Evaluation archive" title="Sample, run records, predictions, metrics and report">
            <div className="flex flex-wrap items-end gap-3">
              <Select label="Results" value={rs} onChange={(e) => { setRs(e.target.value); setRsState(idle); }} className="w-full sm:w-auto sm:min-w-[280px]">
                {sel.allResults.map((r) => <option key={r.id} value={r.id}>{r.label}{r.has_simulated && !r.has_real ? " (simulated only)" : ""}</option>)}
              </Select>
              <Button onClick={() => build("results", rs, setRsState)} disabled={!rs || rsState.busy}>{rsState.busy ? "Building…" : "Build archive"}</Button>
            </div>
            {results && (
              <div className="mt-3 flex flex-wrap items-center gap-2 text-[13.5px] text-fg-muted">
                {results.has_real && <RunKind simulated={false} />}
                {results.has_simulated && <RunKind simulated />}
                <Badge>{results.source === "demo" ? "precomputed demo" : results.source}</Badge>
                <span>made on <Mono>{results.dataset_id ?? "unknown dataset"}</Mono></span>
              </div>
            )}
            {results?.has_simulated && (
              <div className="mt-3"><Note tone="warn">These results contain simulated runs: mock models that read the answer key. They test the pipeline and are labelled as such inside the archive's records; they are not model results.</Note></div>
            )}
            <Outcome state={rsState} kind="evaluation" />
          </Panel>
        </div>
      )}
    </div>
  );
}

function Outcome({ state, kind }: { state: State; kind: string }) {
  if (state.busy) return <div className="mt-4"><Loading label={`Building and verifying the ${kind} archive`} /></div>;
  if (state.error) return <div className="mt-4"><Unavailable error={state.error} what={`An archive of ${state.key}`} /></div>;
  const r = state.result;
  if (!r) return null;
  const v = (typeof r.verified === "object" && r.verified ? r.verified : null) as Record<string, any> | null;
  const ok = v ? v.ok === true : r.verified === true;
  const size = (r.bytes ?? r.size) as number | undefined;
  return (
    <div className={`mt-4 rounded-xl border p-4 ${ok ? "border-ok/30 bg-ok/5" : "border-bad/30 bg-bad/5"}`}>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        {ok ? <Badge tone="ok">checksums verified</Badge> : <Badge tone="bad">verification failed</Badge>}
        <Mono className="text-fg">{r.file}</Mono>
      </div>
      <KVRow k="Files in the archive" v={fint(r.files)} />
      <KVRow k="Size" v={bytes(size)} />
      {v && <KVRow k="Files re-read by the verifier" v={fint(v.files)} />}
      {v && kind === "dataset" && <KVRow k="Tasks that parse, each with its image" v={fint(v.tasks)} />}
      {v && Array.isArray(v.problems) && v.problems.length > 0 && (
        <ul className="mt-2 list-disc pl-5 text-[13.5px] text-bad">{v.problems.map((p: string) => <li key={p}>{p}</li>)}</ul>
      )}
      {ok ? (
        <a href={downloadUrl(r.file)} download={r.file}
          className="mt-3 inline-flex items-center justify-center gap-2 rounded-lg bg-gradient-to-b from-[#5b9bff] to-[#3f78f0] px-3.5 py-2 text-[13.5px] font-medium text-white hover:from-[#6aa6ff] hover:to-[#4a84ff]">
          Download {kind} (.zip)
        </a>
      ) : <p className="mt-2 text-[13.5px] text-fg-muted">The archive is not offered for download because its verification failed.</p>}
    </div>
  );
}
