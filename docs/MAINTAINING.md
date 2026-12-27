# Keeping this repository up to date

## Making a new version

1. Change the code in `addon/gmod_character_builder/`.
2. Raise `version` in `blender_manifest.toml`.
3. Run `python tests/test_build.py some_character.blend`, then test in the game.
4. Run `python tools/pack_addon.py setup` to refresh the zip that the setup script installs. Commit it together with the source.
5. Add what you learned to `docs/LESSONS.md`, marked **[game]**, **[test]** or **[unsure]**.
6. If a button, menu or file name changed, update `docs/START HERE.html` too.
7. Say what changed in `CHANGELOG.md`, in words a player would understand.

## Large files go in a Release

GitHub refuses files over 100 MB and warns above 50 MB. The clothing pack and starter characters are attached to a [Release](../../../releases) instead of being committed:

```
gh release create v1.10.1 gmod_character_builder_1.10.1.zip xmodels_freak_pack.zip freak.blend freak_wanderer.blend dragon.blend angelfoyer.blend ninja_mouse_mask.blend xmodels_halo.zip --title "Kit 1.10.1" --notes "What changed"
```

Attach **all** the files to every new Release, even the ones that did not change, and wait for every upload to finish before publishing. The guide links to the newest Release, so a missing file becomes a broken link. The builder zip is a copy of `setup/gmod_character_builder.zip` with the version in its name. `tools/pack_addon.py` also makes `xmodels_halo.zip`.

From 1.9.0, the kit and the Blender add-on share one version number.

## Adding an item for the game

1. Put its add-on folder in `addon/gmod_character_builder/items/`, for example `items/xmodels_crown/`.
2. Add it to `ITEMS` near the top of `__init__.py`. That makes its button.
3. Write its install steps in `docs/items/xmodels_crown.txt`.
4. Give every hook, timer, console command and setting its own prefix, so two items can't switch each other off.
5. Much of the halo's code (picking up, the hint, the right-click menu, settings and saving) is not about halos. Move it into a shared part when the second item arrives, and give items slots (head, face, back, hands).

## Before every commit

- No logs, `ASSETS.csv` or screenshots that show folder paths. `.gitignore` blocks most of them.
- A `.blend` file remembers the Windows folders it was made in, in its image paths and in the saved window layout. Replace the paths, open it with `load_ui=False` before saving the copy, then search the uncompressed file for your user name.
- Use GitHub's private `noreply` address as your git email (**Settings > Emails > Keep my email addresses private**).

## If you rename the repository

GitHub forwards old project and download links to the new name, but **not** the guide's web address (`<owner>.github.io/<name>/`). Search every file for the old name, then fix the text of the newest Release and the website link in the project's **About** box by hand.
