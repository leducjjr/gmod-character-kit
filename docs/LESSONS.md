# What we learned: Blender characters in Garry's Mod

Read this before changing the builder or making a new kind of character. It is written for developers and AI assistants. Each point cost someone a failed build, a black face or a mangled ragdoll.

**How sure is each point?** Points marked **[game]** were seen working (or failing) in Garry's Mod. Points marked **[test]** passed automated builds with a stand-in compiler. Points marked **[unsure]** are our best explanation, not proven. Points marked **[real PC]** happened while setting up or using the kit on someone's PC.

Tested with Blender 5.3.1, MPFB 2.0.18, Blender Source Tools 3.4.3 and the `studiomdl.exe` that ships with Garry's Mod, December 2026.

## 1. The route from Blender to the game

1. An MPFB (MakeHuman) person with the **Game engine** rig, 53 bones.
2. A hidden second Blender opens a *copy* and builds game-ready parts in a new scene.
3. Blender Source Tools exports `.smd` files, plus `.vta` for faces.
4. `GarrysMod/bin/studiomdl.exe` compiles the `.qc` recipe into `.mdl`, `.vvd`, `.vtx` and `.phy`.
5. The results, textures and a small Lua file go in `garrysmod/addons/<author>_<name>/`.

Crowbar is not needed for this route: it is a window around the same `studiomdl.exe`. It is still handy for looking inside finished models.

## 2. Body and animation

- 1 metre is 39.3701 Source units. A player is about 72 units tall. **[game]**
- Rename bones to `ValveBiped.Bip01_*`, and match Half-Life 2 bone *directions* as well as names. Right names with wrong directions give twisted limbs. **[game]**
- MPFB has one long chest bone where the game has two. Blend weights between `Spine2` and `Spine4` by height. **[game]**
- At most 3 bones per vertex, adding up to 1.
- MPFB people stand relaxed. Straighten the limbs to the game's pose before export.
- **The proportion trick** makes stock animations fit any body: export a standard-length skeleton as `reference`, then add `$animation "a_proportions" "<model>_ref.smd" subtract "reference" 0` and an autoplaying `predelta` sequence. It must come after every other sequence. **[game]**
- Include `m_anm.mdl` or `f_anm.mdl` for the game's walk, run and weapon poses. **[game]**
- One `.mdl` can be both playermodel and ragdoll. Use one convex shape per ragdoll part, plus `$jointconstrain` limits. **[game]**
- A double-size creature needs two models: a normal-size one to play as, scaled up by Lua, and a full-size ragdoll to spawn. **[game]**
- Extra Lua per character must use its own marker name. Two dragons sharing one marker stopped the first one's wings from flapping. **[game]**
- **Extra bones (wings, tails) go last in the bone list.** `reference_smd()` numbers only the standard bones. If extra bones sit between them, every number after them shifts and some are used twice. It still compiles without an error, but in the game the fingers become long spikes and an arm can stretch. **[game]** Putting the extra bones last fixed it. **[game]**
- Check the skeleton before compiling: `<model>_reference.smd` and `<model>_ref.smd` need the same bone names, numbers and parents, and no number twice. Also compare each bone's position relative to its parent. Working characters differ by less than 3 units; the broken one was off by up to 20. `check_skeleton()` in `make_angel.py` (from builder 1.6.1) checks names, numbers and parents, and stops the build. **[test]**
- `ManipulateBoneAngles` turns a bone in its own axes. A wing can be animated in Blender, saved as a table of angles per bone, and played back from Lua. Point each wing bone's Z axis along the swing axis, so most of the turn is yaw and the angles don't flip. **[game]**
- To fold wings, give the feathers their own fan bones along the wing arm. The angel uses 3 arm bones and 7 fan bones per wing. **[game]**

## 3. Skin and clothes

- Delete skin hidden under clothes, or it pokes through in motion. Keep a border near openings. **[game]**
- When clothes have rips, a see-through texel must **not** count as covering the skin, or the body has a hole behind the rip. **[game]**
- Painted-on hair, arm hair and tattoos: `$translucent` + `$decal` + `$nocull`. Ripped or ragged cloth: `$alphatest` + `$nocull`. **[game]**
- Keep triangles under about 60,000 for each `$body` or `$model` group, and under 100,000 in total. Our largest working character has about 77,000.
- Textures of 1024 are enough for clothes. Use 2048 to 4096 only for skin with tattoos or scars.
- `.vtf` files are written directly with numpy (DXT1, DXT5, BGR888), so no extra texture tool is needed. **[game]**
- Gold, silver and leather looks need `$phong` and `$envmap`, and shine needs a normal map. If something should look matte, leave these out.
- Thin cloth doesn't need a Solidify modifier, because `$nocull` shows both sides. Solidify doubled a hood and pushed the character over the triangle limit. **[test]**
- Under a skirt that swings open, deleted skin shows as a gap. Give the character thin leggings from the waist to just above the knee, and delete only the skin they fully cover. Let the two overlap by a few units. See `add_leggings()` in `make_angel.py`. **[game]**
- For clothing that goes on and off, use a `$bodygroup` with one mesh per choice. One Lua command and one right-click option can switch it for players and ragdolls. The angel's hood works this way (from builder 1.8.0). **[game]**
- If Lua leaves its own body behind when a player dies, copy the bodygroup choice to it, or the clothing jumps back to the first choice. **[test]**
- Skirts, sleeves and capes can swing with `$jigglebone`. Give the cloth its own bones, and keep part of its weight on the body so it still follows the legs. See `swing_weights()` and `swing_text()` in `make_angel.py`. **[game]**

## 4. Faces that Face Poser can move

- Face Poser works on any model with flexes. It is built into Garry's Mod: hold Q, then **Posing > Face Poser**. **[game]**
- MPFB ships expression shapes in `data/targets/expression/units/caucasian/*.target.gz`. Lines are `index x y z` in decimetres. In Blender that is `(x, -z, y) * 0.1` metres.
- **New shape keys start at value 1.0 when made from Python.** Set each one to 0 before exporting. Otherwise the resting face is every expression at once: eyes shut, mouth torn open. **[game]**
- If a preview sets every slider before rendering, it hides that bug. Render the file exactly as built too.
- Put moving parts (skin, eyes, teeth, tongue, beard, brows) in their own `$model "face"` group with a `flexfile`, and leave clothes in `$body`. This keeps the flex file small. **[game]**
- Frame numbers in the `.vta` follow the exporter's object order and shape order. Work out the QC order from the same list; never assume it.
- Blender Source Tools 3.4.3 writes the `.vta` again for every object that has shape keys. Writing it once cut about 90 seconds from a build. See `write_shapes_once` in `worker.py`. **[game]**
- Ignore movements under 0.01 units.
- A creature's head needs its own movements. For the dragon they are formulas in head space: turn the jaw around a hinge, push the skin near the lip, and fade out smoothly. See `dragon_face.py`. **[game]**
- Movements are straight lines from rest to end. An eyelid that swings around an eye cuts into it half way, so make the lid ball larger than the eye (1.27 against 1.10 for a 60 degree swing). Always look at half-way pictures too.
- Eyes that point sideways must tip around their own left-right line. Tipping them around the head's line twists the pupil.
- Paint an eyelid while it is shut, then fold it away. Painted while folded, its scales come out squashed.
- `$scale` in a recipe is not proven to scale face movement. For a double-size model with a face, write double-size `.smd` and `.vta` files and leave `$scale` out. The compiler's volumes were then exactly 8 times larger. **[game]**
- Beards tear at the lips unless their movement is smoothed over neighbouring points.
- A resting expression (such as sad) can be built into the face. Then weaken the sliders that repeat it, or a blink closes the eyes too far. A slider with negative strengths can undo the expression (`less_sad`). **[test]**
- The game looks for `jaw_drop`, `left_part`, `right_part`, `left_mouth_drop` and `right_mouth_drop` when a player talks (seen in its Lua). A slider named `blink` probably drives automatic blinking. **[unsure]**

## 5. The "Dark ink" look

- Paint light and shadow into the textures: one hard light from the upper front, plus how open each point is to the sky. Then turn the darkest areas black with ragged, brushy edges. **[game]**
- The outline is a slightly larger, inside-out black copy using `UnlitGeneric`. The game hides its near side, so only an ink line shows. **[game]**
- Leave the outline out of the mouth, or an open mouth looks solid black.
- Do not shade small colour-swatch textures shared by many faces (chains, for example). One shadow blackens everything. **[game]**
- Do not let ripped cloth shade the skin behind it. **[game]**
- Hold back contrast on very dark cloth, or a black shirt turns into camouflage. **[game]**
- Blender's preview needs the outline objects to cast no shadow. The game does not care.

## 6. MPFB library items (hair, clothes, skins)

- Every MPFB body has the same 19,158 points in the same order. Clothes are stored as positions relative to three body points, so they follow the sliders.
- `.mhclo` lines are `v0 v1 v2 w0 w1 w2 d0 d1 d2`. The offset in Blender is `(d0, -d2, d1)`, scaled by the `x_scale`, `y_scale` and `z_scale` lines.
- A library zip has `packs/<name>.json` and folders such as `clothes/`, `hair/` and `skins/` at its top level.
- Our items carry a `gmod.json` next to the texture. It tells the builder the kind, finish, texture size, maker and license.
- "Fit to body is enabled, but active object is not a base mesh" means the open file has no editable MPFB body. It is usually a `_built` file.
- MPFB's age slider starts mixing in child shapes below 0.5. Use 0.5 for a young adult.

## 7. Working safely with files

- Build in a separate hidden Blender, on a temporary copy. The open file is never touched.
- Never overwrite. Move earlier output to `old_1`, `old_2` and so on.
- `<name>.blend` is the editable character. `<name>_built.blend` is a record of one build and cannot be edited in MPFB. This confused people more than anything else.
- The character's **Name**, not the file name, decides the output folder and what gets replaced in the game.
- A dragon's `.blend` shows only the plain person it is made from. Say so wherever the file is offered, or people think they have the wrong one.
- `Unable to pack file` and `Keeping packed image` in a build log are harmless when a shared character is built. Its pictures are inside the file, and Blender only fails to find newer copies. **[game]**
- A character file from another PC remembers that PC's folders. The builder looks for the same item in the local MPFB folder.
- Materials in the open file can already have the names the build needs. Blender then adds `.001` to the new ones. Rename the old ones in the temporary copy first. **[test]**
- "... has no color texture" on an angel means she was built as a Person, usually because an older builder is still installed. Check that **Make a** lists **Angel** (from builder 1.6.1). Don't add a texture.
- Install add-on updates over the old version, then restart Blender. Otherwise parts of the old code stay loaded.
- `winget list` does not always know about programs installed another way. It missed a Claude Desktop that was in use, so the setup script checks the Start menu and installed apps too.
- Garry's Mod must be closed while installing, and restarted to notice new models.

## 8. Rights and licenses

- MakeHuman's core assets are CC0. Community packs vary, so check each one. CC-BY needs credit.
- Daz content is for personal renders under its standard license. Keep it out of anything you share.
- A `.blend` file holds the Windows user name in picture paths, export paths and the saved window layout. `clean_blend()` in `share.py` removes them. Whatever is left in a `Users\name` path is replaced with the same number of `x` characters, because a different length breaks the file. **[real PC]**
- **Blender writes the full path of the `.blend` into every picture it renders**, as a hidden note, user name included. Turn off every `render.use_stamp_...` setting and remove the notes before sharing a render. See `without_notes()` in `share.py`. **[real PC]**
- The Steam Workshop wants a 512x512 baseline JPEG with 4:2:0 color. Blender's own JPEG at quality 90 is exactly that. `gmad.exe` and `gmpublish.exe` come with the game. **[real PC]** Uploading with `gmpublish.exe` has not been tried yet. **[unsure]**
- Do not copy characters, logos or a tattoo artist's work. Describe the *style* you want and make something new.
- Record every asset in `ASSETS.csv`. The builder does this by itself. "CHECK" means nobody has confirmed the license.

## 9. How to work with someone new to Blender

- Give a few steps at a time. Name the exact menu or button, then say what they should see.
- Ask for a screenshot after each stage. Most problems were visible in the first one.
- An AI assistant cannot run Garry's Mod. Say exactly what to test and which message or log to send back.
- Say plainly what has not been tested.

## 10. Ideas not done yet

- Colour pickers for hair, eyes and cloth in the GMod tab.
- An NPC version that fights or follows.
- Swinging cloth for people. The angel's robe has it, but coats on people are still stiff.
- Close-up spawn icons.

## Add-on items (halo)

- An item that follows the head can be drawn from Lua with `render.StartBeam` at the head bone. It needs no model and fits any character with a `ValveBiped.Bip01_Head1` bone. **[game]**
- The game's own E key only reaches about 80 units from the eyes, and in third person the crosshair is not where the character looks. Small items on the floor need their own, longer pickup check and an on-screen hint. **[game]**

## Setup on a new PC

- Test against the MPFB that **Blender downloads** from extensions.blender.org, not only the newest code on GitHub. Both can say 2.0.18 and still have different functions. Our setup used `AssetService.install_asset_pack_zip`, which the published version does not have yet. The script now unpacks asset packs itself. **[real PC]**
- Keep one chat for setup questions and start a new one for each character. Each new chat reads the person's instructions and this file, so nothing has to be explained twice. **[real PC]**
- Prompts hold the folders of one PC. If the folders in a prompt don't exist, the person probably copied it from another PC. Stop, say so, and ask which PC to use. **[real PC]**
- `extension install` prints thousands of `PROGRESS` lines. Filter them, or the useful part of the log is lost.

## Working in someone's folders

- **Deleting is usually blocked.** In a folder the person shared with Claude, `rm` can fail with `Operation not permitted`. Plan for it: don't put a clean-up step in the middle of a longer command, because with `set -e` or `&&` everything after it is skipped. Move unneeded things to `_to_delete` in that character's folder and say so. **[real PC]**
- **Python leaves `__pycache__` folders** beside every script it runs. Set `PYTHONDONTWRITEBYTECODE=1` in the shell, or `sys.dont_write_bytecode = True` at the top of a script run in Blender. A leftover `__pycache__` is harmless and is safe for the person to delete. **[real PC]**
- **Work in your own scratch folder**, outside the shared ones: copy the builder there, change it, run test builds there. Copy back only the finished files. Never copy `__pycache__`.
- When something fails, give the full path. "My cache folder" doesn't tell anyone where to look.
