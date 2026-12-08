"""Build the stylized Pixar/soft-clay 3D Murguy character in Blender 4.2 and export GLB.

Usage:
  blender --background --python scripts/3d/build_character.py -- [--render-dir <dir>]
"""

import argparse
import json
import math
import os
import shutil
import struct
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

REPO_ROOT = "/mnt/d/pribadi/Portofolio 2/portofolioku"
OUT_PUBLIC_GLB = os.path.join(REPO_ROOT, "public/models/murguy-character.glb")
OUT_FIGCRAFT_DIR = "/mnt/d/Figcraft/MurguyDesign/3d"
OUT_FIGCRAFT_GLB = os.path.join(OUT_FIGCRAFT_DIR, "murguy-character.glb")

PIVOTS = [
    "Body",
    "Head",
    "ArmR",
    "ForearmR",
    "ArmL",
    "ForearmL",
    "LegR",
    "ShinR",
    "LegL",
    "ShinL",
]
BONE_PARENT = {
    "Body": None,
    "Head": "Body",
    "ArmR": "Body",
    "ForearmR": "ArmR",
    "ArmL": "Body",
    "ForearmL": "ArmL",
    "LegR": "Body",
    "ShinR": "LegR",
    "LegL": "Body",
    "ShinL": "LegL",
}

BONE_COORDS_THREE = {
    "Body": ((0.0, 1.04, 0.0), (0.0, 1.72, 0.0)),
    "Head": ((0.0, 1.84, 0.0), (0.0, 2.14, 0.0)),
    "ArmR": ((-0.27, 1.64, 0.0), (-0.27, 1.30, 0.0)),
    "ForearmR": ((-0.27, 1.30, 0.0), (-0.27, 1.00, 0.0)),
    "ArmL": ((0.27, 1.64, 0.0), (0.27, 1.30, 0.0)),
    "ForearmL": ((0.27, 1.30, 0.0), (0.27, 1.00, 0.0)),
    "LegR": ((-0.135, 1.04, 0.0), (-0.135, 0.55, 0.0)),
    "ShinR": ((-0.135, 0.55, 0.0), (-0.135, 0.05, 0.0)),
    "LegL": ((0.135, 1.04, 0.0), (0.135, 0.55, 0.0)),
    "ShinL": ((0.135, 0.55, 0.0), (0.135, 0.05, 0.0)),
}


def t2b(pt):
    """Convert Three.js (x, y_up, z_fwd) to Blender (x, -z_fwd, y_up) for export_yup=True."""
    return (float(pt[0]), float(-pt[2]), float(pt[1]))


def b2t(pt):
    """Convert Blender (x, y, z) back to Three.js (x, y_up, z_fwd)."""
    return (float(pt[0]), float(pt[2]), float(-pt[1]))


def hex_to_linear(hex_rgb):
    srgb = tuple(int(hex_rgb[i : i + 2], 16) / 255.0 for i in (1, 3, 5))
    return tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in srgb)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(
    name,
    hex_rgb,
    roughness=0.72,
    metallic=0.0,
    alpha=1.0,
    emission=None,
    emission_strength=0.0,
    specular=0.40,
):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*hex_to_linear(hex_rgb), 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Alpha"].default_value = alpha
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if alpha < 0.999:
        mat.blend_method = "BLEND"
    if emission and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*hex_to_linear(emission), 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def save_and_pack_numpy_image(name, rgba_float_bottom_up, tmp_dir, srgb=True):
    """Create a Blender image from a (H, W, 4) float32 array in [0, 1], save PNG, and pack."""
    h, w, _ = rgba_float_bottom_up.shape
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    img.pixels.foreach_set(rgba_float_bottom_up.astype(np.float32).ravel())
    out_png = os.path.join(tmp_dir, f"{name}.png")
    img.filepath_raw = out_png
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def make_skin_material(tmp_dir):
    """Generate a clean 1024x1024 peach clay skin PNG (#EBC1AA) with soft Gaussian cheek blush."""
    size = 1024
    base_rgb = np.array([235.0 / 255.0, 193.0 / 255.0, 170.0 / 255.0], dtype=np.float32)
    blush_rgb = np.array([232.0 / 255.0, 136.0 / 255.0, 126.0 / 255.0], dtype=np.float32)

    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[:, None]

    # HeadMesh maps front center to u=0.5, apples of cheeks at u=0.405 / 0.595, v=0.345.
    # Safe pure-peach zone sits at (0.08, 0.08) for ears/neck/arms/hands/ankles.
    g_r = np.exp(-(((u - 0.405) / 0.050) ** 2 + ((v - 0.345) / 0.036) ** 2))
    g_l = np.exp(-(((u - 0.595) / 0.050) ** 2 + ((v - 0.345) / 0.036) ** 2))
    g_nose = np.exp(-(((u - 0.500) / 0.024) ** 2 + ((v - 0.382) / 0.020) ** 2)) * 0.14
    mask = np.clip((g_r + g_l) * 0.38 + g_nose, 0.0, 0.42)[..., None]

    rgb = base_rgb[None, None, :] * (1.0 - mask) + blush_rgb[None, None, :] * mask
    alpha = np.ones((size, size, 1), dtype=np.float32)
    rgba = np.concatenate([rgb, alpha], axis=-1)

    skin_img = save_and_pack_numpy_image("Skin_Clay_Diffuse", rgba, tmp_dir, srgb=True)

    mat = bpy.data.materials.new(name="Skin")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = skin_img
    tex.extension = "EXTEND"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.64
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.28
    return mat


def make_eye_material(tmp_dir):
    """Single glossy dark clay eye material with crisp upper-right white catchlight (single primitive!)."""
    size = 256
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[:, None]

    eye_dark = np.array([5.0 / 255.0, 7.0 / 255.0, 11.0 / 255.0], dtype=np.float32)
    catch_white = np.array([1.0, 1.0, 1.0], dtype=np.float32)

    dist_main = np.sqrt(((u - 0.65) / 0.135) ** 2 + ((v - 0.67) / 0.115) ** 2)
    w_main = np.clip((1.0 - dist_main) * 6.5, 0.0, 1.0)
    catch = np.clip(w_main, 0.0, 1.0)[..., None]

    rgb = eye_dark[None, None, :] * (1.0 - catch) + catch_white[None, None, :] * catch
    alpha = np.ones((size, size, 1), dtype=np.float32)
    diffuse_rgba = np.concatenate([rgb, alpha], axis=-1)
    emit_rgba = np.concatenate([catch_white[None, None, :] * (catch * 0.95), alpha], axis=-1)

    eye_img = save_and_pack_numpy_image("Eye_Clay_Diffuse", diffuse_rgba, tmp_dir, srgb=True)
    emit_img = save_and_pack_numpy_image("Eye_Clay_Emission", emit_rgba, tmp_dir, srgb=True)

    mat = bpy.data.materials.new(name="EyeMat")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tex_diff = nt.nodes.new("ShaderNodeTexImage")
    tex_diff.image = eye_img
    tex_diff.extension = "EXTEND"
    nt.links.new(tex_diff.outputs["Color"], bsdf.inputs["Base Color"])

    tex_emit = nt.nodes.new("ShaderNodeTexImage")
    tex_emit.image = emit_img
    tex_emit.extension = "EXTEND"
    nt.links.new(tex_emit.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.05

    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.16
    return mat


def build_palette(tmp_dir):
    return {
        "skin": make_skin_material(tmp_dir),
        "eye": make_eye_material(tmp_dir),
        "hair": make_mat("HairMat", "#182032", roughness=0.64, specular=0.25),
        "brow": make_mat("BrowMat", "#182032", roughness=0.62, specular=0.25),
        "smile": make_mat("SmileMat", "#22191A", roughness=0.58, specular=0.20),
        "glasses": make_mat("GlassesMat", "#11151E", roughness=0.28, metallic=0.05, specular=0.45),
        "lens": make_mat("GlassesLensMat", "#384E68", roughness=0.06, metallic=0.0, alpha=0.14, specular=0.10),
        "tee": make_mat("Tee", "#F4F6FA", roughness=0.78, specular=0.22),
        "trousers": make_mat("Trousers", "#1D2842", roughness=0.84, specular=0.20),
        "canvas": make_mat("ConverseCanvas", "#2A3346", roughness=0.80, specular=0.20),
        "rubber": make_mat("ConverseRubber", "#F5F7FB", roughness=0.46, specular=0.35),
        "foxing": make_mat("ConverseFoxing", "#181E2D", roughness=0.52, specular=0.30),
        "eyelet": make_mat("ConverseEyelet", "#DCE4F0", roughness=0.20, metallic=0.92),
        "brain": make_mat("Brain_Lobes", "#F28D7B", roughness=0.48, emission="#F07B6B", emission_strength=0.35),
        "folds": make_mat("Brain_Folds", "#D6635A", roughness=0.45, emission="#C9554E", emission_strength=0.25),
    }


def make_empty(name, loc_three=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.04
    bpy.context.collection.objects.link(obj)
    obj.location = t2b(loc_three)
    if parent:
        obj.parent = parent
    return obj


def set_smooth(obj):
    if obj.type != "MESH":
        return
    for poly in obj.data.polygons:
        poly.use_smooth = True


def add_subsurf(obj, levels=1):
    set_smooth(obj)
    if levels > 0:
        mod = obj.modifiers.new("Subsurf", "SUBSURF")
        mod.levels = levels
        mod.render_levels = levels


def create_lathe_mesh(
    name,
    rings_spec,
    segments=24,
    mat=None,
    loc_three=(0, 0, 0),
    cap_bottom=True,
    cap_top=True,
    subsurf=1,
    solidify=0.0,
):
    """Build a sculpted variable-elliptical lathe mesh in Three.js coords.

    rings_spec: list of (rx, rz, y_three, z_offset) or (rx, rz, y_three, z_offset, x_offset)
    """
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    for spec in rings_spec:
        if len(spec) == 5:
            rx, rz, y_t, z_off, x_off = spec
        else:
            rx, rz, y_t, z_off = spec
            x_off = 0.0
        ring = []
        for i in range(segments):
            a = 2.0 * math.pi * i / segments
            x_t = math.cos(a) * rx + x_off
            z_t = math.sin(a) * rz + z_off
            ring.append(bm.verts.new(t2b((x_t, y_t, z_t))))
        rings.append(ring)

    for k in range(len(rings) - 1):
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((rings[k][i], rings[k][ni], rings[k + 1][ni], rings[k + 1][i]))

    if cap_bottom and rings_spec[0][0] > 0.002:
        x0 = rings_spec[0][4] if len(rings_spec[0]) == 5 else 0.0
        c0 = bm.verts.new(t2b((x0, rings_spec[0][2], rings_spec[0][3])))
        for i in range(segments):
            bm.faces.new((rings[0][(i + 1) % segments], rings[0][i], c0))

    if cap_top and rings_spec[-1][0] > 0.002:
        x1 = rings_spec[-1][4] if len(rings_spec[-1]) == 5 else 0.0
        c1 = bm.verts.new(t2b((x1, rings_spec[-1][2], rings_spec[-1][3])))
        for i in range(segments):
            bm.faces.new((rings[-1][i], rings[-1][(i + 1) % segments], c1))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = t2b(loc_three)
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj)
    if solidify > 0.0:
        sol = obj.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = solidify
        sol.offset = 1.0
        sol.use_rim = True
        sol.use_even_offset = True
    if subsurf > 0:
        add_subsurf(obj, subsurf)
    return obj


def add_ellipsoid(name, radii_three, loc_three, mat, seg=20, ring=12, rot_three=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=seg, ring_count=ring, radius=1.0, location=t2b(loc_three)
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (radii_three[0], radii_three[2], radii_three[1])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if rot_three != (0, 0, 0):
        obj.rotation_euler = Euler((rot_three[0], -rot_three[2], rot_three[1]), "XZY")
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def add_capsule_tube(name, pts_three, radii, mat, res=8, bev_res=3, cyclic=False, flat_aspect=1.0):
    """Create a smooth NURBS tube (or ribbon if flat_aspect != 1.0) in world space."""
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = res
    curve.bevel_resolution = bev_res
    curve.use_fill_caps = not cyclic

    if flat_aspect != 1.0:
        prof = bpy.data.curves.new(f"{name}_prof", type="CURVE")
        prof.dimensions = "2D"
        sp_p = prof.splines.new("BEZIER")
        sp_p.bezier_points.add(3)
        rx, ry = 1.0, flat_aspect
        k = 0.55228475
        pts = [
            ((rx, 0, 0), (rx, -ry * k, 0), (rx, ry * k, 0)),
            ((0, ry, 0), (rx * k, ry, 0), (-rx * k, ry, 0)),
            ((-rx, 0, 0), (-rx, ry * k, 0), (-rx, -ry * k, 0)),
            ((0, -ry, 0), (-rx * k, -ry, 0), (rx * k, -ry, 0)),
        ]
        for idx, (co, hl, hr) in enumerate(pts):
            bp = sp_p.bezier_points[idx]
            bp.co = co
            bp.handle_left = hl
            bp.handle_right = hr
            bp.handle_left_type = "FREE"
            bp.handle_right_type = "FREE"
        sp_p.use_cyclic_u = True
        curve.bevel_mode = "OBJECT"
        curve.bevel_object = bpy.data.objects.new(f"{name}_profObj", prof)
        bpy.context.collection.objects.link(curve.bevel_object)
        curve.bevel_object.hide_viewport = True
        curve.bevel_object.hide_render = True
    else:
        curve.bevel_depth = 1.0

    spline = curve.splines.new("NURBS")
    spline.points.add(len(pts_three) - 1)
    for i, pt in enumerate(pts_three):
        bx, by, bz = t2b(pt)
        spline.points[i].co = (bx, by, bz, 1.0)
        spline.points[i].radius = radii[i] if isinstance(radii, (list, tuple)) else radii
    if cyclic:
        spline.use_cyclic_u = True
    else:
        spline.use_endpoint_u = True
        spline.order_u = min(4, len(pts_three))

    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj


def add_torus(name, major_r, minor_r, loc_three, mat, scale_three=(1, 1, 1), rot_three=(0, 0, 0), maj_seg=28, min_seg=12):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=maj_seg,
        minor_segments=min_seg,
        major_radius=major_r,
        minor_radius=minor_r,
        location=t2b(loc_three),
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (scale_three[0], scale_three[2], scale_three[1])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if rot_three != (0, 0, 0):
        obj.rotation_euler = Euler((rot_three[0], -rot_three[2], rot_three[1]), "XZY")
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def convert_and_apply_modifiers(obj):
    bpy.ops.object.select_all(action="DESELECT")
    if obj.type == "CURVE":
        bev_obj = obj.data.bevel_object
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.convert(target="MESH")
        obj = bpy.context.active_object
        if bev_obj:
            bpy.data.objects.remove(bev_obj, do_unlink=True)
    if obj.type == "MESH":
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            if mod.type != "ARMATURE":
                bpy.ops.object.modifier_apply(modifier=mod.name)
        set_smooth(obj)
    return obj


def join_objects(name, objs, mat=None):
    mesh_objs = [convert_and_apply_modifiers(o) for o in objs]
    bpy.ops.object.select_all(action="DESELECT")
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    bpy.ops.object.join()
    res = bpy.context.active_object
    res.name = name
    if mat:
        res.data.materials.clear()
        res.data.materials.append(mat)
    set_smooth(res)
    return res


def assign_safe_skin_uvs(obj):
    """Map non-face skin parts to pure #EBC1AA corner [0.08, 0.08] so zero blush hits limbs/ears."""
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active.data
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            uv_layer[li].uv = (0.08, 0.08)


def assign_head_skin_uvs(obj, head_center_y=2.13):
    """Map HeadMesh continuously onto Skin_Clay_Diffuse with front cheeks centered at u=0.405/0.595, v=0.345."""
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active.data
    for poly in mesh.polygons:
        thetas = []
        vs = []
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            x_t, y_t, z_t = b2t(co)
            theta = math.atan2(x_t, z_t)
            thetas.append(theta)
            v = 0.5 + (y_t - head_center_y) / 0.62
            vs.append(max(0.02, min(0.98, v)))
        if max(thetas) - min(thetas) > math.pi:
            thetas = [t + 2.0 * math.pi if t < 0 else t for t in thetas]
        for li, theta, v in zip(poly.loop_indices, thetas, vs):
            u = 0.5 + theta / (2.0 * math.pi)
            uv_layer[li].uv = (max(0.01, min(0.99, u)), v)


def assign_eye_uvs(obj, center_three, rx, ry):
    """Front-project EyeR/EyeL UVs onto Eye_Clay_Diffuse so catchlight sits cleanly at upper-right."""
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active.data
    cx, cy, cz = center_three
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            v_world = obj.matrix_world @ mesh.vertices[mesh.loops[li].vertex_index].co
            x_t, y_t, z_t = b2t(v_world)
            if z_t >= cz - 0.002:
                u = 0.5 + ((x_t - cx) / (rx * 2.0)) * 0.90
                v = 0.5 + ((y_t - cy) / (ry * 2.0)) * 0.90
                uv_layer[li].uv = (max(0.02, min(0.98, u)), max(0.02, min(0.98, v)))
            else:
                uv_layer[li].uv = (0.05, 0.05)


def assign_box_uvs(obj):
    """Fast clean box-projected UVs in [0.02, 0.98] for clothing/hair/shoes."""
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active.data
    if not mesh.vertices:
        return
    min_co = Vector(
        (
            min(v.co.x for v in mesh.vertices),
            min(v.co.y for v in mesh.vertices),
            min(v.co.z for v in mesh.vertices),
        )
    )
    max_co = Vector(
        (
            max(v.co.x for v in mesh.vertices),
            max(v.co.y for v in mesh.vertices),
            max(v.co.z for v in mesh.vertices),
        )
    )
    span = Vector(
        (
            max(1e-4, max_co.x - min_co.x),
            max(1e-4, max_co.y - min_co.y),
            max(1e-4, max_co.z - min_co.z),
        )
    )
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                u, v = (co.x - min_co.x) / span.x, (co.y - min_co.y) / span.y
            elif ax >= ay:
                u, v = (co.y - min_co.y) / span.y, (co.z - min_co.z) / span.z
            else:
                u, v = (co.x - min_co.x) / span.x, (co.z - min_co.z) / span.z
            uv_layer[li].uv = (
                0.02 + max(0.0, min(1.0, u)) * 0.96,
                0.02 + max(0.0, min(1.0, v)) * 0.96,
            )


def build_head_and_face(m):
    """Build soft rounded Pixar oval HeadMesh, Ears, plush S-wave Hair, Glasses, Eyes, Brows, Nose, Smile, Brain."""
    head_parts = []

    # 1. HeadMesh: slightly taller soft rounded Pixar oval (width ~0.436, skull top y=2.446 so hair crown sits sleek!)
    head_rings = [
        (0.005, 0.005, 1.845, 0.005),
        (0.088, 0.084, 1.862, 0.010),
        (0.158, 0.150, 1.910, 0.012),
        (0.200, 0.192, 1.972, 0.010),
        (0.218, 0.210, 2.042, 0.006),
        (0.220, 0.212, 2.118, 0.002),
        (0.216, 0.210, 2.210, 0.0),
        (0.200, 0.196, 2.305, -0.004),
        (0.162, 0.158, 2.382, -0.006),
        (0.095, 0.095, 2.428, -0.006),
        (0.005, 0.005, 2.446, -0.006),
    ]
    head_mesh = create_lathe_mesh("HeadMesh", head_rings, segments=24, mat=m["skin"], subsurf=1)
    head_mesh = convert_and_apply_modifiers(head_mesh)
    assign_head_skin_uvs(head_mesh, head_center_y=2.130)
    head_parts.append(head_mesh)

    # 2. Ears (Ear_R side=-1, Ear_L side=+1) tucked cleanly against slightly narrower oval head
    for side in (-1, 1):
        ear_name = "Ear_R" if side == -1 else "Ear_L"
        ear = add_ellipsoid(
            ear_name,
            (0.034, 0.054, 0.024),
            (side * 0.220, 2.082, -0.008),
            m["skin"],
            seg=16,
            ring=10,
            rot_three=(0.0, side * -0.18, side * 0.08),
        )
        cx, cy, cz = t2b((side * 0.223, 2.082, 0.008))
        for v in ear.data.vertices:
            dx = v.co.x - cx
            dy = v.co.y - cy
            dz = v.co.z - cz
            dist = math.sqrt(dx * dx + dy * dy + dz * dz)
            if dist < 0.025 and v.co.y < t2b((0, 0, -0.004))[1]:
                push = (1.0 - dist / 0.025) ** 2 * 0.010
                v.co.y += push
                v.co.x -= side * push * 0.4
        ear.data.update()
        assign_safe_skin_uvs(ear)
        head_parts.append(ear)

    # 3. EyeR (-X) and EyeL (+X) — SINGLE primitive mesh each with glossy catchlight!
    for side in (-1, 1):
        eye_name = "EyeR" if side == -1 else "EyeL"
        cx, cy, cz = (side * 0.077, 2.098, 0.200)
        rx, ry, rz = (0.021, 0.029, 0.013)
        eye = add_ellipsoid(eye_name, (rx, ry, rz), (cx, cy, cz), m["eye"], seg=18, ring=12)
        assign_eye_uvs(eye, (cx, cy, cz), rx, ry)
        head_parts.append(eye)

    # 4. Arched dark clay eyebrows sitting cleanly above glasses top rim
    for side in (-1, 1):
        b_name = "Brow_R" if side == -1 else "Brow_L"
        pts = [
            (side * 0.042, 2.178, 0.211),
            (side * 0.084, 2.194, 0.206),
            (side * 0.125, 2.178, 0.188),
        ]
        brow = add_capsule_tube(b_name, pts, [0.0080, 0.0105, 0.0070], m["brow"], res=7, bev_res=3)
        brow = convert_and_apply_modifiers(brow)
        assign_box_uvs(brow)
        head_parts.append(brow)

    # 5. Soft round clay button nose & gentle warm smile
    nose = add_ellipsoid("Nose", (0.026, 0.023, 0.028), (0.0, 2.036, 0.220), m["skin"], seg=16, ring=10)
    assign_safe_skin_uvs(nose)
    head_parts.append(nose)

    smile_pts = [
        (-0.044, 1.954, 0.194),
        (-0.022, 1.944, 0.204),
        (0.0, 1.941, 0.208),
        (0.022, 1.944, 0.204),
        (0.044, 1.954, 0.194),
    ]
    smile = add_capsule_tube("Smile", smile_pts, [0.0042, 0.0058, 0.0062, 0.0058, 0.0042], m["smile"], res=7, bev_res=3)
    smile = convert_and_apply_modifiers(smile)
    assign_box_uvs(smile)
    head_parts.append(smile)

    # 6. Sleek black rounded-rectangular glasses (GlassesFrame + clear GlassesLens alpha=0.14)
    frame_objs = []
    lens_objs = []
    for side in (-1, 1):
        cx, cy, cz = (side * 0.084, 2.096, 0.218)
        hw, hh = 0.064, 0.046
        ch = 0.015
        rim_pts = [
            (cx - hw + ch, cy + hh, cz),
            (cx + hw - ch, cy + hh, cz),
            (cx + hw, cy + hh - ch, cz),
            (cx + hw, cy - hh + ch, cz),
            (cx + hw - ch, cy - hh, cz),
            (cx - hw + ch, cy - hh, cz),
            (cx - hw, cy - hh + ch, cz),
            (cx - hw, cy + hh - ch, cz),
        ]
        wrapped_rim = []
        for px, py, _ in rim_pts:
            dz = -0.011 * max(0.0, (abs(px) - 0.05) / 0.10) ** 1.4
            wrapped_rim.append((px, py, cz + dz))
        rim = add_capsule_tube(f"Rim_{side}", wrapped_rim, 0.0098, m["glasses"], res=6, bev_res=3, cyclic=True)
        frame_objs.append(rim)

        temple_pts = [
            (side * 0.146, cy + 0.020, cz - 0.010),
            (side * 0.164, cy + 0.020, cz - 0.015),
            (side * 0.214, cy + 0.020, 0.100),
            (side * 0.212, cy + 0.022, 0.005),
            (side * 0.198, cy + 0.004, -0.038),
        ]
        temple = add_capsule_tube(
            f"Temple_{side}",
            temple_pts,
            [0.0090, 0.0090, 0.0080, 0.0075, 0.0060],
            m["glasses"],
            res=6,
            bev_res=3,
        )
        frame_objs.append(temple)

        mesh_l = bpy.data.meshes.new(f"Lens_{side}")
        bm = bmesh.new()
        n_seg = 20
        ring_v = []
        for i in range(n_seg):
            a = 2.0 * math.pi * i / n_seg
            ca, sa = math.cos(a), math.sin(a)
            sx = math.copysign(abs(ca) ** 0.55, ca) * (hw - 0.004)
            sy = math.copysign(abs(sa) ** 0.55, sa) * (hh - 0.004)
            px = cx + sx
            py = cy + sy
            pz = cz - 0.011 * max(0.0, (abs(px) - 0.05) / 0.10) ** 1.4
            ring_v.append(bm.verts.new(t2b((px, py, pz))))
        center_z = cz - 0.011 * max(0.0, (abs(cx) - 0.05) / 0.10) ** 1.4 + 0.002
        c_v = bm.verts.new(t2b((cx, cy, center_z)))
        for i in range(n_seg):
            bm.faces.new((ring_v[i], ring_v[(i + 1) % n_seg], c_v))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh_l)
        bm.free()
        lens_obj = bpy.data.objects.new(f"Lens_{side}", mesh_l)
        bpy.context.collection.objects.link(lens_obj)
        lens_obj.data.materials.append(m["lens"])
        set_smooth(lens_obj)
        lens_objs.append(lens_obj)

    bridge = add_capsule_tube(
        "GlassesBridge",
        [(-0.024, 2.108, 0.218), (0.0, 2.113, 0.222), (0.024, 2.108, 0.218)],
        0.0088,
        m["glasses"],
        res=5,
        bev_res=3,
    )
    frame_objs.append(bridge)

    glasses_frame = join_objects("GlassesFrame", frame_objs, m["glasses"])
    assign_box_uvs(glasses_frame)
    glasses_lens = join_objects("GlassesLens", lens_objs, m["lens"])
    assign_box_uvs(glasses_lens)
    head_parts.extend([glasses_frame, glasses_lens])

    # 7. Plush S-wave dark charcoal-navy Hair: sleeker wider crown + seamless temples + gentle soft back waves
    hair_pieces = []

    # Fuller rounded base cap covering skull & back down to nape (y=1.930)
    cap_rings = [
        (0.095, 0.088, 1.930, -0.088),  # tapered center nape
        (0.172, 0.152, 1.982, -0.066),
        (0.218, 0.200, 2.062, -0.042),
        (0.236, 0.222, 2.158, -0.025),
        (0.242, 0.232, 2.258, -0.014),
        (0.215, 0.206, 2.348, -0.008),
        (0.170, 0.160, 2.422, -0.006),
        (0.100, 0.095, 2.466, -0.005),
        (0.025, 0.025, 2.488, -0.004),
    ]
    hair_cap = create_lathe_mesh("HairBaseCap", cap_rings, segments=32, mat=m["hair"], subsurf=0)
    for v in hair_cap.data.vertices:
        x_t, y_t, z_t = b2t(v.co)
        if y_t < 2.248 and z_t > -0.005:
            t_pull = min(1.0, (2.248 - y_t) / 0.14)
            z_limit = -0.005 - 0.032 * t_pull
            if abs(x_t) > 0.190 and y_t > 2.100:
                z_limit = 0.042
            if z_t > z_limit:
                v.co = Vector(t2b((x_t, y_t, z_limit)))
    hair_cap.data.update()
    hair_pieces.append(hair_cap)

    # Staggered swept locks expose valleys instead of a continuous horizontal cap rim.
    wave_ribbons = [
        (
            [(-0.228, 2.215, 0.082), (-0.198, 2.300, 0.165), (-0.140, 2.350, 0.205), (-0.058, 2.325, 0.206)],
            [0.018, 0.049, 0.055, 0.016],
        ),
        (
            [(-0.125, 2.270, 0.195), (-0.070, 2.340, 0.235), (0.008, 2.355, 0.227), (0.070, 2.300, 0.205)],
            [0.016, 0.052, 0.057, 0.018],
        ),
        (
            [(0.012, 2.285, 0.202), (0.085, 2.352, 0.218), (0.170, 2.323, 0.185), (0.231, 2.215, 0.075)],
            [0.015, 0.052, 0.049, 0.018],
        ),
        (
            [(-0.213, 2.295, 0.107), (-0.206, 2.407, 0.157), (-0.145, 2.485, 0.085), (-0.125, 2.455, -0.115)],
            [0.025, 0.056, 0.062, 0.026],
        ),
        (
            [(-0.133, 2.337, 0.167), (-0.111, 2.450, 0.172), (-0.043, 2.510, 0.045), (-0.037, 2.445, -0.157)],
            [0.024, 0.062, 0.065, 0.025],
        ),
        (
            [(-0.025, 2.356, 0.177), (0.010, 2.465, 0.157), (0.084, 2.493, 0.018), (0.086, 2.400, -0.173)],
            [0.023, 0.061, 0.063, 0.026],
        ),
        (
            [(0.085, 2.345, 0.160), (0.131, 2.440, 0.125), (0.190, 2.434, -0.018), (0.208, 2.300, -0.108)],
            [0.024, 0.058, 0.056, 0.024],
        ),
        (
            [(0.190, 2.285, 0.100), (0.232, 2.350, 0.035), (0.241, 2.278, -0.055), (0.230, 2.135, 0.010)],
            [0.023, 0.048, 0.044, 0.018],
        ),
        # Soft side wraps behind ears
        (
            [(-0.232, 2.258, -0.030), (-0.238, 2.168, -0.095), (-0.195, 2.062, -0.155)],
            [0.044, 0.046, 0.034],
        ),
        (
            [(0.232, 2.258, -0.030), (0.238, 2.168, -0.095), (0.195, 2.062, -0.155)],
            [0.044, 0.046, 0.034],
        ),
        # Subtle, wide softly overlapping clay bands on back skull down to nape (tucked endpoints for clean silhouette!)
        (
            [(-0.175, 2.312, -0.155), (-0.070, 2.345, -0.200), (0.070, 2.315, -0.205), (0.172, 2.268, -0.158)],
            [0.044, 0.072, 0.072, 0.044],
        ),
        (
            [(-0.175, 2.218, -0.172), (-0.065, 2.248, -0.212), (0.075, 2.220, -0.212), (0.172, 2.178, -0.172)],
            [0.042, 0.070, 0.070, 0.042],
        ),
        (
            [(-0.162, 2.128, -0.168), (-0.052, 2.155, -0.205), (0.065, 2.132, -0.205), (0.162, 2.098, -0.168)],
            [0.040, 0.066, 0.066, 0.040],
        ),
        (
            [(-0.142, 2.045, -0.148), (-0.042, 2.066, -0.186), (0.056, 2.050, -0.186), (0.142, 2.032, -0.148)],
            [0.036, 0.058, 0.058, 0.036],
        ),
        (
            [(-0.105, 1.972, -0.125), (-0.030, 1.980, -0.160), (0.036, 1.974, -0.160), (0.105, 1.966, -0.125)],
            [0.026, 0.046, 0.046, 0.026],
        ),
    ]
    for idx, (pts, rads) in enumerate(wave_ribbons):
        rb = add_capsule_tube(
            f"HairRibbon_{idx}", pts, rads, m["hair"], res=10, bev_res=4, flat_aspect=0.76
        )
        hair_pieces.append(rb)

    hair = join_objects("Hair", hair_pieces, m["hair"])

    bpy.ops.object.select_all(action="DESELECT")
    hair.select_set(True)
    bpy.context.view_layer.objects.active = hair

    remesh = hair.modifiers.new("Remesh", "REMESH")
    remesh.mode = "VOXEL"
    remesh.voxel_size = 0.0085
    remesh.use_smooth_shade = True

    smooth = hair.modifiers.new("Smooth", "SMOOTH")
    smooth.factor = 0.55
    smooth.iterations = 3

    dec = hair.modifiers.new("Decimate", "DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = 0.16

    for mod in list(hair.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    set_smooth(hair)

    # Ensure hair crown strictly hits y = 2.560
    max_y = max(b2t(v.co)[1] for v in hair.data.vertices)
    if abs(max_y - 2.560) > 1e-4:
        pivot_y = 1.92
        scale_y = (2.560 - pivot_y) / max(1e-4, max_y - pivot_y)
        for v in hair.data.vertices:
            xt, yt, zt = b2t(v.co)
            if yt > pivot_y:
                yt = pivot_y + (yt - pivot_y) * scale_y
                v.co = Vector(t2b((xt, yt, zt)))
        hair.data.update()

    assign_box_uvs(hair)
    head_parts.append(hair)

    # 8. Stylized coral-pink Brain inside skull (fits comfortably inside narrower oval head)
    brain_empty = make_empty("Brain", (0.0, 2.200, -0.012))
    bpy.context.view_layer.update()
    brain_objs = []
    for side in (-1, 1):
        lobe = add_ellipsoid(
            f"BrainLobe_{side}",
            (0.076, 0.088, 0.118),
            (side * 0.060, 2.200, -0.012),
            m["brain"],
            seg=14,
            ring=10,
        )
        assign_box_uvs(lobe)
        lobe.parent = brain_empty
        lobe.matrix_parent_inverse = brain_empty.matrix_world.inverted()
        brain_objs.append(lobe)
        for i in range(5):
            pts = []
            for j in range(9):
                t = (j / 8.0) * math.pi
                pts.append(
                    (
                        side * (0.060 + 0.065 * math.cos(t)),
                        2.200 + 0.076 * math.sin(t),
                        -0.095 + i * 0.040 + math.sin(t * 3.5 + i) * 0.010,
                    )
                )
            fold = add_capsule_tube(
                f"BrainFold_{side}_{i}", pts, 0.0085, m["folds"], res=4, bev_res=2
            )
            fold = convert_and_apply_modifiers(fold)
            assign_box_uvs(fold)
            fold.parent = brain_empty
            fold.matrix_parent_inverse = brain_empty.matrix_world.inverted()
            brain_objs.append(fold)

    return head_parts, brain_empty, brain_objs


def build_shoe(side, m):
    """Build classic charcoal-navy low-top Converse sneaker with flush toe cap & sole at y = 0.000."""
    suffix = "R" if side == -1 else "L"
    cx = side * 0.135
    parts = []

    z_heel_c = -0.015
    z_toe_c = 0.155
    r_heel = 0.068
    r_toe = 0.076

    def eval_last_ring(n_pts=32, scale=1.0, inset=0.0):
        pts = []
        for i in range(n_pts):
            t = i / n_pts
            if t < 0.25:
                a = (t / 0.25) * (math.pi * 0.5)
                r = max(0.005, r_toe * scale - inset)
                x = cx + math.cos(a) * r
                z = z_toe_c + math.sin(a) * r
            elif t < 0.50:
                a = math.pi * 0.5 + ((t - 0.25) / 0.25) * (math.pi * 0.5)
                r = max(0.005, r_toe * scale - inset)
                x = cx + math.cos(a) * r
                z = z_toe_c + math.sin(a) * r
            elif t < 0.75:
                u = (t - 0.50) / 0.25
                if u < 0.5:
                    s = u / 0.5
                    r = max(0.005, (r_toe * (1 - s) + r_heel * s) * scale - inset)
                    x = cx - r
                    z = z_toe_c * (1 - s) + z_heel_c * s
                else:
                    a = math.pi + ((u - 0.5) / 0.5) * (math.pi * 0.5)
                    r = max(0.005, r_heel * scale - inset)
                    x = cx + math.cos(a) * r
                    z = z_heel_c + math.sin(a) * r
            else:
                u = (t - 0.75) / 0.25
                if u < 0.5:
                    a = 1.5 * math.pi + (u / 0.5) * (math.pi * 0.5)
                    r = max(0.005, r_heel * scale - inset)
                    x = cx + math.cos(a) * r
                    z = z_heel_c + math.sin(a) * r
                else:
                    s = (u - 0.5) / 0.5
                    r = max(0.005, (r_heel * (1 - s) + r_toe * s) * scale - inset)
                    x = cx + r
                    z = z_heel_c * (1 - s) + z_toe_c * s
            pts.append((x, z))
        return pts

    def build_banded_last(name, levels, mat, closed_bot=True, closed_top=True):
        mesh = bpy.data.meshes.new(name)
        bm = bmesh.new()
        n_pts = 36
        rings = []
        for y_t, sc, ins in levels:
            ring_xz = eval_last_ring(n_pts=n_pts, scale=sc, inset=ins)
            rings.append([bm.verts.new(t2b((x, y_t, z))) for x, z in ring_xz])
        for k in range(len(rings) - 1):
            for i in range(n_pts):
                ni = (i + 1) % n_pts
                bm.faces.new((rings[k][i], rings[k][ni], rings[k + 1][ni], rings[k + 1][i]))
        if closed_bot:
            cb = bm.verts.new(t2b((cx, levels[0][0], 0.065)))
            for i in range(n_pts):
                ni = (i + 1) % n_pts
                bm.faces.new((rings[0][ni], rings[0][i], cb))
        if closed_top:
            ct = bm.verts.new(t2b((cx, levels[-1][0], 0.065)))
            for i in range(n_pts):
                ni = (i + 1) % n_pts
                bm.faces.new((rings[-1][i], rings[-1][ni], ct))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(mat)
        set_smooth(obj)
        return obj

    # 1. Flat white rubber midsole (strictly y = 0.000 .. 0.036, NO extra bottom cushion pad!)
    sole = build_banded_last(
        f"ConverseSole_{suffix}",
        [(0.000, 1.0, 0.002), (0.003, 1.0, 0.0), (0.034, 1.0, 0.0), (0.036, 1.0, 0.0025)],
        m["rubber"],
    )
    assign_box_uvs(sole)
    parts.append(sole)

    def build_perimeter_strip(name, y0, y1, z_filter_fn, inset_out, inset_in, mat):
        mesh = bpy.data.meshes.new(name)
        bm = bmesh.new()
        base_ring = eval_last_ring(n_pts=48)
        in_ring = eval_last_ring(n_pts=48, inset=inset_in)
        out_ring = eval_last_ring(n_pts=48, inset=-inset_out)
        idxs = [i for i, (_, z) in enumerate(base_ring) if z_filter_fn(z)]
        if idxs and idxs[0] == 0 and idxs[-1] == len(base_ring) - 1:
            split = next((k for k in range(1, len(idxs)) if idxs[k] != idxs[k - 1] + 1), None)
            if split is not None:
                idxs = idxs[split:] + idxs[:split]
        ob, ot, ib, it = [], [], [], []
        for idx in idxs:
            xo, zo = out_ring[idx]
            xi, zi = in_ring[idx]
            ob.append(bm.verts.new(t2b((xo, y0, zo))))
            ot.append(bm.verts.new(t2b((xo, y1, zo))))
            ib.append(bm.verts.new(t2b((xi, y0, zi))))
            it.append(bm.verts.new(t2b((xi, y1, zi))))
        for i in range(len(idxs) - 1):
            bm.faces.new((ob[i], ob[i + 1], ot[i + 1], ot[i]))
            bm.faces.new((ib[i + 1], ib[i], it[i], it[i + 1]))
            bm.faces.new((ot[i], ot[i + 1], it[i + 1], it[i]))
            bm.faces.new((ib[i], ib[i + 1], ob[i + 1], ob[i]))
        bm.faces.new((ib[0], ob[0], ot[0], it[0]))
        bm.faces.new((ob[-1], ib[-1], it[-1], ot[-1]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(mat)
        set_smooth(obj)
        return obj

    foxing = build_perimeter_strip(
        f"ConverseFoxing_{suffix}", 0.023, 0.030, lambda z: z <= 0.145, 0.0012, 0.002, m["foxing"]
    )
    assign_box_uvs(foxing)
    parts.append(foxing)

    # Flush vertical toe bumper along sole front wall (y = 0.004 .. 0.034)
    bumper = build_perimeter_strip(
        f"ConverseToeBumper_{suffix}", 0.004, 0.034, lambda z: z >= 0.145, 0.0001, 0.002, m["rubber"]
    )
    assign_box_uvs(bumper)
    parts.append(bumper)

    # 3. Domed white rubber toe cap with hidden tuck skirt inside midsole so front toe seam is 100% flush!
    mesh_tc = bpy.data.meshes.new(f"ConverseToeCap_{suffix}")
    bm_t = bmesh.new()
    rows, cols = 10, 20
    grid = []
    for r_i in range(rows):
        v_r = r_i / (rows - 1)  # 0 at vamp seam (z=0.132), 1 at toe front rim (z=0.2285)
        z_t = 0.132 + v_r * 0.0965
        dz = max(0.0, z_t - z_toe_c)
        r_cap = r_toe - 0.0028
        hw = math.sqrt(max(0.0008, r_cap * r_cap - dz * dz)) if z_t >= z_toe_c else r_cap
        h_max = 0.0362 + 0.0465 * math.sqrt(max(0.0, 1.0 - v_r ** 1.85))
        row_v = []
        for c_i in range(cols):
            u_c = (c_i / (cols - 1)) * math.pi
            x_t = cx + math.cos(u_c) * hw
            y_t = 0.0358 + (h_max - 0.0358) * (math.sin(u_c) ** 0.72)
            row_v.append(bm_t.verts.new(t2b((x_t, y_t, z_t))))
        grid.append(row_v)
    # Tuck skirt smoothly inward into sole interior so zero side/front ticks show
    skirt_row = []
    for v_top in grid[-1]:
        xt, _, zt = b2t(v_top.co)
        xt_in = cx + (xt - cx) * 0.94
        zt_in = z_toe_c + (zt - z_toe_c) * 0.94
        skirt_row.append(bm_t.verts.new(t2b((xt_in, 0.025, zt_in))))
    grid.append(skirt_row)
    for r_i in range(len(grid) - 1):
        for c_i in range(cols - 1):
            bm_t.faces.new((grid[r_i][c_i], grid[r_i][c_i + 1], grid[r_i + 1][c_i + 1], grid[r_i + 1][c_i]))
    back_c = bm_t.verts.new(t2b((cx, 0.0355, 0.132)))
    for c_i in range(cols - 1):
        bm_t.faces.new((grid[0][c_i + 1], grid[0][c_i], back_c))
    bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
    bm_t.to_mesh(mesh_tc)
    bm_t.free()
    tc_obj = bpy.data.objects.new(f"ConverseToeCap_{suffix}", mesh_tc)
    bpy.context.collection.objects.link(tc_obj)
    tc_obj.data.materials.append(m["rubber"])
    set_smooth(tc_obj)
    assign_box_uvs(tc_obj)
    parts.append(tc_obj)

    # 4. Charcoal-navy canvas upper sitting inside midsole rim
    mesh_up = bpy.data.meshes.new(f"ConverseUpper_{suffix}")
    bm_u = bmesh.new()
    z_slices = [-0.078, -0.055, -0.025, 0.008, 0.042, 0.078, 0.112, 0.138]
    rings_u = []
    n_u = 28
    for z_t in z_slices:
        if z_t < z_heel_c:
            dz = z_heel_c - z_t
            hw = math.sqrt(max(0.002, (r_heel - 0.005) ** 2 - dz * dz))
        elif z_t > z_toe_c:
            dz = z_t - z_toe_c
            hw = math.sqrt(max(0.002, (r_toe - 0.006) ** 2 - dz * dz))
        else:
            s = (z_t - z_heel_c) / (z_toe_c - z_heel_c)
            hw = (r_heel * (1 - s) + r_toe * s) - 0.005

        if z_t < -0.015:
            t_h = (z_t + 0.078) / 0.063
            h_top = 0.122 - 0.005 * math.sin(t_h * math.pi * 0.5)
        elif z_t < 0.052:
            t_h = (z_t + 0.015) / 0.067
            h_top = 0.117 + 0.006 * t_h
        else:
            t_h = (z_t - 0.052) / 0.086
            h_top = 0.123 - 0.043 * (t_h ** 1.15)
        ring = []
        for i in range(n_u):
            a = 2.0 * math.pi * i / n_u
            ca, sa = math.cos(a), math.sin(a)
            if sa <= 0:
                y_t = 0.034
                x_t = cx + ca * hw
            else:
                taper = 0.64 if z_t > 0.045 else 0.90
                x_t = cx + ca * hw * (1.0 - (1.0 - taper) * (sa ** 1.3))
                y_t = 0.034 + (h_top - 0.034) * (sa ** 0.65)
            ring.append(bm_u.verts.new(t2b((x_t, y_t, z_t))))
        rings_u.append(ring)

    for k in range(len(rings_u) - 1):
        for i in range(n_u):
            ni = (i + 1) % n_u
            bm_u.faces.new((rings_u[k][i], rings_u[k][ni], rings_u[k + 1][ni], rings_u[k + 1][i]))
    c_heel = bm_u.verts.new(t2b((cx, 0.068, -0.078)))
    c_vamp = bm_u.verts.new(t2b((cx, 0.055, 0.138)))
    for i in range(n_u):
        ni = (i + 1) % n_u
        bm_u.faces.new((rings_u[0][ni], rings_u[0][i], c_heel))
        bm_u.faces.new((rings_u[-1][i], rings_u[-1][ni], c_vamp))
    bmesh.ops.recalc_face_normals(bm_u, faces=bm_u.faces)
    bm_u.to_mesh(mesh_up)
    bm_u.free()
    up_obj = bpy.data.objects.new(f"ConverseUpper_{suffix}", mesh_up)
    bpy.context.collection.objects.link(up_obj)
    up_obj.data.materials.append(m["canvas"])
    set_smooth(up_obj)
    assign_box_uvs(up_obj)
    parts.append(up_obj)

    tongue = add_capsule_tube(
        f"ConverseTongue_{suffix}",
        [(cx, 0.086, 0.118), (cx, 0.114, 0.068), (cx, 0.132, 0.022)],
        [0.032, 0.031, 0.029],
        m["canvas"],
        res=7,
        bev_res=3,
        flat_aspect=0.20,
    )
    tongue = convert_and_apply_modifiers(tongue)
    assign_box_uvs(tongue)
    parts.append(tongue)

    # 5. Silver eyelets (4 pairs) + crisscrossing flat white shoelaces
    eyelets = []
    laces = []
    lace_zs = [0.118, 0.094, 0.070, 0.046]
    lace_ys = [0.092, 0.103, 0.113, 0.121]
    lace_xs = [0.033, 0.035, 0.037, 0.039]

    for idx, (lz, ly, lx) in enumerate(zip(lace_zs, lace_ys, lace_xs)):
        for s_lat in (-1, 1):
            ring_el = add_torus(
                f"Eyelet_{suffix}_{idx}_{s_lat}",
                0.0048,
                0.0017,
                (cx + s_lat * lx, ly, lz),
                m["eyelet"],
                rot_three=(0.35, 0.0, s_lat * -0.45),
                maj_seg=10,
                min_seg=4,
            )
            eyelets.append(ring_el)

    bar0 = add_capsule_tube(
        f"LaceBar_{suffix}",
        [(cx - lace_xs[0], lace_ys[0] + 0.003, lace_zs[0]), (cx, lace_ys[0] + 0.006, lace_zs[0]), (cx + lace_xs[0], lace_ys[0] + 0.003, lace_zs[0])],
        0.0046,
        m["rubber"],
        res=4,
        bev_res=1,
        flat_aspect=0.34,
    )
    laces.append(bar0)

    for i in range(3):
        z0, y0, x0 = lace_zs[i], lace_ys[i], lace_xs[i]
        z1, y1, x1 = lace_zs[i + 1], lace_ys[i + 1], lace_xs[i + 1]
        ym = 0.5 * (y0 + y1) + 0.005
        zm = 0.5 * (z0 + z1)
        la = add_capsule_tube(
            f"LaceA_{suffix}_{i}",
            [(cx - x0, y0 + 0.002, z0), (cx, ym, zm), (cx + x1, y1 + 0.003, z1)],
            0.0044,
            m["rubber"],
            res=4,
            bev_res=1,
            flat_aspect=0.34,
        )
        lb = add_capsule_tube(
            f"LaceB_{suffix}_{i}",
            [(cx + x0, y0 + 0.002, z0), (cx, ym + 0.002, zm), (cx - x1, y1 + 0.003, z1)],
            0.0044,
            m["rubber"],
            res=4,
            bev_res=1,
            flat_aspect=0.34,
        )
        laces.extend([la, lb])

    for s_lat in (-1, 1):
        bow = add_capsule_tube(
            f"LaceBow_{suffix}_{s_lat}",
            [(cx, lace_ys[-1] + 0.007, lace_zs[-1]), (cx + s_lat * 0.020, lace_ys[-1] + 0.011, lace_zs[-1] + 0.005), (cx + s_lat * 0.028, lace_ys[-1] + 0.004, lace_zs[-1] - 0.010)],
            0.0040,
            m["rubber"],
            res=4,
            bev_res=1,
            flat_aspect=0.36,
        )
        laces.append(bow)

    eyelet_joined = join_objects(f"ConverseEyelets_{suffix}", eyelets, m["eyelet"])
    assign_box_uvs(eyelet_joined)
    laces_joined = join_objects(f"ConverseLaces_{suffix}", laces, m["rubber"])
    assign_box_uvs(laces_joined)
    parts.extend([eyelet_joined, laces_joined])

    return parts


def build_seamless_tee(m):
    """Build ONE unified pure-quad crewneck Tee (torso + ~22deg sloping shoulders + flared sleeves) + Solidify."""
    mesh = bpy.data.meshes.new("Torso")
    bm = bmesh.new()

    n_seg = 16
    # Torso ring specs from hem (0.985) up to crewneck collar (1.745): (rx, rz, y, z_off)
    # Armholes occupy indices {15,0,1} on +X (L) and {7,8,9} on -X (R) across y = 1.49 .. 1.665!
    ring_specs = [
        (0.228, 0.148, 0.985, 0.0),    # 0: hem
        (0.224, 0.146, 1.070, 0.0),    # 1: hip/waist
        (0.214, 0.140, 1.220, 0.002),  # 2: mid torso
        (0.222, 0.146, 1.380, 0.004),  # 3: lower chest
        (0.232, 0.148, 1.490, 0.004),  # 4: armpit bottom
        (0.238, 0.140, 1.578, 0.002),  # 5: armhole mid
        (0.222, 0.124, 1.665, 0.0),    # 6: shoulder ridge (~22deg slope)
        (0.165, 0.108, 1.718, 0.002),  # 7: upper shoulder slope
        (0.118, 0.098, 1.748, 0.004),  # 8: crewneck opening
    ]

    rings = []
    for rx, rz, y_t, z_off in ring_specs:
        ring = []
        for i in range(n_seg):
            a = 2.0 * math.pi * i / n_seg
            x_t = math.cos(a) * rx
            z_t = math.sin(a) * rz + z_off
            ring.append(bm.verts.new(t2b((x_t, y_t, z_t))))
        rings.append(ring)

    # Connect continuous rings below armpit (0..4) and above shoulder (6..8)
    for r in (0, 1, 2, 3, 6, 7):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((rings[r][i], rings[r][ni], rings[r + 1][ni], rings[r + 1][i]))

    # Connect front chest (i=1..6) and back (i=9..14) across armhole zone (r=4,5) leaving +X (15,0,1) and -X (7,8,9) open!
    for r in (4, 5):
        for i in (1, 2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 14):
            ni = (i + 1) % n_seg
            bm.faces.new((rings[r][i], rings[r][ni], rings[r + 1][ni], rings[r + 1][i]))

    # Extrude 8-vertex armhole loops smoothly outward & downward (~22deg) into flared short sleeves!
    # +X (+1 side) ordered CCW looking from +X outward:
    # bot_f(4,1) -> bot_m(4,0) -> bot_b(4,15) -> mid_b(5,15) -> top_b(6,15) -> top_m(6,0) -> top_f(6,1) -> mid_f(5,1)
    armhole_L = [
        rings[4][1], rings[4][0], rings[4][15],
        rings[5][15],
        rings[6][15], rings[6][0], rings[6][1],
        rings[5][1],
    ]
    # -X (-1 side) ordered CCW looking from -X outward:
    # bot_b(4,9) -> bot_m(4,8) -> bot_f(4,7) -> mid_f(5,7) -> top_f(6,7) -> top_m(6,8) -> top_b(6,9) -> mid_b(5,9)
    armhole_R = [
        rings[4][9], rings[4][8], rings[4][7],
        rings[5][7],
        rings[6][7], rings[6][8], rings[6][9],
        rings[5][9],
    ]

    for side, hole in ((1, armhole_L), (-1, armhole_R)):
        # Compute sleeve cross-section rings from armhole loop out to cuff at (side*0.322, 1.465, 0)
        hole_pts = [b2t(v.co) for v in hole]
        cx0 = sum(p[0] for p in hole_pts) / 8.0
        cy0 = sum(p[1] for p in hole_pts) / 8.0
        cz0 = sum(p[2] for p in hole_pts) / 8.0

        # Sleeve axis points outward ~22 deg and downward from armhole center to cuff center
        cuff_center = (side * 0.324, 1.462, 0.002)
        dx = cuff_center[0] - cx0
        dy = cuff_center[1] - cy0
        dz = cuff_center[2] - cz0
        axis_len = math.sqrt(dx * dx + dy * dy + dz * dz)
        ax_dir = Vector((dx / axis_len, dy / axis_len, dz / axis_len))
        # Build orthonormal frame around sleeve axis
        fwd = Vector((0.0, 0.0, 1.0))
        u_vec = fwd.cross(ax_dir).normalized()
        v_vec = ax_dir.cross(u_vec).normalized()

        # 3 sleeve rings along axis: t = 0.35 (upper sleeve), t = 0.72 (mid sleeve), t = 1.0 (cuff opening)
        # Note angles around loop: hole starts at bot_f/bot_b (facing down + fwd/back), check exact angle per vertex
        prev_ring = hole
        for t_step, r_cuff in ((0.35, 0.088), (0.72, 0.089), (1.00, 0.091)):
            c_pt = Vector((cx0 + dx * t_step, cy0 + dy * t_step, cz0 + dz * t_step))
            cur_ring = []
            for hp in hole_pts:
                # Project armhole vertex direction radially from armhole center for smooth twist-free mapping
                rel = Vector((hp[0] - cx0, hp[1] - cy0, hp[2] - cz0))
                proj = rel - ax_dir * rel.dot(ax_dir)
                if proj.length < 1e-5:
                    proj = u_vec
                proj.normalize()
                target = c_pt + proj * r_cuff
                # Blend smoothly from original oval armhole shape to crisp circular sleeve cuff
                lerp_pt = Vector(hp).lerp(target, min(1.0, t_step * 1.15))
                cur_ring.append(bm.verts.new(t2b((lerp_pt.x, lerp_pt.y, lerp_pt.z))))
            for k in range(8):
                nk = (k + 1) % 8
                bm.faces.new((prev_ring[k], prev_ring[nk], cur_ring[nk], cur_ring[k]))
            prev_ring = cur_ring

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Torso", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(m["tee"])
    set_smooth(obj)

    sub = obj.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2

    sol = obj.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.012
    sol.offset = 1.0
    sol.use_rim = True
    sol.use_even_offset = True

    obj = convert_and_apply_modifiers(obj)
    assign_box_uvs(obj)
    return obj


def build_body_and_limbs(m):
    """Build seamless Tee, wider/shorter Neck, fuller outward-angled Arms + forward-turned Hands, Trousers, Converse."""
    body_parts = []

    # 1. Unified seamless crewneck Tee (Torso + sloping shoulders + flared sleeves with Solidify cuffs & hem)
    torso = build_seamless_tee(m)
    body_parts.append((torso, "Body"))

    # Horizontal crewneck rib collar sitting snugly at y=1.748
    collar = add_torus(
        "NeckCollar", 0.118, 0.015, (0.0, 1.750, 0.004), m["tee"], scale_three=(1.02, 1.0, 0.88), rot_three=(0, 0, 0)
    )
    assign_box_uvs(collar)
    body_parts.append((collar, "Body"))

    # Wider, shorter natural clay Neck (radius ~0.095..0.112, spanning y=1.72..1.87 into jaw at y=1.845)
    neck_rings = [
        (0.112, 0.100, 1.715, 0.002),
        (0.104, 0.096, 1.765, 0.002),
        (0.096, 0.092, 1.825, 0.002),
        (0.094, 0.090, 1.875, 0.004),
    ]
    neck = create_lathe_mesh("Neck", neck_rings, segments=20, mat=m["skin"], cap_bottom=True, cap_top=True, subsurf=1)
    neck = convert_and_apply_modifiers(neck)
    assign_safe_skin_uvs(neck)
    body_parts.append((neck, "Body"))

    # 2. Fuller soft-clay Arms (~6-7 deg outward angle) + Forward-turned 5-finger Hands (`ArmR` / `ArmL`)
    for side in (-1, 1):
        suffix = "R" if side == -1 else "L"

        # Smooth fuller arm emerging cleanly inside sleeve cuff (x=+-0.295..0.320), ~6.5 deg gentle outward A-pose
        # While keeping Arm* bone at (+-0.27, 1.64, 0) and Forearm* bone at (+-0.27, 1.30, 0)!
        arm_rings = [
            (0.035, 0.042, 0.962, 0.006, side * 0.298),   # blends cleanly inside palm
            (0.040, 0.046, 1.005, 0.004, side * 0.302),   # wrist
            (0.050, 0.053, 1.075, 0.002, side * 0.306),   # lower forearm
            (0.058, 0.060, 1.180, 0.000, side * 0.310),   # upper forearm
            (0.061, 0.062, 1.255, 0.000, side * 0.312),
            (0.061, 0.062, 1.300, 0.000, side * 0.312),   # elbow
            (0.062, 0.063, 1.345, 0.000, side * 0.310),
            (0.063, 0.064, 1.445, 0.000, side * 0.304),   # emerging inside sleeve cuff (r=0.091)
            (0.056, 0.056, 1.525, 0.000, side * 0.290),   # safely slim inside sleeve wall
            (0.044, 0.044, 1.580, 0.000, side * 0.270),   # safely inside upper sleeve shoulder
        ]
        arm_mesh = create_lathe_mesh(
            f"ArmSkin_{suffix}",
            arm_rings,
            segments=18,
            mat=m["skin"],
            cap_bottom=True,
            cap_top=True,
            subsurf=1,
        )
        arm_mesh = convert_and_apply_modifiers(arm_mesh)
        assign_safe_skin_uvs(arm_mesh)
        body_parts.append((arm_mesh, f"Arm{suffix}"))

        # Sculpted 5-finger Hand rotated ~26 deg forward/inward in WORLD space at wrist pivot!
        hand_pivot_three = (side * 0.300, 0.995, 0.005)
        palm = add_ellipsoid(
            f"Palm{suffix}",
            (0.030, 0.054, 0.042),
            (side * 0.300, 0.950, 0.006),
            m["skin"],
            seg=16,
            ring=10,
        )
        for v in palm.data.vertices:
            xt, yt, zt = b2t(v.co)
            if yt < 0.942:
                zt = 0.006 + (zt - 0.006) * (1.0 + 0.12 * min(1.0, (0.942 - yt) / 0.042))
                v.co = Vector(t2b((xt, yt, zt)))
        palm.data.update()
        # Apply palm's location into mesh space BEFORE joining with world-space fingers/thumb!
        bpy.ops.object.select_all(action="DESELECT")
        palm.select_set(True)
        bpy.context.view_layer.objects.active = palm
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        assign_safe_skin_uvs(palm)
        hand_objs = [palm]

        hx, _, hz = hand_pivot_three
        thumb = add_capsule_tube(
            f"Thumb{suffix}",
            [
                (hx - side * 0.004, 0.974, hz + 0.032),
                (hx - side * 0.012, 0.942, hz + 0.054),
                (hx - side * 0.015, 0.908, hz + 0.058),
            ],
            [0.0155, 0.0135, 0.0110],
            m["skin"],
            res=8,
            bev_res=3,
        )
        hand_objs.append(thumb)

        finger_specs = [
            (0.031, 0.908, 0.850, 0.0118, 0.0094),   # Index
            (0.011, 0.906, 0.838, 0.0122, 0.0098),   # Middle (~y=0.84)
            (-0.010, 0.908, 0.848, 0.0115, 0.0092),  # Ring
            (-0.029, 0.914, 0.868, 0.0102, 0.0082),  # Pinky
        ]
        for fi, (fz_off, y0, y1, r0, r1) in enumerate(finger_specs):
            ym = 0.5 * (y0 + y1)
            f_pts = [
                (hx, y0 + 0.012, hz + fz_off),
                (hx - side * 0.006, ym, hz + fz_off + 0.002),
                (hx - side * 0.016, y1, hz + fz_off + 0.003),
            ]
            fg = add_capsule_tube(
                f"Finger{suffix}_{fi}",
                f_pts,
                [r0, 0.5 * (r0 + r1), r1],
                m["skin"],
                res=8,
                bev_res=3,
            )
            hand_objs.append(fg)

        hand_joined = join_objects(f"Hand{suffix}", hand_objs, m["skin"])
        # Rotate hand cleanly ~26 deg around vertical axis right at wrist pivot in world space
        pivot_b = Vector(t2b(hand_pivot_three))
        rot_angle = side * 0.45
        rot_mat = Euler((0.0, 0.0, rot_angle), "XYZ").to_matrix().to_4x4()
        for v in hand_joined.data.vertices:
            v.co = pivot_b + (rot_mat @ (v.co - pivot_b))
        hand_joined.data.update()
        assign_safe_skin_uvs(hand_joined)
        body_parts.append((hand_joined, f"Forearm{suffix}"))

    # 3. Slim Dark Navy Cuffed Trousers with smooth Pelvis/Thigh blend (no flat crotch shelf!) + Ankle + Sock + Converse
    pelvis = add_ellipsoid(
        "Pelvis", (0.205, 0.112, 0.132), (0.0, 1.010, 0.0), m["trousers"], seg=22, ring=14
    )
    assign_box_uvs(pelvis)
    body_parts.append((pelvis, "Body"))

    for side in (-1, 1):
        suffix = "R" if side == -1 else "L"
        lx = side * 0.135

        # Thigh tops shift gently inward (x=+-0.118) with fuller rx=0.100 so inner thighs meet cleanly in crotch!
        leg_rings = [
            (0.070, 0.070, 0.172, 0.0, lx),
            (0.072, 0.072, 0.240, 0.0, lx),
            (0.078, 0.080, 0.380, 0.0, lx),
            (0.083, 0.085, 0.490, 0.0, lx),
            (0.084, 0.086, 0.520, 0.0, lx),
            (0.085, 0.087, 0.550, 0.0, lx),
            (0.086, 0.088, 0.580, 0.0, lx),
            (0.088, 0.090, 0.610, 0.0, side * 0.133),
            (0.096, 0.098, 0.780, 0.0, side * 0.126),
            (0.104, 0.106, 0.945, 0.0, side * 0.118),
            (0.098, 0.102, 1.045, 0.0, side * 0.112),
        ]
        leg_mesh = create_lathe_mesh(
            f"TrouserLeg_{suffix}",
            leg_rings,
            segments=20,
            mat=m["trousers"],
            cap_bottom=True,
            cap_top=True,
            subsurf=1,
        )
        leg_mesh = convert_and_apply_modifiers(leg_mesh)
        assign_box_uvs(leg_mesh)
        body_parts.append((leg_mesh, f"Leg{suffix}"))

        cuff_rings = [
            (0.066, 0.066, 0.168, 0.0),
            (0.076, 0.076, 0.172, 0.0),
            (0.078, 0.078, 0.186, 0.0),
            (0.075, 0.075, 0.200, 0.0),
            (0.066, 0.066, 0.202, 0.0),
        ]
        cuff = create_lathe_mesh(
            f"AnkleCuff_{suffix}",
            cuff_rings,
            segments=20,
            mat=m["trousers"],
            loc_three=(lx, 0.0, 0.0),
            cap_bottom=False,
            cap_top=False,
            subsurf=1,
        )
        cuff = convert_and_apply_modifiers(cuff)
        assign_box_uvs(cuff)
        body_parts.append((cuff, f"Shin{suffix}"))

        ankle_rings = [
            (0.032, 0.034, 0.125, -0.024),
            (0.040, 0.042, 0.178, -0.006),
        ]
        ankle = create_lathe_mesh(
            f"Ankle_{suffix}",
            ankle_rings,
            segments=18,
            mat=m["skin"],
            loc_three=(lx, 0.0, 0.0),
            cap_bottom=True,
            cap_top=True,
            subsurf=1,
        )
        ankle = convert_and_apply_modifiers(ankle)
        assign_safe_skin_uvs(ankle)
        body_parts.append((ankle, f"Shin{suffix}"))

        sock_rings = [
            (0.034, 0.035, 0.088, -0.028),
            (0.035, 0.035, 0.114, -0.028),
            (0.034, 0.034, 0.127, -0.028),
        ]
        sock = create_lathe_mesh(
            f"Sock_{suffix}",
            sock_rings,
            segments=18,
            mat=m["rubber"],
            loc_three=(lx, 0.0, 0.0),
            cap_bottom=True,
            cap_top=True,
            subsurf=1,
        )
        sock = convert_and_apply_modifiers(sock)
        assign_box_uvs(sock)
        body_parts.append((sock, f"Shin{suffix}"))

        for s_part in build_shoe(side, m):
            body_parts.append((s_part, f"Shin{suffix}"))

    return body_parts


def rig_and_skin(head_parts, brain_empty, body_parts):
    """Build exact 10-bone Armature MurguyRig, bone-parent Head/HandContact/Brain nodes, skin MurguyBody."""
    arm_data = bpy.data.armatures.new("MurguyRig")
    rig = bpy.data.objects.new("MurguyRig", arm_data)
    bpy.context.collection.objects.link(rig)

    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")

    edit_bones = arm_data.edit_bones
    for name in PIVOTS:
        head_t, tail_t = BONE_COORDS_THREE[name]
        eb = edit_bones.new(name)
        eb.head = Vector(t2b(head_t))
        eb.tail = Vector(t2b(tail_t))
        eb.roll = 0.0
        eb.use_connect = False
        parent_name = BONE_PARENT[name]
        if parent_name:
            eb.parent = edit_bones[parent_name]

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    hand_contact_r = make_empty("HandContactR", (-0.27, 0.94, 0.01))
    hand_contact_l = make_empty("HandContactL", (0.27, 0.94, 0.01))
    bpy.context.view_layer.update()

    for obj, bone_name in [
        (brain_empty, "Head"),
        (hand_contact_r, "ForearmR"),
        (hand_contact_l, "ForearmL"),
        *[(p, "Head") for p in head_parts],
    ]:
        mw = obj.matrix_world.copy()
        obj.parent = rig
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        obj.matrix_world = mw

    bpy.context.view_layer.update()

    skinned_objs = [o for o, _ in body_parts]
    owner_map = {o: owner for o, owner in body_parts}

    for o in skinned_objs:
        mw = o.matrix_world.copy()
        o.parent = None
        o.data.transform(mw)
        o.matrix_world = Matrix.Identity(4)

    def get_vg(obj, name):
        return obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)

    def smoothstep(s):
        s = max(0.0, min(1.0, s))
        return s * s * (3.0 - 2.0 * s)

    for o in skinned_objs:
        base_owner = owner_map[o]
        vg_base = get_vg(o, base_owner)
        vg_base.add([v.index for v in o.data.vertices], 1.0, "REPLACE")

        # 1. Neck-to-Head blend (`Body` <-> `Head`, y in [1.73, 1.86])
        if o.name == "Neck":
            vg_head = get_vg(o, "Head")
            for v in o.data.vertices:
                _, yt, _ = b2t(v.co)
                w_head = smoothstep((yt - 1.73) / 0.13)
                if w_head > 0.0:
                    vg_head.add([v.index], w_head, "REPLACE")
                    vg_base.add([v.index], 1.0 - w_head, "REPLACE")

        # 2. Seamless Torso/Sleeve shoulder blend (`Body` <-> `ArmR` / `ArmL`)
        if o.name == "Torso":
            vg_arm_r = get_vg(o, "ArmR")
            vg_arm_l = get_vg(o, "ArmL")
            for v in o.data.vertices:
                xt, yt, _ = b2t(v.co)
                if yt > 1.43 and abs(xt) > 0.195:
                    w_arm = smoothstep((abs(xt) - 0.195) / 0.085) * smoothstep((yt - 1.43) / 0.10)
                    if w_arm > 0.001:
                        vg_arm = vg_arm_r if xt < 0 else vg_arm_l
                        vg_arm.add([v.index], w_arm, "REPLACE")
                        vg_base.add([v.index], 1.0 - w_arm, "REPLACE")

        if o.name.startswith("ArmSkin_"):
            side = -1 if o.name.endswith("R") else 1
            suffix = o.name[-1]
            vg_body = get_vg(o, "Body")
            vg_fore = get_vg(o, f"Forearm{suffix}")
            for v in o.data.vertices:
                xt, yt, _ = b2t(v.co)
                if yt > 1.54 and xt * side < 0.285:
                    w_arm = 0.50 + 0.50 * smoothstep((xt * side - 0.220) / 0.065)
                    vg_base.add([v.index], w_arm, "REPLACE")
                    vg_body.add([v.index], 1.0 - w_arm, "REPLACE")
                elif yt < 1.36:
                    # 3. Elbow blend (`Arm` <-> `Forearm`, y in [1.24, 1.36])
                    w_fore = smoothstep((1.36 - yt) / 0.12)
                    if w_fore > 0.0:
                        vg_fore.add([v.index], w_fore, "REPLACE")
                        vg_base.add([v.index], 1.0 - w_fore, "REPLACE")

        # 4. Hip blend (`Body` <-> `LegR` / `LegL`)
        if o.name == "Pelvis":
            vg_leg_r = get_vg(o, "LegR")
            vg_leg_l = get_vg(o, "LegL")
            for v in o.data.vertices:
                xt, yt, _ = b2t(v.co)
                w_leg = smoothstep((1.07 - yt) / 0.12) * smoothstep((abs(xt) - 0.015) / 0.075)
                if w_leg > 0.001:
                    vg_leg = vg_leg_r if xt < 0 else vg_leg_l
                    vg_leg.add([v.index], w_leg, "REPLACE")
                    vg_base.add([v.index], 1.0 - w_leg, "REPLACE")

        if o.name.startswith("TrouserLeg_"):
            suffix = o.name[-1]
            vg_body = get_vg(o, "Body")
            vg_shin = get_vg(o, f"Shin{suffix}")
            for v in o.data.vertices:
                _, yt, _ = b2t(v.co)
                if yt > 0.94:
                    w_leg = smoothstep((1.08 - yt) / 0.14)
                    vg_base.add([v.index], w_leg, "REPLACE")
                    vg_body.add([v.index], 1.0 - w_leg, "REPLACE")
                elif yt < 0.61:
                    w_shin = smoothstep((0.61 - yt) / 0.12)
                    vg_shin.add([v.index], w_shin, "REPLACE")
                    vg_base.add([v.index], 1.0 - w_shin, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    for o in skinned_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = skinned_objs[0]
    bpy.ops.object.join()
    body_mesh = bpy.context.active_object
    body_mesh.name = "MurguyBody"
    body_mesh.data.name = "MurguyBody"

    for v in body_mesh.data.vertices:
        total = sum(g.weight for g in v.groups)
        if total <= 1e-8:
            get_vg(body_mesh, "Body").add([v.index], 1.0, "REPLACE")
        else:
            for g in v.groups:
                g.weight /= total

    mod = body_mesh.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    body_mesh.parent = rig

    bpy.context.view_layer.update()

    bad_weight_sum = sum(
        1
        for v in body_mesh.data.vertices
        if not (0.999 <= sum(g.weight for g in v.groups) <= 1.001)
    )
    tri_count = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    all_ys = []
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.name.startswith("Brain"):
            mw = o.matrix_world
            for v in o.data.vertices:
                all_ys.append(b2t(mw @ v.co)[1])

    report = {
        "bones": len(rig.data.bones),
        "bone_names": [b.name for b in rig.data.bones],
        "body_vertex_groups": len(body_mesh.vertex_groups),
        "bad_weight_sum": bad_weight_sum,
        "total_polygons": tri_count,
        "min_y": round(min(all_ys), 5),
        "max_y": round(max(all_ys), 5),
        "height": round(max(all_ys) - min(all_ys), 5),
        "brain_parent_bone": brain_empty.parent_bone,
        "hand_contact_r_world": [round(c, 4) for c in b2t(hand_contact_r.matrix_world.translation)],
        "hand_contact_l_world": [round(c, 4) for c in b2t(hand_contact_l.matrix_world.translation)],
    }
    print("RIG_REPORT:", json.dumps(report))
    return rig, report


def export_character_glb():
    os.makedirs(os.path.dirname(OUT_PUBLIC_GLB), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=OUT_PUBLIC_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_normals=True,
        export_texcoords=True,
        export_skins=True,
        export_animations=False,
    )
    size_bytes = os.path.getsize(OUT_PUBLIC_GLB)
    print(f"EXPORTED {OUT_PUBLIC_GLB}: {size_bytes} bytes ({size_bytes / 1048576:.2f} MB)")
    if os.path.isdir(OUT_FIGCRAFT_DIR):
        shutil.copy2(OUT_PUBLIC_GLB, OUT_FIGCRAFT_GLB)
        print(f"COPIED TO {OUT_FIGCRAFT_GLB}")
    return size_bytes


def render_previews(out_dir, rig):
    """Render Cycles studio previews from front, 3/4, back, and close-up face & shoes."""
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 1200
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"

    brain = bpy.data.objects.get("Brain")
    if brain:
        for ch in brain.children:
            ch.hide_render = True

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.88, 0.90, 0.94, 1.0)
    bg.inputs["Strength"].default_value = 0.55

    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0, 0, -0.001))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    floor_mat = make_mat("StudioFloorMat", "#E5E9F0", roughness=0.78)
    floor.data.materials.append(floor_mat)

    def add_area_light(name, loc_t, energy, size, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = t2b(loc_t)
        direction = Vector(t2b((0.0, 1.3, 0.0))) - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    add_area_light("KeyLight", (-2.6, 3.8, 3.8), 240.0, 2.5, (1.0, 0.97, 0.94))
    add_area_light("FillLight", (3.2, 2.4, 3.2), 120.0, 3.2, (0.90, 0.94, 1.0))
    add_area_light("RimLight", (0.2, 3.2, -3.5), 170.0, 2.0, (0.92, 0.96, 1.0))

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 58.0
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    def shoot(filename, cam_loc_t, target_t, lens=58.0, res=(960, 1200)):
        cam_data.lens = lens
        scene.render.resolution_x = res[0]
        scene.render.resolution_y = res[1]
        cam_obj.location = Vector(t2b(cam_loc_t))
        direction = Vector(t2b(target_t)) - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(out_dir, filename)
        bpy.ops.render.render(write_still=True)

    shoot("char_front.png", (0.0, 1.32, 4.9), (0.0, 1.28, 0.0), lens=55.0)
    shoot("char_threequarter.png", (2.6, 1.55, 4.2), (0.0, 1.26, 0.0), lens=55.0)
    shoot("char_back.png", (0.85, 1.65, -4.4), (0.0, 1.32, 0.0), lens=55.0)

    face_tmp = os.path.join(out_dir, "_face_close.png")
    shoes_tmp = os.path.join(out_dir, "_shoes_close.png")
    shoot("_face_close.png", (0.35, 2.20, 1.45), (0.0, 2.15, 0.03), lens=72.0, res=(720, 800))
    shoot("_shoes_close.png", (0.48, 0.34, 1.08), (0.0, 0.09, 0.06), lens=65.0, res=(720, 800))

    img_a = bpy.data.images.load(face_tmp)
    img_b = bpy.data.images.load(shoes_tmp)
    w_a, h_a = img_a.size
    w_b, h_b = img_b.size
    arr_a = np.array(img_a.pixels[:], dtype=np.float32).reshape(h_a, w_a, 4)
    arr_b = np.array(img_b.pixels[:], dtype=np.float32).reshape(h_b, w_b, 4)
    combined = np.concatenate([arr_a, arr_b], axis=1)
    out_img = bpy.data.images.new("CloseupCombined", width=w_a + w_b, height=h_a, alpha=True)
    out_img.colorspace_settings.name = "sRGB"
    out_img.pixels.foreach_set(combined.ravel())
    out_img.filepath_raw = os.path.join(out_dir, "char_closeup_face_shoes.png")
    out_img.file_format = "PNG"
    out_img.save()
    os.remove(face_tmp)
    os.remove(shoes_tmp)
    print(f"RENDERED PREVIEWS TO {out_dir}")


def inspect_glb_json(glb_path):
    with open(glb_path, "rb") as f:
        _, _, length = struct.unpack("<III", f.read(12))
        chunk_len, _ = struct.unpack("<II", f.read(8))
        gltf = json.loads(f.read(chunk_len).decode("utf-8"))
    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])
    total_tris = 0
    accessors = gltf.get("accessors", [])
    mesh_tris = {}
    for m in meshes:
        t = 0
        for p in m.get("primitives", []):
            idx_acc = p.get("indices")
            if idx_acc is not None:
                t += accessors[idx_acc]["count"] // 3
        total_tris += t
        mesh_tris[m.get("name")] = t
    print(f"GLB CHECK: bytes={length} ({length/1048576:.2f} MB), tris={total_tris}, materials={[m.get('name') for m in gltf.get('materials', [])]}")
    print("  top meshes by tris:", sorted(mesh_tris.items(), key=lambda kv: -kv[1])[:8])
    for i, n in enumerate(nodes):
        if n.get("name") in (
            "MurguyRig", "Body", "Head", "Brain", "EyeR", "EyeL",
            "HandContactR", "HandContactL", "MurguyBody",
            "ArmR", "ForearmR", "ArmL", "ForearmL", "LegR", "ShinR", "LegL", "ShinL",
            "Hair", "GlassesFrame", "GlassesLens", "HeadMesh",
        ):
            m_idx = n.get("mesh")
            prims = len(meshes[m_idx]["primitives"]) if m_idx is not None else 0
            print(f"  node[{i}] {n.get('name')}: mesh={m_idx}(prims={prims}) skin={n.get('skin')} trans={n.get('translation')} rot={n.get('rotation')} children={[nodes[c].get('name') for c in n.get('children', [])]}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--render-dir", default="", help="Optional output dir for Cycles preview PNGs")
    args = parser.parse_args(argv)

    clear_scene()
    with tempfile.TemporaryDirectory() as tmp_dir:
        m = build_palette(tmp_dir)
        head_parts, brain_empty, _ = build_head_and_face(m)
        body_parts = build_body_and_limbs(m)
        rig, report = rig_and_skin(head_parts, brain_empty, body_parts)
        export_character_glb()
        inspect_glb_json(OUT_PUBLIC_GLB)
        if args.render_dir:
            render_previews(args.render_dir, rig)


if __name__ == "__main__":
    main()
