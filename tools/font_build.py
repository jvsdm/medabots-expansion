"""font_build.py - Fonte do dialogo do projeto (acentos) na arvore da decomp.

A fonte do dialogo da USA tem so 81 glifos (gFontGlyphs / gAltFontGlyphs = 0x1440 B; de 0x50 em diante e outro dado)
e as larguras de 0x4F-0x7F sao 0 (o VWF desenharia acento sem avanco). Os textos da USA nao usam os bytes 0x4F-0xF6
(conferido nas 4251 falas dos 16 bancos), entao 128 glifos nao mudam nada do que o jogo ja mostra.

Pasta (data/story/font, so quando existir; a base e o remake nao tem):
  normal.png, italic.png   128x128, PNG indexado (indice = valor 4bpp; 1 = fundo), 16 glifos 8x16 por linha
  widths.json              {"normal": [256 B], "italic": [256 B], "da_rom": [glifos que ficam os da ROM]}
                           2 bytes por glifo 0x00-0x7F (avanco, classe vertical; src/text/message.c usa o [0])

Na arvore: os rotulos gFontGlyphs / gAltFontGlyphs antigos viram sOrig_ (ninguem aponta para eles por ponteiro de dado)
e os novos (128 glifos) vao para asm/font_project.s; nas larguras, os primeiros 0x100 B de gFontWidths e
gAltFontWidths sao trocados no lugar (mesmo tamanho: gAltFontWidths tem outros dados depois, com ponteiros para eles).

Uso: py -3.12 tools/font_build.py --check [PASTA]     confere a pasta (tamanhos, indices, larguras)
"""
import argparse
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "data/story/font"
NL, TAB = chr(10), chr(9)
GLYPHS, GLYPH_B = 128, 64
# USA (baserom): glifos e larguras originais
ROM_GLYPHS = {"normal": 0x4C01C8, "italic": 0x4C5188}
ROM_WIDTHS = {"normal": 0x3B4C88, "italic": 0x3B4E88}
LABELS = {"normal": ("gFontGlyphs", "gFontWidths"), "italic": ("gAltFontGlyphs", "gAltFontWidths")}
WIDTH_INCBIN = {"normal": (0x3B4C88, 0x200), "italic": (0x3B4E88, 0x570)}


def load(folder=FONT):
    """(glifos {normal, italic} de 128*64 B, larguras {normal, italic} de 256 B, glifos da ROM)."""
    w = json.loads((folder / "widths.json").read_text(encoding="utf-8"))
    glyphs = {}
    for kind in ("normal", "italic"):
        im = Image.open(folder / f"{kind}.png")
        if im.mode != "P" or im.size != (128, 128):
            raise SystemExit(f"{kind}.png: precisa ser PNG indexado 128x128 (veio {im.mode} {im.size})")
        px = im.load()
        out = bytearray()
        for g in range(GLYPHS):
            for tile in range(2):
                for y in range(8):
                    for x in range(0, 8, 2):
                        lo = px[(g % 16) * 8 + x, (g // 16) * 16 + tile * 8 + y]
                        hi = px[(g % 16) * 8 + x + 1, (g // 16) * 16 + tile * 8 + y]
                        if lo > 15 or hi > 15:
                            raise SystemExit(f"{kind}.png glifo {g:#04x}: indice de cor > 15")
                        out.append(lo | hi << 4)
        glyphs[kind] = out
        if len(w[kind]) != 256 or any(not 0 <= v < 256 for v in w[kind]):
            raise SystemExit(f"widths.json {kind}: 256 bytes (2 por glifo 0x00-0x7F)")
    return glyphs, {k: bytes(w[k]) for k in ("normal", "italic")}, w.get("da_rom", [])


def install(tree, folder=FONT):
    """Fonte nova na arvore; sem a pasta, nada muda. Devolve quantos glifos com tinta entraram alem dos da ROM."""
    if not (folder / "widths.json").exists():
        return 0
    glyphs, widths, keep = load(folder)
    rom = (tree / "baserom.gba").read_bytes()
    for kind in glyphs:
        for g in keep:   # glifo e largura da ROM USA (0x4C = $)
            at = ROM_GLYPHS[kind] + g * GLYPH_B
            if g < 0x51:
                glyphs[kind][g * GLYPH_B:(g + 1) * GLYPH_B] = rom[at:at + GLYPH_B]
            ww = bytearray(widths[kind])
            ww[2 * g:2 * g + 2] = rom[ROM_WIDTHS[kind] + 2 * g:ROM_WIDTHS[kind] + 2 * g + 2]
            widths[kind] = bytes(ww)
    # glifos: rotulo antigo -> sOrig_, novos em asm/font_project.s
    stub = next(s for s in (tree / "data").glob("*.s") if f"{NL}gFontGlyphs:" in s.read_text(encoding="utf-8")
                or f"{NL}sOrig_gFontGlyphs:" in s.read_text(encoding="utf-8"))
    s = stub.read_text(encoding="utf-8")
    for kind in glyphs:
        lab = LABELS[kind][0]
        s = s.replace(f"{TAB}.global {lab}{NL}{lab}:", f"{TAB}.global sOrig_{lab}{NL}sOrig_{lab}:")
    stub.write_text(s, encoding="utf-8")
    a = [f"{TAB}.section .rodata", "", "@ gerado por tools/font_build.py a partir de data/story/font (nao editar)"]
    for kind in glyphs:
        a += [f"{TAB}.align 2", f"{TAB}.global {LABELS[kind][0]}", f"{LABELS[kind][0]}:"]
        data = glyphs[kind]
        a += [f"{TAB}.byte " + ", ".join(str(v) for v in data[i:i + 32]) for i in range(0, len(data), 32)]
    (tree / "asm/font_project.s").write_text(NL.join(a) + NL, encoding="utf-8")
    ld = tree / "ld_script.ld"
    t = ld.read_text(encoding="utf-8")
    obj = "build/asm/font_project.o(.rodata);"
    if obj not in t:
        anchor = "build/asm/maps_area_tables.o(.rodata);"
        assert anchor in t, "ld_script sem maps_area_tables (rode tools/maps_build.py --asm antes)"
        ld.write_text(t.replace(anchor, f"{anchor}{NL}        {obj}", 1), encoding="utf-8")
    # larguras: primeiros 0x100 B trocados no lugar
    wstub = next(s for s in (tree / "data").glob("*.s") if f"{NL}gFontWidths:" in s.read_text(encoding="utf-8"))
    s = wstub.read_text(encoding="utf-8")
    for kind in widths:
        lab = LABELS[kind][1]
        at, size = WIDTH_INCBIN[kind]
        old = f"{lab}:{NL}{TAB}.incbin \"baserom.gba\", {at:#X}, {size:#X}".replace("0X", "0x")
        if old not in s:
            raise SystemExit(f"{wstub.name}: nao achei '{old}'")
        new = (f"{lab}:{NL}{TAB}.byte " + ", ".join(str(v) for v in widths[kind]) + NL +
               f"{TAB}.incbin \"baserom.gba\", {at + 0x100:#X}, {size - 0x100:#X}".replace("0X", "0x"))
        s = s.replace(old, new)
    wstub.write_text(s, encoding="utf-8")
    orig = rom[ROM_GLYPHS["normal"]:ROM_GLYPHS["normal"] + 0x51 * GLYPH_B]
    return sum(1 for g in range(GLYPHS) if g >= 0x51 or glyphs["normal"][g * GLYPH_B:(g + 1) * GLYPH_B]
               != orig[g * GLYPH_B:(g + 1) * GLYPH_B])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", nargs="?", const=str(FONT))
    a = ap.parse_args()
    if a.check:
        glyphs, widths, keep = load(Path(a.check))
        zero = [g for g in range(0x4F, GLYPHS) if widths["normal"][2 * g] == 0 and g not in keep]
        print(f"ok: 128 glifos normal/italico; larguras 0x4F-0x7F zeradas: {[hex(g) for g in zero] or 'nenhuma'}; "
              f"da ROM: {[hex(g) for g in keep]}")


if __name__ == "__main__":
    main()
