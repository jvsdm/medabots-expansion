"""form_panel_rom.py - Painel de armadura da Medachange (uma barra, HP da forma, icone de corpo inteiro) para a ROM.

Arte: data/navi/form_panel.png (desenho do usuario: o BG1 do painel do lado direito na tela de ataque, 256x256 RGBA). A
barra e os numeros ficam 4 px abaixo e 1 px a esquerda dos do jogo: o motor desloca o BG1 em NUDGE enquanto o painel
aparece (armor_panel_nudge, no VBlank) e poe os numeros uma celula a esquerda. Aqui as celulas fixas sao cortadas com o
deslocamento desfeito, sem o que o jogo desenha (miolo da barra e linha dos numeros). Paletas da tela de
ataque: bancos 10 e 11.

asm() devolve gFormPanelTiles (4bpp, vao nos tiles 0x340.. dos icones das pecas), gFormPanelColors e gFormPanelCells
({dx + 1 | dy << 8, entrada do mapa}, fim 0xFFFF).
"""
from pathlib import Path

from PIL import Image

ART = Path(__file__).resolve().parents[1] / "data/navi/form_panel.png"
NUDGE = (1, -4)                 # = FORM_PANEL_NUDGE_X/Y do motor (src/engine/main.c)
ICON_X = 16                     # coluna do icone no painel do lado direito
DIGITS = (159, 20, 212, 28)     # numeros desenhados na arte, apagados
TILE, MAX_TILES = 0x340, 16
# paletas do BG na tela de ataque (lidas da PLTT na ROM do Expanded), BGR555. O banco 11 e so dos icones das pecas e
# tem as posicoes 1-6 vagas: o motor poe nas EXTRA primeiras as cores da moldura que o icone da forma usa (estao no 10)
EXTRA = 3
BANKS = {10: "0000 03EF 0309 0243 0000 7F60 71E0 5000 7C00 3D56 000D 0000 7F5A 6252 456B 2884",
         11: "0000 2884 456B 7F5A 0000 0000 0000 7FE0 5EE0 7E00 6520 035F 0236 3DEF 1CE7 0000"}
BANKS = {b: [int(v, 16) for v in s.split()] for b, s in BANKS.items()}


def dynamic(dx, dy):
    return (dy == 1 and 3 <= dx <= 10) or (dy == 2 and 3 <= dx <= 9)


def encode(pix, where):
    """(banco, 32 bytes 4bpp) da celula; a cor tem de existir na paleta."""
    for bank, pal in BANKS.items():
        idx = {c: i for i, c in reversed(list(enumerate(pal))) if i}
        if all(p is None or p in idx for p in pix):
            v = [0 if p is None else idx[p] for p in pix]
            return bank, bytes(v[i] | v[i + 1] << 4 for i in range(0, 64, 2))
    raise SystemExit(f"form_panel_rom: celula {where}: cores fora das paletas {sorted(BANKS)} da tela de ataque")


def build(art=ART):
    px = Image.open(art).convert("RGBA").load()
    tiles, cells = [], []
    for ty in range(4):
        for tx in range(14, 30):
            dx = tx - ICON_X
            if dynamic(dx, ty):
                continue
            pix = []
            for y in range(8):
                for x in range(8):
                    sx, sy = tx * 8 + x - NUDGE[0], ty * 8 + y - NUDGE[1]
                    digit = DIGITS[0] <= sx < DIGITS[2] and DIGITS[1] <= sy < DIGITS[3]
                    r, g, b, a = (0, 0, 0, 0) if digit else px[sx, sy]
                    pix.append(r >> 3 | (g >> 3) << 5 | (b >> 3) << 10 if a >= 128 else None)
            if all(p is None for p in pix):
                continue
            bank, data = encode(pix, (dx, ty))
            if data not in tiles:
                tiles.append(data)
            cells.append((dx + 1 | ty << 8, bank << 12 | TILE + tiles.index(data)))
    if len(tiles) > MAX_TILES:
        raise SystemExit(f"form_panel_rom: {len(tiles)} celulas diferentes, cabem {MAX_TILES}")
    return tiles, cells


def asm():
    tiles, cells = build()
    tiles += [bytes(32)] * (MAX_TILES - len(tiles))
    out = ["\t.align 2\n\t.global gFormPanelTiles\ngFormPanelTiles:\n"]
    out += ["\t.byte " + ", ".join(map(str, t)) + "\n" for t in tiles]
    out.append("\t.align 2\n\t.global gFormPanelColors\ngFormPanelColors:   @ banco 11, posicoes 1..3\n\t.2byte "
               + ", ".join(f"0x{c:04X}" for c in BANKS[11][1:1 + EXTRA]) + "\n")
    out.append("\t.align 2\n\t.global gFormPanelCells\ngFormPanelCells:   @ dx + 1 | dy << 8, entrada do mapa\n")
    out += [f"\t.2byte 0x{p:04X}, 0x{e:04X}\n" for p, e in cells] + ["\t.2byte 0xFFFF, 0\n\t.align 2\n"]
    return "".join(out)


if __name__ == "__main__":
    t, c = build()
    print(f"{len(t)} tiles, {len(c)} celulas; primeira {c[0][0]:04X} {c[0][1]:04X}")
