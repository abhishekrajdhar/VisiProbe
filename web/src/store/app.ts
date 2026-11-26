import { create } from "zustand";

export type Quality = "high" | "balanced" | "low";

interface AppState {
  datasetId: string | null;
  resultsId: string | null;
  quality: Quality;
  motion: "full" | "reduced";
  setDataset: (id: string) => void;
  setResults: (id: string | null) => void;
  setQuality: (q: Quality) => void;
  setMotion: (m: "full" | "reduced") => void;
}

const read = (k: string): string | null => {
  try {
    return window.localStorage.getItem(`visiprobe.${k}`);
  } catch {
    return null;
  }
};
const write = (k: string, v: string | null) => {
  try {
    if (v === null) window.localStorage.removeItem(`visiprobe.${k}`);
    else window.localStorage.setItem(`visiprobe.${k}`, v);
  } catch {
    /* private mode: per-session only */
  }
};

const prefersReduced = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

// Choices of the viewer (which dataset and results, rendering quality, motion) persist per browser; the data never does.
export const useApp = create<AppState>((set) => ({
  datasetId: read("dataset"),
  resultsId: read("results"),
  quality: (read("quality") as Quality) || "balanced",
  motion: (read("motion") as "full" | "reduced") || (prefersReduced ? "reduced" : "full"),
  setDataset: (id) => {
    write("dataset", id);
    set({ datasetId: id, resultsId: null });
    write("results", null);
  },
  setResults: (id) => {
    write("results", id);
    set({ resultsId: id });
  },
  setQuality: (q) => {
    write("quality", q);
    set({ quality: q });
  },
  setMotion: (m) => {
    write("motion", m);
    set({ motion: m });
  },
}));
