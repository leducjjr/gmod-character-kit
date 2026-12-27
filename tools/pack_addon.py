"""Make the installable add-on zip. Run: python tools/pack_addon.py [output folder, default dist]"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "addon" / "gmod_character_builder"
out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"
out.mkdir(parents=True, exist_ok=True)
target = out / "gmod_character_builder.zip"
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(SOURCE.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            z.write(f, f.relative_to(SOURCE).as_posix())        # Blender wants the files at the top of the zip
print(target)

# Items that friends can use without Blender: one zip each, ready for the addons folder
for item in sorted((SOURCE / "items").iterdir()):
    target = out / f"{item.name}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(item.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(SOURCE / "items").as_posix())
        z.write(ROOT / "docs" / "items" / f"{item.name}.txt", "HOW TO INSTALL.txt")
    print(target)
