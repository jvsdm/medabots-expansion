"""text_game.py - Extrai o texto do jogo da ROM USA para editar e substituir: os 16 bancos de fala (gTextBankTables)
e as tabelas de texto de fora deles (menus, ajuda, medalhas, Medaforces, golpes, itens, luta, Medalink, corrida, ...;
lista em tools/text_build.py TABLES).

O texto e do jogo: nao vai para o repositorio. Quem quer traduzir ou mudar as falas roda o extrator na propria ROM,
edita os .json e a build (tools/text_build.py, chamado pelo decomp_expand) usa os bancos editados no lugar dos do
jogo. Banco sem arquivo fica o do jogo.

Pasta: data/story/text_game/bank_00.json ... bank_15.json, {"bank": N, "messages": ["texto", ...]}; o id da fala e a
posicao na lista (o mesmo `Show_Message_A bank=N, id=M` dos roteiros).
Tabelas: data/story/text_game/tables/<rotulo da decomp>.json, {"table": rotulo, "end": "FE" ou "FF", "messages": [...]};
o numero de entradas e fixo (o jogo le pelo indice). "FE" = nome (o fim FE entra sozinho; nome maior que o original
pode nao caber no espaco da tela); "FF" = mensagem. Na build so os textos que mudaram trocam de lugar.
gMedabotNames / gMedapartNames nao entram: nomes de bot e peca vem dos JSON dos bots.
Texto no formato de data/story/text:
caracteres da fonte (tools/medarom.py ENCODING; 0x4C = $ na USA, aceita $ ou £) e os codigos
    |  nova linha (FD)     ||  nova caixa, espera o botao (FC)
    <FB 00 44 00>  bytes crus (retrato de quem fala, esperas F7/FA n, variavel F9 n, fonte italica F8 ...)
    <FF 02>        fim com outro modo (o fim normal, FF 00, entra sozinho)
Com a fonte com acentos (data/story/font) da para usar os acentos da ENCODING.

Uso:
  py -3.12 tools/text_game.py --extract [--rom ROM_USA] [--out data/story/text_game]
  py -3.12 tools/text_game.py --check [PASTA]      confere a pasta (caracteres, codigos, numero de falas por banco)
"""
import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from medarom import ENCODING  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/story/text_game"
ROM = ROOT / "Medabots - Rokusho (USA).gba"   # sem ela, a ROM USA achada pelo SHA1 em roms/ (tools/roms.py)
TABLE_AT = 0x47E45C      # gTextBankTables (USA)
BANKS = 16
ARGS = {0xF7: 1, 0xF9: 1, 0xFA: 1, 0xFB: 3}   # codigos com argumento (src/text/message.c); FF = fim + modo
import text_build  # noqa: E402
CHARS = ENCODING[:0x4C] + "$" + ENCODING[0x4D:]  # na fonte da USA o 0x4C e o cifrao


def bank_messages(rom, bank):
    """Enderecos (arquivo) das falas de um banco: a lista de ponteiros termina no primeiro que nao e da ROM."""
    at = struct.unpack_from("<I", rom, TABLE_AT + 4 * bank)[0] - 0x08000000
    out = []
    while True:
        p = struct.unpack_from("<I", rom, at + 4 * len(out))[0]
        if not 0x08000000 <= p < 0x09000000:
            return out
        out.append(p - 0x08000000)


def raw_message(rom, at):
    """Bytes de uma fala ate o FF modo (inclusive)."""
    j = at
    while True:
        c = rom[j]
        if c == 0xFF:
            return bytes(rom[at:j + 2])
        j += 1 + ARGS.get(c, 0) if c >= 0xF7 else 1


def decode(raw):
    """Bytes da fala -> texto do projeto. Codigo que ficaria ambiguo (| ao lado de ||) sai cru."""
    out = []
    i, n = 0, len(raw)
    while i < n:
        c = raw[i]
        if c == 0xFF:
            if raw[i + 1] != 0 or i + 2 != n:
                out.append(f"<FF {raw[i + 1]:02X}>")
            break
        if c in (0xFC, 0xFD):
            out.append("||" if c == 0xFC else "|")
            i += 1
            continue
        if c >= 0x80:
            k = 1 + ARGS.get(c, 0)
            out.append("<" + " ".join(f"{b:02X}" for b in raw[i:i + k]) + ">")
            i += k
            continue
        out.append(CHARS[c])
        i += 1
    # | e || colados viram ambiguos ("|||"): refaz essas sequencias com os bytes crus
    text = "".join(out)
    if "|||" in text:
        text = "".join("<FC>" if t == "||" else "<FD>" if t == "|" else t for t in out)
    return text


def extract(rom_path, out_dir):
    rom = Path(rom_path).read_bytes()
    if rom[0xA0:0xAC] != b"MEDABOTSRKSV" or rom[0xAF:0xB0] != b"E":
        raise SystemExit(f"{rom_path}: precisa ser a Medabots - Rokusho Version (USA)")
    out_dir.mkdir(parents=True, exist_ok=True)
    total = 0
    for b in range(BANKS):
        msgs = []
        for k, at in enumerate(bank_messages(rom, b)):
            raw = raw_message(rom, at)
            text = decode(raw)
            enc = text_build.encode(text, f"banco {b} fala {k}")
            want = raw if raw.endswith(b"\xFF\x00") else raw + b"\xFF\x00"
            if enc != want:
                raise SystemExit(f"banco {b} fala {k}: ida e volta nao bate\n  {raw.hex(' ')}\n  {enc.hex(' ')}")
            msgs.append(text)
        (out_dir / f"bank_{b:02d}.json").write_text(
            json.dumps({"bank": b, "messages": msgs}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        total += len(msgs)
    print(f"{total} falas em {BANKS} bancos -> {out_dir} (ida e volta conferida byte a byte)")
    tdir = out_dir / "tables"
    tdir.mkdir(exist_ok=True)
    total = 0
    for label, at, count, end in text_build.TABLES:
        msgs = []
        for k, p in enumerate(text_build.table_slots(rom, at, count)):
            raw = text_build.raw_entry(rom, p, end)
            text = decode(raw[:-1] + bytes([0xFF, 0]) if end == "FE" else raw)
            if text_build.encode_entry(text, end, f"{label}[{k}]") != raw:
                raise SystemExit(f"{label}[{k}]: ida e volta nao bate: {raw.hex(' ')}")
            msgs.append(text)
        (tdir / f"{label}.json").write_text(
            json.dumps({"table": label, "end": end, "messages": msgs}, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
        total += len(msgs)
    print(f"{total} textos em {len(text_build.TABLES)} tabelas -> {tdir} (ida e volta conferida byte a byte)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract", action="store_true")
    ap.add_argument("--rom")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--check", nargs="?", const=str(OUT))
    a = ap.parse_args()
    if a.extract:
        rom = a.rom or (ROM if ROM.exists() else None)
        if rom is None:
            from roms import rom_path
            rom = rom_path("rokusho_us")
        extract(rom, Path(a.out))
    if a.check:
        banks = text_build.load_game_banks(Path(a.check))
        print(f"{len(banks)} bancos do jogo editaveis: " + ", ".join(f"{b} ({len(m)})" for b, m in banks))
        tables = text_build.load_game_tables(Path(a.check) / "tables")
        print(f"{len(tables)} tabelas editaveis: " + ", ".join(f"{t} ({len(m)})" for t, m in tables.items()))


if __name__ == "__main__":
    main()
