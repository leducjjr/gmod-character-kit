# What's new

## Kit 1.10.1 (December 26, 2026)

- **Three ways to share.** For friends: **Make a zip to share**, as before. For other modders: tick **Include the editable file** to add a copy of your .blend file, without your Windows name and folders. For all players: **Get ready for Workshop** makes the picture, the files and the upload steps for the Steam Workshop. You do the upload yourself.
- The guide explains which one to choose.
- Characters are built the same way as in 1.9.0. The upload step itself hasn't been tried yet, so tell us how it goes.

**To update:** install the new `gmod_character_builder` zip in Blender, then restart Blender. Your character files don't need to change.

## Kit 1.9.0 (December 26, 2026)

- **Meet Angelfoyer, an angel.** She is twice as tall as a player. Her wings fold on the ground and flap in the air, her robe swings, and her hood goes up and down. She has 31 Face Poser sliders. Open `angelfoyer.blend`, set **Make a** to **Angel** and build.
- **A halo that any character can wear.** Click **Add Halo to the game** in the GMod tab. In the game, hold Q and look under **Entities > xmodels**, then press E to put it on. You can change its size, height, tilt, glow and color. Friends can install `xmodels_halo.zip` without Blender.
- The guide shows how to use both.
- The prompts for Claude and `docs/LESSONS.md` say how to handle temporary files and clean-up, after a chat was stopped by a folder it wasn't allowed to delete.
- For developers: `make_angel.py`, an `items` folder for more things to wear, an `--angel` test option, tests for the game scripts, and new lessons about wings, swinging cloth and clothes that go on and off.
- The kit and the Blender add-on now share one version number. Freak and the dragon are built the same way as in 1.5.0.

**To update:** install the new `gmod_character_builder` zip in Blender, then restart Blender. Your character files don't need to change. Run **RUN SETUP** from the newest kit to refresh `LESSONS.md` as well.

## Kit 1.5.1 (December 26, 2026)

The Blender add-on is still version 1.5.0, so there is nothing to update in Blender. This release fixes the setup and the guide.

- **RUN SETUP now installs the clothes and skins on a new PC.** It stopped with `AssetService has no attribute 'install_asset_pack_zip'`. If you saw that, get the kit again and run **RUN SETUP** once more. It keeps what is already installed.
- The setup log no longer fills up with download progress.
- **One chat for each character.** The setup also writes `new_character_prompt.txt`, a short prompt to paste into a new chat for every new character. The guide explains it in part 5.
- **Help files stay up to date.** Running **RUN SETUP** from a newer kit refreshes `GModModels\docs`. The older ones are moved to `docs\old`.
- The guide says where the GModModels folder is, and what works on Claude's Free and paid plans.

## Kit 1.5.0 (December 25, 2026)

- **The dragon's face can be posed.** 17 Face Poser sliders: roar, jaw, snarl, tongue, nostrils, brows, blink, squint and eye direction. He has eyelids now. Tested in the game.
- **Posable face** in the GMod tab now works for the dragon as well as for people.
- **The dragon is a starter character.** Open `dragon.blend`, which looks like an ordinary man until you build him.
- **The guide shows real chats** behind Freak and the dragon, with ideas to try.
- License notes for a shared dragon are now found on other people's PCs.
- For developers: `dragon_face.py`, a `--no-face` test option, and new notes in `docs/LESSONS.md`.

**To update:** install the new `gmod_character_builder` zip in Blender, restart Blender, then click **Build and install** again for each character you want to refresh. Your character files don't need to change.

## Kit 1.4.2 (December 24, 2026)

- First public version: the GMod tab, people and dragons, posable faces for people, the Dark ink look, extra pieces, the Windows setup script and the guide.
