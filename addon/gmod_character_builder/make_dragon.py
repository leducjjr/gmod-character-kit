"""
STEP 4 - TURN AN MPFB PERSON INTO A DRAGON
(Blender 5.3, Blender Source Tools 3.4.3, MPFB person with the "Game engine" rig,
 one casualsuit outfit and one pair of shoes)

What it does
  * works on COPIES of the MPFB person in a new scene
  * sculpts an original dragon head, horns, teeth, claws, wings, tail and spines
  * paints black and red scales with a white and yellow belly
  * turns the outfit into ninja clothes with a sash, scarf and wraps
  * adds bones for the wings and tail, a looping sway, and ragdoll shapes
  * writes two recipes: the playermodel, and a double-size ragdoll

What it will NOT do
  * change your MPFB person, delete anything, or overwrite a file.
    Run it again after changing a color or a shape: the earlier version moves to old_1, old_2 ...

The compile settings follow Garry's Mod's official player model examples:
https://github.com/robotboy655/gmod-animations (Facepunch Studios / Valve Software)
"""
import csv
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
MODEL = CFG.get("MODEL", "dragon01")
TITLE = CFG.get("TITLE", "Dragon")                # name shown in the player model menu
FEMALE = CFG.get("FEMALE", False)                  # True uses the game's female animations
ROOT = Path.home() / "GModModels" / MODEL
MASS = 95                       # kilograms
TEXTURE_SIZE = 1024             # largest texture, in pixels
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
    SOLIDS[_S + "Wing1"] = [_S + "Wing1"]
    SOLIDS[_S + "Wing2"] = [_S + "Wing2"] + [f"{_S}Wing{a}{b}" for a in "ABCD" for b in (1, 2)]
for _i in (1, 3, 5):
    SOLIDS[f"Tail{_i}"] = [f"Tail{_i}", f"Tail{_i + 1}"]

# How far each joint can turn, in degrees: x, y, z
LIMITS = {
    "Spine2": (-48, 48, -25, 25, -25, 50), "Head1": (-20, 20, -25, 25, -13, 30),
    "L_UpperArm": (-30, 30, -95, 84, -86, 26), "R_UpperArm": (-30, 30, -84, 95, -86, 26),
    "L_Forearm": (0, 0, 0, 0, -149, 4), "R_Forearm": (0, 0, 0, 0, -149, 4),
    "L_Hand": (-37, 37, 0, 0, -57, 59), "R_Hand": (-37, 37, 0, 0, -57, 59),
    "L_Thigh": (-12, 12, -73, 6, -93, 30), "R_Thigh": (-12, 12, -6, 73, -93, 30),
    "L_Calf": (0, 0, 0, 0, -8, 126), "R_Calf": (0, 0, 0, 0, -8, 126),
    "L_Wing1": (-15, 15, -45, 40, -30, 30), "R_Wing1": (-15, 15, -40, 45, -30, 30),
    "L_Wing2": (-10, 10, -30, 50, -15, 15), "R_Wing2": (-10, 10, -50, 30, -15, 15),
    "Tail1": (-10, 10, -30, 30, -25, 25), "Tail3": (-10, 10, -40, 40, -35, 35), "Tail5": (-10, 10, -45, 45, -40, 40),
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
        folders = re.split(r"[\\/]+", images["color"].filepath)
        kinds = [k for k in ("skins", "eyes", "eyebrows", "eyelashes", "hair", "clothes", "teeth", "tongue")
                 if k in folders]
        kind = kinds[0] if kinds else "clothes"
        after = folders[folders.index(kind) + 1] if kinds else ob.name
        asset = Path(folders[-1]).stem if after == "materials" else after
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
    taken += [m.name for m in bpy.data.materials if m.name.startswith(MODEL + "_")]
    taken += [n for n in (f"{MODEL}_ref", f"{MODEL}_phys", f"{MODEL}_rig")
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


EXTRA = {}


# ------------------------------------------------------------ skeleton and pose
def unit(v):
    return v / np.linalg.norm(v)


def full(name):
    if name in EXTRA:
        return "Dragon." + name
    return ("ValveBiped." if name.startswith("Anim_") else VB) + name


def frame(name):
    """3x3 matrix whose columns are the game bone's X, Y and Z axes."""
    if name in EXTRA:
        return EXTRA[name]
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
    for m in [m for m in tmp.modifiers if m.type in {"ARMATURE", "SUBSURF"} or m.name.startswith("Delete.")]:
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
            g = ob.vertex_groups.new(name=full(n))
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


def reduce_mesh(ob, scene, keep):
    if keep >= 1:
        return
    mod = ob.modifiers.new("less detail", "DECIMATE")
    mod.ratio = keep
    layer = scene.view_layers[0]
    layer.update()
    old = ob.data
    ob.data = bpy.data.meshes.new_from_object(ob.evaluated_get(layer.depsgraph),
                                              preserve_all_data_layers=True, depsgraph=layer.depsgraph)
    ob.modifiers.remove(mod)
    bpy.data.meshes.remove(old)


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


def remove_hidden_skin(scene, body, clothes):
    """Delete skin well inside the clothes and nudge the remaining covered edge inwards."""
    layer = scene.view_layers[0]
    layer.update()
    verts, polys = [], []
    for ob in clothes:
        base = len(verts)
        verts += [v.co[:] for v in ob.data.vertices]
        polys += [[base + i for i in p.vertices] for p in ob.data.polygons]
    tree = BVHTree.FromPolygons(verts, polys)
    me = body.data
    n = len(me.vertices)
    covered = np.zeros(n, bool)
    for v in me.vertices:
        for back in (0.0, 0.5):
            if tree.ray_cast(v.co - v.normal * back, v.normal, 2.0 + back)[0] is not None:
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
        ob.vertex_groups.new(name=full(solid)).add(list(idx), 1.0, "REPLACE")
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
    if len(b) > 40000:                                          # large textures in slices, to save memory
        rows = max(4, 40000 // (w // 4) * 4)
        return b"".join(dxt_blocks(px[i:i + rows], alpha) for i in range(0, h, rows))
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
    fmt, flags = {"color": (13, 0), "alpha": (15, 0x2000), "normal": (3, 0x80), "bump": (15, 0x2080)}[kind]
    data = b""
    for m in reversed(mips):
        if kind == "normal":
            data += np.rint(m[..., 2::-1]).astype(np.uint8).tobytes()
        else:
            data += dxt_blocks(m, kind in ("alpha", "bump"))
    refl = (px[..., :3] / 255).mean(axis=(0, 1)) ** 2.2
    head = struct.pack("<4sIIIHHIHH4x3f4xfIBIBBH", b"VTF\0", 7, 2, 80, w, h, flags, 1, 0,
                       *refl, 1.0, fmt, len(mips), 13, thumb.shape[1], thumb.shape[0], 1)
    return head.ljust(80, b"\0") + dxt_blocks(thumb, False) + data


# ------------------------------------------------------------ text files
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
            lic, note = license_of(p)
            w.writerow([MODEL, f'{p["kind"]}/{p["asset"]}', "see the asset's own file", lic,
                        "MPFB asset library", note])


# ============================================================ building blocks
def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def sd_ball(p, c, r):
    """Ellipsoid (approximate distance)."""
    r = np.broadcast_to(np.asarray(r, float), 3)
    q = (p - np.asarray(c, float)) / r
    n = np.linalg.norm(q, axis=1)
    return (n - 1) * r.min()


def sd_limb(p, a, b, ra, rb):
    """Capsule whose radius changes from ra to rb."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    t = np.clip((p - a) @ d / (d @ d), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * d, axis=1) - (ra + (rb - ra) * t)


def surface(sdf, lo, hi, step):
    """Turn a distance function into a quad mesh (surface nets)."""
    axes = [np.arange(l, h + step, step) for l, h in zip(lo, hi)]
    shape = tuple(len(a) for a in axes)
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)
    f = np.concatenate([sdf(g) for g in np.array_split(grid, max(1, len(grid) // 200000))]).reshape(shape)
    s = f < 0
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    cut = tuple(n - 1 for n in shape)
    total = np.zeros(cut + (3,))
    count = np.zeros(cut)
    for a in corners:
        for ax in range(3):
            if a[ax]:
                continue
            b = tuple(a[i] + (i == ax) for i in range(3))
            fa = f[tuple(slice(o, o + n) for o, n in zip(a, cut))]
            fb = f[tuple(slice(o, o + n) for o, n in zip(b, cut))]
            x = (fa < 0) != (fb < 0)
            t = np.where(x, fa / np.where(x, fa - fb, 1), 0)
            for i in range(3):
                total[..., i] += np.where(x, a[i] + (t if i == ax else 0), 0)
            count += x
    active = count > 0
    index = -np.ones(cut, int)
    index[active] = np.arange(active.sum())
    cells = np.argwhere(active)
    verts = np.asarray(lo) + (cells + total[active] / count[active][:, None]) * step
    faces = []
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        first = [slice(1, -1)] * 3
        first[ax] = slice(0, -1)
        second = list(first)
        second[ax] = slice(1, None)
        inside, outside = s[tuple(first)], s[tuple(second)]
        for want in (True, False):
            e = np.argwhere((inside == want) & (outside != want)) + [0 if i == ax else 1 for i in range(3)]
            du, dv = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[v]
            q = [index[tuple((e - o).T)] for o in (du * 0, du, du + dv, dv)]
            faces.append(np.stack(q if want else q[::-1], 1))
    return verts, np.vstack(faces)


def bend(points, n):
    """Smooth curve (Catmull-Rom) through points, sampled n times by length."""
    p = np.asarray(points, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(len(p) - 1):
        a, b, c, d = q[i:i + 4]
        t = np.linspace(0, 1, 24, endpoint=False)[:, None]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.vstack(out + [p[-1:]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, out[:, i]) for i in range(3)], 1)


def tube(path, radii, sides=8, flat=1.0, up=(0, 0, 1), closed_start=True):
    """Tube along a path. flat squashes it sideways. Returns verts, faces, uv per corner."""
    path = np.asarray(path, float)
    n = len(path)
    radii = np.broadcast_to(np.asarray(radii, float), n)
    d = np.gradient(path, axis=0)
    if np.allclose(path[0], path[-1]):                          # closed loop: make both ends match
        d[0] = d[-1] = path[1] - path[-2]
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    side = np.cross(d, up)
    side /= np.linalg.norm(side, axis=1, keepdims=True) + 1e-9
    top = np.cross(side, d)
    ang = np.arange(sides) * 2 * np.pi / sides
    verts = (path[:, None] + radii[:, None, None] * (np.cos(ang)[None, :, None] * side[:, None] * flat
                                                     + np.sin(ang)[None, :, None] * top[:, None])).reshape(-1, 3)
    faces, uvs = [], []
    for i in range(n - 1):
        for j in range(sides):
            k = (j + 1) % sides
            faces.append(((i + 1) * sides + j, (i + 1) * sides + k, i * sides + k, i * sides + j))
            uvs.append(((j / sides, (i + 1) / (n - 1)), ((j + 1) / sides, (i + 1) / (n - 1)),
                        ((j + 1) / sides, i / (n - 1)), (j / sides, i / (n - 1))))
    return verts, faces, uvs


def merge(items):
    """Join (verts, faces, uvs) pieces."""
    V, F, U, base = [], [], [], 0
    for v, f, u in items:
        V.append(v)
        F += [tuple(int(i) + base for i in q) for q in f]
        U += list(u)
        base += len(v)
    return np.vstack(V), F, U


def flip(item):
    """Mirror a piece to the other side of the body."""
    v, f, u = item
    return v * [-1, 1, 1], [tuple(q[::-1]) for q in f], [tuple(q[::-1]) for q in u]


# ============================================================ dragon anatomy (game units, facing -Y)
def lip_up(y):
    """Height of the upper lip above the head joint, for a distance y in front of it."""
    return 0.30 - 0.32 * np.sin(np.clip((-y - 1) / 11.5, 0, 1) * np.pi * 1.35)


def lip_low(y):
    return 0.15 + np.minimum(y, 0) * 0.215


def lip_width(y):
    return np.interp(-np.asarray(y, float), [2, 5, 9, 12, 13.2], [3.1, 2.55, 1.95, 1.65, 1.0])


def dragon_head(o):
    """Sculpt the head around the head joint o."""
    o = np.asarray(o, float)

    def sdf(p):
        p = p - o
        p[:, 0] = np.abs(p[:, 0])                               # left and right match
        d = sd_ball(p, (0, -0.4, 3.3), (3.7, 4.6, 3.4))         # skull
        neck = sd_limb(p, (0, 2.6, -8.5), (0, 0.8, 1.5), 4.1, 3.2)
        d = smin(d, sd_limb(p, (0, -3.2, 2.9), (0, -11.6, 1.75), 3.0, 1.75), 1.2)    # snout
        d = smin(d, sd_limb(p, (1.5, -3.6, 1.4), (1.0, -11.8, 0.95), 1.7, 1.15), 0.8)  # upper lip
        d = smin(d, sd_ball(p, (0, -13.0, 0.75), (0.9, 0.95, 1.25)), 0.6)            # hooked beak
        d = smin(d, sd_limb(p, (0, -4.6, 5.3), (0, -11.8, 3.35), 0.7, 0.4), 0.7)     # nose ridge
        d = smin(d, sd_ball(p, (1.15, -12.1, 2.95), (0.95, 1.15, 0.85)), 0.5)        # nostril bump
        d = smin(d, sd_limb(p, (0.9, -7.6, 3.95), (3.75, -2.4, 5.45), 0.62, 1.0), 0.40)  # angry brow
        d = smin(d, sd_limb(p, (3.75, -2.4, 5.45), (5.2, 1.8, 7.3), 1.0, 0.12), 0.5)   # brow spike
        d = smin(d, sd_limb(p, (2.7, -5.4, 1.5), (3.7, -0.6, 1.4), 1.0, 1.5), 0.7)   # cheekbone
        d = smin(d, sd_limb(p, (3.7, 0.0, 1.8), (5.8, 5.0, 3.2), 1.0, 0.10), 0.6)    # cheek spikes
        d = smin(d, sd_limb(p, (3.6, 0.2, 0.0), (5.4, 4.6, -0.4), 0.9, 0.10), 0.6)
        d = smax(d, -sd_ball(p, (3.05, -4.9, 3.2), (1.35, 1.7, 0.85)), 0.25)       # eye socket
        d = smax(d, -sd_ball(p, (1.55, -13.0, 3.15), (0.36, 0.6, 0.36)), 0.15)       # nostril
        jaw = sd_limb(p, (1.9, 0.2, -1.5), (1.05, -10.4, -3.7), 1.9, 1.05)           # lower jaw
        jaw = smin(jaw, sd_limb(p, (0, -1.0, -2.4), (0, -10.9, -4.0), 1.9, 0.95), 1.0)
        jaw = smin(jaw, sd_limb(p, (2.6, 0.6, -1.7), (4.6, 4.4, -3.4), 1.0, 0.10), 0.6)  # jaw spike
        jaw = smin(jaw, sd_limb(p, (0, -10.4, -4.3), (0, -11.6, -7.0), 0.75, 0.08), 0.5)  # chin spikes
        jaw = smin(jaw, sd_limb(p, (1.2, -7.6, -4.2), (1.5, -7.9, -6.0), 0.6, 0.08), 0.5)
        y, z = p[:, 1], p[:, 2]
        d = smax(d, lip_up(y) - z + 40 * np.clip(y + 1.2, 0, 1) * -1, 0.3)           # cut each jaw at its lip
        jaw = smax(jaw, z - lip_low(y) - 40 * np.clip(y + 1.2, 0, 1), 0.3)
        d = smin(np.minimum(d, jaw), neck, 1.3)
        mouth = sd_limb(p, (0, -1.6, -0.35), (0, -12.0, -1.3), 0.75, 0.9)            # keep the mouth open
        return smax(d, -mouth, 0.3)

    return surface(sdf, o + [-7, -15.5, -9], o + [7, 7, 9.5], 0.40)


def cone(points, r0, r1=0.04, n=8, sides=6, flat=1.0, up=(0, 0, 1)):
    path = bend(points, n)
    t = np.linspace(0, 1, n)
    return tube(path, (r0 - r1) * (1 - t) ** 0.8 + r1, sides, flat, up)


def cell(item, k, of=4):
    """Move a piece's texture into one column of the shared horn texture."""
    v, f, u = item
    return v, f, [tuple(((k + 0.04 + 0.92 * a) / of, b) for a, b in q) for q in u]


def horns_and_teeth(o):
    """Returns the piece, and 1 for each point that belongs to a lower tooth."""
    o = np.asarray(o, float)
    out = []
    path = bend(o + np.array([[1.9, 0.6, 5.2], [2.9, 2.6, 9.6], [4.1, 6.0, 14.4], [5.0, 10.6, 18.4], [5.3, 16.0, 21.4]]), 34)
    t = np.linspace(0, 1, 34)
    rad = (1.45 * (1 - t) ** 0.8 + 0.05) * (1 + 0.06 * np.sin(t * 75) * (1 - t))
    horn = cell(tube(path, rad, 10), 0)
    small = cell(cone(o + np.array([[2.9, 1.6, 4.6], [4.1, 4.4, 7.4], [4.9, 8.2, 9.4]]), 0.75, n=12, sides=8), 0)
    out += [horn, flip(horn), small, flip(small)]
    for y in np.arange(-11.9, -3.4, 0.95):                      # upper teeth
        fang = 1.95 if abs(y + 10.95) < 0.1 else 0.85 + 0.35 * abs(np.sin(y * 5))
        x, z = lip_width(y) - 0.42, lip_up(y) + 0.35
        tooth = cell(cone(o + np.array([[x - 0.1, y, z + 0.7], [x, y, z], [x + 0.05, y - 0.02, z - 0.35 - fang * 0.5],
                                        [x - 0.05, y + 0.22, z - 0.35 - fang]]), 0.30 + 0.08 * (fang > 1.5), n=6, sides=6, up=(1, 0, 0)), 2)
        out += [tooth, flip(tooth)]
    fixed = sum(len(i[0]) for i in out)
    for y in np.arange(-10.6, -3.6, 0.95):                      # lower teeth
        fang = 1.7 if abs(y + 9.65) < 0.1 else 0.75 + 0.3 * abs(np.sin(y * 4))
        x, z = lip_width(y - 1.0) - 0.72, lip_low(y) - 0.35
        tooth = cell(cone(o + np.array([[x, y, z], [x, y, z + 0.35 + fang * 0.5], [x - 0.05, y + 0.2, z + 0.35 + fang]]),
                          0.27 + 0.07 * (fang > 1.5), n=6, sides=6, up=(1, 0, 0)), 2)
        out += [tooth, flip(tooth)]
    piece = merge(out)
    return piece, (np.arange(len(piece[0])) >= fixed).astype(float)


def tongue(o):
    o = np.asarray(o, float)
    path = bend(o + np.array([[0, -1.5, -1.2], [0, -5, -1.35], [0, -8.6, -2.0], [0, -11.4, -1.9]]), 10)
    return tube(path, np.linspace(1.0, 0.18, 10), 6, 1.5)


# wing layout for the left side, measured from the wing root
WING = {
    "Wing1": ((0, 0, 0), (15.5, 7.5, 9.5)),
    "Wing2": ((15.5, 7.5, 9.5), (31.0, 6.0, 30.0)),
    "WingA1": ((31.0, 6.0, 30.0), (51.0, 9.5, 41.0)), "WingA2": ((51.0, 9.5, 41.0), (65.5, 14.0, 37.0)),
    "WingB1": ((31.0, 6.0, 30.0), (49.0, 11.0, 22.0)), "WingB2": ((49.0, 11.0, 22.0), (60.0, 15.5, 3.0)),
    "WingC1": ((31.0, 6.0, 30.0), (39.5, 11.5, 10.0)), "WingC2": ((39.5, 11.5, 10.0), (43.0, 15.0, -13.0)),
    "WingD1": ((31.0, 6.0, 30.0), (24.5, 10.5, 6.0)), "WingD2": ((24.5, 10.5, 6.0), (21.5, 12.5, -16.0)),
}
TAIL = [(0, 0, 0), (0, 7.5, -4.0), (0, 16.0, -10.5), (0, 26.0, -17.5), (0, 37.0, -23.0), (0, 49.0, -26.0), (0, 62.0, -25.5)]


def finger_path(k):
    a, b = WING[f"Wing{k}1"], WING[f"Wing{k}2"]
    return bend([a[0], a[1], b[1]], 25)


def wing_bones(root):
    """Leathery arm and finger struts. Returns (verts, faces, uvs), weights as {bone: values}."""
    root = np.asarray(root, float)
    arm = bend([WING["Wing1"][0], WING["Wing1"][1], WING["Wing2"][1]], 22)
    elbow = np.linalg.norm(np.diff(arm, axis=0), axis=1).cumsum()
    share = np.concatenate([[0], elbow]) / elbow[-1]
    bent = share[np.argmin(np.linalg.norm(arm - np.array(WING["Wing1"][1]), axis=1))]
    r = np.interp(share, [0, .12, bent * .6, bent, bent + .12, .8, 1], [2.3, 2.0, 1.7, 1.25, 1.45, .95, 1.0])
    items, names = [], []

    def rows(n, sides, table):
        names.append({b: np.repeat(np.asarray(w, float), sides) for b, w in table.items()})

    items.append(tube(arm + root, r, 9))
    w2 = np.clip((share - bent + .08) / .16, 0, 1)
    rows(22, 9, {"Wing1": 1 - w2, "Wing2": w2})
    for i, k in enumerate("ABCD"):
        p = finger_path(k)
        t = np.linspace(0, 1, 25)
        knee = t[np.argmin(np.linalg.norm(p - np.array(WING[f"Wing{k}1"][1]), axis=1))]
        thick = 0.95 * (1 - t) ** 0.7 + 0.10 + 0.22 * np.exp(-((t - knee) / .04) ** 2)
        items.append(tube(p + root, thick, 6))
        b = np.clip((t - knee + .06) / .12, 0, 1)
        rows(25, 6, {f"Wing{k}1": 1 - b, f"Wing{k}2": b})
    v, f, u = merge(items)
    names_all = sorted({b for d in names for b in d})
    W = {b: np.concatenate([d.get(b, np.zeros(len(next(iter(d.values()))))) for d in names]) for b in names_all}
    return (v, f, u), W


def wing_claw(root):
    root = np.asarray(root, float)
    w = np.array(WING["Wing2"][1])
    return cell(cone(root + np.array([w, w + [1.2, -2.2, 2.6], w + [1.0, -5.0, 2.6]]), 0.75, n=9, sides=7), 1)


def wing_skin(root, hip):
    """Membrane between the struts, with a scalloped edge. Left side."""
    root, hip = np.asarray(root, float), np.asarray(hip, float) - root
    wrist = np.array(WING["Wing2"][1])
    V, F, bones = [], [], []

    def sheet(A, B, edge, wa, wb, cols, rows_, scallop, belly):
        """A and B are curves from the wrist side outwards; edge bends the row that starts them."""
        base = sum(len(v) for v in V)
        s = np.linspace(0, 1, cols)[:, None]
        for i, t in enumerate(np.linspace(0, 1, rows_)):
            reach = t * (1 - scallop * np.sin(np.pi * s[:, 0]))
            pick = reach * (len(A) - 1)
            lo = np.minimum(pick.astype(int), len(A) - 2)
            fr = (pick - lo)[:, None]
            a = A[lo] * (1 - fr) + A[lo + 1] * fr
            b = B[lo] * (1 - fr) + B[lo + 1] * fr
            p = a * (1 - s) + b * s + edge(s) * (1 - reach[:, None])
            p[:, 1] += belly * np.sin(np.pi * s[:, 0]) * np.sin(np.pi * np.clip(reach, 0, 1) * 0.8)
            V.append(p)
            bones.append([(s[:, 0], reach, wa, wb)])
        for i in range(rows_ - 1):
            for j in range(cols - 1):
                q = base + i * cols + j
                F.append((q, q + 1, q + cols + 1, q + cols))

    none = lambda s: s * 0
    fingers = {k: finger_path(k) for k in "ABCD"}
    for a, b, sc in (("A", "B", .26), ("B", "C", .26), ("C", "D", .24)):
        sheet(fingers[a], fingers[b], none, a, b, 9, 15, sc, 1.6)
    body = bend([(0.3, 0.3, -0.5), (0.2, 1.6, -8), hip], 25)
    arm = bend([WING["Wing1"][0], WING["Wing1"][1], wrist], 60)
    length = np.concatenate([[0], np.linalg.norm(np.diff(arm, axis=0), axis=1).cumsum()])
    length /= length[-1]

    def follow_arm(s):
        q = np.stack([np.interp(s[:, 0], length, arm[:, i]) for i in range(3)], 1)
        return q - (body[0] * (1 - s) + wrist * s)

    sheet(body, fingers["D"], follow_arm, "body", "D", 13, 15, .30, 1.2)
    verts = np.vstack(V)
    n = len(verts)
    W = {}

    def add(bone, idx, w):
        W.setdefault(bone, np.zeros(n))[idx] += w

    at = 0
    for row in bones:
        s, reach, wa, wb = row[0]
        idx = np.arange(at, at + len(s))
        at += len(s)
        for who, share in ((wa, 1 - s), (wb, s)):
            if who == "body":
                far = np.clip(s / 0.75, 0, 1)
                add("Spine4", idx, share * (1 - far) * (1 - 0.6 * reach))
                add("Spine2", idx, share * (1 - far) * 0.6 * reach)
                add("Wing1", idx, share * far)
            else:
                k = np.clip((reach - 0.44) / 0.14, 0, 1)
                add(f"Wing{who}1", idx, share * (1 - k))
                add(f"Wing{who}2", idx, share * k)
    lo, hi = verts.min(0), verts.max(0)
    flat = (verts - lo) / (hi - lo).max()
    uv = np.column_stack([0.01 + flat[:, 0] * 0.98, 0.01 + flat[:, 2] * 0.98])
    return (verts + root, F, [tuple(map(tuple, uv[list(q)])) for q in F]), W


def dragon_tail(root):
    path = bend(np.asarray(TAIL, float) + root, 46)
    t = np.linspace(0, 1, 46)
    r = 4.3 * (1 - t) ** 0.85 + 0.35
    item = tube(path, r, 14)
    joints = np.asarray(TAIL, float) + root
    at = np.array([t[np.argmin(np.linalg.norm(path - j, axis=1))] for j in joints])
    W = {}
    for i in range(6):                                          # smooth hand-over from bone to bone
        mid = at[i]
        rise = np.ones(46) if i == 0 else np.clip((t - mid) / .10 + .5, 0, 1)
        fall = np.zeros(46) if i == 5 else np.clip((t - at[i + 1]) / .10 + .5, 0, 1)
        W[f"Tail{i + 1}"] = np.repeat(rise * (1 - fall), 14)
    blade = [(0, .5, 0), (0, 5, 0), (0, 10, 0.4), (0, 16, 1.2)]
    end = path[-1]
    spade = tube(bend(np.array(blade) + end - [0, 1.5, 0], 12),
                 np.interp(np.linspace(0, 1, 12), [0, .25, .45, 1], [.5, 2.6, 3.0, .05]), 8, 1.0)
    v = spade[0].copy()
    v[:, 2] = end[2] + (v[:, 2] - end[2]) * 1.0
    v[:, 0] *= 0.22                                             # tall thin blade
    return item, W, path, r, (v, spade[1], spade[2])


def spike(p, direction, size, column=1):
    """One flat spine, standing on the skin at p."""
    p, d = np.asarray(p, float), unit(np.asarray(direction, float))
    sweep = np.array([0, 0.45, -0.25])
    pts = [p - d * size * .25, p + d * size * .5, p + (d + sweep * .9) * size]
    v, f, u = cone(pts, size * .42, n=6, sides=6, flat=.32)
    return cell((v, f, u), column)


# ============================================================ painting
def rand3(c, seed):
    x = np.sin(c @ np.array([127.1, 311.7, 74.7]) + seed * 53.7) * 43758.5453
    return x - np.floor(x)


def scale_cells(p, size):
    """Which scale each point is on: (dome height 0-1, random number per scale)."""
    q = p / (np.array([1.0, 1.0, 1.25]) * size)
    g = np.floor(q)
    d1, d2, pick = np.full(len(p), 9.0), np.full(len(p), 9.0), np.zeros(len(p))
    for o in np.ndindex(3, 3, 3):
        c = g + np.array(o) - 1
        f = c + 0.5 + 0.7 * (np.stack([rand3(c, s) for s in (1, 2, 3)], 1) - 0.5)
        d = np.linalg.norm(q - f, axis=1)
        near = d < d1
        d2 = np.where(near, d1, np.minimum(d2, d))
        pick = np.where(near, rand3(c, 4), pick)
        d1 = np.where(near, d, d1)
    return np.clip((d2 - d1) * 2.4, 0, 1) ** 0.6, pick


def blotches(p, size, seed=0.0):
    q = p / size + seed
    return (np.sin(q[:, 0] * 1.7 + np.sin(q[:, 1] * 2.1 + 1.3)) + np.sin(q[:, 1] * 1.9 + np.sin(q[:, 2] * 1.6 + 4.0))
            + np.sin(q[:, 2] * 2.2 + np.sin(q[:, 0] * 2.4 + 2.2))) / 6 + 0.5


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a * (1 - t[:, None]) + b * t[:, None]


BLACK, RED = np.array([.070, .062, .070]), np.array([.56, .035, .030])
IVORY, YELLOW = np.array([.90, .87, .76]), np.array([.93, .66, .16])


def scaly(p, size, belly, along, redness=0.0, plate=2.1):
    """Black and red scales, blending into white and yellow belly plates."""
    dome, pick = scale_cells(p, size)
    red = step(.50, .66, blotches(p, 7.0) + (pick - .5) * .45 + redness)
    color = mix(BLACK * (.8 + .5 * pick[:, None]), RED * (.65 + .6 * pick[:, None]), red)
    color = color * (.30 + .85 * dome[:, None])
    band = along / plate
    u = band - np.floor(band)
    ridge = np.minimum(u, 1 - u) * 2
    tone = step(.15, .95, u + (blotches(p, 5.0, 3.0) - .5) * .3)
    plates = mix(IVORY, YELLOW, tone) * (.42 + .62 * step(0, .30, ridge))[:, None]
    height = dome * size * .16 * (1 - belly) + step(0, .35, ridge) * .22 * belly
    return mix(color, plates, belly), height, .55 + .3 * dome - .35 * belly


def paint(me, size, fn, only=None, pattern=None):
    """Colour a mesh's texture by where each pixel sits on the body.
    fn(points, normals, u, v) -> colour, height, shine. Returns RGBA maps, first row = top."""
    me.calc_loop_triangles()
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    co = np.array([v.co[:] for v in me.vertices])
    no = np.array([v.normal[:] for v in me.vertices])
    P = np.zeros((size, size, 3), np.float32)
    N = np.zeros((size, size, 3), np.float32)
    M = np.zeros((size, size), bool)
    for t in me.loop_triangles:
        if only is not None and not only[t.polygon_index]:
            continue
        a = uv[list(t.loops)] * size
        lo = np.maximum(np.floor(a.min(0) - 1).astype(int), 0)
        hi = np.minimum(np.ceil(a.max(0) + 1).astype(int), size)
        if (hi <= lo).any():
            continue
        det = (a[1, 1] - a[2, 1]) * (a[0, 0] - a[2, 0]) + (a[2, 0] - a[1, 0]) * (a[0, 1] - a[2, 1])
        if abs(det) < 1e-9:
            continue
        x, y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
        w0 = ((a[1, 1] - a[2, 1]) * (x - a[2, 0]) + (a[2, 0] - a[1, 0]) * (y - a[2, 1])) / det
        w1 = ((a[2, 1] - a[0, 1]) * (x - a[2, 0]) + (a[0, 0] - a[2, 0]) * (y - a[2, 1])) / det
        w2 = 1 - w0 - w1
        e = -.6 / max(1.0, min(np.ptp(a[:, 0]), np.ptp(a[:, 1])) + .01)
        k = (w0 >= e) & (w1 >= e) & (w2 >= e)
        if not k.any():
            continue
        iy, ix = y[k].astype(int), x[k].astype(int)
        w = np.stack([w0[k], w1[k], w2[k]], 1)
        v = list(t.vertices)
        P[iy, ix], N[iy, ix], M[iy, ix] = w @ co[v], w @ no[v], True
    iy, ix = np.nonzero(M)
    col, hei, shi = np.zeros((size, size, 3), np.float32), np.zeros((size, size), np.float32), np.zeros((size, size), np.float32)
    for part in np.array_split(np.arange(len(iy)), max(1, len(iy) // 150000)):
        y, x = iy[part], ix[part]
        n = N[y, x].astype(float)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        c, h, s = fn(P[y, x].astype(float), n, (x + .5) / size, (y + .5) / size)
        col[y, x], hei[y, x], shi[y, x] = c, h, s

    def slope(ax):
        ok = M & np.roll(M, 1, ax) & np.roll(M, -1, ax)
        d = np.linalg.norm(np.roll(P, -1, ax) - np.roll(P, 1, ax), axis=2)
        jump = d > 6 * np.median(d[ok]) if ok.any() else ok
        return np.where(ok & ~jump, (np.roll(hei, -1, ax) - np.roll(hei, 1, ax)) / np.maximum(d, 1e-4), 0)

    gu, gv = np.clip(slope(1), -1.5, 1.5), np.clip(slope(0), -1.5, 1.5)
    nrm = np.stack([-gu, -gv, np.ones_like(gu)], 2)
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    full_m = M.copy()
    for _ in range(10):                                         # spread colours past the edges
        for sh, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            src = np.roll(full_m, sh, ax) & ~full_m
            col[src] = np.roll(col, sh, ax)[src]
            full_m |= src
    col[~full_m] = col[M].mean(0) if M.any() else 0
    color = np.dstack([np.clip(col, 0, 1) * 255, np.full((size, size), 255.)])
    normal = np.dstack([(nrm * .5 + .5) * 255, np.clip(shi, 0, 1) * 255])
    return color[::-1], normal[::-1]


def image_from(name, px, data=False):
    """Make a Blender image (packed, so it can be painted on) and save it as a .png."""
    h, w, _ = px.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    if data:
        img.colorspace_settings.name = "Non-Color"
    f = np.ones((h, w, 4), np.float32)
    f[..., :3] = px[::-1, :, :3] / 255
    img.pixels.foreach_set(f.ravel())
    img.filepath_raw = str(SOURCE / "textures" / f"{name}.png")
    img.file_format = "PNG"
    img.save()
    return img


def finish_material(name, color, normal=None, vmt=(), alpha=False, glow=False):
    """Write the game's texture files and make a matching Blender material."""
    write_new(MAT_DIR / f"{name}.vtf", vtf_bytes(color, "alpha" if alpha else "color"))
    lines = [f'"$basetexture" "{MAT_REL}/{name}"']
    if normal is not None:
        n = normal.copy()
        n[..., 1] = 255 - n[..., 1]                             # the game's green channel is flipped
        write_new(MAT_DIR / f"{name}_normal.vtf", vtf_bytes(n, "bump"))
        lines.append(f'"$bumpmap" "{MAT_REL}/{name}_normal"')
    lines += ['"$surfaceprop" "flesh"', '"$halflambert" "1"', *vmt]
    write_new(MAT_DIR / f"{name}.vmt", '"VertexLitGeneric"\n{\n' + "\n".join("    " + x for x in lines) + "\n}\n")
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    sh = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    sh.inputs["Roughness"].default_value = 0.55 if normal is not None else 0.8
    t = nodes.new("ShaderNodeTexImage")
    t.image = image_from(name, color)
    links.new(t.outputs["Color"], sh.inputs["Base Color"])
    if glow:
        links.new(t.outputs["Color"], sh.inputs["Emission Color"])
        sh.inputs["Emission Strength"].default_value = 1.2
    if normal is not None:
        t2, nm = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeNormalMap")
        t2.image = image_from(name + "_normal", normal, True)
        links.new(t2.outputs["Color"], nm.inputs["Color"])
        links.new(nm.outputs["Normal"], sh.inputs["Normal"])
    return mat


SHINY = ('"$phong" "1"', '"$phongexponent" "22"', '"$phongboost" "2.2"', '"$phongfresnelranges" "[0.25 0.6 1]"')


# ============================================================ the dragon's extra bones
def add_dragon_bones(joints, wing_root, tail_root):
    def aim(name, p, parent, a, b, ref):
        x = unit(np.asarray(b, float) - a)
        y = unit(np.asarray(ref, float) - x * (x @ np.asarray(ref, float)))
        EXTRA[name] = np.column_stack([x, y, np.cross(x, y)])
        joints[name] = (p, parent)

    for i in range(6):
        a, b = np.array(TAIL[i], float), np.array(TAIL[i + 1], float)
        aim(f"Tail{i + 1}", a + tail_root, "Pelvis" if i == 0 else f"Tail{i}", a, b, (0, 0, 1))
    for name, (a, b) in WING.items():
        parent = {"Wing1": "Spine4", "Wing2": "L_Wing1"}.get(name) or ("L_Wing2" if name[-1] == "1" else f"L_{name[:-1]}1")
        aim("L_" + name, np.array(a, float) + wing_root, parent, np.array(a, float), b, (0, 1, 0))
    for name in ["L_" + n for n in WING]:
        p, parent = joints[name]
        R = np.diag([-1, 1, 1]) @ EXTRA[name] @ np.diag([1, 1, -1])
        EXTRA["R_" + name[2:]] = R
        joints["R_" + name[2:]] = (p * [-1, 1, 1], parent.replace("L_", "R_"))


def local(order, n):
    """Position and rotation of a bone relative to its parent, in this dragon."""
    p, parent = order[n]
    if parent is None:
        return np.asarray(p, float), frame(n)
    return frame(parent).T @ (np.asarray(p, float) - order[parent][0]), frame(parent).T @ frame(n)


def smd_text(order, poses):
    ids = {n: i for i, n in enumerate(order)}
    out = ["version 1", "nodes"]
    out += [f'{ids[n]} "{full(n)}" {ids[p] if p else -1}' for n, (_, p) in order.items()]
    out += ["end", "skeleton"]
    for i, pose in enumerate(poses):
        out.append(f"time {i}")
        for n in order:
            p, R = pose(n)
            out.append(f"{ids[n]} " + " ".join(f"{x:.6f}" for x in (*p, *Matrix(R).to_euler())))
    return "\n".join(out + ["end", ""])


def sway_smd(order, frames=48):
    """A gentle looping sway for the tail and a slow breathing movement for the wings."""
    def pose_at(i):
        a = 2 * np.pi * i / (frames - 1)

        def pose(n):
            p, R = local(order, n)
            if n.startswith("Tail"):
                k = int(n[4:])
                R = R @ np.array(Matrix.Rotation(np.radians(3 + k) * np.sin(a - k * .75), 3, "Y"))
                R = R @ np.array(Matrix.Rotation(np.radians(2.0) * np.sin(2 * a - k * .6), 3, "Z"))
            elif "Wing" in n:
                size = {"Wing1": 3.5, "Wing2": -3.0}.get(n[2:], 2.2)
                late = {"Wing1": 0, "Wing2": .5}.get(n[2:], 1.0)
                R = R @ np.array(Matrix.Rotation(np.radians(size) * np.sin(a - late) * (1 if n[0] == "L" else -1), 3, "Y"))
            return p, R
        return pose
    return smd_text(order, [pose_at(i) for i in range(frames)])


def game_reference_smd(order):
    """The game's standard skeleton. The dragon's own extra bones are left exactly as they are."""
    def pose(n):
        p, R = local(order, n)
        if n in EXTRA:
            return p, R
        right = n.startswith("R_") or n.endswith("_RH")
        key = "L_" + n[2:] if n.startswith("R_") else n.replace("_RH", "_LH")
        p = np.array(GAME_BONES[key][1 if FEMALE else 0], float)
        if right:
            p = p * ([-1, 1, 1] if order[n][1] == "Pelvis" else [1, 1, -1])
        return p, R
    return smd_text(order, [pose])


# ============================================================ outfit
def opening(z):
    """Half-width of the jacket's open front at height z."""
    return np.interp(z, [40, 44, 56, 60], [2.6, 3.3, 5.0, 5.4])


def tailor(ob, joints):
    """Turn MPFB's T-shirt into an open, sleeveless ninja jacket. Trousers are left alone."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    tag = bm.verts.layers.int.new("shirt")
    deform = bm.verts.layers.deform.verify()
    sleeves = {g.index for g in ob.vertex_groups if "Arm" in g.name or "Forearm" in g.name}
    left, islands = set(bm.verts), []
    while left:
        todo, isle = [left.pop()], []
        while todo:
            v = todo.pop()
            isle.append(v)
            for e in v.link_edges:
                w = e.other_vert(v)
                if w in left:
                    left.remove(w)
                    todo.append(w)
        islands.append(isle)
    shoulder = joints["L_UpperArm"][0][2]
    for isle in islands:
        if max(v.co.z for v in isle) > shoulder - 4:
            for v in isle:
                v[tag] = 1
    bm.normal_update()
    for v in bm.verts:
        if v[tag]:
            v.co += v.normal * 0.45
        else:                                                   # baggy trousers, gathered below the knee
            z = v.co.z
            puff = float(np.interp(z, [14, 16, 21, 28, 34, 38], [0, .25, 1.35, 1.25, .7, 0]))
            fold = .22 * np.sin(z * 1.5 + 2.2 * np.sin(v.co.y * .8 + v.co.x)) * min(puff, 1)
            n = v.normal.copy()
            n.z *= .3
            if n.x * v.co.x < 0 and abs(v.co.x) < 3.2:          # keep the legs apart
                puff *= .15
            v.co += n * (puff + fold)

    def cut(p, n):
        fs = [f for f in bm.faces if all(v[tag] for v in f.verts)]
        geom = fs + list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts})
        res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-4, plane_co=p, plane_no=n)
        for g in res["geom_cut"]:
            if isinstance(g, bmesh.types.BMVert):
                g[tag] = 1

    cut((0, 0, 41), (0, 0, 1))
    for s in (1, -1):
        for z0, z1 in ((40, 44), (44, 56), (56, 60)):
            a, b = opening(z0) * s, opening(z1) * s
            cut((a, 0, z0), unit(np.array([z1 - z0, 0, -(b - a)])))
        side = "L_" if s > 0 else "R_"
        cut(joints[side + "UpperArm"][0] + frame(side + "UpperArm")[:, 0] * 2.0, frame(side + "UpperArm")[:, 0])
    dead = []
    for f in bm.faces:
        if not all(v[tag] for v in f.verts):
            continue
        c = np.array(f.calc_center_median())
        if c[2] > 41 and c[1] < 0 and abs(c[0]) < opening(c[2]) - 1e-3:
            dead.append(f)
            continue
        for side in ("L_", "R_"):
            a = joints[side + "UpperArm"][0]
            arm = np.mean([sum(w for g, w in v[deform].items() if g in sleeves) for v in f.verts])
            if (c - a) @ frame(side + "UpperArm")[:, 0] > 2.0 and arm > .5 and c[0] * a[0] > 0:
                dead.append(f)
                break
    bmesh.ops.delete(bm, geom=list(set(dead)), context="FACES")
    for _ in range(30):                                         # round off the armholes
        new = {}
        for v in bm.verts:
            if v[tag] and v.is_boundary and v.co.z > 42 and abs(v.co.x) > opening(v.co.z) + .8:
                near = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                if len(near) == 2:
                    new[v] = v.co * .4 + (near[0] + near[1]) * .3
        for v, co in new.items():
            v.co = co
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()


def surface_tree(obs):
    verts, polys = [], []
    for ob in obs:
        base = len(verts)
        verts += [v.co[:] for v in ob.data.vertices]
        polys += [[base + i for i in p.vertices] for p in ob.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def strip(tree, start, z_end, width, wave, lift=.45):
    """A hanging cloth end that lies against the body."""
    x, z0 = start
    pts = []
    for i, z in enumerate(np.linspace(z0, z_end, 7)):
        px = x + wave * np.sin(i * .9)
        hit = tree.ray_cast((px, -40, z), (0, 1, 0))[0]
        y = hit[1] - lift if hit is not None else (pts[-1][1] if pts else -6)
        pts.append((px, min(y, pts[-1][1] + .25) if pts else y, z))
    n = 16
    v, f, u = tube(bend(pts, n), np.full(n, .22), 6, width / .22, (0, 1, 0))
    return v, f, u


def outfit_extras(tree, joints):
    """Sash, scarf and their hanging ends. The sash comes first."""
    a = np.linspace(0, 2 * np.pi, 41)
    z = joints["Spine"][0][2] + .2
    ring = []
    for t in a:
        d = np.array([np.sin(t), -np.cos(t), 0])
        hit = tree.ray_cast(tuple(np.array([0, .5, z]) + d * 30), tuple(-d))[0]
        ring.append(np.array(hit) + d * .30)
    ring = np.array(ring)
    ring[-1] = ring[0]
    sash = tube(ring, np.full(41, 1.75), 8, .30)
    knot = tube(bend([(2.0, ring[2][1] - .5, z + .9), (3.0, ring[3][1] - 1.0, z), (4.0, ring[4][1] - .4, z - .9)], 8),
                [.4, 1.0, 1.2, 1.25, 1.25, 1.2, 1.0, .4], 8)
    ends = [strip(tree, (2.4, z - .8), z - 13, .95, .35, .75), strip(tree, (3.7, z - .8), z - 10.5, .9, -.3, 1.05)]
    n0 = sum(len(i[0]) for i in [sash, knot, *ends])
    neck = joints["Neck1"][0]
    scarf = []
    for dz, rx, ry, r in ((-.6, 5.0, 4.9, 1.75), (-2.7, 6.0, 5.6, 1.6)):
        path = np.stack([rx * np.sin(a), .9 - ry * np.cos(a), neck[2] + dz - 1.5 * np.cos(a) + .25 * np.sin(3 * a)], 1)
        path[-1] = path[0]
        scarf.append(tube(path, r * (1 + .10 * np.sin(5 * a + dz)), 9, .85))
    ends = ends + [*scarf, strip(tree, (-2.2, neck[2] - 4.5), neck[2] - 15.5, 1.15, .3, .9),
                   strip(tree, (-3.9, neck[2] - 4.5), neck[2] - 12.0, 1.05, -.3, 1.2)]
    return merge([sash, knot, *ends]), n0


def eye_ball(c, out, r=1.0, rings=8, sides=14):
    """Eyeball whose texture faces the direction out."""
    c, out = np.asarray(c, float), unit(np.asarray(out, float))
    side = unit(np.cross((0, 0, 1), out))
    top = np.cross(out, side)
    v, uv = [c + out * r], [(.5, .5)]
    for i in range(1, rings + 1):
        t = i / rings * np.pi * .62
        for j in range(sides):
            a = 2 * np.pi * j / sides
            v.append(c + r * (np.cos(t) * out + np.sin(t) * (np.cos(a) * side + np.sin(a) * top)))
            k = .48 * i / rings
            uv.append((.5 + k * np.cos(a), .5 + k * np.sin(a)))
    f = [(0, 1 + j, 1 + (j + 1) % sides) for j in range(sides)]
    for i in range(rings - 1):
        for j in range(sides):
            k = (j + 1) % sides
            f.append((1 + i * sides + j, 1 + (i + 1) * sides + j, 1 + (i + 1) * sides + k, 1 + i * sides + k))
    return np.array(v), f, [tuple(uv[i] for i in q) for q in f]


# ============================================================ text files
def qc_common(name, mass, big):
    q = [f"// Compile recipe for {name}", f'$modelname "{AUTHOR}/{name}.mdl"']
    if big:
        q += ["$scale 2"]
    q += [f'$cdmaterials "{MAT_REL}/"', '$surfaceprop "flesh"', '$contents "solid"', "$mostlyopaque", "$ambientboost"]
    return q


def qc_joints(mass):
    q = [f'$collisionjoints "{MODEL}_phys.smd"', "{", f"    $mass {mass}", "    $inertia 10", "    $damping 0.01",
         "    $rotdamping 1.5", f'    $rootbone "{VB}Pelvis"', ""]
    for bone, lim in LIMITS.items():
        for i, ax in enumerate("xyz"):
            q.append(f'    $jointconstrain "{full(bone)}" {ax} limit {lim[2 * i]} {lim[2 * i + 1]} 0')
    q.append("")
    q += [f'    $jointcollide "{full(a)}" "{full(b)}"' for a, b in COLLIDE]
    return q + ["", "    $animatedfriction 1 400 0.5 0.3 0", "}", ""]


SWAY = [f'$animation "a_ownpose" "{MODEL}_ref.smd"',
        f'$animation "a_sway" "{MODEL}_sway.smd" fps 12 loop subtract "a_ownpose" 0']


def qc_player(eyes):
    text = qc_text(eyes)                                        # the standard playermodel recipe
    text = text[:text.index("$collisionjoints")]
    return text + "\n".join([*SWAY, '$sequence "sway" "a_sway" predelta autoplay loop fps 12', "", *qc_joints(MASS)])


def qc_big(order=()):
    """The full-size ragdoll. With a posable face it uses double-size files, see after_export()."""
    name = f"{MODEL}_big"
    part = name if order else MODEL
    text = "\n".join([*qc_common(name, MASS * 4, not order), "", f'$body "body" "{part}_ref.smd"',
                      *([DRAGON_FACE.qc_block(name, order)] if order else []), "",
                      f'$sequence "idle" "{part}_ref.smd" fps 1',
                      f'$sequence "ragdoll" "{part}_ref.smd" fps 1 activity "ACT_DIERAGDOLL" 1', "", *qc_joints(MASS * 4)])
    return text.replace(f'"{MODEL}_phys.smd"', f'"{part}_phys.smd"')


def after_export():
    """Called once the files are written: the face needs real double-size files for the big ragdoll."""
    for end in ("ref.smd", "phys.smd", "face.smd", "face.vta"):
        if (SOURCE / f"{MODEL}_face.vta").exists():
            DRAGON_FACE.double(SOURCE / f"{MODEL}_{end}", SOURCE / f"{MODEL}_big_{end}")


def lua_dragon():
    return LUA_TEMPLATE.replace("@NAME@", f"{AUTHOR}_{MODEL}").replace("@MODEL@", f"models/{AUTHOR}/{MODEL}.mdl") \
        .replace("@BIG@", f"models/{AUTHOR}/{MODEL}_big.mdl").replace("@TITLE@", TITLE).replace("@AUTHOR@", AUTHOR)


LUA_TEMPLATE = r'''-- @TITLE@: player model at double size, with flapping wings
AddCSLuaFile()

local MODEL, BIG, SCALE = "@MODEL@", "@BIG@", 2

player_manager.AddValidModel( "@NAME@", MODEL, "@TITLE@", "@AUTHOR@" )
player_manager.AddValidHands( "@NAME@", "models/weapons/c_arms_citizen.mdl", 0, "0000000" )
util.PrecacheModel( MODEL )
util.PrecacheModel( BIG )

local function IsDragon( ply )
    return string.lower( ply:GetModel() or "" ) == MODEL
end

-- ply.XDragonModel says which dragon is in charge of this player, so that
-- several dragons can be installed at once without undoing each other
local function Resize( ply, on )
    ply.XDragonModel = on and MODEL or nil
    if on then
        ply:SetHull( Vector( -24, -24, 0 ), Vector( 24, 24, 72 * SCALE ) )
        ply:SetHullDuck( Vector( -24, -24, 0 ), Vector( 24, 24, 36 * SCALE ) )
        ply:SetViewOffset( Vector( 0, 0, 64 * SCALE ) )
        ply:SetViewOffsetDucked( Vector( 0, 0, 28 * SCALE ) )
        ply:SetStepSize( 18 * SCALE )
    else
        ply:ResetHull()
        ply:SetViewOffset( Vector( 0, 0, 64 ) )
        ply:SetViewOffsetDucked( Vector( 0, 0, 28 ) )
        ply:SetStepSize( 18 )
    end
    if SERVER then
        ply:SetModelScale( on and SCALE or 1, 0 )
        ply:SetWalkSpeed( on and 320 or 200 )
        ply:SetRunSpeed( on and 640 or 400 )
        ply:SetJumpPower( on and 320 or 200 )
    end
end

timer.Create( "@NAME@_size", 0.25, 0, function()
    for _, ply in ipairs( player.GetAll() ) do
        local on = IsDragon( ply ) and ply:Alive()
        local mine = ply.XDragonModel == MODEL
        if on then
            local _, top = ply:GetHull()
            if not mine or top.z ~= 72 * SCALE or ply:GetViewOffset().z ~= 64 * SCALE
                or ( SERVER and ply:GetModelScale() ~= SCALE ) then Resize( ply, true ) end
        elseif mine then
            Resize( ply, false )
        end
    end
end )

if SERVER then
    -- When he dies, leave a full-size body behind instead of a small one
    hook.Add( "PlayerDeath", "@NAME@_body", function( ply )
        if not IsDragon( ply ) then return end
        local small = ply:GetRagdollEntity()
        if IsValid( small ) then small:Remove() end
        local body = ents.Create( "prop_ragdoll" )
        if not IsValid( body ) then return end
        body:SetModel( BIG )
        body:SetPos( ply:GetPos() + Vector( 0, 0, 4 ) )
        body:SetAngles( Angle( 0, ply:EyeAngles().y + 90, 0 ) )
        body:Spawn()
        body:SetCollisionGroup( COLLISION_GROUP_DEBRIS_TRIGGER )
        for i = 0, body:GetPhysicsObjectCount() - 1 do
            local phys = body:GetPhysicsObjectNum( i )
            if IsValid( phys ) then phys:SetVelocity( ply:GetVelocity() ) end
        end
        SafeRemoveEntityDelayed( body, 20 )
    end )
    return
end

-- Flap while he is off the ground
hook.Add( "Think", "@NAME@_wings", function()
    for _, ply in ipairs( player.GetAll() ) do
        if ply.XDragonModel == MODEL then
            local want = ply:IsOnGround() and 0 or 1
            ply.XFlap = math.Approach( ply.XFlap or 0, want, FrameTime() * 3 )
            if ply.XFlap > 0 or ply.XFlapping then
                ply.XFlapping = ply.XFlap > 0
                local t = CurTime() * 7
                local up, tip = math.sin( t ) * 28 * ply.XFlap, math.sin( t - 0.9 ) * 20 * ply.XFlap
                local moved = ply.XWingBones or {}
                for side, sign in pairs( { L = 1, R = -1 } ) do
                    local a = ply:LookupBone( "Dragon." .. side .. "_Wing1" )
                    local b = ply:LookupBone( "Dragon." .. side .. "_Wing2" )
                    if a then ply:ManipulateBoneAngles( a, Angle( up * sign, 0, 0 ) ) moved[a] = true end
                    if b then ply:ManipulateBoneAngles( b, Angle( tip * sign, 0, 0 ) ) moved[b] = true end
                end
                ply.XWingBones, ply.XWingOwner = moved, MODEL
            end
        elseif ply.XWingOwner == MODEL then
            -- He changed model or died: straighten the bones we moved
            for bone in pairs( ply.XWingBones ) do ply:ManipulateBoneAngles( bone, Angle( 0, 0, 0 ) ) end
            ply.XWingBones, ply.XWingOwner, ply.XFlap, ply.XFlapping = nil, nil, 0, false
        end
    end
end )
'''


# ============================================================ main
def add_mesh(coll, rig, name, item, W, mat):
    """Make a skinned object from a piece. W is {bone: value per vertex}."""
    v, f, u = item
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], [tuple(int(i) for i in q) for q in f])
    layer = me.uv_layers.new(name="UVMap")
    if u is not None:
        for p, q in zip(me.polygons, u):
            for li, c in zip(p.loop_indices, q):
                layer.data[li].uv = c
    if mat:
        me.materials.append(mat)
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    names = list(W)
    set_weights(ob, np.column_stack([np.broadcast_to(W[n], len(v)) for n in names]).astype(float), names)
    attach(ob, rig)
    return ob


def borrow_weights(points, obs, names):
    """Weights copied from the nearest point on the clothes or skin."""
    pts, wts = [], []
    for ob in obs:
        me = ob.data
        pts.append(np.array([v.co[:] for v in me.vertices]))
        wts.append(read_weights(ob, me, [full(n) for n in names]))
    pts, wts = np.vstack(pts), np.vstack(wts)
    kd = KDTree(len(pts))
    for i, p in enumerate(pts):
        kd.insert(p, i)
    kd.balance()
    W = np.zeros((len(points), len(names)))
    for i, p in enumerate(points):
        near = kd.find_n(p, 4)
        k = np.array([1 / (d + .05) for _, _, d in near])
        W[i] = (wts[[j for _, j, _ in near]] * k[:, None]).sum(0) / k.sum()
    return {n: W[:, i] for i, n in enumerate(names) if W[:, i].max() > .01}


def unwrap(ob, scene):
    layer = scene.view_layers[0]
    for o in scene.objects:
        o.select_set(False, view_layer=layer)
    layer.objects.active = ob
    ob.select_set(True, view_layer=layer)
    with bpy.context.temp_override(scene=scene, view_layer=layer, object=ob, active_object=ob,
                                   selected_objects=[ob], selected_editable_objects=[ob]):
        bpy.ops.object.mode_set(mode="EDIT")
        with bpy.context.temp_override(scene=scene, view_layer=layer, object=ob, active_object=ob, edit_object=ob,
                                       objects_in_mode=[ob], objects_in_mode_unique_data=[ob]):
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=np.radians(60), island_margin=0.006)
        bpy.ops.object.mode_set(mode="OBJECT")


def main():
    src_rig = find_person()
    parts = [p for p in read_parts(src_rig) if p["kind"] in ("skins", "clothes")]
    skin = next(p for p in parts if p["kind"] == "skins")
    shoes = next((p for p in parts if "shoe" in p["asset"]), None)
    suit = next((p for p in parts if p["kind"] == "clothes" and p is not shoes), None)
    if not (shoes and suit):
        raise RuntimeError("Load one casualsuit outfit and one pair of shoes in MPFB first.")
    for p, n in ((skin, "body"), (suit, "outfit"), (shoes, "boots")):
        p["mat"] = f"{MODEL}_{n}"
    parts = [skin, suit, shoes]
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
    O = joints["Head1"][0]
    wing_root = joints["Spine4"][0] + np.array([3.2, 4.2, -1.0])
    tail_root = joints["Pelvis"][0] + np.array([0, 3.6, 1.2])
    add_dragon_bones(joints, wing_root, tail_root)
    order, todo = {}, dict(joints)
    while todo:
        for n in [n for n, (_, p) in todo.items() if p is None or p in order]:
            order[n] = todo.pop(n)
    rig = make_rig(scene, order)

    # The person's body and clothes
    obs = {}
    for part, co, me, W, names in baked:
        co = to_units(co)
        W, names = split_chest(co, W, names, chest[2] + (neck[2] - chest[2]) * 0.4,
                               chest[2] + (neck[2] - chest[2]) * 0.85)
        me.vertices.foreach_set("co", co.ravel())
        me.update()
        me.name = part["mat"]
        ob = bpy.data.objects.new(part["mat"], me)
        ref.objects.link(ob)
        set_weights(ob, W, names)
        me.materials.clear()
        me.shade_smooth()
        obs[part["mat"].rsplit("_", 1)[1]] = ob
    body, outfit, boots = obs["body"], obs["outfit"], obs["boots"]

    bm = bmesh.new()                                            # his human head makes way for the dragon's
    bm.from_mesh(body.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > neck[2] + .8 and abs(v.co.x) < 7], context="VERTS")
    bm.to_mesh(body.data)
    bm.free()
    tips = {}
    B = np.array([v.co[:] for v in body.data.vertices])
    small = read_weights(body, body.data, [full(n) for n in names])
    for s in "LR":
        for k in range(5):
            n = f"{s}_Finger{k}2"
            x = frame(n)[:, 0]
            sel = B[small[:, names.index(n)] > .5]
            tips[n] = (joints[n][0] + x * ((sel - joints[n][0]) @ x).max(), x)

    tailor(outfit, joints)
    for ob, keep in ((body, .5), (outfit, .7), (boots, .5)):
        reduce_mesh(ob, scene, keep)
    print(f"  shoes tucked in: {tuck_under(scene, boots, outfit)} points")
    print(f"  hidden skin removed: {remove_hidden_skin(scene, body, [outfit, boots])} triangles")
    for ob in (body, outfit, boots):
        set_weights(ob, read_weights(ob, ob.data, [full(n) for n in names]), names)
        attach(ob, rig)

    # ---- body scales
    arms = [(joints[s + "_Forearm"][0], joints[s + "_Hand"][0]) for s in "LR"]

    def body_paint(p, n, u, v):
        belly = step(-.05, .45, -n[:, 1]) * step(5.6, 4.0, np.abs(p[:, 0])) * step(35, 38, p[:, 2])
        c, h, s = scaly(p, .95, belly, p[:, 2])
        for a, b in arms:                                       # cloth wraps around the forearms
            t = (p - a) @ (b - a) / ((b - a) @ (b - a))
            on = (t > .10) & (t < .95) & (np.linalg.norm(p - a - t[:, None] * (b - a), axis=1) < 4.5)
            w = t * 8.5 + np.arctan2(p[:, 1] - a[1], p[:, 0] - a[0]) * .35
            w = w - np.floor(w)
            cloth = mix(np.full_like(c, .10), np.array([[.50, .06, .05]]) * np.ones_like(c), ((t > .84) | (t < .19)).astype(float))
            c = np.where(on[:, None], cloth * (.55 + .6 * step(0, .25, np.minimum(w, 1 - w) * 2))[:, None], c)
            h = np.where(on, step(0, .3, np.minimum(w, 1 - w) * 2) * .12, h)
            s = np.where(on, .04, s)
        return c, h, s

    body.data.materials.append(finish_material(f"{MODEL}_body", *paint(body.data, 2048, body_paint), SHINY))

    # ---- ninja cloth
    bm = bmesh.new()
    bm.from_mesh(outfit.data)
    rim = []
    for e in bm.edges:
        a, b = e.verts
        if e.is_boundary and min(a.co.z, b.co.z) > 41.2:
            rim += [np.array(a.co.lerp(b.co, t)) for t in np.linspace(0, 1, max(2, int(e.calc_length() / .3)), endpoint=False)]
    bm.free()
    rim = np.array(rim)

    def edge_distance(p):
        out = np.full(len(p), 99.)
        near = np.nonzero(p[:, 2] > 40)[0]
        for part in np.array_split(near, max(1, len(near) // 8000)):
            out[part] = np.sqrt(((p[part, None] - rim[None]) ** 2).sum(-1).min(1))
        return out

    def cloth_paint(p, n, u, v):
        weave = ((u * 512).astype(int) + (v * 512).astype(int)) % 2
        fold = blotches(p * [1, 1, .35], 2.6)
        c = np.array([[.105, .105, .125]]) * (.72 + .5 * fold + .10 * weave)[:, None]
        h = fold * .25
        shirt = p[:, 2] > 41
        trim = shirt & (edge_distance(p) < .72)
        c = np.where(trim[:, None], np.array([[.50, .035, .03]]) * (.8 + .4 * weave)[:, None], c)
        leg = (p[:, 2] < 16.5) & ~shirt                         # wrapped shins
        w = p[:, 2] / 1.55 + np.arctan2(p[:, 1] - 1.5, np.abs(p[:, 0]) - 4.4) * .22
        w = w - np.floor(w)
        fold2 = step(0, .28, np.minimum(w, 1 - w) * 2)
        top = p[:, 2] > 14.9
        shin = np.where(top[:, None], np.array([[.50, .05, .04]]), np.array([[.19, .185, .20]]))
        c = np.where(leg[:, None], shin * (.5 + .65 * fold2)[:, None], c)
        return c, np.where(leg, fold2 * .16, h), np.full(len(p), .05)

    outfit.data.materials.append(finish_material(f"{MODEL}_outfit", *paint(outfit.data, 1024, cloth_paint), ('"$nocull" "1"',)))

    def boot_paint(p, n, u, v):
        c = np.array([[.085, .085, .10]]) * (.75 + .5 * blotches(p, 1.8))[:, None]
        band = (np.abs(p[:, 2] - 3.6) < .5) & (p[:, 1] < 2)
        sole = p[:, 2] < .75
        c = np.where(band[:, None], np.array([[.45, .035, .03]]), c)
        return np.where(sole[:, None], np.array([[.05, .05, .055]]), c), blotches(p, 1.2) * .1, np.full(len(p), .1)

    boots.data.materials.append(finish_material(f"{MODEL}_boots", paint(boots.data, 512, boot_paint)[0]))

    # ---- head
    v, f = dragon_head(O)
    z = v[:, 2] - O[2]
    hw = np.maximum(step(-6.5, -2.0, z), step(-1.0, -3.6, v[:, 1] - O[1]))      # the whole jaw moves with the head
    lw = (1 - hw) * step(-9.0, -5.5, z)
    skull = add_mesh(ref, rig, f"{MODEL}_head", (v, f, None), {"Head1": hw, "Neck1": lw, "Spine4": 1 - hw - lw + 1e-4}, None)
    skull.data.materials.clear()
    skull.modifiers.clear()
    reduce_mesh(skull, scene, .5 if CFG.get("FACE") else .36)
    hn = ["Head1", "Neck1", "Spine4"]
    set_weights(skull, read_weights(skull, skull.data, [full(n) for n in hn]), hn)
    attach(skull, rig)
    skull.data.shade_smooth()
    unwrap(skull, scene)

    def head_paint(p, n, u, v):
        q = p - O
        x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
        throat = step(-1.6, -3.0, z) * np.maximum(step(.1, .6, -n[:, 1]) * (y > -5), step(.35, .75, -n[:, 2])) * step(3.6, 2.6, x)
        ridge = step(.75, .2, np.abs(z - np.interp(-y, [0, 2.2, 7.4, 11.8], [6.8, 6.4, 4.8, 3.5]))) * step(4.4, 3.2, z * 0 + np.maximum(x - 1.2, 0))
        m = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1)      # same markings on both sides
        c, h, s = scaly(m, .68, throat, z - y * .8, .20 * ridge - .03, 1.5)
        mouth = (z < lip_up(y) - .12) & (z > lip_low(y) + .12) & (y < -.5)
        mouth |= (y < -.8) & (x < lip_width(y) - .75) & (z < lip_up(y) + .8) & (z > lip_low(y) - .6)
        c = np.where(mouth[:, None], np.array([[.30, .035, .04]]) * (.6 + .5 * blotches(p, 1.0))[:, None], c)
        socket = step(1.8, 1.1, np.linalg.norm(np.stack([x - 2.8, (y + 4.8) * .8, (z - 3.2) * 1.4], 1), axis=1))
        c = c * (1 - .85 * socket[:, None])
        hole = step(.65, .35, np.linalg.norm(np.stack([x - 1.5, y + 12.9, z - 3.1], 1), axis=1))
        return c * (1 - .9 * hole[:, None]), np.where(mouth, 0, h), np.where(mouth, .6, s)

    skull.data.materials.append(finish_material(f"{MODEL}_head", *paint(skull.data, 1024, head_paint), SHINY))

    # ---- horns, teeth, claws, spines share one small texture with four columns
    g = np.linspace(0, 1, 256)[:, None]                         # 0 at the base
    cols = [(np.array([.36, .47, .62]), np.array([.90, .96, 1.0])), (np.array([.10, .06, .07]), np.array([.62, .05, .04])),
            (np.array([.74, .66, .46]), np.array([.97, .95, .87])), (np.array([.09, .09, .10]), np.array([.30, .29, .31]))]
    px = np.hstack([np.repeat((a * (1 - g ** .7) + b * g ** .7)[:, None], 64, 1) for a, b in cols])
    rings = 1 - .16 * (np.sin(np.linspace(0, 1, 256) * 75) < -.35) * (1 - g[:, 0])
    px[:, :64] *= rings[:, None, None]
    px = np.dstack([px * 255, np.full((256, 256), 255.)])[::-1]
    horn_mat = finish_material(f"{MODEL}_horn", px, None, ())

    horns, lower_teeth = horns_and_teeth(O)
    add_mesh(ref, rig, f"{MODEL}_horns", horns, {"Head1": 1.0}, horn_mat)
    claws = []
    for n, (p, x) in tips.items():
        down = frame(n)[:, 1]
        c = cell(cone([p - x * .55, p + x * .7 - down * .10, p + x * 1.9 - down * .75], .40, n=7, sides=6), 3)
        claws.append((c, {n: np.ones(len(c[0]))}))
    toe = np.array([v.co[:] for v in boots.data.vertices])
    for s, sg in (("L_", 1), ("R_", -1)):
        mine = toe[toe[:, 0] * sg > 0]
        front = mine[mine[:, 1] < mine[:, 1].min() + 1.5]
        for d in (-1.15, 0, 1.15):
            p = np.array([front[:, 0].mean() + d, mine[:, 1].min() + .9 + abs(d) * .35, 1.0])
            c = cell(cone([p, p + [0, -1.5, .15], p + [0, -2.9, -.85]], .58, n=7, sides=6), 3)
            claws.append((c, {s + "Toe0": np.ones(len(c[0]))}))
    allb = sorted({b for _, w in claws for b in w})
    add_mesh(ref, rig, f"{MODEL}_claws", merge([c for c, _ in claws]),
             {b: np.concatenate([w.get(b, np.zeros(len(c[0]))) for c, w in claws]) for b in allb}, horn_mat)

    # ---- tail, wing struts and their scales (left and right share the texture)
    tail, tw, path, rad, blade = dragon_tail(tail_root)
    struts, sw = wing_bones(wing_root)

    def place(item, x0, x1, y0=0.0, y1=1.0):
        v, f, u = item
        return v, f, [tuple((x0 + a * (x1 - x0), y0 + b * (y1 - y0)) for a, b in q) for q in u]

    n_arm = 21 * 9
    arm_uv = [tuple((.52 + a * .20, b) for a, b in q) for q in struts[2][:n_arm]]
    for k in range(4):
        arm_uv += [tuple((.74 + (k + a * .94) * .062, b) for a, b in q) for q in struts[2][n_arm + k * 24 * 6:n_arm + (k + 1) * 24 * 6]]
    struts = (struts[0], struts[1], arm_uv)
    right = flip(struts)
    limbs = [place(tail, .01, .50), struts, right]
    sizes = [len(i[0]) for i in limbs]
    W = {**{b: np.concatenate([w, np.zeros(sizes[1] + sizes[2])]) for b, w in tw.items()},
         **{"L_" + b: np.concatenate([np.zeros(sizes[0]), w, np.zeros(sizes[2])]) for b, w in sw.items()},
         **{"R_" + b: np.concatenate([np.zeros(sizes[0] + sizes[1]), w]) for b, w in sw.items()}}
    pelvis = np.zeros(sum(sizes))
    pelvis[:28] = 1
    spine = np.zeros(sum(sizes))
    spine[sizes[0]:sizes[0] + 18] = spine[sizes[0] + sizes[1]:sizes[0] + sizes[1] + 18] = .6
    W["Pelvis"], W["Spine4"] = pelvis, spine
    limb = add_mesh(ref, rig, f"{MODEL}_limbs", merge(limbs), W, None)

    def limb_paint(p, n, u, v):
        tail_px = u < .505
        below = step(.25, .65, -n[:, 2]) * tail_px
        return scaly(p, .95, below, p[:, 1], np.where(tail_px, .02, -.08))

    first = np.arange(len(limb.data.polygons)) < len(tail[1]) + len(struts[1])
    limb.data.materials.append(finish_material(f"{MODEL}_limbs", *paint(limb.data, 1024, limb_paint, first), SHINY))

    # ---- wing skin
    hip = np.array([2.6, joints["Spine"][0][1] + 4.6, joints["Spine"][0][2] + 2.5])
    sheet, ww = wing_skin(wing_root, hip)
    n = len(sheet[0])
    fingers = np.vstack([finger_path(k) for k in "ABCD"] + [bend([WING["Wing1"][0], WING["Wing1"][1], WING["Wing2"][1]], 40)]) + wing_root

    def skin_paint(p, nn, u, v):
        d = np.full(len(p), 99.)
        for q in fingers[::2]:
            d = np.minimum(d, np.linalg.norm((p - q) * [1, .3, 1], axis=1))
        far = step(1.0, 8.0, d)
        wrist = np.array(WING["Wing2"][1]) + wing_root
        ang = np.arctan2(p[:, 2] - wrist[2], p[:, 0] - wrist[0])
        reach = np.linalg.norm((p - wrist)[:, [0, 2]], axis=1)
        vein = np.abs(np.sin(ang * 17 + np.sin(reach * .28) * .8 + blotches(p, 6.0) * 2.0))
        cross = np.abs(np.sin(reach * .42 + np.sin(ang * 9) * 1.4))
        lines = np.maximum(step(.10, .0, vein), .6 * step(.07, .0, cross))
        c = mix(np.array([[.10, .02, .025]]) * np.ones_like(p), np.array([[.56, .05, .035]]) * np.ones_like(p), far * (.55 + .45 * blotches(p, 9.0)))
        return c * (1 - .55 * lines)[:, None], lines * .12, np.full(len(p), .25)

    W = {("L_" + b if "Wing" in b else b): np.concatenate([w, np.zeros(n)]) for b, w in ww.items()}
    for b, w in ww.items():
        if "Wing" in b:
            W["R_" + b] = np.concatenate([np.zeros(n), w])
        else:
            W[b] = np.concatenate([w, w])
    wings = add_mesh(ref, rig, f"{MODEL}_wings", merge([sheet, flip(sheet)]), W, None)
    half = np.arange(len(wings.data.polygons)) < len(sheet[1])
    wings.data.materials.append(finish_material(f"{MODEL}_wings", *paint(wings.data, 1024, skin_paint, half), ('"$nocull" "1"',)))
    thumb = wing_claw(wing_root)
    k = len(thumb[0])
    add_mesh(ref, rig, f"{MODEL}_wingclaws", merge([thumb, flip(thumb)]),
             {"L_Wing2": np.r_[np.ones(k), np.zeros(k)], "R_Wing2": np.r_[np.zeros(k), np.ones(k)]}, horn_mat)

    # ---- spines down the neck, back and tail
    tree = surface_tree([body, outfit, skull])
    sp, where = [], []
    for z in np.arange(O[2] + 5.6, joints["Pelvis"][0][2] + 5, -2.7):
        hit, nor, _, _ = tree.ray_cast((0, 40, z), (0, -1, 0))
        if hit is not None:
            t = (O[2] + 6 - z) / 30
            item = spike(hit, np.array([0, max(nor[1], .5), max(nor[2], 0) + .35]), 3.3 - 1.0 * abs(t - .35))
            sp.append(item)
            where.append(("body", np.array(hit)))
    for i in range(3, 41, 3):
        d = unit(path[i + 1] - path[i - 1])
        up = unit(np.array([0, 0, 1]) - d * d[2])
        sp.append(spike(path[i] + up * rad[i] * .93, up, 3.0 * (1 - i / 46) + .7))
        where.append(("tail", i))
    sp.append(cell(blade, 1))
    where.append(("tail", 45))
    rows = []
    bw = borrow_weights([p for k, p in where if k == "body"], [body, outfit], names)
    low = {}
    j = 0
    for (kind, at), item in zip(where, sp):
        m = len(item[0])
        if kind == "tail":
            low.setdefault("_", 0)
            rows.append({b: np.full(m, w[at * 14]) for b, w in tw.items()})
        else:
            zz = at[2] - O[2]
            if zz > -6.5:
                hh = float(step(-6.5, -2.0, np.array([zz]))[0])
                rows.append({"Head1": np.full(m, hh), "Neck1": np.full(m, 1 - hh)})
            else:
                rows.append({b: np.full(m, w[j]) for b, w in bw.items()})
            j += 1
    allb = sorted({b for r in rows for b in r})
    add_mesh(ref, rig, f"{MODEL}_spines", merge(sp),
             {b: np.concatenate([r.get(b, np.zeros(len(i[0]))) for r, i in zip(rows, sp)]) for b in allb}, horn_mat)

    # ---- sash and scarf
    cloth, n0 = outfit_extras(surface_tree([body, outfit]), joints)
    W = borrow_weights(cloth[0], [body, outfit], names)
    scarf_part = np.arange(len(cloth[0])) >= n0
    high = scarf_part & (cloth[0][:, 2] > neck[2] - 5)
    for b in list(W):
        W[b] = np.where(high, 0, W[b])
    k = step(neck[2] - 4.5, neck[2] + 1.0, cloth[0][:, 2]) * .5
    W["Neck1"] = np.where(high, k, W.get("Neck1", 0))
    W["Spine4"] = np.where(high, 1 - k, W.get("Spine4", 0))
    wraps = add_mesh(ref, rig, f"{MODEL}_wraps", cloth, W, None)
    unwrap(wraps, scene)

    def wrap_paint(p, n, u, v):
        fold = np.abs(np.sin(p[:, 2] * 1.9 + np.sin(p[:, 0] * .7) * 1.2))
        weave = ((u * 256).astype(int) + (v * 256).astype(int)) % 2
        c = np.array([[.47, .035, .035]]) * (.45 + .6 * fold + .08 * weave)[:, None]
        return c, fold * .22, np.full(len(p), .05)

    wraps.data.materials.append(finish_material(f"{MODEL}_wraps", *paint(wraps.data, 512, wrap_paint)))

    # ---- glowing eyes, tongue
    yy, xx = np.mgrid[0:128, 0:128]
    x, y = (xx - 63.5) / 64, (yy - 63.5) / 64
    r = np.hypot(x, y)
    iris = np.stack([1.0 - .15 * r, .78 - .75 * r, .10 - .08 * r], 2) * (.8 + .2 * np.sin(np.arctan2(y, x) * 24))[..., None]
    slit = (np.abs(x) < .11 * np.sqrt(np.clip(1 - (y / .62) ** 2, 0, 1)))
    dark = np.where(slit | (r > .66), .03, 1.0)
    eye_px = np.dstack([np.clip(iris * dark[..., None], 0, 1) * 255, dark * 255])
    eye_mat = finish_material(f"{MODEL}_eye", eye_px, None, ('"$selfillum" "1"',), alpha=True, glow=True)
    eye = eye_ball(O + [2.18, -4.75, 3.25], (.80, -.62, .02), 1.10)
    add_mesh(ref, rig, f"{MODEL}_eyes", merge([eye, flip(eye)]), {"Head1": 1.0}, eye_mat)
    gum = tube(bend(O + np.array([[0, .4, -.9], [0, -1.6, -.75], [0, -3.4, -.7]]), 6), [1.6, 2.5, 2.7, 2.6, 2.0, .3], 10, 1.05)
    t_px = np.dstack([np.full((16, 16, 3), [120., 16., 20.]), np.full((16, 16), 255.)])
    add_mesh(ref, rig, f"{MODEL}_tongue", merge([tongue(O), gum]), {"Head1": 1.0}, finish_material(f"{MODEL}_tongue", t_px))

    # ---- ragdoll shapes
    cloud = {}

    def gather(ob, group):
        co = np.array([v.co[:] for v in ob.data.vertices])
        W = read_weights(ob, ob.data, [full(n) for n in group])
        for i, n in enumerate(group):
            sel = W.argmax(1) == i
            if sel.any():
                cloud[n] = np.vstack([cloud[n], co[sel]]) if n in cloud else co[sel]

    gather(body, names)
    gather(outfit, names)
    gather(boots, names)
    cloud["Head1"] = np.array([v.co[:] for v in skull.data.vertices if v.co.z > O[2] - 3.5])
    gather(limb, ["Pelvis", "Spine4", *EXTRA])
    make_collision(scene, rig, cloud, horn_mat)

    write_new(SOURCE / f"{MODEL}_reference.smd", game_reference_smd(order))
    write_new(SOURCE / f"{MODEL}_sway.smd", sway_smd(order))
    write_new(LUA, lua_dragon())
    add_to_asset_list(parts)
    posable = CFG.get("FACE") and "DRAGON_FACE" in globals()
    if posable:
        DRAGON_FACE.add(globals(), ref, rig, O, lower_teeth)
    if "PIECES" in globals():                                   # masks, armor ... attached in the GMod tab
        PIECES.add(globals(), ref, rig, rot, head, pos, to_units, joints)

    faces = DRAGON_FACE.separate(MODEL, ref, scene) if posable else []
    recipe = qc_player(O + [0, -5.0, 3.5])
    if faces:
        plain = f'$body "body" "{MODEL}_ref.smd"'
        recipe = recipe.replace(plain, plain + "\n" + DRAGON_FACE.qc_block(MODEL, faces))
    write_new(SOURCE / f"{MODEL}.qc", recipe)
    write_new(SOURCE / f"{MODEL}_big.qc", qc_big(faces))

    total = 0
    for ob in [o for c in scene.collection.children if c.name in (f"{MODEL}_ref", f"{MODEL}_face") for o in c.objects]:
        ob.data.calc_loop_triangles()
        total += len(ob.data.loop_triangles)
    scene.vs.export_path = str(SOURCE)
    scene.vs.export_format = "SMD"
    scene.vs.smd_format = "SOURCE"
    scene.vs.up_axis = "Z"
    rig.vs.export = False
    for img in bpy.data.images:
        if img.name.startswith(MODEL + "_") and not img.packed_file:
            img.pack()
    if bpy.context.window:
        bpy.context.window.scene = scene
        for area in bpy.context.window.screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.clip_end = max(space.clip_end, 5000)
                space.shading.type = "MATERIAL"
                space.region_3d.view_location = (0, 0, 45)
                space.region_3d.view_distance = 230
    print(f"  total: {total} triangles, {len(order)} bones")
    print(f"DRAGON READY. Files are in {ROOT}")


main()
