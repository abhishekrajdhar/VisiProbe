import { useMemo } from "react";
import * as THREE from "three";
import type { Room } from "../../services/api";
import { hazardTexture, MAT, useConcrete, useCorrugated } from "./materials";
import { toThree } from "./space";

const lineMat = new THREE.MeshStandardMaterial({ color: "#e8b923", roughness: 0.6, metalness: 0.05, polygonOffset: true, polygonOffsetFactor: -2 });
const whiteLineMat = new THREE.MeshStandardMaterial({ color: "#c9d1dc", roughness: 0.7, polygonOffset: true, polygonOffsetFactor: -2 });

/** Floor line (painted), from a to b in Three.js x/z, width w. */
export function FloorLine({ a, b, w = 0.1, white }: { a: [number, number]; b: [number, number]; w?: number; white?: boolean }) {
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const ang = Math.atan2(b[1] - a[1], b[0] - a[0]);
  return (
    <mesh position={[(a[0] + b[0]) / 2, 0.003, (a[1] + b[1]) / 2]} rotation={[-Math.PI / 2, 0, -ang]} material={white ? whiteLineMat : lineMat} receiveShadow>
      <planeGeometry args={[len, w]} />
    </mesh>
  );
}

/** Black-and-yellow hatched zone on the floor. */
export function HazardZone({ center, size }: { center: [number, number]; size: [number, number] }) {
  const mat = useMemo(() => {
    const t = hazardTexture().clone();
    t.repeat.set(size[0] / 0.6, size[1] / 0.6);
    t.needsUpdate = true;
    return new THREE.MeshStandardMaterial({ map: t, roughness: 0.7, polygonOffset: true, polygonOffsetFactor: -2 });
  }, [size[0], size[1]]);
  return <mesh position={[center[0], 0.004, center[1]]} rotation={[-Math.PI / 2, 0, 0]} material={mat} receiveShadow><planeGeometry args={size} /></mesh>;
}

/**
 * The room of a VisiProbe scene: concrete floor, corrugated walls on three sides (the camera side is open),
 * a ceiling with trusses. Sizes come from the annotation's room (scene coordinates).
 */
export function SceneRoom({ room, ceiling = true, inspection = false }: { room: Room; ceiling?: boolean; inspection?: boolean }) {
  const w = room.x_max - room.x_min, d = room.y_max - room.y_min, h = room.wall_height;
  const cx = (room.x_min + room.x_max) / 2, cyScene = (room.y_min + room.y_max) / 2;
  const [fx, , fz] = toThree([cx, cyScene, 0]);
  // inspection mode follows the reference renderer: a light floor with grid lines at every whole metre, lighter walls
  const floor = useConcrete([w / 4, d / 4], inspection ? "#d9dce1" : undefined);
  const wallBack = useCorrugated([w / 2.5, h / 2.5], inspection ? "#a8b0bd" : undefined, inspection ? 0.08 : undefined);
  const wallSide = useCorrugated([d / 2.5, h / 2.5], inspection ? "#a8b0bd" : undefined, inspection ? 0.08 : undefined);
  const grid = useMemo(() => {
    if (!inspection) return null;
    const pts: number[] = [];
    for (let x = Math.ceil(room.x_min); x <= Math.floor(room.x_max); x++) pts.push(x, 0.004, -room.y_min, x, 0.004, -room.y_max);
    for (let y = Math.ceil(room.y_min); y <= Math.floor(room.y_max); y++) pts.push(room.x_min, 0.004, -y, room.x_max, 0.004, -y);
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
    return g;
  }, [inspection, room.x_min, room.x_max, room.y_min, room.y_max]);
  return (
    <group>
      <mesh position={[fx, 0, fz]} rotation={[-Math.PI / 2, 0, 0]} material={floor} receiveShadow><planeGeometry args={[w, d]} /></mesh>
      <mesh position={[fx, h / 2, -room.y_max]} material={wallBack} receiveShadow><planeGeometry args={[w, h]} /></mesh>
      <mesh position={[room.x_min, h / 2, fz]} rotation={[0, Math.PI / 2, 0]} material={wallSide} receiveShadow><planeGeometry args={[d, h]} /></mesh>
      <mesh position={[room.x_max, h / 2, fz]} rotation={[0, -Math.PI / 2, 0]} material={wallSide} receiveShadow><planeGeometry args={[d, h]} /></mesh>
      {ceiling && (
        <>
          <mesh position={[fx, h, fz]} rotation={[Math.PI / 2, 0, 0]} material={MAT.doorFrame}><planeGeometry args={[w, d]} /></mesh>
          {Array.from({ length: Math.floor(d / 3) }, (_, i) => (
            <mesh key={i} position={[fx, h - 0.25, -room.y_min - 1.5 - i * 3]} material={MAT.darkSteel}><boxGeometry args={[w, 0.18, 0.12]} /></mesh>
          ))}
        </>
      )}
      {grid && <lineSegments geometry={grid}><lineBasicMaterial color="#5d6573" transparent opacity={0.8} /></lineSegments>}
      {/* painted safety line along the back wall */}
      <FloorLine a={[room.x_min + 0.3, -(room.y_max - 0.45)]} b={[room.x_max - 0.3, -(room.y_max - 0.45)]} w={0.08} />
    </group>
  );
}
