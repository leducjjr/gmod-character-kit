"""Build a character without Garry's Mod, to catch mistakes before a real test in the game.

Needs:  pip install bpy numpy      (a Python that matches your Blender version)
Run:    python tests/test_build.py character.blend [--style DARK] [--dragon | --angel] [--no-face]
Everything is written to a temporary home folder, so your own GModModels folder is not touched.
"""
import argparse
import json
import os
import re
import runpy
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("blend", type=Path)
ap.add_argument("--style", choices=("NORMAL", "DARK"), default="NORMAL")
ap.add_argument("--dragon", action="store_true")
ap.add_argument("--angel", action="store_true", help="for angelfoyer.blend and files made from it")
ap.add_argument("--no-face", action="store_true", help="turn Posable face off")
opt = ap.parse_args()
blend = opt.blend.resolve()

work = Path(tempfile.mkdtemp(prefix="gmod_test_"))
with zipfile.ZipFile(ROOT / "setup" / "blender_source_tools_3.4.3.zip") as z:
    z.extractall(work / "addons")
sys.path.insert(0, str(work / "addons"))
game = work / "GarrysMod"
(game / "garrysmod" / "addons").mkdir(parents=True)

import bpy  # noqa: E402

bpy.utils.user_resource("EXTENSIONS")                          # settle Blender's own folders first
os.environ["HOME"] = os.environ["USERPROFILE"] = str(work)      # the builder writes to ~/GModModels
bpy.ops.preferences.addon_enable(module="io_scene_valvesource")
bpy.ops.wm.open_mainfile(filepath=str(blend))
cfg = {"kind": "DRAGON" if opt.dragon else "ANGEL" if opt.angel else "PERSON", "game": str(game), "result": str(work / "result.json"),
       "compiler": [sys.executable, str(ROOT / "tests" / "fake_studiomdl.py")],
       "build": {"AUTHOR": "test", "MODEL": "test_character", "TITLE": "Test", "FEMALE": opt.angel, "FACE": not opt.no_face, "STYLE": opt.style}}
(work / "config.json").write_text(json.dumps(cfg))
sys.argv = ["blender", "--", str(work / "config.json")]
runpy.run_path(str(ROOT / "addon" / "gmod_character_builder" / "worker.py"), run_name="__main__")

result = json.loads((work / "result.json").read_text())
problems = [] if result["ok"] else [result["error"]]
source = work / "GModModels" / "test_character" / "source"
recipe = source / "test_character.qc"
if recipe.exists():
    has_face = "$model \"face\"" in recipe.read_text()
    print("Face sliders: " + ("yes" if has_face else "NO. Install MPFB for this Blender to test faces"))
    asked = re.findall(r'flex "(\w+)" frame (\d+)', recipe.read_text())
    if asked:                                                   # slider names must match the exported frames
        made = re.findall(r"^time (\d+) # (\w+)", (source / "test_character_face.vta").read_text().split("vertexanimation")[1], re.M)
        if [(n, f) for f, n in made if f != "0"] != asked:
            problems.append("Face sliders in the recipe do not match the exported frames")
        shown, ran = set(re.findall(r'flexcontroller \w+ range 0 1 "(\w+)"', recipe.read_text())), {n for n, _ in asked}
        if shown != ran:
            problems.append(f"Sliders and movements differ: {sorted(shown ^ ran)}")
    for scene in bpy.data.scenes:
        for ob in scene.collection.all_objects:
            keys = getattr(ob.data, "shape_keys", None)
            if ob.name.startswith("test_character") and keys and any(k.value for k in keys.key_blocks[1:]):
                problems.append(f"{ob.name}: a face slider is not at rest")
print(f"\nFiles: {work}")
print("PASSED (stand-in compiler; still test it in the game)" if not problems else "FAILED: " + "; ".join(problems))
sys.exit(bool(problems))
