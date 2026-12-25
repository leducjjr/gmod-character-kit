"""The "dark ink" look: brushy black shadows and muted paint in the textures, plus an ink outline."""
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

LIGHT = np.array([-.42, -.72, .78]) / np.linalg.norm([-.42, -.72, .78])
SKIP = ("tattoo", "eyes", "eyebrows", "eyelashes")


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(h, w, cx, cy, seed):
    """Soft noise; cx and cy are the size of a blob in pixels."""
    r = np.random.default_rng(seed).random((int(h / cy) + 3, int(w / cx) + 3))
    y, x = np.arange(h) / cy, np.arange(w) / cx
    iy, ix = y.astype(int), x.astype(int)
    fy, fx = (y - iy)[:, None], (x - ix)[None]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a = r[iy][:, ix] * (1 - fx) + r[iy][:, ix + 1] * fx
    b = r[iy + 1][:, ix] * (1 - fx) + r[iy + 1][:, ix + 1] * fx
    return a * (1 - fy) + b * fy


def scene_tree(obs):
    verts, polys = [], []
    for ob in obs:
        n = len(verts)
        verts += [v.co[:] for v in ob.data.vertices]
        polys += [[n + i for i in p.vertices] for p in ob.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def shade(ob, tree):
    """How lit each point is, 0 to 1: a hard light from the upper front plus open sky."""
    k = np.arange(20)
    z = 1 - (k + .5) / 20
    r = np.sqrt(1 - z * z)
    a = k * 2.39996
    sky = np.stack([r * np.cos(a), r * np.sin(a), z], 1)
    out = np.empty(len(ob.data.vertices))
    for v in ob.data.vertices:
        n = np.array(v.normal)
        p = Vector(v.co + v.normal * .12)
        lit = max(float(n @ LIGHT), 0)
        if lit > .02 and tree.ray_cast(p, Vector(LIGHT), 30)[0] is not None:
            lit *= .25
        t = np.cross(n, [.31, .77, .55])
        t /= np.linalg.norm(t) + 1e-9
        b = np.cross(n, t)
        hit = 0.0
        for d in sky:
            h = tree.ray_cast(p, Vector(d[0] * t + d[1] * b + d[2] * n), 3.0)
            if h[0] is not None:
                hit += d[2] * (1 - h[3] / 3.0)
        out[v.index] = .62 * lit + .38 * (1 - min(hit / 6.0, 1)) + .10 * n[2]
    return out


def raster(me, value, size):
    """Spread per-point values over the texture. First row is the top."""
    h, w = size
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) % 1.0000001 * [w, h]
    out, done = np.zeros((h, w, value.shape[1]), np.float32), np.zeros((h, w), bool)
    me.calc_loop_triangles()
    for t in me.loop_triangles:
        a = uv[list(t.loops)]
        lo = np.maximum(np.floor(a.min(0) - 1).astype(int), 0)
        hi = np.minimum(np.ceil(a.max(0) + 1).astype(int), [w, h])
        det = (a[1, 1] - a[2, 1]) * (a[0, 0] - a[2, 0]) + (a[2, 0] - a[1, 0]) * (a[0, 1] - a[2, 1])
        if (hi <= lo).any() or abs(det) < 1e-9:
            continue
        x, y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
        w0 = ((a[1, 1] - a[2, 1]) * (x - a[2, 0]) + (a[2, 0] - a[1, 0]) * (y - a[2, 1])) / det
        w1 = ((a[2, 1] - a[0, 1]) * (x - a[2, 0]) + (a[0, 0] - a[2, 0]) * (y - a[2, 1])) / det
        w2 = 1 - w0 - w1
        e = -.8 / max(1.0, min(np.ptp(a[:, 0]), np.ptp(a[:, 1])) + .01)
        k = (w0 >= e) & (w1 >= e) & (w2 >= e)
        if k.any():
            iy, ix = y[k].astype(int), x[k].astype(int)
            out[iy, ix] = np.stack([w0[k], w1[k], w2[k]], 1) @ value[list(t.vertices)]
            done[iy, ix] = True
    for _ in range(8):
        for s, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            k = np.roll(done, s, ax) & ~done
            out[k] = np.roll(out, s, ax)[k]
            done |= k
    out[~done] = .6
    return out[::-1]


def blur(a, n):
    for _ in range(n):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    return a


def paint(part, px, ob, tree):
    """Repaint one texture (rows from the top, 0-255)."""
    if part["kind"] in SKIP:
        return px
    if part["kind"] in ("teeth", "tongue"):                     # painted shadows would leave a black hole
        return px * [.72, .66, .60, 1]
    h, w = px.shape[:2]
    face = part["kind"] == "skins"
    if max(h, w) <= 256:                                        # small color swatches shared by many faces: just mute them
        lum = (px[..., :3] @ [.30, .59, .11])[..., None]
        return np.dstack([lum + (px[..., :3] - lum) * .7, px[..., 3]])
    co = np.array([v.co[:] for v in ob.data.vertices])
    v = raster(ob.data, np.column_stack([shade(ob, tree), co]), (h, w))
    s, p = v[..., 0], v[..., 1:]
    k = w / 1024
    streak = .55 * noise(h, w, 9 * k, 60 * k, 1) + .45 * noise(h, w, 4 * k, 22 * k, 2)
    s = blur(s, 2) + .20 * (streak - .5) + .10 * (noise(h, w, 90 * k, 90 * k, 3) - .5)
    c = blur(px[..., :3] / 255, 2 if face else 3)
    lum = (c @ [.30, .59, .11])[..., None]
    c = lum + (c - lum) * .62                                   # muted color
    steps = np.floor((lum + .10 * (streak[..., None] - .5)) * 7 + .5) / 7
    c = c * (1 + (np.clip(steps / np.maximum(lum, .02), .6, 1.5) - 1) * smooth(.06, .30, lum))    # flat strokes instead of smooth shading
    light = smooth(.30, .85, s)[..., None]
    c = c * (.42 + .78 * light) * (np.array([1.07, 1.0, .88]) * light + np.array([.80, .88, 1.02]) * (1 - light))
    c += (.16 * smooth(.80, .92, s) * (streak > .52))[..., None] * [1, .93, .78] * (.25 + .75 * smooth(.10, .35, lum))
    dark, edge = (.20, .25) if face else (.27, .32)
    ink = smooth(edge, dark, s)
    lines = np.abs(((p[..., 2] * 1.0 + p[..., 0] * .75) * 4.2) % 1 - .5) * 2
    hatch = smooth(.42, .26, lines + .35 * (streak - .5)) * smooth(edge + .11, edge + .02, s)
    ink = np.maximum(ink, .85 * hatch)[..., None]
    c = c * (1 - ink) + np.array([.018, .015, .020]) * ink
    return np.dstack([np.clip(c, 0, 1) * 255, px[..., 3]])


def outline(g, ref, rig, parts, cut):
    """A slightly bigger, inside-out black copy. Only its far side shows, as an ink line."""
    tools, made = g, 0
    skip = SKIP + ("teeth", "tongue")
    plain = None
    teeth = [v.co[:] for p in parts if p["kind"] == "teeth" for v in ref.objects[p["mat"]].data.vertices]
    teeth = np.array(teeth) if teeth else None
    for part in [p for p in parts if p["kind"] not in skip]:
        ob = ref.objects.get(part["mat"])
        if not ob or "brow" in part["mat"] or "arm_hair" in part["mat"] or "chain" in part["mat"]:
            continue
        tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        me = ob.data.copy()
        hull = bpy.data.objects.new(part["mat"] + "_ink", me)
        ref.objects.link(hull)
        for vg in ob.vertex_groups:                             # usually copied along with the mesh
            if vg.name not in hull.vertex_groups:
                hull.vertex_groups.new(name=vg.name)
        groups = [vg.name for vg in ob.vertex_groups]
        scene = next(s for s in bpy.data.scenes if ob.name in s.collection.all_objects)
        tools["reduce_mesh"](hull, scene, min(1, max(.30, 260 / max(tris, 1))))
        me = hull.data
        W = tools["read_weights"](hull, me, groups)
        short = [n[len(tools["VB"]):] if n.startswith(tools["VB"]) else n for n in groups]
        hull.vertex_groups.clear()
        tools["set_weights"](hull, W, short)
        if part["kind"] == "skins" and teeth is not None:       # no outline inside the mouth, it would fill it with black
            low, high = teeth.min(0) - .5, teeth.max(0) + .5
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if (low < v.co[:]).all() and (v.co[:] < high).all()], context="VERTS")
            bm.to_mesh(me)
            bm.free()
        co = np.array([v.co[:] for v in me.vertices])
        no = np.array([v.normal[:] for v in me.vertices])
        wob = .75 + .5 * np.abs(np.sin(co[:, 0] * 1.3 + co[:, 2] * .9) * np.sin(co[:, 1] * 1.7 + co[:, 2] * .55))
        size = .085 if part["kind"] in ("skins", "hair", "hair_solid") else .13
        me.vertices.foreach_set("co", (co + no * (size * wob)[:, None]).ravel())
        me.flip_normals()
        me.name = hull.name
        if part["mat"] in cut:
            mat = ink_material(tools, part["mat"] + "_ink", cut[part["mat"]])
        else:
            plain = plain or ink_material(tools, f'{tools["MODEL"]}_ink', None)
            mat = plain
        me.materials.clear()
        me.materials.append(mat)
        tools["attach"](hull, rig)
        hull.visible_shadow = hull.visible_diffuse = hull.visible_glossy = False    # it must not darken the preview
        made += sum(len(p.vertices) - 2 for p in me.polygons)
    print(f"  ink outline: {made} triangles")


def ink_material(tools, name, alpha):
    px = np.zeros((8, 8, 4)) if alpha is None else np.zeros((*alpha.shape, 4))
    px[..., 3] = 255 if alpha is None else alpha
    px[..., :3] = [5, 4, 6]
    if alpha is not None and alpha.shape[0] > 512:
        k = alpha.shape[0] // 512
        px = px[::k, ::k]
    tools["write_new"](tools["MAT_DIR"] / f"{name}.vtf", tools["vtf_bytes"](px, "color" if alpha is None else "alpha"))
    lines = [f'"$basetexture" "{tools["MAT_REL"]}/{name}"'] + (['"$alphatest" "1"', '"$alphatestreference" "0.4"'] if alpha is not None else [])
    tools["write_new"](tools["MAT_DIR"] / f"{name}.vmt", '"UnlitGeneric"\n{\n    "$model" "1"\n' + "\n".join("    " + x for x in lines) + "\n}\n")
    m = bpy.data.materials.new(name)                            # in Blender: hide the near side, as the game does
    if not m.node_tree:
        m.use_nodes = True
    m.use_backface_culling = True
    n, k = m.node_tree.nodes, m.node_tree.links
    out = next(x for x in n if x.type == "OUTPUT_MATERIAL")
    mix, glass, black, geo = n.new("ShaderNodeMixShader"), n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeEmission"), n.new("ShaderNodeNewGeometry")
    black.inputs["Color"].default_value = (0, 0, 0, 1)
    k.new(geo.outputs["Backfacing"], mix.inputs[0])
    k.new(black.outputs[0], mix.inputs[1])
    k.new(glass.outputs[0], mix.inputs[2])
    k.new(mix.outputs[0], out.inputs["Surface"])
    return m
