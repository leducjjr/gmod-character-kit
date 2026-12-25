"""Stands in for the game's compiler: checks that every file in the recipe exists, then writes empty models."""
import re
import sys
from pathlib import Path

args = sys.argv
game, qc = Path(args[args.index("-game") + 1]), Path(args[-1])
text = qc.read_text()
for name in re.findall(r'"([^"]+\.(?:smd|vta))"', text):
    if not Path(name).exists():
        print(f"ERROR: missing {name}")
        sys.exit(1)
model = game / "models" / re.search(r'\$modelname\s+"([^"]+)\.mdl"', text)[1]
model.parent.mkdir(parents=True, exist_ok=True)
for ending in (".mdl", ".vvd", ".phy", ".dx80.vtx", ".dx90.vtx"):
    Path(f"{model}{ending}").write_text("stand-in")
print(f'Completed "{qc.name}"')
