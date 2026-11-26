import { CameraControls } from "@react-three/drei";
import { useThree } from "@react-three/fiber";
import { useEffect, useRef } from "react";
import * as THREE from "three";
import type { Camera } from "../../services/api";
import { useApp } from "../../store/app";
import { toThree } from "../../scenes/warehouse/space";

export interface Shot { position: [number, number, number]; target: [number, number, number]; fov?: number }

/** Orbit / pan / zoom controls that can also fly to a shot (smoothly, or instantly when motion is reduced). */
export function CameraRig({ shot, minDistance = 0.6, maxDistance = 40, enabled = true }: { shot: Shot | null; minDistance?: number; maxDistance?: number; enabled?: boolean }) {
  const ref = useRef<CameraControls>(null);
  const reduced = useApp((s) => s.motion) === "reduced";
  const { camera } = useThree();
  useEffect(() => {
    if (!shot || !ref.current) return;
    const cam = camera as THREE.PerspectiveCamera;
    if (shot.fov && Math.abs(cam.fov - shot.fov) > 0.01) {
      cam.fov = shot.fov;
      cam.updateProjectionMatrix();
    }
    void ref.current.setLookAt(...shot.position, ...shot.target, !reduced);
  }, [shot, reduced, camera]);
  return (
    <CameraControls ref={ref} enabled={enabled} minDistance={minDistance} maxDistance={maxDistance} smoothTime={0.6}
      maxPolarAngle={Math.PI * 0.495} dollySpeed={0.6} />
  );
}

/** The exact camera of a rendered dataset view (position, target, vertical field of view). */
export function shotFromCamera(c: Camera): Shot {
  return { position: toThree(c.position), target: toThree(c.target), fov: c.fov_y_deg };
}
