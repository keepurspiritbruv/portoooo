"""Build the Hero isometric studio workspace in Blender 4.2 and export GLB + Cycles previews.

Coordinate contract:
  Three.js studio space: +X right, +Y up, +Z front
  Blender space:         +X right, +Y back (-Z_threejs), +Z up (+Y_threejs)
  t2b((x, y, z)) = (x, -z, y)
  glTF export uses export_yup=True to map cleanly back to Three.js studio space.
"""

from __future__ import annotations

import math
import os
import random
from typing import Iterable

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

REPO_ROOT = "/mnt/d/pribadi/Portofolio 2/portofolioku"
OUT_GLB_MAIN = os.path.join(REPO_ROOT, "public", "models", "murguy-hero-room.glb")
OUT_GLB_MIRROR_DIR = "/mnt/d/Figcraft/MurguyDesign/3d"
OUT_GLB_MIRROR = os.path.join(OUT_GLB_MIRROR_DIR, "murguy-hero-room.glb")
SCRATCH_DIR = (
    "/home/asus/.t3/userdata/providers/antigravity/"
    "ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/"
    "antigravity-acp/brain/d947777e-826e-49ca-85fe-9ebfd6531cf6/scratch"
)


def t2b(p: tuple[float, float, float]) -> tuple[float, float, float]:
    """Convert Three.js (x, y, z) to Blender (x, -z, y)."""
    x, y, z = p
    return (x, -z, y)


def t2b_vec(p: tuple[float, float, float]) -> Vector:
    return Vector(t2b(p))


def srgb_to_linear_channel(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hex_str: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    s = hex_str.lstrip("#")
    r = int(s[0:2], 16) / 255.0
    g = int(s[2:4], 16) / 255.0
    b = int(s[4:6], 16) / 255.0
    return (
        srgb_to_linear_channel(r),
        srgb_to_linear_channel(g),
        srgb_to_linear_channel(b),
        alpha,
    )


def hex_to_srgb_u8(hex_str: str) -> tuple[int, int, int]:
    s = hex_str.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def pack_numpy_rgba_image(name: str, rgba_u8_topdown: np.ndarray) -> bpy.types.Image:
    """Create a Blender Image from top-down uint8 (H, W, 4) array and pack as PNG."""
    h, w, _ = rgba_u8_topdown.shape
    # Blender expects bottom-up float32 [0, 1] linear/sRGB pixels via foreach_set
    flipped = np.flipud(rgba_u8_topdown).astype(np.float32) / 255.0
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True)
    img.colorspace_settings.name = "sRGB"
    img.pixels.foreach_set(np.ascontiguousarray(flipped).ravel())
    img.pack()
    return img


# ---------------------------------------------------------------------------
# Procedural Texture Generators (UI Dashboard, VS Code, Cork, Snake Leaf)
# ---------------------------------------------------------------------------

def _draw_rounded_rect(
    canvas: np.ndarray,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    color_rgb: tuple[int, int, int],
    alpha: float = 1.0,
) -> None:
    h, w, _ = canvas.shape
    ix0 = max(0, int(math.floor(x0 - 2)))
    iy0 = max(0, int(math.floor(y0 - 2)))
    ix1 = min(w, int(math.ceil(x1 + 2)))
    iy1 = min(h, int(math.ceil(y1 + 2)))
    if ix1 <= ix0 or iy1 <= iy0:
        return

    yy, xx = np.mgrid[iy0:iy1, ix0:ix1].astype(np.float32)
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    hx = max(0.0, 0.5 * (x1 - x0) - radius)
    hy = max(0.0, 0.5 * (y1 - y0) - radius)
    qx = np.abs(xx + 0.5 - cx) - hx
    qy = np.abs(yy + 0.5 - cy) - hy
    dist = np.sqrt(np.maximum(qx, 0.0) ** 2 + np.maximum(qy, 0.0) ** 2) + np.minimum(np.maximum(qx, qy), 0.0) - radius
    cov = np.clip(0.5 - dist, 0.0, 1.0) * alpha

    sub = canvas[iy0:iy1, ix0:ix1]
    col = np.array(color_rgb, dtype=np.float32)
    sub[:, :, :3] = sub[:, :, :3] * (1.0 - cov[:, :, None]) + col[None, None, :] * cov[:, :, None]


def _draw_circle(
    canvas: np.ndarray,
    cx: float,
    cy: float,
    r: float,
    color_rgb: tuple[int, int, int],
    alpha: float = 1.0,
) -> None:
    _draw_rounded_rect(canvas, cx - r, cy - r, cx + r, cy + r, r, color_rgb, alpha)


def generate_dashboard_texture() -> bpy.types.Image:
    """1024x640 white/cobalt UI dashboard matching reference image."""
    w, h = 1024, 640
    canvas = np.zeros((h, w, 4), dtype=np.float32)
    canvas[:, :, :3] = hex_to_srgb_u8("#F4F7FC")
    canvas[:, :, 3] = 255.0

    cobalt = hex_to_srgb_u8("#244382")
    cobalt_mid = hex_to_srgb_u8("#35589E")
    cobalt_soft = hex_to_srgb_u8("#6586C4")
    sky = hex_to_srgb_u8("#6D9EE8")
    card_bg = hex_to_srgb_u8("#FFFFFF")
    card_muted = hex_to_srgb_u8("#DCE5F5")
    card_border = hex_to_srgb_u8("#CEDAF0")
    ink_dark = hex_to_srgb_u8("#22345C")
    ink_light = hex_to_srgb_u8("#B0C0DD")
    header_bg = hex_to_srgb_u8("#E4ECF9")

    # Top browser/window chrome bar
    _draw_rounded_rect(canvas, 0, 0, w, 46, 0, header_bg)
    _draw_circle(canvas, 34, 23, 8, (238, 106, 95))
    _draw_circle(canvas, 60, 23, 8, (245, 189, 79))
    _draw_circle(canvas, 86, 23, 8, (98, 196, 84))
    _draw_rounded_rect(canvas, 130, 13, 410, 33, 8, (255, 255, 255))

    # Left cobalt sidebar
    _draw_rounded_rect(canvas, 0, 46, 224, h, 0, cobalt)
    # Brand emblem + active pill
    _draw_rounded_rect(canvas, 28, 78, 60, 110, 8, (255, 255, 255))
    _draw_rounded_rect(canvas, 74, 86, 178, 102, 6, (214, 228, 252))
    # Search / active nav pill
    _draw_rounded_rect(canvas, 24, 132, 198, 176, 10, cobalt_mid)
    _draw_circle(canvas, 48, 154, 9, (255, 255, 255))
    _draw_rounded_rect(canvas, 68, 148, 168, 160, 5, (236, 243, 255))
    # Sidebar nav items
    for i, bw in enumerate([92, 106, 84, 98, 76]):
        ny = 212 + i * 52
        _draw_circle(canvas, 46, ny, 8, cobalt_soft)
        _draw_rounded_rect(canvas, 68, ny - 6, 68 + bw, ny + 6, 5, cobalt_soft)

    # Top row: 3 metric/feature cards (Cobalt, Soft, Cobalt) matching Image 3
    cards = [
        (256, 78, 486, 258, cobalt, True),
        (508, 78, 738, 258, card_muted, False),
        (760, 78, 990, 258, cobalt, True),
    ]
    for x0, y0, x1, y1, bg, is_dark in cards:
        _draw_rounded_rect(canvas, x0 + 2, y0 + 4, x1 + 2, y1 + 4, 18, card_border, 0.55)
        _draw_rounded_rect(canvas, x0, y0, x1, y1, 18, bg)
        badge_col = (255, 255, 255) if is_dark else cobalt
        line_hi = (255, 255, 255) if is_dark else ink_dark
        line_lo = cobalt_soft if is_dark else (178, 194, 222)
        _draw_rounded_rect(canvas, x0 + 24, y0 + 24, x0 + 62, y0 + 62, 10, badge_col)
        _draw_circle(canvas, x1 - 36, y0 + 42, 11, line_lo)
        _draw_rounded_rect(canvas, x0 + 24, y0 + 88, x1 - 48, y0 + 104, 6, line_hi)
        _draw_rounded_rect(canvas, x0 + 24, y0 + 118, x1 - 86, y0 + 130, 5, line_lo)
        _draw_rounded_rect(canvas, x0 + 24, y0 + 144, x0 + 104, y0 + 156, 5, line_lo)

    # Bottom-left card: UI list / activity items
    _draw_rounded_rect(canvas, 256, 286, 608, 602, 18, card_border, 0.55)
    _draw_rounded_rect(canvas, 254, 282, 606, 598, 18, card_bg)
    _draw_rounded_rect(canvas, 282, 308, 430, 324, 6, ink_dark)
    _draw_rounded_rect(canvas, 530, 308, 580, 324, 6, card_muted)
    for row in range(3):
        ry = 356 + row * 76
        _draw_rounded_rect(canvas, 280, ry, 580, ry + 60, 12, hex_to_srgb_u8("#F5F8FD"))
        _draw_rounded_rect(canvas, 296, ry + 14, 328, ry + 46, 8, cobalt if row != 1 else sky)
        _draw_rounded_rect(canvas, 344, ry + 18, 480 - row * 24, ry + 29, 4, ink_dark)
        _draw_rounded_rect(canvas, 344, ry + 36, 440, ry + 45, 4, ink_light)
        _draw_rounded_rect(canvas, 526, ry + 22, 564, ry + 38, 6, card_muted)

    # Bottom-right card: crisp cobalt/sky bar chart
    _draw_rounded_rect(canvas, 632, 286, 992, 602, 18, card_border, 0.55)
    _draw_rounded_rect(canvas, 630, 282, 990, 598, 18, card_bg)
    _draw_rounded_rect(canvas, 658, 308, 804, 324, 6, ink_dark)
    _draw_rounded_rect(canvas, 898, 306, 962, 328, 9, card_muted)
    # Horizontal subtle grid lines
    for g in range(4):
        gy = 362 + g * 48
        _draw_rounded_rect(canvas, 658, gy, 962, gy + 2, 1, hex_to_srgb_u8("#E8EEF8"))
    # Bar chart columns
    bar_heights = [110, 165, 92, 198, 142, 178, 125]
    for idx, bh in enumerate(bar_heights):
        bx0 = 668 + idx * 42
        bx1 = bx0 + 26
        by1 = 556
        by0 = by1 - bh
        bcol = cobalt if idx in (1, 3, 5) else sky
        _draw_rounded_rect(canvas, bx0, by0, bx1, by1, 6, bcol)
        _draw_rounded_rect(canvas, bx0 + 3, 568, bx1 - 3, 576, 3, ink_light)

    return pack_numpy_rgba_image("Monitor_Dashboard_UI.png", np.clip(canvas, 0, 255).astype(np.uint8))


def generate_vscode_texture() -> bpy.types.Image:
    """1024x640 dark navy VS Code editor texture matching reference image."""
    w, h = 1024, 640
    canvas = np.zeros((h, w, 4), dtype=np.float32)
    bg_editor = hex_to_srgb_u8("#0E1D40")
    bg_sidebar = hex_to_srgb_u8("#182F62")
    bg_topbar = hex_to_srgb_u8("#132650")
    bg_active = hex_to_srgb_u8("#2B4D96")
    bg_status = hex_to_srgb_u8("#264584")
    c_white = hex_to_srgb_u8("#EEF4FF")
    c_sky = hex_to_srgb_u8("#6BA8FF")
    c_cyan = hex_to_srgb_u8("#62D4EA")
    c_muted = hex_to_srgb_u8("#4968A4")
    c_warm = hex_to_srgb_u8("#F2C96B")
    c_pink = hex_to_srgb_u8("#E78FA8")

    canvas[:, :, :3] = bg_editor
    canvas[:, :, 3] = 255.0

    # Top title bar & tabs
    _draw_rounded_rect(canvas, 0, 0, w, 44, 0, bg_topbar)
    _draw_circle(canvas, 30, 22, 7, (238, 106, 95))
    _draw_circle(canvas, 54, 22, 7, (245, 189, 79))
    _draw_circle(canvas, 78, 22, 7, (98, 196, 84))
    _draw_rounded_rect(canvas, 250, 8, 396, 44, 8, bg_editor)
    _draw_rounded_rect(canvas, 272, 22, 372, 31, 4, c_white)
    _draw_rounded_rect(canvas, 404, 12, 540, 44, 8, bg_sidebar)
    _draw_rounded_rect(canvas, 424, 23, 518, 31, 4, c_muted)

    # Left explorer sidebar
    _draw_rounded_rect(canvas, 0, 44, 246, h - 32, 0, bg_sidebar)
    _draw_rounded_rect(canvas, 22, 68, 124, 80, 5, c_muted)
    tree_rows = [
        (0, 118, c_white, False),
        (1, 134, c_sky, True),
        (2, 108, c_white, False),
        (2, 92, c_muted, False),
        (1, 126, c_white, False),
        (2, 110, c_cyan, False),
        (2, 84, c_muted, False),
        (1, 104, c_muted, False),
        (0, 112, c_white, False),
        (1, 96, c_muted, False),
    ]
    for idx, (indent, length, col, active) in enumerate(tree_rows):
        ry = 104 + idx * 40
        if active:
            _draw_rounded_rect(canvas, 8, ry - 10, 238, ry + 22, 6, bg_active)
        x0 = 26 + indent * 22
        _draw_rounded_rect(canvas, x0, ry, x0 + length, ry + 11, 5, col)

    # Gutter line numbers
    for ln in range(18):
        ly = 74 + ln * 28
        _draw_rounded_rect(canvas, 272, ly, 290, ly + 10, 4, c_muted)

    # Crisp syntax-colored code blocks matching Image 3 visual rhythm
    code_lines: list[tuple[int, list[tuple[int, tuple[int, int, int]]]]] = [
        (0, [(68, c_sky), (124, c_white), (54, c_muted)]),
        (1, [(84, c_cyan), (156, c_white), (76, c_warm)]),
        (2, [(130, c_white), (190, c_sky)]),
        (2, [(96, c_muted), (144, c_white), (82, c_pink)]),
        (1, [(56, c_sky)]),
        (0, []),
        (0, [(92, c_sky), (168, c_white), (94, c_cyan)]),
        (1, [(110, c_white), (196, c_white), (78, c_warm)]),
        (2, [(78, c_pink), (148, c_sky), (118, c_white)]),
        (3, [(164, c_white), (94, c_cyan)]),
        (3, [(126, c_sky), (176, c_muted)]),
        (2, [(68, c_white)]),
        (1, [(92, c_muted)]),
        (0, [(44, c_sky)]),
        (0, []),
        (0, [(86, c_cyan), (142, c_white), (108, c_sky)]),
        (1, [(128, c_white), (186, c_muted), (66, c_warm)]),
        (1, [(64, c_sky), (104, c_white)]),
    ]
    for row_idx, (indent, tokens) in enumerate(code_lines):
        if not tokens:
            continue
        ly = 72 + row_idx * 28
        cx = 322 + indent * 34
        for tok_w, col in tokens:
            _draw_rounded_rect(canvas, cx, ly, min(cx + tok_w, w - 34), ly + 12, 5, col)
            cx += tok_w + 14

    # Bottom status / terminal strip
    _draw_rounded_rect(canvas, 0, h - 32, w, h, 0, bg_status)
    _draw_rounded_rect(canvas, 22, h - 22, 118, h - 10, 4, c_white)
    _draw_rounded_rect(canvas, 140, h - 22, 232, h - 10, 4, c_sky)
    _draw_rounded_rect(canvas, 860, h - 22, 986, h - 10, 4, c_white)

    return pack_numpy_rgba_image("Monitor_VSCode_UI.png", np.clip(canvas, 0, 255).astype(np.uint8))


def generate_cork_texture() -> bpy.types.Image:
    """512x512 warm speckled light-oak corkboard texture."""
    w, h = 512, 512
    rng = np.random.default_rng(42)
    base = np.zeros((h, w, 4), dtype=np.float32)
    base[:, :, 0] = 195.0
    base[:, :, 1] = 151.0
    base[:, :, 2] = 108.0
    base[:, :, 3] = 255.0

    # Multi-scale organic cork grain
    coarse = rng.normal(0.0, 1.0, (128, 128)).repeat(4, axis=0).repeat(4, axis=1)
    med = rng.normal(0.0, 1.0, (256, 256)).repeat(2, axis=0).repeat(2, axis=1)
    fine = rng.normal(0.0, 1.0, (h, w))
    speck = 0.45 * coarse + 0.35 * med + 0.20 * fine

    # Dark pores & warm highlights
    pores = rng.random((h, w)) < 0.045
    base[:, :, 0] += speck * 14.0 - pores * 28.0
    base[:, :, 1] += speck * 12.0 - pores * 25.0
    base[:, :, 2] += speck * 10.0 - pores * 20.0

    return pack_numpy_rgba_image("Corkboard_Texture.png", np.clip(base, 0, 255).astype(np.uint8))


def generate_snake_leaf_texture() -> bpy.types.Image:
    """256x512 variegated tiger-striped snake plant texture with pale green edges."""
    w, h = 256, 512
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / float(w - 1)  # 0..1 across width
    v = 1.0 - (yy / float(h - 1))  # 0 at base, 1 at tip

    dark_green = np.array(hex_to_srgb_u8("#214D24"), dtype=np.float32)
    mid_green = np.array(hex_to_srgb_u8("#629B4D"), dtype=np.float32)
    edge_green = np.array(hex_to_srgb_u8("#93C170"), dtype=np.float32)

    # Organic wavy horizontal tiger bands
    wave = (
        0.032 * np.sin(u * 15.0 + v * 12.0)
        + 0.018 * np.cos(u * 29.0 - v * 7.0)
        + 0.008 * np.sin(u * 55.0 + v * 22.0)
    )
    band_phase = np.sin((v + wave) * math.pi * 17.0) + 0.35 * np.sin((v * 1.7 - wave) * math.pi * 11.0)
    stripe_t = np.clip(0.5 + 0.75 * band_phase, 0.0, 1.0)

    # Subtle vertical fiber striations inside leaf
    fiber = 0.5 + 0.5 * np.sin(u * math.pi * 46.0)
    interior = dark_green[None, None, :] * (1.0 - stripe_t[:, :, None]) + mid_green[None, None, :] * stripe_t[:, :, None]
    interior += (fiber[:, :, None] - 0.5) * 8.0

    # Pale sage-yellow-green border along left/right leaf edges
    edge_dist = np.minimum(u, 1.0 - u)
    edge_mask = np.clip((0.12 - edge_dist) / 0.05, 0.0, 1.0)
    # Darken slightly near soil base (v < 0.08)
    base_shade = np.clip(0.75 + 0.25 * (v / 0.12), 0.75, 1.0)[:, :, None]

    rgb = interior * (1.0 - edge_mask[:, :, None]) + edge_green[None, None, :] * edge_mask[:, :, None]
    rgb *= base_shade

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = 255
    return pack_numpy_rgba_image("SnakePlant_Leaf_Stripe.png", rgba)


# ---------------------------------------------------------------------------
# Material & Mesh Helpers
# ---------------------------------------------------------------------------

def make_material(
    name: str,
    color_hex: str,
    roughness: float = 0.70,
    metalness: float = 0.0,
    specular: float = 0.5,
    image: bpy.types.Image | None = None,
    emission_image: bpy.types.Image | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    assert bsdf is not None
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba(color_hex)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metalness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular

    if image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.extension = "CLIP" if ("Screen" in name or "Plant" in name) else "REPEAT"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if emission_image is not None and emission_strength > 0.0:
        etex = nt.nodes.new("ShaderNodeTexImage")
        etex.image = emission_image
        etex.extension = "CLIP"
        nt.links.new(etex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


def set_box_uvs(obj: bpy.types.Object, scale: float = 1.0) -> None:
    """Assign clean deterministic box-projected UVs in mesh local space."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co * scale
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x, co.y)
            elif ax >= ay and ax >= az:
                loop[uv_layer].uv = (co.y, co.z)
            else:
                loop[uv_layer].uv = (co.x, co.z)
    bm.to_mesh(mesh)
    bm.free()


def finish_mesh(
    obj: bpy.types.Object,
    bevel_width: float = 0.0,
    segments: int = 3,
    weighted_normals: bool = True,
    box_uv_scale: float | None = 1.0,
) -> bpy.types.Object:
    """Apply bevel + smooth normals cleanly in Blender 4.2."""
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    for poly in obj.data.polygons:
        poly.use_smooth = True

    if bevel_width > 0.0:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel_width
        bev.segments = segments
        bev.limit_method = "ANGLE"
        bev.angle_limit = math.radians(32.0)
        bev.use_clamp_overlap = True
        bev.harden_normals = weighted_normals

    if weighted_normals:
        wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
        wn.mode = "FACE_AREA"
        wn.weight = 50
        wn.keep_sharp = True
        wn.use_face_influence = True

    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)

    if box_uv_scale is not None:
        set_box_uvs(obj, scale=box_uv_scale)

    obj.select_set(False)
    return obj


def create_mesh_object(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material, parent: bpy.types.Object | None = None) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def make_box(
    name: str,
    size_t: tuple[float, float, float],
    pos_t: tuple[float, float, float],
    mat: bpy.types.Material,
    bevel: float = 0.015,
    segments: int = 3,
    parent: bpy.types.Object | None = None,
    box_uv_scale: float | None = 1.0,
) -> bpy.types.Object:
    """Create a box using Three.js size/center coordinates."""
    sx, sy, sz = size_t
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sz, sy), verts=bm.verts)
    obj = create_mesh_object(name, bm, mat, parent=parent)
    obj.location = t2b_vec(pos_t)
    return finish_mesh(obj, bevel_width=bevel, segments=segments, box_uv_scale=box_uv_scale)


def make_rounded_plate(
    name: str,
    size_t: tuple[float, float, float],
    pos_t: tuple[float, float, float],
    corner_radius: float,
    mat: bpy.types.Material,
    bevel: float = 0.004,
    segments: int = 2,
    arc_steps: int = 8,
    box_uv_scale: float | None = 1.0,
) -> bpy.types.Object:
    """Create a horizontal XZ rounded-corner slab in Three.js space."""
    sx, sy, sz = size_t
    hx, hz = sx * 0.5, sz * 0.5
    r = min(corner_radius, hx * 0.9, hz * 0.9)
    pts: list[tuple[float, float]] = []
    corners = [
        (hx - r, hz - r, 0.0, math.pi * 0.5),
        (-hx + r, hz - r, math.pi * 0.5, math.pi),
        (-hx + r, -hz + r, math.pi, math.pi * 1.5),
        (hx - r, -hz + r, math.pi * 1.5, math.pi * 2.0),
    ]
    for cx, cy, a0, a1 in corners:
        for i in range(arc_steps + 1):
            a = a0 + (a1 - a0) * (i / arc_steps)
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))

    bm = bmesh.new()
    verts_bot = [bm.verts.new((px, py, -sy * 0.5)) for px, py in pts]
    face_bot = bm.faces.new(list(reversed(verts_bot)))
    ret = bmesh.ops.extrude_face_region(bm, geom=[face_bot])
    ext_verts = [ele for ele in ret["geom"] if isinstance(ele, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0.0, 0.0, sy), verts=ext_verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    obj = create_mesh_object(name, bm, mat)
    obj.location = t2b_vec(pos_t)
    return finish_mesh(obj, bevel_width=bevel, segments=segments, box_uv_scale=box_uv_scale)


def make_lathe(
    name: str,
    profile_rz: list[tuple[float, float]],
    pos_t: tuple[float, float, float],
    mat: bpy.types.Material,
    steps: int = 40,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    """Revolve a 2D (radius, z_local) profile around Z axis."""
    bm = bmesh.new()
    prev_v = None
    first_v = None
    verts = []
    for r, z in profile_rz:
        v = bm.verts.new((r, 0.0, z))
        verts.append(v)
        if first_v is None:
            first_v = v
        if prev_v is not None:
            bm.edges.new((prev_v, v))
        prev_v = v

    geom = list(bm.verts) + list(bm.edges)
    bmesh.ops.spin(
        bm,
        geom=geom,
        cent=(0.0, 0.0, 0.0),
        axis=(0.0, 0.0, 1.0),
        angle=math.pi * 2.0,
        steps=steps,
        use_merge=True,
    )
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = create_mesh_object(name, bm, mat, parent=parent)
    obj.location = t2b_vec(pos_t)
    return finish_mesh(obj, bevel_width=0.0, weighted_normals=False, box_uv_scale=1.0)


def make_swept_curve(
    name: str,
    points_b: list[tuple[float, float, float]],
    bevel_depth: float,
    mat: bpy.types.Material,
    resolution: int = 16,
    bevel_resolution: int = 6,
    scale_y: float = 1.0,
) -> bpy.types.Object:
    """Create a smooth swept tube along Blender-space points and convert to mesh."""
    curve_data = bpy.data.curves.new(name + "_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = resolution
    curve_data.bevel_depth = bevel_depth
    curve_data.bevel_resolution = bevel_resolution
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("NURBS")
    spline.points.add(len(points_b) - 1)
    for i, pt in enumerate(points_b):
        spline.points[i].co = (pt[0], pt[1], pt[2], 1.0)
    spline.use_endpoint_u = True
    spline.order_u = min(4, len(points_b))

    curve_obj = bpy.data.objects.new(name + "_TmpCurve", curve_data)
    bpy.context.collection.objects.link(curve_obj)
    curve_obj.scale = (1.0, scale_y, 1.0)
    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    mesh_obj = bpy.context.active_object
    mesh_obj.name = name
    mesh_obj.data.materials.append(mat)
    mesh_obj.select_set(False)
    bpy.data.curves.remove(curve_data)
    return finish_mesh(mesh_obj, bevel_width=0.0, weighted_normals=False, box_uv_scale=1.0)


# ---------------------------------------------------------------------------
# Room Component Builders
# ---------------------------------------------------------------------------

def build_materials() -> dict[str, bpy.types.Material]:
    img_dash = generate_dashboard_texture()
    img_code = generate_vscode_texture()
    img_cork = generate_cork_texture()
    img_leaf = generate_snake_leaf_texture()

    return {
        "Studio_Floor": make_material("Studio_Floor", "#F7F9FC", roughness=0.76),
        "Studio_Walls": make_material("Studio_Walls", "#F5F7FB", roughness=0.82),
        "White_Detail": make_material("White_Detail", "#F8FAFD", roughness=0.55),
        "Keycap_White": make_material("Keycap_White", "#FFFFFF", roughness=0.44),
        "Soft_Accent": make_material("Soft_Accent", "#E8EFF9", roughness=0.62),
        "Blue_Desk": make_material("Blue_Desk", "#2C4983", roughness=0.42, metalness=0.04),
        "Blue_Ceramic": make_material("Blue_Ceramic", "#2C4983", roughness=0.28),
        "Coffee_Dark": make_material("Coffee_Dark", "#241610", roughness=0.16),
        "Accent_Yellow": make_material("Accent_Yellow", "#F2C249", roughness=0.45),
        "Slate_Blue": make_material("Slate_Blue", "#6886BA", roughness=0.65),
        "Sky_Blue": make_material("Sky_Blue", "#82BDF6", roughness=0.72),
        "Book_Pages": make_material("Book_Pages", "#F3F6FA", roughness=0.82),
        "Hair_Glasses": make_material("Hair_Glasses", "#1D2432", roughness=0.42),
        "Chrome_Metal": make_material("Chrome_Metal", "#DCE4F0", roughness=0.18, metalness=0.92),
        "Wood_Trim": make_material("Wood_Trim", "#D4B089", roughness=0.64),
        "Corkboard": make_material("Corkboard", "#FFFFFF", roughness=0.86, image=img_cork),
        "Screen_Dash": make_material(
            "Screen_Dashboard",
            "#FFFFFF",
            roughness=0.38,
            specular=0.16,
            image=img_dash,
            emission_image=img_dash,
            emission_strength=0.62,
        ),
        "Screen_Code": make_material(
            "Screen_Code",
            "#FFFFFF",
            roughness=0.38,
            specular=0.16,
            image=img_code,
            emission_image=img_code,
            emission_strength=0.58,
        ),
        "Plant_Soil": make_material("Plant_Soil", "#2E2018", roughness=0.94),
        "Plant_Leaf": make_material("Plant_Leaf", "#FFFFFF", roughness=0.58, image=img_leaf),
    }


def build_room_shell(mats: dict[str, bpy.types.Material]) -> None:
    # Floor slab: 4.4 (X) x 0.14 (Y) x 5.2 (Z) centered at (0.0, -0.07, 0.0) -> top strictly y = 0.00.
    # Inset outer edges by 2mm and underside by 1mm so the floor never z-fights against flush wall ends.
    make_box(
        "StudioFloor",
        (4.396, 0.139, 5.196),
        (0.0, -0.0695, 0.0),
        mats["Studio_Floor"],
        bevel=0.022,
        segments=3,
    )

    # Seamless unified L-shaped studio wall:
    # Left wall: x in [-2.24, -2.06] (center -2.15, thickness 0.18), z in [-2.64, +2.60]
    # Back wall: z in [-2.64, -2.46] (center -2.55, thickness 0.18), x in [-2.24, +2.20]
    # Height: y in [-0.14, 3.56] -> height = 3.70.
    # Build polygon in Blender XY (Three.js XZ -> by = -z) then extrude +Z_blender (+Y_threejs).
    l_pts_three_xz = [
        (-2.24, +2.60),
        (-2.06, +2.60),
        (-2.06, -2.46),
        (+2.20, -2.46),
        (+2.20, -2.64),
        (-2.24, -2.64),
    ]
    bm = bmesh.new()
    verts_bot = [bm.verts.new((px, -pz, -0.14)) for px, pz in l_pts_three_xz]
    face_bot = bm.faces.new(list(reversed(verts_bot)))
    ret = bmesh.ops.extrude_face_region(bm, geom=[face_bot])
    ext_verts = [ele for ele in ret["geom"] if isinstance(ele, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0.0, 0.0, 3.70), verts=ext_verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    wall_obj = create_mesh_object("RoomWalls", bm, mats["Studio_Walls"])
    finish_mesh(wall_obj, bevel_width=0.024, segments=3)


def build_desk(mats: dict[str, bpy.types.Material]) -> None:
    # White softly beveled tabletop: 1.36 (X) x 0.12 (Y) x 3.35 (Z) at (-1.12, 1.02, -0.25)
    make_box(
        "DeskTop",
        (1.36, 0.12, 3.35),
        (-1.12, 1.02, -0.25),
        mats["White_Detail"],
        bevel=0.022,
        segments=3,
    )

    # Solid cobalt-blue leg panels (Blue_Desk): z = -1.80 and z = +1.30, y = 0.00..0.96, x = -1.72..-0.52
    for name, z_pos in [("DeskLeg_Back", -1.80), ("DeskLeg_Front", +1.30)]:
        make_box(
            name,
            (1.20, 0.96, 0.13),
            (-1.12, 0.48, z_pos),
            mats["Blue_Desk"],
            bevel=0.015,
            segments=3,
        )

    # Cobalt-blue desk mat (Blue_Desk): 0.68 (X) x 0.014 (Y) x 1.95 (Z) at (-0.88, 1.087, -0.22)
    make_rounded_plate(
        "DeskMat",
        (0.68, 0.014, 1.95),
        (-0.88, 1.087, -0.22),
        corner_radius=0.045,
        mat=mats["Blue_Desk"],
        bevel=0.004,
        segments=2,
    )


def _build_single_monitor(
    name: str,
    pos_t: tuple[float, float, float],
    rot_y_three: float,
    bezel_mat: bpy.types.Material,
    screen_mat: bpy.types.Material,
) -> None:
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = t2b_vec(pos_t)
    root.rotation_euler = Euler((0.0, 0.0, rot_y_three), "XYZ")

    # Stand base plate resting strictly on tabletop (local y = 0.00)
    base = make_rounded_plate(
        f"{name}_Base",
        (0.25, 0.026, 0.42),
        (0.0, 0.013, 0.0),
        corner_radius=0.032,
        mat=bezel_mat,
        bevel=0.006,
        segments=2,
    )
    base.parent = root

    # Tapered stand neck rising behind bezel
    neck_bm = bmesh.new()
    bmesh.ops.create_cube(neck_bm, size=1.0)
    # Local size: x=0.055, y_b=0.11, z_b=0.52
    for v in neck_bm.verts:
        v.co.x *= 0.055
        v.co.y *= 0.11
        v.co.z = (v.co.z + 0.5) * 0.52
        # Slight ergonomic backward lean near top
        v.co.x -= (v.co.z / 0.52) * 0.02
    neck_obj = create_mesh_object(f"{name}_Neck", neck_bm, bezel_mat, parent=root)
    neck_obj.location = t2b_vec((-0.035, 0.022, 0.0))
    finish_mesh(neck_obj, bevel_width=0.010, segments=2)

    # Bezel dimensions: 1.26 (Z) x 0.78 (Y) x 0.064 (X), centered at local y = 0.55
    bz_w, bz_h, bz_d = 1.26, 0.78, 0.064
    bezel_margin = 0.040
    pocket_depth = 0.015
    scr_w = bz_w - 2.0 * bezel_margin - 0.002
    scr_h = bz_h - 2.0 * bezel_margin - 0.002
    cy = 0.55
    cx = 0.022

    # Explicit 16-vertex watertight manifold bezel with recessed screen pocket on +X face
    x0 = cx - bz_d * 0.5
    x1 = cx + bz_d * 0.5
    xp = x1 - pocket_depth
    oy = bz_w * 0.5
    oz0, oz1 = cy - bz_h * 0.5, cy + bz_h * 0.5
    iy = oy - bezel_margin
    iz0, iz1 = oz0 + bezel_margin, oz1 - bezel_margin

    bm_bz = bmesh.new()
    ob = [bm_bz.verts.new((x0, -oy, oz0)), bm_bz.verts.new((x0, +oy, oz0)), bm_bz.verts.new((x0, +oy, oz1)), bm_bz.verts.new((x0, -oy, oz1))]
    of = [bm_bz.verts.new((x1, -oy, oz0)), bm_bz.verts.new((x1, +oy, oz0)), bm_bz.verts.new((x1, +oy, oz1)), bm_bz.verts.new((x1, -oy, oz1))]
    il = [bm_bz.verts.new((x1, -iy, iz0)), bm_bz.verts.new((x1, +iy, iz0)), bm_bz.verts.new((x1, +iy, iz1)), bm_bz.verts.new((x1, -iy, iz1))]
    ip = [bm_bz.verts.new((xp, -iy, iz0)), bm_bz.verts.new((xp, +iy, iz0)), bm_bz.verts.new((xp, +iy, iz1)), bm_bz.verts.new((xp, -iy, iz1))]

    bm_bz.faces.new((ob[3], ob[2], ob[1], ob[0]))  # back face (-X)
    bm_bz.faces.new((ip[0], ip[1], ip[2], ip[3]))  # pocket floor (+X)
    for i in range(4):
        j = (i + 1) % 4
        bm_bz.faces.new((ob[i], ob[j], of[j], of[i]))  # outer perimeter
        bm_bz.faces.new((of[i], of[j], il[j], il[i]))  # front bezel rim
        bm_bz.faces.new((il[i], il[j], ip[j], ip[i]))  # recessed pocket inner walls

    bmesh.ops.recalc_face_normals(bm_bz, faces=bm_bz.faces)
    bezel_obj = create_mesh_object(f"{name}_Bezel", bm_bz, bezel_mat, parent=root)
    finish_mesh(bezel_obj, bevel_width=0.011, segments=3)

    # Flat UV-mapped screen quad sitting cleanly inside the recessed pocket
    scr_x = xp + 0.004
    bm_s = bmesh.new()
    hw = scr_w * 0.5
    hh = scr_h * 0.5
    # In Blender local space: +X is screen normal, -Y_b (+Z_t) is screen-left (u=0), +Y_b (-Z_t) is screen-right (u=1)
    v_bl = bm_s.verts.new((scr_x, -hw, cy - hh))
    v_br = bm_s.verts.new((scr_x, +hw, cy - hh))
    v_tr = bm_s.verts.new((scr_x, +hw, cy + hh))
    v_tl = bm_s.verts.new((scr_x, -hw, cy + hh))
    face = bm_s.faces.new((v_bl, v_br, v_tr, v_tl))
    uv_layer = bm_s.loops.layers.uv.verify()
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv
    scr_obj = create_mesh_object(f"{name}_Screen", bm_s, screen_mat, parent=root)
    finish_mesh(scr_obj, bevel_width=0.0, weighted_normals=False, box_uv_scale=None)


def build_monitors(mats: dict[str, bpy.types.Material]) -> None:
    # Left/front monitor at z = +0.50 angled slightly inward (+0.12 rad toward user at z=-0.20)
    _build_single_monitor(
        "Monitor_Dashboard",
        (-1.52, 1.08, +0.50),
        rot_y_three=+0.12,
        bezel_mat=mats["Hair_Glasses"],
        screen_mat=mats["Screen_Dash"],
    )
    # Right/corner monitor at z = -0.92 angled slightly inward (-0.12 rad toward user at z=-0.20)
    _build_single_monitor(
        "Monitor_Code",
        (-1.52, 1.08, -0.92),
        rot_y_three=-0.12,
        bezel_mat=mats["Hair_Glasses"],
        screen_mat=mats["Screen_Code"],
    )


def build_keyboard_and_mouse(mats: dict[str, bpy.types.Material]) -> None:
    # Keyboard base: 0.28 (X) x 0.036 (Y) x 0.82 (Z) centered at (-0.70, 1.112, +0.02)
    # Bottom sits strictly on desk mat top (y = 1.094).
    make_rounded_plate(
        "Keyboard",
        (0.28, 0.030, 0.82),
        (-0.70, 1.109, +0.02),
        corner_radius=0.022,
        mat=mats["Soft_Accent"],
        bevel=0.006,
        segments=2,
    )

    # Sculpted mechanical keycaps joined into one clean mesh with top strictly at y = 1.135
    # 5 rows from -X (top/number row) to +X (bottom/spacebar row)
    row_layouts = [
        [1.0] * 13 + [1.8],                       # Row 0: Esc..Backspace (14.8u)
        [1.4] + [1.0] * 12 + [1.4],               # Row 1: Tab..Backslash (14.8u)
        [1.7] + [1.0] * 11 + [2.1],               # Row 2: Caps..Enter (14.8u)
        [2.15] + [1.0] * 10 + [2.65],             # Row 3: Shift..RShift (14.8u)
        [1.25, 1.25, 1.25, 6.05, 1.25, 1.25, 2.5] # Row 4: Modifiers + Spacebar (14.8u)
    ]
    total_units = 14.8
    span_z = 0.77
    unit_z = span_z / total_units
    gap_z = 0.007
    row_pitch_x = 0.048
    key_depth_x = 0.039
    key_h = 0.012  # spans y = 1.123 .. 1.135

    bm_keys = bmesh.new()
    for r_idx, row in enumerate(row_layouts):
        kx_t = -0.796 + r_idx * row_pitch_x
        cursor_z = +0.02 + span_z * 0.5  # start from left (+Z) toward right (-Z)
        for u_len in row:
            kw_z = u_len * unit_z - gap_z
            kz_t = cursor_z - (u_len * unit_z) * 0.5
            cursor_z -= u_len * unit_z

            # Create tapered sculpted keycap prism
            hx = key_depth_x * 0.5
            hz = kw_z * 0.5
            top_inset = 0.0045
            cx_b, cy_b, cz_b = t2b((kx_t, 1.123, kz_t))
            b0 = bm_keys.verts.new((cx_b - hx, cy_b - hz, cz_b))
            b1 = bm_keys.verts.new((cx_b + hx, cy_b - hz, cz_b))
            b2 = bm_keys.verts.new((cx_b + hx, cy_b + hz, cz_b))
            b3 = bm_keys.verts.new((cx_b - hx, cy_b + hz, cz_b))
            t0 = bm_keys.verts.new((cx_b - hx + top_inset, cy_b - hz + top_inset, cz_b + key_h))
            t1 = bm_keys.verts.new((cx_b + hx - top_inset, cy_b - hz + top_inset, cz_b + key_h))
            t2 = bm_keys.verts.new((cx_b + hx - top_inset, cy_b + hz - top_inset, cz_b + key_h))
            t3 = bm_keys.verts.new((cx_b - hx + top_inset, cy_b + hz - top_inset, cz_b + key_h))

            bm_keys.faces.new((b3, b2, b1, b0))
            bm_keys.faces.new((t0, t1, t2, t3))
            bm_keys.faces.new((b0, b1, t1, t0))
            bm_keys.faces.new((b1, b2, t2, t1))
            bm_keys.faces.new((b2, b3, t3, t2))
            bm_keys.faces.new((b3, b0, t0, t3))

    bmesh.ops.recalc_face_normals(bm_keys, faces=bm_keys.faces)
    keys_obj = create_mesh_object("Keycaps", bm_keys, mats["Keycap_White"])
    finish_mesh(keys_obj, bevel_width=0.0018, segments=2)

    # White ergonomic mouse: 0.20 (X) x 0.048 (Y) x 0.12 (Z) at (-0.68, 1.118, -0.58)
    # Bottom strictly at y = 1.094, dome peak at y = 1.142, facing -X
    bm_m = bmesh.new()
    bmesh.ops.create_uvsphere(bm_m, u_segments=28, v_segments=18, radius=1.0)
    for v in bm_m.verts:
        nx, ny_b, nz_b = v.co.x, v.co.y, v.co.z
        # Flatten bottom cleanly onto desk mat
        if nz_b < 0.0:
            nz_b = 0.0
        else:
            # Ergonomic arch peaking slightly behind center (+X) and sloping nicely down to buttons (-X)
            arch = 1.0 + 0.12 * nx - 0.14 * (nx ** 2)
            nz_b = (nz_b ** 0.85) * arch
        # Slight nose taper toward -X
        taper = 0.86 + 0.14 * max(0.0, nx) - 0.12 * max(0.0, -nx)
        v.co.x = nx * 0.10
        v.co.y = ny_b * 0.060 * taper
        v.co.z = nz_b * 0.048
    # Normalize height so dome peak is strictly 0.048 above bottom
    max_z = max(v.co.z for v in bm_m.verts)
    if max_z > 1e-6:
        for v in bm_m.verts:
            v.co.z *= 0.048 / max_z
    bmesh.ops.remove_doubles(bm_m, verts=bm_m.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces)
    mouse_obj = create_mesh_object("Mouse", bm_m, mats["Keycap_White"])
    mouse_obj.location = t2b_vec((-0.68, 1.094, -0.58))
    finish_mesh(mouse_obj, bevel_width=0.0, weighted_normals=False)

    # Tiny subtle scroll wheel on mouse front-top
    bm_w = bmesh.new()
    bmesh.ops.create_cone(
        bm_w,
        cap_ends=True,
        cap_tris=False,
        segments=20,
        radius1=0.011,
        radius2=0.011,
        depth=0.010,
    )
    bmesh.ops.rotate(bm_w, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=bm_w.verts)
    wheel_obj = create_mesh_object("MouseWheel", bm_w, mats["Slate_Blue"])
    wheel_obj.location = t2b_vec((-0.732, 1.126, -0.58))
    finish_mesh(wheel_obj, bevel_width=0.002, segments=2)

    # Surface targets keep the seated rig independent of mesh origins and bounding boxes.
    keyboard_contact = bpy.data.objects.new("KeyboardContact", None)
    keyboard_contact.location = t2b_vec((-0.70, 1.135, 0.12))
    bpy.context.collection.objects.link(keyboard_contact)
    mouse_contact = bpy.data.objects.new("MouseContact", None)
    bpy.context.view_layer.update()
    mouse_contact.location = mouse_obj.matrix_world @ max(mouse_obj.data.vertices, key=lambda v: v.co.z).co
    bpy.context.collection.objects.link(mouse_contact)


def build_chair(mats: dict[str, bpy.types.Material]) -> None:
    cx, cz = +0.02, -0.20

    # Seat cushion centered at (+0.02, 0.56, -0.20), size 0.78 x 0.12 x 0.84 -> top y = 0.62, front x = -0.37
    bm_seat = bmesh.new()
    bmesh.ops.create_cube(bm_seat, size=1.0)
    bmesh.ops.subdivide_edges(bm_seat, edges=bm_seat.edges, cuts=4, use_grid_fill=True)
    for v in bm_seat.verts:
        nx, ny_b, nz_b = v.co.x, v.co.y, v.co.z
        # Subtle ergonomic seat dip & waterfall front edge (-X)
        waterfall = -0.012 * max(0.0, -nx - 0.15) ** 2
        contour = -0.010 * (1.0 - ny_b * ny_b * 4.0) * (1.0 - nx * nx * 4.0) if nz_b > 0.0 else 0.0
        v.co.x = nx * 0.78
        v.co.y = ny_b * 0.84
        v.co.z = nz_b * 0.12 + waterfall + contour
    seat_obj = create_mesh_object("ChairSeat", bm_seat, mats["White_Detail"])
    seat_obj.location = t2b_vec((cx, 0.56, cz))
    finish_mesh(seat_obj, bevel_width=0.036, segments=3)

    # Under-seat support plate
    make_box(
        "ChairMech",
        (0.32, 0.055, 0.30),
        (cx + 0.03, 0.485, cz),
        mats["Soft_Accent"],
        bevel=0.012,
        segments=2,
    )

    # Backrest spine curving from under seat up into backrest
    spine_pts = [
        t2b((cx + 0.12, 0.485, cz)),
        t2b((cx + 0.34, 0.505, cz)),
        t2b((cx + 0.41, 0.65, cz)),
        t2b((cx + 0.385, 0.88, cz)),
    ]
    make_swept_curve(
        "ChairSpine",
        spine_pts,
        bevel_depth=0.034,
        mat=mats["White_Detail"],
        scale_y=1.6,
    )

    # Curved white backrest centered at (+0.40, 1.02, -0.20)
    # Build curved slab with horizontal wrap around Z and rounded ergonomic profile
    w_x, h_y, w_z = 0.095, 0.68, 0.78
    bm_back = bmesh.new()
    bmesh.ops.create_cube(bm_back, size=1.0)
    bmesh.ops.subdivide_edges(bm_back, edges=bm_back.edges, cuts=6, use_grid_fill=True)
    for v in bm_back.verts:
        lx = v.co.x * w_x
        ly_b = v.co.y * w_z  # along chair width (Z_threejs)
        lz_b = v.co.z * h_y  # along chair height (Y_threejs)
        # Taper slightly at waist and round shoulder corners
        t_h = v.co.z + 0.5  # 0 bottom .. 1 top
        width_scale = 0.94 + 0.08 * math.sin(t_h * math.pi * 0.85)
        ly_b *= width_scale
        # Horizontal wrap curving forward (-X) toward the edges
        wrap = -0.075 * ((v.co.y * 2.0) ** 2)
        # Subtle lumbar forward swell near bottom-mid
        lumbar = -0.022 * math.sin(t_h * math.pi)
        v.co.x = lx + wrap + lumbar
        v.co.y = ly_b
        v.co.z = lz_b
    back_obj = create_mesh_object("ChairBack", bm_back, mats["White_Detail"])
    back_obj.location = t2b_vec((+0.40, 1.02, cz))
    finish_mesh(back_obj, bevel_width=0.032, segments=3)

    # Continuous white loop armrests on both sides (z = -0.20 +/- 0.43)
    for side_name, side in [("L", +1), ("R", -1)]:
        arm_z = cz + side * 0.43
        anchor_z = cz + side * 0.36
        loop_pts = [
            t2b((cx - 0.14, 0.56, anchor_z)),
            t2b((cx - 0.25, 0.69, arm_z)),
            t2b((cx - 0.22, 0.805, arm_z)),
            t2b((cx - 0.06, 0.812, arm_z)),
            t2b((cx + 0.12, 0.812, arm_z)),
            t2b((cx + 0.25, 0.805, arm_z)),
            t2b((cx + 0.30, 0.67, arm_z)),
            t2b((cx + 0.24, 0.56, anchor_z)),
        ]
        make_swept_curve(
            f"ChairArm_{side_name}",
            loop_pts,
            bevel_depth=0.028,
            mat=mats["White_Detail"],
            resolution=20,
            bevel_resolution=8,
        )

    # Chrome gas lift cylinder + outer sleeve
    make_lathe(
        "ChairLift_Chrome",
        [(0.0, 0.0), (0.025, 0.0), (0.025, 0.22), (0.0, 0.22)],
        (cx, 0.26, cz),
        mats["Chrome_Metal"],
        steps=28,
    )
    make_lathe(
        "ChairLift_Sleeve",
        [(0.0, 0.0), (0.038, 0.0), (0.038, 0.15), (0.032, 0.16), (0.0, 0.16)],
        (cx, 0.16, cz),
        mats["White_Detail"],
        steps=28,
    )

    # White 5-star caster base + 5 dark twin casters resting strictly at y = 0.00
    make_lathe(
        "ChairBaseHub",
        [(0.0, 0.0), (0.068, 0.0), (0.068, 0.065), (0.056, 0.080), (0.0, 0.080)],
        (cx, 0.135, cz),
        mats["White_Detail"],
        steps=32,
    )

    star_radius = 0.43
    for i in range(5):
        angle = (i * 2.0 * math.pi) / 5.0 + 0.28
        dx = math.cos(angle)
        dz = math.sin(angle)
        tip_x = cx + dx * star_radius
        tip_z = cz + dz * star_radius

        # Sculpted tapering spoke from hub to caster socket
        spoke_pts = [
            t2b((cx + dx * 0.04, 0.175, cz + dz * 0.04)),
            t2b((cx + dx * 0.24, 0.152, cz + dz * 0.24)),
            t2b((tip_x, 0.125, tip_z)),
        ]
        make_swept_curve(
            f"ChairLeg_{i}",
            spoke_pts,
            bevel_depth=0.026,
            mat=mats["White_Detail"],
            resolution=12,
            bevel_resolution=6,
        )

        # Dark caster housing + stem + twin wheels resting strictly at y = 0.00
        # Wheel radius = 0.045, center y = 0.045 -> bottom strictly at y = 0.000
        bm_c = bmesh.new()
        # Stem cylinder (y = 0.08 .. 0.125)
        ret_s = bmesh.ops.create_cone(
            bm_c,
            cap_ends=True,
            cap_tris=False,
            segments=14,
            radius1=0.013,
            radius2=0.013,
            depth=0.05,
        )
        bmesh.ops.translate(bm_c, vec=(0.0, 0.0, 0.105), verts=ret_s["verts"])
        # Central caster hood / axle block
        ret_h = bmesh.ops.create_cube(bm_c, size=1.0)
        bmesh.ops.scale(bm_c, vec=(0.055, 0.022, 0.042), verts=ret_h["verts"])
        bmesh.ops.translate(bm_c, vec=(0.0, 0.0, 0.062), verts=ret_h["verts"])
        # Twin wheels spaced +/- 0.020 along axle
        for w_side in (-1.0, 1.0):
            ret_w = bmesh.ops.create_cone(
                bm_c,
                cap_ends=True,
                cap_tris=False,
                segments=24,
                radius1=0.045,
                radius2=0.045,
                depth=0.017,
            )
            bmesh.ops.rotate(
                bm_c,
                cent=(0, 0, 0),
                matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"),
                verts=ret_w["verts"],
            )
            bmesh.ops.translate(bm_c, vec=(0.0, w_side * 0.020, 0.045), verts=ret_w["verts"])

        bmesh.ops.rotate(
            bm_c,
            cent=(0, 0, 0),
            matrix=Matrix.Rotation(angle + 0.35, 3, "Z"),
            verts=bm_c.verts,
        )
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
        caster_obj = create_mesh_object(f"ChairCaster_{i}", bm_c, mats["Hair_Glasses"])
        caster_obj.location = t2b_vec((tip_x, 0.0, tip_z))
        finish_mesh(caster_obj, bevel_width=0.003, segments=2)


def build_mug_and_pencil_cup(mats: dict[str, bpy.types.Material]) -> None:
    # Hollow cobalt-blue coffee mug at (-0.74, 1.08, +0.96)
    mug_pos = (-0.74, 1.08, +0.96)
    mug_profile = [
        (0.0, 0.0),
        (0.074, 0.0),
        (0.080, 0.008),
        (0.082, 0.165),
        (0.079, 0.175),
        (0.073, 0.175),
        (0.070, 0.165),
        (0.068, 0.022),
        (0.0, 0.022),
    ]
    make_lathe("CoffeeMug", mug_profile, mug_pos, mats["Blue_Ceramic"], steps=40)

    # C-shaped mug handle pointing camera-left (-X / +Z) matching Image 3
    h_angle = math.radians(218.0)
    hx, hy = math.cos(h_angle), math.sin(h_angle)
    mx, my, mz = t2b(mug_pos)
    handle_pts = [
        (mx + hx * 0.074, my + hy * 0.074, mz + 0.135),
        (mx + hx * 0.128, my + hy * 0.128, mz + 0.130),
        (mx + hx * 0.138, my + hy * 0.138, mz + 0.088),
        (mx + hx * 0.126, my + hy * 0.126, mz + 0.048),
        (mx + hx * 0.074, my + hy * 0.074, mz + 0.042),
    ]
    make_swept_curve("CoffeeMugHandle", handle_pts, bevel_depth=0.012, mat=mats["Blue_Ceramic"], resolution=14)

    # Dark coffee circle inside hollow mug
    make_lathe(
        "CoffeeLiquid",
        [(0.0, 0.0), (0.069, 0.0), (0.069, 0.008), (0.0, 0.008)],
        (-0.74, 1.08 + 0.138, +0.96),
        mats["Coffee_Dark"],
        steps=32,
    )

    # Blue & warm-yellow two-tone hollow pencil cup at (-1.24, 1.08, -1.54)
    cup_pos = (-1.24, 1.08, -1.54)
    cup_profile = [
        (0.0, 0.0),
        (0.068, 0.0),
        (0.072, 0.008),
        (0.075, 0.095),  # split band height
        (0.076, 0.165),
        (0.073, 0.172),
        (0.067, 0.172),
        (0.065, 0.165),
        (0.063, 0.095),
        (0.060, 0.016),
        (0.0, 0.016),
    ]
    cup_obj = make_lathe("PencilCup", cup_profile, cup_pos, mats["Blue_Ceramic"], steps=36)
    cup_obj.data.materials.append(mats["Accent_Yellow"])
    for poly in cup_obj.data.polygons:
        if poly.center.z >= 0.095:
            poly.material_index = 1
        else:
            poly.material_index = 0

    # 3 sharpened pencils resting inside hollow cup
    pencil_specs = [
        ("Pencil_0", (-0.018, +0.012), (0.14, -0.10), mats["Blue_Ceramic"]),
        ("Pencil_1", (+0.016, +0.015), (-0.12, -0.14), mats["Accent_Yellow"]),
        ("Pencil_2", (+0.002, -0.020), (0.08, +0.16), mats["Slate_Blue"]),
    ]
    cx_b, cy_b, cz_b = t2b(cup_pos)
    for pname, (ox, oy), (rx, ry), barrel_mat in pencil_specs:
        bm_p = bmesh.new()
        # Barrel (hexagonal shaft)
        ret_b = bmesh.ops.create_cone(
            bm_p,
            cap_ends=True,
            cap_tris=False,
            segments=6,
            radius1=0.0115,
            radius2=0.0115,
            depth=0.225,
        )
        bmesh.ops.translate(bm_p, vec=(0.0, 0.0, 0.1125), verts=ret_b["verts"])
        # Sharpened wood cone
        ret_w = bmesh.ops.create_cone(
            bm_p,
            cap_ends=True,
            cap_tris=False,
            segments=12,
            radius1=0.0115,
            radius2=0.0032,
            depth=0.032,
        )
        bmesh.ops.translate(bm_p, vec=(0.0, 0.0, 0.241), verts=ret_w["verts"])
        # Graphite tip
        ret_g = bmesh.ops.create_cone(
            bm_p,
            cap_ends=True,
            cap_tris=False,
            segments=12,
            radius1=0.0032,
            radius2=0.0005,
            depth=0.011,
        )
        bmesh.ops.translate(bm_p, vec=(0.0, 0.0, 0.2625), verts=ret_g["verts"])
        bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)

        p_obj = create_mesh_object(pname, bm_p, barrel_mat)
        p_obj.data.materials.append(mats["Wood_Trim"])
        p_obj.data.materials.append(mats["Hair_Glasses"])
        for poly in p_obj.data.polygons:
            if poly.center.z > 0.255:
                poly.material_index = 2
            elif poly.center.z > 0.224:
                poly.material_index = 1
            else:
                poly.material_index = 0
        p_obj.location = (cx_b + ox, cy_b + oy, cz_b + 0.020)
        p_obj.rotation_euler = Euler((rx, ry, 0.0), "XYZ")
        finish_mesh(p_obj, bevel_width=0.0, weighted_normals=False)


def _create_hardcover_book(
    name: str,
    thickness: float,
    height: float,
    depth: float,
    cover_mat: bpy.types.Material,
    pages_mat: bpy.types.Material,
) -> bpy.types.Object:
    """Create a clean non-overlapping 2-material hardcover book (U-cover + recessed page block)."""
    bm = bmesh.new()
    board_t = 0.012
    overhang = 0.009
    d2 = depth * 0.5

    # 1) Recessed inner page block (first 6 faces) strictly separated from cover walls
    page_w = thickness - 2.0 * board_t - 0.002
    page_d = depth - board_t - overhang
    page_h = height - 2.0 * overhang
    ret_p = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(page_w, page_d, page_h), verts=ret_p["verts"])
    bmesh.ops.translate(
        bm,
        vec=(thickness * 0.5, d2 - overhang - page_d * 0.5, height * 0.5),
        verts=ret_p["verts"],
    )

    # 2) Single manifold U-shaped cover shell (spine facing +Z_threejs = -Y_blender)
    u_pts = [
        (0.0, +d2),
        (0.0, -d2),
        (thickness, -d2),
        (thickness, +d2),
        (thickness - board_t, +d2),
        (thickness - board_t, -d2 + board_t),
        (board_t, -d2 + board_t),
        (board_t, +d2),
    ]
    u_verts_bot = [bm.verts.new((px, py, 0.0)) for px, py in u_pts]
    u_face_bot = bm.faces.new(list(reversed(u_verts_bot)))
    ret_u = bmesh.ops.extrude_face_region(bm, geom=[u_face_bot])
    u_ext_verts = [ele for ele in ret_u["geom"] if isinstance(ele, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0.0, 0.0, height), verts=u_ext_verts)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = create_mesh_object(name, bm, cover_mat)
    obj.data.materials.append(pages_mat)

    for idx, poly in enumerate(obj.data.polygons):
        poly.material_index = 1 if idx < 6 else 0

    return finish_mesh(obj, bevel_width=0.0035, segments=2)


def build_wall_shelf_and_books(mats: dict[str, bpy.types.Material]) -> None:
    # White floating wall shelf on Back wall (-Z wall) at (-1.10, 2.45, -2.28)
    # Depth 0.36 -> back edge z = -2.46 sits strictly flush on Back wall inner face (z = -2.46)
    make_box(
        "WallShelf",
        (1.06, 0.09, 0.36),
        (-1.10, 2.45, -2.28),
        mats["White_Detail"],
        bevel=0.014,
        segments=3,
    )

    shelf_top_y = 2.495
    book_z = -2.29
    # 4 crisp white/slate-blue books; rightmost book leaning naturally left against Book_2
    specs = [
        ("Book_0", 0.105, 0.43, 0.27, -1.53, 0.0, mats["White_Detail"]),
        ("Book_1", 0.098, 0.41, 0.26, -1.42, 0.0, mats["Blue_Desk"]),
        ("Book_2", 0.105, 0.44, 0.27, -1.317, 0.0, mats["Soft_Accent"]),
        ("Book_3", 0.102, 0.39, 0.26, -1.09, 0.30, mats["Slate_Blue"]),
    ]
    for bname, thick, bh, bd, bx, tilt_rad, bmat in specs:
        book = _create_hardcover_book(bname, thick, bh, bd, bmat, mats["Book_Pages"])
        # Origin is bottom-left corner of book so tilting positive around Y_blender leans top toward -X!
        # Wait: rotating around +Y_blender by -tilt leans +Z_blender (top) toward -X!
        book.location = t2b_vec((bx, shelf_top_y, book_z))
        book.rotation_euler = Euler((0.0, -tilt_rad, 0.0), "XYZ")


def build_corkboard(mats: dict[str, bpy.types.Material]) -> None:
    # Corkboard centered at (+0.55, 2.25, -2.42) on Back wall (inner face z = -2.46)
    cx, cy, cz = +0.55, 2.25, -2.42
    fw, fh, fd = 1.24, 0.96, 0.08
    rim = 0.075

    # 4 mitered/clean light-oak frame rails (back at z = -2.46, front at z = -2.38)
    rails = [
        ("CorkFrame_Top", (fw, rim, fd), (cx, cy + (fh - rim) * 0.5, cz)),
        ("CorkFrame_Bot", (fw, rim, fd), (cx, cy - (fh - rim) * 0.5, cz)),
        ("CorkFrame_Left", (rim, fh - 2 * rim + 0.002, fd), (cx - (fw - rim) * 0.5, cy, cz)),
        ("CorkFrame_Right", (rim, fh - 2 * rim + 0.002, fd), (cx + (fw - rim) * 0.5, cy, cz)),
    ]
    for rname, rsize, rpos in rails:
        make_box(rname, rsize, rpos, mats["Wood_Trim"], bevel=0.013, segments=3)

    # Cork panel interior with exact [0, 1] frontal UV mapping
    iw, ih = fw - 2 * rim + 0.01, fh - 2 * rim + 0.01
    cork_z = -2.404
    bm_c = bmesh.new()
    bmesh.ops.create_cube(bm_c, size=1.0)
    bmesh.ops.scale(bm_c, vec=(iw, 0.036, ih), verts=bm_c.verts)
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    cork_obj = create_mesh_object("CorkPanel", bm_c, mats["Corkboard"])
    cork_obj.location = t2b_vec((cx, cy, cork_z - 0.018))
    bm_uv = bmesh.new()
    bm_uv.from_mesh(cork_obj.data)
    uv_l = bm_uv.loops.layers.uv.verify()
    for face in bm_uv.faces:
        for loop in face.loops:
            co = loop.vert.co
            loop[uv_l].uv = ((co.x / iw) + 0.5, (co.z / ih) + 0.5)
    bm_uv.to_mesh(cork_obj.data)
    bm_uv.free()
    finish_mesh(cork_obj, bevel_width=0.0, weighted_normals=False, box_uv_scale=None)

    # 3 slightly tilted white & sky-blue sticky notes + blue pushpins
    notes = [
        ("StickyNote_0", (+0.26, 2.38, -2.398), +0.12, mats["White_Detail"]),
        ("StickyNote_1", (+0.52, 2.09, -2.398), -0.06, mats["White_Detail"]),
        ("StickyNote_2", (+0.84, 2.26, -2.398), +0.15, mats["Sky_Blue"]),
    ]
    for idx, (nname, (nx, ny, nz), rot_y_b, nmat) in enumerate(notes):
        nw, nh, nt = 0.23, 0.24, 0.005
        # 4-row gently curled paper sheet
        bm_n = bmesh.new()
        rows = 5
        grid_f: list[list[bmesh.types.BMVert]] = []
        grid_b: list[list[bmesh.types.BMVert]] = []
        for r in range(rows):
            t_down = r / (rows - 1)  # 0 at top (pinned), 1 at bottom (curls slightly forward)
            z_local = nh * 0.5 - t_down * nh
            curl_y_b = -(t_down ** 2.2) * 0.009  # curl toward +Z_threejs (-Y_blender)
            vf_l = bm_n.verts.new((-nw * 0.5, curl_y_b - nt, z_local))
            vf_r = bm_n.verts.new((+nw * 0.5, curl_y_b - nt, z_local))
            vb_l = bm_n.verts.new((-nw * 0.5, curl_y_b, z_local))
            vb_r = bm_n.verts.new((+nw * 0.5, curl_y_b, z_local))
            grid_f.append([vf_l, vf_r])
            grid_b.append([vb_l, vb_r])

        for r in range(rows - 1):
            # Front (-Y_b) and Back (+Y_b) and Side walls
            bm_n.faces.new((grid_f[r][0], grid_f[r + 1][0], grid_f[r + 1][1], grid_f[r][1]))
            bm_n.faces.new((grid_b[r][1], grid_b[r + 1][1], grid_b[r + 1][0], grid_b[r][0]))
            bm_n.faces.new((grid_b[r][0], grid_f[r][0], grid_f[r + 1][0], grid_b[r + 1][0]))
            bm_n.faces.new((grid_f[r][1], grid_b[r][1], grid_b[r + 1][1], grid_f[r + 1][1]))
        bm_n.faces.new((grid_b[0][0], grid_b[0][1], grid_f[0][1], grid_f[0][0]))
        bm_n.faces.new((grid_f[-1][0], grid_f[-1][1], grid_b[-1][1], grid_b[-1][0]))
        bmesh.ops.recalc_face_normals(bm_n, faces=bm_n.faces)

        note_obj = create_mesh_object(nname, bm_n, nmat)
        note_obj.location = t2b_vec((nx, ny, nz))
        note_obj.rotation_euler = Euler((0.0, rot_y_b, 0.0), "XYZ")
        finish_mesh(note_obj, bevel_width=0.0, weighted_normals=False)

        # Blue pushpin near top-center of note (tilted with note)
        pin_local_z = nh * 0.5 - 0.032
        pin_x = nx + math.sin(rot_y_b) * pin_local_z
        pin_y = ny + math.cos(rot_y_b) * pin_local_z
        pin_profile = [
            (0.0, 0.0),
            (0.003, 0.0),
            (0.003, 0.006),
            (0.019, 0.009),
            (0.012, 0.019),
            (0.020, 0.028),
            (0.018, 0.034),
            (0.0, 0.035),
        ]
        pin_obj = make_lathe(f"PushPin_{idx}", pin_profile, (pin_x, pin_y, nz + 0.002), mats["Blue_Ceramic"], steps=22)
        # Rotate +pi/2 around X so lathe +Z points toward -Y_blender (+Z_threejs, out into room!)
        pin_obj.rotation_euler = Euler((+math.pi * 0.5, 0.0, 0.0), "XYZ")


def _create_snake_blade(
    name: str,
    height: float,
    max_width: float,
    radial_tilt: float,
    arch_curve: float,
    twist_rad: float,
    yaw_rad: float,
    soil_center_t: tuple[float, float, float],
    radial_offset: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Create a real 3D cupped, tapered, curved sword leaf blade with [0,1]x[0,1] UVs."""
    bm = bmesh.new()
    segs_v = 14
    u_cols = [-1.0, -0.5, 0.0, 0.5, 1.0]

    front_grid: list[list[bmesh.types.BMVert]] = []
    back_grid: list[list[bmesh.types.BMVert]] = []

    for iv in range(segs_v + 1):
        t = iv / segs_v
        # Sword width envelope: narrow at soil, swells at t~0.32, sharp point at t=1.0
        if t < 0.32:
            w_env = 0.34 + 0.66 * math.sin((t / 0.32) * math.pi * 0.5)
        else:
            w_env = max(0.015, math.cos(((t - 0.32) / 0.68) * math.pi * 0.5) ** 0.72)
        half_w = 0.5 * max_width * w_env
        thickness = 0.006 * (1.0 - 0.65 * t)

        # Outward tilt + graceful S-arch along local X (radial direction)
        r_x = math.sin(radial_tilt) * (t * height) + arch_curve * (t ** 2.1)
        z_h = math.cos(radial_tilt) * (t * height)
        tw = twist_rad * t

        row_f: list[bmesh.types.BMVert] = []
        row_b: list[bmesh.types.BMVert] = []
        for u_norm in u_cols:
            # Cupped cross-section (center recesses radially inward, margins curl slightly forward)
            cup_x = (u_norm * u_norm - 0.35) * 0.014 * w_env
            edge_t = thickness * (1.0 - 0.55 * (u_norm * u_norm))
            y_local = u_norm * half_w

            # Apply twist around vertical leaf axis
            lx_f = (cup_x + edge_t * 0.5) * math.cos(tw) - y_local * math.sin(tw)
            ly_f = (cup_x + edge_t * 0.5) * math.sin(tw) + y_local * math.cos(tw)
            lx_b = (cup_x - edge_t * 0.5) * math.cos(tw) - y_local * math.sin(tw)
            ly_b = (cup_x - edge_t * 0.5) * math.sin(tw) + y_local * math.cos(tw)

            row_f.append(bm.verts.new((r_x + lx_f, ly_f, z_h)))
            row_b.append(bm.verts.new((r_x + lx_b, ly_b, z_h)))

        front_grid.append(row_f)
        back_grid.append(row_b)

    uv_layer = bm.loops.layers.uv.verify()

    def add_quad_with_uv(v0, v1, v2, v3, uv0, uv1, uv2, uv3):
        f = bm.faces.new((v0, v1, v2, v3))
        for loop, uv in zip(f.loops, (uv0, uv1, uv2, uv3)):
            loop[uv_layer].uv = uv

    for iv in range(segs_v):
        v0 = iv / segs_v
        v1 = (iv + 1) / segs_v
        for iu in range(len(u_cols) - 1):
            u0 = iu / (len(u_cols) - 1)
            u1 = (iu + 1) / (len(u_cols) - 1)
            # Outer/front face
            add_quad_with_uv(
                front_grid[iv][iu],
                front_grid[iv][iu + 1],
                front_grid[iv + 1][iu + 1],
                front_grid[iv + 1][iu],
                (u0, v0),
                (u1, v0),
                (u1, v1),
                (u0, v1),
            )
            # Inner/back face
            add_quad_with_uv(
                back_grid[iv][iu + 1],
                back_grid[iv][iu],
                back_grid[iv + 1][iu],
                back_grid[iv + 1][iu + 1],
                (u1, v0),
                (u0, v0),
                (u0, v1),
                (u1, v1),
            )

        # Left and right thin edges
        add_quad_with_uv(
            back_grid[iv][0],
            front_grid[iv][0],
            front_grid[iv + 1][0],
            back_grid[iv + 1][0],
            (0.0, v0),
            (0.03, v0),
            (0.03, v1),
            (0.0, v1),
        )
        add_quad_with_uv(
            front_grid[iv][-1],
            back_grid[iv][-1],
            back_grid[iv + 1][-1],
            front_grid[iv + 1][-1],
            (0.97, v0),
            (1.0, v0),
            (1.0, v1),
            (0.97, v1),
        )

    # Cap base and tip cleanly
    for iu in range(len(u_cols) - 1):
        u0 = iu / (len(u_cols) - 1)
        u1 = (iu + 1) / (len(u_cols) - 1)
        add_quad_with_uv(
            back_grid[0][iu],
            back_grid[0][iu + 1],
            front_grid[0][iu + 1],
            front_grid[0][iu],
            (u0, 0.0),
            (u1, 0.0),
            (u1, 0.0),
            (u0, 0.0),
        )
        add_quad_with_uv(
            front_grid[-1][iu],
            front_grid[-1][iu + 1],
            back_grid[-1][iu + 1],
            back_grid[-1][iu],
            (u0, 1.0),
            (u1, 1.0),
            (u1, 1.0),
            (u0, 1.0),
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = create_mesh_object(name, bm, mat)
    sx_b, sy_b, sz_b = t2b(soil_center_t)
    obj.location = (
        sx_b + math.cos(yaw_rad) * radial_offset,
        sy_b + math.sin(yaw_rad) * radial_offset,
        sz_b,
    )
    obj.rotation_euler = Euler((0.0, 0.0, yaw_rad), "XYZ")
    return finish_mesh(obj, bevel_width=0.0, weighted_normals=False, box_uv_scale=None)


def build_snake_plant(mats: dict[str, bpy.types.Material]) -> None:
    pot_pos = (-0.85, 0.00, +1.85)
    # Rounded matte white ceramic pot resting strictly at y = 0.00
    pot_profile = [
        (0.0, 0.0),
        (0.185, 0.0),
        (0.220, 0.035),
        (0.262, 0.12),
        (0.284, 0.24),
        (0.278, 0.35),
        (0.266, 0.425),
        (0.254, 0.440),
        (0.238, 0.440),
        (0.226, 0.422),
        (0.232, 0.36),
        (0.222, 0.06),
        (0.0, 0.06),
    ]
    make_lathe("PlantPot", pot_profile, pot_pos, mats["White_Detail"], steps=44)

    # Domed dark soil inside pot
    soil_profile = [
        (0.0, 0.025),
        (0.08, 0.022),
        (0.17, 0.015),
        (0.238, 0.0),
        (0.238, -0.02),
        (0.0, -0.02),
    ]
    make_lathe("PlantSoil", soil_profile, (-0.85, 0.37, +1.85), mats["Plant_Soil"], steps=36)

    # 12 curved pointed sword blades arranged in lush inner + outer rosettes
    soil_root = (-0.85, 0.34, +1.85)
    # (height, width, tilt, arch, twist, yaw_deg, radial_offset)
    blade_specs = [
        # Inner tall upright core blades (4)
        (0.88, 0.128, 0.08, 0.035, +0.18, 25, 0.035),
        (0.82, 0.122, 0.11, -0.020, -0.22, 120, 0.045),
        (0.78, 0.120, 0.10, 0.030, +0.15, 225, 0.040),
        (0.74, 0.116, 0.13, 0.025, -0.16, 315, 0.042),
        # Mid ring blades (4)
        (0.70, 0.124, 0.19, 0.048, +0.24, 65, 0.085),
        (0.66, 0.118, 0.21, 0.042, -0.20, 160, 0.090),
        (0.68, 0.120, 0.20, 0.052, +0.20, 260, 0.088),
        (0.62, 0.114, 0.23, 0.040, -0.22, 355, 0.092),
        # Outer shorter flaring accent blades (4)
        (0.54, 0.110, 0.32, 0.060, +0.16, 15, 0.132),
        (0.52, 0.106, 0.34, 0.055, -0.18, 105, 0.135),
        (0.56, 0.112, 0.31, 0.060, +0.15, 195, 0.130),
        (0.50, 0.105, 0.35, 0.052, -0.15, 290, 0.134),
    ]
    for idx, (bh, bw, tilt, arch, tw, yaw_deg, roff) in enumerate(blade_specs):
        _create_snake_blade(
            f"SnakeLeaf_{idx}",
            height=bh,
            max_width=bw,
            radial_tilt=tilt,
            arch_curve=arch,
            twist_rad=tw,
            yaw_rad=math.radians(yaw_deg),
            soil_center_t=soil_root,
            radial_offset=roff,
            mat=mats["Plant_Leaf"],
        )


# ---------------------------------------------------------------------------
# Export & Preview Rendering
# ---------------------------------------------------------------------------

def export_glb(objects_to_export: Iterable[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects_to_export:
        obj.select_set(True)

    os.makedirs(os.path.dirname(OUT_GLB_MAIN), exist_ok=True)
    export_kwargs = dict(
        filepath=OUT_GLB_MAIN,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_cameras=False,
        export_lights=False,
    )
    bpy.ops.export_scene.gltf(**export_kwargs)

    if os.path.isdir(OUT_GLB_MIRROR_DIR):
        export_kwargs["filepath"] = OUT_GLB_MIRROR
        bpy.ops.export_scene.gltf(**export_kwargs)


def _point_camera_at(cam_obj: bpy.types.Object, target_b: Vector) -> None:
    direction = target_b - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def setup_studio_lights_and_render(scratch_dir: str) -> None:
    os.makedirs(scratch_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3

    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    scene.view_settings.look = "AgX - Medium High Contrast" if scene.view_settings.view_transform == "AgX" else "None"
    scene.view_settings.exposure = 0.08

    # Clean bright white studio world
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    assert bg is not None
    bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    bg.inputs["Strength"].default_value = 0.52

    # Soft seamless studio backdrop plane under floor (only for render preview, after GLB export!)
    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0.0, 0.0, -0.145))
    backdrop = bpy.context.active_object
    backdrop.name = "PreviewBackdrop"
    backdrop_mat = make_material("PreviewBackdropMat", "#FFFFFF", roughness=0.95)
    backdrop_bsdf = backdrop_mat.node_tree.nodes.get("Principled BSDF")
    backdrop_bsdf.inputs["Emission Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    backdrop_bsdf.inputs["Emission Strength"].default_value = 0.72
    backdrop.data.materials.append(backdrop_mat)

    def add_area(name: str, pos_t: tuple[float, float, float], target_t: tuple[float, float, float], energy: float, size: float, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = t2b_vec(pos_t)
        _point_camera_at(lobj, t2b_vec(target_t))

    # Key light from upper front-left matching soft shadows in v2-hero-workspace.jpg
    add_area("KeyLight", (-3.5, 7.5, 6.2), (0.0, 1.0, -0.2), energy=980.0, size=5.0, color=(1.0, 0.99, 0.97))
    # Fill light from camera front-right
    add_area("FillLight", (7.0, 4.5, 6.5), (0.0, 1.2, -0.2), energy=420.0, size=6.0, color=(0.91, 0.95, 1.0))
    # Soft rim light from back-top
    add_area("RimLight", (1.0, 6.0, -5.5), (0.0, 1.2, 0.0), energy=400.0, size=4.5, color=(0.82, 0.90, 1.0))

    # Subtle under-desk blue glow matching scene-engine.ts & v2-hero-workspace.jpg
    pdata = bpy.data.lights.new("UnderDeskGlow", type="POINT")
    pdata.energy = 32.0
    pdata.color = (0.45, 0.65, 0.98)
    pdata.shadow_soft_size = 0.6
    pobj = bpy.data.objects.new("UnderDeskGlow", pdata)
    bpy.context.collection.objects.link(pobj)
    pobj.location = t2b_vec((-0.6, 0.72, -0.25))

    # Orthographic camera at (7, 5.2, 9) looking at (0, 1.35, 0) — exact website match
    cam_data = bpy.data.cameras.new("IsoCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 8.4
    cam_data.clip_start = 0.1
    cam_data.clip_end = 100.0
    cam_obj = bpy.data.objects.new("IsoCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = t2b_vec((7.0, 5.2, 9.0))
    _point_camera_at(cam_obj, t2b_vec((0.0, 1.35, 0.0)))
    scene.camera = cam_obj

    scene.render.resolution_x = 1200
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(scratch_dir, "room_iso.png")
    bpy.ops.render.render(write_still=True)

    # Close-up camera of monitors, keyboard, mouse, mug, and snake plant
    close_data = bpy.data.cameras.new("CloseupCam")
    close_data.type = "PERSP"
    close_data.lens = 42.0
    close_obj = bpy.data.objects.new("CloseupCam", close_data)
    bpy.context.collection.objects.link(close_obj)
    close_obj.location = t2b_vec((1.65, 2.55, 3.05))
    _point_camera_at(close_obj, t2b_vec((-0.95, 1.18, 0.22)))
    scene.camera = close_obj

    scene.render.resolution_x = 1200
    scene.render.resolution_y = 900
    scene.render.filepath = os.path.join(scratch_dir, "room_desk_closeup.png")
    bpy.ops.render.render(write_still=True)


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_materials()

    build_room_shell(mats)
    build_desk(mats)
    build_monitors(mats)
    build_keyboard_and_mouse(mats)
    build_chair(mats)
    build_mug_and_pencil_cup(mats)
    build_wall_shelf_and_books(mats)
    build_corkboard(mats)
    build_snake_plant(mats)

    room_objects = list(bpy.data.objects)
    export_glb(room_objects)

    # Stats summary
    mesh_objs = [o for o in room_objects if o.type == "MESH"]
    total_polys = sum(len(o.data.polygons) for o in mesh_objs)
    total_verts = sum(len(o.data.vertices) for o in mesh_objs)
    packed_imgs = [img.name for img in bpy.data.images if img.packed_file is not None]
    glb_size = os.path.getsize(OUT_GLB_MAIN)
    print(f"HERO_ROOM_STATS: meshes={len(mesh_objs)} verts={total_verts} polys={total_polys} glb_bytes={glb_size}")
    print(f"PACKED_IMAGES: {packed_imgs}")
    print(f"MATERIALS: {[m.name for m in bpy.data.materials]}")

    setup_studio_lights_and_render(SCRATCH_DIR)


if __name__ == "__main__":
    main()
