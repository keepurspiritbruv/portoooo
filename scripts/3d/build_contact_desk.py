"""Build the Contact ("Say hello") 3D scene in Blender 4.2 and export GLB + Cycles previews.

Coordinate Contract:
  Three.js studio space: +X right, +Y up, +Z front
  Blender world space:   t2b((x, y, z)) = (x, -z, y)
  GLB export uses export_yup=True so Three.js receives exact world coordinates.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_hero_room import generate_dashboard_texture, generate_vscode_texture

REPO_ROOT = Path("/mnt/d/pribadi/Portofolio 2/portofolioku")
PRIMARY_GLB = REPO_ROOT / "public/models/murguy-contact-desk.glb"
FIGCRAFT_DIR = Path("/mnt/d/Figcraft/MurguyDesign/3d")
SECONDARY_GLB = FIGCRAFT_DIR / "murguy-contact-desk.glb"
SCRATCH_DIR = Path(
    "/home/asus/.t3/userdata/providers/antigravity/"
    "ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/"
    "antigravity-acp/brain/d947777e-826e-49ca-85fe-9ebfd6531cf6/scratch"
)

# Orthogonal proper rotation matrix P: Three.js (x, y, z) -> Blender (x, -z, y), det(P) = +1.
T_P = Matrix(
    (
        (1.0, 0.0, 0.0, 0.0),
        (0.0, 0.0, -1.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )
)
T_P_INV = T_P.inverted()


def t2b(pt: tuple[float, float, float] | Vector) -> Vector:
    """Convert a Three.js point (x, y, z) to Blender (x, -z, y)."""
    x, y, z = pt[0], pt[1], pt[2]
    return Vector((float(x), float(-z), float(y)))


def t2b_matrix(
    pos: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_yxz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> Matrix:
    """Convert Three.js (pos, Euler XYZ angles in Three.js axes, scale) to Blender 4x4 matrix."""
    rx, ry, rz = rot_yxz
    m_rot = Euler((rx, ry, rz), "YXZ").to_matrix().to_4x4()
    m_scale = Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    m_trans = Matrix.Translation(Vector(pos))
    m_three = m_trans @ m_rot @ m_scale
    return T_P @ m_three @ T_P_INV


def hex_to_linear(hex_color: str) -> tuple[float, float, float, float]:
    """Convert #RRGGBB sRGB hex color to Blender linear RGBA."""
    s = hex_color.lstrip("#")
    rgb = [int(s[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return (lin[0], lin[1], lin[2], 1.0)


def srgb_rgba_to_array(hex_color: str) -> np.ndarray:
    """Convert #RRGGBB to normalized sRGB float32 [r, g, b, 1.0]."""
    s = hex_color.lstrip("#")
    return np.array(
        [int(s[i : i + 2], 16) / 255.0 for i in (0, 2, 4)] + [1.0],
        dtype=np.float32,
    )


def pack_numpy_image(name: str, rgba_srgb: np.ndarray, colorspace: str = "sRGB") -> bpy.types.Image:
    """Create a Blender image from an HxWx4 float32 sRGB array and pack it cleanly as PNG."""
    h, w, _ = rgba_srgb.shape
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    # Flip vertically so numpy row 0 (top of image) maps to v=1 (top) and row H-1 to v=0 (bottom).
    flipped = np.flipud(np.clip(rgba_srgb, 0.0, 1.0)).astype(np.float32)
    img.pixels.foreach_set(flipped.ravel())
    img.file_format = "PNG"
    img.update()
    img.pack()
    return img


def make_material(
    name: str,
    color_hex: str = "#FFFFFF",
    roughness: float = 0.45,
    metallic: float = 0.0,
    image: bpy.types.Image | None = None,
    emission_hex: str | None = None,
    emission_strength: float = 0.0,
    emission_image: bpy.types.Image | None = None,
    bump_image: bpy.types.Image | None = None,
    bump_distance: float = 0.004,
    specular_ior: float = 0.5,
) -> bpy.types.Material:
    """Create a Principled BSDF material with clean glTF-compatible nodes."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (360, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (40, 0)
    bsdf.inputs["Base Color"].default_value = hex_to_linear(color_hex)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular_ior
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-320, 140)
        tex.image = image
        tex.extension = "EXTEND"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if emission_strength > 0.0:
        bsdf.inputs["Emission Strength"].default_value = emission_strength
        if emission_image is not None:
            etex = nt.nodes.new("ShaderNodeTexImage")
            etex.location = (-320, -140)
            etex.image = emission_image
            etex.extension = "EXTEND"
            nt.links.new(etex.outputs["Color"], bsdf.inputs["Emission Color"])
        elif emission_hex is not None:
            bsdf.inputs["Emission Color"].default_value = hex_to_linear(emission_hex)

    if bump_image is not None:
        btex = nt.nodes.new("ShaderNodeTexImage")
        btex.location = (-460, -340)
        btex.image = bump_image
        btex.extension = "REPEAT"
        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (-180, -320)
        bump.inputs["Strength"].default_value = 0.45
        bump.inputs["Distance"].default_value = bump_distance
        nt.links.new(btex.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def create_mesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    material: bpy.types.Material | list[bpy.types.Material],
    parent: bpy.types.Object | None = None,
    matrix: Matrix | None = None,
    smooth: bool = True,
    auto_smooth_deg: float | None = 38.0,
    box_uv_scale: float | None = 1.0,
) -> bpy.types.Object:
    """Finalize a BMesh into a scene object with guaranteed UVs, normals, and clean transform."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    if matrix is not None:
        obj.matrix_local = matrix

    if isinstance(material, list):
        for m in material:
            obj.data.materials.append(m)
    else:
        obj.data.materials.append(material)

    if not obj.data.uv_layers and box_uv_scale is not None:
        add_box_uvs(obj.data, scale=box_uv_scale)

    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
        if auto_smooth_deg is not None:
            mod = obj.modifiers.new("SmoothByAngle", "NODES")
            # Fallback to WeightedNormal or EdgeSplit if GeometryNode group unavailable;
            # WeightedNormal keeps flat surfaces crisp while smoothing beveled edges.
            obj.modifiers.remove(mod)
            wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
            wn.keep_sharp = True
            wn.weight = 65

    return obj


def add_box_uvs(mesh: bpy.types.Mesh, scale: float = 1.0) -> None:
    """Deterministic box projection UV generator directly on mesh loops (no mode switches)."""
    uv_layer = mesh.uv_layers.new(name="UVMap")
    uv_data = uv_layer.data
    verts = mesh.vertices
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = verts[mesh.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                u, v = co.x, co.y
            elif ax >= ay and ax >= az:
                u, v = co.y, co.z
            else:
                u, v = co.x, co.z
            uv_data[li].uv = (u * scale + 0.5, v * scale + 0.5)


def make_empty(
    name: str,
    pos: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_yxz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    """Create a named Empty transform group in Three.js coordinates."""
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = 0.08
    bpy.context.collection.objects.link(empty)
    if parent is not None:
        empty.parent = parent
    empty.matrix_local = t2b_matrix(pos=pos, rot_yxz=rot_yxz)
    return empty


def bm_box(
    size: tuple[float, float, float],
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.0,
    segments: int = 3,
    rot_yxz: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bmesh.types.BMesh:
    """Create a Three.js-space box BMesh converted to Blender axes with optional bevel."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((sx, sz, sy)), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            offset_type="OFFSET",
            segments=segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    if rot_yxz != (0.0, 0.0, 0.0):
        m = t2b_matrix(pos=center, rot_yxz=rot_yxz)
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    else:
        bmesh.ops.translate(bm, vec=t2b(center), verts=bm.verts)
    return bm


def bm_cylinder(
    r_top: float,
    r_bottom: float,
    height: float,
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
    segments: int = 32,
    bevel: float = 0.0,
    bevel_segs: int = 2,
    rot_yxz: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bmesh.types.BMesh:
    """Create a Three.js Y-up cylinder/cone BMesh converted to Blender axes."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=r_bottom,
        radius2=r_top,
        depth=height,
    )
    if bevel > 0.0:
        cap_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-5]
        if cap_edges:
            bmesh.ops.bevel(
                bm,
                geom=cap_edges,
                offset=bevel,
                offset_type="OFFSET",
                segments=bevel_segs,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )
    if rot_yxz != (0.0, 0.0, 0.0):
        m = t2b_matrix(pos=center, rot_yxz=rot_yxz)
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    else:
        bmesh.ops.translate(bm, vec=t2b(center), verts=bm.verts)
    return bm


def bm_capsule_bar(
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    radius: float,
    segments: int = 16,
    cap_rings: int = 4,
) -> bmesh.types.BMesh:
    """Create a smooth rounded-end cylinder tube between two Three.js points."""
    a = t2b(p0)
    b = t2b(p1)
    vec = b - a
    length = vec.length
    bm = bmesh.new()
    if length < 1e-6:
        bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=segments // 2, radius=radius)
        bmesh.ops.translate(bm, vec=a, verts=bm.verts)
        return bm

    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
    )
    # Round caps slightly with end bevel
    cap_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-5]
    if cap_edges:
        bmesh.ops.bevel(
            bm,
            geom=cap_edges,
            offset=radius * 0.45,
            segments=cap_rings,
            affect="EDGES",
            clamp_overlap=True,
        )
    mid = (a + b) * 0.5
    q = Vector((0.0, 0.0, 1.0)).rotation_difference(vec.normalized())
    m = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return bm


def add_lofted_tube(
    bm: bmesh.types.BMesh,
    rings_spec: list[tuple[tuple[float, float, float], float, float]],
    ring_segs: int = 20,
    cap_start: bool = True,
    cap_end: bool = True,
) -> None:
    """Create a smooth lofted elliptical tube along Three.js center points with (rx, rz) radii."""
    rings: list[list[bmesh.types.BMVert]] = []
    n = len(rings_spec)
    for idx, (center, rx, rz) in enumerate(rings_spec):
        c = t2b(center)
        if idx == 0:
            tangent = (t2b(rings_spec[1][0]) - c).normalized()
        elif idx == n - 1:
            tangent = (c - t2b(rings_spec[-2][0])).normalized()
        else:
            tangent = (t2b(rings_spec[idx + 1][0]) - t2b(rings_spec[idx - 1][0])).normalized()
        if tangent.length < 1e-6:
            tangent = Vector((0.0, 0.0, 1.0))
        ref = Vector((0.0, -1.0, 0.0)) if abs(tangent.y) < 0.9 else Vector((1.0, 0.0, 0.0))
        side = tangent.cross(ref).normalized()
        front = tangent.cross(side).normalized()
        ring = []
        for s in range(ring_segs):
            ang = 2.0 * math.pi * s / ring_segs
            local = side * (math.cos(ang) * rx) + front * (math.sin(ang) * rz)
            ring.append(bm.verts.new(c + local))
        rings.append(ring)

    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(ring_segs):
            sn = (s + 1) % ring_segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    if cap_start:
        v0 = bm.verts.new(t2b(rings_spec[0][0]))
        for s in range(ring_segs):
            sn = (s + 1) % ring_segs
            bm.faces.new((v0, rings[0][sn], rings[0][s]))
    if cap_end:
        v1 = bm.verts.new(t2b(rings_spec[-1][0]))
        for s in range(ring_segs):
            sn = (s + 1) % ring_segs
            bm.faces.new((rings[-1][s], rings[-1][sn], v1))


def eval_bezier3(p0: Vector, p1: Vector, p2: Vector, p3: Vector, t: float) -> Vector:
    """Evaluate a cubic Bezier curve at parameter t in [0, 1]."""
    u = 1.0 - t
    return (u**3) * p0 + 3 * (u**2) * t * p1 + 3 * u * (t**2) * p2 + (t**3) * p3


def add_curved_hair_lock(
    bm: bmesh.types.BMesh,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    p2: tuple[float, float, float],
    p3: tuple[float, float, float],
    r_base: float,
    r_mid: float | None = None,
    squash_z: float = 0.58,
    steps: int = 8,
    ring_segs: int = 8,
) -> None:
    """Add an organic tapered sculpted anime hair lock along a Three.js cubic Bezier spine."""
    c0, c1, c2, c3 = t2b(p0), t2b(p1), t2b(p2), t2b(p3)
    if r_mid is None:
        r_mid = r_base * 0.88

    rings: list[list[bmesh.types.BMVert]] = []
    # Base cap vertex
    v_start = bm.verts.new(c0)

    prev_norm = None
    for i in range(steps):
        t = i / (steps - 1)
        pos = eval_bezier3(c0, c1, c2, c3, t)
        t_next = min(1.0, t + 0.02)
        t_prev = max(0.0, t - 0.02)
        tangent = (eval_bezier3(c0, c1, c2, c3, t_next) - eval_bezier3(c0, c1, c2, c3, t_prev)).normalized()
        if tangent.length < 1e-6:
            tangent = Vector((0.0, 0.0, 1.0))

        if prev_norm is None:
            ref = Vector((0.0, -1.0, 0.0)) if abs(tangent.y) < 0.9 else Vector((1.0, 0.0, 0.0))
            side = tangent.cross(ref).normalized()
        else:
            side = (prev_norm - prev_norm.project(tangent))
            if side.length < 1e-5:
                side = tangent.cross(Vector((1.0, 0.0, 0.0))).normalized()
            else:
                side.normalize()
        prev_norm = side
        thickness_dir = tangent.cross(side).normalized()

        # Smooth anime spike taper profile: swell near base-mid then taper cleanly to tip
        if t < 0.35:
            u = t / 0.35
            rad = r_base * (1.0 - u) + r_mid * u
        else:
            u = (t - 0.35) / 0.65
            rad = r_mid * ((1.0 - u) ** 0.88)
        rad = max(rad, 0.0009 if i == steps - 1 else 0.002)

        ring: list[bmesh.types.BMVert] = []
        for s in range(ring_segs):
            ang = 2.0 * math.pi * s / ring_segs
            # Slight ridge crest on the flattened axis for crisp stylized clay hair definition
            ca, sa = math.cos(ang), math.sin(ang)
            local = side * (ca * rad) + thickness_dir * (sa * rad * squash_z)
            ring.append(bm.verts.new(pos + local))
        rings.append(ring)

    # Cap base
    for s in range(ring_segs):
        s_next = (s + 1) % ring_segs
        bm.faces.new((v_start, rings[0][s_next], rings[0][s]))

    # Side quads
    for i in range(steps - 1):
        r_a, r_b = rings[i], rings[i + 1]
        for s in range(ring_segs):
            s_next = (s + 1) % ring_segs
            bm.faces.new((r_a[s], r_a[s_next], r_b[s_next], r_b[s]))

    # Tip cap vertex slightly beyond last ring
    tip_dir = (c3 - eval_bezier3(c0, c1, c2, c3, 0.92)).normalized()
    v_tip = bm.verts.new(c3 + tip_dir * 0.0025)
    last_ring = rings[-1]
    for s in range(ring_segs):
        s_next = (s + 1) % ring_segs
        bm.faces.new((last_ring[s], last_ring[s_next], v_tip))


# ==============================================================================
# Procedural 512x512 / 512x256 PNG Texture Generators (NumPy -> Packed PNG)
# ==============================================================================

def _blend_over(canvas: np.ndarray, rgb: np.ndarray, alpha: np.ndarray) -> None:
    """Alpha-composite RGB color over an HxWx4 sRGB float32 canvas in place."""
    a = np.clip(alpha, 0.0, 1.0)[..., None]
    canvas[..., :3] = canvas[..., :3] * (1.0 - a) + rgb * a


def _sdf_ellipse(xx: np.ndarray, yy: np.ndarray, cx: float, cy: float, rx: float, ry: float) -> np.ndarray:
    """Approximate signed distance in pixels/UV for an axis-aligned ellipse."""
    dx = (xx - cx) / rx
    dy = (yy - cy) / ry
    d = np.sqrt(dx * dx + dy * dy + 1e-12)
    return (d - 1.0) * min(rx, ry)


def _sdf_segment(xx: np.ndarray, yy: np.ndarray, x0: float, y0: float, x1: float, y1: float) -> np.ndarray:
    """Distance from pixel (xx, yy) to line segment (x0,y0)-(x1,y1)."""
    px = xx - x0
    py = yy - y0
    vx = x1 - x0
    vy = y1 - y0
    denom = vx * vx + vy * vy + 1e-12
    t = np.clip((px * vx + py * vy) / denom, 0.0, 1.0)
    dx = px - t * vx
    dy = py - t * vy
    return np.sqrt(dx * dx + dy * dy)


def _aa_mask(dist: np.ndarray, radius: float, softness: float = 0.0035) -> np.ndarray:
    """Smooth anti-aliased step mask where dist <= radius."""
    return np.clip((radius - dist) / softness + 0.5, 0.0, 1.0)


def generate_amp_grille_texture() -> bpy.types.Image:
    """Generate 512x512 dark woven speaker grille PNG texture."""
    w, h = 512, 512
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / (w - 1.0)
    v = 1.0 - yy / (h - 1.0)

    # Fine dual-direction basketweave grid (28x28 cells across grille)
    freq = 36.0 * math.pi * 2.0
    wx = np.sin(u * freq)
    wy = np.sin(v * freq)
    warp = 0.5 + 0.5 * wx
    weft = 0.5 + 0.5 * wy
    # Alternating weave over/under
    checker = np.sin(u * freq * 0.5) * np.sin(v * freq * 0.5)
    weave = np.where(checker >= 0.0, np.maximum(warp * 0.9, weft * 0.45), np.maximum(weft * 0.9, warp * 0.45))

    # Subtle dark speaker cone silhouette centered behind the weave (soft vignette)
    r = np.sqrt((u - 0.5) ** 2 + (v - 0.5) ** 2)
    cone = 1.0 - 0.22 * np.exp(-((r - 0.22) ** 2) / 0.045) - 0.18 * np.exp(-(r ** 2) / 0.018)

    base = np.array([0.052, 0.064, 0.090], dtype=np.float32)
    thread = np.array([0.165, 0.198, 0.265], dtype=np.float32)
    rgb = (base * (1.0 - weave[..., None]) + thread * weave[..., None]) * cone[..., None]

    # Subtle perimeter frame shadow
    edge = np.minimum(np.minimum(u, 1.0 - u), np.minimum(v, 1.0 - v))
    rgb *= np.clip(edge / 0.03, 0.55, 1.0)[..., None]

    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    return pack_numpy_image("Amp_Grille_Tex", rgba)


def generate_konoha_plate_texture() -> bpy.types.Image:
    """Generate 512x256 brushed silver plate with crisp engraved Hidden Leaf (Konoha) swirl symbol."""
    w, h = 512, 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / (w - 1.0)
    v = 1.0 - yy / (h - 1.0)

    # Brushed steel horizontal grain + subtle cylindrical lighting sheen
    rng = np.random.default_rng(7)
    streak = rng.normal(0.0, 0.010, size=(h, 1, 1)).astype(np.float32)
    sheen = (0.78 + 0.12 * np.cos((u - 0.45) * math.pi * 1.4))[..., None]
    base_rgb = np.repeat(sheen, 3, axis=2) * np.array([0.93, 0.96, 1.0], dtype=np.float32) + streak

    # Dark subtle engraved border frame inside metal plate
    bx = np.minimum(u, 1.0 - u)
    by = np.minimum(v, 1.0 - v)
    bdist = np.minimum(bx * 2.0, by)
    border_mask = np.clip(1.0 - np.abs(bdist - 0.06) / 0.012, 0.0, 1.0)

    # Aspect-corrected coordinates centered at (0.5, 0.5): ax in [-1, 1], ay in [-0.5, 0.5]
    ax = (u - 0.5) * 2.0
    ay = v - 0.5

    symbol = np.zeros((h, w), dtype=np.float32)
    # 1. Classic Konoha clockwise inward spiral (2.25 turns)
    theta = np.linspace(0.0, 3.6 * math.pi, 180)
    # Start outside at top-right spiral exit, wind smoothly inward to center
    rad_sp = 0.21 * (1.0 - theta / (4.0 * math.pi))
    sx = rad_sp * np.cos(theta - 0.2)
    sy = rad_sp * np.sin(theta - 0.2)
    for j in range(len(theta) - 1):
        d = _sdf_segment(ax, ay, sx[j], sy[j], sx[j + 1], sy[j + 1])
        symbol = np.maximum(symbol, _aa_mask(d, 0.015, 0.006))

    # 2. Pointed leaf tip sweeping upward-right off the outer spiral loop
    tip_pts = [(0.19, 0.04), (0.31, 0.14), (0.36, 0.24), (0.23, 0.19), (0.11, 0.17)]
    for i in range(len(tip_pts) - 1):
        d = _sdf_segment(ax, ay, tip_pts[i][0], tip_pts[i][1], tip_pts[i + 1][0], tip_pts[i + 1][1])
        symbol = np.maximum(symbol, _aa_mask(d, 0.014, 0.006))

    # 3. Crisp small stem hook extending down-left from the bottom-left spiral edge
    stem_pts = [(-0.15, -0.07), (-0.27, -0.17), (-0.21, -0.23), (-0.11, -0.13)]
    for i in range(len(stem_pts) - 1):
        d = _sdf_segment(ax, ay, stem_pts[i][0], stem_pts[i][1], stem_pts[i + 1][0], stem_pts[i + 1][1])
        symbol = np.maximum(symbol, _aa_mask(d, 0.013, 0.006))

    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(base_rgb, 0.0, 1.0)
    engrave_col = np.array([0.12, 0.14, 0.18], dtype=np.float32)
    _blend_over(rgba, engrave_col, np.maximum(symbol * 0.92, border_mask * 0.30))
    return pack_numpy_image("Konoha_Plate_Tex", rgba)


def generate_naruto_face_texture() -> bpy.types.Image:
    """Generate 512x512 UV-painted chibi Naruto face PNG (blue eyes, highlights, whiskers, smile)."""
    w, h = 512, 512
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / (w - 1.0)
    v = 1.0 - yy / (h - 1.0)  # v=1 top of head, v=0 chin

    skin = srgb_rgba_to_array("#F4C19E")[:3]
    canvas = np.ones((h, w, 4), dtype=np.float32)
    canvas[..., :3] = skin

    # Soft warm coral-peach cheek blush
    blush_col = np.array([0.95, 0.56, 0.48], dtype=np.float32)
    for sx in (-1.0, 1.0):
        bx = 0.5 + sx * 0.22
        by = 0.375
        blush = np.exp(-(((u - bx) / 0.09) ** 2 + ((v - by) / 0.055) ** 2)) * 0.34
        _blend_over(canvas, blush_col, blush)

    # Expressive big round chibi Naruto eyes (both sides)
    for sx in (-1.0, 1.0):
        ex = 0.5 + sx * 0.148
        ey = 0.478

        # Sclera almond-oval
        d_sclera = _sdf_ellipse(u, v, ex, ey, 0.095, 0.088)
        sclera_mask = _aa_mask(d_sclera, 0.0)
        sclera_rgb = np.where((v > ey + 0.036)[..., None], np.array([0.85, 0.88, 0.94], dtype=np.float32), 1.0)
        _blend_over(canvas, sclera_rgb, sclera_mask)

        # Iris (rich multi-tone bright anime blue)
        ix = ex - sx * 0.008
        iy = ey - 0.004
        d_iris = _sdf_ellipse(u, v, ix, iy, 0.060, 0.066)
        iris_mask = _aa_mask(d_iris, 0.0) * sclera_mask
        tv = np.clip((iy + 0.066 - v) / 0.132, 0.0, 1.0)
        c_top = np.array([0.05, 0.22, 0.65], dtype=np.float32)
        c_mid = np.array([0.13, 0.52, 0.95], dtype=np.float32)
        c_bot = np.array([0.38, 0.80, 1.00], dtype=np.float32)
        iris_rgb = np.where(
            (tv < 0.55)[..., None],
            c_top * (1.0 - (tv / 0.55)[..., None]) + c_mid * (tv / 0.55)[..., None],
            c_mid * (1.0 - ((tv - 0.55) / 0.45)[..., None]) + c_bot * ((tv - 0.55) / 0.45)[..., None],
        )
        ring_mask = np.clip((d_iris + 0.008) / 0.008, 0.0, 1.0) * iris_mask
        iris_rgb = iris_rgb * (1.0 - ring_mask[..., None] * 0.55) + np.array([0.04, 0.14, 0.38], dtype=np.float32) * (
            ring_mask[..., None] * 0.55
        )
        _blend_over(canvas, iris_rgb, iris_mask)

        # Dark pupil
        d_pupil = _sdf_ellipse(u, v, ix, iy + 0.003, 0.026, 0.030)
        _blend_over(canvas, np.array([0.05, 0.07, 0.14], dtype=np.float32), _aa_mask(d_pupil, 0.0) * sclera_mask)

        # Crisp white specular catchlights
        d_hi1 = _sdf_ellipse(u, v, ix - 0.021, iy + 0.028, 0.017, 0.016)
        d_hi2 = _sdf_ellipse(u, v, ix + 0.020, iy - 0.025, 0.009, 0.009)
        _blend_over(canvas, np.array([1.0, 1.0, 1.0], dtype=np.float32), np.maximum(_aa_mask(d_hi1, 0.0), _aa_mask(d_hi2, 0.0)) * sclera_mask)

        # Thick crisp curved upper eyelash + subtle lower lash
        ts = np.linspace(-1.0, 1.0, 28)
        lx_pts = ex + ts * 0.098
        ly_pts = ey + 0.078 - 0.050 * (ts ** 2) + sx * ts * 0.007
        lash_mask = np.zeros((h, w), dtype=np.float32)
        for j in range(len(ts) - 1):
            d_seg = _sdf_segment(u, v, lx_pts[j], ly_pts[j], lx_pts[j + 1], ly_pts[j + 1])
            thick = 0.0115 * (1.0 - 0.35 * abs(ts[j]))
            lash_mask = np.maximum(lash_mask, _aa_mask(d_seg, thick, 0.003))
        lx2 = ex + ts * 0.058
        ly2 = ey - 0.082 + 0.018 * (ts ** 2)
        for j in range(len(ts) - 1):
            d_seg = _sdf_segment(u, v, lx2[j], ly2[j], lx2[j + 1], ly2[j + 1])
            lash_mask = np.maximum(lash_mask, _aa_mask(d_seg, 0.004, 0.0025))
        _blend_over(canvas, np.array([0.08, 0.08, 0.11], dtype=np.float32), lash_mask)

        # Confident arched eyebrows safely below headband edge (v ~ 0.60)
        bx_pts = ex + ts * 0.072
        by_pts = 0.602 + 0.014 * (1.0 - ts ** 2) - sx * ts * 0.010
        brow_mask = np.zeros((h, w), dtype=np.float32)
        for j in range(len(ts) - 1):
            d_seg = _sdf_segment(u, v, bx_pts[j], by_pts[j], bx_pts[j + 1], by_pts[j + 1])
            brow_mask = np.maximum(brow_mask, _aa_mask(d_seg, 0.0075, 0.003))
        _blend_over(canvas, np.array([0.46, 0.29, 0.10], dtype=np.float32), brow_mask)

        # 3 Iconic Naruto Cheek Whisker Marks on each cheek!
        whisk_mask = np.zeros((h, w), dtype=np.float32)
        for wy0, wy1 in [(0.405, 0.416), (0.370, 0.370), (0.335, 0.324)]:
            wx0 = 0.5 + sx * 0.220
            wx1 = 0.5 + sx * 0.345
            wxm = 0.5 * (wx0 + wx1)
            wym = 0.5 * (wy0 + wy1) + 0.004
            d1 = _sdf_segment(u, v, wx0, wy0, wxm, wym)
            d2 = _sdf_segment(u, v, wxm, wym, wx1, wy1)
            whisk_mask = np.maximum(whisk_mask, _aa_mask(np.minimum(d1, d2), 0.0055, 0.0025))
        _blend_over(canvas, np.array([0.11, 0.11, 0.14], dtype=np.float32), whisk_mask)

    # Subtle cute chibi nose mark + cheerful confident smile
    d_nose = _sdf_ellipse(u, v, 0.50, 0.390, 0.008, 0.005)
    _blend_over(canvas, np.array([0.70, 0.43, 0.32], dtype=np.float32), _aa_mask(d_nose, 0.0) * 0.65)

    ts = np.linspace(-1.0, 1.0, 24)
    mx = 0.50 + ts * 0.058
    my = 0.295 + 0.018 * (ts ** 2)
    mouth_mask = np.zeros((h, w), dtype=np.float32)
    for j in range(len(ts) - 1):
        d_seg = _sdf_segment(u, v, mx[j], my[j], mx[j + 1], my[j + 1])
        mouth_mask = np.maximum(mouth_mask, _aa_mask(d_seg, 0.0055, 0.0025))
    _blend_over(canvas, np.array([0.45, 0.20, 0.17], dtype=np.float32), mouth_mask)

    return pack_numpy_image("Naruto_Face_Tex", canvas)


def generate_killua_face_texture() -> bpy.types.Image:
    """Generate 512x512 UV-painted chibi Killua face PNG (sharp sapphire eyes, catchlights, smirk)."""
    w, h = 512, 512
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / (w - 1.0)
    v = 1.0 - yy / (h - 1.0)

    skin = srgb_rgba_to_array("#F5CCB5")[:3]
    canvas = np.ones((h, w, 4), dtype=np.float32)
    canvas[..., :3] = skin

    # Very subtle cool-peach cheek tone
    blush_col = np.array([0.96, 0.72, 0.66], dtype=np.float32)
    for sx in (-1.0, 1.0):
        blush = np.exp(-(((u - (0.5 + sx * 0.21)) / 0.085) ** 2 + ((v - 0.375) / 0.048) ** 2)) * 0.22
        _blend_over(canvas, blush_col, blush)

    for sx in (-1.0, 1.0):
        ex = 0.5 + sx * 0.148
        ey = 0.470

        # Sharper cat-like anime eye shape (slightly narrower & tilted outward)
        d_sclera = _sdf_ellipse(u, v, ex, ey, 0.090, 0.072)
        sclera_mask = _aa_mask(d_sclera, 0.0)
        # Sharp upper inner/outer corner slant mask
        lid_cut = v - (ey + 0.068 + sx * (u - ex) * 0.16)
        sclera_mask *= np.clip(-lid_cut / 0.012 + 0.5, 0.0, 1.0)
        sclera_rgb = np.where((v > ey + 0.025)[..., None], np.array([0.84, 0.87, 0.94], dtype=np.float32), 1.0)
        _blend_over(canvas, sclera_rgb, sclera_mask)

        # Deep sapphire-blue iris
        ix = ex - sx * 0.006
        iy = ey - 0.003
        d_iris = _sdf_ellipse(u, v, ix, iy, 0.054, 0.059)
        iris_mask = _aa_mask(d_iris, 0.0) * sclera_mask
        tv = np.clip((iy + 0.059 - v) / 0.118, 0.0, 1.0)
        c_top = np.array([0.04, 0.13, 0.42], dtype=np.float32)
        c_mid = np.array([0.12, 0.38, 0.88], dtype=np.float32)
        c_bot = np.array([0.36, 0.72, 1.00], dtype=np.float32)
        iris_rgb = np.where(
            (tv < 0.52)[..., None],
            c_top * (1.0 - (tv / 0.52)[..., None]) + c_mid * (tv / 0.52)[..., None],
            c_mid * (1.0 - ((tv - 0.52) / 0.48)[..., None]) + c_bot * ((tv - 0.52) / 0.48)[..., None],
        )
        ring = np.clip((d_iris + 0.008) / 0.008, 0.0, 1.0) * iris_mask
        iris_rgb = iris_rgb * (1.0 - ring[..., None] * 0.58) + np.array([0.03, 0.09, 0.28], dtype=np.float32) * (ring[..., None] * 0.58)
        _blend_over(canvas, iris_rgb, iris_mask)

        # Sharp pupil + specular catchlights
        d_pupil = _sdf_ellipse(u, v, ix, iy + 0.002, 0.023, 0.028)
        _blend_over(canvas, np.array([0.03, 0.05, 0.12], dtype=np.float32), _aa_mask(d_pupil, 0.0) * sclera_mask)

        d_hi1 = _sdf_ellipse(u, v, ix - 0.019, iy + 0.023, 0.015, 0.013)
        d_hi2 = _sdf_ellipse(u, v, ix + 0.018, iy - 0.022, 0.008, 0.008)
        _blend_over(canvas, np.array([1.0, 1.0, 1.0], dtype=np.float32), np.maximum(_aa_mask(d_hi1, 0.0), _aa_mask(d_hi2, 0.0)) * sclera_mask)

        # Sharp winged upper eyeliner
        ts = np.linspace(-1.0, 1.0, 28)
        lx_pts = ex + ts * 0.096
        ly_pts = ey + 0.068 - 0.036 * (ts ** 2) + sx * ts * 0.016
        lash_mask = np.zeros((h, w), dtype=np.float32)
        for j in range(len(ts) - 1):
            d_seg = _sdf_segment(u, v, lx_pts[j], ly_pts[j], lx_pts[j + 1], ly_pts[j + 1])
            thick = 0.010 * (1.0 + 0.25 * (sx * ts[j]))
            lash_mask = np.maximum(lash_mask, _aa_mask(d_seg, thick, 0.0025))
        # Subtle lower lash accent
        lx2 = ex + ts * 0.050
        ly2 = ey - 0.069 + 0.014 * (ts ** 2)
        for j in range(len(ts) - 1):
            d_seg = _sdf_segment(u, v, lx2[j], ly2[j], lx2[j + 1], ly2[j + 1])
            lash_mask = np.maximum(lash_mask, _aa_mask(d_seg, 0.0038, 0.002))
        _blend_over(canvas, np.array([0.07, 0.08, 0.12], dtype=np.float32), lash_mask)

        # Sleek cool silver-slate eyebrows
        bx_pts = ex + ts * 0.068
        by_pts = 0.578 + 0.006 * (1.0 - ts ** 2) + sx * ts * 0.012
        brow_mask = np.zeros((h, w), dtype=np.float32)
        for j in range(len(ts) - 1):
            d_seg = _sdf_segment(u, v, bx_pts[j], by_pts[j], bx_pts[j + 1], by_pts[j + 1])
            brow_mask = np.maximum(brow_mask, _aa_mask(d_seg, 0.0055, 0.0025))
        _blend_over(canvas, np.array([0.46, 0.51, 0.62], dtype=np.float32), brow_mask)

    # Subtle small nose + cool confident slight smirk
    d_nose = _sdf_ellipse(u, v, 0.50, 0.388, 0.006, 0.005)
    _blend_over(canvas, np.array([0.74, 0.50, 0.42], dtype=np.float32), _aa_mask(d_nose, 0.0) * 0.55)

    ts = np.linspace(-1.0, 1.0, 24)
    mx = 0.505 + ts * 0.050
    my = 0.292 + 0.012 * (ts ** 2) + 0.008 * ts  # Subtle smirk lift on right
    mouth_mask = np.zeros((h, w), dtype=np.float32)
    for j in range(len(ts) - 1):
        d_seg = _sdf_segment(u, v, mx[j], my[j], mx[j + 1], my[j + 1])
        mouth_mask = np.maximum(mouth_mask, _aa_mask(d_seg, 0.0048, 0.0022))
    _blend_over(canvas, np.array([0.48, 0.25, 0.22], dtype=np.float32), mouth_mask)

    return pack_numpy_image("Killua_Face_Tex", canvas)


# ==============================================================================
# Prop Builders
# ==============================================================================

def build_waterfall_desk(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """1. Cobalt-Blue Waterfall Desk (Blue_Desk): seamless mitered waterfall slab at y=0..1.18."""
    # Exact outer profile in Three.js (x, y) extruded from z=-0.95 to z=+0.25
    # Tabletop: 3.46 (X) x 0.11 (Y) x 1.20 (Z) centered at (0, 1.125, -0.35) -> top y=1.18, underside y=1.07
    # Legs: 0.13 (X) x 1.18 (Y) x 1.20 (Z) at x=±1.665 -> outer ±1.73, inner ±1.60, bottom y=0.00
    bm = bmesh.new()
    profile_xy = [
        (-1.73, 0.00),
        (-1.73, 1.18),
        (1.73, 1.18),
        (1.73, 0.00),
        (1.60, 0.00),
        (1.60, 1.07),
        (-1.60, 1.07),
        (-1.60, 0.00),
    ]
    z_front = 0.25
    z_back = -0.95

    front_verts = [bm.verts.new(t2b((x, y, z_front))) for x, y in profile_xy]
    back_verts = [bm.verts.new(t2b((x, y, z_back))) for x, y in profile_xy]

    # Front U-face & back U-face decomposed cleanly into 3 non-overlapping quads (no concave n-gon issues)
    # 0:BL_out, 1:TL_out, 2:TR_out, 3:BR_out, 4:BR_in, 5:TR_in, 6:TL_in, 7:BL_in
    # Add inner corner vertices on top line so quads are completely rectangular and clean
    fl_top_in = bm.verts.new(t2b((-1.60, 1.18, z_front)))
    fr_top_in = bm.verts.new(t2b((1.60, 1.18, z_front)))
    bl_top_in = bm.verts.new(t2b((-1.60, 1.18, z_back)))
    br_top_in = bm.verts.new(t2b((1.60, 1.18, z_back)))

    # Front faces
    bm.faces.new((front_verts[0], front_verts[7], front_verts[6], fl_top_in, front_verts[1]))  # wait: split cleanly
    # Let's rebuild with exact clean 10-vertex loop so every face is a pure rectangle!
    bm.free()

    bm = bmesh.new()
    # Left leg rect, Top center span rect, Right leg rect -> weld shared edges!
    pts_f = {
        "LBO": bm.verts.new(t2b((-1.73, 0.00, z_front))),
        "LBI": bm.verts.new(t2b((-1.60, 0.00, z_front))),
        "LMI": bm.verts.new(t2b((-1.60, 1.07, z_front))),
        "LTI": bm.verts.new(t2b((-1.60, 1.18, z_front))),
        "LTO": bm.verts.new(t2b((-1.73, 1.18, z_front))),
        "RTO": bm.verts.new(t2b((1.73, 1.18, z_front))),
        "RTI": bm.verts.new(t2b((1.60, 1.18, z_front))),
        "RMI": bm.verts.new(t2b((1.60, 1.07, z_front))),
        "RBI": bm.verts.new(t2b((1.60, 0.00, z_front))),
        "RBO": bm.verts.new(t2b((1.73, 0.00, z_front))),
    }
    pts_b = {
        "LBO": bm.verts.new(t2b((-1.73, 0.00, z_back))),
        "LBI": bm.verts.new(t2b((-1.60, 0.00, z_back))),
        "LMI": bm.verts.new(t2b((-1.60, 1.07, z_back))),
        "LTI": bm.verts.new(t2b((-1.60, 1.18, z_back))),
        "LTO": bm.verts.new(t2b((-1.73, 1.18, z_back))),
        "RTO": bm.verts.new(t2b((1.73, 1.18, z_back))),
        "RTI": bm.verts.new(t2b((1.60, 1.18, z_back))),
        "RMI": bm.verts.new(t2b((1.60, 1.07, z_back))),
        "RBI": bm.verts.new(t2b((1.60, 0.00, z_back))),
        "RBO": bm.verts.new(t2b((1.73, 0.00, z_back))),
    }

    # Front quads
    bm.faces.new((pts_f["LBO"], pts_f["LBI"], pts_f["LMI"], pts_f["LTI"], pts_f["LTO"]))
    bm.faces.new((pts_f["LMI"], pts_f["RMI"], pts_f["RTI"], pts_f["LTI"]))
    bm.faces.new((pts_f["RBI"], pts_f["RBO"], pts_f["RTO"], pts_f["RTI"], pts_f["RMI"]))
    # Back quads
    bm.faces.new((pts_b["LTO"], pts_b["LTI"], pts_b["LMI"], pts_b["LBI"], pts_b["LBO"]))
    bm.faces.new((pts_b["LTI"], pts_b["RTI"], pts_b["RMI"], pts_b["LMI"]))
    bm.faces.new((pts_b["RMI"], pts_b["RTI"], pts_b["RTO"], pts_b["RBO"], pts_b["RBI"]))

    # Perimeter side walls
    loop_keys = ["LBO", "LTO", "LTI", "RTI", "RTO", "RBO", "RBI", "RMI", "LMI", "LBI"]
    for i in range(len(loop_keys)):
        k0 = loop_keys[i]
        k1 = loop_keys[(i + 1) % len(loop_keys)]
        bm.faces.new((pts_f[k0], pts_b[k0], pts_b[k1], pts_f[k1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Dissolve flat coplanar interior vertical edges between leg and top span so bevel sweeps smoothly
    dissolve_edges = []
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if e.link_faces[0].normal.dot(e.link_faces[1].normal) > 0.999:
                dissolve_edges.append(e)
    if dissolve_edges:
        bmesh.ops.dissolve_edges(bm, edges=dissolve_edges, use_verts=True)

    # Crisp soft waterfall bevel (~0.022 on main edges, slightly tighter on bottom foot edges for crisp floor contact)
    main_edges = [
        e
        for e in bm.edges
        if not (e.verts[0].co.z < 0.005 and e.verts[1].co.z < 0.005)
        and len(e.link_faces) == 2
        and e.link_faces[0].normal.dot(e.link_faces[1].normal) < 0.5
    ]
    bmesh.ops.bevel(
        bm,
        geom=main_edges,
        offset=0.022,
        offset_type="OFFSET",
        segments=4,
        profile=0.5,
        affect="EDGES",
        clamp_overlap=True,
    )
    foot_edges = [
        e
        for e in bm.edges
        if e.verts[0].co.z < 0.003
        and e.verts[1].co.z < 0.003
        and len(e.link_faces) == 2
        and e.link_faces[0].normal.dot(e.link_faces[1].normal) < 0.5
    ]
    if foot_edges:
        bmesh.ops.bevel(
            bm,
            geom=foot_edges,
            offset=0.005,
            offset_type="OFFSET",
            segments=2,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )

    return create_mesh_object("Waterfall_Desk", bm, mats["Blue_Desk"], box_uv_scale=0.35)


def build_lamp(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """2. Minimalist Blue L-Lamp at (-1.42, 1.18, -0.52) with warm-white underside diffuser."""
    lamp_root = make_empty("Desk_Lamp", pos=(-1.42, 1.18, -0.52))

    # Flat thin round base (bottom strictly at local y=0 -> world y=1.18)
    bm_base = bm_cylinder(0.112, 0.116, 0.016, center=(0.0, 0.008, 0.0), segments=40, bevel=0.004, bevel_segs=3)
    # Subtle stem collar
    bm_col = bm_cylinder(0.021, 0.026, 0.014, center=(0.0, 0.022, 0.0), segments=24, bevel=0.003)
    create_mesh_object("Lamp_Base", bm_base, mats["Cobalt_Satin"], parent=lamp_root)
    create_mesh_object("Lamp_Collar", bm_col, mats["Cobalt_Satin"], parent=lamp_root)

    # Slim vertical stem: r=0.015, h=0.62 rising cleanly to y=0.62
    bm_stem = bm_cylinder(0.015, 0.015, 0.62, center=(0.0, 0.31, 0.0), segments=24)
    create_mesh_object("Lamp_Stem", bm_stem, mats["Cobalt_Satin"], parent=lamp_root)

    # Crisp horizontal light bar extending right (+X)
    bm_bar = bm_box((0.36, 0.022, 0.036), center=(0.165, 0.622, 0.0), bevel=0.005, segments=3)
    create_mesh_object("Lamp_Bar", bm_bar, mats["Cobalt_Satin"], parent=lamp_root)

    # Subtle warm-white underside diffuser strip
    bm_diff = bm_box((0.31, 0.005, 0.018), center=(0.18, 0.610, 0.0), bevel=0.001, segments=1)
    create_mesh_object("Lamp_Diffuser", bm_diff, mats["Lamp_Diffuser"], parent=lamp_root)

    return lamp_root


def build_monitors(mats: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """3. Dual Cobalt-Blue Thin-Bezel Monitors at (-0.68, 1.66, -0.72) and (+0.68, 1.66, -0.72)."""
    monitors: list[bpy.types.Object] = []
    specs = [
        ("Monitor_Left", (-0.68, 1.66, -0.72), 0.042),
        ("Monitor_Right", (0.68, 1.66, -0.72), -0.042),
    ]
    w, h, d = 1.24, 0.74, 0.042
    bezel = 0.020
    chin = 0.026

    for name, pos, ry in specs:
        root = make_empty(name, pos=pos, rot_yxz=(0.0, ry, 0.0))

        # Outer cobalt-blue bezel frame built as an open picture frame around the screen recess
        bm_frame = bmesh.new()
        hw, hh = w * 0.5, h * 0.5
        iw, ih_top, ih_bot = hw - bezel, hh - bezel, -hh + chin

        # Back solid panel sits cleanly behind the screen (front at z = +0.004)
        back_d = d - 0.017
        b_back = bm_box((w, h, back_d), center=(0.0, 0.0, 0.004 - back_d * 0.5), bevel=0.006, segments=3)
        # Bezel frame strips extend forward from z=+0.004 to z=+d/2 (+0.021)
        fd = d * 0.5 - 0.004
        fz = 0.004 + fd * 0.5
        strips = [
            ((w, bezel, fd), (0.0, hh - bezel * 0.5, fz)),                   # Top bezel
            ((w, chin, fd), (0.0, -hh + chin * 0.5, fz)),                    # Bottom chin
            ((bezel, h - bezel - chin, fd), (-hw + bezel * 0.5, (ih_top + ih_bot) * 0.5, fz)),  # Left bezel
            ((bezel, h - bezel - chin, fd), (hw - bezel * 0.5, (ih_top + ih_bot) * 0.5, fz)),   # Right bezel
            ((w * 0.86, h * 0.76, 0.016), (0.0, 0.0, -d * 0.5 - 0.006)),     # Stepped slim rear bump
            ((0.15, 0.15, 0.018), (0.0, -0.04, -d * 0.5 - 0.016)),           # VESA mount boss
        ]
        # Build clean merged mesh from bezel boxes
        temp_objs = [b_back] + [bm_box(sz, center=ct, bevel=0.003, segments=2) for sz, ct in strips]
        for sub_bm in temp_objs:
            sub_mesh = bpy.data.meshes.new("_tmp")
            sub_bm.to_mesh(sub_mesh)
            sub_bm.free()
            bm_frame.from_mesh(sub_mesh)
            bpy.data.meshes.remove(sub_mesh)

        create_mesh_object(f"{name}_Chassis", bm_frame, mats["Cobalt_Satin"], parent=root, box_uv_scale=0.8)

        # Tapered rectangular cobalt-blue stand neck (sweeping from VESA mount to flat base at desk y=1.18 -> local y=-0.48)
        bm_stand = bmesh.new()
        # Neck loft from bottom (y=-0.466, z=-0.048, w=0.145, d=0.028) up to top (y=-0.02, z=-0.032, w=0.105, d=0.024)
        neck_rings = [
            (-0.468, -0.042, 0.148, 0.030),
            (-0.370, -0.048, 0.132, 0.028),
            (-0.160, -0.042, 0.114, 0.026),
            (-0.030, -0.030, 0.104, 0.024),
        ]
        v_rings = []
        for ny, nz, nw, nd in neck_rings:
            hx, hz = nw * 0.5, nd * 0.5
            pts = [(-hx, ny, nz - hz), (hx, ny, nz - hz), (hx, ny, nz + hz), (-hx, ny, nz + hz)]
            v_rings.append([bm_stand.verts.new(t2b(p)) for p in pts])
        for i in range(len(v_rings) - 1):
            r0, r1 = v_rings[i], v_rings[i + 1]
            for s in range(4):
                sn = (s + 1) % 4
                bm_stand.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
        bm_stand.faces.new(tuple(reversed(v_rings[0])))
        bm_stand.faces.new(tuple(v_rings[-1]))
        bmesh.ops.recalc_face_normals(bm_stand, faces=bm_stand.faces)
        bmesh.ops.bevel(bm_stand, geom=list(bm_stand.edges), offset=0.005, segments=2, affect="EDGES", clamp_overlap=True)
        create_mesh_object(f"{name}_StandNeck", bm_stand, mats["Cobalt_Satin"], parent=root)

        # Thin flat cobalt-blue base resting strictly at desk top (local y = 1.18 - 1.66 = -0.480)
        base_h = 0.014
        bm_base = bm_box((0.36, base_h, 0.22), center=(0.0, -0.480 + base_h * 0.5, -0.01), bevel=0.004, segments=3)
        create_mesh_object(f"{name}_Base", bm_base, mats["Cobalt_Satin"], parent=root)

        # Screen LCD quad with exact [0, 1] UVs sitting in front of back plate (z=+0.009) & recessed inside bezel
        bm_scr = bmesh.new()
        uv_layer = bm_scr.loops.layers.uv.new("UVMap")
        scr_z = 0.0095
        scr_verts = [
            bm_scr.verts.new(t2b((-iw, ih_bot, scr_z))),
            bm_scr.verts.new(t2b((iw, ih_bot, scr_z))),
            bm_scr.verts.new(t2b((iw, ih_top, scr_z))),
            bm_scr.verts.new(t2b((-iw, ih_top, scr_z))),
        ]
        f = bm_scr.faces.new(scr_verts)
        uv_coords = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for loop, uv in zip(f.loops, uv_coords):
            loop[uv_layer].uv = uv
        create_mesh_object(f"{name}_Screen", bm_scr, mats[f"{name}_Screen"], parent=root, smooth=False, box_uv_scale=None)
        monitors.append(root)

    return monitors


def build_keyboard_and_mouse(mats: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """4. Dark Slate-Blue Keyboard at (-0.04, 1.20, -0.05) and Mouse at (+0.56, 1.20, -0.04)."""
    # Keyboard chassis bottom front touches desk y=1.18, subtle 4-deg tilt -> center around y=1.20
    kb_root = make_empty("Keyboard", pos=(-0.04, 1.196, -0.05), rot_yxz=(math.radians(4.2), 0.0, 0.0))
    kb_w, kb_h, kb_d = 0.84, 0.024, 0.26

    bm_chassis = bm_box((kb_w, kb_h, kb_d), center=(0.0, 0.0, 0.0), bevel=0.006, segments=3)
    # Small underside rear foot bar touching y=1.18
    bm_foot = bm_box((kb_w * 0.88, 0.012, 0.025), center=(0.0, -0.012, -kb_d * 0.36), bevel=0.003, segments=2)
    m_tmp = bpy.data.meshes.new("_kbfoot")
    bm_foot.to_mesh(m_tmp)
    bm_foot.free()
    bm_chassis.from_mesh(m_tmp)
    bpy.data.meshes.remove(m_tmp)
    create_mesh_object("Keyboard_Chassis", bm_chassis, mats["Slate_Chassis"], parent=kb_root)

    # 4 sculpted keycap rows + spacebar/bottom row (merged cleanly into one keycap mesh)
    bm_keys = bmesh.new()
    key_y = kb_h * 0.5 + 0.0035
    key_h = 0.011
    usable_w = kb_w - 0.042
    row_z_start = -kb_d * 0.5 + 0.036
    row_pitch_z = 0.044

    # Rows 0..3: 4 crisp rows of sculpted beveled keycaps
    row_layouts = [
        [1.0] * 14 + [1.6],                          # Num/Fn row
        [1.4] + [1.0] * 12 + [1.2],                  # QWERTY
        [1.65] + [1.0] * 11 + [1.95],                # ASDF
        [2.1] + [1.0] * 10 + [2.5],                  # ZXCV
        [1.25, 1.25, 1.25, 6.2, 1.25, 1.25, 1.25, 1.95],  # Bottom modifiers + spacebar!
    ]
    for r_idx, weights in enumerate(row_layouts):
        total_w = sum(weights)
        gap = 0.0055
        avail = usable_w - gap * (len(weights) - 1)
        x_cur = -usable_w * 0.5
        z_row = row_z_start + r_idx * row_pitch_z
        for w_unit in weights:
            kw = avail * (w_unit / total_w)
            kx = x_cur + kw * 0.5
            # Slight tapered keycap profile
            kb = bm_box((kw, key_h, 0.034), center=(kx, key_y, z_row), bevel=0.0028, segments=2)
            m_k = bpy.data.meshes.new("_k")
            kb.to_mesh(m_k)
            kb.free()
            bm_keys.from_mesh(m_k)
            bpy.data.meshes.remove(m_k)
            x_cur += kw + gap

    create_mesh_object("Keyboard_Keycaps", bm_keys, mats["Slate_Keycap"], parent=kb_root)

    # Sculpted ergonomic wireless mouse at (+0.56, 1.20, -0.04) -> resting strictly on desk y=1.18
    mouse_root = make_empty("Mouse", pos=(0.56, 1.180, -0.04), rot_yxz=(0.0, -0.08, 0.0))
    bm_mouse = bmesh.new()
    bmesh.ops.create_uvsphere(bm_mouse, u_segments=28, v_segments=18, radius=1.0)
    for v in bm_mouse.verts:
        # Blender space: x=width, y=-z_three (front is -y), z=y_three (up)
        # Flatten bottom strictly at z=0, arch palm toward back (+y in Blender / -z in Three.js)
        vx, vy, vz = v.co.x, v.co.y, v.co.z
        if vz < 0.0:
            vz = vz * 0.04  # Flat base pad
        else:
            # Higher palm arch at back (vy > 0), sleek tapered buttons toward front (vy < 0)
            arch = 1.0 + 0.22 * vy - 0.14 * (vy ** 2)
            vz = vz * arch
        # Subtle ergonomic waist & rounded rear
        width_taper = 1.0 - 0.14 * max(0.0, -vy)
        v.co.x = vx * 0.056 * width_taper
        v.co.y = vy * 0.092
        v.co.z = max(0.0, (vz + 0.04) * 0.036)
    create_mesh_object("Mouse_Body", bm_mouse, mats["Slate_Keycap"], parent=mouse_root)

    # Scroll wheel peeking from top front of mouse
    bm_wheel = bm_cylinder(
        0.012, 0.012, 0.007, center=(0.0, 0.030, 0.042), segments=20, bevel=0.0015, rot_yxz=(0.0, 0.0, math.pi * 0.5)
    )
    create_mesh_object("Mouse_Wheel", bm_wheel, mats["Slate_Wheel"], parent=mouse_root)
    return [kb_root, mouse_root]


# ==============================================================================
# Chibi/Nendoroid Figurine Shared Head & Body Builders
# ==============================================================================

def build_chibi_head_with_face_uv(
    name: str,
    mat_head: bpy.types.Material,
    parent: bpy.types.Object,
    center_y: float = 0.305,
    rx: float = 0.090,
    ry: float = 0.079,
    rz: float = 0.082,
) -> bpy.types.Object:
    """Create a sculpted Nendoroid chibi head with front UV projection onto 512x512 face PNG."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0)

    for v in bm.verts:
        # Convert Blender vertex (x, y_b=-z_t, z_b=y_t) into Three.js local unit sphere coords
        tx, ty, tz = v.co.x, v.co.z, -v.co.y

        # Chibi cheek fullness & soft chin contour
        cheek_boost = 1.0 + 0.075 * math.exp(-((ty + 0.22) ** 2) / 0.18)
        chin_taper = 1.0 - 0.09 * max(0.0, -ty - 0.45)
        tx *= rx * cheek_boost * chin_taper
        ty *= ry
        tz *= rz

        # Gentle face flattening in front + tiny cute chibi nose bump
        if tz > 0.02:
            tz = 0.02 + (tz - 0.02) * 0.90
        nose = 0.0075 * math.exp(-((tx / 0.015) ** 2 + ((ty + 0.014) / 0.013) ** 2)) * max(0.0, tz / rz)
        tz += nose

        v.co = t2b((tx, center_y + ty, tz))

    # Cute rounded chibi ears tucked cleanly into the sides of the head
    for sx in (-1.0, 1.0):
        bm_ear = bmesh.new()
        bmesh.ops.create_uvsphere(bm_ear, u_segments=16, v_segments=12, radius=1.0)
        bmesh.ops.scale(bm_ear, vec=Vector((0.014, 0.012, 0.021)), verts=bm_ear.verts)
        bmesh.ops.translate(bm_ear, vec=t2b((sx * (rx * 0.97), center_y - 0.008, -0.003)), verts=bm_ear.verts)
        m_e = bpy.data.meshes.new("_ear")
        bm_ear.to_mesh(m_e)
        bm_ear.free()
        bm.from_mesh(m_e)
        bpy.data.meshes.remove(m_e)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Assign exact front UV projection to face texture (512x512)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    u_span = 0.168  # maps tx in [-0.084, +0.084] -> [0, 1]
    v_span = 0.156  # maps ty in [-0.078, +0.078] -> [0, 1]
    for f in bm.faces:
        # Check face normal & center in Three.js space
        fc = f.calc_center_median()
        tz_center = -fc.y
        fn_z = -f.normal.y
        if tz_center > 0.010 and fn_z > 0.08:
            for loop in f.loops:
                co = loop.vert.co
                tx, ty, tz = co.x, co.z - center_y, -co.y
                u = min(max(0.5 + tx / u_span, 0.02), 0.98)
                v = min(max(0.5 + ty / v_span, 0.02), 0.98)
                loop[uv_layer].uv = (u, v)
        else:
            # Map back/ears/crown safely to pure skin corner pixel
            for loop in f.loops:
                loop[uv_layer].uv = (0.04, 0.96)

    return create_mesh_object(f"{name}_Head", bm, mat_head, parent=parent, box_uv_scale=None)


def build_chibi_naruto(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """5. High-Detail Chibi/Nendoroid Naruto standing directly on desk at (-1.12, 1.18, -0.02), h~0.42."""
    root = make_empty("Naruto_Figurine", pos=(-1.12, 1.18, -0.02), rot_yxz=(0.0, 0.06, 0.0))

    # --- 1. Shinobi Sandals & Toes (flat bottom strictly at y=0.00 -> world y=1.18) ---
    bm_sandals = bmesh.new()
    bm_toes = bmesh.new()
    for sx in (-1.0, 1.0):
        fx = sx * 0.032
        # Flat sandal sole resting at y=0.00..0.011
        b_sole = bm_box((0.044, 0.011, 0.072), center=(fx, 0.0055, 0.006), bevel=0.004, segments=2, rot_yxz=(0.0, -sx * 0.08, 0.0))
        # Black shinobi ankle cuff/strap covering heel & instep (open front toe box)
        b_cuff = bm_cylinder(0.022, 0.024, 0.030, center=(fx, 0.023, -0.005), segments=20, bevel=0.003)
        # Exposed cute front toes
        b_toe = bm_box((0.032, 0.014, 0.024), center=(fx, 0.017, 0.028), bevel=0.006, segments=3, rot_yxz=(0.0, -sx * 0.08, 0.0))
        for src, dst in ((b_sole, bm_sandals), (b_cuff, bm_sandals), (b_toe, bm_toes)):
            mt = bpy.data.meshes.new("_n")
            src.to_mesh(mt)
            src.free()
            dst.from_mesh(mt)
            bpy.data.meshes.remove(mt)

    create_mesh_object("Naruto_Sandals", bm_sandals, mats["Naruto_Black"], parent=root)
    create_mesh_object("Naruto_Toes", bm_toes, mats["Naruto_Skin"], parent=root)

    # --- 2. Shippuden Orange Pants & Lower Jacket (clean unified torso without protruding waist pill) ---
    bm_orange = bmesh.new()
    for sx in (-1.0, 1.0):
        add_lofted_tube(
            bm_orange,
            [
                ((sx * 0.032, 0.032, -0.003), 0.024, 0.024),
                ((sx * 0.032, 0.068, -0.003), 0.028, 0.028),
                ((sx * 0.032, 0.115, -0.002), 0.027, 0.028),
            ],
            ring_segs=20,
        )

    # Smooth tapered orange lower jacket overlapping cleanly over top of pants (y=0.106..0.180)
    add_lofted_tube(
        bm_orange,
        [
            ((0.0, 0.106, -0.002), 0.056, 0.044),
            ((0.0, 0.138, -0.002), 0.057, 0.045),
            ((0.0, 0.180, -0.002), 0.059, 0.046),
        ],
        ring_segs=28,
    )

    # Organic tapered orange sleeves emerging cleanly from inside black shoulder caps (zero surface overlap)
    for sx in (-1.0, 1.0):
        add_lofted_tube(
            bm_orange,
            [
                ((sx * 0.054, 0.192, 0.002), 0.0205, 0.0205),
                ((sx * 0.068, 0.172, 0.007), 0.0220, 0.0220),
                ((sx * 0.084, 0.145, 0.013), 0.0210, 0.0210),
            ],
            ring_segs=20,
        )
    create_mesh_object("Naruto_OrangeSuit", bm_orange, mats["Naruto_Orange"], parent=root)

    # --- 3. Black Upper Jacket Yoke, Flared High Collar, Shoulder Caps, Wristbands & Thigh Strap ---
    bm_black = bmesh.new()
    # Black upper chest/shoulder yoke (0.176..0.222)
    add_lofted_tube(
        bm_black,
        [
            ((0.0, 0.176, -0.002), 0.060, 0.047),
            ((0.0, 0.202, -0.002), 0.061, 0.047),
            ((0.0, 0.221, -0.002), 0.050, 0.042),
        ],
        ring_segs=28,
    )
    # Flared standing high collar around neck
    add_lofted_tube(
        bm_black,
        [
            ((0.0, 0.214, -0.003), 0.043, 0.038),
            ((0.0, 0.232, -0.004), 0.046, 0.041),
            ((0.0, 0.244, -0.004), 0.049, 0.043),
        ],
        ring_segs=28,
    )
    # Black waist hem trim + right thigh ninja strap + pouch + black upper-shoulder caps + snug wristbands
    b_hem = bm_cylinder(0.0565, 0.0565, 0.010, center=(0.0, 0.109, -0.002), segments=28, bevel=0.0025)
    bmesh.ops.scale(b_hem, vec=Vector((1.0, 0.78, 1.0)), verts=b_hem.verts)
    b_strap = bm_cylinder(0.0295, 0.0295, 0.012, center=(0.032, 0.075, -0.003), segments=20)
    b_pouch = bm_box((0.014, 0.026, 0.022), center=(0.062, 0.075, -0.004), bevel=0.003)

    black_parts = [b_hem, b_strap, b_pouch]
    for sx in (-1.0, 1.0):
        # Smooth rounded black shoulder cap enveloping the top of the orange sleeve cleanly
        add_lofted_tube(
            bm_black,
            [
                ((sx * 0.042, 0.201, -0.001), 0.0245, 0.0245),
                ((sx * 0.057, 0.188, 0.002), 0.0240, 0.0240),
            ],
            ring_segs=20,
        )
        # Snug black wristband cuff meeting sleeve cleanly
        add_lofted_tube(
            bm_black,
            [
                ((sx * 0.083, 0.146, 0.013), 0.022, 0.022),
                ((sx * 0.089, 0.133, 0.016), 0.020, 0.020),
            ],
            ring_segs=20,
        )
    for src in black_parts:
        mt = bpy.data.meshes.new("_nb")
        src.to_mesh(mt)
        src.free()
        bm_black.from_mesh(mt)
        bpy.data.meshes.remove(mt)
    create_mesh_object("Naruto_BlackTrim", bm_black, mats["Naruto_Black"], parent=root)

    # Central silver zipper + pull tab + back red Uzumaki swirl badge
    bm_zip = bmesh.new()
    b_zip = bm_box((0.0055, 0.098, 0.006), center=(0.0, 0.166, 0.046), bevel=0.0015, segments=1)
    b_pull = bm_box((0.008, 0.013, 0.006), center=(0.0, 0.211, 0.048), bevel=0.0015, segments=1)
    for src in (b_zip, b_pull):
        mt = bpy.data.meshes.new("_nz")
        src.to_mesh(mt)
        src.free()
        bm_zip.from_mesh(mt)
        bpy.data.meshes.remove(mt)
    create_mesh_object("Naruto_Zipper", bm_zip, mats["Chrome"], parent=root)

    bm_swirl = bm_cylinder(0.016, 0.016, 0.005, center=(0.0, 0.175, -0.048), segments=20, rot_yxz=(math.pi * 0.5, 0.0, 0.0))
    create_mesh_object("Naruto_BackSwirl", bm_swirl, mats["Naruto_CrestRed"], parent=root)

    # Neck & cute chibi hands tucked snugly into wristband cuffs
    bm_skin = bmesh.new()
    b_neck = bm_cylinder(0.024, 0.026, 0.034, center=(0.0, 0.234, 0.0), segments=20)
    mt = bpy.data.meshes.new("_nn")
    b_neck.to_mesh(mt)
    b_neck.free()
    bm_skin.from_mesh(mt)
    bpy.data.meshes.remove(mt)
    for sx in (-1.0, 1.0):
        b_hand = bmesh.new()
        bmesh.ops.create_uvsphere(b_hand, u_segments=14, v_segments=10, radius=0.017)
        bmesh.ops.translate(b_hand, vec=t2b((sx * 0.092, 0.123, 0.018)), verts=b_hand.verts)
        mh = bpy.data.meshes.new("_nh")
        b_hand.to_mesh(mh)
        b_hand.free()
        bm_skin.from_mesh(mh)
        bpy.data.meshes.remove(mh)
    create_mesh_object("Naruto_NeckHands", bm_skin, mats["Naruto_Skin"], parent=root)

    # --- 4. Chibi Head with Painted Blue Eyes + Cheek Whiskers ---
    build_chibi_head_with_face_uv("Naruto", mats["Naruto_Face"], parent=root, center_y=0.305)

    # --- 5. Black Forehead Protector Band + Curved Brushed-Silver Konoha Plate ---
    bm_band = bmesh.new()
    # Curved wrap around head above eyebrows (y = 0.326 to 0.356)
    band_segs = 44
    for i in range(band_segs):
        a0 = 2.0 * math.pi * i / band_segs
        a1 = 2.0 * math.pi * (i + 1) / band_segs
        # Elliptical ring conforming snugly to head radius (rx~0.091, rz~0.083)
        rx_b, rz_b = 0.091, 0.082
        p00 = t2b((rx_b * math.sin(a0), 0.326, rz_b * math.cos(a0)))
        p10 = t2b((rx_b * math.sin(a1), 0.326, rz_b * math.cos(a1)))
        p11 = t2b((rx_b * math.sin(a1), 0.356, rz_b * math.cos(a1)))
        p01 = t2b((rx_b * math.sin(a0), 0.356, rz_b * math.cos(a0)))
        bm_band.faces.new([bm_band.verts.new(p) for p in (p00, p10, p11, p01)])
    bmesh.ops.solidify(bm_band, geom=list(bm_band.faces), thickness=0.008)
    # Two little black knot tails at back of headband
    add_curved_hair_lock(bm_band, (-0.01, 0.338, -0.082), (-0.025, 0.335, -0.105), (-0.032, 0.315, -0.118), (-0.036, 0.295, -0.125), 0.008, 0.006, squash_z=0.4)
    add_curved_hair_lock(bm_band, (0.01, 0.338, -0.082), (0.025, 0.332, -0.105), (0.034, 0.312, -0.115), (0.040, 0.292, -0.120), 0.008, 0.006, squash_z=0.4)
    create_mesh_object("Naruto_Headband", bm_band, mats["Naruto_Black"], parent=root)

    # Curved Konoha metal plate with explicit front UVs onto Konoha_Plate_Tex + 4 corner rivets
    bm_plate = bmesh.new()
    uv_p = bm_plate.loops.layers.uv.new("UVMap")
    p_cols, p_rows = 16, 4
    grid_v = []
    ang_span = 0.56  # radians half-span across front forehead
    for r in range(p_rows + 1):
        tv = r / p_rows
        y_p = 0.329 + tv * 0.024
        row = []
        for c in range(p_cols + 1):
            tu = c / p_cols
            ang = (tu - 0.5) * 2.0 * ang_span
            rad_x, rad_z = 0.0945, 0.0855
            row.append(bm_plate.verts.new(t2b((rad_x * math.sin(ang), y_p, rad_z * math.cos(ang)))))
        grid_v.append(row)
    for r in range(p_rows):
        for c in range(p_cols):
            f = bm_plate.faces.new((grid_v[r][c], grid_v[r][c + 1], grid_v[r + 1][c + 1], grid_v[r + 1][c]))
            uvs = [
                (c / p_cols, r / p_rows),
                ((c + 1) / p_cols, r / p_rows),
                ((c + 1) / p_cols, (r + 1) / p_rows),
                (c / p_cols, (r + 1) / p_rows),
            ]
            for lp, uv in zip(f.loops, uvs):
                lp[uv_p].uv = uv
    bmesh.ops.solidify(bm_plate, geom=list(bm_plate.faces), thickness=0.0045)
    # 4 corner silver rivets
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            ang = sx * 0.44
            ry_p = 0.341 + sy * 0.0075
            rx_p = 0.097 * math.sin(ang)
            rz_p = 0.088 * math.cos(ang)
            br = bmesh.new()
            bmesh.ops.create_uvsphere(br, u_segments=8, v_segments=6, radius=0.0022)
            bmesh.ops.translate(br, vec=t2b((rx_p, ry_p, rz_p)), verts=br.verts)
            mr = bpy.data.meshes.new("_rv")
            br.to_mesh(mr)
            br.free()
            bm_plate.from_mesh(mr)
            bpy.data.meshes.remove(mr)
    create_mesh_object("Naruto_KonohaPlate", bm_plate, mats["Konoha_Plate"], parent=root, box_uv_scale=None)

    # --- 6. Sculpted Golden-Yellow Spiky Hair (#F4C83F, 20+ curved tapered locks) ---
    bm_hair = bmesh.new()
    # Smooth golden hair dome tucked safely INSIDE headband radius (0.085, 0.076) so nothing pokes through band
    bmesh.ops.create_uvsphere(bm_hair, u_segments=32, v_segments=20, radius=1.0)
    for v in bm_hair.verts:
        tx, ty, tz = v.co.x, v.co.z, -v.co.y
        if tz > 0.010 and ty < 0.22:
            ty = 0.22
        scale_xy = 0.86 if ty < 0.35 and tz > -0.01 else 1.0
        v.co = t2b((tx * 0.088 * scale_xy, 0.334 + ty * 0.052, tz * 0.080 * scale_xy))

    # Top crown spiky sunburst locks (peaking around local y = 0.420 -> total height 0.42)
    crown_spikes = [
        ((0.00, 0.365, 0.01), (0.00, 0.395, 0.012), (-0.005, 0.410, 0.018), (-0.008, 0.420, 0.025), 0.026, 0.018),
        ((-0.032, 0.362, 0.01), (-0.052, 0.390, 0.015), (-0.068, 0.406, 0.020), (-0.078, 0.415, 0.022), 0.025, 0.017),
        ((0.032, 0.362, 0.01), (0.052, 0.390, 0.015), (0.068, 0.406, 0.020), (0.078, 0.415, 0.022), 0.025, 0.017),
        ((-0.058, 0.352, 0.005), (-0.086, 0.376, 0.008), (-0.106, 0.390, 0.010), (-0.118, 0.396, 0.012), 0.024, 0.016),
        ((0.058, 0.352, 0.005), (0.086, 0.376, 0.008), (0.106, 0.390, 0.010), (0.118, 0.396, 0.012), 0.024, 0.016),
        ((-0.020, 0.362, 0.038), (-0.030, 0.388, 0.048), (-0.036, 0.402, 0.058), (-0.042, 0.409, 0.068), 0.022, 0.015),
        ((0.020, 0.362, 0.038), (0.030, 0.388, 0.048), (0.036, 0.402, 0.058), (0.042, 0.409, 0.068), 0.022, 0.015),
        ((0.00, 0.362, 0.042), (0.00, 0.388, 0.055), (0.004, 0.400, 0.068), (0.008, 0.406, 0.076), 0.022, 0.014),
    ]
    # Lateral spikes fanning dynamically above ears & back
    side_back_spikes = [
        ((-0.076, 0.338, 0.00), (-0.105, 0.352, 0.00), (-0.122, 0.356, 0.002), (-0.130, 0.350, 0.005), 0.022, 0.014),
        ((0.076, 0.338, 0.00), (0.105, 0.352, 0.00), (0.122, 0.356, 0.002), (0.130, 0.350, 0.005), 0.022, 0.014),
        ((-0.078, 0.322, -0.02), (-0.105, 0.325, -0.026), (-0.120, 0.318, -0.024), (-0.125, 0.305, -0.018), 0.020, 0.013),
        ((0.078, 0.322, -0.02), (0.105, 0.325, -0.026), (0.120, 0.318, -0.024), (0.125, 0.305, -0.018), 0.020, 0.013),
        ((-0.042, 0.360, -0.038), (-0.062, 0.382, -0.058), (-0.076, 0.392, -0.076), (-0.084, 0.396, -0.088), 0.025, 0.017),
        ((0.042, 0.360, -0.038), (0.062, 0.382, -0.058), (0.076, 0.392, -0.076), (0.084, 0.396, -0.088), 0.025, 0.017),
        ((0.00, 0.362, -0.045), (0.00, 0.384, -0.068), (0.00, 0.395, -0.088), (0.00, 0.398, -0.100), 0.026, 0.017),
        ((-0.055, 0.320, -0.058), (-0.075, 0.318, -0.085), (-0.085, 0.305, -0.102), (-0.088, 0.290, -0.112), 0.023, 0.015),
        ((0.055, 0.320, -0.058), (0.075, 0.318, -0.085), (0.085, 0.305, -0.102), (0.088, 0.290, -0.112), 0.023, 0.015),
        ((0.00, 0.315, -0.065), (0.00, 0.308, -0.092), (0.00, 0.292, -0.108), (0.00, 0.275, -0.114), 0.024, 0.015),
    ]
    # Front sideburn tufts framing cheeks below headband temples
    front_sideburns = [
        ((-0.082, 0.326, 0.032), (-0.094, 0.305, 0.042), (-0.094, 0.285, 0.048), (-0.086, 0.268, 0.052), 0.014, 0.010),
        ((0.082, 0.326, 0.032), (0.094, 0.305, 0.042), (0.094, 0.285, 0.048), (0.086, 0.268, 0.052), 0.014, 0.010),
        ((-0.066, 0.327, 0.058), (-0.074, 0.314, 0.066), (-0.076, 0.302, 0.068), (-0.073, 0.292, 0.068), 0.011, 0.008),
        ((0.066, 0.327, 0.058), (0.074, 0.314, 0.066), (0.076, 0.302, 0.068), (0.073, 0.292, 0.068), 0.011, 0.008),
    ]

    for p0, p1, p2, p3, rb, rm in crown_spikes + side_back_spikes + front_sideburns:
        add_curved_hair_lock(bm_hair, p0, p1, p2, p3, rb, rm, squash_z=0.56, steps=8, ring_segs=8)

    create_mesh_object("Naruto_Hair", bm_hair, mats["Naruto_Hair"], parent=root)
    return root


def build_chibi_killua(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """6. High-Detail Chibi/Nendoroid Killua standing directly on desk at (+1.22, 1.18, -0.02), h~0.42."""
    root = make_empty("Killua_Figurine", pos=(1.22, 1.18, -0.02), rot_yxz=(0.0, -0.08, 0.0))

    # --- 1. Blue-and-White Chibi Sneakers (flat soles strictly at y=0.00 -> world y=1.18) ---
    bm_soles = bmesh.new()
    bm_upper = bmesh.new()
    bm_socks = bmesh.new()
    for sx in (-1.0, 1.0):
        fx = sx * 0.032
        rot_f = (0.0, -sx * 0.06, 0.0)
        # Thick white sneaker outsole + smooth rounded white toe cap + tiny white lace bars
        b_sole = bm_box((0.044, 0.011, 0.075), center=(fx, 0.0055, 0.007), bevel=0.004, segments=3, rot_yxz=rot_f)
        b_toecap = bm_box((0.038, 0.013, 0.025), center=(fx, 0.014, 0.030), bevel=0.0055, segments=3, rot_yxz=rot_f)
        b_up = bm_box((0.040, 0.022, 0.052), center=(fx, 0.021, -0.001), bevel=0.007, segments=3, rot_yxz=rot_f)
        b_lace1 = bm_box((0.020, 0.003, 0.004), center=(fx, 0.033, 0.012), bevel=0.001, rot_yxz=rot_f)
        b_lace2 = bm_box((0.020, 0.003, 0.004), center=(fx, 0.033, 0.002), bevel=0.001, rot_yxz=rot_f)
        # White folded sock cuff
        b_sock = bm_cylinder(0.020, 0.021, 0.024, center=(fx, 0.042, -0.003), segments=20, bevel=0.003)
        for src, dst in (
            (b_sole, bm_soles),
            (b_toecap, bm_soles),
            (b_lace1, bm_soles),
            (b_lace2, bm_soles),
            (b_up, bm_upper),
            (b_sock, bm_socks),
        ):
            mt = bpy.data.meshes.new("_ks")
            src.to_mesh(mt)
            src.free()
            dst.from_mesh(mt)
            bpy.data.meshes.remove(mt)

    create_mesh_object("Killua_SneakerWhite", bm_soles, mats["Killua_White"], parent=root)
    create_mesh_object("Killua_SneakerBlue", bm_upper, mats["Killua_SneakerBlue"], parent=root)
    create_mesh_object("Killua_Socks", bm_socks, mats["Killua_White"], parent=root)

    # --- 2. Legs, Hands & Neck (Pale Skin) ---
    bm_skin = bmesh.new()
    for sx in (-1.0, 1.0):
        b_leg = bm_cylinder(0.018, 0.019, 0.040, center=(sx * 0.032, 0.070, -0.003), segments=18)
        mt = bpy.data.meshes.new("_kl")
        b_leg.to_mesh(mt)
        b_leg.free()
        bm_skin.from_mesh(mt)
        bpy.data.meshes.remove(mt)

        b_hand = bmesh.new()
        bmesh.ops.create_uvsphere(b_hand, u_segments=14, v_segments=10, radius=0.017)
        bmesh.ops.translate(b_hand, vec=t2b((sx * 0.092, 0.123, 0.016)), verts=b_hand.verts)
        mh = bpy.data.meshes.new("_kh")
        b_hand.to_mesh(mh)
        b_hand.free()
        bm_skin.from_mesh(mh)
        bpy.data.meshes.remove(mh)

    b_neck = bm_cylinder(0.023, 0.025, 0.032, center=(0.0, 0.232, 0.0), segments=20)
    mn = bpy.data.meshes.new("_kn")
    b_neck.to_mesh(mn)
    b_neck.free()
    bm_skin.from_mesh(mn)
    bpy.data.meshes.remove(mn)
    create_mesh_object("Killua_SkinParts", bm_skin, mats["Killua_Skin"], parent=root)

    # --- 3. Dark Navy Shorts, Undershirt Long Sleeves & Turtleneck Collar ---
    bm_navy = bmesh.new()
    for sx in (-1.0, 1.0):
        # Loose dark navy shorts legs overlapping cleanly below white shirt hem
        add_lofted_tube(
            bm_navy,
            [
                ((sx * 0.032, 0.082, -0.003), 0.030, 0.030),
                ((sx * 0.032, 0.120, -0.002), 0.029, 0.029),
            ],
            ring_segs=22,
        )
        # Sleek dark navy long-sleeve undershirt forearms tucked smoothly into white sleeves
        add_lofted_tube(
            bm_navy,
            [
                ((sx * 0.068, 0.178, 0.005), 0.0185, 0.0185),
                ((sx * 0.080, 0.155, 0.011), 0.0180, 0.0180),
                ((sx * 0.089, 0.132, 0.016), 0.0170, 0.0170),
            ],
            ring_segs=20,
        )

    b_shorts_pelvis = bm_cylinder(0.048, 0.050, 0.032, center=(0.0, 0.112, -0.002), segments=28, bevel=0.006)
    bmesh.ops.scale(b_shorts_pelvis, vec=Vector((1.02, 0.74, 1.0)), verts=b_shorts_pelvis.verts)
    # Dark navy inner turtleneck collar peeking cleanly inside white collar
    add_lofted_tube(
        bm_navy,
        [
            ((0.0, 0.214, -0.002), 0.036, 0.032),
            ((0.0, 0.242, -0.002), 0.038, 0.034),
        ],
        ring_segs=24,
    )
    # Crisp dark navy upper collar trim rim around white shirt collar
    add_lofted_tube(
        bm_navy,
        [
            ((0.0, 0.228, -0.003), 0.047, 0.041),
            ((0.0, 0.236, -0.003), 0.0485, 0.042),
        ],
        ring_segs=26,
    )
    mt_sp = bpy.data.meshes.new("_knvp")
    b_shorts_pelvis.to_mesh(mt_sp)
    b_shorts_pelvis.free()
    bm_navy.from_mesh(mt_sp)
    bpy.data.meshes.remove(mt_sp)
    create_mesh_object("Killua_NavyClothing", bm_navy, mats["Killua_Navy"], parent=root)

    # --- 4. White High-Collar Short-Sleeve Shirt (smoothly draped over shorts waist) ---
    bm_white = bmesh.new()
    add_lofted_tube(
        bm_white,
        [
            ((0.0, 0.118, -0.002), 0.057, 0.044),
            ((0.0, 0.165, -0.002), 0.058, 0.045),
            ((0.0, 0.214, -0.002), 0.054, 0.043),
        ],
        ring_segs=28,
    )
    add_lofted_tube(
        bm_white,
        [
            ((0.0, 0.212, -0.003), 0.043, 0.038),
            ((0.0, 0.230, -0.003), 0.047, 0.041),
        ],
        ring_segs=26,
    )
    for sx in (-1.0, 1.0):
        add_lofted_tube(
            bm_white,
            [
                ((sx * 0.048, 0.206, 0.000), 0.023, 0.023),
                ((sx * 0.062, 0.188, 0.004), 0.024, 0.024),
                ((sx * 0.074, 0.168, 0.008), 0.024, 0.024),
            ],
            ring_segs=20,
        )
    create_mesh_object("Killua_WhiteShirt", bm_white, mats["Killua_White"], parent=root)

    # --- 5. Chibi Head with Painted Sapphire Eyes + Smirk ---
    build_chibi_head_with_face_uv("Killua", mats["Killua_Face"], parent=root, center_y=0.305)

    # --- 6. Fluffy Spiky Silver-White Hair (#E5ECF6, 26+ multi-layered locks + wispy front bangs!) ---
    bm_hair = bmesh.new()
    # Smooth silver-white hair cap covering skull seamlessly without gaps behind front bangs
    bmesh.ops.create_uvsphere(bm_hair, u_segments=32, v_segments=20, radius=1.0)
    for v in bm_hair.verts:
        tx, ty, tz = v.co.x, v.co.z, -v.co.y
        if tz > 0.012:
            if ty < 0.18:
                ty = 0.18
            # Taper front forehead rim softly inward into the head so bangs drape cleanly over it
            if ty < 0.38:
                tz *= 0.90
        v.co = t2b((tx * 0.091, 0.328 + ty * 0.058, tz * 0.084))

    # Layer 1: Dramatic outer fluffy crown spikes sweeping upward & outward (reaching y=0.420)
    outer_spikes = [
        ((0.00, 0.365, 0.012), (-0.008, 0.396, 0.015), (-0.012, 0.412, 0.018), (-0.015, 0.420, 0.022), 0.026, 0.018),
        ((-0.032, 0.362, 0.010), (-0.058, 0.392, 0.012), (-0.076, 0.408, 0.015), (-0.088, 0.416, 0.016), 0.026, 0.018),
        ((0.032, 0.362, 0.010), (0.058, 0.392, 0.012), (0.076, 0.408, 0.015), (0.088, 0.416, 0.016), 0.026, 0.018),
        ((-0.060, 0.352, 0.005), (-0.094, 0.376, 0.006), (-0.116, 0.388, 0.008), (-0.128, 0.392, 0.010), 0.025, 0.017),
        ((0.060, 0.352, 0.005), (0.094, 0.376, 0.006), (0.116, 0.388, 0.008), (0.128, 0.392, 0.010), 0.025, 0.017),
        ((-0.078, 0.336, 0.000), (-0.112, 0.348, 0.000), (-0.132, 0.348, 0.002), (-0.142, 0.340, 0.005), 0.024, 0.016),
        ((0.078, 0.336, 0.000), (0.112, 0.348, 0.000), (0.132, 0.348, 0.002), (0.142, 0.340, 0.005), 0.024, 0.016),
        ((-0.082, 0.312, -0.012), (-0.112, 0.312, -0.016), (-0.126, 0.302, -0.014), (-0.132, 0.288, -0.010), 0.022, 0.014),
        ((0.082, 0.312, -0.012), (0.112, 0.312, -0.016), (0.126, 0.302, -0.014), (0.132, 0.288, -0.010), 0.022, 0.014),
    ]
    # Layer 2: Upper-front & back fluffy volumetric locks
    mid_back_spikes = [
        ((-0.025, 0.362, 0.042), (-0.042, 0.388, 0.056), (-0.055, 0.398, 0.068), (-0.064, 0.400, 0.076), 0.023, 0.015),
        ((0.025, 0.362, 0.042), (0.042, 0.388, 0.056), (0.055, 0.398, 0.068), (0.064, 0.400, 0.076), 0.023, 0.015),
        ((0.00, 0.362, 0.046), (0.005, 0.390, 0.060), (0.010, 0.400, 0.074), (0.014, 0.402, 0.084), 0.024, 0.015),
        ((-0.045, 0.358, -0.036), (-0.070, 0.382, -0.058), (-0.088, 0.390, -0.078), (-0.098, 0.392, -0.090), 0.026, 0.017),
        ((0.045, 0.358, -0.036), (0.070, 0.382, -0.058), (0.088, 0.390, -0.078), (0.098, 0.392, -0.090), 0.026, 0.017),
        ((0.00, 0.360, -0.044), (0.00, 0.386, -0.068), (0.00, 0.396, -0.090), (0.00, 0.398, -0.104), 0.027, 0.018),
        ((-0.062, 0.320, -0.056), (-0.088, 0.318, -0.082), (-0.102, 0.305, -0.100), (-0.108, 0.288, -0.108), 0.024, 0.015),
        ((0.062, 0.320, -0.056), (0.088, 0.318, -0.082), (0.102, 0.305, -0.100), (0.108, 0.288, -0.108), 0.024, 0.015),
        ((-0.025, 0.305, -0.065), (-0.036, 0.295, -0.092), (-0.040, 0.278, -0.106), (-0.040, 0.260, -0.110), 0.023, 0.014),
        ((0.025, 0.305, -0.065), (0.036, 0.295, -0.092), (0.040, 0.278, -0.106), (0.040, 0.260, -0.110), 0.023, 0.014),
        ((-0.075, 0.285, -0.035), (-0.094, 0.275, -0.045), (-0.102, 0.260, -0.045), (-0.100, 0.245, -0.040), 0.018, 0.012),
        ((0.075, 0.285, -0.035), (0.094, 0.275, -0.045), (0.102, 0.260, -0.045), (0.100, 0.245, -0.040), 0.018, 0.012),
    ]
    # Layer 3: Wispy front bangs sweeping seamlessly from crown down across forehead & framing cheeks
    front_bangs = [
        ((0.000, 0.376, 0.042), (-0.004, 0.362, 0.078), (-0.006, 0.336, 0.088), (-0.002, 0.312, 0.086), 0.018, 0.011),
        ((-0.026, 0.374, 0.040), (-0.036, 0.358, 0.074), (-0.038, 0.334, 0.082), (-0.032, 0.315, 0.080), 0.017, 0.010),
        ((0.026, 0.374, 0.040), (0.036, 0.358, 0.074), (0.038, 0.334, 0.082), (0.032, 0.315, 0.080), 0.017, 0.010),
        ((-0.014, 0.376, 0.044), (-0.018, 0.356, 0.080), (-0.020, 0.330, 0.086), (-0.016, 0.308, 0.084), 0.013, 0.008),
        ((0.014, 0.376, 0.044), (0.018, 0.356, 0.080), (0.020, 0.330, 0.086), (0.016, 0.308, 0.084), 0.013, 0.008),
        ((-0.056, 0.364, 0.036), (-0.068, 0.340, 0.066), (-0.070, 0.312, 0.068), (-0.064, 0.288, 0.065), 0.018, 0.011),
        ((0.056, 0.364, 0.036), (0.068, 0.340, 0.066), (0.070, 0.312, 0.068), (0.064, 0.288, 0.065), 0.018, 0.011),
        ((-0.076, 0.342, 0.024), (-0.088, 0.312, 0.044), (-0.088, 0.282, 0.046), (-0.080, 0.262, 0.044), 0.018, 0.011),
        ((0.076, 0.342, 0.024), (0.088, 0.312, 0.044), (0.088, 0.282, 0.046), (0.080, 0.262, 0.044), 0.018, 0.011),
    ]

    for p0, p1, p2, p3, rb, rm in outer_spikes + mid_back_spikes + front_bangs:
        add_curved_hair_lock(bm_hair, p0, p1, p2, p3, rb, rm, squash_z=0.58, steps=8, ring_segs=8)

    create_mesh_object("Killua_Hair", bm_hair, mats["Killua_Hair"], parent=root)
    return root


# ==============================================================================
# Gibson Les Paul + A-Frame Stand
# ==============================================================================

def _les_paul_outline_points(n_samples: int = 72) -> list[tuple[float, float]]:
    """Generate smooth authentic single-cutaway Gibson Les Paul (x, y) outline in guitar local coords.

    Origin (0, 0) is bottom strap-button center; body height ~0.62, lower bout width ~0.48.
    +X is treble/cutaway horn side; -X is bass/toggle shoulder side.
    """
    segments = [
        # Bottom center -> lower-right bout -> treble waist
        ((0.000, 0.000), (0.145, -0.004), (0.245, 0.080), (0.240, 0.195)),
        ((0.240, 0.195), (0.236, 0.280), (0.155, 0.320), (0.152, 0.378)),
        # Waist -> fuller rounded Les Paul cutaway horn -> inner cutaway pocket -> treble neck heel
        ((0.152, 0.378), (0.152, 0.432), (0.198, 0.482), (0.164, 0.540)),
        ((0.164, 0.540), (0.142, 0.562), (0.116, 0.525), (0.104, 0.495)),
        ((0.104, 0.495), (0.090, 0.476), (0.062, 0.488), (0.042, 0.535)),
        # Across neck pocket to bass shoulder
        ((0.042, 0.535), (0.015, 0.558), (-0.015, 0.562), (-0.042, 0.558)),
        # Bass upper bout -> waist -> lower-left bout -> bottom center
        ((-0.042, 0.558), (-0.115, 0.556), (-0.195, 0.500), (-0.184, 0.445)),
        ((-0.184, 0.445), (-0.176, 0.405), (-0.150, 0.388), (-0.152, 0.365)),
        ((-0.152, 0.365), (-0.156, 0.312), (-0.236, 0.275), (-0.240, 0.195)),
        ((-0.240, 0.195), (-0.245, 0.080), (-0.145, -0.004), (0.000, 0.000)),
    ]
    pts: list[tuple[float, float]] = []
    per_seg = max(4, n_samples // len(segments))
    for p0, p1, p2, p3 in segments:
        v0, v1, v2, v3 = Vector((*p0, 0)), Vector((*p1, 0)), Vector((*p2, 0)), Vector((*p3, 0))
        for i in range(per_seg):
            t = i / per_seg
            p = eval_bezier3(v0, v1, v2, v3, t)
            pts.append((p.x, p.y))
    return pts


def _pickguard_outline_points() -> list[tuple[float, float]]:
    """Curved cream Les Paul pickguard silhouette hugging the treble pickups & cutaway."""
    segments = [
        ((0.066, 0.432), (0.102, 0.452), (0.138, 0.422), (0.152, 0.372)),
        ((0.152, 0.372), (0.162, 0.326), (0.146, 0.270), (0.114, 0.258)),
        ((0.114, 0.258), (0.088, 0.254), (0.070, 0.274), (0.067, 0.308)),
        ((0.067, 0.308), (0.065, 0.342), (0.064, 0.396), (0.066, 0.432)),
    ]
    pts: list[tuple[float, float]] = []
    for p0, p1, p2, p3 in segments:
        v0, v1, v2, v3 = Vector((*p0, 0)), Vector((*p1, 0)), Vector((*p2, 0)), Vector((*p3, 0))
        for i in range(8):
            p = eval_bezier3(v0, v1, v2, v3, i / 8.0)
            pts.append((p.x, p.y))
    return pts


def build_guitar_and_stand(mats: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """7. Glossy Cherry-Red Carved-Top Gibson Les Paul + Black Tubular A-Frame Stand at (2.08, 0.00, 0.16)."""
    # Stand + Guitar shared horizontal angle facing slightly right/camera so front face reads cleanly
    stand_ry = 0.08
    guitar_lean = -0.185  # ~10.6 deg leaning back onto A-frame cradle

    stand_root = make_empty("Guitar_Stand", pos=(2.08, 0.00, 0.16), rot_yxz=(0.0, stand_ry, 0.0))

    # --- A-Frame Tubular Stand (bottom strictly at y=0.00) ---
    # 4 foot points on floor y=foot_r (with burgundy foot caps reaching down strictly to y=0.00)
    tube_r = 0.0135
    cap_r = 0.0175
    foot_y = cap_r
    p_apex = (0.0, 0.495, -0.055)
    feet = {
        "FL": (-0.215, foot_y, 0.145),
        "FR": (0.215, foot_y, 0.145),
        "BL": (-0.215, foot_y, -0.220),
        "BR": (0.215, foot_y, -0.220),
    }
    bm_stand = bmesh.new()
    bm_burgundy = bmesh.new()

    def _merge(src: bmesh.types.BMesh, dst: bmesh.types.BMesh) -> None:
        m = bpy.data.meshes.new("_g")
        src.to_mesh(m)
        src.free()
        dst.from_mesh(m)
        bpy.data.meshes.remove(m)

    # Slanted A-frame legs
    for k in ("FL", "FR", "BL", "BR"):
        fx, fy, fz = feet[k]
        # Connect near apex side joints
        sx = -0.032 if "L" in k else 0.032
        _merge(bm_capsule_bar(feet[k], (sx, p_apex[1], p_apex[2]), tube_r, segments=16), bm_stand)
        # Burgundy-red rubber foot sleeve/cap resting strictly at y=0.00
        _merge(bm_cylinder(cap_r, cap_r * 1.04, 0.044, center=(fx, 0.022, fz), segments=20, bevel=0.004), bm_burgundy)

    # Top hinge yoke block + rear spreader crossbar
    _merge(bm_box((0.11, 0.045, 0.055), center=p_apex, bevel=0.008, segments=3), bm_stand)
    # Burgundy-red rubber backrest bumper pad on front of apex where guitar back rests
    _merge(bm_box((0.10, 0.042, 0.024), center=(0.0, 0.495, -0.022), bevel=0.006, segments=2), bm_burgundy)

    # Two curved forward cradle arms supporting guitar lower bout around y=0.145
    for sx in (-1.0, 1.0):
        arm_x = sx * 0.106
        _merge(bm_capsule_bar((sx * 0.172, 0.138, 0.052), (arm_x, 0.132, 0.116), tube_r, segments=14), bm_stand)
        _merge(bm_capsule_bar((arm_x, 0.132, 0.116), (arm_x, 0.136, 0.186), tube_r, segments=14), bm_stand)
        _merge(bm_capsule_bar((arm_x, 0.136, 0.186), (arm_x, 0.162, 0.210), tube_r, segments=14), bm_stand)
        # Burgundy-red rubber cradle sleeve & front bumper tip
        _merge(bm_capsule_bar((arm_x, 0.134, 0.124), (arm_x, 0.136, 0.184), cap_r * 0.94, segments=16), bm_burgundy)
        _merge(bm_cylinder(cap_r * 0.92, cap_r * 0.92, 0.032, center=(arm_x, 0.160, 0.208), segments=16, bevel=0.004, rot_yxz=(-0.6, 0.0, 0.0)), bm_burgundy)

    create_mesh_object("Guitar_Stand_Frame", bm_stand, mats["Stand_Black"], parent=stand_root)
    create_mesh_object("Guitar_Stand_BurgundyPads", bm_burgundy, mats["Stand_Burgundy"], parent=stand_root)

    # --- Gibson Les Paul Body + Neck + Headstock ---
    # Seated neatly in cradle arms around local (0, 0.138, 0.108) leaning back onto apex backrest
    guitar_root = make_empty(
        "Gibson_Les_Paul",
        pos=(0.0, 0.142, 0.106),
        rot_yxz=(guitar_lean, 0.0, 0.0),
        parent=stand_root,
    )

    outline = _les_paul_outline_points(80)
    n_pts = len(outline)
    cx = sum(p[0] for p in outline) / n_pts
    cy = sum(p[1] for p in outline) / n_pts

    # 1. Carved-Top Body (Gibson_Red): back slab + concentric smoothly arched carved top!
    bm_body = bmesh.new()
    z_back = -0.056
    z_rim = 0.000
    z_arch_peak = 0.024

    back_ring = [bm_body.verts.new(t2b((x, y, z_back))) for x, y in outline]
    rim_ring = [bm_body.verts.new(t2b((x, y, z_rim))) for x, y in outline]

    # Carved top concentric contour rings from perimeter (s=1.0) toward center ridge (s=0.08)
    arch_scales = [0.88, 0.72, 0.54, 0.34, 0.14]
    top_rings = [rim_ring]
    for s in arch_scales:
        # Smooth cosine bell carve profile: zero slope at edge & smooth dome at center
        u = 1.0 - s
        z_ring = z_rim + z_arch_peak * (0.5 - 0.5 * math.cos(math.pi * min(1.0, u * 1.12)))
        ring = []
        for x, y in outline:
            # Bias center toward bridge/pickup centerline (x=0, y=0.31)
            rx = cx * 0.2 + (x - cx * 0.2) * s
            ry = 0.28 + (y - 0.28) * s
            ring.append(bm_body.verts.new(t2b((rx, ry, z_ring))))
        top_rings.append(ring)

    v_top_center = bm_body.verts.new(t2b((0.0, 0.28, z_rim + z_arch_peak)))
    v_back_center = bm_body.verts.new(t2b((0.0, 0.28, z_back)))

    # Side walls
    for i in range(n_pts):
        inext = (i + 1) % n_pts
        bm_body.faces.new((back_ring[i], back_ring[inext], rim_ring[inext], rim_ring[i]))
        bm_body.faces.new((v_back_center, back_ring[inext], back_ring[i]))

    # Carved top quad bands + center fan
    for r_idx in range(len(top_rings) - 1):
        r0, r1 = top_rings[r_idx], top_rings[r_idx + 1]
        for i in range(n_pts):
            inext = (i + 1) % n_pts
            bm_body.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
    last_top = top_rings[-1]
    for i in range(n_pts):
        inext = (i + 1) % n_pts
        bm_body.faces.new((last_top[i], last_top[inext], v_top_center))

    bmesh.ops.recalc_face_normals(bm_body, faces=bm_body.faces)
    # Soft bevel on back rim only so carved top meets cream binding cleanly
    back_edges = [e for e in bm_body.edges if all(abs(v.co.y - (-z_back)) < 1e-4 for v in e.verts)]
    bmesh.ops.bevel(bm_body, geom=back_edges, offset=0.005, segments=2, affect="EDGES", clamp_overlap=True)
    create_mesh_object("Gibson_Body", bm_body, mats["Gibson_Red"], parent=guitar_root, box_uv_scale=1.2)

    # 2. Cream Top Binding + Cream Pickguard + Pickup Rings + Switch Washer + Fretboard Binding
    bm_cream = bmesh.new()

    # Cream binding strip hugging exact top silhouette edge
    bind_outer = []
    bind_inner_top = []
    bind_outer_bot = []
    bind_inner_bot = []
    for i in range(n_pts):
        x, y = outline[i]
        # Compute inward 2D normal from neighbors
        xp, yp = outline[(i - 1) % n_pts]
        xn, yn = outline[(i + 1) % n_pts]
        tx, ty = xn - xp, yn - yp
        nx, ny = -ty, tx
        l = math.hypot(nx, ny) + 1e-8
        nx, ny = nx / l, ny / l
        # Check orientation toward center (0, 0.28)
        if nx * (0.0 - x) + ny * (0.28 - y) < 0.0:
            nx, ny = -nx, -ny
        bw = 0.0045
        bind_outer.append(bm_cream.verts.new(t2b((x + nx * (-0.0008), y + ny * (-0.0008), z_rim + 0.0018))))
        bind_inner_top.append(bm_cream.verts.new(t2b((x + nx * bw, y + ny * bw, z_rim + 0.0020))))
        bind_outer_bot.append(bm_cream.verts.new(t2b((x + nx * (-0.0008), y + ny * (-0.0008), z_rim - 0.0050))))
        bind_inner_bot.append(bm_cream.verts.new(t2b((x + nx * bw, y + ny * bw, z_rim - 0.0050))))
    for i in range(n_pts):
        inext = (i + 1) % n_pts
        bm_cream.faces.new((bind_outer[i], bind_outer[inext], bind_inner_top[inext], bind_inner_top[i]))
        bm_cream.faces.new((bind_outer_bot[i], bind_outer_bot[inext], bind_outer[inext], bind_outer[i]))
        bm_cream.faces.new((bind_inner_top[i], bind_inner_top[inext], bind_inner_bot[inext], bind_inner_bot[i]))

    # Curved Cream Pickguard
    pg_pts = _pickguard_outline_points()
    pg_n = len(pg_pts)
    pg_z0, pg_z1 = 0.022, 0.0265
    pg_bot = [bm_cream.verts.new(t2b((x, y, pg_z0))) for x, y in pg_pts]
    pg_top = [bm_cream.verts.new(t2b((x, y, pg_z1))) for x, y in pg_pts]
    bm_cream.faces.new(pg_top)
    bm_cream.faces.new(list(reversed(pg_bot)))
    for i in range(pg_n):
        inext = (i + 1) % pg_n
        bm_cream.faces.new((pg_bot[i], pg_bot[inext], pg_top[inext], pg_top[i]))

    # Cream humbucker mounting rings (neck y=0.452, bridge y=0.326)
    for py, ph_z in ((0.452, 0.022), (0.326, 0.026)):
        _merge(bm_box((0.126, 0.064, 0.011), center=(0.0, py, ph_z), bevel=0.002, segments=2), bm_cream)
    # Upper-left cream Rhythm/Treble toggle washer
    _merge(
        bm_cylinder(0.023, 0.023, 0.004, center=(-0.112, 0.482, 0.016), segments=24, rot_yxz=(math.pi * 0.5, 0.0, 0.0)),
        bm_cream,
    )
    # Cream fretboard side bindings (both sides of sleeker tapered fretboard y=0.485..1.145)
    for sx in (-1.0, 1.0):
        p_lo = (sx * 0.0325, 0.485, 0.025)
        p_hi = (sx * 0.0245, 1.145, 0.025)
        _merge(bm_capsule_bar(p_lo, p_hi, 0.0024, segments=8), bm_cream)

    create_mesh_object("Gibson_CreamTrim", bm_cream, mats["Gibson_Cream"], parent=guitar_root)

    # 3. Dark Mahogany Neck + Headstock Neck Joint (y=0.46..1.15)
    bm_neck = bmesh.new()
    neck_steps = 12
    neck_rings = []
    for i in range(neck_steps + 1):
        t = i / neck_steps
        ny = 0.46 + t * (1.15 - 0.46)
        hw = 0.032 * (1.0 - t) + 0.024 * t
        depth = 0.026 * (1.0 - t) + 0.020 * t
        arc_pts = [
            (-hw, ny, 0.020),
            (-hw * 0.85, ny, 0.020 - depth * 0.55),
            (-hw * 0.42, ny, 0.020 - depth * 0.92),
            (0.0, ny, 0.020 - depth),
            (hw * 0.42, ny, 0.020 - depth * 0.92),
            (hw * 0.85, ny, 0.020 - depth * 0.55),
            (hw, ny, 0.020),
        ]
        neck_rings.append([bm_neck.verts.new(t2b(p)) for p in arc_pts])
    for i in range(neck_steps):
        r0, r1 = neck_rings[i], neck_rings[i + 1]
        for s in range(len(r0)):
            sn = (s + 1) % len(r0)
            bm_neck.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm_neck.faces.new(list(reversed(neck_rings[0])))
    bm_neck.faces.new(neck_rings[-1])
    create_mesh_object("Gibson_Neck", bm_neck, mats["Gibson_Mahogany"], parent=guitar_root)

    # 4. Dark Rosewood Fretboard (y=0.485..1.145)
    bm_fb = bmesh.new()
    fb_steps = 10
    fb_rings = []
    for i in range(fb_steps + 1):
        t = i / fb_steps
        ny = 0.485 + t * (1.145 - 0.485)
        hw = 0.0315 * (1.0 - t) + 0.0235 * t
        pts = [
            (-hw, ny, 0.019),
            (hw, ny, 0.019),
            (hw, ny, 0.0275),
            (0.0, ny, 0.0295),
            (-hw, ny, 0.0275),
        ]
        fb_rings.append([bm_fb.verts.new(t2b(p)) for p in pts])
    for i in range(fb_steps):
        r0, r1 = fb_rings[i], fb_rings[i + 1]
        for s in range(len(r0)):
            sn = (s + 1) % len(r0)
            bm_fb.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm_fb.faces.new(list(reversed(fb_rings[0])))
    bm_fb.faces.new(fb_rings[-1])
    create_mesh_object("Gibson_Fretboard", bm_fb, mats["Gibson_Rosewood"], parent=guitar_root)

    # 5. Ivory Nut + 9 Mother-of-Pearl Trapezoid Inlays + 22 Metal Fret Wires
    bm_nut = bm_box((0.049, 0.008, 0.010), center=(0.0, 1.149, 0.028), bevel=0.0015)
    create_mesh_object("Gibson_Nut", bm_nut, mats["Gibson_Cream"], parent=guitar_root)

    scale_len = 0.900
    nut_y = 1.145
    fret_ys = [nut_y - scale_len * (1.0 - 2.0 ** (-n / 12.0)) for n in range(1, 23)]

    bm_frets = bmesh.new()
    for fy in fret_ys:
        t = (fy - 0.485) / (1.145 - 0.485)
        fw = (0.0315 * (1.0 - t) + 0.0235 * t) * 1.94
        _merge(bm_capsule_bar((-fw * 0.5, fy, 0.0292), (fw * 0.5, fy, 0.0292), 0.0014, segments=8), bm_frets)

    bm_inlay = bmesh.new()
    for fret_n in (3, 5, 7, 9, 12, 15, 17, 19, 21):
        y_hi = fret_ys[fret_n - 2] if fret_n > 1 else nut_y
        y_lo = fret_ys[fret_n - 1]
        ym = 0.5 * (y_hi + y_lo)
        ih = (y_hi - y_lo) * 0.56
        t = (ym - 0.485) / (1.145 - 0.485)
        iw_bot = (0.0315 * (1.0 - t) + 0.0235 * t) * 0.96
        iw_top = iw_bot * 0.84
        trap = [
            (-iw_bot * 0.5, ym - ih * 0.5, 0.0292),
            (iw_bot * 0.5, ym - ih * 0.5, 0.0292),
            (iw_top * 0.5, ym + ih * 0.5, 0.0292),
            (-iw_top * 0.5, ym + ih * 0.5, 0.0292),
        ]
        verts_t = [bm_inlay.verts.new(t2b(p)) for p in trap]
        bm_inlay.faces.new(verts_t)
    bmesh.ops.solidify(bm_inlay, geom=list(bm_inlay.faces), thickness=0.0012)
    create_mesh_object("Gibson_Inlays", bm_inlay, mats["Gibson_Pearl"], parent=guitar_root)

    # 6. Authentic Black Gibson Open-Book Headstock (angled back 11 deg from nut)
    hs_root = make_empty("Gibson_Headstock", pos=(0.0, 1.150, 0.020), rot_yxz=(-math.radians(11.0), 0.0, 0.0), parent=guitar_root)
    bm_hs = bmesh.new()
    hs_pts = [
        (-0.024, 0.000),
        (-0.031, 0.045),
        (-0.046, 0.142),
        (-0.044, 0.206),
        (-0.021, 0.218),
        (0.000, 0.203),
        (0.021, 0.218),
        (0.044, 0.206),
        (0.046, 0.142),
        (0.031, 0.045),
        (0.024, 0.000),
    ]
    hs_b = [bm_hs.verts.new(t2b((x, y, -0.014))) for x, y in hs_pts]
    hs_f = [bm_hs.verts.new(t2b((x, y, 0.004))) for x, y in hs_pts]
    bm_hs.faces.new(hs_f)
    bm_hs.faces.new(list(reversed(hs_b)))
    for i in range(len(hs_pts)):
        inext = (i + 1) % len(hs_pts)
        bm_hs.faces.new((hs_b[i], hs_b[inext], hs_f[inext], hs_f[i]))
    bmesh.ops.recalc_face_normals(bm_hs, faces=bm_hs.faces)
    bmesh.ops.bevel(bm_hs, geom=list(bm_hs.edges), offset=0.0020, segments=2, affect="EDGES", clamp_overlap=True)
    create_mesh_object("Gibson_Headstock_Plate", bm_hs, mats["Gibson_Headstock"], parent=hs_root)

    bm_logo = bm_box((0.032, 0.008, 0.002), center=(0.0, 0.180, 0.005), bevel=0.0008, rot_yxz=(0.0, 0.0, 0.12))
    create_mesh_object("Gibson_Headstock_Logo", bm_logo, mats["Gibson_Pearl"], parent=hs_root)

    # 3+3 Chrome Tuning Pegs PARENTED TO hs_root so they sit cleanly on the open-book headstock!
    bm_tuners = bmesh.new()
    for idx, ty_hs in enumerate((0.065, 0.114, 0.163)):
        for sx in (-1.0, 1.0):
            px = sx * (0.019 + idx * 0.004)
            _merge(
                bm_cylinder(0.0038, 0.0048, 0.016, center=(px, ty_hs, 0.011), segments=12, rot_yxz=(math.pi * 0.5, 0.0, 0.0)),
                bm_tuners,
            )
            bx = sx * (0.043 + idx * 0.0035)
            _merge(bm_capsule_bar((px, ty_hs, -0.005), (bx + sx * 0.015, ty_hs, -0.005), 0.0026, segments=10), bm_tuners)
            _merge(
                bm_box((0.016, 0.014, 0.007), center=(bx + sx * 0.020, ty_hs, -0.005), bevel=0.0022, segments=2),
                bm_tuners,
            )
    create_mesh_object("Gibson_TuningPegs", bm_tuners, mats["Chrome"], parent=hs_root)

    # --- 7. Chrome Hardware on Body: 2 Humbuckers + Dark Cavity Gap + Pole Screws + Tune-O-Matic + Stopbar + Toggle ---
    bm_cavity = bmesh.new()
    for py, pz in ((0.452, 0.029), (0.326, 0.033)):
        _merge(bm_box((0.110, 0.056, 0.010), center=(0.0, py, pz - 0.0015), bevel=0.0015, segments=1), bm_cavity)
    create_mesh_object("Gibson_PickupCavities", bm_cavity, mats["Gibson_Headstock"], parent=guitar_root)

    bm_chrome = bmesh.new()
    for py, pz in ((0.452, 0.029), (0.326, 0.033)):
        _merge(bm_box((0.104, 0.052, 0.014), center=(0.0, py, pz), bevel=0.003, segments=2), bm_chrome)
        for si in range(6):
            sx_p = -0.036 + si * 0.0144
            _merge(
                bm_cylinder(0.0026, 0.0026, 0.004, center=(sx_p, py + 0.012, pz + 0.0075), segments=8, rot_yxz=(math.pi * 0.5, 0.0, 0.0)),
                bm_chrome,
            )

    # Tune-O-Matic Bridge (y=0.244) & Stopbar Tailpiece (y=0.175)
    _merge(bm_box((0.114, 0.016, 0.015), center=(0.0, 0.244, 0.032), bevel=0.003, segments=2, rot_yxz=(0.0, 0.0, -0.03)), bm_chrome)
    _merge(bm_box((0.120, 0.020, 0.014), center=(0.0, 0.175, 0.027), bevel=0.004, segments=2), bm_chrome)
    for sx in (-1.0, 1.0):
        _merge(bm_cylinder(0.005, 0.005, 0.016, center=(sx * 0.052, 0.244, 0.025), segments=12, rot_yxz=(math.pi * 0.5, 0.0, 0.0)), bm_chrome)
        _merge(bm_cylinder(0.006, 0.006, 0.015, center=(sx * 0.054, 0.175, 0.023), segments=12, rot_yxz=(math.pi * 0.5, 0.0, 0.0)), bm_chrome)

    # Toggle switch chrome nut & shaft + strap button
    _merge(bm_cylinder(0.008, 0.008, 0.010, center=(-0.112, 0.482, 0.020), segments=12, rot_yxz=(math.pi * 0.5, 0.0, 0.0)), bm_chrome)
    _merge(bm_capsule_bar((-0.112, 0.482, 0.022), (-0.116, 0.490, 0.036), 0.0025, segments=8), bm_chrome)
    _merge(bm_cylinder(0.008, 0.006, 0.012, center=(0.0, -0.004, -0.026), segments=12, rot_yxz=(math.pi * 0.5, 0.0, 0.0)), bm_chrome)

    create_mesh_object("Gibson_Frets", bm_frets, mats["Chrome"], parent=guitar_root)
    create_mesh_object("Gibson_Hardware", bm_chrome, mats["Chrome"], parent=guitar_root)

    # --- 8. 4 Staggered Amber/Gold Bell Speed Knobs + Toggle Tip ---
    bm_knobs = bmesh.new()
    knob_coords = [
        (0.112, 0.228, 0.026),
        (0.168, 0.204, 0.023),
        (0.104, 0.155, 0.025),
        (0.162, 0.132, 0.022),
    ]
    for kx, ky, kz in knob_coords:
        _merge(bm_cylinder(0.013, 0.017, 0.014, center=(kx, ky, kz), segments=20, bevel=0.002, rot_yxz=(math.pi * 0.5, 0.0, 0.0)), bm_knobs)
    _merge(bm_cylinder(0.004, 0.003, 0.009, center=(-0.117, 0.492, 0.039), segments=10, bevel=0.001, rot_yxz=(math.pi * 0.5, 0.0, 0.0)), bm_knobs)
    create_mesh_object("Gibson_AmberKnobs", bm_knobs, mats["Gibson_AmberKnob"], parent=guitar_root)

    # --- 9. 6 Fine Silver Strings stretching from stopbar over bridge, nut, and tuning posts ---
    bm_strings = bmesh.new()
    post_order = [
        (-0.019, 0.065),
        (-0.023, 0.114),
        (-0.027, 0.163),
        (0.027, 0.163),
        (0.023, 0.114),
        (0.019, 0.065),
    ]
    ang_hs = -math.radians(11.0)
    for si in range(6):
        sx_br = -0.033 + si * 0.0132
        sx_nut = -0.019 + si * 0.0076
        p_stop = (sx_br, 0.175, 0.033)
        p_bridge = (sx_br, 0.244, 0.0385)
        p_nut = (sx_nut, 1.149, 0.033)
        # Convert headstock local post point into guitar_root local coords
        px_h, py_h = post_order[si]
        pz_h = 0.016
        py_g = 1.150 + py_h * math.cos(ang_hs) - pz_h * math.sin(ang_hs)
        pz_g = 0.020 + py_h * math.sin(ang_hs) + pz_h * math.cos(ang_hs)
        p_post = (px_h, py_g, pz_g)
        r_str = 0.00135 - si * 0.00009
        _merge(bm_capsule_bar(p_stop, p_bridge, r_str, segments=6, cap_rings=1), bm_strings)
        _merge(bm_capsule_bar(p_bridge, p_nut, r_str, segments=6, cap_rings=1), bm_strings)
        _merge(bm_capsule_bar(p_nut, p_post, r_str, segments=6, cap_rings=1), bm_strings)
    create_mesh_object("Gibson_Strings", bm_strings, mats["Chrome_Strings"], parent=guitar_root)

    return [stand_root]


# ==============================================================================
# Cobalt-Blue Guitar Amplifier
# ==============================================================================

def build_guitar_amp(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """8. Cobalt-Blue Guitar Amplifier at (2.46, 0.00, -0.32), 0.66 x 0.58 x 0.34, bottom at y=0.00."""
    amp_root = make_empty("Guitar_Amp", pos=(2.46, 0.00, -0.32), rot_yxz=(0.0, -0.14, 0.0))
    w, h, d = 0.66, 0.58, 0.34

    # Build cobalt-blue Tolex cabinet with front recessed opening (frame walls around front cavity)
    # Bottom strictly at local y=0.00, top at y=0.58
    bm_cab = bmesh.new()
    wall = 0.034
    recess_z = d * 0.5 - 0.028

    def _merge(src: bmesh.types.BMesh, dst: bmesh.types.BMesh) -> None:
        m = bpy.data.meshes.new("_a")
        src.to_mesh(m)
        src.free()
        dst.from_mesh(m)
        bpy.data.meshes.remove(m)

    # Rear main core + 4 perimeter bezel walls forming front recess
    _merge(bm_box((w, h, d - 0.028), center=(0.0, h * 0.5, -0.014), bevel=0.012, segments=3), bm_cab)
    _merge(bm_box((w, wall, 0.032), center=(0.0, h - wall * 0.5, recess_z + 0.014), bevel=0.008, segments=3), bm_cab)  # Top lip
    _merge(bm_box((w, wall, 0.032), center=(0.0, wall * 0.5, recess_z + 0.014), bevel=0.008, segments=3), bm_cab)      # Bottom lip
    _merge(bm_box((wall, h, 0.032), center=(-w * 0.5 + wall * 0.5, h * 0.5, recess_z + 0.014), bevel=0.008, segments=3), bm_cab)
    _merge(bm_box((wall, h, 0.032), center=(w * 0.5 - wall * 0.5, h * 0.5, recess_z + 0.014), bevel=0.008, segments=3), bm_cab)
    # Horizontal divider bar separating upper control plate & lower speaker grille
    _merge(bm_box((w - wall * 1.5, 0.018, 0.022), center=(0.0, 0.435, recess_z + 0.008), bevel=0.004, segments=2), bm_cab)
    create_mesh_object("Amp_Cabinet", bm_cab, mats["Cobalt_Satin"], parent=amp_root, box_uv_scale=1.5)

    # Recessed Blue Upper Control Plate (y=0.444..0.546)
    bm_ctrl = bm_box((w - wall * 2.0, 0.104, 0.012), center=(0.0, 0.495, recess_z + 0.002), bevel=0.002)
    create_mesh_object("Amp_ControlPlate", bm_ctrl, mats["Amp_ControlBlue"], parent=amp_root)

    # Recessed Dark Woven Speaker Grille covering lower ~75% of front (y=0.034..0.426) with explicit [0,1] UVs
    bm_grille = bmesh.new()
    uv_g = bm_grille.loops.layers.uv.new("UVMap")
    gx0, gx1 = -w * 0.5 + wall, w * 0.5 - wall
    gy0, gy1 = wall, 0.426
    gz = recess_z + 0.004
    gv = [
        bm_grille.verts.new(t2b((gx0, gy0, gz))),
        bm_grille.verts.new(t2b((gx1, gy0, gz))),
        bm_grille.verts.new(t2b((gx1, gy1, gz))),
        bm_grille.verts.new(t2b((gx0, gy1, gz))),
    ]
    gf = bm_grille.faces.new(gv)
    for lp, uv in zip(gf.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uv_g].uv = uv
    create_mesh_object("Amp_Grille", bm_grille, mats["Amp_Grille"], parent=amp_root, smooth=False, box_uv_scale=None)

    # 8 Black Rounded Corner Protectors (bottom corners strictly >= 0.000) + Top Carry Handle
    bm_black = bmesh.new()
    for sx in (-1.0, 1.0):
        for sy in (0.0, 1.0):
            for sz in (-1.0, 1.0):
                cx = sx * (w * 0.5 - 0.020)
                cy = 0.026 if sy == 0.0 else h - 0.022
                cz = sz * (d * 0.5 - 0.020)
                _merge(bm_box((0.052, 0.052, 0.052), center=(cx, cy, cz), bevel=0.014, segments=3), bm_black)
    # Top carry handle (strap arch + end bracket plates)
    _merge(bm_box((0.036, 0.012, 0.038), center=(-0.118, h + 0.004, 0.0), bevel=0.004, segments=2), bm_black)
    _merge(bm_box((0.036, 0.012, 0.038), center=(0.118, h + 0.004, 0.0), bevel=0.004, segments=2), bm_black)
    add_curved_hair_lock(
        bm_black,
        (-0.115, h + 0.005, 0.0),
        (-0.075, h + 0.044, 0.0),
        (0.075, h + 0.044, 0.0),
        (0.115, h + 0.005, 0.0),
        0.018,
        0.018,
        squash_z=0.45,
        steps=10,
        ring_segs=10,
    )
    create_mesh_object("Amp_BlackHardware", bm_black, mats["Naruto_Black"], parent=amp_root)

    # 4 Silver-White Rotary Knobs with dark base skirts + Input Jack + Small Power Toggle Switch
    bm_knobs = bmesh.new()
    bm_knob_base = bmesh.new()
    for kx in (-0.21, -0.13, -0.05, 0.03):
        _merge(
            bm_cylinder(0.020, 0.021, 0.005, center=(kx, 0.492, recess_z + 0.009), segments=20, rot_yxz=(math.pi * 0.5, 0.0, 0.0)),
            bm_knob_base,
        )
        _merge(
            bm_cylinder(0.016, 0.018, 0.018, center=(kx, 0.492, recess_z + 0.018), segments=20, bevel=0.003, rot_yxz=(math.pi * 0.5, 0.0, 0.0)),
            bm_knobs,
        )
    # Dark input jack center hole
    _merge(
        bm_cylinder(0.005, 0.005, 0.005, center=(0.16, 0.492, recess_z + 0.013), segments=12, rot_yxz=(math.pi * 0.5, 0.0, 0.0)),
        bm_knob_base,
    )
    create_mesh_object("Amp_KnobCollars", bm_knob_base, mats["Naruto_Black"], parent=amp_root)
    create_mesh_object("Amp_Knobs", bm_knobs, mats["Amp_SilverKnob"], parent=amp_root)

    bm_metal = bmesh.new()
    # Chrome input jack nut + socket
    _merge(
        bm_cylinder(0.010, 0.010, 0.008, center=(0.16, 0.492, recess_z + 0.010), segments=6, rot_yxz=(math.pi * 0.5, 0.0, 0.0)),
        bm_metal,
    )
    # Power toggle switch plate & chrome bat
    _merge(
        bm_cylinder(0.009, 0.009, 0.007, center=(0.225, 0.492, recess_z + 0.010), segments=12, rot_yxz=(math.pi * 0.5, 0.0, 0.0)),
        bm_metal,
    )
    _merge(bm_capsule_bar((0.225, 0.492, recess_z + 0.012), (0.225, 0.502, recess_z + 0.024), 0.0028, segments=8), bm_metal)
    create_mesh_object("Amp_SwitchAndJack", bm_metal, mats["Chrome"], parent=amp_root)

    # Tiny red pilot power jewel dot beside switch
    bm_led = bm_cylinder(0.0055, 0.0055, 0.008, center=(0.255, 0.492, recess_z + 0.010), segments=12, rot_yxz=(math.pi * 0.5, 0.0, 0.0))
    create_mesh_object("Amp_PilotLED", bm_led, mats["Amp_PilotLED"], parent=amp_root)

    return amp_root


# ==============================================================================
# Build, Verify, Export GLB & Render Cycles Previews
# ==============================================================================

def create_all_materials() -> dict[str, bpy.types.Material]:
    """Synthesize all packed custom textures and build Pixar/clay studio materials."""
    tex_dashboard = generate_dashboard_texture()
    tex_editor = generate_vscode_texture()
    tex_grille = generate_amp_grille_texture()
    tex_konoha = generate_konoha_plate_texture()
    tex_naruto = generate_naruto_face_texture()
    tex_killua = generate_killua_face_texture()

    return {
        "Blue_Desk": make_material("Blue_Desk", "#3556A5", roughness=0.38, metallic=0.05, specular_ior=0.45),
        "Gibson_Red": make_material("Gibson_Red", "#9E1420", roughness=0.18, metallic=0.06, specular_ior=0.65),
        "Cobalt_Satin": make_material("Cobalt_Satin", "#3556A5", roughness=0.36, metallic=0.04, specular_ior=0.45),
        "Lamp_Diffuser": make_material(
            "Lamp_Diffuser", "#FFF8EC", roughness=0.25, emission_hex="#FFEBD0", emission_strength=1.1
        ),
        **{
            f"{name}_Screen": make_material(
                f"{name}_Screen",
                roughness=0.22,
                metallic=0.04,
                image=texture,
                emission_image=texture,
                emission_strength=0.08,
                specular_ior=0.55,
            )
            for name, texture in (("Monitor_Left", tex_dashboard), ("Monitor_Right", tex_editor))
        },
        "Slate_Chassis": make_material("Slate_Chassis", "#232B3B", roughness=0.46, metallic=0.05),
        "Slate_Keycap": make_material("Slate_Keycap", "#313D52", roughness=0.42, metallic=0.04),
        "Slate_Wheel": make_material("Slate_Wheel", "#19202D", roughness=0.35, metallic=0.10),
        "Naruto_Skin": make_material("Naruto_Skin", "#F4C19E", roughness=0.56, metallic=0.0),
        "Naruto_Face": make_material("Naruto_Face", "#F4C19E", roughness=0.56, metallic=0.0, image=tex_naruto),
        "Naruto_Hair": make_material("Naruto_Hair", "#F4C83F", roughness=0.50, metallic=0.0),
        "Naruto_Orange": make_material("Naruto_Orange", "#EC6A1E", roughness=0.52, metallic=0.0),
        "Naruto_Black": make_material("Naruto_Black", "#1D2028", roughness=0.52, metallic=0.04),
        "Naruto_CrestRed": make_material("Naruto_CrestRed", "#C82828", roughness=0.48, metallic=0.0),
        "Konoha_Plate": make_material("Konoha_Plate", "#CFD6DF", roughness=0.24, metallic=0.82, image=tex_konoha),
        "Killua_Skin": make_material("Killua_Skin", "#F5CCB5", roughness=0.56, metallic=0.0),
        "Killua_Face": make_material("Killua_Face", "#F5CCB5", roughness=0.56, metallic=0.0, image=tex_killua),
        "Killua_Hair": make_material("Killua_Hair", "#E5ECF6", roughness=0.52, metallic=0.0),
        "Killua_White": make_material("Killua_White", "#F7F9FD", roughness=0.52, metallic=0.0),
        "Killua_Navy": make_material("Killua_Navy", "#1D2642", roughness=0.54, metallic=0.0),
        "Killua_SneakerBlue": make_material("Killua_SneakerBlue", "#2B4EA2", roughness=0.46, metallic=0.0),
        "Gibson_Cream": make_material("Gibson_Cream", "#F5ECD7", roughness=0.34, metallic=0.0),
        "Gibson_Mahogany": make_material("Gibson_Mahogany", "#4D1719", roughness=0.22, metallic=0.04),
        "Gibson_Rosewood": make_material("Gibson_Rosewood", "#291A15", roughness=0.42, metallic=0.0),
        "Gibson_Headstock": make_material("Gibson_Headstock", "#15171C", roughness=0.20, metallic=0.04),
        "Gibson_Pearl": make_material("Gibson_Pearl", "#EFECE4", roughness=0.20, metallic=0.14),
        "Gibson_AmberKnob": make_material("Gibson_AmberKnob", "#CC8B24", roughness=0.16, metallic=0.08, specular_ior=0.7),
        "Chrome": make_material("Chrome", "#BCC6D4", roughness=0.22, metallic=0.88),
        "Chrome_Strings": make_material("Chrome_Strings", "#D8DFE8", roughness=0.16, metallic=0.95),
        "Stand_Black": make_material("Stand_Black", "#1D2027", roughness=0.42, metallic=0.28),
        "Stand_Burgundy": make_material("Stand_Burgundy", "#7D1C2D", roughness=0.55, metallic=0.0),
        "Amp_ControlBlue": make_material("Amp_ControlBlue", "#2D4D98", roughness=0.32, metallic=0.18),
        "Amp_Grille": make_material("Amp_Grille", "#151923", roughness=0.82, metallic=0.0, image=tex_grille, bump_image=tex_grille),
        "Amp_SilverKnob": make_material("Amp_SilverKnob", "#E0E6EE", roughness=0.24, metallic=0.65),
        "Amp_PilotLED": make_material("Amp_PilotLED", "#D62828", roughness=0.20, emission_hex="#FF3030", emission_strength=1.8),
    }


def verify_and_report_bounds() -> None:
    """Verify world-space Three.js bounding boxes, floor grounding, UVs, and packed textures."""
    bpy.context.view_layer.update()
    print("=== ASSET VERIFICATION ===")
    missing_uvs = []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if not obj.data.uv_layers:
            missing_uvs.append(obj.name)
        pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
        if not pts:
            continue
        # Convert Blender (bx, by, bz) -> Three.js (bx, bz, -by)
        xs = [p.x for p in pts]
        ys = [p.z for p in pts]
        zs = [-p.y for p in pts]
        print(
            f"  {obj.name:28s} tris={len(obj.data.polygons):5d} "
            f"X[{min(xs):+.3f},{max(xs):+.3f}] Y[{min(ys):+.3f},{max(ys):+.3f}] Z[{min(zs):+.3f},{max(zs):+.3f}]"
        )
    print(f"Missing UVs: {missing_uvs}")
    print(f"Packed Images: {[(im.name, tuple(im.size), im.packed_file is not None) for im in bpy.data.images]}")
    print(f"Preserved Materials Present: Blue_Desk={'Blue_Desk' in bpy.data.materials}, Gibson_Red={'Gibson_Red' in bpy.data.materials}")


def export_clean_glb(path: Path) -> None:
    """Export all scene meshes cleanly as GLB with Y-up conversion and packed images."""
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_lights=False,
        export_cameras=False,
    )
    print(f"Exported GLB: {path} ({path.stat().st_size / 1024:.1f} KB)")


def setup_studio_and_render_previews() -> None:
    """Add bright white Pixar/soft-clay studio backdrop + lighting and render 4 Cycles PNGs."""
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 72
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.15

    # Clean bright white studio world environment matching v2-contact-idle.jpg
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    wnodes = world.node_tree.nodes
    wlinks = world.node_tree.links
    wnodes.clear()
    wout = wnodes.new("ShaderNodeOutputWorld")
    wbg = wnodes.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (0.98, 0.99, 1.0, 1.0)
    wbg.inputs["Strength"].default_value = 0.72
    wlinks.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Clean white studio floor plane (bright white soft-clay cyclorama)
    bm_floor = bmesh.new()
    bmesh.ops.create_grid(bm_floor, x_segments=4, y_segments=4, size=28.0)
    bmesh.ops.translate(bm_floor, vec=Vector((0.0, 0.0, -0.0005)), verts=bm_floor.verts)
    mat_floor = make_material("Studio_Floor", "#FFFFFF", roughness=0.90, metallic=0.0, emission_hex="#FFFFFF", emission_strength=0.32)
    create_mesh_object("Studio_Floor", bm_floor, mat_floor, smooth=False)

    # Studio 3-point soft-clay area lights (balanced so cobalt blue & cherry red stay rich)
    def add_area(name: str, pos_t: tuple[float, float, float], target_t: tuple[float, float, float], energy: float, size: float, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        scene.collection.objects.link(lobj)
        loc = t2b(pos_t)
        tgt = t2b(target_t)
        lobj.location = loc
        lobj.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
        return lobj

    add_area("KeyLight", (-3.2, 6.2, 5.2), (0.3, 1.0, -0.2), energy=620.0, size=4.5, color=(1.0, 0.985, 0.965))
    add_area("FillLight", (4.5, 4.0, 5.0), (0.3, 1.0, -0.2), energy=280.0, size=5.5, color=(0.90, 0.94, 1.0))
    add_area("RimLight", (0.4, 4.5, -4.5), (0.4, 1.1, -0.3), energy=260.0, size=4.2, color=(0.86, 0.92, 1.0))

    def render_cam(
        filename: str,
        pos_t: tuple[float, float, float],
        target_t: tuple[float, float, float],
        res: tuple[int, int],
        lens: float = 50.0,
    ) -> None:
        cdata = bpy.data.cameras.new(name=f"Cam_{filename}")
        cdata.lens = lens
        cobj = bpy.data.objects.new(f"Cam_{filename}", cdata)
        scene.collection.objects.link(cobj)
        loc = t2b(pos_t)
        tgt = t2b(target_t)
        cobj.location = loc
        cobj.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cobj
        scene.render.resolution_x = res[0]
        scene.render.resolution_y = res[1]
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(SCRATCH_DIR / filename)
        bpy.ops.render.render(write_still=True)

    # 1. Full composition matching v2-contact-idle.jpg desk + guitar/amp view
    render_cam("contact_full.png", (0.15, 1.72, 6.8), (0.45, 0.98, -0.22), (1600, 900), lens=54.0)
    # 2. Naruto close-up
    render_cam("contact_naruto_closeup.png", (-0.98, 1.48, 0.72), (-1.12, 1.38, -0.02), (1024, 1024), lens=58.0)
    # 3. Killua close-up
    render_cam("contact_killua_closeup.png", (1.06, 1.48, 0.72), (1.22, 1.38, -0.02), (1024, 1024), lens=58.0)
    # 4. Gibson Les Paul + Amp close-up (full headstock to burgundy stand feet framed cleanly)
    render_cam("contact_guitar_amp_closeup.png", (1.88, 1.06, 2.75), (2.22, 0.78, -0.05), (1024, 1024), lens=48.0)


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = create_all_materials()

    build_waterfall_desk(mats)
    build_lamp(mats)
    build_monitors(mats)
    build_keyboard_and_mouse(mats)
    build_chibi_naruto(mats)
    build_chibi_killua(mats)
    build_guitar_and_stand(mats)
    build_guitar_amp(mats)

    verify_and_report_bounds()

    # Export clean GLB BEFORE adding render cameras, floor, or Cycles studio lights
    export_clean_glb(PRIMARY_GLB)
    if FIGCRAFT_DIR.exists():
        export_clean_glb(SECONDARY_GLB)

    setup_studio_and_render_previews()


if __name__ == "__main__":
    main()
