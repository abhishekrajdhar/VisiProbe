// A dataset view rebuilt in 3D from its annotation, with the exact camera the image was rendered from.
// Orbit to see what the camera could not; switch back to "Camera view" to compare with the image.
import { Line } from "@react-three/drei";
import { useMemo, useState } from "react";
import * as THREE from "three";
import type { ViewPayload } from "../../services/api";
import { CameraRig, shotFromCamera, type Shot } from "../3d/CameraRig";
import { Stage } from "../3d/Stage";
import { SceneObjects } from "../../scenes/warehouse/SceneObjects";
import { SceneRoom } from "../../scenes/warehouse/Shell";
import { toThree } from "../../scenes/warehouse/space";
import { Segmented } from "../ui";

/** Wire frustum showing where the rendered image was taken from. */
function CameraFrustum({ view, color = "#38d6f5" }: { view: ViewPayload; color?: string }) {
  const pts = useMemo(() => {
    const p = new THREE.Vector3(...toThree(view.camera.position)), t = new THREE.Vector3(...toThree(view.camera.target));
    const fwd = t.clone().sub(p).normalize();
    const right = new THREE.Vector3().crossVectors(fwd, new THREE.Vector3(0, 1, 0)).normalize();
    const up = new THREE.Vector3().crossVectors(right, fwd).normalize();
    const d = 0.9, hh = Math.tan(THREE.MathUtils.degToRad(view.camera.fov_y_deg / 2)) * d, hw = hh * (view.width / view.height);
    const c = p.clone().add(fwd.clone().multiplyScalar(d));
    const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => c.clone().add(right.clone().multiplyScalar(a * hw)).add(up.clone().multiplyScalar(b * hh)));
    return { p, corners };
  }, [view]);
  return (
    <group>
      {pts.corners.map((c, i) => <Line key={i} points={[pts.p, c]} color={color} lineWidth={1.2} transparent opacity={0.85} />)}
      <Line points={[...pts.corners, pts.corners[0]]} color={color} lineWidth={1.6} />
      <mesh position={pts.p}><sphereGeometry args={[0.07, 16, 12]} /><meshBasicMaterial color={color} toneMapped={false} /></mesh>
    </group>
  );
}

export function SceneViewer({ view, views, highlighted = [], selected, onSelect, height }: {
  view: ViewPayload; views?: ViewPayload[]; highlighted?: string[]; selected?: string | null; onSelect?: (uid: string | null) => void; height?: number;
}) {
  const [mode, setMode] = useState<"camera" | "orbit" | "top">("camera");
  const shot: Shot = useMemo(() => {
    if (mode === "camera") return shotFromCamera(view.camera);
    const r = view.room, cx = (r.x_min + r.x_max) / 2, cy = (r.y_min + r.y_max) / 2;
    const center = toThree([cx, cy, 0.6]);
    if (mode === "top") return { position: [center[0], 13, center[2] + 0.01], target: center, fov: 50 };
    const cam = toThree(view.camera.position);
    return { position: [cam[0] + 6, 5.5, cam[2] + 2], target: center, fov: 50 };
  }, [mode, view]);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        <Segmented label="3D camera" value={mode} onChange={setMode}
          options={[{ value: "camera", label: "Camera view" }, { value: "orbit", label: "Orbit" }, { value: "top", label: "Top" }]} />
        <span className="text-[12.5px] text-fg-dim">Drag to orbit · scroll to zoom · right-drag to pan · click an object · floor grid: 1 m</span>
      </div>
      {/* same aspect as the rendered image, so "Camera view" frames exactly what the image shows */}
      <div className="overflow-hidden rounded-xl border border-line" style={height ? { aspectRatio: `${view.width} / ${view.height}`, maxHeight: height } : { aspectRatio: `${view.width} / ${view.height}` }}>
        <Stage camera={{ position: shotFromCamera(view.camera).position, fov: view.camera.fov_y_deg, near: 0.05, far: 80 }} effects={false} background="#0d1320">
          <hemisphereLight args={["#dfe9ff", "#3a4254", 1.25]} />
          <directionalLight position={[4, 9, 3]} intensity={2.4} castShadow shadow-mapSize={[1024, 1024]} shadow-camera-left={-10} shadow-camera-right={10} shadow-camera-top={10} shadow-camera-bottom={-10} />
          <pointLight position={toThree([(view.room.x_min + view.room.x_max) / 2, (view.room.y_min + view.room.y_max) / 2, view.room.wall_height - 0.6])} intensity={40} distance={26} decay={1.4} color="#fff1dc" />
          <SceneRoom room={view.room} ceiling={mode !== "top"} inspection />
          <SceneObjects objects={view.objects} selected={selected} highlighted={highlighted} onSelect={onSelect} dimHidden />
          {mode !== "camera" && (views ?? [view]).map((v) => <CameraFrustum key={v.scene_id} view={v} color={v.scene_id === view.scene_id ? "#38d6f5" : "#6b778d"} />)}
          <CameraRig shot={shot} minDistance={0.5} maxDistance={30} />
        </Stage>
      </div>
    </div>
  );
}
