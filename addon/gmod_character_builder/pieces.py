"""Extra pieces (masks, armor, swords ...) that ride on one bone of the character."""
import csv

import bmesh
import bpy
import numpy as np

BONES = {"HEAD": "head", "CHEST": "spine_03", "HIPS": "pelvis", "L_HAND": "hand_l", "R_HAND": "hand_r",
         "L_ARM": "upperarm_l", "R_ARM": "upperarm_r", "L_FOREARM": "lowerarm_l", "R_FOREARM": "lowerarm_r",
         "L_THIGH": "thigh_l", "R_THIGH": "thigh_r", "L_SHIN": "calf_l", "R_SHIN": "calf_r"}
MOST = 12000                    # triangles allowed per piece


def find():
    return [o for o in bpy.data.objects if o.type == "MESH" and o.get("gmod_bone") in BONES and o.users_scene]


def srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def look(mat):
    """What a material looks like: (image or None, plain colour, note)."""
    if not mat:
        return None, np.full(3, .7), "has no material, so it will be grey"
    if not mat.node_tree:
        return None, srgb(mat.diffuse_color[:3]), ""
    sh = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not sh:
        return None, srgb(mat.diffuse_color[:3]), "has an unusual material, so its viewport color is used"
    base = sh.inputs["Base Color"]
    if not base.is_linked:
        return None, srgb(base.default_value[:3]), ""
    todo, seen = [base.links[0].from_node], set()
    while todo:
        n = todo.pop(0)
        if n.name in seen:
            continue
        seen.add(n.name)
        if n.type == "TEX_IMAGE" and n.image:
            return n.image, None, ""
        todo += [k.from_node for i in n.inputs for k in i.links]
    return None, srgb(mat.diffuse_color[:3]), "uses a pattern the game can't show, so its viewport color is used"


def add(g, ref, rig, rot, head, pos, to_units, joints):
    """g holds the building script's own functions. Returns how many pieces were added."""
    found = find()
    if not found:
        return 0
    model, tools = g["MODEL"], g
    colors, images, made = [], {}, []

    def color_cell(c):
        c = tuple(int(round(x * 255)) for x in c)
        if c not in colors:
            colors.append(c)
        if len(colors) > 256:
            raise RuntimeError("The attached pieces use more than 256 plain colors.")
        i = colors.index(c)
        return (i % 16 + .5) / 16, 1 - (i // 16 + .5) / 16

    def material(name):
        m = bpy.data.materials.new(name)
        if not m.node_tree:
            m.use_nodes = True
        return m

    def picture(m, img):
        nodes, links = m.node_tree.nodes, m.node_tree.links
        t = nodes.new("ShaderNodeTexImage")
        t.image = img
        links.new(t.outputs["Color"], next(n for n in nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"])

    plain = material(f"{model}_xcolors")
    for i, src in enumerate(found):
        layer = src.users_scene[0].view_layers[0]
        layer.update()
        deps = layer.depsgraph
        me = bpy.data.meshes.new_from_object(src.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
        if not me.polygons:
            print(f"  {src.name}: skipped, it has no faces")
            continue
        bone = BONES[src["gmod_bone"]]
        M = np.array(src.matrix_world)
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        co = to_units((co - head[bone]) @ rot[bone].T + pos[bone])
        me.vertices.foreach_set("co", co.ravel())
        if np.linalg.det(M[:3, :3]) < 0:
            me.flip_normals()
        me.name = f"{model}_x{i + 1}"

        uv = me.uv_layers.active
        old = np.zeros(len(me.loops) * 2)
        if uv:
            uv.data.foreach_get("uv", old)
        old = old.reshape(-1, 2)
        while len(me.uv_layers):
            me.uv_layers.remove(me.uv_layers[0])
        slots = list(me.materials) or [None]
        mats, where = [plain], []
        for m in slots:
            img, c, note = look(m)
            if img is not None and not uv:
                img, c, note = None, np.full(3, .7), "has a picture but no UV map, so it will be grey"
            if note:
                print(f"  {src.name}: {m.name if m else 'part of it'} {note}")
            if img is None:
                where.append((0, color_cell(c)))
                continue
            if img.name not in images:
                name = f"{model}_x_{tools['clean'](img.name.rsplit('.', 1)[0])}"
                while name in bpy.data.materials:
                    name += "b"
                px = tools["load_pixels"](img, tools["TEXTURE_SIZE"])
                cut = (px[..., 3] < 128).mean() > .01
                tools["write_new"](tools["MAT_DIR"] / f"{name}.vtf", tools["vtf_bytes"](px, "alpha" if cut else "color"))
                write_vmt(tools, name, cut)
                images[img.name] = material(name)
                picture(images[img.name], img)
            if images[img.name] not in mats:
                mats.append(images[img.name])
            where.append((mats.index(images[img.name]), None))
        for p in me.polygons:
            slot, cell = where[min(p.material_index, len(where) - 1)]
            p.material_index = slot
            if cell:
                old[p.loop_start:p.loop_start + p.loop_total] = cell
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", old.ravel())
        index = [p.material_index for p in me.polygons]
        me.materials.clear()
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", index)
        for a in [a.name for a in me.color_attributes]:
            me.color_attributes.remove(me.color_attributes[a])

        ob = bpy.data.objects.new(me.name, me)
        ref.objects.link(ob)
        ob.vertex_groups.clear()
        tris = sum(p.loop_total - 2 for p in me.polygons)
        if tris > MOST:
            scene = next(s for s in bpy.data.scenes if ob.name in s.collection.all_objects)
            tools["reduce_mesh"](ob, scene, MOST / tris)
            print(f"  {src.name}: simplified from {tris} to about {MOST} triangles")
        ob.vertex_groups.clear()
        game = tools["MAP"][bone][0]
        if bone == "spine_03":
            game = "Spine4"
        tools["set_weights"](ob, np.ones((len(ob.data.vertices), 1)), [game])
        tools["attach"](ob, rig)
        ob.data.update()
        made.append((src, ob))
        print(f"  piece added: {src.name} on {game}, {min(tris, MOST)} triangles")

    covered = [(src, ob) for src, ob in made if src.get("gmod_hide_head") and src["gmod_bone"] == "HEAD"]
    if covered and "dragon_head" in tools:
        cell = color_cell((.10, .10, .115))
    if colors:
        px = np.zeros((256, 256, 4))
        px[..., 3] = 255
        for i, c in enumerate(colors):
            y, x = i // 16 * 16, i % 16 * 16
            px[y:y + 16, x:x + 16, :3] = c
        tools["write_new"](tools["MAT_DIR"] / f"{plain.name}.vtf", tools["vtf_bytes"](px, "color"))
        write_vmt(tools, plain.name, False)
        img = bpy.data.images.new(plain.name, 256, 256)
        img.pixels.foreach_set((px[::-1] / 255).astype(np.float32).ravel())
        img.pack()
        picture(plain, img)
    for src, ob in covered:
        hide_head(tools, ref, ob, [o for _, o in made], joints["Head1"][0])
    if covered and "dragon_head" in tools:
        neck_wrap(tools, ref, rig, joints["Head1"][0], plain, cell)
    listed = tools["ASSETS"].read_text(encoding="utf-8") if tools["ASSETS"].exists() else ""
    with open(tools["ASSETS"], "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        for src, _ in made:
            if f"{model},pieces/{src.name}," in listed.replace('"', ""):
                continue
            w.writerow([model, f"pieces/{src.name}", src.get("gmod_maker", "Made in Blender"),
                        src.get("gmod_license", "Own work, unless you downloaded it"), "Attached piece", ""])
    return len(made)


def neck_wrap(tools, ref, rig, top, mat, cell):
    """The dragon's own neck is part of his head, so give him a ninja neck wrap under the mask."""
    for part in ("head", "tongue", "eyes"):
        ob = ref.objects.get(f'{tools["MODEL"]}_{part}')
        if ob:
            bpy.data.objects.remove(ob)
    n = 45
    t = np.linspace(0, 1, n)
    path = top + np.stack([t * 0, 2.6 - 2.0 * t, -9.3 + 11.3 * t], 1)
    radii = 4.35 + .22 * np.abs(np.sin(t * np.pi * 7))
    v, f, u = tools["tube"](path, radii, 16, 1.0, (0, 1, 0))
    z = v[:, 2] - top[2]
    hw = tools["step"](-4.5, -.5, z)
    nw = (1 - hw) * tools["step"](-8.0, -5.0, z)
    tools["add_mesh"](ref, rig, f'{tools["MODEL"]}_xneck', (v, f, [tuple(cell for _ in q) for q in u]),
                      {"Head1": hw, "Neck1": nw, "Spine4": 1 - hw - nw + 1e-4}, mat)


def write_vmt(tools, name, cut):
    lines = [f'"$basetexture" "{tools["MAT_REL"]}/{name}"', '"$surfaceprop" "flesh"', '"$halflambert" "1"', '"$nocull" "1"']
    if cut:
        lines += ['"$alphatest" "1"', '"$alphatestreference" "0.4"']
    tools["write_new"](tools["MAT_DIR"] / f"{name}.vmt", '"VertexLitGeneric"\n{\n' + "\n".join("    " + x for x in lines) + "\n}\n")


def hide_head(tools, ref, mask, keep, top):
    """Remove the head under a mask that covers all of it, so nothing pokes through."""
    co = np.array([v.co[:] for v in mask.data.vertices])
    near = co[np.hypot(co[:, 0] - top[0], co[:, 1] - top[1]) < 4.5]
    low = (near if len(near) else co)[:, 2].min() + 2.2                  # the neck ends inside the mask
    group, gone = tools["full"]("Head1"), 0
    for ob in [o for o in ref.objects if o not in keep and group in o.vertex_groups]:
        k = ob.vertex_groups[group].index
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        lay = bm.verts.layers.deform.verify()
        before = len(bm.faces)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v[lay].get(k, 0) > .5 and (
            v.co.z > low or v.co.y < top[1] - 4.8)], context="VERTS")
        gone += before - len(bm.faces)
        empty = not bm.faces
        bm.to_mesh(ob.data)
        bm.free()
        if empty:
            bpy.data.objects.remove(ob)
    print(f"  head hidden under the mask: {gone} faces removed")
