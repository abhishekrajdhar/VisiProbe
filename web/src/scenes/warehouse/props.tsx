// Warehouse equipment. Downloaded CC0 models (cardboard box, plastic crate, lamp) are scaled to each object's exact
// size; the rest is procedural geometry at the generator's dimensions (see web/ASSETS.md).
import { RoundedBox, useGLTF } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { useApp } from "../../store/app";
import { drumGeometry, palletGeometry, rackGeometry } from "./geometry";
import { hazardTexture, MAT, useWood } from "./materials";
import { RACK_BLUE, RACK_ORANGE } from "./space";

export const MODELS = {
  box: "/assets/models/cardboard_box_01.glb",            // full detail (15k triangles): close-up dataset scenes
  boxNear: "/assets/models/cardboard_box_01_lod.glb",    // 1,080 triangles: boxes near the camera in the Home scene
  boxFar: "/assets/models/cardboard_box_01_far.glb",     // 98 triangles: the many boxes up in the racks
  crate: "/assets/models/plastic_crate_03.glb",
  lamp: "/assets/models/hanging_industrial_lamp.glb",
};

// ------------------------------------------------------------------------------------------------ model helpers
export interface UnitModel { geometry: THREE.BufferGeometry; material: THREE.Material; unit: THREE.Matrix4 }

/** First mesh of a GLB, with a matrix that maps it onto a unit cube centred at the origin (so scale = size in metres). */
export function useUnitModel(url: string): UnitModel {
  const gltf = useGLTF(url, false, true);
  return useMemo(() => {
    let mesh: THREE.Mesh | null = null;
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((o) => { if (!mesh && (o as THREE.Mesh).isMesh) mesh = o as THREE.Mesh; });
    const m = mesh as unknown as THREE.Mesh;
    if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
    const bb = m.geometry.boundingBox!.clone().applyMatrix4(m.matrixWorld);
    const size = bb.getSize(new THREE.Vector3()), center = bb.getCenter(new THREE.Vector3());
    const unit = new THREE.Matrix4().makeScale(1 / size.x, 1 / size.y, 1 / size.z)
      .multiply(new THREE.Matrix4().makeTranslation(-center.x, -center.y, -center.z)).multiply(m.matrixWorld);
    return { geometry: m.geometry, material: m.material as THREE.Material, unit };
  }, [gltf]);
}

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _s = new THREE.Vector3(), _e = new THREE.Euler();
export function instanceMatrix(pos: [number, number, number], yaw: number, size: [number, number, number], unit?: THREE.Matrix4) {
  _q.setFromEuler(_e.set(0, yaw, 0));
  _m.compose(_p.set(...pos), _q, _s.set(...size));
  return unit ? _m.clone().multiply(unit) : _m.clone();
}

/** One model scaled to a size (three axes: x, height, z). */
export function FittedModel({ url, size, tint, keepMap = true }: { url: string; size: [number, number, number]; tint?: THREE.Color; keepMap?: boolean }) {
  const { geometry, material, unit } = useUnitModel(url);
  const mat = useMemo(() => {
    if (!tint) return material;
    const m = (material as THREE.MeshStandardMaterial).clone();
    if (!keepMap) m.map = null;
    m.color = tint.clone();
    return m;
  }, [material, tint, keepMap]);
  const matrix = useMemo(() => new THREE.Matrix4().makeScale(...size).multiply(unit), [size[0], size[1], size[2], unit]);
  return <mesh geometry={geometry} material={mat} matrix={matrix} matrixAutoUpdate={false} castShadow receiveShadow />;
}

/** Many copies of one model in a single draw call. */
export function ModelInstances({ url, items, tint, castShadow = true }: { url: string; items: { pos: [number, number, number]; yaw: number; size: [number, number, number] }[]; tint?: string; castShadow?: boolean }) {
  const { geometry, material, unit } = useUnitModel(url);
  const ref = useRef<THREE.InstancedMesh>(null);
  const mat = useMemo(() => {
    if (!tint) return material;
    const m = (material as THREE.MeshStandardMaterial).clone();
    m.color = new THREE.Color(tint);
    return m;
  }, [material, tint]);
  useLayoutEffect(() => {
    if (!ref.current) return;
    items.forEach((it, i) => ref.current!.setMatrixAt(i, instanceMatrix(it.pos, it.yaw, it.size, unit)));
    ref.current.instanceMatrix.needsUpdate = true;
    ref.current.computeBoundingSphere();
  }, [items, unit]);
  return <instancedMesh ref={ref} args={[geometry, mat, items.length]} castShadow={castShadow} receiveShadow />;
}

// ------------------------------------------------------------------------------------------------ procedural props
let RACK: ReturnType<typeof rackGeometry> | null = null;
const rack = () => (RACK ??= rackGeometry());
const MAT_RACK = {
  posts: new THREE.MeshStandardMaterial({ color: RACK_BLUE, metalness: 0.6, roughness: 0.4 }),
  beams: new THREE.MeshStandardMaterial({ color: RACK_ORANGE, metalness: 0.45, roughness: 0.42 }),
};

/** Pallet racking bay (generator "shelf"): blue uprights, orange beams at 0.30, 1.15, 2.00 m, wire decks. */
export function Rack() {
  const g = rack();
  return (
    <group>
      <mesh geometry={g.posts} material={MAT_RACK.posts} castShadow receiveShadow />
      <mesh geometry={g.beams} material={MAT_RACK.beams} castShadow receiveShadow />
      <mesh geometry={g.decks} material={MAT.wireDeck} castShadow receiveShadow />
      <mesh geometry={g.plates} material={MAT.steel} receiveShadow />
      <mesh geometry={g.slots} material={MAT.black} />
    </group>
  );
}

/** Many racks as instanced meshes (one draw call per material). Matrices place each bay's centre. */
export function RackInstances({ matrices }: { matrices: THREE.Matrix4[] }) {
  const g = rack();
  const parts: [THREE.BufferGeometry, THREE.Material, boolean][] = [
    [g.posts, MAT_RACK.posts, true], [g.beams, MAT_RACK.beams, true], [g.decks, MAT.wireDeck, true], [g.plates, MAT.steel, false], [g.slots, MAT.black, false],
  ];
  return <>{parts.map(([geo, mat, cast], i) => <Instanced key={i} geometry={geo} material={mat} matrices={matrices} cast={cast} />)}</>;
}

export function Instanced({ geometry, material, matrices, cast = true }: { geometry: THREE.BufferGeometry; material: THREE.Material; matrices: THREE.Matrix4[]; cast?: boolean }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  useLayoutEffect(() => {
    if (!ref.current) return;
    matrices.forEach((m, i) => ref.current!.setMatrixAt(i, m));
    ref.current.instanceMatrix.needsUpdate = true;
    ref.current.computeBoundingSphere();
  }, [matrices]);
  return <instancedMesh ref={ref} args={[geometry, material, matrices.length]} castShadow={cast} receiveShadow />;
}

let PALLET: THREE.BufferGeometry | null = null;
export const pallet = () => (PALLET ??= palletGeometry());

export function Pallet() {
  const wood = useWood();
  return <mesh geometry={pallet()} material={wood} castShadow receiveShadow />;
}

export function PalletInstances({ matrices }: { matrices: THREE.Matrix4[] }) {
  const wood = useWood();
  return <Instanced geometry={pallet()} material={wood} matrices={matrices} />;
}

let DRUM: THREE.BufferGeometry | null = null;
export const drum = () => (DRUM ??= drumGeometry());
const drumMats = new Map<string, THREE.MeshStandardMaterial>();
export const drumMaterial = (color: THREE.Color) => {
  const k = color.getHexString();
  if (!drumMats.has(k)) drumMats.set(k, new THREE.MeshStandardMaterial({ color, metalness: 0.55, roughness: 0.36 }));
  return drumMats.get(k)!;
};

/** Steel drum with rolling hoops and two bungs on the lid. */
export function Drum({ color }: { color: THREE.Color }) {
  return (
    <group>
      <mesh geometry={drum()} material={drumMaterial(color)} castShadow receiveShadow />
      <mesh position={[0.13, 0.437, 0.05]} material={MAT.steel}><cylinderGeometry args={[0.03, 0.03, 0.012, 16]} /></mesh>
      <mesh position={[-0.15, 0.437, -0.02]} material={MAT.steel}><cylinderGeometry args={[0.018, 0.018, 0.012, 12]} /></mesh>
    </group>
  );
}

/** Safety bollard 0.18 x 1.0 m: yellow steel post, reflective bands, domed cap, base plate. */
export function Bollard() {
  return (
    <group>
      <mesh material={MAT.yellow} castShadow receiveShadow><cylinderGeometry args={[0.09, 0.09, 0.97, 24]} /></mesh>
      <mesh position={[0, 0.485, 0]} material={MAT.yellow} castShadow><sphereGeometry args={[0.09, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2]} /></mesh>
      {[0.18, 0.3].map((y) => <mesh key={y} position={[0, y, 0]} material={MAT.black}><cylinderGeometry args={[0.0915, 0.0915, 0.05, 24]} /></mesh>)}
      <mesh position={[0, -0.494, 0]} material={MAT.darkSteel} receiveShadow><boxGeometry args={[0.24, 0.012, 0.24]} /></mesh>
    </group>
  );
}

/** Sectional dock door with hazard-striped frame, rubber bumpers and a status lamp (generator "entrance": 2.6 x 2.8 m). */
export function DockDoor({ width = 2.6, height = 2.8, lit = true }: { width?: number; height?: number; lit?: boolean }) {
  const stripes = useMemo(() => {
    const t = hazardTexture().clone();
    t.repeat.set(1, 8);
    t.needsUpdate = true;
    return new THREE.MeshStandardMaterial({ map: t, metalness: 0.3, roughness: 0.55 });
  }, []);
  const panels = 7, ph = (height - 0.2) / panels;
  return (
    <group>
      {Array.from({ length: panels }, (_, i) => (
        <mesh key={i} position={[0, -height / 2 + 0.1 + ph * (i + 0.5), 0]} material={i === 4 ? MAT.glass : MAT.door} castShadow receiveShadow>
          <boxGeometry args={[width - 0.24, ph - 0.025, 0.05]} />
        </mesh>
      ))}
      {[-1, 1].map((s) => <mesh key={s} position={[s * (width / 2 - 0.06), 0, 0.03]} material={stripes} castShadow><boxGeometry args={[0.12, height, 0.12]} /></mesh>)}
      <mesh position={[0, height / 2 - 0.07, 0.03]} material={MAT.doorFrame}><boxGeometry args={[width, 0.14, 0.14]} /></mesh>
      {[-1, 1].map((s) => <mesh key={s} position={[s * (width / 2 - 0.32), -height / 2 + 0.22, 0.1]} material={MAT.rubber}><boxGeometry args={[0.26, 0.36, 0.14]} /></mesh>)}
      {lit && <mesh position={[width / 2 - 0.06, height / 2 + 0.16, 0.08]} material={MAT.amberGlow}><sphereGeometry args={[0.06, 16, 12]} /></mesh>}
    </group>
  );
}

/** Freestanding screen (generator "divider", an occluder). */
export function Divider({ width, height }: { width: number; height: number }) {
  return (
    <group>
      <mesh material={MAT.divider} castShadow receiveShadow><boxGeometry args={[width, height, 0.05]} /></mesh>
      <mesh position={[0, height / 2 - 0.015, 0]} material={MAT.darkSteel}><boxGeometry args={[width + 0.02, 0.03, 0.06]} /></mesh>
      {[-1, 1].map((s) => <mesh key={s} position={[s * (width / 2 - 0.1), -height / 2 + 0.015, 0]} material={MAT.darkSteel}><boxGeometry args={[0.06, 0.03, 0.4]} /></mesh>)}
    </group>
  );
}

// ------------------------------------------------------------------------------------------------ robot
const ROBOT = { L: 0.9, W: 0.62, body: 0.26, deck: 0.04, beacon: 0.14 };

/**
 * Autonomous mobile robot (AGV), generator size 0.90 x 0.62 x 0.44 m: dark chassis on drive wheels and casters, coloured
 * lift deck, orange beacon toward the front (+x), front lidar and camera window, side status light bars.
 * Origin at the centre of its bounding box, front toward +x.
 */
export function Robot({ deckColor, active = true, speed = 0 }: { deckColor: THREE.Color; active?: boolean; speed?: number }) {
  const { L, W, body, deck, beacon } = ROBOT;
  const total = body + deck + beacon, y0 = -total / 2;
  const lidar = useRef<THREE.Mesh>(null);
  const wheels = useRef<THREE.Group>(null);
  const beaconRef = useRef<THREE.Mesh>(null);
  const reduced = useApp((s) => s.motion) === "reduced";
  const deckMat = useMemo(() => new THREE.MeshStandardMaterial({ color: deckColor, metalness: 0.25, roughness: 0.42 }), [deckColor]);
  const beaconMat = useMemo(() => MAT.amberGlow.clone(), []);
  useFrame((st, dt) => {
    if (reduced) return;
    if (lidar.current) lidar.current.rotation.y += dt * 6;
    if (wheels.current && speed) wheels.current.children.forEach((w) => (w.rotation.y += (dt * speed) / 0.06));
    if (beaconRef.current && active) beaconMat.emissiveIntensity = 1.6 + Math.max(0, Math.sin(st.clock.elapsedTime * 5)) * 2.2;
  });
  return (
    <group>
      {/* chassis */}
      <RoundedBox args={[L, body - 0.05, W]} radius={0.035} smoothness={3} position={[0, y0 + 0.05 + (body - 0.05) / 2, 0]} material={MAT.graphite} castShadow receiveShadow />
      {/* bumpers */}
      {[-1, 1].map((s) => <mesh key={s} position={[s * (L / 2 - 0.005), y0 + 0.11, 0]} material={MAT.rubber}><boxGeometry args={[0.03, 0.07, W - 0.06]} /></mesh>)}
      {/* side status light bars */}
      {[-1, 1].map((s) => <mesh key={s} position={[0, y0 + 0.17, s * (W / 2 + 0.002)]} material={active ? MAT.cyanGlow : MAT.black}><boxGeometry args={[L * 0.7, 0.014, 0.004]} /></mesh>)}
      {/* front camera window and lidar */}
      <mesh position={[L / 2 + 0.006, y0 + 0.19, 0]} material={MAT.glass}><boxGeometry args={[0.012, 0.045, W * 0.5]} /></mesh>
      <mesh ref={lidar} position={[L / 2 - 0.03, y0 + 0.04, 0]} material={MAT.black}><cylinderGeometry args={[0.035, 0.035, 0.03, 20]} /></mesh>
      <mesh position={[L / 2 - 0.03, y0 + 0.04, 0]} material={MAT.cyanGlow}><torusGeometry args={[0.036, 0.004, 6, 24]} /></mesh>
      {/* wheels: two drive wheels mid-length, four casters */}
      <group ref={wheels}>
        {[-1, 1].map((s) => (
          <mesh key={s} position={[0, y0 + 0.06, s * (W / 2 - 0.05)]} rotation={[Math.PI / 2, 0, 0]} material={MAT.rubber}><cylinderGeometry args={[0.06, 0.06, 0.04, 24]} /></mesh>
        ))}
      </group>
      {[[-1, -1], [-1, 1], [1, -1], [1, 1]].map(([a, b]) => (
        <mesh key={`${a}${b}`} position={[a * (L / 2 - 0.11), y0 + 0.03, b * (W / 2 - 0.1)]} material={MAT.darkSteel}><sphereGeometry args={[0.03, 12, 8]} /></mesh>
      ))}
      {/* lift deck in the robot's colour, with anti-slip ribs */}
      <RoundedBox args={[L * 0.92, deck, W * 0.9]} radius={0.012} smoothness={2} position={[0, y0 + body + deck / 2, 0]} material={deckMat} castShadow receiveShadow />
      {Array.from({ length: 6 }, (_, i) => (
        <mesh key={i} position={[-L * 0.34 + i * L * 0.11, y0 + body + deck + 0.003, 0]} material={MAT.darkSteel}><boxGeometry args={[0.012, 0.006, W * 0.78]} /></mesh>
      ))}
      {/* beacon toward the front */}
      <mesh position={[L * 0.32, y0 + body + deck + 0.012, 0]} material={MAT.black}><cylinderGeometry args={[0.078, 0.078, 0.024, 24]} /></mesh>
      <mesh ref={beaconRef} position={[L * 0.32, y0 + body + deck + 0.024 + (beacon - 0.024) / 2, 0]} material={beaconMat}><cylinderGeometry args={[0.062, 0.07, beacon - 0.024, 24]} /></mesh>
    </group>
  );
}

/** Ceiling lamp (Poly Haven model) with a warm glow disc; real lights are placed sparingly by the scene. */
export function CeilingLamp({ scale = 1.4 }: { scale?: number }) {
  const gltf = useGLTF(MODELS.lamp, false, true);
  const scene = useMemo(() => {
    const s = gltf.scene.clone(true);
    s.traverse((o) => {
      const m = o as THREE.Mesh;
      if (m.isMesh) {
        m.castShadow = false;
        const mat = (m.material as THREE.MeshStandardMaterial).clone();
        if (mat.emissiveMap || mat.name.includes("glass")) { mat.emissive = new THREE.Color("#ffe2b0"); mat.emissiveIntensity = 2.5; mat.toneMapped = false; }
        m.material = mat;
      }
    });
    return s;
  }, [gltf]);
  return <primitive object={scene} scale={scale} />;
}

useGLTF.preload(MODELS.box, false, true);
useGLTF.preload(MODELS.boxFar, false, true);
useGLTF.preload(MODELS.crate, false, true);
