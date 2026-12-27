# GMod Character Kit

Make a person in Blender with sliders, dress them, and click one button to put them in Garry's Mod as a playermodel and ragdoll with a posable face. Claude can help through its Blender connection, but nothing here requires it.

<img src="docs/images/dragon.jpg" height="280" alt="A red and black dragon warrior with huge wings, in Garry's Mod"> <img src="docs/images/freak.jpg" height="280" alt="Freak, a bearded man in a torn T-shirt drawn with bold ink shadows, in Garry's Mod">

<img src="docs/images/angel.jpg" height="280" alt="An angel with white wings, a blue hooded robe and bronze armor"> <img src="docs/images/halo.jpg" height="280" alt="Freak in Garry's Mod with a glowing halo over his head">

*All made with this kit. The dragon, Freak with the Dark ink look, and Freak wearing the halo were photographed in the game. The angel is shown in Blender.*

## Start here

| You are ... | Read |
|---|---|
| Setting up a PC to make characters | **[The setup guide](https://leducjjr.github.io/gmod-character-kit/)** (opens as a normal web page) |
| Wondering what you can ask Claude for | [Real chats: how Freak and the dragon were made](https://leducjjr.github.io/gmod-character-kit/START%20HERE.html#chats) |
| Updating from an older version | [`CHANGELOG.md`](CHANGELOG.md) |
| A developer or an AI assistant | [`AGENTS.md`](AGENTS.md), then [`docs/LESSONS.md`](docs/LESSONS.md) |
| Looking for a prompt for Claude | [`docs/CLAUDE_PROMPT.txt`](docs/CLAUDE_PROMPT.txt) for setting up, then [`docs/NEW_CHARACTER_PROMPT.txt`](docs/NEW_CHARACTER_PROMPT.txt) for each new character |

### If you open `docs/START HERE.html` here and see code

Nothing is wrong with the file. It is the same guide as [the web page](https://leducjjr.github.io/gmod-character-kit/), but GitHub shows the code behind web pages instead of the page itself. It does this for every project.

- **To read it online:** use [the web page](https://leducjjr.github.io/gmod-character-kit/).
- **To keep a copy:** click **Download raw file**, the small arrow pointing down into a tray at the top right of the code. Then double-click the downloaded file, and it opens in your browser.

The guide is text, some pictures and a short script at the bottom that remembers your ticked boxes and runs the **Copy** buttons. It installs nothing and sends nothing anywhere.

## Quick setup on Windows

1. Download this repository as a zip (**Code > Download ZIP**) and extract it.
2. From **Releases**, download `xmodels_freak_pack.zip` into the `setup` folder. For the starter characters, put `freak.blend`, `freak_wanderer.blend`, `dragon.blend` and `angelfoyer.blend` in a new folder named `characters`. (The dragon looks like an ordinary man until you build him.)
3. Double-click `RUN SETUP.cmd`. It asks before installing anything.

`CHECK SETUP.cmd` shows what is ready and what is missing, without installing anything. It can also write a ready-to-paste prompt for Claude, with your PC's details filled in.

## What is in the box

<img src="docs/images/gmod_tab.png" width="260" align="right" alt="The GMod tab in Blender, with its buttons numbered">

- **GMod Character Builder**, a Blender add-on: skeleton, weights, hidden-skin removal, textures, compile, install, zip for friends.
- **Posable faces**: 30 sliders for the game's Face Poser for any MPFB person, 31 for the angel, and 17 for the dragon, including a roar.
- **Angelfoyer**, a double-size angel with folding wings, a hood that goes up and down, and a robe that swings.
- **A halo any character can wear**: one button adds it to the game. It works on players, ragdolls and NPCs.
- **Three ways to share**: a zip for friends, a cleaned editable copy for other modders, and files ready for the Steam Workshop.
- **Dark ink**: painted black shadows and an ink outline at one click.
- **Extra pieces**: masks, armor and weapons that ride on one body part.
- **Setup script** for a new PC, and a build test that runs without the game.
- **What we learned**: the mistakes that cost us time, so they don't cost you any.

## Tested with

Blender 5.3.1, MPFB 2.0.18, Blender Source Tools 3.4.3, Garry's Mod (December 2026), Windows 11. Other versions may work, but we have not tried them.

The setup script has been run on two Windows 11 PCs. On one of them it installed Claude Desktop, MPFB, both Blender add-ons, and the clothes and skins from scratch. Steam and Blender were already on both, so installing those two has not been tried yet and may need a hand. [The guide](https://leducjjr.github.io/gmod-character-kit/START%20HERE.html#setup) has the manual steps.

## Licenses

Code: GPL-3.0-or-later. Characters and clothes: CC0. Details and credits: [`LICENSES.md`](LICENSES.md).

Not affiliated with Facepunch, Valve, the Blender Foundation, the MakeHuman Community or Anthropic.
