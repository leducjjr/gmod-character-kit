"""ANGEL: a double-size winged woman in a robe, from an MPFB person plus the pieces named "Angel. ...".

Uses the person script for the body, face and textures, and adds
  * weights for the robe, hood, sleeves, strips and metal pieces
  * 10 bones in each wing; how they move is measured from the animation of "Angel.wings" in the file
    (frames 142-172 fold the wings, frames 70-95 are one beat)
  * a normal-size playermodel that Lua scales up, and a full-size ragdoll with the same posable face
Nothing in the open file is changed.
"""
from pathlib import Path as _P
_src = (_P(HERE_DIR) / "make_person.py").read_text(encoding="utf-8")            # noqa: F821  (given by worker.py)
exec(compile(_src[:_src.rindex("\nmain()")], "make_person.py", "exec"), globals())

MASS = 80
FOLD_FRAMES, FOLD_FROM, FOLD_TO = range(142, 173, 3), 136, 172
BEAT_FIRST, BEAT_LAST, BEAT_STEPS, FOLD_STEPS = 70, 95, 16, 12
EXTRA = {}
_full, _frame = full, frame
SETS = {"robe": ["Angel.robe"], "hood": ["Angel.hood"], "sleeve": ["Angel.sleeve_"], "strips": ["Angel.strip_"],
        "bronze": ["Angel.belt", "Angel.bracer_", "Angel.shoulder_"], "gold": ["Angel.clasp", "Angel.hood_edge"]}
LESS = {"bronze": .55}                           # share of triangles kept
SHARED = ("leggings", "sleeve", "strips", "bronze", "gold", "feathers")    # one picture used in many places: never paint shadows into it


def full(name):
    return "Angel." + name if name in EXTRA else _full(name)


def frame(name):
    return EXTRA[name] if name in EXTRA else _frame(name)


def sm(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def set_weights(ob, W, names):
    """Same as the person script's, but it also knows the wing and cloth bones."""
    top = np.argsort(-W, axis=1)[:, :3]
    small, rows = np.zeros_like(W), np.arange(len(W))[:, None]
    small[rows, top] = W[rows, top]
    small[small < 0.02] = 0
    small /= small.sum(1, keepdims=True)
    ob.vertex_groups.clear()
    for i, n in enumerate(names):
        idx = np.nonzero(small[:, i])[0]
        if len(idx):
            g = ob.vertex_groups.new(name=full(n[len("Angel."):] if n.startswith("Angel.") else n))
            for v in idx:
                g.add([int(v)], float(small[v, i]), "REPLACE")
    return small


# ------------------------------------------------------------ arms that fit the game's hold animations
def fit_arms(rot, head, pos, units):
    """The game holds weapons with fixed joint angles, so hands only meet the gun when the arms have its standard lengths."""
    sex, chest, neck = 1 if FEMALE else 0, pos["spine_03"], pos["neck_01"]
    spine4 = chest + (neck - chest) * 0.73
    for s in "lr":
        S, chain = s.upper() + "_", [f"clavicle_{s}", f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}"]
        old = [pos[b].copy() for b in chain]
        off = np.array(GAME_BONES["L_Clavicle"][sex]) * [1, 1, 1 if s == "l" else -1] / units
        new = [spine4 + frame("Spine4") @ off]
        for bone, nxt in (("Clavicle", "UpperArm"), ("UpperArm", "Forearm"), ("Forearm", "Hand")):
            new.append(new[-1] + frame(S + bone)[:, 0] * GAME_BONES["L_" + nxt][sex][0] / units)
        said = []
        for i, bone in enumerate(("Clavicle", "UpperArm", "Forearm")):
            x, k = frame(S + bone)[:, 0], np.linalg.norm(new[i + 1] - new[i]) / np.linalg.norm(old[i + 1] - old[i])
            rot[chain[i]] = (np.eye(3) + (k - 1) * np.outer(x, x)) @ rot[chain[i]]
            said.append(f"{bone} x{k:.2f}")
        for b, q in zip(chain, new):
            pos[b] = q
        for b in pos:
            if b.endswith("_" + s) and b.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky"):
                pos[b] = pos[b] + new[3] - old[3]
        print(f"  {s.upper()} arm fitted: " + ", ".join(said))


# ------------------------------------------------------------ cloth that swings
JIGGLE = {}                     # bone: (parent, start, end, kind)
# The game slows cloth against the world, not against her body, so strong damping pins it flat behind her while she runs
SWING = {                       # stiffness, damping, largest angle, weight
    "skirt1": (220, 1.8, 13, 0), "skirt2": (120, 1.4, 22, 20), "strip1": (70, 1.5, 35, 40), "strip2": (40, 1.2, 52, 60),
    "sleeve": (90, 2, 38, 30), "cape": (260, 1.7, 18, 0)}


def swing_bone(name, parent, a, b, kind):
    d = unit(np.asarray(b, float) - a)                          # the game swings a bone's Z axis
    x = unit(np.cross([0, 1.0, 0] if abs(d[1]) < .9 else [1.0, 0, 0], d))
    EXTRA[name] = np.column_stack([x, np.cross(d, x), d])
    JIGGLE[name] = (parent, np.asarray(a, float), np.asarray(b, float), kind)


def swing_weights(name, raw, co):
    """Which cloth bones move each point: {bone: share}. raw is the shape in Blender, co the same points in the game's pose."""
    out, n = {}, len(raw)

    def around(k, angle):                                       # share of sector k of 'many' around the body
        many = k[1]
        d = np.abs((angle - k[0] * 2 * np.pi / many + np.pi) % (2 * np.pi) - np.pi)
        return np.clip(1 - d / (2 * np.pi / many), 0, 1)

    if name == "Angel.robe":
        angle, z = np.arctan2(raw[:, 0], -(raw[:, 1] + .05)), raw[:, 2]
        much, lower = sm(.88, .66, z), sm(.48, .26, z)
        for k in range(8):
            w = around((k, 8), angle)
            at = lambda h: co[np.argsort((1 - w) * 2 + np.abs(z - h) * 6)[:4]].mean(0)
            side = np.sin(k * np.pi / 4)
            parent = "L_Thigh" if side > .3 else "R_Thigh" if side < -.3 else "Pelvis"
            swing_bone(f"Skirt{k}a", parent, at(.74), at(.38), "skirt1")
            swing_bone(f"Skirt{k}b", f"Skirt{k}a", at(.38), at(.01), "skirt2")
            out[f"Skirt{k}a"], out[f"Skirt{k}b"] = w * much * (1 - lower), w * much * lower
        lift = 1 - .55 * sm(.42, .16, z) * np.clip(-np.cos(angle), 0, 1) ** .7       # a calf that kicks back takes the back of the skirt along
        out = {b: w * lift for b, w in out.items()}
    elif ".strip_" in name:
        i, row = name.rsplit("_", 1)[1], np.arange(n) // 5
        v, mid = row / row.max(), lambda r: co[row == r].mean(0)
        swing_bone(f"Strip{i}a", "Pelvis", mid(6), mid(17), "strip1")
        swing_bone(f"Strip{i}b", f"Strip{i}a", mid(17), mid(29), "strip2")
        much, lower = sm(.06, .36, v), sm(.44, .74, v)
        out[f"Strip{i}a"], out[f"Strip{i}b"] = much * (1 - lower), much * lower
    elif ".sleeve_" in name:
        S, cols = name[-1].upper(), 41
        row, col = np.arange(n) // cols, np.arange(n) % cols
        low = np.clip(-np.cos(col / (cols - 1) * 2 * np.pi), 0, 1)
        t, under = row / row.max(), low > .97
        swing_bone(f"{S}_Sleeve", f"{S}_UpperArm", co[under & (row == 15)].mean(0), co[under & (row == 25)].mean(0), "sleeve")
        out[f"{S}_Sleeve"] = .85 * sm(.5, .95, t) * low ** .7
    elif name == "Angel.hood":
        cols = 81
        t, angle = (np.arange(n) // cols) / (n // cols - 1), np.arctan2(raw[:, 0], -raw[:, 1])
        for k in range(4):
            w = around((k + .5, 4), angle)
            at = lambda h: co[np.argsort((1 - w) * 2 + np.abs(t - h) * 6)[:4]].mean(0)
            swing_bone(f"Cape{k}", "Spine4", at(.76), at(.995), "cape")
            out[f"Cape{k}"] = .75 * w * sm(.76, 1, t)
    return out


def swing_text(scale=1):
    q = ["// Cloth that swings"]
    for n, (_, a, b, kind) in JIGGLE.items():
        stiff, damp, most, mass = SWING[kind]
        q += [f'$jigglebone "{full(n)}" {{', "    is_flexible {", f"        length {np.linalg.norm(b - a) * scale:.2f}", f"        tip_mass {mass * scale}",
              f"        yaw_stiffness {stiff}", f"        yaw_damping {damp}", f"        pitch_stiffness {stiff}", f"        pitch_damping {damp}",
              "        along_stiffness 100", "        along_damping 5", f"        angle_constraint {most}", "    }", "}"]
    return "\n".join(q) + "\n\n"


# ------------------------------------------------------------ weights for the pieces, on MPFB bones
def give_weights(body):
    co, _ = FACE.person_shape(body)
    order = list(MAP)
    names = [g.name for g in body.vertex_groups]
    W, skin = np.zeros((len(co), len(order))), np.zeros(len(co), bool)
    for v in body.data.vertices:
        for g in v.groups:
            if names[g.group] in MAP:
                W[v.index, order.index(names[g.group])] = g.weight
            elif names[g.group] == "body":
                skin[v.index] = True
    limb = W[:, [i for i, b in enumerate(order) if any(k in b for k in ("arm_", "hand", "thumb", "index", "middle", "ring", "pinky"))]].sum(1)
    col = {b: i for i, b in enumerate(order)}

    def near(pts, pick):
        ids = np.nonzero(skin & pick)[0]
        kd = KDTree(len(ids))
        for j, i in enumerate(ids):
            kd.insert(co[i], j)
        kd.balance()
        out = np.zeros((len(pts), len(order)))
        for i, p in enumerate(pts):
            for _, j, d in kd.find_n(p, 24):
                out[i] += W[ids[j]] / (d + .015)
        return out / (out.sum(1, keepdims=True) + 1e-9)

    def skirt(p, loose=1.0):
        t = np.clip((.86 - p[:, 2]) / .86, 0, 1)
        out = np.zeros((len(p), len(order)))
        left, leg = sm(-.13, .13, p[:, 0]), .78 * loose * sm(.02, .5, t)
        calf = .40 * loose * sm(.55, 1, t)
        for s, side in (("l", left), ("r", 1 - left)):
            out[:, col[f"thigh_{s}"]] = leg * (1 - calf) * side
            out[:, col[f"calf_{s}"]] = leg * calf * side
        out[:, col["pelvis"]] = 1 - leg
        return out

    def one(p, **share):
        out = np.zeros((len(p), len(order)))
        for b, w in share.items():
            out[:, col[b]] = w
        return out

    for ob in [o for o in bpy.data.objects if o.type == "MESH" and (o.name.startswith("Angel.") and ".wing_" not in o.name or o.get("gmod_kind") == "hair")]:
        p = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
        n, s = ob.name, "l" if p[:, 0].mean() > 0 else "r"
        if n == "Angel.robe":
            hip = sm(.98, .84, p[:, 2])[:, None]
            w = near(p, limb < .3) * (1 - hip) + skirt(p) * hip
            low, left = sm(.50, .40, p[:, 2])[:, None], sm(-.06, .06, p[:, 0])
            w = w * (1 - low) + one(p, calf_l=left, calf_r=1 - left) * low      # only the back uses this, see swing_weights
        elif ".strip_" in n:
            w = skirt(p, .7)
        elif ".sleeve_" in n:
            w = near(p, (limb > .5) & ((co[:, 0] > 0) == (s == "l")))
            w[:, [i for b, i in col.items() if "hand" in b or "_0" in b and "spine" not in b]] = 0
        elif n == "Angel.belt":
            w = one(p, pelvis=.7, spine_01=.3)
        elif ".bracer_" in n:
            w = one(p, **{f"lowerarm_{s}": 1})
        elif ".shoulder_" in n:
            w = one(p, **{f"clavicle_{s}": .65, f"upperarm_{s}": .35})
        elif n == "Angel.clasp":
            w = one(p, spine_03=1)
        else:                                                   # hood and its edge: the head turns the top, the shoulders lift the cape
            h, c = sm(1.335, 1.43, p[:, 2]), sm(1.345, 1.28, p[:, 2])
            lift = (0 if ob.get("gmod_kind") == "hair" else .55) * sm(.10, .24, np.abs(p[:, 0])) * c * (1 - h)
            w = one(p, head=h, neck_01=(1 - h) * (1 - c), spine_03=(1 - h) * c - lift)
            for q, side in (("l", p[:, 0] > 0), ("r", p[:, 0] <= 0)):
                w[:, col[f"clavicle_{q}"]] += lift * .6 * side
                w[:, col[f"upperarm_{q}"]] += lift * .4 * side
        ob.vertex_groups.clear()
        for i, b in enumerate(order):
            ids = np.nonzero(w[:, i] > .004)[0]
            if len(ids):
                g = ob.vertex_groups.new(name=b)
                for v in ids:
                    g.add([int(v)], float(w[v, i]), "REPLACE")


# ------------------------------------------------------------ wings
def wing_names():
    return [b.name[len("Angel."):] for b in bpy.data.objects["Angel.wings"].data.bones]


def wing_poses(frames):
    """How far each wing bone has turned from its rest pose, as world rotations, for each frame."""
    rig, scene, out = bpy.data.objects["Angel.wings"], next(s for s in bpy.data.scenes if "Angel.wings" in s.objects), []
    now = scene.frame_current
    for f in frames:
        scene.frame_set(int(f), subframe=float(f) % 1)
        bpy.context.view_layer.update()
        ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        out.append({pb.name[len("Angel."):]: np.array((pb.matrix @ pb.bone.matrix_local.inverted()).to_3x3()) for pb in ev.pose.bones})
    scene.frame_set(now)
    return out


def add_wing_bones(joints, to_units):
    bones = bpy.data.objects["Angel.wings"].data.bones
    for b in bones:
        n = b.name[len("Angel."):]
        x = unit(np.array(b.tail_local) - np.array(b.head_local))
        z = np.array([0, 1.0, 0]) * (1 if n[0] == "L" else -1)  # wings swing around this axis, which keeps the angles simple
        z = unit(z - x * (x @ z))
        EXTRA[n] = np.column_stack([x, np.cross(z, x), z])
        joints[n] = (to_units(np.array(b.head_local)), b.parent.name[len("Angel."):] if b.parent else "Spine4")


def own_turn(D, order, n):
    """The same movement written as a turn in the bone's own axes, which is what the game asks for."""
    parent = order[n][1]
    P0, B0 = frame(parent), frame(n)
    P1 = D[parent] @ P0 if parent in D else P0
    return (P0.T @ B0).T @ (P1.T @ D[n] @ B0)


def game_angle(m):
    return [float(np.degrees(a)) for a in (np.arcsin(np.clip(-m[2, 0], -1, 1)), np.arctan2(m[1, 0], m[0, 0]), np.arctan2(m[2, 1], m[2, 2]))]


def wing_tables(order):
    names = wing_names()
    shut = [0.0] + [float(sm(FOLD_FROM, FOLD_TO, f)) for f in FOLD_FRAMES]
    turns = [{n: np.eye(3) for n in names}] + [{n: own_turn(D, order, n) for n in names} for D in wing_poses(FOLD_FRAMES)]
    fold = []
    for f in np.linspace(0, 1, FOLD_STEPS + 1):
        j = int(np.clip(np.searchsorted(shut, f) - 1, 0, len(shut) - 2))
        t = (f - shut[j]) / (shut[j + 1] - shut[j])
        fold.append({n: np.array(Matrix(turns[j][n]).to_quaternion().slerp(Matrix(turns[j + 1][n]).to_quaternion(), t).to_matrix()) for n in names})
    beat = [{n: own_turn(D, order, n) for n in names} for D in
            wing_poses([BEAT_FIRST + (BEAT_LAST - BEAT_FIRST) * i / BEAT_STEPS for i in range(BEAT_STEPS)])]
    out, steep = {}, 0
    for key, rows in (("fold", fold), ("beat", beat)):
        table = {}
        for n in names:
            a = np.array([game_angle(r[n]) for r in rows])
            a = np.degrees(np.unwrap(np.radians(a), axis=0))
            steep = max(steep, np.abs(a[:, 0]).max())
            table[n] = a
        out[key] = table
    print(f"  wings: {len(names)} bones, steepest pitch {steep:.0f} degrees")
    return out


# ------------------------------------------------------------ text files
def _local(order, n):
    p, parent = order[n]
    return (np.asarray(p, float), frame(n)) if parent is None else (frame(parent).T @ (np.asarray(p, float) - order[parent][0]), frame(parent).T @ frame(n))


def angel_reference(order):
    """The game's standard skeleton; the wing bones stay exactly as they are."""
    lines = reference_smd({n: v for n, v in order.items() if n not in EXTRA}).splitlines()
    ids = {n: i for i, n in enumerate(order)}
    a, b = lines.index("end"), len(lines) - 1 - lines[::-1].index("end")
    nodes = [f'{ids[n]} "{full(n)}" {ids[order[n][1]]}' for n in order if n in EXTRA]
    pose = []
    for n in [n for n in order if n in EXTRA]:
        p, R = _local(order, n)
        pose.append(f"{ids[n]} " + " ".join(f"{x:.6f}" for x in (*p, *Matrix(R).to_euler())))
    return "\n".join(lines[:a] + nodes + lines[a:b] + pose + lines[b:] + [""])


def check_skeleton(text, order):
    """A wrong number here stretches fingers and arms in the game, although everything compiles."""
    lines = text.splitlines()
    nodes = [x.rsplit(" ", 1) for x in lines[lines.index("nodes") + 1:lines.index("end")]]
    ids = {n: i for i, n in enumerate(order)}
    good = {(f'{ids[n]} "{full(n)}"', str(ids[p] if p else -1)) for n, (_, p) in order.items()}
    if len(nodes) != len(good) or {tuple(x) for x in nodes} != good:
        raise RuntimeError("The standard skeleton doesn't match this character's bones. Nothing was put in the game.")
    return text


def big_recipe(eyes, faces):
    name, text = f"{MODEL}_big", qc_text(eyes)
    joints_text = text[text.index("$collisionjoints"):].replace(f'"{MODEL}_phys.smd"', f'"{name}_phys.smd"').replace(f"$mass {MASS}", f"$mass {MASS * 4}")
    e = np.asarray(eyes) * 2
    return "\n".join([f"// Compile recipe for {name}, the full-size ragdoll", f'$modelname "{AUTHOR}/{name}.mdl"', f'$cdmaterials "{MAT_REL}/"',
                      '$surfaceprop "flesh"', '$contents "solid"', "$mostlyopaque", "$ambientboost", "",
                      f'$body "body" "{name}_ref.smd"', *([FACE.qc_block(name, faces)] if faces else []), "",
                      hood_text(name) + swing_text(2),
                      f'$attachment "eyes" "{VB}Head1" {e[0]:.3f} {e[1]:.3f} {e[2]:.3f} absolute', "",
                      f'$sequence "idle" "{name}_ref.smd" fps 1', f'$sequence "ragdoll" "{name}_ref.smd" fps 1 activity "ACT_DIERAGDOLL" 1', "", joints_text])


def after_export():
    """The full-size ragdoll needs real double-size files, because $scale is not proven to scale a face."""
    for end in ("ref.smd", "phys.smd", "hoodup.smd", "hooddown.smd", "face.smd", "face.vta"):
        if (SOURCE / f"{MODEL}_{end}").exists():
            DRAGON_FACE.double(SOURCE / f"{MODEL}_{end}", SOURCE / f"{MODEL}_big_{end}")


def lua_angel(tables):
    def lua(t):
        return "{\n" + ",\n".join(f'    ["Angel.{n}"] = {{ ' + ", ".join("{%.1f,%.1f,%.1f}" % tuple(r) for r in a) + " }" for n, a in t.items()) + "\n}"
    text = (_P(HERE_DIR) / "angel.lua").read_text(encoding="utf-8")
    for k, v in {"@FOLD@": lua(tables["fold"]), "@BEAT@": lua(tables["beat"]), "@NAME@": f"{AUTHOR}_{MODEL}", "@MODEL@": f"models/{AUTHOR}/{MODEL}.mdl",
                 "@BIG@": f"models/{AUTHOR}/{MODEL}_big.mdl", "@TITLE@": TITLE, "@AUTHOR@": AUTHOR}.items():
        text = text.replace(k, v)
    return text


def angel_assets(parts):
    old = ASSETS.read_text(encoding="utf-8") if ASSETS.exists() else ""
    if any(line.startswith(MODEL + ",") for line in old.splitlines()):
        return
    lib = sorted((_P(bpy.utils.user_resource("EXTENSIONS")) / ".user").glob("*/mpfb/data"))
    rows = [["body mesh and rig", "MakeHuman Community", "CC0", "MPFB add-on", ""]]
    for kind, name in (("skins", "young_caucasian_female"), ("eyes", "materials"), ("eyes", "high-poly"), *[(p["kind"], p["asset"]) for p in parts if p["kind"] not in ("skins", "eyes")]):
        folder = next((d / kind / name for d in lib if (d / kind / name).exists()), None)
        free = folder and any("CC0" in f.read_text(encoding="utf-8", errors="ignore") for f in [*folder.glob("*.mhmat"), *folder.glob("*.mhclo")])
        rows.append([f"{kind}/{name}", "see the asset's own file", "CC0" if free else "CHECK", "MPFB asset library", "recolored for this character" if free else "no license statement found; look it up before sharing"])
    rows.append(["robe, hood, wings, metal pieces and their pictures", "made with Claude for this character", "our own work", "", "nothing downloaded"])
    ASSETS.parent.mkdir(parents=True, exist_ok=True)
    with open(ASSETS, "a", newline="", encoding="utf-8") as f:
        if old and not old.endswith("\n"):
            f.write("\n")
        csv.writer(f, lineterminator="\n").writerows([[MODEL, *r] for r in rows])


# ------------------------------------------------------------ main
def joined(name, items):
    """One mesh from several: (points, mesh, weights) each."""
    V, F, U, Ws, n = [], [], [], [], 0
    for co, me, W in items:
        uv = me.uv_layers.active.data
        for p in me.polygons:
            F.append([n + i for i in p.vertices])
            U += [uv[i].uv[:] for i in p.loop_indices]
        V.append(co)
        Ws.append(W)
        n += len(co)
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.vstack(V).tolist(), [], F)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(U).ravel())
    me.shade_smooth()
    me.update()
    return me, np.vstack(Ws)


def picture_of(ob):
    for n in ob.material_slots[0].material.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image:
            return n.image
    return None


def game_material(name, img, see_through):
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value = 0.8
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = img
    links.new(tex.outputs["Color"], shader.inputs["Base Color"])
    if see_through:
        links.new(tex.outputs["Alpha"], shader.inputs["Alpha"])
    return mat


def muted(px):
    c = px[..., :3] / 255
    lum = (c @ [.30, .59, .11])[..., None]
    c = np.clip(lum + (c - lum) * .62, 0, 1)
    c = c * (.35 + .72 * smooth_step(.12, .75, lum))
    return np.dstack([np.clip(c, 0, 1) * 255, px[..., 3]])


smooth_step = sm


def angel():
    global UNITS
    src_rig = find_person()
    if "Angel.wings" not in bpy.data.objects:
        raise RuntimeError("This file has no angel wings. Open an angel character, or pick Person.")
    kinds = {"eyebrow": "eyebrows", "eyelash": "eyelashes", "teeth": "teeth", "tongue": "tongue", "poly": "eyes"}
    for ob in [c for c in src_rig.children_recursive if c.type == "MESH"]:
        if ob.name.startswith("Angel."):
            ob["gmod_bone"] = "ANGEL"                           # handled here, not by the person script
        elif len(ob.data.vertices) == FACE.BASE:
            ob["gmod_kind"] = "skins"
        else:
            ob["gmod_kind"] = next((k for w, k in kinds.items() if w in ob.name), "hair")
    for m in bpy.data.materials:                                # free the names that the game files need (this is a temporary copy)
        if m.name.startswith(MODEL + "_"):
            m.name = "look_" + m.name
    parts = read_parts(src_rig)
    check_first(parts)
    print(f"\nBuilding {MODEL} from {src_rig.name}")
    body_src = next(p["ob"] for p in parts if p["kind"] == "skins")
    give_weights(body_src)
    rot, head, pos = solve_pose(src_rig)
    make_room()
    scene = bpy.data.scenes.new(SCENE)
    scene.unit_settings.system = "NONE"
    ref = bpy.data.collections.new(f"{MODEL}_ref")
    scene.collection.children.link(ref)

    skin_part = next(p for p in parts if p["kind"] == "skins")
    fit_arms(rot, head, pos, 72.0 / np.ptp(bake(skin_part, scene, rot, head, pos)[0][:, 2]))
    baked = [(p, *bake(p, scene, rot, head, pos)) for p in parts]
    skin_z = next(b[1] for b in baked if b[0]["kind"] == "skins")[:, 2]
    floor, UNITS = skin_z.min(), 72.0 / np.ptp(skin_z)          # a normal player's height; the game then doubles it
    print(f"  {np.ptp(skin_z):.3f} m tall in Blender, 72 units as a player, 144 at full size")

    def to_units(v):
        return (np.asarray(v) - [0, 0, floor]) * UNITS

    joints = {MAP[b][0]: (to_units(pos[b]), MAP[b][1]) for b in MAP}
    chest, neck = joints["Spine2"][0], joints["Neck1"][0]
    joints["Spine4"] = (chest + (neck - chest) * 0.73, "Spine2")
    for side in "LR":
        p = joints[side + "_Hand"][0] + frame(side + "_Hand") @ np.array([2.6761, -1.7124, 0])
        joints[f"Anim_Attachment_{side}H"] = (p, side + "_Hand")
    low, high = chest[2] + (neck[2] - chest[2]) * 0.4, chest[2] + (neck[2] - chest[2]) * 0.85
    pieces_made = []
    for asset, starts in SETS.items():                          # robe, hood, metal ... in the game's pose, with their cloth bones
        for ob in sorted((o for o in bpy.data.objects if o.type == "MESH" and any(o.name.startswith(s) for s in starts)), key=lambda o: o.name):
            if ob.name == "Angel.hood_edge" and asset != "gold" or not ob.users_scene:
                continue
            for m in [m for m in ob.modifiers if m.type == "SOLIDIFY" and "shoulder" not in ob.name and "belt" not in ob.name]:
                ob.modifiers.remove(m)                          # the game shows both sides of thin cloth anyway
            raw = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
            co, me, W, names = bake({"ob": ob}, scene, rot, head, pos)
            co = to_units(co)
            W, names = split_chest(co, W, names, low, high)
            pieces_made.append((asset, ob, co, me, W, names, swing_weights(ob.name, raw, co) if len(raw) == len(co) else {}))
    for n, (parent, a, _, _) in JIGGLE.items():
        joints[n] = (a, parent)
    add_wing_bones(joints, to_units)
    order, todo = {}, dict(joints)
    while todo:
        for n in [n for n, (_, p) in todo.items() if p is None or p in order]:
            order[n] = todo.pop(n)
    # Wing bones go last. The standard skeleton numbers its bones without them, so in between they would shift every number after them
    order = {n: v for n, v in sorted(order.items(), key=lambda item: item[0] in EXTRA)}
    rig = make_rig(scene, order)

    cloud, pending = {}, []
    for part, co, me, W, names in baked:                        # the woman herself
        co = to_units(co)
        W, names = split_chest(co, W, names, low, high)
        me.vertices.foreach_set("co", co.ravel())
        me.update()
        me.name = part["mat"]
        ob = bpy.data.objects.new(part["mat"], me)
        ref.objects.link(ob)
        set_weights(ob, W, names)
        px = load_pixels(part["images"]["color"], 2048 if part["kind"] == "skins" else TEXTURE_SIZE)
        if part["kind"] == "eyes":
            drop_invisible(me, px[::-1, :, 3] / 255)
        small = set_weights(ob, W, names)if part["kind"] == "skins" else None
        if part["kind"] == "skins":
            for i, n in enumerate(names):                       # ragdoll shapes follow her body, not the robe
                sel = small.argmax(1) == i
                if sel.any():
                    cloud[n] = co[sel]
            spare = W[:, [i for i, n in enumerate(names) if n in ("Head1", "Neck1")]].sum(1) > .5
        reduce_mesh(ob, scene, {"skins": .5, "eyes": .5, "teeth": .25}.get(part["kind"], 1), spare if part["kind"] == "skins" and CFG.get("FACE") else None)
        me = ob.data
        small = set_weights(ob, read_weights(ob, me, [VB + n for n in names]), names)
        me.name = part["mat"]
        cut = part["kind"] in ("hair", "eyebrows", "eyelashes")
        me.materials.clear()
        me.materials.append(game_material(part["mat"], part["images"]["color"], cut))
        me.shade_smooth()
        attach(ob, rig)
        if part["kind"] == "hair" and (px[..., 3] < 128).mean() > .01:
            CUT[part["mat"]] = px[..., 3]
        pending.append((part, px, ob))

    for asset in SETS:
        group = [x for x in pieces_made if x[0] == asset]
        if not group:
            continue
        items, cloth = [], list(JIGGLE)
        for _, ob, co, me, W, names, swing in group:
            J = np.column_stack([swing.get(n, np.zeros(len(co))) for n in cloth])
            items.append((co, me, np.column_stack([W * (1 - J.sum(1, keepdims=True).clip(0, 1)), J])))
        add_piece(asset, group[0][1], *joined(f"{MODEL}_{asset}", items), names + cloth, ref, rig, pending)
    items, names = [], wing_names()
    for ob in (bpy.data.objects["Angel.wing_l"], bpy.data.objects["Angel.wing_r"]):
        co = to_units([ob.matrix_world @ v.co for v in ob.data.vertices])
        W = np.zeros((len(co), len(names)))
        col = {g.index: names.index(g.name[len("Angel."):]) for g in ob.vertex_groups}
        for v in ob.data.vertices:
            for g in v.groups:
                W[v.index, col[g.group]] = g.weight
        items.append((co, ob.data, W))
    add_piece("feathers", bpy.data.objects["Angel.wing_l"], *joined(f"{MODEL}_feathers", items), names, ref, rig, pending)

    # skin that the robe always hides
    body = ref.objects[next(p["mat"] for p in parts if p["kind"] == "skins")]
    group = {g.index: g.name[len(VB):] for g in body.vertex_groups}
    elbow, knee = {s: joints[s + "_Forearm"][0] for s in "LR"}, joints["L_Calf"][0][2]
    add_leggings(body, group, knee + 2.5, rig, ref, pending)
    hidden = []
    for v in body.data.vertices:
        n = group[max(v.groups, key=lambda g: g.weight).group]
        hidden.append(n in ("Pelvis", "Spine", "Spine1", "Spine2") or n in ("L_Thigh", "R_Thigh") and v.co.z > knee + 5
                      or n == "Spine4" and v.co.z < neck[2] - 3.2 or n.endswith("UpperArm") and np.linalg.norm(np.array(v.co) - elbow[n[0]]) > 5.0)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    gone = [f for f in bm.faces if all(hidden[v.index] for v in f.verts)]
    count = len(gone)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(body.data)
    bm.free()
    print(f"  hidden skin removed: {count} faces")
    for hair in [ref.objects[p["mat"]] for p in parts if p["kind"] == "hair"]:
        bm = bmesh.new()                                        # hair under the cloak would poke out when she turns her head
        bm.from_mesh(hair.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(v.co.z < to_units([0, 0, floor + 1.29])[2] for v in f.verts)], context="FACES")
        bm.to_mesh(hair.data)
        bm.free()

    everything = [p for p, *_ in pending]
    make_collision(scene, rig, cloud, body.material_slots[0].material)
    if STYLE_ON:
        solid = [o for p, _, o in pending if p["kind"] not in STYLE.SKIP and p["asset"] not in ("feathers", "strips")]
        tree, bare = STYLE.scene_tree(solid), STYLE.scene_tree([o for o in solid if o.name not in CUT])
        for part, *_ in pending:
            part["ob"]["gmod_finish"] = ""
    for part, px, ob in pending:
        if STYLE_ON:
            px = muted(px) if part["asset"] in SHARED else STYLE.paint(part, px, ob, bare if part["kind"] == "skins" else tree)
            repaint_preview(ob, px)
        write_textures(part, px)
    if STYLE_ON:
        STYLE.outline(globals(), ref, rig, [p for p in everything if p["asset"] not in ("feathers", "strips", "gold", "leggings")], CUT)
    if CFG.get("FACE"):
        rest = {"blink": .74, "right_lid_closer": .74, "left_lid_closer": .74, "right_inner_raiser": .5, "left_inner_raiser": .5,
                "right_corner_depressor": .75, "left_corner_depressor": .75}     # her resting face already has some of these
        saved = dict(FACE.FLEXES)
        for n, k in rest.items():
            FACE.FLEXES[n] = [(s, v * k, side) for s, v, side in FACE.FLEXES[n]]
        FACE.FLEXES["less_sad"] = [("eyebrows-left-inner-up", -1.65, ""), ("eyebrows-right-inner-up", -1.65, ""), ("mouth-depression", -.62, ""),
                                   ("eye-left-closure", -.20, ""), ("eye-right-closure", -.20, "")]
        FACE.add(everything, ref, head, pos, to_units, UNITS)
    angel_assets(parts)
    if "PIECES" in globals():
        PIECES.add(globals(), ref, rig, rot, head, pos, to_units, joints)

    eyes = np.mean([v.co[:] for v in ref.objects[next(p["mat"] for p in parts if p["kind"] == "eyes")].data.vertices], axis=0)
    recipe, faces = qc_text(eyes), []
    moving = [o for o in ref.objects if o.data.shape_keys]
    if moving:
        g = bpy.data.collections.new(f"{MODEL}_face")
        scene.collection.children.link(g)
        for ob in moving:
            ref.objects.unlink(ob)
            g.objects.link(ob)
        faces = FACE.slider_order(g)
        plain = f'$body "body" "{MODEL}_ref.smd"'
        recipe = recipe.replace(plain, plain + "\n" + FACE.qc_block(MODEL, faces))
    make_hood_choice(scene, ref, rig, next(x[2] for x in pieces_made if x[1].name == "Angel.hood"), to_units([0, 0, floor + HOOD_CUT])[2])
    recipe = recipe.replace("\n$attachment", "\n" + hood_text(MODEL) + swing_text() + "$attachment", 1)
    if len(order) > 120:
        raise RuntimeError(f"{len(order)} bones are too many for the game.")
    sizes = [sum(len(p.vertices) - 2 for o in c.objects for p in o.data.polygons) for c in scene.collection.children if c.name.startswith(MODEL)]
    print("  total: " + " + ".join(map(str, sizes)) + f" triangles, {len(order)} bones, {len(faces)} face sliders")
    if max(sizes) > 60000 or sum(sizes) > 100000:
        raise RuntimeError(f"This character has {sum(sizes)} triangles, too many for the game.")
    write_new(SOURCE / f"{MODEL}.qc", recipe)
    write_new(SOURCE / f"{MODEL}_big.qc", big_recipe(eyes, faces))
    write_new(SOURCE / f"{MODEL}_reference.smd", check_skeleton(angel_reference(order), order))
    write_new(LUA, lua_angel(wing_tables(order)))
    scene.vs.export_path = str(SOURCE)
    scene.vs.export_format = "SMD"
    scene.vs.smd_format = "SOURCE"
    scene.vs.up_axis = "Z"
    rig.vs.export = False
    if bpy.context.window:
        bpy.context.window.scene = scene
    print(f"ANGEL READY. Files are in {ROOT}")


# ------------------------------------------------------------ a hood that goes up and down
HOOD_CUT = 1.338                # metres: above this it is hood, below it is cape


def take_apart(ob, group, name, chosen):
    """Move the chosen faces of a mesh to an object of its own."""
    part = bpy.data.objects.new(name, ob.data.copy())
    group.objects.link(part)
    for g in ob.vertex_groups:                                  # usually copied along with the mesh
        if g.name not in part.vertex_groups:
            part.vertex_groups.new(name=g.name)
    for o, keep in ((part, True), (ob, False)):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(chosen(v) for v in f.verts) != keep], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    part.data.name = name
    return part


def lowered_hood(ring):
    """Soft folds around the neck with a pouch between the wings. ring: the neck line of the hood, from one front edge round the back to the other."""
    n, rows = len(ring), 15
    mid = np.array([0, (ring[:, 1].max() + ring[:, 1].min()) / 2, 0])
    out = (ring - mid) * [1, 1, 0]
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    k = np.linspace(-1, 1, n)                                   # 0 is the middle of the back
    back, front = np.exp(-(k / .30) ** 2), sm(1, .82, np.abs(k))
    P = []
    for t in np.linspace(0, 1, rows):
        a = t * np.pi * 1.25
        wide, tall = (1.05 + 1.75 * back) * (.35 + .65 * front), (.95 + .75 * back) * (.35 + .65 * front)
        fold = 1 + .10 * np.sin(15 * k + 5 * t) * np.sin(np.pi * t)
        P.append(ring + out * ((1 - np.cos(a)) * wide * fold - .25)[:, None] + np.array([0, 0, 1.0]) * (np.sin(a) * tall * fold - .4 - 2.6 * back * t ** 1.6 - .35 * t)[:, None])
    return np.array(P)


def pipe(path, r, k=6):
    up, G = np.array([0, 0, 1.0]), []
    for i, c in enumerate(path):
        d = unit(path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)])
        x = unit(np.cross(d, up))
        y, a = np.cross(x, d), np.linspace(0, 2 * np.pi, k + 1)
        G.append(c + np.outer(np.cos(a), x) * r + np.outer(np.sin(a), y) * r)
    return np.array(G)


def grid_mesh(name, P, mat, uv):
    r, c = P.shape[:2]
    F = [(i * c + j, (i + 1) * c + j, (i + 1) * c + j + 1, i * c + j + 1) for i in range(r - 1) for j in range(c - 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(P.reshape(-1, 3).tolist(), [], F)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array([uv(i % c / (c - 1), i // c / (r - 1)) for f in F for i in f], float).ravel())
    me.materials.append(mat)
    me.shade_smooth()
    me.update()
    return me


def make_hood_choice(scene, ref, rig, hood_co, cut):
    up, down = (bpy.data.collections.new(f"{MODEL}_{n}") for n in ("hoodup", "hooddown"))
    for g in (up, down):
        scene.collection.children.link(g)
    for n in ("hood", "hood_ink"):
        ob = ref.objects.get(f"{MODEL}_{n}")
        if ob:
            attach_once(take_apart(ob, up, f"{MODEL}_{n}_up", lambda v: v.co.z > cut), rig)
    gold = ref.objects[f"{MODEL}_gold"]
    clasp = len(bpy.data.objects["Angel.clasp"].data.vertices)
    attach_once(take_apart(gold, up, f"{MODEL}_gold_up", lambda v: v.index >= clasp), rig)

    grid = hood_co.reshape(-1, 81, 3)
    ring = grid[int(np.argmin(np.abs(grid[:, 40, 2] - cut)))]
    P = lowered_hood(ring)
    cloth, metal = ref.objects[f"{MODEL}_hood"].data.materials[0], gold.data.materials[0]
    for name, me in ((f"{MODEL}_hood_down", grid_mesh(f"{MODEL}_hood_down", P, cloth, lambda u, v: (u, .80 - .30 * v))),
                     (f"{MODEL}_gold_down", grid_mesh(f"{MODEL}_gold_down", pipe(P[-1], .20), metal, lambda u, v: (u, v)))):
        ob = bpy.data.objects.new(name, me)
        down.objects.link(ob)
        set_weights(ob, np.tile([.82, .18], (len(me.vertices), 1)), ["Spine4", "Neck1"])
        attach_once(ob, rig)
    print("  hood: " + ", ".join(f"{g.name.rsplit('_', 1)[1][4:]} {sum(len(p.vertices) - 2 for o in g.objects for p in o.data.polygons)}" for g in (up, down)) + " triangles")


def attach_once(ob, rig):
    if not any(m.type == "ARMATURE" for m in ob.modifiers):
        attach(ob, rig)


def hood_text(name):
    return f'$bodygroup "hood" {{\n    studio "{name}_hoodup.smd"\n    studio "{name}_hooddown.smd"\n}}\n\n'


def add_leggings(body, group, hem, rig, ref, pending):
    """Plain cloth from the waist to above the knee, so she is dressed when the skirt swings open."""
    name = f"{MODEL}_leggings"
    me = body.data.copy()
    ob = bpy.data.objects.new(name, me)
    ref.objects.link(ob)
    for g in body.vertex_groups:                                # usually copied along with the mesh
        if g.name not in ob.vertex_groups:
            ob.vertex_groups.new(name=g.name)
    keep = [group[max(v.groups, key=lambda g: g.weight).group] in ("Pelvis", "Spine", "L_Thigh", "R_Thigh") and v.co.z > hem for v in body.data.vertices]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not all(keep[v.index] for v in f.verts)], context="FACES")
    inside = [v for v in bm.verts if not v.is_boundary]
    for _ in range(10):                                         # cloth lies smoothly over the body
        bmesh.ops.smooth_vert(bm, verts=inside, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * .32
    bm.to_mesh(me)
    bm.free()
    img = bpy.data.images.new(name + "_color", 16, 16)
    px = np.tile([96., 116., 142., 255.], (16, 16, 1))
    img.pixels.foreach_set((px / 255).astype(np.float32).ravel())
    img.pack()
    me.name = name
    me.materials.clear()
    me.materials.append(game_material(name, img, False))
    me.shade_smooth()
    attach(ob, rig)
    pending.append(({"ob": ob, "kind": "clothes", "asset": "leggings", "images": {"color": img}, "mat": name}, px, ob))
    print(f"  {name}: {sum(len(p.vertices) - 2 for p in me.polygons)} triangles")


def add_piece(asset, src, me, W, names, ref, rig, pending):
    name = f"{MODEL}_{asset}"
    ob = bpy.data.objects.new(name, me)
    ref.objects.link(ob)
    if names[0] in EXTRA:
        for i, n in enumerate(names):
            g = ob.vertex_groups.new(name=full(n))
            for v in np.nonzero(W[:, i] > .001)[0]:
                g.add([int(v)], float(W[v, i]), "REPLACE")
    else:
        set_weights(ob, W, names)
    img = picture_of(src)
    if img:
        px = load_pixels(img, TEXTURE_SIZE)
    else:
        c = next(n for n in src.material_slots[0].material.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value[:3]
        px = np.tile([*(np.array(c) ** (1 / 2.2) * 255), 255.0], (16, 16, 1))
        img = bpy.data.images.new(name + "_color", 16, 16)
        img.pixels.foreach_set((px / 255).astype(np.float32).ravel())
        img.pack()
    holes = (px[..., 3] < 128).mean() > .01
    if holes:
        CUT[name] = px[..., 3]
    if asset in ("bronze", "gold"):
        src["gmod_finish"] = "gold"
    if asset in LESS:
        groups = [g.name for g in ob.vertex_groups]
        reduce_mesh(ob, bpy.data.scenes[SCENE], LESS[asset])
        me = ob.data
        W2 = read_weights(ob, me, groups)
        set_weights(ob, W2, [g[len(VB):] for g in groups])
        me.shade_smooth()
    me.name = name
    me.materials.clear()
    me.materials.append(game_material(name, img, holes))
    attach(ob, rig)
    pending.append(({"ob": src, "kind": "clothes", "asset": asset, "images": {"color": img}, "mat": name}, px, ob))
    print(f"  {name}: {sum(len(p.vertices) - 2 for p in me.polygons)} triangles" + (", ragged" if holes else ""))


angel()
