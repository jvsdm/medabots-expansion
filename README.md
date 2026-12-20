# Medabots Rokusho Expansion

An expansion of **Medabots - Rokusho Version (USA)** for the Game Boy Advance, built from the game's C decompilation.

- Content from **Medarot 2 Core** (the Japanese version): postgame challengers with level 90-100 teams, the Koishimaru battle (he fights with copies of your own team), Ninja Park working again, sprites and NPCs that match the Japanese version.
- **All 30 Medals in a single game**, including the ones that used to depend on a choice (Cat / "?", Penguin / Alien, Nae's Medal room).
- **Every Medabot obtainable** in one playthrough.
- Optional packs: the **60 Medabots of Shingata Medarot** and the **Medabots of Medarot Navi** (with Medachange), in random battles.
- Medalink rematches, Metabee and Rokusho from the start, and the 7 Medals that were exclusive to the Metabee version.

## Support

If you want to support the project, you can do it on Ko-fi. It is never required.

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/J2X82BDCEW)

## Just want to play?

**[Patch your ROM in the browser](https://jvsdm.github.io/medabots-expansion/)**: pick the version and the language (English, Brazilian Portuguese, Spanish from Spain, Mexican Spanish or Japanese) and choose your own ROM. The ROM never leaves your device.

Or by hand: download the patch from the [latest release](https://github.com/jvsdm/medabots-expansion/releases/latest) and apply it with [Floating IPS](https://www.romhacking.net/utilities/1040/), Lunar IPS or [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) to a clean **Medabots - Rokusho Version (USA)** ROM (CRC32 `E144DED2`). Start a new game. The patch contains no ROM: you need your own copy of the game.

Have another version? The same release has small converters to the USA Rokusho, one per ROM (the CRC32 is in the file name): European Rokusho (`A519FEB5`, or the GBATemp release `29A4E8F2`), Metabee USA (`59F208FC`), Metabee Europe (`7E58E4ED`), the Spanish Rokusho (`046D86C4`) and Metabee (`7E907EC8`), and the Japanese Medarot 2 Core Kuwagata (`285FE485`) and Kabuto (`3FCAF2D0`). Apply the converter for your ROM first, then the expansion patch.

Looking for a specific Medabot? See **[where to find the new Medabots](WHERE_TO_FIND.md)**.

This is a **beta**: every new part was tested on its own in an emulator, but nobody has played it from start to finish yet. Saves can break between betas.

## Build it yourself, or edit it

This repository has only the project's own work: tools, new dialog, new battles, the changes to maps and event scripts, and the Shingata and Navi Medabot settings. Everything that belongs to the games (maps, event scripts, graphics, animations, text) is read from **your own ROMs** when you set up and build.

The same release has the **WPF editor** (Windows). Its **Decomp mode** opens this folder: edit Medabots, maps, events and dialog, and press **Build ROM**.

### Levels

Choose how much to build with the ROMs you have. Put them in `roms/` (any file name; they are found by SHA-1).

| Level | ROMs | What you get |
|---|---|---|
| `core` | Medabots - Rokusho Version (USA)<br>Medarot 2 Core - Kuwagata Version (Japan) | Japanese version content, new events, all 30 Medals, all 120 base Medabots obtainable |
| `shingata` | `core` + Shingata Medarot - Kabuto Version (Japan) | + the 60 Shingata Medarot Medabots |
| `navi` | `shingata` + Medarot Navi - Kuwagata Version (Japan) | + the Medarot Navi Medabots with Medachange |

| ROM | SHA-1 |
|---|---|
| Medabots - Rokusho Version (USA) | `c4572428ea97b302f699a3b4eba2a1f0e87c1c9c` |
| Medarot 2 Core - Kuwagata Version (Japan) | `868157b4d047f7f5f2a9c30577d082dc59b763b2` |
| Shingata Medarot - Kabuto Version (Japan) | `c14e7612698342ccd495e4aef764d4083c5a4765` |
| Medarot Navi - Kuwagata Version (Japan) | `de8de6734f0f990832988ea133fa05241946800e` |

Other versions of the same games work too: European Rokusho, Metabee (USA or Europe), Medarot 2 Core Kabuto, Shingata Kuwagata and Navi Kabuto. The build converts them to the ROM it needs with a small patch (`tools/rom_convert/`, only the differences between two versions of the same game) and checks the SHA-1; the result is the same ROM.

Check yours with `python tools/roms.py`.

### Quick start

Full steps in [INSTALL.md](INSTALL.md). In short:

```sh
pip install -r requirements.txt
python tools/setup.py                        # once: downloads the decomp, builds agbcc, extracts your ROMs' data
python tools/decomp_build.py --level core    # or shingata / navi; without --level, the highest your ROMs allow
```

The ROM is written to `build/scratch/decomp_hpNN/medabots_rokusho.gba`.

### How it is organized

- `tools/`: the build (`decomp_build.py`), setup (`setup.py`), the ROM finder (`roms.py`), the split between game data and project data (`project_data.py`), and the tools the WPF editor calls.
- `overlay/`: the project's changes to the game's maps and event scripts. Changed files are stored as line edits checked against the original's SHA-1; new files are stored whole.
- `data/story/`: new dialog, battles, characters and shops. `data/anim/`: skeleton and animation edits. `data/bots/`, `data/navi/`: the Shingata and Navi Medabots (names, stats and settings).
- Game data (`data/maps`, `data/events`, `data/anim/seq`, `data/anim/poses`, `data/bots/000-119`) is generated by `tools/setup.py` and is not versioned.

## Known limits

- Saves use the game's 8 KB EEPROM (up to 332 Medabots). Above that, or with `--big-save`, the game saves to 64 KB Flash (up to 2000 Medabots); only tested in mGBA so far. Saves from beta 1-3 need the converter in the release zip.
- Medaforce going up or down in the Medachange form is not done yet.
- Some Medarot Navi techniques with no equivalent in this game were approximated.
- New dialog is in English.

## Credits

This work stands on these projects, and a lot of it would not exist without them:

- **[STulling/Medabots-Romhacking-Toolkit](https://github.com/STulling/Medabots-Romhacking-Toolkit)** by **Simon Tulling**: the original toolkit and editor. The WPF editor used with this project is a [fork of it](https://github.com/jvsdm/Medabots-Romhacking-Toolkit).
- **[rommerhacks/medabots-rokusho](https://github.com/rommerhacks/medabots-rokusho)** by the **rommer-gba contributors** (MIT License): the full C decompilation of Medabots - Rokusho Version (USA). This project builds on it through the fork [jvsdm/medabots-rokusho](https://github.com/jvsdm/medabots-rokusho) (branch `expansion`).
- **[rsigristc](https://github.com/rsigristc)**: the Mexican Spanish (es-MX) localization tools (`tools/localization/`, [PR #6](https://github.com/jvsdm/medabots-expansion/pull/6)), including the Mexican translation of the expansion's own dialogue. The es-ES edition is built with the same tools.
- **[Medapedia](https://medarot.meowcorp.us/)** and the **[Medabots org](https://github.com/Medabots)** translations: English names of the Medarot Navi parts (`data/navi/part_names.json`, with the source of each name).

Thanks also to the Medabots fan community and the Medarot wiki, used as reference for names, parts and Medals.

## Reporting bugs

Open an [issue](https://github.com/jvsdm/medabots-expansion/issues). Say which level (or the patch) you used, where you were in the story, what you did and what happened, and add a screenshot if you can.

## AI disclaimer

> **AI disclaimer: this project was made with heavy AI use.** Most of the code, the reverse engineering of the game, the expansion built on the game's decompilation and some of the testing were done by an AI assistant, directed and reviewed by jvsdm.
>
> No art was made with AI. Some of the dialog was translated or inserted using AI.
>
> If that is a deal-breaker for you, this release is not for you, and that's fine. Take inspiration on what makes sense for you and build something fully human.
