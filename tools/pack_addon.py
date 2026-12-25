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
    for f in sorted(SOURCE.iterdir()):
        if f.suffix in (".py", ".toml"):
            z.write(f, f.name)                                  # Blender wants the files at the top of the zip
print(target)
