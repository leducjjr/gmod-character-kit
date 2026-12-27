"""Runs in a second, hidden Blender: build, export, compile, install.
The character you have open is never touched; this works on a temporary copy of it."""
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

import bpy

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dragon_face  # noqa: E402
import face  # noqa: E402
import pieces  # noqa: E402
import style  # noqa: E402
MODEL_FILES = (".mdl", ".vvd", ".phy", ".dx80.vtx", ".dx90.vtx", ".sw.vtx", ".ani")


MENU = r'''-- Lists every "@A@" model in the spawn menu (Q). The same file comes with each character
hook.Add( "PopulatePropMenu", "@A@_spawnlist", function()
    local files = file.Find( "models/@A@/*.mdl", "GAME" ) or {}
    local have = {}
    for _, f in ipairs( files ) do have[ string.lower( f ) ] = true end
    local list = {}
    for name in SortedPairs( have ) do
        -- A dragon has a small model for playing and a full-size one for spawning: show the full-size one
        if not have[ string.Replace( name, ".mdl", "_big.mdl" ) ] then
            table.insert( list, { type = "model", model = "models/@A@/" .. name } )
        end
    end
    if #list > 0 then spawnmenu.AddPropCategory( "@A@_models", "@A@", list, "icon16/user.png" ) end
end )
'''


def stage(text):
    print("@@ " + text, flush=True)


def clear_old_scenes():
    """Drop scenes made by an earlier build. Only affects the temporary copy."""
    for scene in [s for s in bpy.data.scenes if s.name.startswith("GMod ")]:
        if len(bpy.data.scenes) == 1:
            break
        for ob in list(scene.collection.all_objects):
            bpy.data.objects.remove(ob)
        for coll in list(scene.collection.children_recursive):
            bpy.data.collections.remove(coll)
        bpy.data.scenes.remove(scene)
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)


def write_shapes_once():
    """Blender Source Tools writes the same face file again for every moving object. Once is enough."""
    from io_scene_valvesource import export_smd
    kind = next((c for c in vars(export_smd).values() if isinstance(c, type) and "writeSMD" in vars(c)), None)
    if kind is None:
        return
    original, done = kind.writeSMD, set()

    def write(self, id, bake_results, name, filepath, filetype="smd"):
        if filetype == "vta":
            if (filepath, name) in done:
                return 0
            done.add((filepath, name))
        return original(self, id, bake_results, name, filepath, filetype=filetype)
    kind.writeSMD = write


def export(scene):
    if bpy.context.window:
        bpy.context.window.scene = scene
    from io_scene_valvesource.utils import State
    State.update_scene(scene)
    write_shapes_once()
    if len(scene.vs.export_list) < 2:
        raise RuntimeError("Blender Source Tools found nothing to export.")
    if bpy.ops.export_scene.smd(export_scene=True) != {"FINISHED"}:
        raise RuntimeError("Blender Source Tools could not export the model.")


def compile_all(cfg, source, addon):
    game = Path(cfg["game"]) / "garrysmod"
    tool = Path(cfg["game"]) / "bin" / "studiomdl.exe"
    flags = {"creationflags": 0x08000000} if os.name == "nt" else {}            # no extra window
    for qc in sorted(source.glob("*.qc")):
        stage(f"Compiling {qc.stem}")
        cmd = cfg.get("compiler") or [str(tool)]
        run = subprocess.run([*cmd, "-game", str(game), "-nop4", qc.name], cwd=source, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900, **flags)
        log = run.stdout.decode("utf-8", "replace")
        print(log, flush=True)
        name = re.search(r'\$modelname\s+"([^"]+)\.mdl"', qc.read_text())[1]
        made = [game / "models" / (name + e) for e in MODEL_FILES]
        made = [f for f in made if f.exists()]
        errors = [x.strip() for x in log.splitlines() if x.strip().upper().startswith("ERROR")]
        if errors or not any(f.suffix == ".mdl" for f in made):
            raise RuntimeError("The compiler stopped: " + (errors[0] if errors else "no model was made."))
        dest = addon / "models" / Path(name).parent
        dest.mkdir(parents=True, exist_ok=True)
        for f in made:
            shutil.move(str(f), str(dest / f.name))


def main():
    cfg = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    out = Path(cfg["result"])
    try:
        if not hasattr(bpy.types.Scene, "vs"):
            bpy.ops.preferences.addon_enable(module="io_scene_valvesource")
        clear_old_scenes()
        stage("Building the character")
        kind = {"PERSON": "make_person.py", "DRAGON": "make_dragon.py", "ANGEL": "make_angel.py"}[cfg["kind"]]
        space = runpy.run_path(str(HERE / kind), init_globals={"CFG": cfg["build"], "PIECES": pieces, "FACE": face, "DRAGON_FACE": dragon_face, "STYLE": style, "HERE_DIR": str(HERE)})
        root, addon = space["ROOT"], space["ADDON"]
        stage("Exporting")
        export(bpy.data.scenes[space["SCENE"]])
        if "after_export" in space:
            space["after_export"]()
        made = root / f'{cfg["build"]["MODEL"]}_built.blend'
        if made.exists():                                       # keep the earlier one with its files
            olds = sorted(root.glob("old_*"), key=lambda p: p.stat().st_mtime)
            if olds and not (olds[-1] / made.name).exists():
                made.rename(olds[-1] / made.name)
        if not made.exists():
            bpy.ops.wm.save_as_mainfile(filepath=str(made), copy=True)
        compile_all(cfg, space["SOURCE"], addon)
        author = cfg["build"]["AUTHOR"]
        menu = addon / "lua" / "autorun" / "client" / f"{author}_spawnmenu.lua"
        menu.parent.mkdir(parents=True, exist_ok=True)
        menu.write_text(MENU.replace("@A@", author), encoding="ascii")
        stage("Installing in Garry's Mod")
        shutil.copytree(addon, Path(cfg["game"]) / "garrysmod" / "addons" / addon.name, dirs_exist_ok=True)
        out.write_text(json.dumps({"ok": True, "addon": str(addon)}), encoding="utf-8")
        stage("Done")
    except BaseException as e:
        traceback.print_exc()
        out.write_text(json.dumps({"ok": False, "error": str(e) or type(e).__name__}), encoding="utf-8")
        stage("Failed")


main()
