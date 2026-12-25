"""Facial movement for Garry's Mod's Face Poser, made from MakeHuman's free expression shapes."""
import gzip
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

BASE = 19158                    # points on every MPFB person
# slider name -> [(MakeHuman shape, strength, side)]; side L or R keeps half of a shape
FLEXES = {
    "blink": [("eye-left-closure", 1, ""), ("eye-right-closure", 1, "")],
    "smile": [("mouth-corner-puller", 1, "")],
    "jaw_drop": [("mouth-open", 1, "")],
    "right_lid_closer": [("eye-right-closure", 1, "")], "left_lid_closer": [("eye-left-closure", 1, "")],
    "right_lid_raiser": [("eye-right-opened-up", 1.6, "")], "left_lid_raiser": [("eye-left-opened-up", 1.6, "")],
    "right_inner_raiser": [("eyebrows-right-inner-up", 1.4, "")], "left_inner_raiser": [("eyebrows-left-inner-up", 1.4, "")],
    "right_outer_raiser": [("eyebrows-right-extern-up", 1.2, "")], "left_outer_raiser": [("eyebrows-left-extern-up", 1.2, "")],
    "right_lowerer": [("eyebrows-right-down", 1.3, "")], "left_lowerer": [("eyebrows-left-down", 1.3, "")],
    "wrinkler": [("nose-left-elevation", 1, ""), ("nose-right-elevation", 1, ""), ("nose-compression", 1, "")],
    "nostrils": [("nose-left-dilatation", 2.5, ""), ("nose-right-dilatation", 2.5, "")],
    "right_corner_puller": [("mouth-corner-puller", 1, "R")], "left_corner_puller": [("mouth-corner-puller", 1, "L")],
    "right_corner_depressor": [("mouth-depression", 1.2, "R")], "left_corner_depressor": [("mouth-depression", 1.2, "L")],
    "right_part": [("mouth-part-later", .8, "R")], "left_part": [("mouth-part-later", .8, "L")],
    "upper_raiser": [("mouth-elevation", 1, "")], "stretcher": [("mouth-retraction", 1, "")],
    "pucker": [("mouth-pursing", 1, "")], "presser": [("mouth-compression", 1, "")], "pout": [("mouth-eversion", 1, "")],
}
LOOKS = {"look_left": (0, 0, 1), "look_right": (0, 0, -1), "look_up": (-1, 0, 0), "look_down": (1, 0, 0)}
GROUPS = ("eyelid", "brow", "mouth", "nose", "eyes")


def find_shapes():
    roots = [Path(bpy.utils.user_resource("EXTENSIONS"))] + [Path(p) for p in bpy.utils.script_paths()]
    for root in roots:
        for hit in root.glob("**/mpfb/data/targets/expression/units/caucasian"):
            return hit
    return None


def load_shape(folder, name):
    out = np.zeros((BASE, 3))
    with gzip.open(folder / f"{name}.target.gz", "rt") as f:
        for line in f:
            w = line.split()
            if len(w) == 4 and w[0].isdigit():
                out[int(w[0])] = float(w[1]), -float(w[3]), float(w[2])
    return out * 0.1                                            # decimetres to metres


def person_shape(ob):
    """Every point of the MPFB person with its sliders applied, before clothes hide anything."""
    me = ob.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    keys = me.shape_keys
    if keys:
        blocks = keys.key_blocks
        base = np.empty_like(co)
        blocks[0].data.foreach_get("co", base)
        co = base.copy()
        one = np.empty_like(co)
        for k in blocks[1:]:
            if not k.mute and abs(k.value) > 1e-5:
                k.data.foreach_get("co", one)
                rel = np.empty_like(co)
                k.relative_key.data.foreach_get("co", rel)
                co += (one - rel) * k.value
    M = np.array(ob.matrix_world)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3], M[:3, :3]


def members(ob, name):
    g = ob.vertex_groups.get(name)
    return [] if not g else [v.index for v in ob.data.vertices if any(x.group == g.index and x.weight > .5 for x in v.groups)]


def islands(me):
    lab = np.arange(len(me.vertices))
    e = np.empty(len(me.edges) * 2, int)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    while True:
        new = lab.copy()
        np.minimum.at(new, e[:, 0], lab[e[:, 1]])
        np.minimum.at(new, e[:, 1], lab[e[:, 0]])
        new = new[new]
        if (new == lab).all():
            return lab
        lab = new


def add(parts, ref, head, pos, to_units, units):
    """Add shape keys to everything on the head. Does nothing if this isn't an MPFB person."""
    src = next((p["ob"] for p in parts if len(p["ob"].data.vertices) == BASE), None)
    folder = find_shapes()
    if src is None or folder is None:
        print("  no posable face: " + ("this is not an MPFB person" if src is None else "MPFB's expression files were not found"))
        return
    co, R = person_shape(src)
    at = to_units(co + pos["head"] - head["head"])
    left = np.clip((co[:, 0] - R[0, 3] if R.shape[1] > 3 else co[:, 0]) / 0.024 + .5, 0, 1)
    left = left * left * (3 - 2 * left)
    moves = {}
    for flex, mix in FLEXES.items():
        d = np.zeros((BASE, 3))
        for name, k, side in mix:
            s = load_shape(folder, name) * k
            d += s * ({"L": left, "R": 1 - left}[side][:, None] if side else 1)
        moves[flex] = d @ R.T * units
    names = list(moves)
    D = np.stack([moves[n] for n in names], 1)                  # points x sliders x 3
    skin = np.zeros(BASE, bool)
    skin[members(src, "body")] = True
    low = to_units(pos["neck_01"][None])[0, 2] + 1.0
    faces = [tuple(p.vertices) for p in src.data.polygons if skin[list(p.vertices)].all() and at[list(p.vertices)][:, 2].min() > low]
    tris = np.array([(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)])
    tree = BVHTree.FromPolygons(at.tolist(), tris.tolist())
    inner = {k: members(src, g) for k, g in (("up", "helper-upper-teeth"), ("low", "helper-lower-teeth"), ("tongue", "helper-tongue"))}

    def near_points(ids, pts):
        kd = KDTree(len(ids))
        for j, i in enumerate(ids):
            kd.insert(at[i], j)
        kd.balance()
        out = np.zeros((len(pts), len(names), 3))
        for i, p in enumerate(pts):
            w = 0
            for _, j, d in kd.find_n(p, 4):
                k = 1 / (d + .02)
                out[i] += D[ids[j]] * k
                w += k
            out[i] /= w
        return out

    eyes, moved = [], 0
    by_name = {p["mat"]: p["kind"] for p in parts}
    for ob in list(ref.objects):
        kind = by_name.get(ob.name.replace("_ink", ""), "ink")
        if kind == "clothes":
            continue
        me = ob.data
        pts = np.array([v.co[:] for v in me.vertices])
        if not len(pts) or pts[:, 2].max() < low:
            continue
        shift = np.zeros((len(pts), len(names), 3))
        look = None
        if kind == "eyes":
            look = np.zeros((len(pts), len(LOOKS), 3))
            for s in (pts[:, 0] > 0, pts[:, 0] <= 0):
                if not s.any():
                    continue
                mid = (pts[s].max(0) + pts[s].min(0)) / 2
                mid[1] = pts[s][:, 1].min() + np.ptp(pts[s][:, 0]) / 2
                for i, ax in enumerate(LOOKS.values()):
                    a = np.radians(24 if ax[2] else 16)
                    look[s, i] = np.cross(np.array(ax, float), pts[s] - mid) * np.sin(a) - (1 - np.cos(a)) * (pts[s] - mid) * (np.array(ax) == 0)
        elif kind == "teeth" and inner["low"]:
            lab = islands(me)
            mean = {k: at[inner[k]].mean(0)[2] for k in ("up", "low")}
            lowset = np.zeros(len(pts), bool)
            for i in np.unique(lab):
                s = lab == i
                lowset[s] = pts[s][:, 2].mean() < (mean["up"] + mean["low"]) / 2
            if lowset.any():
                shift[lowset] = near_points(inner["low"], pts[lowset])
        elif kind == "tongue" and inner["tongue"]:
            shift = near_points(inner["tongue"], pts)
        else:
            for i, p in enumerate(pts):
                if p[2] < low:
                    continue
                q, _, f, dist = tree.find_nearest(p, 2.0)
                if q is None:
                    continue
                t = tris[f]
                a, b, c = at[t]
                m = np.linalg.lstsq(np.stack([b - a, c - a], 1), np.array(q) - a, rcond=None)[0]
                w = np.clip([1 - m.sum(), *m], 0, 1)
                shift[i] = np.tensordot(w / w.sum(), D[t], 1) * np.clip((p[2] - low) / 1.0, 0, 1)
        if kind in ("hair", "hair_solid"):                      # a beard moves as one soft mass
            e = np.empty(len(me.edges) * 2, int)
            me.edges.foreach_get("vertices", e)
            e = e.reshape(-1, 2)
            share = np.bincount(e.ravel(), minlength=len(pts))[:, None, None] + 1.0
            for _ in range(8):
                near = shift.copy()
                np.add.at(near, e[:, 0], shift[e[:, 1]])
                np.add.at(near, e[:, 1], shift[e[:, 0]])
                shift = near / share
        shift[np.linalg.norm(shift, axis=2) < .01] = 0
        if look is None and not shift.any():
            continue
        ob.shape_key_add(name="Basis", from_mix=False)
        for i, n in enumerate(names):
            if shift[:, i].any():
                ob.shape_key_add(name=n, from_mix=False).data.foreach_set("co", (pts + shift[:, i]).ravel())
        if look is not None:
            for i, n in enumerate(LOOKS):
                ob.shape_key_add(name=n, from_mix=False).data.foreach_set("co", (pts + look[:, i]).ravel())
            eyes.append(ob)
        for k in ob.data.shape_keys.key_blocks[1:]:             # new shapes start switched on; the resting face has none
            k.value = 0
        moved += int((np.abs(shift).sum((1, 2)) > 0).sum())
    print(f"  posable face: {moved} points move")


def slider_order(group):
    """The exporter numbers the shapes object by object, in this order."""
    order = []
    for ob in group.objects:
        if ob.data.shape_keys:
            order += [k.name for k in ob.data.shape_keys.key_blocks[1:] if k.name not in order]
    return order


def qc_block(model, order):
    def kind(n):
        return ("eyes" if n.startswith("look") else "eyelid" if "lid" in n or n == "blink" else
                "brow" if any(w in n for w in ("raiser", "lowerer")) and n != "upper_raiser" else "nose" if n in ("wrinkler", "nostrils") else "mouth")
    q = [f'$model "face" "{model}_face.smd" {{', f'    flexfile "{model}_face.vta"', "    {", "        defaultflex frame 0"]
    q += [f'        flex "{n}" frame {i + 1}' for i, n in enumerate(order)] + ["    }"]
    shown = [n for n in [*FLEXES, *LOOKS] if n in order]
    q += [f'    flexcontroller {kind(n)} range 0 1 "{n}"' for n in shown]
    q += [f"    %{n} = {n}" for n in shown] + ["}"]
    return "\n".join(q)
