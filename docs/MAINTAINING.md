# Keeping this repository up to date

## Making a new version

1. Change the code in `addon/gmod_character_builder/`.
2. Raise `version` in `blender_manifest.toml`.
3. Run `python tests/test_build.py some_character.blend`, then test in the game.
4. Run `python tools/pack_addon.py setup` to refresh the zip that the setup script installs. Commit it together with the source.
5. Add what you learned to `docs/LESSONS.md`, marked **[game]**, **[test]** or **[unsure]**.
6. If a button, menu or file name changed, update `docs/START HERE.html` too.

## Large files go in a Release

GitHub refuses files over 100 MB and warns above 50 MB. The clothing pack and starter characters are attached to a [Release](../../../releases) instead of being committed:

```
gh release create v1.5.0 xmodels_freak_pack.zip freak.blend freak_wanderer.blend dragon.blend ninja_mouse_mask.blend --title "Kit 1.5.0" --notes "What changed"
```

## Before every commit

- No logs, `ASSETS.csv` or screenshots that show folder paths. `.gitignore` blocks most of them.
- Attach **all** the files to every new Release. The guide links to the newest one.
- A `.blend` file remembers the Windows folders it was made in, in its image paths and in the saved window layout. Replace the paths, open it with `load_ui=False` before saving the copy, then search the uncompressed file for your user name.
- Use GitHub's private `noreply` address as your git email (**Settings > Emails > Keep my email addresses private**).
