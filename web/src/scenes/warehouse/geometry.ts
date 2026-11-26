// Procedural geometry for warehouse equipment that has no suitable CC0 model. Built once, merged per material so a
// whole rack or pallet is a handful of draw calls, and reusable in instanced meshes.
import * as THREE from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { SHELF_BOARD_TOPS } from "./space";

const box = (w: number, h: number, d: number, x = 0, y = 0, z = 0) => new THREE.BoxGeometry(w, h, d).translate(x, y, z);

/** A thin bar from a to b (square section). */
function bar(a: THREE.Vector3, b: THREE.Vector3, t: number) {
  const len = a.distanceTo(b);
  const g = new THREE.BoxGeometry(t, len, t);
  const mid = a.clone().add(b).multiplyScalar(0.5);
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
  g.applyMatrix4(new THREE.Matrix4().compose(mid, q, new THREE.Vector3(1, 1, 1)));
  return g;
}

const merged = (gs: THREE.BufferGeometry[]) => {
  const g = mergeGeometries(gs.map((x) => x.toNonIndexed()), false)!;
  g.computeVertexNormals();
  g.computeBoundingBox();
  g.computeBoundingSphere();
  return g;
};

export interface RackGeometry { posts: THREE.BufferGeometry; beams: THREE.BufferGeometry; decks: THREE.BufferGeometry; plates: THREE.BufferGeometry; slots: THREE.BufferGeometry }

/** Pallet racking bay, generator size 2.20 x 0.70 x 2.15 m (x, depth, height), centred on its bounding box. */
export function rackGeometry(width = 2.2, depth = 0.7, height = 2.15): RackGeometry {
  const post = 0.08, y0 = -height / 2, hx = (width - post) / 2, hz = (depth - post) / 2;
  const posts: THREE.BufferGeometry[] = [], beams: THREE.BufferGeometry[] = [], decks: THREE.BufferGeometry[] = [], plates: THREE.BufferGeometry[] = [], slots: THREE.BufferGeometry[] = [];
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      posts.push(box(post, height, post, sx * hx, 0, sz * hz));
      // punched slots on the outer face of each upright (beam connector holes), drawn dark
      for (let y = 0.14; y < height - 0.1; y += 0.075) slots.push(box(0.014, 0.034, 0.004, sx * hx, y0 + y, sz * (hz + post / 2 + 0.001)));
      plates.push(box(0.15, 0.012, 0.15, sx * hx, y0 + 0.006, sz * hz));
    }
    // side frame bracing: zigzag diagonals between front and back uprights, plus horizontals
    const xs = sx * hx;
    const levels = [0.12, 0.52, 0.92, 1.32, 1.72, height - 0.12];
    for (let i = 0; i < levels.length - 1; i++) {
      const za = i % 2 === 0 ? -hz : hz;
      posts.push(bar(new THREE.Vector3(xs, y0 + levels[i], za), new THREE.Vector3(xs, y0 + levels[i + 1], -za), 0.022));
    }
    posts.push(bar(new THREE.Vector3(xs, y0 + 0.12, -hz), new THREE.Vector3(xs, y0 + 0.12, hz), 0.024));
    posts.push(bar(new THREE.Vector3(xs, y0 + height - 0.12, -hz), new THREE.Vector3(xs, y0 + height - 0.12, hz), 0.024));
  }
  for (const top of SHELF_BOARD_TOPS) {
    const yb = y0 + top;
    for (const sz of [-1, 1]) beams.push(box(width - 2 * post + 0.01, 0.1, 0.05, 0, yb - 0.05, sz * (hz - 0.01)));
    decks.push(box(width - 2 * post, 0.018, depth - 0.1, 0, yb - 0.012, 0));
    // wire-deck channels
    for (let x = -width / 2 + 0.25; x < width / 2 - 0.1; x += 0.42) decks.push(box(0.035, 0.03, depth - 0.1, x, yb - 0.03, 0));
  }
  return { posts: merged(posts), beams: merged(beams), decks: merged(decks), plates: merged(plates), slots: merged(slots) };
}

/** Block pallet, generator size 1.20 x 1.00 x 0.15 m, centred. Deck boards, stringer boards and nine blocks. */
export function palletGeometry(): THREE.BufferGeometry {
  const L = 1.2, W = 1.0, y0 = -0.075, parts: THREE.BufferGeometry[] = [];
  const tb = 0.022, block = 0.084;
  for (const z of [-0.45, 0, 0.45]) parts.push(box(L, tb, z === 0 ? 0.145 : 0.1, 0, y0 + tb / 2, z));                // bottom boards
  for (const x of [-0.5275, 0, 0.5275]) for (const z of [-0.45, 0, 0.45]) parts.push(box(0.145, block, z === 0 ? 0.145 : 0.1, x, y0 + tb + block / 2, z)); // blocks
  for (const x of [-0.5275, 0, 0.5275]) parts.push(box(0.145, tb, W, x, y0 + tb + block + tb / 2, 0));               // stringer boards
  const tops = [-0.4275, -0.2125, 0, 0.2125, 0.4275];
  tops.forEach((z, i) => parts.push(box(L, tb, i === 0 || i === tops.length - 1 ? 0.145 : 0.1, 0, y0 + 2 * tb + block + tb / 2, z))); // top deck
  return merged(parts);
}

/** Steel drum (lathe profile with rolling hoops), diameter 0.58, height 0.88, centred. */
export function drumGeometry(d = 0.58, h = 0.88): THREE.BufferGeometry {
  const r = d / 2, hy = h / 2, pts: THREE.Vector2[] = [];
  const hoop = (y: number) => [new THREE.Vector2(r, y - 0.03), new THREE.Vector2(r + 0.008, y - 0.012), new THREE.Vector2(r + 0.008, y + 0.012), new THREE.Vector2(r, y + 0.03)];
  pts.push(new THREE.Vector2(0, -hy + 0.012), new THREE.Vector2(r - 0.02, -hy + 0.012), new THREE.Vector2(r - 0.006, -hy), new THREE.Vector2(r, -hy + 0.02));
  pts.push(...hoop(-h * 0.17), ...hoop(h * 0.17));
  pts.push(new THREE.Vector2(r, hy - 0.02), new THREE.Vector2(r - 0.006, hy), new THREE.Vector2(r - 0.02, hy - 0.012), new THREE.Vector2(0, hy - 0.012));
  const g = new THREE.LatheGeometry(pts, 40);
  g.computeVertexNormals();
  return g;
}
