"""Facial movement for the dragon. His head is our own sculpt, so MakeHuman's human expressions don't fit him.
Everything here works in head space: q = point - head joint, facing -Y, in game units."""
import bpy
import numpy as np

HINGE = np.array([0, 0.2, -0.3])                                # the jaw turns around this point
OPEN, CLOSE, ROAR = 22, 10.5, 30                                        # degrees
EYE = np.array([2.18, -4.75, 3.25])                             # left eye, the same numbers as in make_dragon.py
OUT = np.array([.80, -.62, .02])
EYE_R, LID_R = 1.10, 1.27

GROUPS = {
    "mouth": ("roar", "jaw_drop", "jaw_close", "snarl", "tongue_out", "tongue_curl"),
    "nose": ("nostrils",),
    "brow": ("brow_angry", "brow_raise"),
    "eyelid": ("blink", "squint", "right_lid_closer", "left_lid_closer"),
    "eyes": ("look_left", "look_right", "look_up", "look_down"),
}
NAMES = [n for g in GROUPS.values() for n in g]


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def turn(q, degrees, at=HINGE):
    """Tip points around a left-right line. Positive opens the jaw."""
    a = np.radians(degrees)
    d = q - at
    return np.stack([d[..., 0], d[..., 1] * np.cos(a) - d[..., 2] * np.sin(a), d[..., 1] * np.sin(a) + d[..., 2] * np.cos(a)], -1) + at


def segment(q, a, b):
    """Distance to a line, and how far along it (0 to 1)."""
    a, b = np.array(a, float), np.array(b, float)
    t = np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(q - a - t[:, None] * (b - a), axis=1), t


def jaw_share(q, g):
    """1 on the lower jaw, 0 on the skull, with a soft corner of the mouth and throat."""
    fwd, z = HINGE[1] - q[:, 1], q[:, 2] - HINGE[2]
    ang = np.degrees(np.arctan2(z, fwd))                        # 0 is straight ahead, -90 straight down
    y = q[:, 1]
    up = np.degrees(np.arctan2(g["lip_up"](y) - HINGE[2], np.maximum(fwd, .4)))
    low = np.degrees(np.arctan2(g["lip_low"](y) - HINGE[2], np.maximum(fwd, .4)))
    gap = np.clip((ang - low) / np.maximum(up - low, 4), 0, 1)
    near = step(4.5, 1.5, fwd)                                  # soft only at the corner of the mouth
    w = near * (1 - step(0, 1, gap)) + (1 - near) * (gap < .5)
    return w * step(-140, -95, ang) * step(-9.0, -5.8, z + .25 * np.maximum(fwd - 3, 0))


def head_moves(q, g):
    """Movement of each point of the head skin, for each slider."""
    ax, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
    sx = np.sign(q[:, 0])
    share = jaw_share(q, g)
    top = (share < .3).astype(float)
    out = jaw(q, share)
    lip = g["lip_up"](y)
    along = step(-13.6, -11.6, y) * step(-3.2, -5.6, y)
    outer = step(g["lip_width"](y) * .55, g["lip_width"](y) * .85, ax)
    edge = top * along * outer * step(3.0, .3, z - lip) * step(-1.0, -.4, z - lip)
    wrinkle = top * step(-12.6, -11, y) * step(-5.0, -7.5, y) * step(1.4, 2.6, z) * step(2.4, 1.4, ax)
    s = np.zeros_like(q)
    s[:, 2] = edge * .85 + wrinkle * .40
    s[:, 0] = edge * .30 * sx
    s[:, 1] = wrinkle * .45 + edge * .15
    out["snarl"] = s
    bump = np.linalg.norm((q * [0, 1, 1] + np.stack([ax, y * 0, y * 0], 1)) - [1.25, -12.3, 2.95], axis=1)
    f = step(2.0, .6, bump) * top
    d = np.zeros_like(q)
    d[:, 0], d[:, 2], d[:, 1] = f * .55 * sx, f * .38, f * .15
    out["nostrils"] = d
    dist, t = segment(np.stack([ax, y, z], 1), (.9, -7.6, 3.95), (3.9, -2.1, 5.6))
    b = step(3.2, .5, dist) * step(2.7, 4.0, z) * top
    a = np.zeros_like(q)
    a[:, 2], a[:, 0], a[:, 1] = -b * (.55 + .65 * step(0, .35, t) - .55 * t), -b * .15 * sx, -b * .25
    out["brow_angry"] = a
    r = np.zeros_like(q)
    r[:, 2], r[:, 1] = b * (.45 + .55 * step(0, .35, t) - .15 * t), b * .20
    out["brow_raise"] = r
    return out


def tongue_moves(q, count):
    """The first `count` points are the tongue itself, the rest is the lining of the mouth."""
    is_tongue = np.arange(len(q)) < count
    t = np.where(is_tongue, np.clip((-1.5 - q[:, 1]) / 9.9, 0, 1), 0)
    share = np.where(is_tongue, np.clip(.45 + t * 2, 0, 1), step(1.0, -2.0, q[:, 2]) * .45)
    out = jaw(q, share)
    d = np.zeros_like(q)
    d[:, 1], d[:, 2] = -6.2 * t ** 1.3, .55 * np.sin(t * np.pi) - 1.1 * t ** 5
    out["tongue_out"] = d
    c = np.zeros_like(q)
    c[:, 2], c[:, 1] = 3.0 * step(.35, 1.0, t), 2.2 * step(.55, 1.0, t)
    out["tongue_curl"] = c
    return out


def eye_axes():
    out = OUT / np.linalg.norm(OUT)
    side = np.cross((0, 0, 1), out)
    side /= np.linalg.norm(side)
    return out, side, np.cross(out, side)


def lid(first, last, r, across=16, rows=7):
    """Part of a ball around the left eye, between two heights in degrees. Both corners meet, like a real eyelid."""
    out, side, top = eye_axes()
    a = np.radians(np.linspace(-86, 86, across))[None, :, None]
    e = np.radians(np.linspace(first, last, rows))[:, None, None]
    v = EYE + r * (np.sin(a) * side + np.cos(a) * (np.cos(e) * out + np.sin(e) * top))
    return v.reshape(-1, 3)


def lids(across=16, rows=7):
    """Upper and lower lid of the left eye: resting, half shut, shut, plus faces and texture positions."""
    pose = {"rest": ((84, 50), (-84, -46)), "squint": ((84, 22), (-84, -20)), "shut": ((84, -9), (-84, -5))}
    shapes = {k: np.vstack([lid(*u, LID_R + .03, across, rows), lid(*d, LID_R, across, rows)]) for k, (u, d) in pose.items()}
    faces, uvs = [], []
    for part in (0, 1):
        base = part * across * rows
        for i in range(rows - 1):
            for j in range(across - 1):
                ids = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if part:
                    ids.reverse()
                faces.append(tuple(base + a * across + b for a, b in ids))
                uvs.append(tuple(((b / (across - 1)) * .96 + .02, part * .5 + (a / (rows - 1)) * .46 + .02) for a, b in ids))
    return shapes, faces, uvs


def add_keys(ob, moves):
    pts = np.array([v.co[:] for v in ob.data.vertices])
    ob.shape_key_add(name="Basis", from_mix=False)
    for n in NAMES:
        d = moves.get(n)
        if d is None:
            continue
        d = np.where(np.linalg.norm(d, axis=1, keepdims=True) < .01, 0, d)
        if d.any():
            ob.shape_key_add(name=n, from_mix=False).data.foreach_set("co", (pts + d).ravel())
    for k in ob.data.shape_keys.key_blocks[1:]:                 # new shapes start switched on; the resting face has none
        k.value = 0


def with_roar(m, shapes=("jaw_drop", "snarl", "brow_angry", "nostrils", "tongue_curl", "squint")):
    """One slider that does several at once."""
    size = {"tongue_curl": .55, "squint": .35}
    wide = m.pop("wide", None)
    if wide is not None:
        m = {**m, "jaw_drop": wide, "_jaw": m["jaw_drop"]}
    found = [m[n] * size.get(n, 1) for n in shapes if n in m]
    if found:
        m["roar"] = np.sum(found, 0)
    if "_jaw" in m:
        m["jaw_drop"] = m.pop("_jaw")
    return m


def jaw(q, share):
    """The three jaw positions: open, closed, and extra wide for the roar."""
    share = np.asarray(share, float)[:, None]
    return {"jaw_drop": (turn(q, OPEN) - q) * share, "jaw_close": (turn(q, -CLOSE) - q) * share, "wide": (turn(q, ROAR) - q) * share}


def add(g, ref, rig, O, lower_teeth):
    """Give the dragon a posable face."""
    model, G = g["MODEL"], {k: g[k] for k in ("lip_up", "lip_low", "lip_width")}
    obs = {k: ref.objects[f"{model}_{k}"] for k in ("head", "horns", "tongue", "eyes")}

    def points(ob):
        return np.array([v.co[:] for v in ob.data.vertices]) - O

    ob = obs["head"]
    q = points(ob)
    moves = head_moves(q, G)
    add_keys(ob, with_roar(moves))

    q = points(obs["horns"])
    add_keys(obs["horns"], with_roar(jaw(q, lower_teeth)))

    q = points(obs["tongue"])
    add_keys(obs["tongue"], with_roar(tongue_moves(q, 60)))

    q = points(obs["eyes"])
    m = {}
    side = eye_axes()[1]                                        # his eyes face sideways, so each one tips around its own line
    lefts = q[:, :1] > 0
    mid = np.where(lefts, EYE, EYE * [-1, 1, 1])
    tilt = np.where(lefts, side, side * [1, -1, -1])
    for name, k, deg in (("look_left", np.array([[0, 0, 1.]]), 26), ("look_right", np.array([[0, 0, 1.]]), -26),
                         ("look_up", tilt, -22), ("look_down", tilt, 22)):
        k, d, a = np.broadcast_to(k, q.shape), q - mid, np.radians(deg)
        m[name] = d * np.cos(a) + np.cross(k, d) * np.sin(a) + (d * k).sum(1, keepdims=True) * k * (1 - np.cos(a)) - d
    add_keys(obs["eyes"], m)

    shapes, f, u = lids()
    n = len(shapes["rest"])
    both = {k: np.vstack([v, v * [-1, 1, 1]]) for k, v in shapes.items()}
    faces = f + [tuple(i + n for i in t[::-1]) for t in f]
    ob = g["add_mesh"](ref, rig, f"{model}_lids", (both["shut"] + O, faces, u + [t[::-1] for t in u]), {"Head1": 1.0}, None)

    def lid_paint(p, n, u, v):                                  # painted while shut, so the scales aren't squashed
        c, h, s = g["scaly"](p, .38, np.zeros(len(p)), p[:, 2], .06)
        rim = step(.80, .90, ((v % .5) - .02) / .46)[:, None]
        return c * .85 * (1 - rim) + np.array([[.03, .022, .025]]) * rim, h, s

    paint = g["paint"](ob.data, 256, lid_paint, np.arange(len(faces)) < len(f))
    ob.data.materials.append(g["finish_material"](f"{model}_lids", *paint, (*g["SHINY"], '"$nocull" "1"')))
    ob.data.vertices.foreach_set("co", (both["rest"] + O).ravel())
    ob.data.update()
    left = (np.arange(2 * n) < n)[:, None]
    shut = both["shut"] - both["rest"]
    add_keys(ob, with_roar({"blink": shut, "squint": both["squint"] - both["rest"],
                            "left_lid_closer": shut * left, "right_lid_closer": shut * ~left}))


def separate(model, ref, scene):
    """Moving parts go in a file of their own. Returns the slider order, empty if a mask replaced the whole head."""
    moving = [o for o in ref.objects if o.data.shape_keys]
    if not moving:
        return []
    group = bpy.data.collections.new(f"{model}_face")
    scene.collection.children.link(group)
    for ob in moving:
        ref.objects.unlink(ob)
        group.objects.link(ob)
    order = order_of(group)
    print(f"  posable face: {len(order)} sliders")
    return order


def order_of(group):
    order = []
    for ob in group.objects:
        order += [k.name for k in ob.data.shape_keys.key_blocks[1:] if k.name not in order]
    return order


def double(source, target):
    """Write a double-size copy of an exported .smd or .vta file."""
    part, out = "", []
    for line in source.read_text().splitlines():
        w = line.split()
        if line in ("nodes", "skeleton", "triangles", "vertexanimation", "end"):
            part = line
        elif len(w) >= 7 and part in ("skeleton", "triangles", "vertexanimation"):
            w[1:4] = [f"{float(x) * 2:.6f}" for x in w[1:4]]
            line = " ".join(w)
        out.append(line)
    with open(target, "x", newline="\n") as f:                  # "x" refuses to replace a file
        f.write("\n".join(out) + "\n")


def qc_block(name, order):
    q = [f'$model "face" "{name}_face.smd" {{', f'    flexfile "{name}_face.vta"', "    {", "        defaultflex frame 0"]
    q += [f'        flex "{n}" frame {i + 1}' for i, n in enumerate(order)] + ["    }"]
    for kind, names in GROUPS.items():
        q += [f'    flexcontroller {kind} range 0 1 "{n}"' for n in names if n in order]
    q += [f"    %{n} = {n}" for n in NAMES if n in order] + ["}"]
    return "\n".join(q)
