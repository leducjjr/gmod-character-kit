"""GMod Character Builder: one button from an MPFB person to a character in Garry's Mod."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import bpy
from . import pieces, share
from bpy.props import BoolProperty, EnumProperty, PointerProperty, StringProperty

HERE = Path(__file__).resolve().parent
HOME = Path.home() / "GModModels"
JOB = {}                        # the build that is running, if any
STATE = {"text": "", "error": "", "log": "", "folder": ""}
ITEMS = {"xmodels_halo": ("Halo", "halo")}       # folder in items/ and in the game: (name on the button, folder in GModModels)


# ------------------------------------------------------------ finding things
def steam_folders():
    roots = [r"C:\Program Files (x86)\Steam"]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            roots.insert(0, winreg.QueryValueEx(k, "SteamPath")[0])
    except (ImportError, OSError):
        pass
    for r in list(roots):
        try:
            text = (Path(r) / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8", errors="ignore")
            roots += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', text)]
        except OSError:
            pass
    return roots


def is_game(path):
    return bool(path) and (Path(path) / "bin" / "studiomdl.exe").exists() and (Path(path) / "garrysmod" / "gameinfo.txt").exists()


def find_game():
    for r in steam_folders():
        p = Path(r) / "steamapps" / "common" / "GarrysMod"
        if is_game(p):
            return str(p)
    return ""


def prefs():
    return bpy.context.preferences.addons[__package__].preferences


def game_folder():
    p = prefs()
    if not is_game(p.game):
        p.game = find_game()
    return p.game


def model_id(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower().replace("'", "").replace('"', "")).strip("_")


def shown_name(context):
    s = context.scene.gmod_builder
    if s.name.strip():
        return s.name.strip()
    stem = Path(bpy.data.filepath).stem.removesuffix("_built")  # "_built" files are records of a finished build
    return stem.replace("_", " ").title() if bpy.data.filepath else ""


def person():
    """The MPFB skeleton in this file, and its clothes."""
    rigs = [o for o in bpy.context.scene.objects if o.type == "ARMATURE" and "upperarm_l" in o.data.bones
            and "ball_l" in o.data.bones and any(c.type == "MESH" for c in o.children)]
    active = bpy.context.object
    while active and active not in rigs:
        active = active.parent
    rig = active or (rigs[0] if len(rigs) == 1 else None)
    names = [c.name.lower() for c in rig.children_recursive if c.type == "MESH" and not c.get("gmod_bone")] if rig else []
    return rig, any("suit" in n for n in names), any("shoe" in n for n in names), len(rigs)


def problems(context):
    s = context.scene.gmod_builder
    rig, suit, shoes, count = person()
    out = []
    if count > 1 and not rig:
        out.append("Click the person you want to build")
    elif not rig:
        out.append("This is a finished copy. Open the file without _built in its name to change or build it"
                   if Path(bpy.data.filepath).stem.endswith("_built") else "Make a person, then click Get person ready")
    elif s.kind == "DRAGON" and not (suit and shoes):
        out.append("A dragon needs a casualsuit and shoes")
    elif s.kind == "ANGEL" and "Angel.wings" not in context.scene.objects:
        out.append("This file has no angel wings")
    elif s.kind == "PERSON" and "Angel.wings" in context.scene.objects:
        out.append("This is an angel: set Make a to Angel")
    elif any(not c.material_slots or not c.material_slots[0].material
             for c in rig.children_recursive if c.type == "MESH" and not c.get("gmod_bone")):
        out.append("Load a skin for the person in MPFB")
    if not model_id(shown_name(context)):
        out.append("Type a name")
    if not hasattr(bpy.types.Scene, "vs"):
        out.append("Turn on Blender Source Tools")
    if not is_game(prefs().game):
        out.append("Garry's Mod not found: set its folder below")
    return out


# ------------------------------------------------------------ settings
class GMB_Settings(bpy.types.PropertyGroup):
    name: StringProperty(name="Name", description="Shown in the game's player model menu. Leave empty to use the file name")
    kind: EnumProperty(name="Make a", items=(("PERSON", "Person", "A normal-size playermodel and ragdoll"),
                                             ("DRAGON", "Dragon", "A double-size ninja dragon with wings and a tail"),
                                             ("ANGEL", "Angel", "A double-size angel with folding wings. The file must have the angel's robe and wings in it")))
    female: BoolProperty(name="Female animations", description="Use the game's female walk and poses")
    face: BoolProperty(name="Posable face", default=True, description="Adds facial movement for the Face Poser tool. A person must be made in MPFB; the dragon has his own set of sliders")
    style: EnumProperty(name="Look", items=(("NORMAL", "Normal", "Use the textures as they are"),
                                            ("DARK", "Dark ink", "Painted black shadows, muted colors and an ink outline")))
    editable: BoolProperty(name="Include the editable file", description="For other modders: adds a copy of your .blend file, without your Windows name and folders")
    where: EnumProperty(name="Attach to", items=[(k, n, "") for k, n in (
        ("HEAD", "Head"), ("CHEST", "Chest and back"), ("HIPS", "Hips"), ("L_HAND", "Left hand"), ("R_HAND", "Right hand"),
        ("L_ARM", "Left upper arm"), ("R_ARM", "Right upper arm"), ("L_FOREARM", "Left forearm"), ("R_FOREARM", "Right forearm"),
        ("L_THIGH", "Left thigh"), ("R_THIGH", "Right thigh"), ("L_SHIN", "Left shin"), ("R_SHIN", "Right shin"))])
    covers: BoolProperty(name="Covers the whole head", description="Leaves out the head, hair and horns underneath, so nothing pokes through")


class GMB_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    author: StringProperty(name="Nickname", default="xmodels", description="Folder name used inside the game: a-z, 0-9 and _")
    game: StringProperty(name="Garry's Mod", subtype="DIR_PATH", description="The GarrysMod folder that contains 'bin' and 'garrysmod'")

    def draw(self, context):
        self.layout.prop(self, "author")
        self.layout.prop(self, "game")


# ------------------------------------------------------------ buttons
class GMB_OT_ready(bpy.types.Operator):
    bl_idname = "gmod_builder.ready"
    bl_label = "Get person ready"
    bl_description = "Adds the Game engine skeleton and picks the right MPFB library settings"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        if not hasattr(context.scene, "MPFB_ADR_standard_rig"):
            self.report({"ERROR"}, "Turn on MPFB first")
            return {"CANCELLED"}
        scene = context.scene
        for key, value in (("skin_type", "GAMEENGINE"), ("clothes_type", "GAMEENGINE"), ("add_subdiv_modifier", False)):
            try:
                setattr(scene, "MPFB_ASLS_" + key, value)
            except (AttributeError, TypeError):
                pass
        rig, *_ = person()
        if rig:
            self.report({"INFO"}, "Settings are ready. This person already has a skeleton")
            return {"FINISHED"}
        body = context.object if context.object and context.object.type == "MESH" else None
        if not body or len(body.data.vertices) < 13000:
            big = [o for o in scene.objects if o.type == "MESH" and len(o.data.vertices) > 13000 and not o.parent]
            body = big[0] if len(big) == 1 else None
        if not body:
            self.report({"ERROR"}, "Create a human in MPFB first, or click its body")
            return {"CANCELLED"}
        for o in context.selected_objects:
            o.select_set(False)
        body.select_set(True)
        context.view_layer.objects.active = body
        scene.MPFB_ADR_standard_rig = "game_engine"
        bpy.ops.mpfb.add_standard_rig()
        body.select_set(True)
        context.view_layer.objects.active = body
        self.report({"INFO"}, "Ready. Now add skin, eyes, hair and clothes from Apply assets")
        return {"FINISHED"}


def loose_pieces(context):
    """Selected meshes that are not the MPFB person or its clothes."""
    rig = person()[0]
    own = set(rig.children_recursive) if rig else set()
    return [o for o in context.selected_objects if o.type == "MESH" and (o not in own or o.get("gmod_bone"))
            and len(o.data.vertices) != 19158]


class GMB_OT_attach(bpy.types.Operator):
    bl_idname = "gmod_builder.attach"
    bl_label = "Attach to character"
    bl_description = "The selected piece moves with this body part and is included in the build"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(loose_pieces(context))

    def execute(self, context):
        s = context.scene.gmod_builder
        done = loose_pieces(context)
        for o in done:
            o["gmod_bone"] = s.where
            o["gmod_hide_head"] = bool(s.covers and s.where == "HEAD")
        self.report({"INFO"}, "Attached: " + ", ".join(o.name for o in done))
        return {"FINISHED"}


class GMB_OT_detach(bpy.types.Operator):
    bl_idname = "gmod_builder.detach"
    bl_label = "Leave out of the build"
    bl_description = "Keeps the piece in Blender but leaves it out of the build"
    bl_options = {"REGISTER", "UNDO"}
    piece: StringProperty()

    def execute(self, context):
        o = bpy.data.objects.get(self.piece)
        for key in ("gmod_bone", "gmod_hide_head"):
            if o and key in o:
                del o[key]
        return {"FINISHED"}


def game_running():
    if os.name != "nt":
        return False
    try:
        out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, creationflags=0x08000000).stdout.lower()
    except OSError:
        return False
    return any(n in out for n in ('"gmod.exe"', '"gmod_win64.exe"', '"hl2.exe"'))


def watch():
    """Follow the hidden build and show its progress."""
    if not JOB:
        return None
    try:
        lines = [x[3:].strip() for x in Path(STATE["log"]).read_text(encoding="utf-8", errors="replace").splitlines() if x.startswith("@@ ")]
        if lines and lines[-1] not in ("Done", "Failed"):
            STATE["text"] = lines[-1] + " ..."
    except OSError:
        pass
    if JOB["proc"].poll() is not None:
        try:
            res = json.loads(Path(JOB["result"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            res = {"ok": False, "error": "Blender closed before finishing. Open the log for details."}
        JOB["file"].close()
        shutil.rmtree(Path(JOB["result"]).parent, ignore_errors=True)
        STATE["text"] = JOB.get("good") or f"{JOB['title']} is in the game!" if res["ok"] else ""
        STATE["warn"] = "  ".join(res.get("warn", []))
        if res.get("folder"):
            bpy.ops.wm.path_open(filepath=res["folder"])
        STATE["error"] = "" if res["ok"] else res["error"]
        STATE["done"] = JOB["title"] if res["ok"] else ""
        JOB.clear()
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                a.tag_redraw()
    return 0.5 if JOB else None


class GMB_OT_build(bpy.types.Operator):
    bl_idname = "gmod_builder.build"
    bl_label = "Build and install"
    bl_description = "Builds, exports, compiles and copies this character into Garry's Mod. Your file is not changed"

    @classmethod
    def poll(cls, context):
        return not JOB and not problems(context)

    def execute(self, context):
        if game_running():
            self.report({"ERROR"}, "Quit Garry's Mod first, then try again")
            return {"CANCELLED"}
        s, p = context.scene.gmod_builder, prefs()
        title = re.sub(r"[^A-Za-z0-9 _.'-]", "", shown_name(context)).replace("'", "").strip() or "Character"
        mid, author = model_id(shown_name(context)), model_id(p.author) or "xmodels"
        root = HOME / mid
        root.mkdir(parents=True, exist_ok=True)
        if not bpy.data.filepath:                               # save new work in its own folder
            target = root / f"{mid}.blend"
            if target.exists():
                self.report({"ERROR"}, f"There is already a character called {mid}. Choose another name, or save this file yourself")
                return {"CANCELLED"}
            bpy.ops.wm.save_as_mainfile(filepath=str(target))
        tmp = Path(tempfile.mkdtemp(prefix="gmod_"))
        copy = tmp / "character.blend"
        rig, *_ = person()
        context.view_layer.objects.active = rig
        bpy.ops.wm.save_as_mainfile(filepath=str(copy), copy=True)
        cfg = {"kind": s.kind, "game": p.game, "result": str(tmp / "result.json"),
               "build": {"AUTHOR": author, "MODEL": mid, "TITLE": title, "FEMALE": s.female, "FACE": s.face, "STYLE": s.style}}
        (tmp / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
        log = root / "build_log.txt"
        f = open(log, "w", encoding="utf-8", errors="replace")
        flags = {"creationflags": 0x08000000} if os.name == "nt" else {}
        proc = subprocess.Popen([bpy.app.binary_path, "--background", str(copy), "--python", str(HERE / "worker.py"), "--",
                                 str(tmp / "config.json")], stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **flags)
        JOB.update(proc=proc, result=cfg["result"], title=title, file=f)
        STATE.update(text="Starting ...", error="", log=str(log), folder=str(root), done="", warn="")
        bpy.app.timers.register(watch, first_interval=0.5)
        return {"FINISHED"}


def same_files(a, b):
    return all((b / f.relative_to(a)).is_file() and (b / f.relative_to(a)).read_bytes() == f.read_bytes() for f in a.rglob("*") if f.is_file())


class GMB_OT_item(bpy.types.Operator):
    bl_idname = "gmod_builder.item"
    bl_label = "Add to the game"
    bl_description = "Copies this item into Garry's Mod, so that any character can wear it"
    item: StringProperty()

    @classmethod
    def poll(cls, context):
        return not JOB and is_game(prefs().game)

    def execute(self, context):
        if self.item not in ITEMS:
            return {"CANCELLED"}
        title, folder = ITEMS[self.item]
        source, target = HERE / "items" / self.item, Path(prefs().game) / "garrysmod" / "addons" / self.item
        if target.is_dir() and same_files(source, target):
            self.report({"INFO"}, f"{title} is already in the game")
            return {"FINISHED"}
        if game_running():
            self.report({"ERROR"}, "Quit Garry's Mod first, then try again")
            return {"CANCELLED"}
        try:
            if target.exists():                                 # keep a copy of the version that is about to be replaced
                n = 1
                while (HOME / folder / f"old_{n}").exists():
                    n += 1
                shutil.copytree(target, HOME / folder / f"old_{n}" / self.item)
            shutil.copytree(source, target, dirs_exist_ok=True)
        except OSError as e:
            self.report({"ERROR"}, f"Could not copy {title}: {e}")
            return {"CANCELLED"}
        self.report({"INFO"}, f"{title} is in the game! Start Garry's Mod to try it")
        return {"FINISHED"}


class GMB_OT_play(bpy.types.Operator):
    bl_idname = "gmod_builder.play"
    bl_label = "Play Garry's Mod"

    def execute(self, context):
        bpy.ops.wm.url_open(url="steam://rungameid/4000")
        return {"FINISHED"}


def finished(context):
    """The character named in the Name box: (id, title, author, its add-on folder), or None if it isn't built yet."""
    mid, author = model_id(shown_name(context)), model_id(prefs().author) or "xmodels"
    addon = HOME / mid / "addon" / f"{author}_{mid}"
    return (mid, shown_name(context), author, addon) if mid and (addon / "models").exists() else None


def start_share(task, good, extra=None):
    """Run share.py in a hidden Blender and follow it like a build."""
    mid, title, author, addon = finished(bpy.context)
    tmp = Path(tempfile.mkdtemp(prefix="gmod_"))
    cfg = {"task": task, "result": str(tmp / "result.json"), "home": str(HOME), "mid": mid, "title": title, "author": author, "addon": str(addon), "game": prefs().game}
    if task == "editable":
        cfg["blend"] = str(tmp / "character.blend")
        cfg["names"] = [Path.home().name, os.environ.get("USERNAME", ""), os.environ.get("COMPUTERNAME", "")]
        bpy.ops.wm.save_as_mainfile(filepath=cfg["blend"], copy=True)
    (tmp / "config.json").write_text(json.dumps({**cfg, **(extra or {})}), encoding="utf-8")
    log = HOME / mid / "share_log.txt"
    f = open(log, "w", encoding="utf-8", errors="replace")
    flags = {"creationflags": 0x08000000} if os.name == "nt" else {}
    proc = subprocess.Popen([bpy.app.binary_path, "--background", "--disable-autoexec", "--python", str(HERE / "share.py"), "--", str(tmp / "config.json")],
                            stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **flags)
    JOB.update(proc=proc, result=cfg["result"], title=title, file=f, good=good)
    STATE.update(text="Starting ...", error="", log=str(log), folder=str(HOME / mid), done="", warn="")
    bpy.app.timers.register(watch, first_interval=0.5)


class GMB_OT_share(bpy.types.Operator):
    bl_idname = "gmod_builder.share"
    bl_label = "Make a zip to share"
    bl_description = "Zips the finished character with instructions and credits"

    @classmethod
    def poll(cls, context):
        return not JOB

    def execute(self, context):
        done = finished(context)
        if not done:
            self.report({"ERROR"}, "Build this character first")
            return {"CANCELLED"}
        mid, title, author, addon = done
        if context.scene.gmod_builder.editable:
            if not person()[0]:
                self.report({"ERROR"}, "Open the editable file first: the one without _built in its name")
                return {"CANCELLED"}
            start_share("editable", f"Saved {mid}_editable.zip")
            return {"FINISHED"}
        rows = share.asset_rows(HOME, mid)
        share.make_zip(HOME / "share" / f"{mid}.zip", addon, mid, title, author, rows)
        bpy.ops.wm.path_open(filepath=str(HOME / "share"))
        check = share.unknown_licenses(rows)
        if check:
            self.report({"WARNING"}, "Look up the license before sharing: " + ", ".join(check))
        else:
            self.report({"INFO"}, f"Saved {mid}.zip")
        return {"FINISHED"}


class GMB_OT_workshop(bpy.types.Operator):
    bl_idname = "gmod_builder.workshop"
    bl_label = "Get ready for Workshop"
    bl_description = "Makes the picture and the files for the Steam Workshop. It does not upload anything"

    @classmethod
    def poll(cls, context):
        return not JOB and is_game(prefs().game)

    def execute(self, context):
        if not finished(context):
            self.report({"ERROR"}, "Build this character first")
            return {"CANCELLED"}
        start_share("workshop", "Ready! Open HOW TO UPLOAD.txt in the new window")
        return {"FINISHED"}


class GMB_OT_log(bpy.types.Operator):
    bl_idname = "gmod_builder.log"
    bl_label = "Open the log"

    def execute(self, context):
        bpy.ops.wm.path_open(filepath=STATE["log"])
        return {"FINISHED"}


# ------------------------------------------------------------ panel
def wrapped(layout, text, icon="NONE", width=34):
    line, first = "", True
    for word in text.split() + [None]:
        if word is None or len(line) + len(word) > width:
            layout.label(text=line.strip(), icon=icon if first else "BLANK1")
            line, first = "", False
        if word:
            line += word + " "


class GMB_PT_panel(bpy.types.Panel):
    bl_label = "GMod Character Builder"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "GMod"

    def draw(self, context):
        layout, s = self.layout, context.scene.gmod_builder
        box = layout.box()
        box.label(text="1. Make a person in the MPFB tab")
        box.operator("gmod_builder.ready", icon="ARMATURE_DATA")
        box.label(text="Then add skin, eyes and clothes")
        box = layout.box()
        box.label(text="2. Choose what to build")
        box.prop(s, "name")
        if not s.name.strip() and shown_name(context):
            box.label(text=f"Will be called: {shown_name(context)}")
        box.prop(s, "kind", expand=False)
        if s.kind != "DRAGON":
            box.prop(s, "style")
        box.prop(s, "face")
        if s.kind != "DRAGON":
            box.prop(s, "female")
        box = layout.box()
        box.label(text="Extra pieces (optional)")
        box.prop(s, "where")
        if s.where == "HEAD":
            box.prop(s, "covers")
        box.operator("gmod_builder.attach", icon="LINKED")
        names = {i.identifier: i.name for i in s.bl_rna.properties["where"].enum_items}
        for o in pieces.find():
            row = box.row()
            row.label(text=f"{o.name}: {names[o['gmod_bone']]}", icon="CHECKMARK")
            row.operator("gmod_builder.detach", text="", icon="X").piece = o.name
        box = layout.box()
        box.label(text="3. Put it in the game")
        for p in problems(context) if not JOB else []:
            wrapped(box, p, "ERROR")
        row = box.row()
        row.scale_y = 1.6
        row.operator("gmod_builder.build", icon="PLAY")
        if STATE["text"]:
            wrapped(box, STATE["text"], "TIME" if JOB else "CHECKMARK")
        if STATE["error"]:
            wrapped(box, STATE["error"], "CANCEL")
        if STATE.get("warn") and not JOB:
            wrapped(box, STATE["warn"], "ERROR")
        if STATE["log"] and not JOB:
            box.operator("gmod_builder.log", icon="TEXT")
        layout.operator("gmod_builder.play", icon="GHOST_ENABLED")
        layout.operator("gmod_builder.share", icon="PACKAGE")
        layout.prop(s, "editable")
        layout.operator("gmod_builder.workshop", icon="WORLD")
        box = layout.box()
        box.label(text="Items any character can wear")
        for item, (title, _) in ITEMS.items():
            box.operator("gmod_builder.item", text=f"Add {title} to the game", icon="ADD").item = item
        if not is_game(prefs().game):
            layout.prop(prefs(), "game")


CLASSES = (GMB_Settings, GMB_Preferences, GMB_OT_ready, GMB_OT_attach, GMB_OT_detach, GMB_OT_build, GMB_OT_item, GMB_OT_play, GMB_OT_share, GMB_OT_workshop, GMB_OT_log, GMB_PT_panel)


def look_for_game():
    game_folder()
    return None


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.gmod_builder = PointerProperty(type=GMB_Settings)
    bpy.app.timers.register(look_for_game, first_interval=0.2)


def unregister():
    del bpy.types.Scene.gmod_builder
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
