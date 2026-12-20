# Installing

You build the game from the decompilation, with your own ROMs. Setup runs once; after that each build takes a few minutes.

## 1. What you need

- **Python 3.10 or newer**, with `pip install -r requirements.txt` (numpy, Pillow).
- **git**.
- **A C toolchain and `make`**, to build the agbcc compiler and the game:
  - **Linux or WSL (recommended):** `sudo apt install build-essential git python3 binutils-arm-none-eabi gcc-arm-none-eabi`
  - **macOS:** Xcode command line tools, plus the ARM binutils (for example from devkitARM).
  - **Windows without WSL:** [w64devkit](https://github.com/skeeto/w64devkit) (unzip it anywhere) and the ARM GNU toolchain (`arm-none-eabi-*`). Pass both to setup (step 3).
- **Your ROMs** in the `roms/` folder of this repository. See the levels and SHA-1 values in [README.md](README.md). `python tools/roms.py` tells you which ones it found and which level you can build. Other versions of the same games (European Rokusho, Metabee USA or Europe, Medarot 2 Core Kabuto, Shingata Kuwagata, Navi Kabuto) are converted automatically to `build/rom_cache/`.

## 2. Get this repository

```sh
git clone https://github.com/jvsdm/medabots-expansion.git
cd medabots-expansion
mkdir roms        # copy your .gba files here
```

## 3. Setup (once)

Linux, WSL or macOS:

```sh
python3 tools/setup.py
```

Windows with w64devkit:

```sh
python tools/setup.py --w64devkit C:/w64devkit/bin --arm-prefix C:/arm-gnu/bin/arm-none-eabi-
```

Setup:

1. checks Python and your ROMs;
2. downloads into `deps/`: the decompilation ([jvsdm/medabots-rokusho](https://github.com/jvsdm/medabots-rokusho), branches `main` and `expansion`), [agbcc](https://github.com/pret/agbcc) and the WPF editor sources (only its layout signatures are used);
3. builds agbcc and copies your US ROM as `baserom.gba` into both decompilation trees;
4. builds the original game once (`make compare`): this checks your ROM and your toolchain;
5. extracts the game's maps, event scripts and animations from your ROM into `data/`, then applies the project's changes from `overlay/`;
6. writes `medabots.config.json` with the paths it used.

You can run it again: it only redoes what is missing.

## 4. Build

```sh
python tools/decomp_build.py --level core      # 2 ROMs
python tools/decomp_build.py --level shingata  # 3 ROMs
python tools/decomp_build.py --level navi      # 4 ROMs (same content as the IPS patch)
```

The ROM is `build/scratch/decomp_hpNN/medabots_rokusho.gba` (NN goes up with each build; the two newest are kept). If the folder of a previous build has a save file, it is copied to the new one.

To make an IPS patch of your build: `python tools/make_ips.py criar roms/<your US ROM>.gba build/scratch/decomp_hpNN/medabots_rokusho.gba my.ips`.

## 5. Decomp mode in the WPF editor

In the WPF editor (from the [latest release](https://github.com/jvsdm/medabots-expansion/releases/latest)), use **File > Open Decomp Project...** and pick this repository's folder. **Build ROM** runs `tools/decomp_build.py` and opens the new ROM.

## 6. Editing the game's text (translations)

The game's own text is not in this repository. Extract it from your US ROM:

```sh
python tools/text_game.py --extract
```

This writes `data/story/text_game/` (ignored by git):

- `bank_00.json` ... `bank_15.json`: the story dialogue, by bank and message id;
- `tables/<name>.json`: menus, system and shop messages, items, Medal, Medaforce, skill and attribute names, help texts, battle messages and menus, opponents' names and pre/after-battle lines, Medalink, race, story intro.

Edit the `"messages"` and build as usual: every build uses the edited text. Only text that differs from the ROM is replaced; delete the folder to go back to the original. Medabot and part names come from the bot files in `data/bots/`, not from here.

Text format: the game's characters, `|` = new line, `||` = new box (waits for a button), `<FB 00 44 00>` = raw bytes for codes (portrait, waits, variables). A table has a fixed number of entries (the game reads them by index). A name longer than the original may not fit on screen; the build warns about it.

Accented letters (á é í ó ú à â ê ô ã õ ç, ä ö ü ...) work with the project's dialogue font, `data/story/font`: `normal.png` and `italic.png` (128 glyphs, 8x16 each, indexed PNG) plus `widths.json` (the width of each glyph). The build puts it in place of the game's font; edit the PNGs to change the letters. `python tools/decomp_build.py --level navi --font original` builds with the game's font (no accents).

## 7. Translations and tile-drawn screens

Translations live outside this repository (their text is the game's), one folder per language, next to it by default:

```
../Medabots-Translation/translation/<lang>/      e.g. pt-BR, es-419
  toolkit_game_text.json   text exported by the Medabots Romhacking Toolkit (made on the EU ROM)
  extra.json               optional: tables the Toolkit does not cover, fixes, project lines ("project") and
                           new characters ("characters")
  text/                    generated by the port
  ui/                      edited tile-drawn screens (PNG)
```

```sh
python tools/text_game.py --extract                      # once: the US text the port starts from
python tools/text_port_toolkit.py --lang pt-BR           # -> translation/pt-BR/text (--root for another folder)
python tools/text_overflow.py --lang pt-BR               # what may not fit -> translation/pt-BR/overflow.md
python tools/ui_gfx_build.py --extract ../Medabots-Translation/translation/pt-BR/ui
python tools/decomp_build.py --level navi --text <full path>/translation/pt-BR/text --screens <full path>/translation/pt-BR/ui
```

The port matches each Toolkit table to ours by its English text, keeps the US end codes, strips accents from names and
labels (they are drawn with the 8x8 sprite font, which has none) and stops on a character the font does not have.
Opponent names are limited to 17 letters (the build stops above that).

Some text is not text but tile art: the field menu labels (MEDAWATCH, ITEM, VEHICLE, SAVE) and the money box.
`tools/ui_gfx_build.py --extract` writes them as indexed PNGs with the game's palette (index 0 = transparent); keep
the size. On build, a PNG equal to the original changes nothing; an edited one is compressed again and replaces it.

### Mexican Spanish (es-MX)

Every release comes with a ready es-MX patch (`Medabots-Rokusho-Expansion-*-es-MX.bps`), also on the
[patcher page](https://jvsdm.github.io/medabots-expansion/). To build it yourself you need a clean Rokusho USA ROM, a
Rokusho Spain ROM (SHA-1 `90fe7f2927c592aabc9b33d0df00d92046c5cb92`), the patched English ROM of the release and the
`layout_*.json` published with it:

```sh
python tools/localization/crear_localizacion.py roms/rokusho-usa.gba roms/rokusho-spain.gba build/beta5-en.gba layout_beta5.json build/beta5-es-MX
```

The tool keeps the beta 4 addresses as names; `direcciones.py` finds them in any release through its layout file.
The generated `cotejo.md` lists entries that still need review. The published patch goes a bit further: the shop, the options
panel and the few lines this tool cannot replace are in Spanish too.

The expansion's own dialogue is in `tools/localization/es-MX/bank_16.json`, with the English each line was translated
from in `bank_16_en.json`. A line that is new or whose English changed stays in English and shows up in `cotejo.md`:
translate it and copy the new English to `bank_16_en.json`. Base-game text and graphics are read from the local ROMs.

### Japanese (ja)

The release has a ready ja patch (`Medabots-Rokusho-Expansion-*-ja.bps`), also on the
[patcher page](https://jvsdm.github.io/medabots-expansion/). Its code is here:

- the `EXP_KANA` option of the engine (`include/text/kana.h`): a kana page for messages, names and the name screen;
- `tools/kana_build.py`, called by `tools/decomp_build.py --japanese FOLDER`: fonts, screens, sheets and names from
  the Medarot 2 Core Kuwagata ROM;
- `tools/localization/ja/`: the project's own lines (`bank_16.json`), the new game question (`ui_rom.json`), the options
  panel, and where each screen is in the Japanese ROM (`mapa_ja.json`).

This repository alone cannot rebuild the published patch: `FOLDER` holds the official Japanese text and screens taken
from the ROM, which are not published, and neither is the tool that puts the edited screens in. To fix a Japanese line
of the expansion, change `tools/localization/ja/bank_16.json` (or open an issue with the line). Those lines were
translated with AI and no Japanese reader has checked them yet.

## Problems

- `falta a ROM ...`: a ROM of the level is missing or is a different dump; compare its SHA-1 with the README.
- `w64devkit nao encontrado` (Windows): pass `--w64devkit` to setup, or set `MEDABOTS_W64DEVKIT`.
- `make compare` fails in step 4: the ROM is not the expected one, or the ARM binutils are missing.

Some messages from the tools are in Portuguese; they name the file or ROM involved. Older Portuguese option and file names still work: `--fonte`, `--texto`, `--telas`, `tools/acha_fala.py` (`--fala`, `--roteiro`).
