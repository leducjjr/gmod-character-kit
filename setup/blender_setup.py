"""Runs inside a hidden Blender, started by Install-GModKit.ps1. Installs the parts that live inside Blender.

It skips anything that is already installed, never deletes anything, and never replaces a newer version.
Usage: blender --background --python-exit-code 1 --python blender_setup.py -- <kit setup folder> [asset pack zip ...]
Each result is one line:  RESULT|<name>|<OK, SKIP or FAIL>|<details>
"""
import shutil
import sys
import tomllib
import traceback
import zipfile
from pathlib import Path

import addon_utils
import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:]
KIT, PACKS = Path(ARGS[0]), [Path(p) for p in ARGS[1:]]
BUILDER = "gmod_character_builder"
failed = []


def say(name, state, note=""):
    print(f"RESULT|{name}|{state}|{note}", flush=True)
    if state == "FAIL":
        failed.append(name)


def step(name, work):
    try:
        say(name, *work())
    except Exception as e:                                      # one failure must not stop the other steps
        traceback.print_exc()
        say(name, "FAIL", str(e).replace("\n", " ")[:200])


def installed(ending):
    """The add-on whose module name is, or ends with, this name."""
    return next((m for m in addon_utils.modules(refresh=True)
                 if m.__name__ == ending or m.__name__.endswith("." + ending)), None)


def numbers(version):
    return tuple(int(x) for x in str(version).strip("()").replace(",", ".").replace(" ", "").split(".") if x.isdigit())


def turn_on(module):
    if module not in bpy.context.preferences.addons:
        bpy.ops.preferences.addon_enable(module=module)
    if module not in bpy.context.preferences.addons:
        raise RuntimeError("Blender would not turn it on")


def source_tools():
    found = installed("io_scene_valvesource")
    if found:
        turn_on(found.__name__)
        return "SKIP", "already installed, version " + ".".join(map(str, found.bl_info["version"]))
    zips = sorted(KIT.glob("blender_source_tools*.zip"))
    if not zips:
        raise RuntimeError("blender_source_tools zip is missing from the setup folder")
    bpy.ops.preferences.addon_install(filepath=str(zips[-1]), overwrite=False)
    turn_on("io_scene_valvesource")
    return "OK", zips[-1].name


def builder():
    package = KIT / f"{BUILDER}.zip"
    with zipfile.ZipFile(package) as z:
        new = tomllib.loads(z.read("blender_manifest.toml").decode())["version"]
    found = installed(BUILDER)
    if found:
        old = found.bl_info["version"]
        if numbers(old) >= numbers(new):
            turn_on(found.__name__)
            return "SKIP", f"already installed, version {'.'.join(map(str, numbers(old)))}"
    bpy.ops.extensions.package_install_files(filepath=str(package), repo="user_default", enable_on_install=True)
    turn_on(f"bl_ext.user_default.{BUILDER}")
    return "OK", f"version {new}"


def mpfb():
    found = installed("mpfb")
    if not found:
        return "FAIL", "not installed; get it from Edit > Preferences > Get Extensions"
    turn_on(found.__name__)
    return "OK", "version " + ".".join(map(str, numbers(found.bl_info["version"])))


def unpack(path, home):
    """Copy a pack into the MPFB library. Files that are already there stay as they are.

    We do this ourselves because MPFB's own function for it differs between versions.
    """
    added, inside = 0, home.resolve()
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        names.sort(key=lambda n: n.startswith("packs/"))         # the list goes last: it marks the pack as complete
        for name in names:
            target = (home / name).resolve()
            if inside not in target.parents:
                raise RuntimeError(f"unsafe file name in the zip: {name}")
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".part")
            with z.open(name) as source, open(part, "wb") as out:
                shutil.copyfileobj(source, out)
            part.rename(target)
            added += 1
    return added


def pack(path):
    def work():
        if not path.exists():
            raise RuntimeError("file not found")
        from importlib import import_module
        if not installed("mpfb"):
            raise RuntimeError("needs MPFB, which is not installed yet")
        base = installed("mpfb").__name__
        place = import_module(base + ".services.locationservice").LocationService
        home = Path(place.get_user_data())
        with zipfile.ZipFile(path) as z:
            lists = [n for n in z.namelist() if n.startswith("packs/") and n.endswith(".json")]
        if not lists:
            raise RuntimeError("this is not a MakeHuman asset pack")
        if all((home / n).exists() for n in lists):
            return "SKIP", "already in the MPFB library"
        return "OK", f"added {unpack(path, home)} files to the MPFB library"
    return work


step("Blender Source Tools", source_tools)
step("MPFB", mpfb)
step("GMod Character Builder", builder)
bpy.ops.wm.save_userpref()
for p in PACKS:
    step(p.stem, pack(p))
sys.exit(1 if failed else 0)
