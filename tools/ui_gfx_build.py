"""ui_gfx_build.py - Telas desenhadas em tile (rotulos do menu de campo etc.) como PNG para editar, e de volta na build.

O texto dessas telas nao e texto: e arte em tile comprimida (Malias, cabecalho "Le", src/engine/decompress.c). Cada
"display" aqui e um bloco de tiles da ROM USA, com a paleta com que o jogo o desenha e, quando tem, o tilemap.

  --extract [PASTA]   escreve PASTA/<display>.png (PNG indexado com a paleta do jogo; indice = cor 4bpp, 0 = fundo)
                      e PASTA/LEIAME.txt; padrao data/story/ui
  --check [PASTA]     confere os PNG (tamanho, indices, quantos tiles) sem build

Na build (tools/decomp_expand.py --screens PASTA): PNG igual ao da ROM nao muda nada; PNG editado vira um rotulo novo em
asm/ui_project.s (comprimido de novo em Malias) e o rotulo antigo vira sOrig_<rotulo>. Display com tilemap (caixa do
dinheiro): os tiles sao refeitos a partir da imagem (com espelhamento, como o jogo faz) e o tilemap sai junto.

Displays (menu de campo, src/menu/field_menu.c; paleta 15 = gMenuBgPalette):
  menu_medawatch, menu_item, menu_veiculos, menu_salvar   96x16, 24 tiles em ordem (12x2), sem tilemap proprio
  menu_dinheiro                                           72x32, caixa do dinheiro (9x4 celulas, ate 32 tiles)
  menu_dinheiro_meio                                      72x32, quadro do meio da animacao de abrir (2 frames)
"""
import argparse
import sys
from pathlib import Path

from PIL import Image

_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
from codecs_gba import malias_decompress  # noqa: E402

ROOT = _TOOLS.parent
UI = ROOT / "data/story/ui"
NL, TAB = chr(10), chr(9)
MENU_PAL = 0x488A84      # gMenuBgPalette (BG paleta 15 no menu de campo)
# nome: tiles (rotulo, endereco), grade (colunas, linhas) OU tilemap (rotulo, endereco), teto de tiles na VRAM
DISPLAYS = {
    "menu_medawatch": {"tiles": ("gFieldMenuMedawatchLabelTiles", 0x4C1608), "grid": (12, 2)},
    "menu_item": {"tiles": ("gFieldMenuItemLabelTiles", 0x4C17F0), "grid": (12, 2)},
    "menu_veiculos": {"tiles": ("gFieldMenuVehicleLabelTiles", 0x4C1934), "grid": (12, 2)},
    "menu_salvar": {"tiles": ("gFieldMenuSaveLabelTiles", 0x4C1ACC), "grid": (12, 2)},
    # tiles em BG_VRAM+0x2400; o mapa do BG0 comeca em 0x2800 -> no maximo 32 tiles
    "menu_dinheiro": {"tiles": ("gMoneyWindowTiles", 0x487708), "map": ("gMoneyWindowTilemap", 0x488644),
                      "max_tiles": 32},
    "menu_dinheiro_meio": {"tiles": ("gMoneyWindowHalfTiles", 0x487814), "map": ("gMoneyWindowHalfTilemap", 0x488690),
                           "max_tiles": 32},
}
for _d in DISPLAYS.values():
    _d.setdefault("pal", MENU_PAL)


# ---------------------------------------------------------------- Malias ("Le")
def malias_compress(data):
    """Compressor guloso para o descompressor do jogo (modos: 0 = copia longa 3-18 a 5-4100 atras, 1 = copia curta
    2-65 a 1-4 atras, 2 = 1 literal, 3 = 3 literais)."""
    n = len(data)
    ops = []
    i = 0
    while i < n:
        best = (0, 0, 0)       # (tamanho, modo, distancia)
        for d in range(1, 5):  # modo 1
            if i - d < 0:
                break
            k = 0
            while i + k < n and k < 65 and data[i + k - d] == data[i + k]:
                k += 1
            if k >= 2 and k > best[0]:
                best = (k, 1, d)
        for d in range(5, min(i, 4100) + 1):   # modo 0
            k = 0
            while i + k < n and k < 18 and data[i + k - d] == data[i + k]:
                k += 1
            if k >= 3 and k > best[0] + 1:     # 2 bytes de codigo: so compensa se ganhar do curto
                best = (k, 0, d)
                if k == 18:
                    break
        if best[0]:
            ops.append(best)
            i += best[0]
        elif i + 3 <= n and not any(op_at_is_match(data, j) for j in (i + 1, i + 2)):
            ops.append((3, 3, 0))
            i += 3
        else:
            ops.append((1, 2, 0))
            i += 1
    out = bytearray(b"Le" + bytes([n & 0xFF, n >> 8 & 0xFF, n >> 16 & 0xFF, 0]))
    pos = 0
    for g in range(0, len(ops), 4):
        group = ops[g:g + 4]
        flags = 0
        body = bytearray()
        for j, (k, mode, d) in enumerate(group):
            flags |= mode << (2 * j)
            if mode == 0:
                v = (d - 5) | (k - 3) << 12
                body += bytes([v & 0xFF, v >> 8])
            elif mode == 1:
                body.append((d - 1) | (k - 2) << 2)
            else:
                body += data[pos:pos + k]
            pos += k
        out.append(flags)
        out += body
    while len(out) % 4:
        out.append(0)
    return bytes(out)


def op_at_is_match(data, j):
    """Ha copia curta (modo 1) de 2+ bytes comecando em j? (para nao engolir um inicio de copia em 3 literais)"""
    return any(j - d >= 0 and j + 1 < len(data) and data[j - d] == data[j] and data[j + 1 - d] == data[j + 1]
               for d in range(1, 5))


# ---------------------------------------------------------------- tiles <-> imagem
def tile_px(tiles, t):
    b = tiles[t * 32:(t + 1) * 32]
    return [[(b[y * 4 + x // 2] >> (4 * (x & 1))) & 15 for x in range(8)] for y in range(8)]


def px_tile(rows):
    return bytes(rows[y][x] | rows[y][x + 1] << 4 for y in range(8) for x in range(0, 8, 2))


def flip(rows, h, v):
    r = [row[::-1] for row in rows] if h else [list(row) for row in rows]
    return r[::-1] if v else r


def rom_display(rom, d):
    """(tiles crus, (w, h) em celulas, mapa [(tile, hflip, vflip)] ou None)."""
    tiles = malias_decompress(rom, d["tiles"][1])[0]
    if "grid" in d:
        return tiles, d["grid"], None
    m = malias_decompress(rom, d["map"][1])[0]
    w, h = int.from_bytes(m[0:4], "little"), int.from_bytes(m[4:8], "little")
    cells = [int.from_bytes(m[16 + 2 * i:18 + 2 * i], "little") for i in range(w * h)]
    return tiles, (w, h), [(c & 0x3FF, bool(c & 0x400), bool(c & 0x800)) for c in cells]


def palette(rom, at):
    out = []
    for i in range(16):
        c = int.from_bytes(rom[at + 2 * i:at + 2 * i + 2], "little")
        out += [(c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c >> 10 & 31) * 255 // 31]
    return out


def render(rom, d):
    tiles, (w, h), cells = rom_display(rom, d)
    im = Image.new("P", (w * 8, h * 8))
    im.putpalette(palette(rom, d["pal"]))
    px = im.load()
    for cy in range(h):
        for cx in range(w):
            t, hf, vf = (cy * w + cx, False, False) if cells is None else cells[cy * w + cx]
            rows = flip(tile_px(tiles, t), hf, vf)
            for y in range(8):
                for x in range(8):
                    px[cx * 8 + x, cy * 8 + y] = rows[y][x]
    return im


def from_png(path, rom, d):
    """PNG -> (tiles crus, tilemap cru ou None). Confere tamanho e indices."""
    _, (w, h), cells = rom_display(rom, d)
    im = Image.open(path)
    if im.mode != "P" or im.size != (w * 8, h * 8):
        raise SystemExit(f"{path.name}: precisa ser PNG indexado {w * 8}x{h * 8} (veio {im.mode} {im.size})")
    px = im.load()
    grid = []
    for cy in range(h):
        for cx in range(w):
            rows = [[px[cx * 8 + x, cy * 8 + y] for x in range(8)] for y in range(8)]
            if any(v > 15 for row in rows for v in row):
                raise SystemExit(f"{path.name}: indice de cor > 15 na celula ({cx},{cy})")
            grid.append(rows)
    if cells is None:
        return b"".join(px_tile(r) for r in grid), None
    # tiles refeitos: celula igual (ou espelhada) a um tile ja visto reaproveita, como no original
    tiles, seen, out = [], {}, []
    for rows in grid:
        hit = None
        for hf in (False, True):
            for vf in (False, True):
                key = px_tile(flip(rows, hf, vf))
                if key in seen:
                    hit = (seen[key], hf, vf)
                    break
            if hit:
                break
        if not hit:
            seen[px_tile(rows)] = len(tiles)
            tiles.append(px_tile(rows))
            hit = (len(tiles) - 1, False, False)
        t, hf, vf = hit
        out.append(t | hf << 10 | vf << 11 | 0xF000)
    if len(tiles) > d["max_tiles"]:
        raise SystemExit(f"{path.name}: {len(tiles)} tiles diferentes (cabem {d['max_tiles']} na VRAM)")
    m = bytearray((w).to_bytes(4, "little") + (h).to_bytes(4, "little") + (16).to_bytes(4, "little")
                  + (18).to_bytes(4, "little"))
    for c in out:
        m += c.to_bytes(2, "little")
    return b"".join(tiles), bytes(m)


def same_as_rom(path, rom, d):
    return Image.open(path).convert("P").tobytes() == render(rom, d).tobytes()


# ---------------------------------------------------------------- build
def install(tree, folder=UI):
    """PNGs editados da pasta na arvore; devolve os displays trocados. Sem a pasta (ou tudo igual a ROM), nada muda."""
    if not folder.exists():
        return []
    rom = (tree / "baserom.gba").read_bytes()
    labels = []   # (rotulo, bytes comprimidos)
    changed = []
    for name, d in DISPLAYS.items():
        path = folder / f"{name}.png"
        if not path.exists() or same_as_rom(path, rom, d):
            continue
        tiles, tmap = from_png(path, rom, d)
        labels.append((d["tiles"][0], malias_compress(tiles)))
        if tmap is not None:
            labels.append((d["map"][0], malias_compress(tmap)))
        changed.append(name)
    if folder.name == "ui" and (folder.parent / "ui_referencia").is_dir():   # telas por camada de uma traducao
        import ui_layers_build
        layers, report = ui_layers_build.labels(rom, folder.parent, ui_layers_build.label_names(tree))
        labels = [x for x in labels if x[0] not in layers] + list(layers.items())
        changed += report
        ui_layers_build.cross_icons(tree, ui_layers_build.cross_art(rom, folder.parent))
        if "gShopBuyPartTypeText" in layers:
            ui_layers_build.shop_buffer(tree)
        if ui_layers_build.skill_name(tree, folder.parent):
            changed.append("nome da habilidade")
    if not labels:
        return []
    stubs = {s: s.read_text(encoding="utf-8") for d in ("data", "graphics", "sound") for s in (tree / d).glob("*.s")}
    for lab, _ in labels:
        old = f"{TAB}.global {lab}{NL}{lab}:"
        stub = next((s for s, t in stubs.items() if old in t), None)
        if stub is None:
            raise SystemExit(f"ui_gfx_build: rotulo {lab} nao achado em data/, graphics/ nem sound/")
        stubs[stub] = stubs[stub].replace(old, f"{TAB}.global sOrig_{lab}{NL}sOrig_{lab}:")
    for s, t in stubs.items():
        if s.read_text(encoding="utf-8") != t:
            s.write_text(t, encoding="utf-8")
    a = [f"{TAB}.section .rodata", "", "@ gerado por tools/ui_gfx_build.py a partir de PNGs editados (nao editar)"]
    for lab, data in labels:
        a += [f"{TAB}.align 2", f"{TAB}.global {lab}", f"{lab}:"]
        a += [f"{TAB}.byte " + ", ".join(str(v) for v in data[i:i + 32]) for i in range(0, len(data), 32)]
    (tree / "asm/ui_project.s").write_text(NL.join(a) + NL, encoding="utf-8")
    ld = tree / "ld_script.ld"
    t = ld.read_text(encoding="utf-8")
    obj = "build/asm/ui_project.o(.rodata);"
    if obj not in t:
        anchor = "build/asm/maps_area_tables.o(.rodata);"
        assert anchor in t, "ld_script sem maps_area_tables (rode tools/maps_build.py --asm antes)"
        ld.write_text(t.replace(anchor, f"{anchor}{NL}        {obj}", 1), encoding="utf-8")
    return changed


LEIAME = """Telas em tile do jogo (tools/ui_gfx_build.py). Edite os PNG num editor que preserve a paleta indexada
(Aseprite, GraphicsGale, GIMP em modo Indexado): indice 0 = transparente, so as 16 cores da paleta.
Nao mude o tamanho da imagem. PNG igual ao original nao muda nada na build; apague os que nao for editar se quiser.

menu_medawatch/item/veiculos/salvar: 96x16, rotulos do menu de campo (START). O cursor fica a esquerda.
menu_dinheiro: 72x32, caixa do dinheiro (os numeros sao sprites, desenhados por cima).
menu_dinheiro_meio: quadro do meio da animacao de abrir a caixa (2 frames); acompanhe o menu_dinheiro.

Build: py -3.12 tools/decomp_build.py --level navi --screens <pasta em data/story, ou caminho absoluto>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract", nargs="?", const=str(UI))
    ap.add_argument("--check", nargs="?", const=str(UI))
    ap.add_argument("--rom", default=str(ROOT / "motor/baserom.gba"))
    a = ap.parse_args()
    rom = Path(a.rom).read_bytes()
    if a.extract:
        out = Path(a.extract)
        out.mkdir(parents=True, exist_ok=True)
        for name, d in DISPLAYS.items():
            render(rom, d).save(out / f"{name}.png")
            # ida e volta: o PNG gera exatamente os tiles do jogo (grade) / a mesma imagem (tilemap)
            tiles, tmap = from_png(out / f"{name}.png", rom, d)
            if tmap is None:
                assert tiles == rom_display(rom, d)[0], name
        (out / "LEIAME.txt").write_text(LEIAME, encoding="utf-8")
        print(f"{len(DISPLAYS)} telas -> {out}")
    if a.check:
        folder = Path(a.check)
        for name, d in DISPLAYS.items():
            p = folder / f"{name}.png"
            if not p.exists():
                continue
            tiles, tmap = from_png(p, rom, d)
            data = malias_compress(tiles)
            assert malias_decompress(data, 0)[0] == tiles, f"{name}: compressor nao volta"
            print(f"  {name}: {'igual a ROM' if same_as_rom(p, rom, d) else 'EDITADO'}; {len(tiles) // 32} tiles, "
                  f"{len(data)} B comprimido")


if __name__ == "__main__":
    main()
