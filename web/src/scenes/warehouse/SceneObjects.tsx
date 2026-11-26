// A dataset scene rebuilt in 3D from its annotation: every object at its stored centre, size and yaw, drawn with the
// equipment library. Purely a view of stored data: nothing here is sent to a model.
import { Edges, Html } from "@react-three/drei";
import type { ThreeEvent } from "@react-three/fiber";
import { Suspense, useMemo, useState } from "react";
import * as THREE from "three";
import type { SceneObject } from "../../services/api";
import { CLASS_LABELS } from "../../lib/labels";
import { Bollard, Divider, DockDoor, Drum, FittedModel, MODELS, Pallet, Rack, Robot } from "./props";
import { paletteColor, sizeToThree, toThree } from "./space";

const CARDBOARD = new THREE.Color("#c9a37a");

function ObjectBody({ o }: { o: SceneObject }) {
  const [sx, sy, sz] = sizeToThree(o.size);
  switch (o.cls) {
    case "robot":
      return <Robot deckColor={paletteColor(o.color_name, "#c0392b")} />;
    case "shelf":
      return <Rack />;
    case "pallet":
      return <Pallet />;
    case "barrel":
      return <group scale={[sx / 0.58, sy / 0.88, sz / 0.58]}><Drum color={paletteColor(o.color_name, "#3a5a8c")} /></group>;
    case "bollard":
      return <group scale={[sx / 0.18, sy / 1.0, sz / 0.18]}><Bollard /></group>;
    case "entrance":
      return <DockDoor width={sx} height={sy} />;
    case "divider":
      return <Divider width={sx} height={sy} />;
    case "crate":
      return <FittedModel url={MODELS.crate} size={[sx, sy, sz]} tint={paletteColor(o.color_name, "#4a6fa5")} keepMap={false} />;
    case "box":
    default:
      return <FittedModel url={MODELS.box} size={[sx, sy, sz]} tint={o.color_name ? paletteColor(o.color_name).lerp(CARDBOARD, 0.5) : undefined} />;
  }
}

export interface SceneObjectsProps {
  objects: SceneObject[];
  selected?: string | null;
  highlighted?: string[];
  onSelect?: (uid: string | null) => void;
  showTags?: boolean;
  dimHidden?: boolean;
}

export function SceneObjects({ objects, selected, highlighted = [], onSelect, showTags = true, dimHidden }: SceneObjectsProps) {
  const [hover, setHover] = useState<string | null>(null);
  const hl = useMemo(() => new Set(highlighted), [highlighted]);
  return (
    <group>
      {objects.map((o) => {
        const pos = toThree(o.center);
        const size = sizeToThree(o.size);
        const isSel = selected === o.uid, isHover = hover === o.uid, isHl = hl.has(o.uid);
        const vis = o.visibility ?? 1;
        return (
          <group key={o.uid} position={pos} rotation={[0, o.yaw, 0]}
            onPointerOver={(e: ThreeEvent<PointerEvent>) => { e.stopPropagation(); setHover(o.uid); document.body.style.cursor = "pointer"; }}
            onPointerOut={() => { setHover((h) => (h === o.uid ? null : h)); document.body.style.cursor = ""; }}
            onClick={(e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); onSelect?.(isSel ? null : o.uid); }}>
            <Suspense fallback={<mesh><boxGeometry args={size} /><meshStandardMaterial color="#334" wireframe /></mesh>}>
              <ObjectBody o={o} />
            </Suspense>
            {(isSel || isHover || isHl) && (
              <mesh>
                <boxGeometry args={[size[0] + 0.04, size[1] + 0.04, size[2] + 0.04]} />
                <meshBasicMaterial transparent opacity={0} depthWrite={false} />
                <Edges color={isSel ? "#38d6f5" : isHl ? "#f2a33a" : "#9fb4d8"} lineWidth={isSel ? 2.2 : 1.4} />
              </mesh>
            )}
            {showTags && (isSel || isHover || isHl) && o.label && (
              <Html position={[0, size[1] / 2 + 0.18, 0]} center distanceFactor={9} zIndexRange={[20, 0]} style={{ pointerEvents: "none" }}>
                <div className="glass whitespace-nowrap px-2 py-1 text-[11px]">
                  <span className="font-mono font-semibold text-cyan">{o.label}</span>
                  <span className="ml-1.5 text-fg-muted">{CLASS_LABELS[o.cls] ?? o.cls}</span>
                  {o.visibility !== undefined && <span className={`ml-1.5 font-mono ${dimHidden && vis < 0.02 ? "text-bad" : "text-fg-dim"}`}>{Math.round(vis * 100)}% visible</span>}
                </div>
              </Html>
            )}
          </group>
        );
      })}
    </group>
  );
}
