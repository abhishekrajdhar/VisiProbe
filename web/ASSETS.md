# 3D assets: sources and licences

Every file is stored in `public/assets/` and loaded from there: the application makes no runtime request to a third
party. `public/assets/provenance.json` is the machine-readable record written when the files were downloaded.

## Downloaded (all CC0 1.0, public domain; no attribution required, credited here anyway)

| File | Kind | Source | Licence | Processing |
|---|---|---|---|---|
| `models/cardboard_box_01.glb` | model | [Poly Haven: Cardboard Box 01](https://polyhaven.com/a/cardboard_box_01) | CC0 1.0 | 1k glTF → GLB, meshopt geometry, WebP textures (`gltf-transform optimize`) |
| `models/cardboard_box_01_lod.glb`, `models/cardboard_box_01_far.glb` | model (levels of detail) | the same Cardboard Box 01 | CC0 1.0 | `gltf-transform simplify` to 1,080 and 98 triangles (from 15,244), 512 px WebP textures: for the many instanced boxes of the Home scene |
| `models/hanging_industrial_lamp.glb` | model | [Poly Haven: Hanging Industrial Lamp](https://polyhaven.com/a/hanging_industrial_lamp) | CC0 1.0 | same |
| `models/plastic_crate_03.glb` | model | [Poly Haven: Plastic Crate 03](https://polyhaven.com/a/plastic_crate_03) | CC0 1.0 | same |
| `textures/concrete_floor_worn_001/` | PBR texture (colour, normal, roughness) | [Poly Haven: Concrete Floor Worn 001](https://polyhaven.com/a/concrete_floor_worn_001) | CC0 1.0 | 1k JPG, unchanged |
| `textures/rough_wood/` | PBR texture | [Poly Haven: Rough Wood](https://polyhaven.com/a/rough_wood) | CC0 1.0 | 1k JPG, unchanged |
| `textures/corrugated_iron_02/` | PBR texture | [Poly Haven: Corrugated Iron 02](https://polyhaven.com/a/corrugated_iron_02) | CC0 1.0 | 1k JPG resized to 512 px (`sips`) |
| `hdri/empty_warehouse_01_1k.hdr` | HDR environment (lighting and reflections only) | [Poly Haven: Empty Warehouse 01](https://polyhaven.com/a/empty_warehouse_01) | CC0 1.0 | 1k HDR, unchanged |

Poly Haven publishes every asset under CC0: <https://polyhaven.com/license>.

## Built for VisiProbe (procedural Three.js geometry, part of this repository's code)

Poly Haven has no autonomous mobile robot, pallet racking, pallet, bollard or dock door, so these are modelled in code
(`src/scenes/warehouse/`), at the dimensions the VisiProbe scene generator itself uses (`src/visiprobe/scene.py`), so
that a rebuilt dataset scene matches its rendered images:

| Component | Generator size (m) | Detail |
|---|---|---|
| Autonomous mobile robot | 0.90 × 0.62 × 0.44 | chamfered chassis, coloured lift deck with anti-slip ribs, pulsing beacon toward the front, drive wheels and casters, spinning front lidar, camera window, side status light bars |
| Pallet racking (shelf) | 2.20 × 0.70 × 2.15 | perforated uprights, step beams, diagonal bracing, wire decks, base plates |
| Pallet | 1.20 × 1.00 × 0.15 | top and bottom deck boards, stringer blocks (Rough Wood texture) |
| Cardboard box | per object | the downloaded Cardboard Box 01 model, scaled to each object's size |
| Plastic crate (generator "crate", a coloured plastic part) | per object | the downloaded Plastic Crate 03 model, scaled, re-coloured to the object's palette colour |
| Steel drum (generator "barrel", 0.58 × 0.88) | per object | lathe profile with rolling hoops and lid bungs, painted in the object's palette colour |
| Divider (occluder screen) | per object | panel with frame and feet |
| Bollard | 0.18 × 1.0 | steel post with hazard banding and base plate |
| Dock door (entrance) | 2.6 × 2.8 | sectional door (one glazed section), hazard-striped side posts, header, rubber dock bumpers, status lamp |
| Warehouse shell | per scene room | concrete floor, safety lines and hatching, corrugated walls, roof trusses, high-bay lamps |
