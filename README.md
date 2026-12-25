# GMod Character Kit

Make a person in Blender with sliders, dress them, and click one button to put them in Garry's Mod as a playermodel and ragdoll with a posable face. Claude can help through its Blender connection, but nothing here requires it.

![The GMod tab in Blender](docs/images/gmod_tab.png)

## Start here

| You are ... | Read |
|---|---|
| Setting up a PC to make characters | [`docs/START HERE.html`](docs/START%20HERE.html) (download it first; see below) |
| A developer or an AI assistant | [`AGENTS.md`](AGENTS.md), then [`docs/LESSONS.md`](docs/LESSONS.md) |
| Looking for a prompt for Claude | [`docs/CLAUDE_PROMPT.txt`](docs/CLAUDE_PROMPT.txt) |

### Why does the guide look like a page of code?

`START HERE.html` is a normal web page. GitHub shows the code behind web pages instead of the page itself, for every project, so clicking the link looks like gibberish. That is expected, and it doesn't mean anything is wrong with the file.

To read the guide:

1. Click the link above.
2. Click the **Download raw file** button, the small arrow pointing down into a tray, at the top right of the code.
3. Double-click the downloaded file. It opens in your browser like any other page.

If you'd rather check it first, everything in it is visible right there on GitHub. It is text, one picture and a short script at the bottom that remembers your ticked boxes and runs the **Copy** buttons. It installs nothing and sends nothing anywhere.

## Quick setup on Windows

1. Download this repository as a zip (**Code > Download ZIP**) and extract it.
2. From **Releases**, download `xmodels_freak_pack.zip` into the `setup` folder. For the starter characters, put the `.blend` files in a new folder named `characters`.
3. Double-click `RUN SETUP.cmd`. It asks before installing anything.

`CHECK SETUP.cmd` shows what is ready and what is missing, without installing anything. It can also write a ready-to-paste prompt for Claude, with your PC's details filled in.

## What is in the box

- **GMod Character Builder**, a Blender add-on: skeleton, weights, hidden-skin removal, textures, compile, install, zip for friends.
- **Posable faces**: 30 sliders for the game's Face Poser, for any MPFB person.
- **Dark ink**: painted black shadows and an ink outline at one click.
- **Extra pieces**: masks, armor and weapons that ride on one body part.
- **Setup script** for a new PC, and a build test that runs without the game.
- **What we learned**: the mistakes that cost us time, so they don't cost you any.

## Tested with

Blender 5.3.1, MPFB 2.0.18, Blender Source Tools 3.4.3, Garry's Mod (December 2026), Windows 11. Other versions may work, but we have not tried them.

The setup script has checked and updated a Windows 11 PC that already had most of this installed. It has not been tried on a brand-new PC yet, so the steps that download and install programs may need a hand. `docs/START HERE.html` has the manual steps.

## Licenses

Code: GPL-3.0-or-later. Characters and clothes: CC0. Details and credits: [`LICENSES.md`](LICENSES.md).

Not affiliated with Facepunch, Valve, the Blender Foundation, the MakeHuman Community or Anthropic.
