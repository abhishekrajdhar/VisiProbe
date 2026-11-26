// VisiProbe scenes are Z-up in metres (x right, y away from the camera wall, z up). Three.js is Y-up.
// Mapping: (x, y, z) -> (x, z, -y); a yaw about +Z becomes the same angle about +Y.
import * as THREE from "three";

export const toThree = (v: number[]): [number, number, number] => [v[0], v[2], -v[1]];
export const sizeToThree = (s: number[]): [number, number, number] => [s[0], s[2], s[1]];

// the generator's palette (visiprobe/generator/warehouse.py), linear-ish sRGB triples
export const PALETTE: Record<string, [number, number, number]> = {
  red: [0.8, 0.13, 0.11], blue: [0.11, 0.29, 0.78], green: [0.12, 0.56, 0.24],
  yellow: [0.94, 0.8, 0.1], purple: [0.5, 0.21, 0.68], white: [0.9, 0.9, 0.87],
};
export const paletteColor = (name: string | null | undefined, fallback = "#8a8f99") =>
  name && PALETTE[name] ? new THREE.Color().setRGB(...PALETTE[name], THREE.SRGBColorSpace) : new THREE.Color(fallback);

export const RACK_BLUE = new THREE.Color().setRGB(0.13, 0.27, 0.62, THREE.SRGBColorSpace);
export const RACK_ORANGE = new THREE.Color().setRGB(0.9, 0.47, 0.1, THREE.SRGBColorSpace);
export const SHELF_BOARD_TOPS = [0.3, 1.15, 2.0];
export const SHELF_BOARD_THICK = 0.06;

/** Seeded pseudo-random numbers so decorative layouts are identical on every load. */
export function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
