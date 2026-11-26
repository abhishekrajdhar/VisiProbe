# VisiProbe web: the 3D visual AI reasoning lab

An immersive frontend for VisiProbe: a night-time autonomous warehouse rendered with Three.js, over the same backend as
the Streamlit dashboard. It talks to the backend only through the JSON API in `src/visiprobe/api/` (Python, Starlette).

## Run it

From the repository root, with the Python environment installed (see the main README):

```bash
.venv/bin/visiprobe web          # API + built frontend on http://127.0.0.1:8787
```

The built frontend (`web/dist`) is committed, so this needs no Node.js. To work on the frontend:

```bash
cd web && npm install            # once
```

```bash
cd web && npm run dev            # http://127.0.0.1:5173, proxies /api to the API on 8787 (start it with `visiprobe web`)
```

```bash
cd web && npm run build          # type-check and rebuild web/dist
```

Node 22 or newer. The Streamlit dashboard (`visiprobe dashboard`) keeps working alongside; both read the same files.

## What is where

| Path | Contents |
|---|---|
| `src/pages/` | one module per page: Home, Reports (the written reports in a reading layout), Task Factory, Validation, Evaluation, Analysis, Leaderboard, Model Comparison, Task Explorer, Reliability, Failure Analysis, Answer Order & Integrity, Independent Audit, Reproducibility, Export |
| `src/scenes/warehouse/` | the 3D equipment library (robot, racking, pallets, drums, bollards, dock doors, shell), the Home environment, and the component that rebuilds a dataset scene from its annotation |
| `src/components/3d/` | the canvas (`Stage`: lighting, quality levels, adaptive resolution, WebGL fallback) and camera controls |
| `src/components/inspection/` | image inspector (model's view, segmentation, depth, boxes, hidden extents) and 3D scene viewer with the exact cameras |
| `src/components/` | layout shell, UI primitives, chart kit; `results/common.tsx` holds the shared report pieces (tables in a scroll frame with a pinned first column, metric cells with interval and sample size, readable model names, compact hashes) |
| `src/styles/index.css` | design tokens (colours chosen for contrast), table and prose styles |
| `src/services/api.ts` | the typed API client: the only way to the backend |
| `public/assets/` | 3D models, textures and HDRI (CC0, Poly Haven); sources and licences in `ASSETS.md` |

## Rules the frontend follows

* Every number comes from an API response; when a call fails the page says so instead of showing a value.
* Every model run is labelled REAL or SIMULATED; simulated runs are mock models that read the answer key.
* Replies are matched to tasks only for results made on the selected dataset (task ids repeat across datasets).
* Generation and evaluation run through the existing Task Factory jobs; real model requests need explicit confirmation.
* Nothing is fetched from a third party at runtime; fonts, models and textures are local.

## 3D and performance

* Rendering quality (top bar): **High** (soft shadows, antialiasing, subtle bloom), **Balanced** (shadows, no
  post-processing), **Light** (no shadows, lower resolution). Resolution also drops automatically when the frame rate does.
* Repeated equipment is instanced (racks, pallets, boxes: one draw call per material); models are meshopt-compressed GLB
  with WebP textures; the 3D code is a separate chunk loaded only by pages that show a scene.
* Motion (top bar, or the system's reduced-motion setting): **Still** stops ambient animation and makes camera moves
  instant; the canvas then renders on demand.
* Without WebGL, 3D views are replaced by a notice and every page still shows its data.
