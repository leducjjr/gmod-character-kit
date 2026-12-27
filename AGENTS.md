# Instructions for AI assistants and new contributors

This project turns a MakeHuman (MPFB) person in Blender into a Garry's Mod playermodel and ragdoll.
**Read `docs/LESSONS.md` before you change anything.** It lists the mistakes already made.

## Where things are

| Path | What it does |
|---|---|
| `addon/gmod_character_builder/__init__.py` | The GMod tab in Blender: buttons, checks, zip sharing |
| `addon/gmod_character_builder/worker.py` | Runs in a hidden Blender: build, export, compile, install |
| `addon/gmod_character_builder/make_person.py` | People: skeleton, weights, skin, textures, QC, Lua |
| `addon/gmod_character_builder/make_dragon.py` | Double-size winged creature |
| `addon/gmod_character_builder/make_angel.py`, `angel.lua` | Double-size angel with folding wings, swinging cloth and a hood; needs the pieces in `angelfoyer.blend` |
| `addon/gmod_character_builder/share.py` | Zips for friends, cleaned `.blend` copies for modders, and Steam Workshop files |
| `addon/gmod_character_builder/items/` | Items any character can wear in the game. The halo is the first |
| `addon/gmod_character_builder/face.py` | Face Poser sliders for people |
| `addon/gmod_character_builder/dragon_face.py` | Face Poser sliders and eyelids for the dragon |
| `addon/gmod_character_builder/style.py` | "Dark ink" look and outline |
| `addon/gmod_character_builder/pieces.py` | Masks, weapons and armor attached to one bone |
| `setup/` | Windows setup script, and the step that runs inside Blender |
| `tests/test_build.py` | Builds a character without the game |
| `tests/test_halo.py`, `tests/test_angel_lua.py` | Run the game scripts in a pretend Garry's Mod |
| `tools/pack_addon.py` | Makes the installable add-on zip, and one zip per item |

## Rules

1. Never delete or overwrite a person's files. Move old output aside, or stop and ask.
2. Treat the Garry's Mod folder as read-only. The person clicks **Build and install** or **Add Halo to the game**; you do not copy files there.
3. Only use assets you can name the license of. Record them in `ASSETS.csv`.
4. Do not reproduce existing characters, logos or artwork.
5. Keep personal details out of commits: names, user folders, logs, screenshots with paths. Use made-up examples.
6. The add-on may only use what ships with Blender: `bpy`, `bmesh`, `mathutils`, `numpy`.
7. Setup scripts must run in Windows PowerShell 5.1, in plain ASCII.

## Checking your work

```
pip install bpy==5.3.* numpy
python tests/test_build.py path/to/character.blend --style DARK      # add --dragon or --angel for those
```

This checks the export and the compile recipe with a stand-in compiler. It does **not** prove that the character works in the game. Say so, and ask the person to test:

1. Spawn the ragdoll: does it fold naturally, with its eyes open and mouth closed?
2. Face Poser: do `jaw_drop`, `smile` and `blink` work? For the dragon: `roar`, `jaw_close` and `blink`. For the angel: `less_sad` and `blink`.
3. As a playermodel: walk, crouch, hold a weapon. Does anything poke through?

If something fails, ask for a screenshot and for `GModModels/<name>/build_log.txt`.
