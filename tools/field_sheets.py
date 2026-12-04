"""field_sheets.py - Folhas de sprite do campo (NPCs): exportar as do 2 Core em PNG e montar folhas novas de PNG.

Formato do jogo (src/field/area_graphics.c): gFieldSpriteTiles[id] = LZ77 de 0x900 bytes (72 tiles 4bpp) e
gFieldSpritePalettes[id] = 16 cores (32 B); 336 ids, 147 usados na USA (+ o 97 so na J, ja trazido em
data/story/characters_new.json). Uma folha = 12 quadros de 16x24 (2x3 tiles, linha a linha): 0-2 costas, 3-5 frente,
6-11 lado. A lista de folhas da area (sprites.json) usa codigos: ate 0xBF e o proprio id; 0xC0-0xCF e 0xD0-0xFE sao
especiais (folha do bot pelo genero, variantes), entao folha nova precisa de id livre <= 0xBF.

PNG de folha: 192x24 (os 12 quadros lado a lado), indexado com ate 16 cores (indice 0 = transparente) ou RGBA com
ate 15 cores opacas (transparente = alfa 0).

Folhas novas: o PNG em art/field_sheets/novas/<nome>.png e uma linha em data/story/field_sheets.json
  {"sheets": [{"id": 97, "nome": "henry", "png": "art/field_sheets/novas/henry.png"}]}
tools/characters_build.py le esse arquivo junto com os field_sheet de characters_new.json.

Uso:
  python tools/field_sheets.py --export        art/field_sheets/core/NNN.png + _todas.png (folha-resumo com ids)
  python tools/field_sheets.py --livres        ids livres utilizaveis (<= 0xBF)
  python tools/field_sheets.py --check         ida e volta PNG -> folha nas 148 do jogo
  python tools/field_sheets.py --png X.png     converte e confere um PNG (tamanho, cores)
  python tools/field_sheets.py --nova NOME X.png [--id N]   folha nova: confere o PNG, copia para
                                               art/field_sheets/novas/NOME.png e registra (id livre ou o dado)
                                               em data/story/field_sheets.json; imprime "ok id N NOME" (WPF: New field sheet)
"""
import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from codecs_gba import lz77_decompress, lz77_store  # noqa: E402

GBA = 0x08000000
U_TILES, U_PALS = 0x3F80F4, 0x3F8634          # gFieldSpriteTiles / gFieldSpritePalettes (Rokusho USA)
J_TILES, J_PALS = 0x3F2CBC, 0x3F31FC          # idem na Medarot 2 Core Kuwagata (J)
SHEETS, SHEET_BYTES, MAX_DIRECT = 336, 0x900, 0xBF
FRAMES, FW, FH = 12, 2, 3
CORE_DIR = ROOT / "art/field_sheets/core"
NEW_DIR = ROOT / "art/field_sheets/novas"
REGISTRY = ROOT / "data/story/field_sheets.json"


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def roms():
    from roms import rom_bytes
    usa = (__import__("paths").DECOMP / "baserom.gba").read_bytes()
    try:
        j = rom_bytes("core_kuwagata_j")
    except Exception:
        j = None
    return usa, j


def game_sheet(i, usa, j):
    """(tiles 0x900 B, paleta 32 B, origem) da folha i do jogo, ou None."""
    for rom, t, p, src in ((usa, U_TILES, U_PALS, "usa"), (j, J_TILES, J_PALS, "j")):
        if rom is None or not u32(rom, t + 4 * i):
            continue
        tiles = lz77_decompress(rom, u32(rom, t + 4 * i) - GBA)[0][:SHEET_BYTES]
        return tiles, rom[u32(rom, p + 4 * i) - GBA:][:32], src
    return None


def colors(pal):
    return [((c & 31) << 3, (c >> 5 & 31) << 3, (c >> 10 & 31) << 3) for c in struct.unpack("<16H", pal)]


def to_png(tiles, pal):
    from PIL import Image
    img = Image.new("P", (FRAMES * FW * 8, FH * 8), 0)
    flat = []
    for c in colors(pal):
        flat += list(c)
    img.putpalette(flat + [0] * (768 - len(flat)))
    px = img.load()
    for f in range(FRAMES):
        for k in range(FW * FH):
            t = tiles[(f * FW * FH + k) * 32:(f * FW * FH + k + 1) * 32]
            ox, oy = f * FW * 8 + (k % FW) * 8, (k // FW) * 8
            for y in range(8):
                for x in range(8):
                    px[ox + x, oy + y] = (t[y * 4 + x // 2] >> (4 * (x & 1))) & 15
    img.info["transparency"] = 0
    return img


def from_png(path):
    """PNG 192x24 -> (tiles 0x900 B, paleta 32 B). Indexado: usa os indices; RGBA: monta a paleta (0 = transparente)."""
    from PIL import Image
    img = Image.open(path)
    if img.size != (FRAMES * FW * 8, FH * 8):
        raise SystemExit(f"{path}: precisa ter {FRAMES * FW * 8}x{FH * 8} (12 quadros de 16x24), tem {img.size}")
    if img.mode == "P":
        idx = list(img.get_flattened_data()) if hasattr(img, 'get_flattened_data') else list(img.getdata())
        if max(idx) > 15:
            raise SystemExit(f"{path}: indice de cor {max(idx)} > 15 (ate 16 cores, 0 = transparente)")
        raw = img.getpalette()[:48]
        raw += [0] * (48 - len(raw))
        cols = [tuple(raw[3 * k:3 * k + 3]) for k in range(16)]
    else:
        rgba = list(img.convert("RGBA").getdata())
        cols, idx = [(0, 0, 0)], []
        for r, g, b, a in rgba:
            if a < 128:
                idx.append(0)
                continue
            c = (r & 0xF8, g & 0xF8, b & 0xF8)
            if c not in cols[1:]:
                cols.append(c)
            idx.append(cols.index(c, 1))
        if len(cols) > 16:
            raise SystemExit(f"{path}: {len(cols) - 1} cores opacas (maximo 15 + transparente)")
        cols += [(0, 0, 0)] * (16 - len(cols))
    w = FRAMES * FW * 8
    tiles = bytearray(SHEET_BYTES)
    for f in range(FRAMES):
        for k in range(FW * FH):
            ox, oy = f * FW * 8 + (k % FW) * 8, (k // FW) * 8
            base = (f * FW * FH + k) * 32
            for y in range(8):
                for x in range(0, 8, 2):
                    lo, hi = idx[(oy + y) * w + ox + x], idx[(oy + y) * w + ox + x + 1]
                    tiles[base + y * 4 + x // 2] = lo | hi << 4
    pal = b"".join(struct.pack("<H", (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10) for r, g, b in cols)
    return bytes(tiles), pal


def sheet_blobs(path):
    """PNG -> (LZ77 da folha, paleta) no formato que o jogo carrega."""
    tiles, pal = from_png(path)
    return lz77_store(tiles), pal


def registry(path=None):
    path = path or REGISTRY
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["sheets"]


def export():
    from PIL import Image, ImageDraw
    usa, j = roms()
    CORE_DIR.mkdir(parents=True, exist_ok=True)
    have = []
    for i in range(SHEETS):
        s = game_sheet(i, usa, j)
        if not s:
            continue
        to_png(s[0], s[1]).save(CORE_DIR / f"{i:03d}.png")
        have.append((i, s[2]))
    cols = 4
    rows = (len(have) + cols - 1) // cols
    cw, ch = FRAMES * FW * 8 + 40, FH * 8 + 4
    sheet = Image.new("RGB", (cols * cw, rows * ch), (40, 110, 40))
    dr = ImageDraw.Draw(sheet)
    for n, (i, src) in enumerate(have):
        x, y = (n % cols) * cw, (n // cols) * ch
        dr.text((x + 2, y + 6), f"{i}{'J' if src == 'j' else ''}", fill=(255, 255, 255))
        sheet.paste(Image.open(CORE_DIR / f"{i:03d}.png").convert("RGBA"), (x + 38, y + 2),
                    Image.open(CORE_DIR / f"{i:03d}.png").convert("RGBA"))
    sheet = sheet.resize((sheet.width * 2, sheet.height * 2), Image.Resampling.NEAREST)
    sheet.save(CORE_DIR / "_todas.png")
    print(f"{len(have)} folhas -> {CORE_DIR} (+ _todas.png)")


def free_ids():
    usa, j = roms()
    used = {i for i in range(SHEETS) if game_sheet(i, usa, j)} | {r["id"] for r in registry()}
    return [i for i in range(1, MAX_DIRECT + 1) if i not in used]


def add_sheet(name, png, want=None):
    """Registra uma folha nova: confere o PNG, copia para NEW_DIR/<name>.png, escolhe o id e grava REGISTRY."""
    import re
    import shutil
    if not re.fullmatch(r"[a-z0-9_]{1,32}", name):
        raise SystemExit(f"nome {name!r}: so letras minusculas, numeros e _ (ate 32)")
    reg = json.loads(REGISTRY.read_text(encoding="utf-8")) if REGISTRY.exists() else {"sheets": []}
    if any(r["nome"] == name for r in reg["sheets"]):
        raise SystemExit(f"ja existe uma folha {name!r} em {REGISTRY.relative_to(ROOT)}")
    from_png(png)                                   # tamanho e cores (sai com o erro se nao servir)
    free = free_ids()
    if want is None:
        if not free:
            raise SystemExit("nenhum id livre <= 0xBF")
        want = free[0]
    elif want not in free:
        raise SystemExit(f"id {want} nao esta livre (livres: {free})")
    NEW_DIR.mkdir(parents=True, exist_ok=True)
    dst = NEW_DIR / f"{name}.png"
    if Path(png).resolve() != dst.resolve():
        shutil.copyfile(png, dst)
    reg["sheets"].append({"id": want, "nome": name, "png": dst.relative_to(ROOT).as_posix()})
    REGISTRY.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"ok id {want} {name}")


def check():
    usa, j = roms()
    import tempfile
    ok = n = 0
    with tempfile.TemporaryDirectory() as d:
        for i in range(SHEETS):
            s = game_sheet(i, usa, j)
            if not s:
                continue
            n += 1
            p = Path(d) / f"{i}.png"
            to_png(s[0], s[1]).save(p)
            t, pal = from_png(p)
            lz, _ = sheet_blobs(p)
            m = lambda b: [c & 0x7FFF for c in struct.unpack("<16H", b)]   # bit 15 da cor: o hardware ignora
            ok += t == s[0] and m(pal) == m(s[1]) and lz77_decompress(lz, 0)[0][:SHEET_BYTES] == s[0]
    print(f"ida e volta PNG -> folha: {ok}/{n} iguais (tiles, paleta e LZ77)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--livres", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--png")
    ap.add_argument("--nova", nargs=2, metavar=("NOME", "PNG"))
    ap.add_argument("--id", type=int)
    a = ap.parse_args()
    if a.nova:
        add_sheet(a.nova[0], a.nova[1], a.id)
    if a.export:
        export()
    if a.livres:
        f = free_ids()
        print(f"{len(f)} ids livres <= 0xBF: {f}")
    if a.check:
        check()
    if a.png:
        t, pal = from_png(a.png)
        print(f"{a.png}: ok ({len(t)} B de tiles, paleta {pal.hex()})")


if __name__ == "__main__":
    main()
