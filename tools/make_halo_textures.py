"""Glow textures and the spawn icon for the halo. Everything is generated here; nothing is downloaded.
Run: python tools/make_halo_textures.py addon/gmod_character_builder/make_person.py addon/gmod_character_builder/items/xmodels_halo"""
import re, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageDraw
kit, out = Path(sys.argv[1]).read_text(encoding="utf-8"), Path(sys.argv[2])
ns = {"np": np, "struct": struct}
a = kit.index("def dxt_blocks"); b = kit.index("FINISH = {"); exec(kit[a:b], ns)           # the kit's own .vtf writer
n = 64; q = np.abs((np.arange(n) + .5) / n * 2 - 1)
def product(f):                                                 # a round dot
    y, x = np.mgrid[0:n, 0:n]; return f(np.hypot((x + .5) / n * 2 - 1, (y + .5) / n * 2 - 1))
def put(name, px, shader):
    (out / "materials/xmodels_halo" / f"{name}.vtf").write_bytes(ns["vtf_bytes"](px, "alpha"))
    (out / "materials/xmodels_halo" / f"{name}.vmt").write_text(shader, encoding="ascii", newline="\n")
g = product(lambda x: np.exp(-(x / .36) ** 2) * np.clip((1 - x) / .35, 0, 1))
put("glow", np.dstack([g * 255] * 3 + [np.full((n, n), 255.)]), '"UnlitGeneric"\n{\n    "$basetexture" "xmodels_halo/glow"\n    "$additive" "1"\n    "$vertexcolor" "1"\n    "$vertexalpha" "1"\n    "$nocull" "1"\n}\n')
c = product(lambda x: np.clip((.86 - x) / .22, 0, 1))
put("core", np.dstack([np.full((n, n), 255.)] * 3 + [c * 255]), '"UnlitGeneric"\n{\n    "$basetexture" "xmodels_halo/core"\n    "$translucent" "1"\n    "$vertexcolor" "1"\n    "$vertexalpha" "1"\n    "$nocull" "1"\n}\n')
S = 512; im = Image.new("RGB", (S, S), (24, 28, 38)); box = (70, 170, 442, 342)
def layer(w, col, blur):
    l = Image.new("RGB", (S, S)); ImageDraw.Draw(l).ellipse(box, outline=col, width=w); return np.asarray(l.filter(ImageFilter.GaussianBlur(blur)), float)
px = np.asarray(im, float) + layer(46, (255, 190, 30), 30) * 1.1 + layer(26, (255, 200, 30), 9)
im = Image.fromarray(np.clip(px, 0, 255).astype(np.uint8)); ImageDraw.Draw(im).ellipse(box, outline=(255, 238, 150), width=13)
im.filter(ImageFilter.GaussianBlur(1)).resize((256, 256), Image.LANCZOS).save(out / "materials/entities/xmodels_halo.png")
