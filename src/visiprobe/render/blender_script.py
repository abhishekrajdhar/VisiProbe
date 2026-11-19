"""Runs INSIDE Blender (or under a Python that has the `bpy` module).

    blender -b --factory-startup -P blender_script.py -- job.json
    python blender_script.py job.json            # with `pip install bpy`

Reads a job file written by blender_backend.py, rebuilds the scene from the exact
triangles of VisiProbe's reference mesh, and writes two images:
  * a beauty render (Eevee, falling back to Cycles when no GPU context is available),
  * a flat "id pass" in which every object is an unlit colour encoding its instance id,
    used by the caller to check that Blender drew the same silhouettes as the reference masks.
This file must not import anything from visiprobe.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix

LEVELS = [0, 51, 102, 153, 204, 255]          # 8-bit codes per channel -> 216 distinct ids


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def id_color(iid):
    r, g, b = LEVELS[iid % 6], LEVELS[(iid // 6) % 6], LEVELS[(iid // 36) % 6]
    return [srgb_to_linear(v / 255.0) for v in (r, g, b)]


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    return scene


def lit_material(name, color, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = [srgb_to_linear(c) for c in color] + [1.0]
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def flat_material(name, rgb):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = list(rgb) + [1.0]
    em.inputs["Strength"].default_value = 1.0
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def build(job, scene):
    objs = []
    for k, part in enumerate(job["parts"]):
        mesh = bpy.data.meshes.new(f"m{k}")
        mesh.from_pydata(part["vertices"], [], part["faces"])
        mesh.update()
        obj = bpy.data.objects.new(f"p{k}", mesh)
        scene.collection.objects.link(obj)
        obj["iid"] = int(part["iid"])
        if part.get("material") in ("wall", "ceiling"):
            # the sun stands outside the room: walls and ceiling must not shadow the whole scene
            for attr in ("visible_shadow",):
                if hasattr(obj, attr):
                    setattr(obj, attr, False)
        obj.data.materials.append(lit_material(f"lit{k}", part["color"], part.get("roughness", 0.7)))
        objs.append(obj)
    return objs


def setup_camera(job, scene):
    c = job["camera"]
    cam_data = bpy.data.cameras.new("cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.angle_y = math.radians(c["fov_y_deg"])
    cam_data.clip_start, cam_data.clip_end = 0.05, 200.0
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    right, down, fwd = c["rotation_world_to_cam"]
    # Blender cameras look along -Z with +Y up: columns of the world matrix are (right, up, -forward)
    m = Matrix(((right[0], -down[0], -fwd[0], c["position"][0]),
                (right[1], -down[1], -fwd[1], c["position"][1]),
                (right[2], -down[2], -fwd[2], c["position"][2]),
                (0.0, 0.0, 0.0, 1.0)))
    cam.matrix_world = m
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = c["width"], c["height"]
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0


def setup_light(job, scene):
    light = job["light"]
    d = light["direction"]
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 3.2 * float(light.get("intensity", 1.0))
    sun_data.angle = math.radians(3.0)
    sun = bpy.data.objects.new("sun", sun_data)
    scene.collection.objects.link(sun)
    # a sun lamp shines along its local -Z; point -Z opposite to the direction towards the light
    z = [d[0], d[1], d[2]]
    n = math.sqrt(sum(v * v for v in z))
    z = [v / n for v in z]
    up = [0.0, 0.0, 1.0] if abs(z[2]) < 0.95 else [0.0, 1.0, 0.0]
    x = [up[1] * z[2] - up[2] * z[1], up[2] * z[0] - up[0] * z[2], up[0] * z[1] - up[1] * z[0]]
    xn = math.sqrt(sum(v * v for v in x))
    x = [v / xn for v in x]
    y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
    sun.matrix_world = Matrix(((x[0], y[0], z[0], 0), (x[1], y[1], z[1], 0), (x[2], y[2], z[2], 20), (0, 0, 0, 1)))
    world = scene.world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        a = float(light.get("ambient", 0.36))
        bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs["Strength"].default_value = 1.6 * a


def engines(preferred):
    try:   # Cycles is an add-on; it is not always enabled after a factory reset (notably in the bpy module)
        import addon_utils
        addon_utils.enable("cycles", default_set=True)
    except Exception:
        pass
    names = []
    if preferred == "cycles":
        names = ["CYCLES"]
    else:
        names = ["BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"]
    return names     # an engine this Blender build lacks raises on assignment and is skipped by the caller


def configure(scene, engine, flat):
    scene.render.engine = engine
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.render.dither_intensity = 0.0
    scene.view_settings.view_transform = "Standard"
    try:
        scene.view_settings.look = "None"
    except Exception:
        pass
    scene.render.filter_size = 0.01 if flat else 1.5
    if engine == "CYCLES":
        scene.cycles.samples = 1 if flat else 32
        scene.cycles.use_denoising = False if flat else True
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for kind in ("OPTIX", "CUDA", "METAL"):
                try:
                    prefs.compute_device_type = kind
                    prefs.get_devices()
                    if any(d.type == kind for d in prefs.devices):
                        for d in prefs.devices:
                            d.use = True
                        scene.cycles.device = "GPU"
                        break
                except Exception:
                    continue
        except Exception:
            pass
    else:
        eevee = scene.eevee
        for attr, value in (("taa_render_samples", 1 if flat else 32), ("use_gtao", not flat), ("use_soft_shadows", not flat)):
            if hasattr(eevee, attr):
                try:
                    setattr(eevee, attr, value)
                except Exception:
                    pass


def render(scene, path):
    scene.render.filepath = path
    if os.path.exists(path):
        os.remove(path)
    bpy.ops.render.render(write_still=True)
    return os.path.exists(path) and os.path.getsize(path) > 0


def main():
    argv = sys.argv
    job_path = argv[argv.index("--") + 1] if "--" in argv else argv[-1]
    with open(job_path, "r", encoding="utf-8") as fh:
        job = json.load(fh)
    scene = reset()
    objs = build(job, scene)
    setup_camera(job, scene)
    setup_light(job, scene)
    used, errors = None, []
    for engine in engines(job.get("engine", "eevee")):
        try:
            configure(scene, engine, flat=False)
            if render(scene, job["beauty_path"]):
                used = engine
                break
            errors.append(f"{engine}: no image written")
        except Exception as exc:     # e.g. Eevee without a GPU context on a headless machine
            errors.append(f"{engine}: {exc}")
    if used is None:
        raise SystemExit("no render engine worked: " + " | ".join(errors))

    # id pass: unlit flat colours, one sample per pixel, black world
    for obj in objs:
        obj.data.materials.clear()
        obj.data.materials.append(flat_material(f"id{obj['iid']}", id_color(int(obj["iid"]))))
    bg = scene.world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Strength"].default_value = 0.0
    for o in list(scene.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)
    id_ok = False
    try:
        configure(scene, used, flat=True)
        id_ok = render(scene, job["id_path"])
    except Exception as exc:
        errors.append(f"id pass: {exc}")
    with open(job["result_path"], "w", encoding="utf-8") as fh:
        json.dump({"engine": used, "id_pass": id_ok, "errors": errors, "blender_version": bpy.app.version_string}, fh)


if __name__ == "__main__":
    main()
