import { useEffect, useMemo } from "react";
import { api, type DatasetBrief, type ResultsBrief } from "../services/api";
import { useApp } from "../store/app";
import { useApi } from "./useApi";

/**
 * The dataset and results the analysis pages show. Results are offered only when they were made on the selected
 * dataset: task ids repeat across datasets, so replies are never matched to another dataset's tasks.
 */
export function useSelection() {
  const { datasetId, resultsId, setDataset, setResults } = useApp();
  const ds = useApi(api.datasets, []);
  const rs = useApi(api.results, []);

  const datasets: DatasetBrief[] = ds.data ?? [];
  const dataset = datasets.find((d) => d.id === datasetId) ?? null;
  const resultsForDataset: ResultsBrief[] = useMemo(() => (rs.data ?? []).filter((r) => r.dataset_id === datasetId), [rs.data, datasetId]);
  const results = resultsForDataset.find((r) => r.id === resultsId) ?? null;

  useEffect(() => {
    if (!ds.data || ds.data.length === 0) return;
    if (!datasetId || !ds.data.some((d) => d.id === datasetId)) setDataset((ds.data.find((d) => d.id === "v3") ?? ds.data[0]).id);
  }, [ds.data, datasetId, setDataset]);

  useEffect(() => {
    if (!rs.data || !datasetId) return;
    if (resultsId && resultsForDataset.some((r) => r.id === resultsId)) return;
    setResults(resultsForDataset[0]?.id ?? null);
  }, [rs.data, datasetId, resultsId, resultsForDataset, setResults]);

  return {
    datasets, dataset, datasetId: dataset ? datasetId : null, setDataset,
    allResults: rs.data ?? [], resultsForDataset, results, resultsId: results ? resultsId : null, setResults,
    loading: ds.loading || rs.loading, error: ds.error ?? rs.error, reload: () => { ds.reload(); rs.reload(); },
  };
}
