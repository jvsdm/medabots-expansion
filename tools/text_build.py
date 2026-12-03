"""text_build.py - Falas novas do projeto (M4 do pc/research/MAPAS_EVENTOS_PLANO.md).

O jogo tem 16 bancos de fala em gTextBankTables (o roteiro diz `Show_Message_A bank=N, id=M`: banco N = indice da
tabela; o byte no roteiro e N + 2). Os bancos do projeto ficam em data/story/text/bank_NN.json (NN = 16, 17...) e
entram como bancos novos: a build monta uma gTextBankTables nova (os 16 do jogo + os do projeto) em asm/text_project.s.
O lugar antigo fica como sOrig_gTextBankTables, porque ponteiros do jogo para o texto logo depois da tabela usam
esse rotulo + deslocamento. Os textos do jogo nao mudam.

bank_NN.json: {"bank": NN, "messages": ["texto", ...]}; o id da fala e a posicao na lista.
Texto: caracteres da fonte do jogo (tools/medarom.py ENCODING) e os codigos
    |  nova linha (FD)          ||  nova caixa, espera o botao (FC)
    <FB 00 44 00>  bytes crus em hex (ex.: cabecalho de quem fala, como nas falas do jogo)
O fim (FF 00: fim da fala, espera o botao) entra sozinho.

Uso: python tools/text_build.py --check            confere os textos (caracteres e codigos)
     python tools/text_build.py --show 16 0        mostra os bytes de uma fala
"""
import argparse
import json
import re
from pathlib import Path

from medarom import ENCODING

ROOT = Path(__file__).resolve().parents[1]
TEXT = ROOT / "data/story/text"
NL, TAB = chr(10), chr(9)
GAME_BANKS = 16
TABLE_AT = 0x47E45C                  # gTextBankTables (USA)
_ENC = {c: i for i, c in enumerate(ENCODING)}
_ENC["$"] = 0x4C                     # na fonte da USA o 0x4C e o cifrao (ENCODING diz £, o da EU)
GAME_TEXT = ROOT / "data/story/text_game"   # falas do jogo editadas (tools/text_game.py --extract)
ARGS = {0xF7: 1, 0xF9: 1, 0xFA: 1, 0xFB: 3}  # codigos com argumento (src/text/message.c); FF = fim + modo
# Tabelas de texto fora dos bancos de fala (menus, ajuda, itens, luta, Medalink, corrida...): listas de ponteiros do
# jogo, (rotulo da decomp, endereco da lista na USA, entradas, fim). Fim "FE" = nome (termina em FE); "FF" = mensagem
# (termina em FF modo). gMedabotNames / gMedapartNames ficam de fora: a build as monta dos JSON dos bots.
TABLES = (
    ("gMenuMessages", 0x3B53F8, 23, "FF"),
    ("gMedalNames", 0x3B6410, 34, "FE"),
    ("gAttributeNames", 0x3B656C, 27, "FE"),
    ("gAttributeHelpMessages", 0x3B69C8, 27, "FF"),
    ("gAbilityHelpMessages", 0x3B6E24, 26, "FF"),
    ("gSkillTypeNames", 0x3B6EC8, 8, "FE"),
    ("gSkillTypeHelpMessages", 0x3B70AC, 8, "FF"),
    ("gMedaforceNames", 0x3B7338, 52, "FE"),
    ("gMedaforceDescMessages", 0x3B7C00, 53, "FF"),
    ("gMedaforceTypeHelpMessages", 0x3B7F40, 5, "FF"),
    ("gMedaforceSkillHelpMessages", 0x3B8170, 8, "FF"),
    ("gRotationActionMessages", 0x3B825C, 8, "FF"),
    ("gSkillNames", 0x3BE6E8, 60, "FE"),
    ("gMedapartsHelpMessages", 0x3BD884, 11, "FF"),
    ("gMedapartDetailHelpMessages", 0x3BE3E4, 60, "FF"),
    ("gMedapartLegDetailHelpMessages", 0x3BE92C, 7, "FF"),
    ("gLegTypeNames", 0x3BE97C, 7, "FE"),
    ("gBattlefieldNames", 0x3BE9E8, 11, "FE"),
    ("gOpponentPreBattleMessages", 0x3C2BBC, 96, "FF"),
    ("gOpponentAfterBattleMessages", 0x3C3984, 96, "FF"),
    ("gOpponentNames", 0x3C3F38, 96, "FE"),
    ("gCommandRingNames", 0x3C466C, 6, "FE"),
    ("gBattleMenuTexts", 0x3C4A10, 128, "FE"),
    ("gBattleMessages", 0x3C65C4, 176, "FF"),
    ("gPartKindNames", 0x3C6DE8, 4, "FE"),
    ("gLinkMessages", 0x3CF3B0, 32, "FF"),
    ("gScriptItemMessages", 0x47E8C4, 33, "FF"),
    ("gItemNames", 0x484444, 64, "FE"),
    ("gItemDescriptions", 0x4851CC, 64, "FF"),
    ("gTownMapPlaceNames", 0x485504, 10, "FF"),
    ("gSystemMessages", 0x485788, 19, "FF"),
    ("gLinkMenuMessages", 0x485BD8, 28, "FF"),
    ("gRaceMessages", 0x4864E8, 31, "FF"),
    ("gStoryIntroTexts", 0x486EEC, 12, "FF"),
    ("gWeeklyMessages", 0x4872DC, 19, "FF"),
    ("gTextTable", 0x414968, 248, "FF"),          # falas soltas (teste/itens; "How are you?", "Yes or No?")
    ("gRoomExitMessages", 0x411D54, 202, "FF"),   # falas de porta/objeto do campo (src/field/field_update.c)
)


def encode(s, where=""):
    out = bytearray()
    for tok in re.split(r"(<[0-9A-Fa-f ]+>|\|\||\|)", s):
        if not tok:
            continue
        if tok == "||":
            out.append(0xFC)
        elif tok == "|":
            out.append(0xFD)
        elif tok.startswith("<"):
            out += bytes.fromhex(tok[1:-1])
        else:
            for c in tok:
                if c not in _ENC:
                    raise SystemExit(f"{where}: caractere sem glifo na fonte do jogo: {c!r} em {s!r}")
                out.append(_ENC[c])
    return bytes(out) + b"\xFF\x00"        # FF modo: fim da fala; modo 0 = espera A/B (src/text/message.c)


# nome com limite conhecido de letras (copiado para um buffer fixo): passar disso e erro
NAME_LIMIT = {"gOpponentNames": 0x11}   # copy_bytes(gOpponentNames[...], textBuf, 0x12) em prebattle.c / action_phase.c


def portraits(banks, path):
    """Trocas de retrato do projeto (data/story/text_portraits.json, a mesma do characters_build) nas falas de bancos
    do jogo que vem de arquivo: o characters_build troca na copia do baserom, que essas falas nao usam mais."""
    if not path.exists():
        return
    edited = dict(banks)
    for r in json.loads(path.read_text(encoding="utf-8"))["portraits"]:
        if r["bank"] not in edited:
            continue
        msgs = edited[r["bank"]]
        old, new = bytes([0xFB, 0, r["from"], 0]), bytes([0xFB, 0, r["to"], 0])
        m = msgs[r["id"]]
        if old not in m and new not in m:
            raise SystemExit(f"text_portraits: fala {r['bank']}/{r['id']} do texto editado sem o retrato {r['from']}")
        msgs[r["id"]] = m.replace(old, new)


def raw_entry(rom, at, end):
    """Bytes de um texto da ROM ate o fim (inclusive): FE (nome) ou FF modo (mensagem)."""
    j = at
    while True:
        c = rom[j]
        if c == 0xFF:
            return bytes(rom[at:j + 2])
        if c == 0xFE and end == "FE":
            return bytes(rom[at:j + 1])
        j += 1 + ARGS.get(c, 0) if c >= 0xF7 else 1


def encode_entry(text, end, where=""):
    """Texto de uma tabela -> bytes: nome termina em FE; mensagem em FF 00, ou no <FF xx> que o texto ja traz no fim."""
    b = encode(text, where)[:-2]
    if end == "FE":
        return b + b"\xFE"
    return b if re.search(r"<FF [0-9A-Fa-f]{2}>$", text) else b + b"\xFF\x00"


def table_slots(rom, at, count):
    """Enderecos (arquivo) dos textos de uma tabela."""
    import struct
    return [struct.unpack_from("<I", rom, at + 4 * i)[0] - 0x08000000 for i in range(count)]


def load_game_tables(folder):
    """data/story/text_game/tables/<rotulo>.json -> {rotulo: [bytes]} (tools/text_game.py --extract)."""
    spec = {t[0]: t for t in TABLES}
    out = {}
    for f in sorted(Path(folder).glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if d["table"] not in spec:
            raise SystemExit(f"{f.name}: tabela {d['table']} nao conhecida (tools/text_build.py TABLES)")
        label, _at, count, end = spec[d["table"]]
        if len(d["messages"]) != count:
            raise SystemExit(f"{f.name}: {label} tem {count} entradas, veio {len(d['messages'])} (nao da para "
                             "acrescentar nem tirar: o jogo le pelo indice)")
        out[label] = [encode_entry(m, end, f"{f.name}[{i}]") for i, m in enumerate(d["messages"])]
    return out


def load_banks(text=TEXT):
    banks = []
    for f in sorted(text.glob("bank_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        banks.append((d["bank"], [encode(m, f"{f.name}[{i}]") for i, m in enumerate(d["messages"])]))
    banks.sort()
    want = list(range(GAME_BANKS, GAME_BANKS + len(banks)))
    if [b for b, _ in banks] != want:
        raise SystemExit(f"bancos do projeto precisam ser {want} (sem buraco), veio {[b for b, _ in banks]}")
    if banks and banks[-1][0] + 2 > 0xFF:
        raise SystemExit("banco passa de 253")
    return banks


def load_game_banks(folder=GAME_TEXT):
    """data/story/text_game/bank_NN.json (NN = 00..15) -> [(banco, [bytes das falas])]: substituem os bancos do jogo."""
    out = []
    for f in sorted(Path(folder).glob("bank_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not 0 <= d["bank"] < GAME_BANKS:
            raise SystemExit(f"{f.name}: banco {d['bank']} nao e do jogo (0..{GAME_BANKS - 1})")
        out.append((d["bank"], [encode(m, f"{f.name}[{i}]") for i, m in enumerate(d["messages"])]))
    return sorted(out)


def install(tree, text=TEXT, game_text=None, portraits_json=None):
    """asm/text_project.s com a gTextBankTables nova: bancos do projeto (16..) e bancos do jogo editados (game_text,
    tools/text_game.py); textos editados das outras tabelas (game_text/tables) entram como rotulos novos e a linha do
    ponteiro no .tsv passa a apontar para eles (so os que mudaram). Sem nada disso, nada muda na arvore."""
    banks = load_banks(text) if text.exists() else []
    game_banks = load_game_banks(game_text) if game_text and Path(game_text).exists() else []
    portraits(game_banks, Path(portraits_json) if portraits_json else Path(text).parent / "text_portraits.json")
    tables = load_game_tables(Path(game_text) / "tables") if game_text and (Path(game_text) / "tables").exists() else {}
    out = tree / "asm/text_project.s"
    # textos das tabelas que mudaram em relacao a ROM: endereco do ponteiro -> (rotulo novo, bytes)
    redirect = {}
    if tables:
        rom = (tree / "baserom.gba").read_bytes()
        longer = {}
        for label, at, count, end in TABLES:
            if label not in tables:
                continue
            for i, (p, new) in enumerate(zip(table_slots(rom, at, count), tables[label])):
                old = raw_entry(rom, p, end)
                if new != old:
                    if end == "FE" and len(new) > len(old):
                        longer[label] = longer.get(label, 0) + 1
                    if label in NAME_LIMIT and len(new) - 1 > NAME_LIMIT[label]:
                        raise SystemExit(f"{label}[{i}]: {len(new) - 1} letras, o jogo so copia {NAME_LIMIT[label]}")
                    redirect[at + 4 * i] = (f"sGameTable_{label}_{i}", new)
        if longer:
            print("  nomes maiores que os do jogo (conferir se cabem na tela): "
                  + ", ".join(f"{k} {v}" for k, v in longer.items()))
        print(f"  tabelas de texto editadas: {len(tables)} arquivos, {len(redirect)} textos diferentes da ROM")
    if not banks and not game_banks and not redirect:
        if out.exists():
            out.unlink()
        return 0
    a = [f"{TAB}.section .rodata", "", "@ gerado por tools/text_build.py a partir de data/story/text e text_game (nao editar)"]
    if banks or game_banks:
        # entradas do jogo: os simbolos do .tsv do bloco (gTextTable+deslocamento)
        tsv = next(t for t in (tree / "config/data_ptrs").glob("*.tsv") if f"{TABLE_AT + 0x08000000:08X}{TAB}" in
                   t.read_text(encoding="utf-8"))
        ptr = {int(l.split(TAB)[0], 16) - 0x08000000: l.split(TAB)[1] for l in tsv.read_text(encoding="utf-8").split(NL)
               if l and not l.startswith("#")}
        game = [ptr[TABLE_AT + 4 * i] for i in range(GAME_BANKS)]
        # rotulo antigo -> sOrig_ (no bloco e nos ponteiros rotulo+deslocamento)
        stub = next(s for s in (tree / "data").glob("*.s") if "gTextBankTables:" in s.read_text(encoding="utf-8")
                    or "sOrig_gTextBankTables:" in s.read_text(encoding="utf-8"))
        s = stub.read_text(encoding="utf-8")
        if f"{NL}gTextBankTables:" in s:
            stub.write_text(s.replace(f"{TAB}.global gTextBankTables{NL}gTextBankTables:",
                                      f"{TAB}.global sOrig_gTextBankTables{NL}sOrig_gTextBankTables:"), encoding="utf-8")
            for t in (tree / "config/data_ptrs").glob("*.tsv"):
                x = t.read_text(encoding="utf-8")
                if f"{TAB}gTextBankTables+" in x:
                    t.write_text(x.replace(f"{TAB}gTextBankTables+", f"{TAB}sOrig_gTextBankTables+"), encoding="utf-8")
        a += [f"{TAB}.align 2", f"{TAB}.global gTextBankTables", "gTextBankTables:"]
        edited = dict(game_banks)
        a += [f"{TAB}.4byte {f'sGameTextBank{i}' if i in edited else g}" for i, g in enumerate(game)]
        a += [f"{TAB}.4byte sProjectTextBank{b}" for b, _ in banks]
        for b, msgs in game_banks:
            a += [f"sGameTextBank{b}:"] + [f"{TAB}.4byte sGameText{b}_{i}" for i in range(len(msgs))] + [f"{TAB}.4byte 0"]
            for i, m in enumerate(msgs):
                a += [f"sGameText{b}_{i}:", f"{TAB}.byte " + ", ".join(str(v) for v in m)]
            a.append(f"{TAB}.align 2")
        for b, msgs in banks:
            # termina com 0, como as tabelas do jogo (o leitor de falas do WPF para no ponteiro zero)
            a += [f"sProjectTextBank{b}:"] + [f"{TAB}.4byte sProjectText{b}_{i}" for i in range(len(msgs))] + [f"{TAB}.4byte 0"]
            for i, m in enumerate(msgs):
                a += [f"sProjectText{b}_{i}:", f"{TAB}.byte " + ", ".join(str(v) for v in m)]
            a.append(f"{TAB}.align 2")
    if redirect:
        for _at, (sym, data) in sorted(redirect.items()):
            a += [f"{TAB}.global {sym}", f"{sym}:", f"{TAB}.byte " + ", ".join(str(v) for v in data)]
        a.append(f"{TAB}.align 2")
        keys = {f"{at + 0x08000000:08X}": sym for at, (sym, _d) in redirect.items()}
        done = set()
        for t in (tree / "config/data_ptrs").glob("*.tsv"):
            lines = t.read_text(encoding="utf-8").split(NL)
            new = []
            for l in lines:
                k = l.split(TAB)[0]
                if k in keys and not l.startswith("#"):
                    l = f"{k}{TAB}{keys[k]}"
                    done.add(k)
                new.append(l)
            if new != lines:
                t.write_text(NL.join(new), encoding="utf-8")
        # tabela que o maps_build monta (gRoomExitMessages em asm/maps_area_data.s): ponteiros em .4byte logo depois
        # do rotulo, um por entrada; troca o i-esimo
        left = {k for k in keys if k not in done}
        for label, at, count, _end in TABLES:
            mine = {f"{at + 4 * i + 0x08000000:08X}": i for i in range(count)}
            todo = left & set(mine)
            if not todo:
                continue
            asm = next((f for f in (tree / "asm").glob("*.s") if f"{NL}{label}:{NL}" in f.read_text(encoding="utf-8")),
                       None)
            if asm is None:
                continue
            lines = asm.read_text(encoding="utf-8").split(NL)
            j = lines.index(f"{label}:") + 1
            if not all(lines[j + i].startswith(f"{TAB}.4byte ") for i in range(count)):
                raise SystemExit(f"{asm.name}: {label} sem os {count} ponteiros .4byte logo depois do rotulo")
            for k in todo:
                lines[j + mine[k]] = f"{TAB}.4byte {keys[k]}"
                done.add(k)
            asm.write_text(NL.join(lines), encoding="utf-8")
        if len(done) != len(keys):
            raise SystemExit(f"ponteiros de texto fora do .tsv e do asm: {sorted(set(keys) - done)}")
    out.write_text(NL.join(a) + NL, encoding="utf-8")
    ld = tree / "ld_script.ld"
    t = ld.read_text(encoding="utf-8")
    obj = "build/asm/text_project.o(.rodata);"
    if obj not in t:
        anchor = "build/asm/maps_area_tables.o(.rodata);"
        assert anchor in t, "ld_script sem maps_area_tables (rode tools/maps_build.py --asm antes)"
        ld.write_text(t.replace(anchor, f"{anchor}{NL}        {obj}", 1), encoding="utf-8")
    return sum(len(m) for _, ms in banks + game_banks for m in ms) + sum(len(d) for _s, d in redirect.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default=str(TEXT))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--show", nargs=2, type=int)
    a = ap.parse_args()
    banks = dict(load_banks(Path(a.text)))
    if a.check:
        print(f"{len(banks)} bancos do projeto: " + ", ".join(f"{b} ({len(m)} falas)" for b, m in banks.items()))
    if a.show:
        print(banks[a.show[0]][a.show[1]].hex(" "))


if __name__ == "__main__":
    main()
