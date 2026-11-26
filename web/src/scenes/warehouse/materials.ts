import { useTexture } from "@react-three/drei";
import { useMemo } from "react";
import * as THREE from "three";

const T = "/assets/textures";

function prep(tex: THREE.Texture | THREE.Texture[], repeat: [number, number], srgb: boolean) {
  for (const t of Array.isArray(tex) ? tex : [tex]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(repeat[0], repeat[1]);
    t.anisotropy = 8;
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.needsUpdate = true;
  }
}

/** Worn concrete (Poly Haven CC0), tiled; tinted toward the night palette. */
export function useConcrete(repeat: [number, number], tint = "#8f98a8") {
  const [map, normalMap, roughnessMap] = useTexture([
    `${T}/concrete_floor_worn_001/concrete_floor_worn_001_diff_1k.jpg`,
    `${T}/concrete_floor_worn_001/concrete_floor_worn_001_nor_gl_1k.jpg`,
    `${T}/concrete_floor_worn_001/concrete_floor_worn_001_rough_1k.jpg`,
  ]);
  return useMemo(() => {
    const m = map.clone(), n = normalMap.clone(), r = roughnessMap.clone();
    prep(m, repeat, true); prep([n, r], repeat, false);
    return new THREE.MeshStandardMaterial({ map: m, normalMap: n, roughnessMap: r, color: new THREE.Color(tint), roughness: 0.85, metalness: 0.05, normalScale: new THREE.Vector2(0.6, 0.6) });
  }, [map, normalMap, roughnessMap, repeat[0], repeat[1], tint]);
}

/** Rough wood (Poly Haven CC0) for pallets and crates. */
export function useWood() {
  const [map, normalMap, roughnessMap] = useTexture([
    `${T}/rough_wood/rough_wood_diff_1k.jpg`, `${T}/rough_wood/rough_wood_nor_gl_1k.jpg`, `${T}/rough_wood/rough_wood_rough_1k.jpg`,
  ]);
  return useMemo(() => {
    prep(map, [1, 1], true); prep([normalMap, roughnessMap], [1, 1], false);
    return new THREE.MeshStandardMaterial({ map, normalMap, roughnessMap, color: new THREE.Color("#d8b48a"), roughness: 0.9 });
  }, [map, normalMap, roughnessMap]);
}

/** Corrugated iron (Poly Haven CC0) for the warehouse walls, darkened for night. */
export function useCorrugated(repeat: [number, number], tint = "#3a4458", metalness = 0.55) {
  const [map, normalMap, roughnessMap] = useTexture([
    `${T}/corrugated_iron_02/corrugated_iron_02_diff_1k.jpg`, `${T}/corrugated_iron_02/corrugated_iron_02_nor_gl_1k.jpg`,
    `${T}/corrugated_iron_02/corrugated_iron_02_rough_1k.jpg`,
  ]);
  return useMemo(() => {
    const m = map.clone(), n = normalMap.clone(), r = roughnessMap.clone();
    prep(m, repeat, true); prep([n, r], repeat, false);
    return new THREE.MeshStandardMaterial({ map: m, normalMap: n, roughnessMap: r, color: new THREE.Color(tint), metalness, roughness: 0.7 });
  }, [map, normalMap, roughnessMap, repeat[0], repeat[1], tint, metalness]);
}

// shared untextured materials (created once)
export const MAT = {
  graphite: new THREE.MeshStandardMaterial({ color: "#23262d", metalness: 0.55, roughness: 0.42 }),
  rubber: new THREE.MeshStandardMaterial({ color: "#0c0d10", metalness: 0, roughness: 0.92 }),
  steel: new THREE.MeshStandardMaterial({ color: "#9aa3ae", metalness: 0.85, roughness: 0.32 }),
  darkSteel: new THREE.MeshStandardMaterial({ color: "#4a5160", metalness: 0.8, roughness: 0.45 }),
  wireDeck: new THREE.MeshStandardMaterial({ color: "#7d8796", metalness: 0.8, roughness: 0.38, transparent: true, opacity: 0.92 }),
  glass: new THREE.MeshPhysicalMaterial({ color: "#0b1626", metalness: 0, roughness: 0.08, transmission: 0, clearcoat: 1, clearcoatRoughness: 0.08 }),
  yellow: new THREE.MeshStandardMaterial({ color: "#f2c21b", metalness: 0.3, roughness: 0.48 }),
  black: new THREE.MeshStandardMaterial({ color: "#111214", metalness: 0.2, roughness: 0.6 }),
  door: new THREE.MeshStandardMaterial({ color: "#2b3140", metalness: 0.6, roughness: 0.5 }),
  doorFrame: new THREE.MeshStandardMaterial({ color: "#1a1d24", metalness: 0.7, roughness: 0.45 }),
  divider: new THREE.MeshStandardMaterial({ color: "#c7ccd2", metalness: 0.15, roughness: 0.65 }),
  cyanGlow: new THREE.MeshStandardMaterial({ color: "#0b3a44", emissive: new THREE.Color("#38d6f5"), emissiveIntensity: 2.2, toneMapped: false }),
  amberGlow: new THREE.MeshStandardMaterial({ color: "#5a3206", emissive: new THREE.Color("#ff9f1a"), emissiveIntensity: 2.6, toneMapped: false }),
  lampGlow: new THREE.MeshStandardMaterial({ color: "#fff3dc", emissive: new THREE.Color("#ffe8c2"), emissiveIntensity: 3, toneMapped: false }),
};

/** A hazard-stripe texture (black and yellow diagonals), generated once on a canvas. */
let hazard: THREE.CanvasTexture | null = null;
export function hazardTexture() {
  if (hazard) return hazard;
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d")!;
  g.fillStyle = "#151515";
  g.fillRect(0, 0, 128, 128);
  g.fillStyle = "#f2c21b";
  for (let i = -128; i < 256; i += 48) {
    g.beginPath(); g.moveTo(i, 0); g.lineTo(i + 24, 0); g.lineTo(i + 24 - 128, 128); g.lineTo(i - 128, 128); g.closePath(); g.fill();
  }
  hazard = new THREE.CanvasTexture(c);
  hazard.wrapS = hazard.wrapT = THREE.RepeatWrapping;
  hazard.colorSpace = THREE.SRGBColorSpace;
  return hazard;
}
