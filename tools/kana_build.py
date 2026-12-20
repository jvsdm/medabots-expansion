"""kana_build.py - Edicao em japones da Expanded (EXP_KANA): poe na arvore da decomp o que vem da Medarot 2 Core.

Chamado por tools/decomp_expand.py --japanese PASTA (Medabots-Translation/translation/ja). Le a ROM Medarot 2 Core -
Kuwagata (roms.py) e, da pasta: kana/ (fontes), text/names/ (nomes) e extracao/mapa_ja.json (enderecos). Gera:
  asm/kana_font.s          fonte das falas e dos sprites da J, larguras e nome padrao do jogador (include/text/kana.h)
  asm/kana_art.s           folhas e telas oficiais da J que entram inteiras (ART); as outras telas entram por camada
                           (tools/ui_layers_build.py, com a pasta que japanese_lang monta)
                           a tela de nome e a da J inteira: desenho, paletas e tabela das teclas (NAME_ENTRY)
  asm/expansion.s          nomes dos bots e das pecas: os do jogo, da J; os do Shingata e do Navi, o name_jp dos JSON
                           (ROM do Shingata, ROM do Navi e Medapedia)
O texto entra por --text (kana entre 0xF6: tools/text_codec.py).
"""
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
NL, TAB = "\n", "\t"
FRAME_SETS = 0x3ABE30            # gSpriteFrameSets (USA)
SPRITE_FONT = "gSpriteFontTiles"
KANA_RAM = 0x0202F700            # struct KanaWork (include/text/kana.h)
DEFAULT_NAME = "イッキ"
CHOICE_MAP = "ui_referencia/graficos/ChoiceMenuLabelTilemap.bin"
# folhas soltas: mesmo tamanho e mesma ordem de tiles nas duas versoes
SHEETS = ("gAttackAbsorbedTiles", "gAttackMissTiles", "gAttackNullifiedTiles", "gBattleBannerTilesLz",
          "gCarryOverMarkerTiles", "gCriticalHitTiles", "gDestroyMarkerTiles", "gHeadMarkerTiles", "gRightArmMarkerTiles",
          "gLeftArmMarkerTiles", "gLegsMarkerTiles", "gReactionRiseTiles", "gStatusFlashTiles", "gSkillLevelUpTilesLz",
          "gTeamRoleLabelTiles", "gMedapartStatLabelTiles", "gMedapartTypeLabelTiles", "gPrebattleObjTiles",
          "gChoiceMenuLabelTiles", "gVehicleMenuNameTiles", "gPartIconSpriteTiles", "gShopMenuBgTiles2",
          "gShopMenuPanelTilemap1", "gShopMenuPanelTilemap2")
RAW = {"gVehicleMenuNamesTilemap": (0x5CCD88, 0x100), "gShopListBgPalettes": (0x76F8E8, 0x200)}       # sem compressao: endereco na J, bytes
# telas inteiras (tiles e mapas juntos): as que ui_layers_build nao conhece ou em que a palavra da J nao cabe nos tiles livres
SCREENS = ("gMedawatch", "gMedalsList", "gPrebattle", "gPartTrade", "gPrizeGame", "gSaveLost", "gTownMap", "gMedalRename",
           "gMedapartDetail", "gRace", "gWeeklyLecture", "gWeeklyStudio")
FOUND = {"gMedapartDetailBgTiles": 0x4BF144, "gShopMenuPanelTilemap1": 0x770500, "gShopMenuPanelTilemap2": 0x7706E0}     # o que falta em mapa_ja.json
# tela de nome da J (init_graphics em 0x5E810): BG0 = hiragana e letras latinas, BG1 = katakana e as molduras
NAME_ENTRY = {"gNameEntryBgTiles": 0x768EF8, "gKanaEntryBg0Tilemap": 0x76B9B4, "gNameEntryBg1Tilemap": 0x76BC04,
              "gNameEntryBg2Tilemap": 0x76BED8, "gNameEntryBg3Tilemap": 0x76C19C}
NAME_PALETTES = (0x768D38, 0x1C0)
NAME_KEYS, NAME_COLUMNS = (0xB16C8, 3 * 5 * 24), (0xB1878, 3 * 3)     # teclas; coluna ao voltar dos tres botoes
WHOLE = ("SaveScreen", "ShopMenu")      # ui_layers_build so le bg<n>_gba.png nestas


def _bytes(data):
    return NL.join(f"{TAB}.byte " + ", ".join(map(str, data[i:i + 32])) for i in range(0, len(data), 32)) + NL


def _sym(name, data):
    if isinstance(data, str):
        return f"{TAB}.align 2{NL}{TAB}.global {name}{NL}{name}:{NL}{TAB}.4byte {data}{NL}"
    return f"{TAB}.align 2{NL}{TAB}.global {name}{NL}{name}:{NL}" + _bytes(data)


def _block(rom, at):
    """Um bloco comprimido da ROM, inteiro."""
    from codecs_gba import lz77_decompress, malias_decompress
    n = (malias_decompress if rom[at:at + 2] == b"Le" else lz77_decompress)(rom, at)[1]
    return bytes(rom[at:at + n])


def latin_sprite():
    """Codigo latino -> o codigo cujo tile mostra a letra: minuscula e acento viram a maiuscula (os tiles das minusculas
    sao dos kana)."""
    import text_codec
    out = []
    for code in range(0x80):
        ch = text_codec.LATIN_DEC.get(code, " ")
        base = unicodedata.normalize("NFD", ch)[0].upper()
        base = {"Æ": "A", "ß": "S", "SS": "S", "¡": "!", "¿": "?"}.get(base, base)
        c = code if code < 0x1B or 0x35 <= code <= 0x4E else text_codec.LATIN.get(base, text_codec.LATIN["?"])
        out.append(c if c < 0x1B or 0x35 <= c <= 0x4E else text_codec.LATIN["?"])
    return out


def japanese_lang(ja, dst):
    """Pasta de lingua para --text/--screens: a traducao com as telas da J comparadas com as originais da USA."""
    shutil.rmtree(dst, ignore_errors=True)
    (dst / "ui").mkdir(parents=True)
    shutil.copytree(ja / "text", dst / "text")
    shutil.copy2(ja / "ui_rom.json", dst / "ui_rom.json")
    src, out = ja / "ui_referencia/telas", dst / "ui_referencia/telas"
    skip = {s[1:] for s in SCREENS} | {"NameEntry", "ScrollBanner"}
    for d in src.iterdir():
        if d.is_dir() and d.name not in skip:
            shutil.copytree(d, out / d.name)
            if d.name in WHOLE:
                for f in list((out / d.name).glob("bg?.png")):
                    f.rename(f.with_name(f.stem + "_gba.png"))
    shutil.copytree(ja.parent / "pt-BR/ui_referencia/_original/telas", dst / "ui_referencia/_original/telas")
    return dst


def _stubs(tree):
    return {s: s.read_text(encoding="utf-8") for d in ("data", "graphics", "sound") for s in (tree / d).glob("*.s")}


def _replace(tree, new):
    """{rotulo: bytes} em asm/kana_art.s; o rotulo do jogo vira sOrig_."""
    stubs = _stubs(tree)
    for lab in new:
        old = f"{TAB}.global {lab}{NL}{lab}:"
        s = next((s for s, t in stubs.items() if old in t), None)
        if s is None:
            raise SystemExit(f"kana_build: rotulo {lab} nao achado")
        stubs[s] = stubs[s].replace(old, f"{TAB}.global sOrig_{lab}{NL}sOrig_{lab}:")
    for s, t in stubs.items():
        s.write_text(t, encoding="utf-8")
    (tree / "asm/kana_art.s").write_text(f"{TAB}.section .rodata{NL}" + "".join(_sym(k, v) for k, v in new.items()),
                                         encoding="utf-8")


def _link(tree, *objs):
    ld = tree / "ld_script.ld"
    t = ld.read_text(encoding="utf-8")
    anchor = "build/asm/maps_area_tables.o(.rodata);"
    assert anchor in t
    ld.write_text(t.replace(anchor, anchor + "".join(f"{NL}        {o}(.rodata);" for o in objs), 1), encoding="utf-8")


def art(j, ja):
    """{rotulo: bloco da J} das folhas e telas que entram inteiras."""
    found = {k: int(v, 16) for k, v in json.loads((ja / "extracao/mapa_ja.json").read_text(encoding="utf-8"))["found"].items()}
    found.update(FOUND)
    # os quatro avisos de peca vem em seguida um do outro; o mapa so acerta o primeiro
    at = found["gHeadMarkerTiles"]
    for lab in ("gRightArmMarkerTiles", "gLeftArmMarkerTiles", "gLegsMarkerTiles", "gCriticalHitTiles"):
        at = (at + len(_block(j, at)) + 3) & ~3
        if lab == "gCriticalHitTiles" and at != found[lab]:
            raise SystemExit(f"kana_build: avisos de peca fora de ordem (0x{at:X})")
        found[lab] = at
    out = {lab: _block(j, found[lab]) for lab in SHEETS}
    out.update({lab: bytes(j[a:a + n]) for lab, (a, n) in RAW.items()})
    for pre in SCREENS:
        labs = [k for k in found if re.fullmatch(pre + r"(BgTiles(Lz)?|Bg\dTilemap)", k)]
        if not labs:
            raise SystemExit(f"kana_build: {pre} sem enderecos na J")
        out.update({k: _block(j, found[k]) for k in labs})
        for k in (k for k in found if re.fullmatch(pre + r"BgPalettes?", k)):
            out[k] = None       # tamanho: o do rotulo na USA (install)
    return out, found


def extra_names(bin_json, clones):
    """Nomes em kana dos bots 120.., na ordem dos ids: [(bot, [4 pecas])]; None = fica o nome em ingles."""
    shingata = {}
    for f in (ROOT / "data/shingata").glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        shingata[d["name"]] = d["name_jp"]
    out = []
    for d in [bin_json[b] for b in sorted(bin_json)] + [c.get("json") or {} for c in clones]:
        parts = d.get("parts", {})
        out.append((d.get("name_jp") or shingata.get(d.get("name")),
                    [parts.get(k, {}).get("name_jp") for k in ("head", "right_arm", "left_arm", "legs")]))
    return out


def names(tree, ja, extra):
    """Nomes em kana em gMedabotNames / gMedapartNames (asm/expansion.s): os do jogo, da J; os da expansao, de extra.
    As linhas depois dos bots (formas de Medachange) seguem o nome do dono."""
    import text_codec
    f = tree / "asm/expansion.s"
    t, strings, latin = f.read_text(encoding="utf-8"), [], []
    for label, count, more in (("gMedabotNames", 120, [b for b, _ in extra]),
                               ("gMedapartNames", 480, [p for _, ps in extra for p in ps])):
        msgs = json.loads((ja / f"text/names/{label}.json").read_text(encoding="utf-8"))["messages"]
        assert len(msgs) == count
        msgs += more
        i = t.index(f"{NL}{label}:{NL}") + len(label) + 3
        stop = t.index(f"{TAB}.global ", i)
        lines = t[i:stop].splitlines(keepends=True)
        rows, owner = [], {}
        for k, line in enumerate(lines):
            if k < len(msgs):
                if not re.fullmatch(r"\t\.4byte [^,\n]+\n", line):
                    raise SystemExit(f"kana_build: {label}[{k}] fora do formato: {line!r}")
                new = f"{TAB}.4byte sKana_{label}_{k}{NL}" if msgs[k] else line
                if k >= count:
                    owner.setdefault(line, new)
                if not msgs[k]:
                    latin.append(f"{label}[{k}]")
            else:
                new = owner.get(line, line)
            rows.append(new)
        t = t[:i] + "".join(rows) + t[stop:]
        strings += [f"sKana_{label}_{k}:{NL}" + _bytes(text_codec.encode_name(m, 13, f"{label}[{k}]"))
                    for k, m in enumerate(msgs) if m]
    f.write_text(t + "".join(strings) + f"{TAB}.align 2{NL}", encoding="utf-8")
    if latin:
        print(f"  japones: {len(latin)} nomes ficam em ingles: {', '.join(latin[:8])}")


def sprite_frames(tree):
    """Os dois conjuntos de quadros da fonte de sprite (0 e 0x86) com os quadros dos kana (KANA_FRAME em
    src/engine/sprites.c) depois dos 78 do jogo. Texto para asm/kana_font.s."""
    import struct
    base = (tree / "baserom.gba").read_bytes()
    def tile(k):
        return 0x1A + k if k < 26 else 0x4E - 26 + k if k < 28 else 53 - k
    word = lambda at: struct.unpack_from("<I", base, at)[0]
    out = ""
    for s, first in ((0, 0x3A0), (0x86, 0xF0)):
        tab = word(FRAME_SETS + 4 * s) - 0x08000000
        frames = [base[at:at + 12] for at in (word(tab + 4 * k) - 0x08000000 for k in range(78))]
        frames += [struct.pack("<HHHHhh", 1, 0, 0, first + tile(k), 0, 4) for k in range(54)]
        if any(struct.unpack_from("<HHHH", f) != (1, 0, 0, first + k) for k, f in enumerate(frames[:78])):
            raise SystemExit(f"kana_build: quadros da fonte de sprite (conjunto {s}) fora do formato")
        out += _sym(f"sKanaFrames_{s}", b"".join(frames)) + f"sKanaFrameSet_{s}:{NL}"
        out += "".join(f"{TAB}.4byte sKanaFrames_{s} + {12 * k}{NL}" for k in range(len(frames)))
        out += f"{TAB}.global sKanaFrameSet_{s}{NL}"
    # as duas palavras de gSpriteFrameSets: o make as escreve de config/data_ptrs
    f = tree / "config/data_ptrs/data_data_083AB9D0.tsv"
    t = f.read_text(encoding="utf-8")
    for s in (0, 0x86):
        t, n = re.subn(rf"(?m)^{0x08000000 + FRAME_SETS + 4 * s:08X}\t.*$",
                       f"{0x08000000 + FRAME_SETS + 4 * s:08X}\tsKanaFrameSet_{s}", t)
        if n != 1:
            raise SystemExit("kana_build: gSpriteFrameSets fora de config/data_ptrs")
    f.write_text(t, encoding="utf-8")
    return out


def install(tree, ja, extra):
    import roms
    import text_codec
    j, usa = roms.rom_bytes("core_kuwagata_j"), (tree / "baserom.gba").read_bytes()
    kana = ja / "kana"
    glyphs = (kana / "font_glyphs.bin").read_bytes()
    widths = (kana / "font_widths.bin").read_bytes()
    sprite = (kana / "sprite_font.bin").read_bytes()
    assert len(glyphs) == 0xD0 * 64 and len(widths) == 0x200 and len(sprite) == 0xCF * 32
    a = f"{TAB}.section .rodata{NL}" + _sym("gKanaGlyphs", glyphs) + _sym("gKanaWidths", widths)
    a += _sym("gKanaSpriteTiles", sprite) + _sym("gKanaLatinSprite", latin_sprite())
    at = next(int(m[1], 16) for m in (re.search(rf'{NL}{SPRITE_FONT}:{NL}\t\.incbin "baserom.gba", 0x(\w+)', t)
                                      for t in _stubs(tree).values()) if m)
    from codecs_gba import malias_decompress
    a += _sym("gKanaCapitalTiles", malias_decompress(usa, at)[0][:26 * 32]) + sprite_frames(tree)
    a += _sym("sKana_default_name", text_codec.encode_name(DEFAULT_NAME, 15).ljust(16, b"\xFE"))
    a += _sym("gKanaEntryBg0Tilemap", _block(j, NAME_ENTRY["gKanaEntryBg0Tilemap"]))
    for lab, (at, size) in (("gKanaEntryKeys", NAME_KEYS), ("gKanaEntryColumns", NAME_COLUMNS)):
        a += _sym(lab, bytes(j[at:at + size]))
    (tree / "asm/kana_font.s").write_text(a, encoding="utf-8")
    new, found = art(j, ja)
    stubs = _stubs(tree)
    for k in [k for k, v in new.items() if v is None]:
        m = next(filter(None, (re.search(rf'{NL}{k}:{NL}\t\.incbin "baserom.gba", \w+, (0x\w+)', t) for t in stubs.values())))
        new[k] = bytes(j[found[k]:found[k] + int(m[1], 16)])
    import ui_gfx_build
    new["gChoiceMenuLabelTilemap"] = ui_gfx_build.malias_compress((ja / CHOICE_MAP).read_bytes())
    # tela de nome
    new.update({k: _block(j, at) for k, at in NAME_ENTRY.items() if k.startswith("gNameEntry")})
    at, size = NAME_PALETTES
    new["gNameEntryBgPalettes"] = bytes(j[at:at + size]).ljust(0x200, b"\0")
    new["gDefaultPlayerName"] = "sKana_default_name"        # um ponteiro
    _replace(tree, new)
    _link(tree, "build/asm/kana_font.o", "build/asm/kana_art.o")
    names(tree, ja, extra)
    return len(new)
