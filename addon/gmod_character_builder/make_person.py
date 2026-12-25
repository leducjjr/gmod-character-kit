"""
STEP 3 - TURN AN MPFB PERSON INTO A GARRY'S MOD PLAYERMODEL
(Blender 5.3, Blender Source Tools 3.4.3, MPFB person with the "Game engine" rig)

The result is a playermodel AND a ragdoll in one, so new people only need this script.

What it does
  * everything 02_make_person.py did, working on COPIES in a new scene
  * removes skin that is hidden under clothes, so it can't poke through when he moves
  * uses the "proportion trick", so the game's animations fit this person's own body
  * writes the Lua file that lists him in the game's player model menu

What it will NOT do
  * change your MPFB person, delete anything, or overwrite a file.
    An earlier version moves to old_1, old_2 ...

The compile settings follow Garry's Mod's official player model examples:
https://github.com/robotboy655/gmod-animations (Facepunch Studios / Valve Software)
"""
import csv
import json
import re
import struct
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

# ------------------------------------------------------------ settings
CFG = globals().get("CFG", {})  # filled in by the add-on
AUTHOR = CFG.get("AUTHOR", "xmodels")
MODEL = CFG.get("MODEL", "person01_player")
TITLE = CFG.get("TITLE", "Person 01")             # name shown in the player model menu
FEMALE = CFG.get("FEMALE", False)                  # True uses the game's female animations
ROOT = Path.home() / "GModModels" / MODEL
MASS = 80                       # kilograms
TEXTURE_SIZE = 1024             # largest texture, in pixels
KEEP = {"skins": 0.5, "clothes": 0.4, "eyes": 0.5, "teeth": 0.25}      # share of triangles kept; others keep all
# ---------------------------------------------------------------------

UNITS = 39.3701                 # Source units (inches) in a metre
SCENE = f"GMod {MODEL}"
SOURCE = ROOT / "source"
ADDON = ROOT / "addon" / f"{AUTHOR}_{MODEL}"
MAT_REL = f"models/{AUTHOR}/{MODEL}"
MAT_DIR = ADDON / "materials" / MAT_REL
ASSETS = ROOT.parent / "ASSETS.csv"
LUA = ADDON / "lua" / "autorun" / f"{AUTHOR}_{MODEL}.lua"
VB = "ValveBiped.Bip01_"

# Where each bone sits, measured from its parent, in the skeleton that the game's own animations
# were made for (male, female). The proportion trick measures this person against it.
# Bones not listed here sit straight along the parent. Left side only; the right is mirrored.
GAME_BONES = {
    "Pelvis": ((0, -.5336, 38.5669), (0, -.7885, 37.9138)),
    "Spine": ((0, 3.3451, -2.9819), (0, 4.2128, -1.6899)),
    "Spine1": ((4.0183, 0, 0), (3.8374, 0, 0)), "Spine2": ((3.5186, 0, 0), (3.6179, 0, 0)),
    "Spine4": ((8.9426, 0, 0), (7.5398, 0, 0)), "Neck1": ((3.3073, 0, 0), (3.1783, 0, 0)),
    "Head1": ((3.5937, 0, 0), (2.9703, 0, 0)),
    "L_Clavicle": ((2.0333, 1.0008, 1.9377), (2.0237, 0.9075, 0.8526)),
    "L_UpperArm": ((6.0281, 0.0, 0.0), (4.9837, 0.0, 0.0)),
    "L_Forearm": ((11.6926, 0.0, 0.0), (11.1231, 0.0, 0.0)),
    "L_Hand": ((11.4817, 0.0, 0.0), (11.2083, 0.0, 0.0)),
    "L_Thigh": ((3.8905, 0.0, 0.0), (3.984, 0.0, 0.0)),
    "L_Calf": ((17.8482, 0.0, 0.0), (15.94, 0.0, 0.0)),
    "L_Foot": ((16.5253, 0.0, 0.0), (17.7096, 0.0, 0.0)),
    "L_Toe0": ((6.8795, 0.0, 0.0), (6.204, 0.0, 0.0)),
    "L_Finger4": ((3.8597, -0.1424, -1.192), (3.5492, 0.1988, -1.4895)),
    "L_Finger41": ((1.3126, 0.0, 0.0), (1.219, 0.0, 0.0)),
    "L_Finger42": ((0.7294, 0.0, 0.0), (0.68, 0.0, 0.0)),
    "L_Finger3": ((3.9423, 0.0468, -0.4314), (3.698, 0.2676, -0.729)),
    "L_Finger31": ((1.5391, 0.0, 0.0), (1.749, 0.0, 0.0)),
    "L_Finger32": ((1.1963, 0.0, 0.0), (0.96, 0.0, 0.0)),
    "L_Finger2": ((3.8837, -0.0468, 0.4314), (3.7685, 0.1525, 0.0714)),
    "L_Finger21": ((1.7196, 0.0, 0.0), (2.038, 0.0, 0.0)),
    "L_Finger22": ((1.2092, 0.0, 0.0), (1.067, 0.0, 0.0)),
    "L_Finger1": ((3.8599, -0.138, 1.3325), (3.7839, -0.0173, 0.7946)),
    "L_Finger11": ((1.7194, 0.0, 0.0), (1.629, 0.0, 0.0)),
    "L_Finger12": ((1.0997, 0.0, 0.0), (0.956, 0.0, 0.0)),
    "L_Finger0": ((0.806, -0.3489, 1.3213), (1.259, -0.298, 1.2526)),
    "L_Finger01": ((1.7898, 0.0, 0.0), (1.393, 0.0, 0.0)),
    "L_Finger02": ((1.207, 0.0, 0.0), (1.1, 0.0, 0.0)),
    "Anim_Attachment_LH": ((2.6761, -1.7124, 0), (2.6761, -1.7124, 0)),
}

# Standard Half-Life 2 bone directions: X axis (towards the next bone), then Y axis.
# Left side only; the right side is mirrored.
AXES = {
    "Pelvis": (1, 0, 0, 0, 0, 1),
    "Spine": (0, .0862, .9963, 0, -.9963, .0862),
    "Spine1": (0, .1153, .9933, 0, -.9933, .1153),
    "Spine2": (0, .0152, .9999, 0, -.9999, .0152),
    "Spine4": (0, -.1779, .9840, 0, -.9840, -.1779),
    "Neck1": (0, -.5475, .8368, 0, .8368, .5475),
    "Head1": (0, -.1719, .9851, 0, .9851, .1719),
    "L_Clavicle": (.9599, -.0055, -.2804, .2804, -.0069, .9599),
    "L_UpperArm": (.6449, .0470, -.7628, -.0303, .9989, .0359),
    "L_Forearm": (.6456, -.0134, -.7636, .0086, .9999, -.0102),
    "L_Hand": (.7229, .0306, -.6903, .6907, -.0057, .7231),
    "L_Thigh": (.0052, .0518, -.9986, -.0003, .9987, .0518),
    "L_Calf": (.0052, .0859, -.9963, -.0004, .9963, .0859),
    "L_Foot": (.0437, -.8329, -.5517, -.0235, .5512, -.8340),
    "L_Toe0": (.0523, -.9986, 0, -.0028, -.0001, -1),
    "L_Finger0": (.0802, -.5995, -.7963, .3513, .7646, -.5403),
    "L_Finger01": (.1598, -.4112, -.8975, .3240, .8806, -.3458),
    "L_Finger02": (.2675, -.0724, -.9608, .2461, .9692, -.0045),
    "L_Finger1": (.3379, -.0030, -.9412, .8857, -.3371, .3191),
    "L_Finger11": (.0030, .1217, -.9926, .9480, -.3162, -.0359),
    "L_Finger12": (-.2254, .1976, -.9540, .9206, -.2774, -.2749),
    "L_Finger2": (.2835, .0610, -.9570, .9573, -.0772, .2786),
    "L_Finger21": (-.0781, .0896, -.9929, .9953, -.0502, -.0828),
    "L_Finger22": (-.2898, .1011, -.9517, .9553, -.0298, -.2941),
    "L_Finger3": (-.0038, .0984, -.9951, .9851, .1717, .0132),
    "L_Finger31": (-.2461, .0576, -.9675, .9540, .1906, -.2313),
    "L_Finger32": (-.6232, -.0200, -.7818, .7641, .1972, -.6142),
    "L_Finger4": (-.0736, .1751, -.9818, .8817, .4715, .0181),
    "L_Finger41": (-.4464, -.0339, -.8942, .7665, .5012, -.4016),
    "L_Finger42": (-.6208, -.1498, -.7695, .6357, .4782, -.6060),
}

# MPFB "Game engine" bone -> (game bone, game parent)
MAP = {
    "pelvis": ("Pelvis", None), "spine_01": ("Spine", "Pelvis"), "spine_02": ("Spine1", "Spine"),
    "spine_03": ("Spine2", "Spine1"), "neck_01": ("Neck1", "Spine4"), "head": ("Head1", "Neck1"),
}
for _s in "lr":
    _S = _s.upper() + "_"
    MAP.update({
        f"clavicle_{_s}": (_S + "Clavicle", "Spine4"), f"upperarm_{_s}": (_S + "UpperArm", _S + "Clavicle"),
        f"lowerarm_{_s}": (_S + "Forearm", _S + "UpperArm"), f"hand_{_s}": (_S + "Hand", _S + "Forearm"),
        f"thigh_{_s}": (_S + "Thigh", "Pelvis"), f"calf_{_s}": (_S + "Calf", _S + "Thigh"),
        f"foot_{_s}": (_S + "Foot", _S + "Calf"), f"ball_{_s}": (_S + "Toe0", _S + "Foot")})
    for _i, _f in enumerate(("thumb", "index", "middle", "ring", "pinky")):
        MAP[f"{_f}_01_{_s}"] = (f"{_S}Finger{_i}", _S + "Hand")
        MAP[f"{_f}_02_{_s}"] = (f"{_S}Finger{_i}1", f"{_S}Finger{_i}")
        MAP[f"{_f}_03_{_s}"] = (f"{_S}Finger{_i}2", f"{_S}Finger{_i}1")

# Ragdoll part -> bones it covers
SOLIDS = {"Pelvis": ["Pelvis", "Spine"],
          "Spine2": ["Spine1", "Spine2", "Spine4", "L_Clavicle", "R_Clavicle"],
          "Head1": ["Head1", "Neck1"]}
for _S in ("L_", "R_"):
    for _p in ("UpperArm", "Forearm", "Thigh", "Calf"):
        SOLIDS[_S + _p] = [_S + _p]
    SOLIDS[_S + "Hand"] = [_S + "Hand"] + [f"{_S}Finger{a}{b}" for a in range(5) for b in ("", 1, 2)]
    SOLIDS[_S + "Foot"] = [_S + "Foot", _S + "Toe0"]

# How far each joint can turn, in degrees: x, y, z
LIMITS = {
    "Spine2": (-48, 48, -25, 25, -25, 50), "Head1": (-20, 20, -25, 25, -13, 30),
    "L_UpperArm": (-30, 30, -95, 84, -86, 26), "R_UpperArm": (-30, 30, -84, 95, -86, 26),
    "L_Forearm": (0, 0, 0, 0, -149, 4), "R_Forearm": (0, 0, 0, 0, -149, 4),
    "L_Hand": (-37, 37, 0, 0, -57, 59), "R_Hand": (-37, 37, 0, 0, -57, 59),
    "L_Thigh": (-12, 12, -73, 6, -93, 30), "R_Thigh": (-12, 12, -6, 73, -93, 30),
    "L_Calf": (0, 0, 0, 0, -8, 126), "R_Calf": (0, 0, 0, 0, -8, 126),
    "L_Foot": (0, 0, -6, 25, -15, 35), "R_Foot": (0, 0, -25, 6, -15, 35),
}
COLLIDE = [("R_Forearm", "R_Thigh"), ("R_Forearm", "L_Thigh"), ("L_Forearm", "R_Thigh"),
           ("L_Forearm", "L_Thigh"), ("R_Foot", "L_Calf"), ("L_Foot", "R_Calf"), ("L_Foot", "R_Foot"),
           ("R_Calf", "L_Calf"), ("R_Forearm", "Spine2"), ("L_Forearm", "Spine2"),
           ("R_Forearm", "Pelvis"), ("L_Forearm", "Pelvis")]


# ------------------------------------------------------------ checks
def clean(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def find_person():
    rigs = [o for o in bpy.data.objects if o.type == "ARMATURE"
            and all(n in o.data.bones for n in MAP) and any(c.type == "MESH" for c in o.children)]
    if bpy.context.object in rigs:
        rigs = [bpy.context.object]
    if len(rigs) != 1:
        raise RuntimeError(f"Expected one MPFB person with the 'Game engine' rig, found {len(rigs)}. "
                           "If there are several, click the skeleton you want and run this again.")
    return rigs[0]


def find_here(img):
    """A character made on another computer remembers that computer's MPFB folder. Use the one on this computer."""
    path = Path(bpy.path.abspath(img.filepath))
    tail = re.split(r"[\\/]mpfb[\\/]data[\\/]", img.filepath)
    if path.exists() or len(tail) != 2:
        return
    for data in sorted((Path(bpy.utils.user_resource("EXTENSIONS")) / ".user").glob("*/mpfb/data")):
        here = data.joinpath(*re.split(r"[\\/]+", tail[1]))
        if here.exists():
            img.filepath = str(here)
            return


def read_parts(rig):
    """List every mesh on the person with its images and MPFB asset folder."""
    parts = []
    for ob in [c for c in rig.children_recursive if c.type == "MESH" and not c.get("gmod_bone")]:
        if not ob.material_slots or not ob.material_slots[0].material:
            raise RuntimeError(f"{ob.name} has no material. Load it again in MPFB.")
        images = {}
        for node in ob.material_slots[0].material.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image:
                kind = "normal" if "normal" in (node.label + node.name + node.image.name).lower() else "color"
                if kind == "normal" or "diffuse" in (node.label + node.name).lower():
                    images[kind] = node.image
                else:
                    images.setdefault(kind, node.image)
        if "color" not in images:
            raise RuntimeError(f"{ob.name} has no color texture.")
        for img in images.values():
            find_here(img)
            if not img.packed_file and not Path(bpy.path.abspath(img.filepath)).exists():
                raise RuntimeError(f"Texture not found: {bpy.path.abspath(img.filepath)}")
        note = Path(bpy.path.abspath(images["color"].filepath)).parent / "gmod.json"
        if note.exists() and ob.name:                           # hints that come with our own library items
            hints = json.loads(note.read_text(encoding="utf-8"))
            for key, value in hints.items():
                ob["gmod_" + key] = value
        folders = re.split(r"[\\/]+", images["color"].filepath)
        kinds = [k for k in ("skins", "eyes", "eyebrows", "eyelashes", "hair", "clothes", "teeth", "tongue")
                 if k in folders]
        kind = kinds[0] if kinds else "clothes"
        after = folders[folders.index(kind) + 1] if kinds else ob.name
        if ob.get("gmod_kind"):                                 # made from a description, not an MPFB asset
            kind = ob["gmod_kind"]
            after = ob.name.split(".", 1)[1] if "." in ob.name else ob.name
            after = "body" if kind == "skins" else ob.name if after.isdigit() else after
            folders = [""]
        asset = Path(folders[-1]).stem if after == "materials" and folders[-1] else after
        parts.append({"ob": ob, "kind": kind, "asset": asset, "images": images,
                      "mat": f"{MODEL}_{clean(asset)}"})
    return parts


def check_first(parts):
    if not hasattr(bpy.types.Scene, "vs"):
        raise RuntimeError("Blender Source Tools is not enabled.")
    if len({p["mat"] for p in parts}) != len(parts):
        raise RuntimeError("Two parts share the same name: " + ", ".join(p["mat"] for p in parts))
    taken = [SCENE] if SCENE in bpy.data.scenes else []
    taken += [p["mat"] for p in parts if p["mat"] in bpy.data.materials or p["mat"] in bpy.data.objects]
    taken += [n for n in (f"{MODEL}_ref", f"{MODEL}_face", f"{MODEL}_phys", f"{MODEL}_rig")
              if n in bpy.data.collections or n in bpy.data.objects]
    if taken:
        raise RuntimeError("Stopped, nothing changed. Already in this .blend: " + ", ".join(taken))


def make_room():
    """Keep earlier output: move it into old_1, old_2 ... instead of overwriting it."""
    found = [d for d in (SOURCE, ROOT / "addon") if d.exists()]
    if found:
        n = 1
        while (ROOT / f"old_{n}").exists():
            n += 1
        (ROOT / f"old_{n}").mkdir()
        for d in found:
            d.rename(ROOT / f"old_{n}" / d.name)
        print(f"  earlier version kept in {ROOT / f'old_{n}'}")


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "xb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("ascii"))


# ------------------------------------------------------------ skeleton and pose
def unit(v):
    return v / np.linalg.norm(v)


def full(name):
    return ("ValveBiped." if name.startswith("Anim_") else VB) + name


def frame(name):
    """3x3 matrix whose columns are the game bone's X, Y and Z axes."""
    if name.startswith("Anim_"):                                # where the hands hold weapons
        side = name[-2]
        grip = [[0, 0, 1], [1, 0, 0], [0, 1, 0]] if side == "L" else [[0, 0, 1], [-1, 0, 0], [0, -1, 0]]
        return frame(side + "_Hand") @ np.array(grip, float)
    right = name.startswith("R_")
    a = np.array(AXES["L_" + name[2:] if right else name], float)
    x, y = a[:3].copy(), a[3:].copy()
    if right:
        x[0], y[0] = -x[0], -y[0]
    x = unit(x)
    y = unit(y - x * (x @ y))
    return np.column_stack([x, y, np.cross(x, y)])


def turn(a, b):
    """Smallest rotation taking direction a to direction b."""
    return np.array(Vector(a).rotation_difference(Vector(b)).to_matrix())


def solve_pose(rig):
    """Turn MPFB's relaxed pose into the game's straight-limbed pose.
    Returns a rotation and joint position (before, after) for each MPFB bone."""
    M = np.array(rig.matrix_world)
    bones = rig.data.bones
    head = {b.name: M[:3, :3] @ np.array(b.head_local) + M[:3, 3] for b in bones}
    tail = {b.name: M[:3, :3] @ np.array(b.tail_local) + M[:3, 3] for b in bones}
    rot = {"Root": np.eye(3)}
    for b in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"):
        rot[b] = np.eye(3)
    for s in "lr":
        S = s.upper() + "_"

        def aim(bone, target, parent):
            now = rot[parent] @ (target - head[bone])
            rot[bone] = turn(now, frame(MAP[bone][0])[:, 0]) @ rot[parent]

        aim(f"clavicle_{s}", head[f"upperarm_{s}"], "spine_03")
        aim(f"upperarm_{s}", head[f"lowerarm_{s}"], f"clavicle_{s}")
        aim(f"lowerarm_{s}", head[f"hand_{s}"], f"upperarm_{s}")
        # hand: line up both the direction of the palm and the row of knuckles
        knuckles = [head[f"{f}_01_{s}"] for f in ("index", "middle", "ring", "pinky")]
        side = 1 if s == "l" else -1
        x = unit(np.mean(knuckles, axis=0) - head[f"hand_{s}"])
        z = side * (knuckles[0] - knuckles[3])
        z = unit(z - x * (x @ z))
        rot[f"hand_{s}"] = frame(S + "Hand") @ np.column_stack([x, np.cross(z, x), z]).T
        # share the wrist's twist with the forearm
        axis = frame(S + "Forearm")[:, 0]
        q = Matrix(rot[f"hand_{s}"] @ rot[f"lowerarm_{s}"].T).to_quaternion()
        twist = 2 * np.arctan2(np.array(q.axis) @ axis * np.sin(q.angle / 2), np.cos(q.angle / 2))
        twist = (twist + np.pi) % (2 * np.pi) - np.pi
        rot[f"lowerarm_{s}"] = np.array(Matrix.Rotation(twist / 2, 3, Vector(axis))) @ rot[f"lowerarm_{s}"]
        for f in ("thumb", "index", "middle", "ring", "pinky"):
            aim(f"{f}_01_{s}", head[f"{f}_02_{s}"], f"hand_{s}")
            aim(f"{f}_02_{s}", head[f"{f}_03_{s}"], f"{f}_01_{s}")
            aim(f"{f}_03_{s}", tail[f"{f}_03_{s}"], f"{f}_02_{s}")
        rot[f"thigh_{s}"] = turn(head[f"calf_{s}"] - head[f"thigh_{s}"], frame(S + "Thigh")[:, 0])
        aim(f"calf_{s}", head[f"foot_{s}"], f"thigh_{s}")
        rot[f"foot_{s}"] = rot[f"ball_{s}"] = np.eye(3)         # keep the soles flat
        print(f"  {s.upper()} wrist twist shared with the forearm: {np.degrees(twist):.0f} degrees")
    pos = {}
    for b in bones:                                             # parents always come first
        p = b.parent.name if b.parent else None
        pos[b.name] = head[b.name] if p is None else pos[p] + rot[p] @ (head[b.name] - head[p])
    return rot, head, pos


# ------------------------------------------------------------ meshes
def bake(part, scene, rot, head, pos):
    """Copy one MPFB mesh with its shape applied and move it into the game pose.
    Returns the vertex positions, the mesh, and weights per game bone."""
    src = part["ob"]
    tmp = src.copy()
    tmp.data = src.data.copy()
    scene.collection.objects.link(tmp)
    for m in [m for m in tmp.modifiers if m.type in {"ARMATURE", "SUBSURF"}]:
        tmp.modifiers.remove(m)
    layer = scene.view_layers[0]
    layer.update()
    deps = layer.depsgraph
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
    M = np.array(src.matrix_world)
    names = [g.name for g in src.vertex_groups]
    bpy.data.objects.remove(tmp)

    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3) @ M[:3, :3].T + M[:3, 3]
    order = list(MAP)
    W = np.zeros((n, len(order)))
    for v in me.vertices:
        for g in v.groups:
            name = names[g.group]
            if name in MAP:
                W[v.index, order.index(name)] += g.weight
    empty = W.sum(1) < 1e-6
    if empty.any():
        print(f"  {src.name}: {empty.sum()} vertices had no bone and now follow the head or nearest bone")
        joints = np.array([head[b] for b in order])
        near = np.argmin(((co[empty][:, None] - joints[None]) ** 2).sum(-1), axis=1)
        W[np.where(empty)[0], near] = 1
    W /= W.sum(1, keepdims=True)
    out = np.zeros_like(co)
    for i, b in enumerate(order):
        w = W[:, i]
        if w.any():
            out += w[:, None] * ((co - head[b]) @ rot[b].T + pos[b])
    return out, me, W, order


def split_chest(co, W, order, low, high):
    """MPFB has one long chest bone; the game has two. Blend between them by height."""
    chest = order.index("spine_03")
    t = np.clip((co[:, 2] - low) / (high - low), 0, 1)
    t = t * t * (3 - 2 * t)
    names = [MAP[b][0] for b in order] + ["Spine4"]
    W = np.column_stack([W, W[:, chest] * t])
    W[:, chest] *= 1 - t
    return W, names


def set_weights(ob, W, names):
    """Write weights: at most 3 bones per vertex, adding up to 1."""
    top = np.argsort(-W, axis=1)[:, :3]
    small = np.zeros_like(W)
    rows = np.arange(len(W))[:, None]
    small[rows, top] = W[rows, top]
    small[small < 0.02] = 0
    small /= small.sum(1, keepdims=True)
    ob.vertex_groups.clear()
    for i, n in enumerate(names):
        idx = np.nonzero(small[:, i])[0]
        if len(idx):
            g = ob.vertex_groups.new(name=VB + n)
            for v in idx:
                g.add([int(v)], float(small[v, i]), "REPLACE")
    return small


def read_weights(ob, me, names):
    W = np.zeros((len(me.vertices), len(names)))
    col = [names.index(g.name) for g in ob.vertex_groups]
    for v in me.vertices:
        for g in v.groups:
            W[v.index, col[g.group]] = g.weight
    W[W.sum(1) < 1e-6, 0] = 1
    return W / W.sum(1, keepdims=True)


def drop_invisible(me, alpha):
    """Remove faces that sit entirely on fully transparent texture (MPFB's outer eye shell)."""
    h, w = alpha.shape
    uv = me.uv_layers.active.data
    bad = []
    for p in me.polygons:
        c = np.mean([uv[i].uv[:] for i in p.loop_indices], axis=0)
        if alpha[int(c[1] % 1 * h) % h, int(c[0] % 1 * w) % w] < 0.03:
            bad.append(p.index)
    if bad:
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in bad], context="FACES")
        bm.to_mesh(me)
        bm.free()
    return len(bad)


def reduce_mesh(ob, scene, keep, spare=None):
    if keep >= 1:
        return
    mod = ob.modifiers.new("less detail", "DECIMATE")
    mod.ratio = keep
    if spare is not None and spare.any():                       # keep every point of the face
        g = ob.vertex_groups.new(name="reduce here")
        g.add([int(i) for i in np.nonzero(~spare)[0]], 1.0, "REPLACE")
        mod.vertex_group = g.name
        mod.ratio = spare.mean() + (1 - spare.mean()) * keep
    layer = scene.view_layers[0]
    layer.update()
    old = ob.data
    ob.data = bpy.data.meshes.new_from_object(ob.evaluated_get(layer.depsgraph),
                                              preserve_all_data_layers=True, depsgraph=layer.depsgraph)
    ob.modifiers.remove(mod)
    bpy.data.meshes.remove(old)
    if spare is not None and spare.any():
        ob.vertex_groups.remove(ob.vertex_groups["reduce here"])


def make_rig(scene, joints):
    arm = bpy.data.armatures.new(f"{MODEL}_rig")
    rig = bpy.data.objects.new(f"{MODEL}_rig", arm)
    scene.collection.objects.link(rig)
    scene.view_layers[0].objects.active = rig
    with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0], object=rig,
                                   active_object=rig, selected_objects=[rig]):
        bpy.ops.object.mode_set(mode="EDIT")
        for name, (p, parent) in joints.items():
            eb = arm.edit_bones.new(full(name))
            eb.length = 1.2 if "Finger" in name else 3
            m = np.eye(4)
            m[:3, :3], m[:3, 3] = frame(name), p
            eb.matrix = Matrix(m)
            if parent:
                eb.parent = arm.edit_bones[full(parent)]
        bpy.ops.object.mode_set(mode="OBJECT")
    arm.vs.implicit_zero_bone = False
    arm.display_type = "STICK"
    rig.show_in_front = True
    return rig


def attach(ob, rig):
    ob.parent = rig
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig


def tuck_under(scene, inner, outer):
    """Pull parts of one garment (shoes) back inside another (trousers) where they poke through."""
    layer = scene.view_layers[0]
    layer.update()
    tree = BVHTree.FromPolygons([v.co[:] for v in outer.data.vertices],
                                [p.vertices[:] for p in outer.data.polygons])
    hem = min(v.co.z for v in outer.data.vertices)
    moved = 0
    for v in inner.data.vertices:
        if v.co.z < hem + 0.3:
            continue
        near, normal, _, dist = tree.find_nearest(v.co)
        if near is None or dist > 2:
            continue
        depth = (v.co - near).dot(normal)
        if depth > -0.35:
            v.co = near - normal * 0.35
            moved += 1
    inner.data.update()
    return moved


CUT = {}                        # clothes with holes: material name -> see-through map


def covered_by(hits, point, direction, reach, back):
    """Is this point behind cloth? Holes and rips in the cloth don't count."""
    tree, faces = hits
    start = point - direction * back
    left = reach + back
    for _ in range(4):
        q, _, f, d = tree.ray_cast(start, direction, left)
        if q is None:
            return False
        ob, loops, verts = faces[f]
        if ob.name not in CUT:
            return True
        a, b, c = (np.array(ob.data.vertices[i].co) for i in verts)
        m = np.linalg.lstsq(np.stack([b - a, c - a], 1), np.array(q) - a, rcond=None)[0]
        uv = np.array([ob.data.uv_layers.active.data[i].uv[:] for i in loops])
        u, v = np.array([1 - m.sum(), *m]) @ uv
        h, w = CUT[ob.name].shape
        if CUT[ob.name][min(int((1 - v % 1) * h), h - 1), min(int(u % 1 * w), w - 1)] > 102:
            return True
        start, left = q + direction * .02, left - d - .02
    return False


def remove_hidden_skin(scene, body, clothes):
    """Delete skin well inside the clothes and nudge the remaining covered edge inwards."""
    layer = scene.view_layers[0]
    layer.update()
    verts, polys, faces = [], [], []
    for ob in clothes:
        base = len(verts)
        verts += [v.co[:] for v in ob.data.vertices]
        ob.data.calc_loop_triangles()
        for t in ob.data.loop_triangles:
            polys.append([base + i for i in t.vertices])
            faces.append((ob, list(t.loops), list(t.vertices)))
    tree = BVHTree.FromPolygons(verts, polys)
    me = body.data
    n = len(me.vertices)
    covered = np.zeros(n, bool)
    for v in me.vertices:
        for back in (0.0, 0.5):
            if covered_by((tree, faces), v.co, v.normal, 2.0, back):
                covered[v.index] = True
                break
    co = np.array([v.co[:] for v in me.vertices])
    seen = KDTree(int((~covered).sum()))
    for i, k in enumerate(np.nonzero(~covered)[0]):
        seen.insert(co[k], i)
    seen.balance()
    deep = np.array([covered[i] and seen.find(co[i])[2] > 1.4 for i in range(n)])
    for i in np.nonzero(covered & ~deep)[0]:
        me.vertices[int(i)].co -= me.vertices[int(i)].normal * 0.15
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    gone = [f for f in bm.faces if all(deep[v.index] for v in f.verts)]
    count = len(gone)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(me)
    bm.free()
    me.update()
    return count


def make_collision(scene, rig, cloud, mat):
    """One simple convex shape per ragdoll part, wrapped around the vertices it covers."""
    golden = np.pi * (3 - 5 ** 0.5)
    k = np.arange(40)
    z = 1 - (2 * k + 1) / len(k)
    r = np.sqrt(1 - z * z)
    dirs = np.column_stack([r * np.cos(golden * k), r * np.sin(golden * k), z])
    bm = bmesh.new()
    groups = []
    for solid, bones in SOLIDS.items():
        pts = np.vstack([cloud[b] for b in bones if b in cloud])
        pts = pts[np.unique(np.argmax(pts @ dirs.T, axis=0))]
        mid = pts.mean(0)
        pts = mid + (pts - mid) * 0.94                          # small gap between neighbours
        one = bmesh.new()
        vs = [one.verts.new(p) for p in pts]
        res = bmesh.ops.convex_hull(one, input=vs)
        junk = [v for v in one.verts if not v.link_faces]
        bmesh.ops.delete(one, geom=junk, context="VERTS")
        bmesh.ops.recalc_face_normals(one, faces=one.faces)
        me = bpy.data.meshes.new("tmp")
        one.to_mesh(me)
        one.free()
        start = len(bm.verts)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        groups.append((solid, range(start, len(bm.verts))))
    me = bpy.data.meshes.new(f"{MODEL}_phys")
    bm.to_mesh(me)
    bm.free()
    me.uv_layers.new(name="UVMap")
    me.materials.append(mat)
    me.shade_smooth()               # the compiler needs smooth-shaded collision shapes
    ob = bpy.data.objects.new(f"{MODEL}_phys", me)
    scene.collection.objects.link(ob)
    for solid, idx in groups:
        ob.vertex_groups.new(name=VB + solid).add(list(idx), 1.0, "REPLACE")
    attach(ob, rig)
    ob.display_type = "WIRE"
    ob.hide_render = True
    return ob


# ------------------------------------------------------------ textures
def load_pixels(img, size):
    """Read an image as rows from the top, RGBA 0-255, without touching the original."""
    c = img.copy()
    w = min(size, 2 ** int(np.log2(c.size[0])))
    h = min(size, 2 ** int(np.log2(c.size[1])))
    if (w, h) != tuple(c.size):
        c.scale(w, h)
    px = np.empty(w * h * 4, np.float32)
    c.pixels.foreach_get(px)
    bpy.data.images.remove(c)
    return np.clip(px.reshape(h, w, 4)[::-1] * 255, 0, 255)


def dxt_blocks(px, alpha):
    """Compress to DXT1, or DXT5 when alpha is wanted."""
    h, w, _ = px.shape
    if h < 4 or w < 4:
        px = np.pad(px, ((0, max(0, 4 - h)), (0, max(0, 4 - w)), (0, 0)), "edge")
        h, w, _ = px.shape
    b = px.reshape(h // 4, 4, w // 4, 4, 4).swapaxes(1, 2).reshape(-1, 16, 4)
    rgb = b[..., :3]
    mid = rgb.mean(1, keepdims=True)
    d = rgb - mid
    cov = np.einsum("nij,nik->njk", d, d)
    axis = np.ones((len(b), 3)) / 3 ** 0.5
    for _ in range(6):
        axis = np.einsum("njk,nk->nj", cov, axis) + 1e-6
        axis /= np.linalg.norm(axis, axis=1, keepdims=True)
    t = np.einsum("nij,nj->ni", d, axis)
    ends = [np.clip(mid[:, 0] + axis * t.max(1)[:, None], 0, 255),
            np.clip(mid[:, 0] + axis * t.min(1)[:, None], 0, 255)]

    def q565(c):
        q = np.rint(c * [31 / 255, 63 / 255, 31 / 255]).astype(np.uint32)
        return q[:, 0] << 11 | q[:, 1] << 5 | q[:, 2]

    c0, c1 = q565(ends[0]), q565(ends[1])
    c0, c1 = np.maximum(c0, c1), np.minimum(c0, c1)

    def full(c):
        return np.column_stack([(c >> 11) * 255 / 31, (c >> 5 & 63) * 255 / 63, (c & 31) * 255 / 31])

    p0, p1 = full(c0), full(c1)
    pal = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], 1)
    idx = ((rgb[:, :, None] - pal[:, None]) ** 2).sum(-1).argmin(-1).astype(np.uint32)
    idx[c0 == c1] = 0
    bits = (idx << (2 * np.arange(16, dtype=np.uint32))).sum(1).astype(np.uint32)
    color = np.zeros(len(b), dtype=[("a", "<u2"), ("b", "<u2"), ("i", "<u4")])
    color["a"], color["b"], color["i"] = c0, c1, bits
    color = np.frombuffer(color.tobytes(), np.uint8).reshape(-1, 8)
    if not alpha:
        return color.tobytes()
    a = np.rint(b[..., 3])
    a0, a1 = a.max(1), a.min(1)
    steps = np.array([7, 0, 6, 5, 4, 3, 2, 1]) / 7
    pal = a0[:, None] * steps + a1[:, None] * (1 - steps)
    idx = np.abs(a[:, :, None] - pal[:, None]).argmin(-1).astype(np.uint64)
    idx[a0 == a1] = 0
    bits = (idx << (3 * np.arange(16, dtype=np.uint64))).sum(1).astype("<u8")
    ab = np.frombuffer(bits.tobytes(), np.uint8).reshape(-1, 8)[:, :6]
    return np.hstack([a0[:, None].astype(np.uint8), a1[:, None].astype(np.uint8), ab, color]).tobytes()


def vtf_bytes(px, kind):
    """Valve Texture 7.2. kind: 'color' (DXT1), 'alpha' (DXT5) or 'normal' (BGR888)."""
    h, w, _ = px.shape
    mips, cur = [], px.astype(np.float64)
    while True:
        mips.append(cur)
        ch, cw, _ = cur.shape
        if ch == cw == 1:
            break
        fy, fx = min(2, ch), min(2, cw)
        cur = cur.reshape(ch // fy, fy, cw // fx, fx, 4).mean(axis=(1, 3))
    thumb = next(m for m in mips if max(m.shape[:2]) <= 16)
    fmt, flags = {"color": (13, 0), "alpha": (15, 0x2000), "normal": (3, 0x80)}[kind]
    data = b""
    for m in reversed(mips):
        if kind == "normal":
            data += np.rint(m[..., 2::-1]).astype(np.uint8).tobytes()
        else:
            data += dxt_blocks(m, kind == "alpha")
    refl = (px[..., :3] / 255).mean(axis=(0, 1)) ** 2.2
    head = struct.pack("<4sIIIHHIHH4x3f4xfIBIBBH", b"VTF\0", 7, 2, 80, w, h, flags, 1, 0,
                       *refl, 1.0, fmt, len(mips), 13, thumb.shape[1], thumb.shape[0], 1)
    return head.ljust(80, b"\0") + dxt_blocks(thumb, False) + data


FINISH = {                      # how shiny: strength, tightness, color of the shine, share of it seen face-on
    "marble": (1.6, 28, "[1 1 1]", "[0.12 0.35 1]"), "gold": (5, 16, "[1 0.78 0.32]", "[0.6 0.8 1]"),
    "silver": (7, 24, "[0.9 0.95 1]", "[0.7 0.85 1]"), "leather": (0.8, 14, "[1 1 1]", "[0.15 0.3 0.8]"),
    "eye": (2.5, 60, "[1 1 1]", "[0.5 0.7 1]")}


def write_finish(part, lines):
    """Shiny materials need a normal map in this game, so give plain ones a flat one."""
    boost, tight, tint, fresnel = FINISH[part["ob"]["gmod_finish"]]
    if "normal" not in part["images"]:
        flat = np.tile([128., 128., 255., 255.], (8, 8, 1))
        write_new(MAT_DIR / (part["mat"] + "_normal.vtf"), vtf_bytes(flat, "normal"))
        lines.append(f'"$bumpmap" "{MAT_REL}/{part["mat"]}_normal"')
    lines += ['"$phong" "1"', f'"$phongexponent" "{tight}"', f'"$phongboost" "{boost}"', f'"$phongtint" "{tint}"',
              f'"$phongfresnelranges" "{fresnel}"']


def write_textures(part, px):
    see_through = part["kind"] in ("eyebrows", "eyelashes", "tattoo")
    cutout = part["kind"] == "hair" or (part["kind"] == "clothes" and (px[..., 3] < 128).mean() > 0.01)
    write_new(MAT_DIR / (part["mat"] + ".vtf"), vtf_bytes(px, "alpha" if see_through or cutout else "color"))
    lines = [f'"$basetexture" "{MAT_REL}/{part["mat"]}"']
    if "normal" in part["images"]:
        n = load_pixels(part["images"]["normal"], TEXTURE_SIZE)
        n[..., 1] = 255 - n[..., 1]                             # the game's green channel is flipped
        write_new(MAT_DIR / (part["mat"] + "_normal.vtf"), vtf_bytes(n, "normal"))
        lines.append(f'"$bumpmap" "{MAT_REL}/{part["mat"]}_normal"')
    if part["kind"] == "clothes" and not cutout:
        lines.append('"$nocull" "1"')                           # the inside of a collar is visible too
    if part["ob"].get("gmod_finish") in FINISH:
        write_finish(part, lines)
    if part["kind"] == "hair_solid":
        lines.append('"$nocull" "1"')
    lines.append('"$surfaceprop" "flesh"')
    if see_through:
        lines += ['"$translucent" "1"', '"$nocull" "1"', '"$decal" "1"']
    elif cutout:
        lines += ['"$alphatest" "1"', '"$alphatestreference" "0.4"', '"$nocull" "1"']
    else:
        lines.append('"$halflambert" "1"')
    if see_through or cutout:
        lines.append('"$halflambert" "1"')
    body = "\n".join("    " + line for line in lines)
    write_new(MAT_DIR / (part["mat"] + ".vmt"), f'"VertexLitGeneric"\n{{\n{body}\n}}\n')


# ------------------------------------------------------------ text files
def reference_smd(order):
    """The game's standard skeleton with our bone directions: only the lengths differ from our person."""
    ids = {n: i for i, n in enumerate(order)}
    nodes, pose = [], []
    for n, (_, parent) in order.items():
        right = n.startswith("R_") or n.endswith("_RH")
        key = "L_" + n[2:] if n.startswith("R_") else n.replace("_RH", "_LH")
        p = np.array(GAME_BONES[key][1 if FEMALE else 0], float)
        if right:                                               # mirrored bones have Z reversed
            p = p * ([-1, 1, 1] if parent == "Pelvis" else [1, 1, -1])
        R = frame(n) if parent is None else frame(parent).T @ frame(n)
        e = Matrix(R).to_euler()
        nodes.append(f'{ids[n]} "{full(n)}" {ids[parent] if parent else -1}')
        pose.append(f"{ids[n]} " + " ".join(f"{x:.6f}" for x in (*p, *e)))
    return "\n".join(["version 1", "nodes", *nodes, "end", "skeleton", "time 0", *pose, "end", ""])


def qc_text(eyes):
    head = f"{VB}Head1"
    q = [f"// Compile recipe for {MODEL} (playermodel and ragdoll)",
         "// Follows Garry's Mod's player model examples: github.com/robotboy655/gmod-animations",
         f'$modelname "{AUTHOR}/{MODEL}.mdl"', f'$cdmaterials "{MAT_REL}/"',
         '$surfaceprop "flesh"', '$contents "solid"', "$mostlyopaque", "$ambientboost",
         "$eyeposition 0 0 64", "$bbox -13 -13 0 13 13 72", "",
         f'$body "body" "{MODEL}_ref.smd"', "",
         f'$attachment "eyes" "{head}" {eyes[0]:.3f} {eyes[1]:.3f} {eyes[2]:.3f} absolute',
         f'$attachment "mouth" "{head}" 1.00 -5.20 0.00 rotate 0 -80 -90',
         f'$attachment "chest" "{VB}Spine4" -4.00 4.00 0.00 rotate 0 83 90',
         f'$attachment "hips" "{VB}Pelvis" 0 0 0 rotate -90 -90 0',
         f'$attachment "lefthand" "{VB}L_Hand" 3.50 -0.50 0.00 rotate 0 0 0',
         f'$attachment "righthand" "{VB}R_Hand" 3.50 -0.50 0.00 rotate 0 0 0',
         '$attachment "anim_attachment_RH" "ValveBiped.Anim_Attachment_RH" 0 0 0 rotate -90 0 -90',
         '$attachment "anim_attachment_LH" "ValveBiped.Anim_Attachment_LH" 0 0 0 rotate -90 0 -90',
         f'$attachment "anim_attachment_head" "{head}" 0 0 0 rotate -90 0 -90', "",
         f'$bonemerge "{VB}R_Hand"', f'$bonemerge "{VB}L_Hand"',
         '$bonemerge "ValveBiped.Anim_Attachment_RH"', '$bonemerge "ValveBiped.Anim_Attachment_LH"', "",
         f'$ikchain "rhand" "{VB}R_Hand" Z 0 knee 0.707 0.707 0',
         f'$ikchain "lhand" "{VB}L_Hand" Z 0 knee 0.707 0.707 0',
         f'$ikchain "rfoot" "{VB}R_Foot" Z 0 knee 0.707 -0.707 0 pad 5 center 4 0 0',
         f'$ikchain "lfoot" "{VB}L_Foot" Z 0 knee 0.707 -0.707 0 pad 5 center 4 0 0',
         '$ikautoplaylock "rfoot" 1.0 0.1', '$ikautoplaylock "lfoot" 1.0 0.1', "",
         f'$sequence "reference" "{MODEL}_reference.smd" fps 1',
         f'$sequence "ragdoll" "{MODEL}_ref.smd" fps 1 activity "ACT_DIERAGDOLL" 1', "",
         f'$includemodel "{"f" if FEMALE else "m"}_anm.mdl"', "",
         "// The proportion trick: must stay after every other sequence",
         f'$animation "a_proportions" "{MODEL}_ref.smd" subtract "reference" 0',
         '$sequence "proportions" "a_proportions" predelta autoplay', "",
         f'$collisionjoints "{MODEL}_phys.smd"', "{",
         f"    $mass {MASS}", "    $inertia 10", "    $damping 0.01", "    $rotdamping 1.5",
         f'    $rootbone "{VB}Pelvis"', ""]
    for bone, lim in LIMITS.items():
        for i, ax in enumerate("xyz"):
            q.append(f'    $jointconstrain "{VB}{bone}" {ax} limit {lim[2 * i]} {lim[2 * i + 1]} 0')
    q.append("")
    q += [f'    $jointcollide "{VB}{a}" "{VB}{b}"' for a, b in COLLIDE]
    q += ["", "    $animatedfriction 1 400 0.5 0.3 0", "}", ""]
    return "\n".join(q)


def lua_text():
    name = f"{AUTHOR}_{MODEL}"
    return f'''-- Adds {TITLE} to the player model menu
player_manager.AddValidModel( "{name}", "models/{AUTHOR}/{MODEL}.mdl", "{TITLE}", "{AUTHOR}" )
player_manager.AddValidHands( "{name}", "models/weapons/c_arms_citizen.mdl", 0, "0000000" )
'''


def license_of(part):
    """Look for a CC0 statement in the asset's own MPFB files."""
    image = Path(bpy.path.abspath(part["images"]["color"].filepath))
    folder = image.parent
    for f in [f for e in ("*.mhclo", "*.mhmat") for f in folder.glob(e)] if folder.exists() else []:
        text = f.read_text(encoding="utf-8", errors="ignore")
        if folder.name == "materials" and image.name not in text:
            continue
        if "CC0" in text:
            return "CC0", f"stated in {f.name}"
    return "CHECK", "no license statement found; look it up before sharing"


def add_to_asset_list(parts):
    old = ASSETS.read_text(encoding="utf-8") if ASSETS.exists() else ""
    if any(line.startswith(MODEL + ",") for line in old.splitlines()):
        print("  ASSETS.csv already lists this model; left alone")
        return
    ASSETS.parent.mkdir(parents=True, exist_ok=True)
    with open(ASSETS, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        if not old:
            w.writerow(["model", "asset", "maker", "license", "source", "notes"])
        elif not old.endswith("\n"):
            f.write("\n")
        w.writerow([MODEL, "body mesh and rig", "MakeHuman Community", "CC0", "MPFB add-on", ""])
        for p in parts:
            image = Path(bpy.path.abspath(p["images"]["color"].filepath))
            if p["ob"].get("gmod_license") and not (p["kind"] == "skins" and image.parent.exists()):
                w.writerow([MODEL, p["ob"].name, p["ob"].get("gmod_maker", ""), p["ob"]["gmod_license"], "Made from a description", ""])
                continue
            lic, note = license_of(p)
            w.writerow([MODEL, f'{p["kind"]}/{p["asset"]}', "see the asset's own file", lic,
                        "MPFB asset library", note])


# ------------------------------------------------------------ main
STYLE_ON = CFG.get("STYLE") == "DARK" and "STYLE" in globals()


def repaint_preview(ob, px):
    """Show the repainted texture in Blender too."""
    h, w = px.shape[:2]
    img = bpy.data.images.new(ob.name, w, h, alpha=True)
    img.pixels.foreach_set((px[::-1] / 255).astype(np.float32).ravel())
    img.pack()
    for node in ob.material_slots[0].material.node_tree.nodes:
        if node.type == "TEX_IMAGE":
            node.image = img


def main():
    src_rig = find_person()
    parts = read_parts(src_rig)
    check_first(parts)
    print(f"\nBuilding {MODEL} from {src_rig.name}")
    rot, head, pos = solve_pose(src_rig)
    make_room()

    scene = bpy.data.scenes.new(SCENE)
    scene.unit_settings.system = "NONE"
    ref = bpy.data.collections.new(f"{MODEL}_ref")
    scene.collection.children.link(ref)

    baked = [(p, *bake(p, scene, rot, head, pos)) for p in parts]
    floor = min(b[1][:, 2].min() for b in baked)

    def to_units(v):
        return (np.asarray(v) - [0, 0, floor]) * UNITS

    joints = {MAP[b][0]: (to_units(pos[b]), MAP[b][1]) for b in MAP}
    chest, neck = joints["Spine2"][0], joints["Neck1"][0]
    joints["Spine4"] = (chest + (neck - chest) * 0.73, "Spine2")
    for side in "LR":
        p = joints[side + "_Hand"][0] + frame(side + "_Hand") @ np.array([2.6761, -1.7124, 0])
        joints[f"Anim_Attachment_{side}H"] = (p, side + "_Hand")
    order, todo = {}, dict(joints)
    while todo:                                                 # parents first
        for n in [n for n, (_, p) in todo.items() if p is None or p in order]:
            order[n] = todo.pop(n)
    rig = make_rig(scene, order)

    cloud, total, pending = {}, 0, []
    for part, co, me, W, names in baked:
        co = to_units(co)
        W, names = split_chest(co, W, names, chest[2] + (neck[2] - chest[2]) * 0.4,
                               chest[2] + (neck[2] - chest[2]) * 0.85)
        me.vertices.foreach_set("co", co.ravel())
        me.update()
        me.name = part["mat"]
        ob = bpy.data.objects.new(part["mat"], me)
        ref.objects.link(ob)
        set_weights(ob, W, [n[len(VB):] if n.startswith(VB) else n for n in names])
        px = load_pixels(part["images"]["color"], min(2048 if STYLE_ON else 4096, int(part["ob"].get("gmod_texture", TEXTURE_SIZE))))
        gone = drop_invisible(me, px[::-1, :, 3] / 255) if part["kind"] == "eyes" else 0
        spare = W[:, [i for i, n in enumerate(names) if n in ("Head1", "Neck1")]].sum(1) > .5 if part["kind"] == "skins" and CFG.get("FACE") else None
        reduce_mesh(ob, scene, part["ob"].get("gmod_keep", KEEP.get(part["kind"], 1)), spare)
        me = ob.data
        groups = [VB + n for n in names]
        small = set_weights(ob, read_weights(ob, me, groups), names)
        me.name = part["mat"]

        mat = bpy.data.materials.new(part["mat"])
        if not mat.node_tree:
            mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Roughness"].default_value = 0.8
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = part["images"]["color"]
        links.new(tex.outputs["Color"], shader.inputs["Base Color"])
        if part["kind"] in ("hair", "eyebrows", "eyelashes", "tattoo") or part["mat"] in CUT or (px[..., 3] < 128).mean() > .01:
            links.new(tex.outputs["Alpha"], shader.inputs["Alpha"])
        me.materials.clear()
        me.materials.append(mat)
        me.shade_smooth()
        attach(ob, rig)

        pts = np.array([v.co[:] for v in me.vertices])
        if part["kind"] in ("skins", "clothes"):
            for i, n in enumerate(names):
                sel = small.argmax(1) == i
                if sel.any():
                    cloud[n] = np.vstack([cloud[n], pts[sel]]) if n in cloud else pts[sel]
        if (px[..., 3] < 128).mean() > .01 and part["kind"] in ("clothes", "hair"):
            CUT[part["mat"]] = px[..., 3]
        pending.append((part, px, ob))
        me.calc_loop_triangles()
        total += len(me.loop_triangles)
        print(f'  {part["mat"]}: {len(me.loop_triangles)} triangles' + (f", {gone} invisible faces removed" if gone else ""))

    clothes = [ref.objects[p["mat"]] for p in parts if p["kind"] == "clothes"]
    shoes = [o for o in clothes if any(w in o.name for w in ("shoe", "boot", "sneaker"))]
    for shoe in shoes:
        for other in [o for o in clothes if o not in shoes]:
            print(f"  {shoe.name}: {tuck_under(scene, shoe, other)} points tucked under {other.name}")
    for part in [p for p in parts if p["kind"] == "skins"]:
        print(f'  hidden skin removed: {remove_hidden_skin(scene, ref.objects[part["mat"]], clothes)} triangles')
    eyes = [np.mean([v.co[:] for v in ref.objects[p["mat"]].data.vertices], axis=0) for p in parts if p["kind"] == "eyes"]
    make_collision(scene, rig, cloud, ref.objects[0].material_slots[0].material)
    for part, px, ob in pending:
        if STYLE_ON:
            part["images"].pop("normal", None)
            part["ob"]["gmod_finish"] = ""
    if STYLE_ON:
        solid = [o for p, _, o in pending if p["kind"] not in ("tattoo", "eyebrows", "eyelashes")]
        tree = STYLE.scene_tree(solid)
        bare = STYLE.scene_tree([o for o in solid if o.name not in CUT])        # skin seen through rips is not in the dark
    for part, px, ob in pending:
        if STYLE_ON:
            px = STYLE.paint(part, px, ob, bare if part["kind"] == "skins" else tree)
            repaint_preview(ob, px)
        write_textures(part, px)
    if STYLE_ON:
        STYLE.outline(globals(), ref, rig, parts, CUT)
    if CFG.get("FACE") and "FACE" in globals():
        FACE.add(parts, ref, head, pos, to_units, UNITS)
    add_to_asset_list(parts)
    if "PIECES" in globals():                                   # masks, armor ... attached in the GMod tab
        PIECES.add(globals(), ref, rig, rot, head, pos, to_units, joints)
    recipe = qc_text(eyes[0] if eyes else joints["Head1"][0] + [0, -3, 2.5])
    moving = [o for o in ref.objects if o.data.shape_keys]
    if moving and len(moving) < len(ref.objects):               # moving parts go in a file of their own
        group = bpy.data.collections.new(f"{MODEL}_face")
        scene.collection.children.link(group)
        for ob in moving:
            ref.objects.unlink(ob)
            group.objects.link(ob)
        plain = f'$body "body" "{MODEL}_ref.smd"'
        recipe = recipe.replace(plain, plain + "\n" + FACE.qc_block(MODEL, FACE.slider_order(group)))
    else:
        for ob in moving:
            ob.shape_key_clear()
    sizes = [sum(len(p.vertices) - 2 for o in c.objects for p in o.data.polygons)
             for c in scene.collection.children if c.name.startswith(MODEL)]
    print("  total: " + " + ".join(map(str, sizes)) + " triangles")
    if max(sizes) > 60000 or sum(sizes) > 100000:
        raise RuntimeError(f"This character has {sum(sizes)} triangles, too many for the game. Remove some clothes or hair.")
    write_new(SOURCE / f"{MODEL}.qc", recipe)
    write_new(SOURCE / f"{MODEL}_reference.smd", reference_smd(order))
    write_new(LUA, lua_text())

    scene.vs.export_path = str(SOURCE)
    scene.vs.export_format = "SMD"
    scene.vs.smd_format = "SOURCE"
    scene.vs.up_axis = "Z"
    rig.vs.export = False
    if bpy.context.window:
        bpy.context.window.scene = scene
        for area in bpy.context.window.screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.clip_end = max(space.clip_end, 5000)
                space.shading.type = "MATERIAL"
                space.region_3d.view_location = (0, 0, 36)
                space.region_3d.view_distance = 160
    print(f"PERSON READY. Files are in {ROOT}")


main()
