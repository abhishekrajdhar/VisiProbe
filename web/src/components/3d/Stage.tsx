import { AdaptiveDpr, Environment, PerformanceMonitor, useProgress } from "@react-three/drei";
import { Canvas, type CanvasProps } from "@react-three/fiber";
import { Bloom, EffectComposer, Vignette } from "@react-three/postprocessing";
import { Suspense, useMemo, useState, type ReactNode } from "react";
import * as THREE from "three";
import { useApp } from "../../store/app";

export function webglAvailable(): boolean {
  try {
    const c = document.createElement("canvas");
    return !!(window.WebGL2RenderingContext && c.getContext("webgl2")) || !!c.getContext("webgl");
  } catch {
    return false;
  }
}

function LoadingOverlay() {
  const { active, progress, item } = useProgress();
  if (!active) return null;
  return (
    <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center">
      <div className="glass flex min-w-[240px] flex-col gap-2 px-4 py-3">
        <div className="eyebrow">Loading 3D assets</div>
        <div className="h-1 overflow-hidden rounded-full bg-white/10"><div className="h-full bg-cyan transition-[width]" style={{ width: `${progress}%` }} /></div>
        <div className="truncate font-mono text-[11.5px] text-fg-dim">{item?.split("/").pop() ?? ""}</div>
      </div>
    </div>
  );
}

export function NoWebGL({ children }: { children?: ReactNode }) {
  return (
    <div className="flex h-full min-h-[280px] items-center justify-center p-6">
      <div className="max-w-md text-center">
        <div className="display text-lg text-fg">3D view unavailable</div>
        <p className="mt-2 text-sm text-fg-muted">This browser or device does not provide WebGL, so the warehouse cannot be rendered. Every page still shows its data below; the Streamlit dashboard (<code className="font-mono">visiprobe dashboard</code>) needs no WebGL.</p>
        {children}
      </div>
    </div>
  );
}

/**
 * A Three.js canvas with VisiProbe's lighting and quality rules: high = soft shadows, antialiasing, subtle bloom;
 * balanced = shadows, no post-processing; light = no shadows, pixel ratio 1. Resolution drops automatically when the
 * frame rate does.
 */
export function Stage({ children, camera, className, effects = true, environment = true, frameloop, background = "#05070d" }: {
  children: ReactNode; camera?: CanvasProps["camera"]; className?: string; effects?: boolean; environment?: boolean;
  frameloop?: "always" | "demand"; background?: string;
}) {
  const quality = useApp((s) => s.quality);
  const reduced = useApp((s) => s.motion) === "reduced";
  const [degraded, setDegraded] = useState(false);
  const ok = useMemo(webglAvailable, []);
  if (!ok) return <NoWebGL />;
  const dpr: [number, number] = quality === "high" ? [1, 2] : quality === "balanced" ? [1, 1.5] : [0.75, 1];
  const shadows = quality !== "low";
  return (
    <div className={`relative h-full w-full ${className ?? ""}`}>
      <Canvas
        shadows={shadows ? { type: THREE.PCFSoftShadowMap } : false}
        dpr={degraded ? 1 : dpr}
        frameloop={frameloop ?? (reduced ? "demand" : "always")}
        gl={{ antialias: quality !== "low", powerPreference: "high-performance", toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.0 }}
        camera={camera ?? { position: [6, 4, 8], fov: 45, near: 0.05, far: 200 }}
        onCreated={({ gl, scene, camera }) => {
          gl.outputColorSpace = THREE.SRGBColorSpace;
          scene.background = new THREE.Color(background);
          // development only: lets a profiling script time synchronous renders (window focus throttles animation frames)
          if (import.meta.env.DEV) (window as unknown as { __vpStage?: unknown }).__vpStage = { gl, scene, camera };
        }}
      >
        <PerformanceMonitor onDecline={() => setDegraded(true)} />
        <AdaptiveDpr pixelated={false} />
        <Suspense fallback={null}>
          {environment && <Environment files="/assets/hdri/empty_warehouse_01_1k.hdr" environmentIntensity={0.35} />}
          {children}
          {effects && quality === "high" && !degraded && (
            <EffectComposer multisampling={0}>
              <Bloom intensity={0.55} luminanceThreshold={0.85} luminanceSmoothing={0.2} mipmapBlur />
              <Vignette eskil={false} offset={0.25} darkness={0.55} />
            </EffectComposer>
          )}
        </Suspense>
      </Canvas>
      <LoadingOverlay />
    </div>
  );
}
