"""Sharing: the zip for friends, a cleaned .blend for modders, and the files for the Steam Workshop.

The add-on uses make_zip() directly. The other two jobs run in a second, hidden Blender, on copies:
    blender --background --disable-autoexec --python share.py -- config.json
Nothing in the open file or the character's own folder is changed.
"""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import traceback
import zipfile
from pathlib import Path

HOW_TO = """{title} - a character for Garry's Mod

INSTALL
1. Quit Garry's Mod.
2. In Steam, right-click Garry's Mod > Manage > Browse local files.
3. Open the "garrysmod" folder, then "addons".
4. Drag the "{addon}" folder from this zip into "addons".

PLAY
1. Start a Sandbox game, hold C and click Player Model.
2. Pick {title} under "{author}".
3. Press ` to open the console, type kill and press Enter. Close it and left-click to respawn.

SPAWN AS A RAGDOLL
Hold Q. On the left, open "Addon Spawnlists" and click "{author}", then click {title}.
Or type this in the console: gm_spawn models/{author}/{ragdoll}.mdl

In multiplayer, everyone needs to install it to see it.
"""

EDIT = """
CHANGE THE CHARACTER
"{mid}.blend" is the editable file. You need Blender and the GMod Character Kit:
https://github.com/leducjjr/gmod-character-kit
1. Make a folder named "{mid}" in your GModModels folder and put {mid}.blend in it.
2. Open it in Blender. If Blender asks whether to run scripts in the file, choose no, unless you trust the person who sent it.
3. To keep both versions, type a new name in the Name box of the GMod tab.
4. Click Build and install.
"""

UPLOAD = """{title} - ready for the Steam Workshop

Workshop pages show the name and picture of the Steam account that uploads them. Use an account you are happy to show.

FIRST TIME
1. Look at icon.jpg. Want a picture from the game instead? Save it over icon.jpg.
   It must be a JPG of exactly 512 x 512 pixels.
2. Open Steam and sign in.
3. Double-click "UPLOAD TO STEAM.cmd" and press Enter when it asks for a number.
4. If Steam shows a Workshop agreement, read it. Uploading only works after the account owner accepts it.
5. In Steam, open your profile > Workshop Items > Garry's Mod, and open the new page.
6. Copy the text from DESCRIPTION.txt into the description. Add pictures from the game.
7. The page may be hidden at first. When you are happy with it, change its visibility to Public.
8. Write down the number at the end of the page's address (after id=). You need it for updates.

UPDATING IT LATER
1. Build the character again, then click "Get ready for Workshop" again.
2. Double-click "UPLOAD TO STEAM.cmd" and type the number of the page. Without the number you would get a second page.
The icon stays the same until you delete icon.jpg and get ready again.
"""

CMD = r"""@echo off
setlocal
title Upload to the Steam Workshop
set "TOOL=@TOOL@"
cd /d "%~dp0"
if not exist "%TOOL%" (echo Garry's Mod's upload tool was not found. Click "Get ready for Workshop" in Blender again. & pause & exit /b 1)
echo Steam must be open and signed in.
echo.
echo First upload: just press Enter.
echo Update: type the number of the Workshop page, then press Enter.
set "ID="
set /p "ID=Number: "
if defined ID goto update
"%TOOL%" create -addon "%~dp0@MID@.gma" -icon "%~dp0icon.jpg"
goto end
:update
"%TOOL%" update -addon "%~dp0@MID@.gma" -id "%ID%" -changes "New version"
"%TOOL%" update -icon "%~dp0icon.jpg" -id "%ID%"
:end
echo.
echo Read the lines above. If there is an error, send a picture of this window when you ask for help.
pause
"""


# ------------------------------------------------------------ shared by all three
def asset_rows(home, mid):
    path = Path(home) / "ASSETS.csv"
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return [(r + [""] * 6)[:6] for r in csv.reader(f) if r and r[0] == mid]


def unknown_licenses(rows):
    return [r[1] for r in rows if "CHECK" in r[3]]


def credits(rows):
    return "Made with MPFB / MakeHuman.\n\n" + "\n".join(f"{r[1]}: {r[3]}" + (f" ({r[5]})" if r[5] else "") for r in rows)


def make_zip(target, addon, mid, title, author, rows, blend=None):
    big = (addon / "models" / author / f"{mid}_big.mdl").exists()
    text = HOW_TO.format(title=title, addon=addon.name, author=author, ragdoll=mid + ("_big" if big else ""))
    if blend:
        text += EDIT.format(mid=mid)
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(addon.rglob("*")):
            if f.is_file():
                z.write(f, Path(addon.name) / f.relative_to(addon))
        if blend:
            z.write(blend, f"{mid}.blend")
        z.writestr("HOW TO INSTALL.txt", text.replace("\n", "\r\n"))
        z.writestr("CREDITS.txt", credits(rows).replace("\n", "\r\n"))
    os.replace(part, target)


# ------------------------------------------------------------ a .blend without personal details
# The slash before it matters: "trousers/name.png" is not a user folder
USER_FOLDER = re.compile(rb"((?<=[\\/])(?:users|home)[\\/]+)([^\\/\x00-\x1f:*?\"<>|]{1,64})(?=[\\/\x00])", re.I)


def without_user_names(data):
    """C:\\Users\\Someone becomes C:\\Users\\xxxxxxx. The length must stay the same, or Blender can't read the file."""
    return USER_FOLDER.sub(lambda m: m[1] + b"x" * len(m[2]), data)


def clean_blend(source, target, tmp, names):
    """Save a copy of a .blend with its pictures inside and its folders forgotten. Returns warnings."""
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)     # the window layout remembers folders too
    warn, lost = [], []
    if len(bpy.data.libraries):
        raise RuntimeError("This file uses objects from another .blend file. In Blender, use Object > Relations > Make Local > All first.")
    for img in bpy.data.images:
        if img.source not in {"FILE", "SEQUENCE", "MOVIE", "TILED"} or not img.filepath:
            continue
        path = img.filepath.replace("\\", "/")
        if not img.packed_file:
            try:
                img.pack()
            except RuntimeError:
                pass
            if not img.packed_file and img.users:
                lost.append(img.name)
        # The builder recognises MPFB items by the end of their path, so keep that part
        new = "C:/shared/mpfb/data/" + path.split("/mpfb/data/")[1] if "/mpfb/data/" in path else "C:/shared/" + path.rsplit("/", 1)[-1]
        img.filepath_raw = new
        for p in img.packed_files:
            p.filepath = new
    for font in bpy.data.fonts:
        if font.filepath not in ("", "<builtin>"):
            if not font.packed_file:
                font.pack()
            font.filepath = "C:/shared/" + font.filepath.replace("\\", "/").rsplit("/", 1)[-1]
    for group in ("texts", "sounds", "movieclips", "volumes", "cache_files"):
        for item in getattr(bpy.data, group, []):
            if getattr(item, "filepath", ""):
                try:
                    item.filepath = "//" + item.filepath.replace("\\", "/").rsplit("/", 1)[-1]
                except (AttributeError, RuntimeError):
                    pass
    for scene in bpy.data.scenes:
        scene.render.filepath = "//"
        for key in ("export_path", "engine_path", "game_path"):
            if hasattr(scene, "vs") and getattr(scene.vs, key, ""):
                try:
                    setattr(scene.vs, key, "")
                except (AttributeError, TypeError):
                    pass
    if lost:
        warn.append("Pictures not found, so they are missing from the copy: " + ", ".join(lost))
    before = sorted(o.name for o in bpy.data.objects)
    raw = Path(tmp) / "raw.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(raw), copy=True, compress=False, relative_remap=False)
    data = without_user_names(raw.read_bytes())
    Path(target).write_bytes(data)
    low = data.lower()
    for name in sorted({n for n in names if n and len(n) > 3}):
        spots = [data[max(0, m.start() - 12):m.end() + 12] for m in re.finditer(rb"(?<![a-z0-9])" + re.escape(name.lower().encode()) + rb"(?![a-z0-9])", low)]
        if spots:
            shown = re.sub(r"[^ -~]+", " ", spots[0].decode("latin-1")).strip()
            warn.append(f'Your Windows name or PC name is still in the file, near "{shown}". Rename that object or picture if it is personal')
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False, use_scripts=False)     # can it still be opened?
    if sorted(o.name for o in bpy.data.objects) != before:
        raise RuntimeError("The cleaned copy did not open properly, so no zip was made.")
    return warn


# ------------------------------------------------------------ Steam Workshop
def without_notes(data):
    """A JPEG without its hidden notes. Blender writes the full path of the .blend file into every picture it renders."""
    if data[:2] != b"\xff\xd8":
        raise RuntimeError("icon.jpg is not a JPG picture.")
    out, i = bytearray(data[:2]), 2
    while i + 4 <= len(data) and data[i] == 0xFF and data[i + 1] != 0xDA:
        size = 2 + int.from_bytes(data[i + 2:i + 4], "big")
        if data[i + 1] not in (0xFE, 0xE1, 0xED):               # comment, Exif, Photoshop notes
            out += data[i:i + size]
        i += size
    return bytes(out + data[i:])


def draw_icon(built, target):
    """A 512 x 512 picture of the head and shoulders, from the record of the last build."""
    import bpy
    import math
    from mathutils import Vector
    bpy.ops.wm.open_mainfile(filepath=str(built), load_ui=False, use_scripts=False)
    scene = next(s for s in bpy.data.scenes if s.name.startswith("GMod "))
    if bpy.context.window:
        bpy.context.window.scene = scene
    spare = {o.name for c in scene.collection.children if c.name.endswith("_hooddown") for o in c.objects if o}
    objects = [o for o in scene.collection.all_objects if o]
    for ob in objects:                     # no ragdoll shapes, and no ink shell: it is only see-through in the game
        ob.hide_render = ob.type != "MESH" or ob.name in spare or ob.name.endswith("_phys") or "_ink" in ob.name
    rig = next(o for o in objects if o.type == "ARMATURE")
    head = rig.matrix_world @ rig.data.bones["ValveBiped.Bip01_Head1"].head_local
    foot = min((rig.matrix_world @ b.head_local).z for b in rig.data.bones)
    tall = head.z - foot
    size = 0.7 * tall                                           # how much of the character fits in the picture
    top = max((p.z for o in objects if not o.hide_render for p in (o.matrix_world @ v.co for v in o.data.vertices)
               if math.hypot(p.x - head.x, p.y - head.y) < 0.16 * tall), default=head.z)
    aim = Vector((head.x, head.y, top - 0.41 * size))
    cam = bpy.data.objects.new("icon_camera", bpy.data.cameras.new("icon_camera"))
    scene.collection.objects.link(cam)
    cam.data.lens = 85
    front = Vector(FRONT)
    side = front.cross(Vector((0, 0, 1)))
    direction = (front + side * 0.35 + Vector((0, 0, 0.05))).normalized()
    cam.location = aim + direction * (size * 85 / 36)
    cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = 5000
    scene.camera = cam
    for name, way, power, angle in (("key", front + side * 0.9 + Vector((0, 0, 1.0)), 3.2, 12), ("fill", front - side * 1.2 + Vector((0, 0, 0.3)), 1.1, 40),
                                    ("rim", -front - side * 0.6 + Vector((0, 0, 0.9)), 2.5, 10)):
        sun = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        sun.data.energy, sun.data.angle = power, math.radians(angle)
        sun.rotation_euler = way.to_track_quat("Z", "Y").to_euler()
        scene.collection.objects.link(sun)
    world = scene.world = bpy.data.worlds.new("icon_world")
    if not world.node_tree:
        world.use_nodes = True
    back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    back.inputs["Color"].default_value = (0.10, 0.13, 0.18, 1)
    r = scene.render
    r.engine = "CYCLES"                                         # works without a graphics card
    scene.cycles.device, scene.cycles.samples = "CPU", 48
    try:
        scene.cycles.use_denoising = True
    except (AttributeError, TypeError):
        pass
    scene.view_settings.view_transform = "Standard"
    r.resolution_x = r.resolution_y = 512
    r.resolution_percentage = 100
    r.image_settings.file_format = "JPEG"
    r.image_settings.quality = 90
    r.filepath = str(target)
    r.use_file_extension = False
    for key in dir(r):                                          # leave the file name, date and so on out of the picture
        if key.startswith("use_stamp"):
            setattr(r, key, False)
    bpy.ops.render.render(write_still=True, scene=scene.name)


FRONT = (0, -1, 0)


def workshop(cfg, tmp):
    mid, title, author, home = cfg["mid"], cfg["title"], cfg["author"], Path(cfg["home"])
    addon, out = Path(cfg["addon"]), home / "workshop" / mid
    rows = asset_rows(home, mid)
    if unknown_licenses(rows):
        raise RuntimeError("The license is not known for: " + ", ".join(unknown_licenses(rows)) + ". Look it up, change CHECK in ASSETS.csv, then try again.")
    out.mkdir(parents=True, exist_ok=True)
    icon = out / "icon.jpg"
    if not icon.exists():                                       # it may be a picture that the person chose
        stage("Making the picture")
        built = home / mid / f"{mid}_built.blend"
        if not built.exists():
            raise RuntimeError("Build this character first.")
        draw_icon(built, Path(tmp) / "icon.jpg")
        icon.write_bytes(without_notes((Path(tmp) / "icon.jpg").read_bytes()))
    elif b"Blender:File:" in icon.read_bytes():                 # made by test version 1.10.0
        icon.write_bytes(without_notes(icon.read_bytes()))
    stage("Packing for the Workshop")
    folder = Path(tmp) / addon.name
    shutil.copytree(addon, folder)
    for f in list(folder.rglob("*.sw.vtx")):
        f.unlink()                                              # our own temporary copy; the Workshop refuses these
    (folder / "addon.json").write_text(json.dumps({"title": title, "type": "model", "tags": ["fun", "roleplay"], "ignore": []}, indent=4), encoding="utf-8")
    made = Path(tmp) / f"{mid}.gma"
    tools = Path(cfg["game"]) / "bin"
    flags = {"creationflags": 0x08000000} if os.name == "nt" else {}
    run = subprocess.run([*(cfg.get("gmad") or [str(tools / "gmad.exe")]), "create", "-folder", str(folder), "-out", str(made)],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600, **flags)
    log = run.stdout.decode("utf-8", "replace")
    print(log, flush=True)
    if not made.exists() or not made.stat().st_size:
        raise RuntimeError("Garry's Mod's packing tool stopped. Open the log for details.")
    shutil.copyfile(made, out / f"{mid}.gma")

    def write(name, text):
        (out / name).write_bytes(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
    write("HOW TO UPLOAD.txt", UPLOAD.format(title=title))
    what = [f"{title} for Garry's Mod: a playermodel and a ragdoll.", "",
            f'Play: hold C, click Player Model and pick {title}. Then type kill in the console and respawn.',
            f'Spawn: hold Q and look under "{author}" in Addon Spawnlists.', "",
            "Made in Blender with the GMod Character Kit: https://github.com/leducjjr/gmod-character-kit", "", credits(rows)]
    if not (out / "DESCRIPTION.txt").exists():                  # it may have been edited
        write("DESCRIPTION.txt", "\n".join(what))
    write("UPLOAD TO STEAM.cmd", CMD.replace("@TOOL@", str(tools / "gmpublish.exe")).replace("@MID@", mid))
    return out, []


def editable(cfg, tmp):
    home, mid = Path(cfg["home"]), cfg["mid"]
    stage("Cleaning a copy of the editable file")
    clean = Path(tmp) / "clean.blend"
    warn = clean_blend(cfg["blend"], clean, tmp, cfg["names"])
    stage("Packing the zip")
    rows = asset_rows(home, mid)
    make_zip(home / "share" / f"{mid}_editable.zip", Path(cfg["addon"]), mid, cfg["title"], cfg["author"], rows, clean)
    if unknown_licenses(rows):
        warn.append("Look up the license before sharing: " + ", ".join(unknown_licenses(rows)))
    return home / "share", warn


def stage(text):
    print("@@ " + text, flush=True)


def main():
    cfg = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    out = Path(cfg["result"])
    try:
        folder, warn = {"editable": editable, "workshop": workshop}[cfg["task"]](cfg, out.parent)
        out.write_text(json.dumps({"ok": True, "folder": str(folder), "warn": warn}), encoding="utf-8")
        stage("Done")
    except BaseException as e:
        traceback.print_exc()
        out.write_text(json.dumps({"ok": False, "error": str(e) or type(e).__name__}), encoding="utf-8")
        stage("Failed")


if __name__ == "__main__":
    main()
