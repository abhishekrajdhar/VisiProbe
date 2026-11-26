// The Home environment: a night-time autonomous warehouse with the four pipeline stages as platforms in the main aisle.
// Decorative layout is seeded (identical on every load); the only data drawn (the Analyze bars) comes from the API.
import { Text } from "@react-three/drei";
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";
import { useApp } from "../../store/app";
import { MAT, useConcrete, useCorrugated } from "./materials";
import { Bollard, CeilingLamp, DockDoor, Drum, ModelInstances, MODELS, PalletInstances, RackInstances, Robot, instanceMatrix } from "./props";
import { FloorLine, HazardZone } from "./Shell";
import { paletteColor, rng } from "./space";

export interface StageDef { id: string; num: string; title: string; z: number; x: number }
export const STAGES: StageDef[] = [
  { id: "generate", num: "01", title: "GENERATE", x: -1.5, z: 1.5 },
  { id: "validate", num: "02", title: "VALIDATE", x: 1.5, z: -5.5 },
  { id: "evaluate", num: "03", title: "EVALUATE", x: -1.5, z: -12.5 },
  { id: "analyze", num: "04", title: "ANALYZE", x: 1.5, z: -19.5 },
];

const BAY = 2.2, RACK_H = 2.15, DEPTH = 0.7;
const ROWS = [-6.2, -5.45, 5.45, 6.2, -11.4, -10.65, 10.65, 11.4];
const Z_START = 4, BAYS = 22;

function useLayout() {
  return useMemo(() => {
    const r = rng(20261126);
    type Item = { pos: [number, number, number]; yaw: number; size: [number, number, number] };
    const racks: THREE.Matrix4[] = [], boxes: Item[] = [], nearBoxes: Item[] = [];
    const pallets: THREE.Matrix4[] = [];
    for (const x of ROWS) {
      for (let i = 0; i < BAYS; i++) {
        const z = Z_START - i * (BAY + 0.08);
        for (const stack of [0, 1]) {
          const yc = RACK_H / 2 + stack * RACK_H;
          racks.push(instanceMatrix([x, yc, z], Math.PI / 2, [1, 1, 1]));
          for (const top of [0.3, 1.15, 2.0]) {
            const yBase = stack * RACK_H + top;
            if (r() < 0.12) continue;                            // some empty slots
            const onPallet = r() < 0.55;
            if (onPallet) pallets.push(instanceMatrix([x, yBase + 0.075, z + (r() - 0.5) * 0.3], Math.PI / 2 + (r() - 0.5) * 0.04, [0.58, 1, 0.58]));
            const n = 1 + Math.floor(r() * 3);
            let used = -0.95;
            for (let k = 0; k < n && used < 0.8; k++) {
              const w = 0.36 + r() * 0.3, h = 0.28 + r() * 0.42, d = 0.38 + r() * 0.22;
              if (yBase + (onPallet ? 0.15 : 0) + h > stack * RACK_H + top + 0.8) continue;
              const zc = z + used + w / 2;
              used += w + 0.05;
              boxes.push({ pos: [x + (r() - 0.5) * 0.06, yBase + (onPallet ? 0.15 : 0) + h / 2, zc], yaw: Math.PI / 2 + (r() - 0.5) * 0.08, size: [w, h, Math.min(d, DEPTH - 0.05)] });
            }
          }
        }
      }
    }
    // floor stacks along the aisle edges (pallet + boxes)
    const floorPallets: THREE.Matrix4[] = [];
    for (const [x, z] of [[-3.6, -2.5], [3.7, -9], [-3.8, -15.5], [3.6, -24], [-3.4, -28], [3.9, 2.5]]) {
      const yaw = (r() - 0.5) * 0.4;
      floorPallets.push(instanceMatrix([x, 0.075, z], yaw, [1, 1, 1]));
      for (let layer = 0; layer < 2; layer++)
        for (const [dx, dz] of [[-0.3, -0.25], [0.3, -0.25], [-0.3, 0.25], [0.3, 0.25]]) {
          if (layer === 1 && r() < 0.35) continue;
          const h = 0.32 + r() * 0.06;
          nearBoxes.push({ pos: [x + dx, 0.15 + h / 2 + layer * 0.4, z + dz], yaw: yaw + (r() - 0.5) * 0.06, size: [0.56, h, 0.46] });
        }
    }
    return { racks, boxes, nearBoxes, pallets: [...pallets, ...floorPallets] };
  }, []);
}

/** A glowing guide path along the stages: a tube with a slowly travelling dash pattern. */
function GuidePath() {
  const reduced = useApp((s) => s.motion) === "reduced";
  const { geometry, material } = useMemo(() => {
    const pts = [new THREE.Vector3(0, 0.02, 6), ...STAGES.map((s) => new THREE.Vector3(s.x, 0.02, s.z)), new THREE.Vector3(0, 0.02, -26)];
    const curve = new THREE.CatmullRomCurve3(pts, false, "catmullrom", 0.4);
    const g = new THREE.TubeGeometry(curve, 300, 0.035, 8, false);
    const c = document.createElement("canvas");
    c.width = 256; c.height = 4;
    const ctx = c.getContext("2d")!;
    const grad = ctx.createLinearGradient(0, 0, 256, 0);
    grad.addColorStop(0, "rgba(56,214,245,0.15)"); grad.addColorStop(0.5, "rgba(120,235,255,1)"); grad.addColorStop(1, "rgba(56,214,245,0.15)");
    ctx.fillStyle = grad; ctx.fillRect(0, 0, 256, 4);
    const t = new THREE.CanvasTexture(c);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(18, 1);
    const m = new THREE.MeshBasicMaterial({ map: t, color: new THREE.Color("#7fe9ff"), transparent: true, opacity: 0.95, toneMapped: false });
    return { geometry: g, material: m };
  }, []);
  useFrame((_, dt) => { if (!reduced && material.map) material.map.offset.x -= dt * 0.35; });
  return <mesh geometry={geometry} material={material} />;
}

/** The four stage platforms: pickable, with a hologram for each stage. */
function Platform({ s, active, hovered, onHover, onSelect, analyzeBars }: {
  s: StageDef; active: boolean; hovered: boolean; onHover: (id: string | null) => void; onSelect: (id: string) => void; analyzeBars: { label: string; value: number; color: string }[];
}) {
  const ring = useRef<THREE.MeshStandardMaterial>(null);
  const holo = useRef<THREE.Group>(null);
  const reduced = useApp((st) => st.motion) === "reduced";
  const lit = active || hovered;
  useFrame((st, dt) => {
    if (ring.current) ring.current.emissiveIntensity = THREE.MathUtils.lerp(ring.current.emissiveIntensity, lit ? 3.2 : 1.2, Math.min(1, dt * 6));
    if (holo.current && !reduced) holo.current.rotation.y += dt * (s.id === "analyze" ? 0.15 : 0.35);
    if (holo.current && !reduced && s.id === "validate") holo.current.children[1] && (holo.current.children[1].position.y = 0.7 + Math.sin(st.clock.elapsedTime * 1.6) * 0.45);
  });
  return (
    <group position={[s.x, 0, s.z]}
      onPointerOver={(e: ThreeEvent<PointerEvent>) => { e.stopPropagation(); onHover(s.id); document.body.style.cursor = "pointer"; }}
      onPointerOut={() => { onHover(null); document.body.style.cursor = ""; }}
      onClick={(e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); onSelect(s.id); }}>
      <mesh position={[0, 0.05, 0]} material={MAT.graphite} castShadow receiveShadow><cylinderGeometry args={[1.45, 1.55, 0.1, 64]} /></mesh>
      <mesh position={[0, 0.102, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.32, 1.42, 96]} />
        <meshStandardMaterial ref={ring} color="#0a2a33" emissive="#38d6f5" emissiveIntensity={1.2} toneMapped={false} />
      </mesh>
      <mesh position={[0, 0.101, 0]} rotation={[-Math.PI / 2, 0, 0]}><circleGeometry args={[1.3, 64]} /><meshStandardMaterial color="#0b1220" metalness={0.6} roughness={0.35} /></mesh>
      <Text position={[0, 0.106, 1.0]} rotation={[-Math.PI / 2, 0, 0]} fontSize={0.2} color={lit ? "#bff6ff" : "#7aa7b4"} anchorX="center" letterSpacing={0.12}>{`${s.num}  ${s.title}`}</Text>
      <group ref={holo} position={[0, 0.12, -0.1]}>
        {s.id === "generate" && <GenerateHolo />}
        {s.id === "validate" && <ValidateHolo />}
        {s.id === "evaluate" && <EvaluateHolo />}
        {s.id === "analyze" && <AnalyzeHolo bars={analyzeBars} />}
      </group>
      {lit && <pointLight position={[0, 1.4, 0]} intensity={6} distance={5} color="#38d6f5" />}
    </group>
  );
}

const holoMat = new THREE.MeshStandardMaterial({ color: "#0d3340", emissive: "#38d6f5", emissiveIntensity: 1.6, transparent: true, opacity: 0.85, toneMapped: false });
const holoWire = new THREE.MeshBasicMaterial({ color: "#6fe3ff", wireframe: true, transparent: true, opacity: 0.55, toneMapped: false });

function GenerateHolo() {
  // a miniature scene being assembled: a pallet footprint, stacked parcels in wireframe and a solid core
  return (
    <group position={[0, 0.25, 0]}>
      <mesh position={[0, 0, 0]} material={holoWire}><boxGeometry args={[1.1, 0.06, 0.9]} /></mesh>
      {[[-0.28, 0.24, -0.2, 0.42], [0.25, 0.2, -0.18, 0.36], [0, 0.22, 0.22, 0.4], [-0.05, 0.62, -0.05, 0.34]].map(([x, y, z, s], i) => (
        <mesh key={i} position={[x, y, z]} material={i === 3 ? holoMat : holoWire}><boxGeometry args={[s, s * 0.9, s]} /></mesh>
      ))}
    </group>
  );
}

function ValidateHolo() {
  // a camera frustum looking at a parcel, with a scanning plane moving through it
  return (
    <group>
      <mesh position={[0, 0.6, 0]} material={holoWire}><coneGeometry args={[0.55, 1.1, 4, 1, true]} /></mesh>
      <mesh position={[0, 0.7, 0]} rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[0.9, 0.9]} /><meshBasicMaterial color="#38d6f5" transparent opacity={0.18} side={THREE.DoubleSide} toneMapped={false} /></mesh>
      <mesh position={[0, 0.3, 0]} material={holoMat}><boxGeometry args={[0.36, 0.3, 0.36]} /></mesh>
    </group>
  );
}

function EvaluateHolo() {
  // a model "core" receiving a question stream; three reply bars
  return (
    <group>
      <mesh position={[0, 0.75, 0]} material={holoMat}><octahedronGeometry args={[0.34, 0]} /></mesh>
      <mesh position={[0, 0.75, 0]} material={holoWire}><icosahedronGeometry args={[0.55, 1]} /></mesh>
      {[-0.35, 0, 0.35].map((x, i) => <mesh key={i} position={[x, 0.12 + i * 0.05, 0.5]} material={holoMat}><boxGeometry args={[0.18, 0.2 + i * 0.1, 0.06]} /></mesh>)}
    </group>
  );
}

function AnalyzeHolo({ bars }: { bars: { label: string; value: number; color: string }[] }) {
  // bars from stored real results; none are drawn without data
  if (!bars.length) return <mesh position={[0, 0.3, 0]} material={holoWire}><boxGeometry args={[1, 0.5, 0.2]} /></mesh>;
  const w = 1.6 / bars.length;
  return (
    <group position={[-0.8 + w / 2, 0, 0]}>
      {bars.map((b, i) => (
        <group key={b.label} position={[i * w, 0, 0]}>
          <mesh position={[0, (b.value * 1.4) / 2, 0]}>
            <boxGeometry args={[w * 0.62, Math.max(0.02, b.value * 1.4), 0.22]} />
            <meshStandardMaterial color={b.color} emissive={b.color} emissiveIntensity={0.9} transparent opacity={0.9} toneMapped={false} />
          </mesh>
          <Text position={[0, b.value * 1.4 + 0.12, 0]} fontSize={0.09} color="#d7e3f4" anchorX="center">{`${Math.round(b.value * 100)}%`}</Text>
        </group>
      ))}
    </group>
  );
}

/** Beam of a ceiling lamp: a real spot light (no shadows) plus a soft light cone drawn as one additive mesh.
 * (Drei's volumetric SpotLight cost far more than the scene itself on integrated GPUs.) */
let coneMat: THREE.MeshBasicMaterial | null = null;
function lightConeMaterial() {
  if (coneMat) return coneMat;
  const c = document.createElement("canvas");
  c.width = 4; c.height = 128;
  const g = c.getContext("2d")!;
  const grad = g.createLinearGradient(0, 0, 0, 128);
  grad.addColorStop(0, "rgba(255,255,255,1)"); grad.addColorStop(0.35, "rgba(255,255,255,0.35)"); grad.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = grad; g.fillRect(0, 0, 4, 128);
  coneMat = new THREE.MeshBasicMaterial({ color: "#ffd9a0", alphaMap: new THREE.CanvasTexture(c), transparent: true, opacity: 0.05,
    blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, toneMapped: false, fog: true });
  return coneMat;
}

function LampCone() {
  return (
    <group>
      {/* a point light, not a spot light: with four spot lights the frame rate collapsed in testing (ANGLE / Metal) */}
      <pointLight position={[0, -0.6, 0]} intensity={16} distance={16} decay={1.6} color="#ffe2b0" />
      <mesh position={[0, -3.9, 0]} material={lightConeMaterial()}><coneGeometry args={[2.3, 7.4, 32, 1, true]} /></mesh>
    </group>
  );
}

/** Robots driving loops on the floor (seeded paths). */
function PatrolRobot({ path, color, speed, phase }: { path: THREE.Vector3[]; color: string; speed: number; phase: number }) {
  const g = useRef<THREE.Group>(null);
  const reduced = useApp((s) => s.motion) === "reduced";
  const curve = useMemo(() => new THREE.CatmullRomCurve3(path, true, "catmullrom", 0.3), [path]);
  const len = useMemo(() => curve.getLength(), [curve]);
  const t = useRef(phase);
  const deck = useMemo(() => paletteColor(color), [color]);
  useFrame((_, dt) => {
    if (!g.current) return;
    if (!reduced) t.current = (t.current + (dt * speed) / len) % 1;
    const p = curve.getPointAt(t.current), d = curve.getTangentAt(t.current);
    g.current.position.set(p.x, 0.22, p.z);
    g.current.rotation.y = Math.atan2(-d.z, d.x);
  });
  return <group ref={g}><Robot deckColor={deck} speed={reduced ? 0 : speed} /></group>;
}

export function HomeWarehouse({ active, onSelect, analyzeBars, hovered, setHovered }: {
  active: string | null; onSelect: (id: string) => void; analyzeBars: { label: string; value: number; color: string }[];
  hovered: string | null; setHovered: (id: string | null) => void;
}) {
  const quality = useApp((s) => s.quality);
  const layout = useLayout();
  const floor = useConcrete([22, 30]);
  const wall = useCorrugated([14, 3]);
  const side = useCorrugated([20, 3]);
  const lampZ = [-5, -13, -21, -29];                // none over the camera: they would block the opening shot
  const paths = useMemo(() => [
    [new THREE.Vector3(-0.2, 0, 5), new THREE.Vector3(-0.6, 0, -10), new THREE.Vector3(0.4, 0, -27), new THREE.Vector3(2.6, 0, -30), new THREE.Vector3(3, 0, -12), new THREE.Vector3(2.4, 0, 4)],
    [new THREE.Vector3(-8.3, 0, 3), new THREE.Vector3(-8.3, 0, -30), new THREE.Vector3(-3.2, 0, -32), new THREE.Vector3(-3.2, 0, 2)],
    [new THREE.Vector3(8.3, 0, -30), new THREE.Vector3(8.3, 0, 3), new THREE.Vector3(13.5, 0, 3), new THREE.Vector3(13.5, 0, -30)],
  ], []);

  return (
    <group onPointerMissed={() => setHovered(null)}>
      <fog attach="fog" args={["#05070d", 14, 62]} />
      <hemisphereLight args={["#5d7aa8", "#0a0d14", 0.35]} />
      <directionalLight position={[8, 16, 6]} intensity={0.7} color="#a9c4ff" castShadow={quality !== "low"}
        shadow-mapSize={quality === "high" ? [2048, 2048] : [1024, 1024]} shadow-camera-left={-16} shadow-camera-right={16} shadow-camera-top={16}
        shadow-camera-bottom={-30} shadow-camera-far={60} shadow-bias={-0.0004} />

      {/* floor, walls, roof */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, -12]} material={floor} receiveShadow><planeGeometry args={[34, 60]} /></mesh>
      <mesh position={[0, 5, -38]} material={wall} receiveShadow><planeGeometry args={[34, 10]} /></mesh>
      <mesh position={[-17, 5, -12]} rotation={[0, Math.PI / 2, 0]} material={side}><planeGeometry args={[60, 10]} /></mesh>
      <mesh position={[17, 5, -12]} rotation={[0, -Math.PI / 2, 0]} material={side}><planeGeometry args={[60, 10]} /></mesh>
      {Array.from({ length: 14 }, (_, i) => <mesh key={i} position={[0, 9.4, 5 - i * 3.2]} material={MAT.darkSteel}><boxGeometry args={[34, 0.22, 0.16]} /></mesh>)}
      {[-12, -6, 0, 6, 12].map((x) => <mesh key={x} position={[x, 9.6, -12]} material={MAT.doorFrame}><boxGeometry args={[0.2, 0.3, 60]} /></mesh>)}

      {/* aisle markings */}
      <FloorLine a={[-3.2, 6]} b={[-3.2, -34]} w={0.12} />
      <FloorLine a={[3.2, 6]} b={[3.2, -34]} w={0.12} />
      <FloorLine a={[-8.0, 6]} b={[-8.0, -34]} w={0.08} />
      <FloorLine a={[8.0, 6]} b={[8.0, -34]} w={0.08} />
      {[-4, -16, -28].map((z) => <FloorLine key={z} a={[-3.2, z]} b={[3.2, z]} w={0.06} white />)}
      <HazardZone center={[0, -35.6]} size={[22, 1.6]} />

      {/* racking, stock */}
      <RackInstances matrices={layout.racks} />
      <PalletInstances matrices={layout.pallets} />
      <ModelInstances url={MODELS.boxFar} items={layout.boxes} castShadow={quality === "high"} />
      <ModelInstances url={MODELS.boxNear} items={layout.nearBoxes} />

      {/* floor equipment */}
      {[[-3.9, -6.6, "blue"], [-3.4, -6.1, "red"], [-3.95, -5.9, "blue"], [4.0, -17.3, "green"], [3.55, -17.8, "yellow"]].map(([x, z, c], i) => (
        <group key={i} position={[x as number, 0.44, z as number]}><Drum color={paletteColor(c as string)} /></group>
      ))}
      {[-26, -20, -14, -8, -2, 4].flatMap((z) => [-3.35, 3.35].map((x) => <group key={`${x}${z}`} position={[x, 0.5, z]}><Bollard /></group>))}
      {[-8, 0, 8].map((x) => <group key={x} position={[x, 1.4, -37.95]}><DockDoor /></group>)}
      <pointLight position={[0, 3.6, -35.8]} color="#ff9f1a" intensity={9} distance={16} decay={1.6} />

      {/* ceiling lamps with soft light cones over the aisle */}
      {lampZ.map((z, i) => (
        <group key={z} position={[0, 9.0, z]}>
          <CeilingLamp scale={1.7} />
          {quality === "high" && i < 4 ? (
            <LampCone />
          ) : i % 2 === 0 ? (
            <pointLight position={[0, -0.6, 0]} intensity={quality === "low" ? 9 : 14} distance={16} decay={1.6} color="#ffe2b0" />
          ) : null}
        </group>
      ))}

      {/* robots */}
      <PatrolRobot path={paths[0]} color="red" speed={1.1} phase={0.15} />
      <PatrolRobot path={paths[1]} color="blue" speed={0.9} phase={0.5} />
      <PatrolRobot path={paths[2]} color="yellow" speed={1.0} phase={0.7} />

      {/* pipeline */}
      <GuidePath />
      {STAGES.map((s) => (
        <Platform key={s.id} s={s} active={active === s.id} hovered={hovered === s.id} onHover={setHovered} onSelect={onSelect} analyzeBars={analyzeBars} />
      ))}
    </group>
  );
}
