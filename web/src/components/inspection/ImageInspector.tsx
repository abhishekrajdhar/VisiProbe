// The rendered image a model is shown, with optional layers drawn from the stored annotation: visible and full (amodal)
// boxes, object tags, the instance mask and the depth map. The layers are for people inspecting the benchmark; a model
// only ever receives the plain image and the question.
import { useMemo, useState } from "react";
import { CLASS_LABELS } from "../../lib/labels";
import { imageUrl, renderUrl, type ViewPayload } from "../../services/api";
import { cx, Segmented } from "../ui";

export type Layer = "image" | "mask" | "depth";

export function ImageInspector({ view, image, highlighted = [], selected, onSelect, defaultBoxes = true, caption }: {
  view: ViewPayload; image?: string; highlighted?: string[]; selected?: string | null; onSelect?: (uid: string | null) => void;
  defaultBoxes?: boolean; caption?: string;
}) {
  const [layer, setLayer] = useState<Layer>("image");
  const [boxes, setBoxes] = useState(defaultBoxes);
  const [amodal, setAmodal] = useState(true);
  const hl = useMemo(() => new Set(highlighted), [highlighted]);
  const src = layer === "image" ? imageUrl(image ?? view.image) : renderUrl(layer === "mask" ? view.mask : view.depth, layer);
  const objs = view.objects.filter((o) => o.bbox_amodal || o.bbox_visible);
  const shown = boxes ? objs.filter((o) => hl.size === 0 || hl.has(o.uid) || selected === o.uid) : objs.filter((o) => selected === o.uid);

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        <Segmented label="Image layer" value={layer} onChange={setLayer}
          options={[{ value: "image", label: "Model's view" }, { value: "mask", label: "Segmentation" }, { value: "depth", label: "Depth" }]} />
        <label className="flex items-center gap-1.5 text-[12px] text-fg-muted"><input type="checkbox" checked={boxes} onChange={(e) => setBoxes(e.target.checked)} className="accent-cyan" />Boxes and tags</label>
        <label className="flex items-center gap-1.5 text-[12px] text-fg-muted"><input type="checkbox" checked={amodal} onChange={(e) => setAmodal(e.target.checked)} className="accent-cyan" />Hidden extent</label>
        <span className="ml-auto font-mono text-[10.5px] text-fg-dim">{view.scene_id} · {view.width}×{view.height}</span>
      </div>
      <div className="relative overflow-hidden rounded-xl border border-line bg-black" style={{ aspectRatio: `${view.width} / ${view.height}` }}>
        <img src={src} alt={layer === "image" ? `Rendered view ${view.scene_id} as shown to models` : `${layer} of ${view.scene_id}`} className="absolute inset-0 h-full w-full object-contain" />
        <svg viewBox={`0 0 ${view.width} ${view.height}`} className="absolute inset-0 h-full w-full" role="img" aria-label="Object annotations">
          {shown.map((o) => {
            const isSel = selected === o.uid, isHl = hl.has(o.uid);
            const color = isSel ? "#38d6f5" : isHl ? "#f2a33a" : "#9fb4d8";
            const vis = o.visibility ?? 1;
            const hidden = vis < 0.02;
            const am = o.bbox_amodal, bv = o.bbox_visible;
            return (
              <g key={o.uid} className="cursor-pointer" onClick={() => onSelect?.(isSel ? null : o.uid)}>
                {amodal && am && (
                  <rect x={am[0]} y={am[1]} width={am[2] - am[0]} height={am[3] - am[1]} fill="none" stroke={hidden ? "#ff6b6b" : color} strokeOpacity={0.75} strokeWidth={1.6} strokeDasharray="6 4" />
                )}
                {bv && !hidden && (
                  <rect x={bv[0]} y={bv[1]} width={bv[2] - bv[0]} height={bv[3] - bv[1]} fill={isSel ? "rgba(56,214,245,0.10)" : "transparent"} stroke={color} strokeWidth={isSel ? 2.6 : 1.8} rx={2} />
                )}
                {(am || bv) && (
                  <g transform={`translate(${(bv ?? am)![0]}, ${Math.max(14, (bv ?? am)![1] - 4)})`}>
                    <rect x={0} y={-14} width={Math.max(46, 8 + (o.label.length + 6) * 7.2)} height={16} rx={3} fill="rgba(5,7,13,0.82)" stroke={color} strokeWidth={0.8} />
                    <text x={5} y={-2.5} fontSize={11} fontFamily="JetBrains Mono Variable, monospace" fill={hidden ? "#ff9b9b" : color}>{o.label} {Math.round(vis * 100)}%</text>
                  </g>
                )}
              </g>
            );
          })}
        </svg>
        {layer !== "image" && (
          <div className="absolute bottom-2 left-2 rounded-md bg-black/70 px-2 py-1 font-mono text-[10.5px] text-fg-muted">
            {layer === "mask" ? "one colour per object instance; floor and walls grey" : "camera-space depth: near warm, far cool"} · never sent to models
          </div>
        )}
      </div>
      {caption && <div className="text-[11.5px] text-fg-dim">{caption}</div>}
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-fg-dim">
        <span><Swatch c="#9fb4d8" /> visible extent</span><span><Swatch c="#9fb4d8" dashed /> full extent (simulator)</span>
        <span><Swatch c="#ff6b6b" dashed /> fully hidden from this camera</span><span><Swatch c="#f2a33a" /> named in the question</span>
      </div>
    </div>
  );
}

const Swatch = ({ c, dashed }: { c: string; dashed?: boolean }) => (
  <span className={cx("mr-1 inline-block h-2.5 w-4 rounded-sm align-middle", dashed ? "border border-dashed" : "border-2")} style={{ borderColor: c }} />
);

/** Objects of a view as a compact, selectable list (tag, class, visibility). */
export function ObjectList({ view, highlighted = [], selected, onSelect }: { view: ViewPayload; highlighted?: string[]; selected?: string | null; onSelect?: (uid: string | null) => void }) {
  const hl = new Set(highlighted);
  const rows = [...view.objects].sort((a, b) => Number(hl.has(b.uid)) - Number(hl.has(a.uid)) || (b.visibility ?? 0) - (a.visibility ?? 0));
  return (
    <div className="max-h-[260px] overflow-y-auto rounded-lg border border-line">
      <table className="vp-table">
        <thead><tr><th>Tag</th><th>Object</th><th className="num">Visible</th><th className="num">Pixels</th><th>Hidden by</th></tr></thead>
        <tbody>
          {rows.map((o) => {
            const occ = o.occluded_by && !Array.isArray(o.occluded_by) ? Object.keys(o.occluded_by) : [];
            const lab = (uid: string) => view.objects.find((x) => x.uid === uid)?.label ?? uid;
            return (
              <tr key={o.uid} onClick={() => onSelect?.(selected === o.uid ? null : o.uid)} className={cx("cursor-pointer", selected === o.uid && "bg-cyan/10")}>
                <td className="font-mono">{o.label}{hl.has(o.uid) && <span className="ml-1 text-amber">●</span>}</td>
                <td className="text-fg-muted">{CLASS_LABELS[o.cls] ?? o.cls}{o.color_name ? ` · ${o.color_name}` : ""}</td>
                <td className={cx("num", (o.visibility ?? 1) < 0.02 ? "text-bad" : (o.visibility ?? 1) < 0.5 ? "text-warn" : "")}>{o.visibility !== undefined ? `${Math.round(o.visibility * 100)}%` : "n/a"}</td>
                <td className="num text-fg-muted">{o.pixels_visible ?? "n/a"}</td>
                <td className="text-fg-dim">{occ.map(lab).join(", ") || "-"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
