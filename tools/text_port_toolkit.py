"""text_port_toolkit.py - Porta um texto do Medabots Romhacking Toolkit (game_text_*.json) para o modelo de
data/story/text_game (tools/text_game.py): os 16 bancos de fala e as tabelas.

O json da Toolkit tem {"tables": {nome: {"ptr_offset", "strings": [{"index", "original", "translation"}]}}}, feito na
ROM europeia (enderecos diferentes da USA). Cada tabela da Toolkit e casada com o banco/tabela nossa do mesmo tamanho
cujo texto original (em ingles) mais bate com o da USA. Entrada sem traducao (vazia ou igual ao original) fica com o
texto da USA.

Tags da Toolkit (Medabots.Rom/Text/MedabotsTextCodec.cs): <NL> = |, <NB> = ||, <PORTRAIT:a,b,c> = <FB a b c>,
<MEM:n> = <F9 n>, <SPEED:n> = <F7 n>, <I> = <F8>, <END:n> = fim FF n, <ENDLST> = FE. A Toolkit le <?> (FA n) sem o
n e grava FA 00: aqui o n volta da fala da USA (o k-esimo <?> recebe o n do k-esimo FA da fala original).
O fim (FF modo / FE) fica sempre o da fala da USA.

Uso: py -3.12 tools/text_port_toolkit.py [--lang pt-BR]
     (le translation/<lang>/toolkit_game_text.json + extra.json, escreve translation/<lang>/text)
     (a pasta de saida comeca como copia do texto extraido da USA, data/story/text_game; rode o --extract antes)
Build (de dentro de Medabots/): py -3.12 tools/decomp_build.py --level navi --text <caminho de translation/<lang>/text>
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# traducoes: <raiz>/<lang>/ (projeto a parte, fora do git: o texto e do jogo); --root troca a raiz
TRANSLATIONS = ROOT.parent / "Medabots-Translation" / "translation"
import argparse
import json
import re
import shutil
import unicodedata

import text_build
from medarom import ENCODING
from text_game import decode

# rotulos desenhados como sprite com a fonte 8x8 (so 0x01-0x4E, sem acento): os acentos saem (a -> a, C -> C)
LABEL_TABLES = ("gMedalNames", "gAttributeNames", "gSkillTypeNames", "gSkillNames", "gLegTypeNames", "gBattlefieldNames",
                "gCommandRingNames", "gItemNames", "gOpponentNames", "gBattleMenuTexts", "gMedaforceNames",
                "gPartKindNames")
CHAR = {c: i for i, c in enumerate(ENCODING)}
CHAR["$"] = 0x4C


def tk_encode(text, fa_args):
    """Texto da Toolkit -> bytes (sem validar o fim). fa_args: valores dos FA da fala original, em ordem."""
    out = bytearray()
    k = 0
    text = re.sub(r"<\?><0x([0-9A-Fa-f]{2})>", lambda m: f"<FA:{int(m.group(1), 16)}>", text)   # FA n lido certo
    for tok in re.split(r"(<[^>]*>)", text):
        if not tok:
            continue
        if tok.startswith("<"):
            cmd = tok[1:-1]
            if cmd == "NL":
                out.append(0xFD)
            elif cmd == "NB":
                out.append(0xFC)
            elif cmd == "I":
                out.append(0xF8)
            elif cmd == "?":
                out += bytes([0xFA, fa_args[min(k, len(fa_args) - 1)] if fa_args else 0])
                k += 1
            elif cmd == "ENDLST":
                out += b"\xFE\x00"
            elif cmd.startswith("PORTRAIT:"):
                out += bytes([0xFB] + [int(x) for x in cmd[9:].split(",")])
            elif cmd.split(":")[0] in ("SPEED", "MEM", "END", "FA"):
                out += bytes([{"SPEED": 0xF7, "MEM": 0xF9, "END": 0xFF, "FA": 0xFA}[cmd.split(":")[0]],
                              int(cmd.split(":")[1])])
            elif re.fullmatch(r"0x[0-9A-Fa-f]{2}", cmd):
                out.append(int(cmd, 16))
            else:
                raise ValueError(f"tag desconhecida {tok}")
        else:
            for c in tok:
                if c not in CHAR:
                    raise ValueError(f"caractere sem glifo: {c!r}")
                out.append(CHAR[c])
    return bytes(out)


def split_end(raw):
    """(corpo, fim): fim = FF modo, FE 00, FE ou vazio."""
    if len(raw) >= 2 and raw[-2] == 0xFF:
        return raw[:-2], raw[-2:]
    if raw.endswith(b"\xFE\x00"):
        return raw[:-2], raw[-2:]
    if raw.endswith(b"\xFE"):
        return raw[:-1], raw[-1:]
    return raw, b""


def fa_args(body):
    """Valores dos FA de um corpo de fala (andando pelos codigos com argumento)."""
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c == 0xFA:
            out.append(body[i + 1])
        i += 1 + text_build.ARGS.get(c, 0) if c >= 0xF7 else 1
    return out


def targets(folder):
    """Nossos bancos e tabelas: [(arquivo, end, [bytes crus da USA com fim])]."""
    out = []
    for f in sorted(folder.glob("bank_*.json")):
        msgs = json.loads(f.read_text(encoding="utf-8"))["messages"]
        # fala com <FF xx> no fim: o FF 00 que o encode acrescenta nao e da ROM
        out.append((f, "BANK", [text_build.encode(m)[:-2] if re.search(r"<FF [0-9A-Fa-f]{2}>$", m)
                                else text_build.encode(m) for m in msgs]))
    for f in sorted((folder / "tables").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        out.append((f, d["end"], [text_build.encode_entry(m, d["end"]) for m in d["messages"]]))
    return out


def to_text(body, end_bytes, end):
    """Corpo + fim -> texto no nosso formato (conferido com o encoder da build)."""
    if end == "FE":
        text = decode(body + b"\xFF\x00")
        assert text_build.encode_entry(text, "FE") == body + b"\xFE", text
    elif end == "BANK":
        text = decode(body + end_bytes)
        assert text_build.encode(text) == (body + end_bytes if end_bytes == b"\xFF\x00"
                                           else body + end_bytes + b"\xFF\x00"), text
    else:
        text = decode(body + end_bytes)
        assert text_build.encode_entry(text, "FF") == body + end_bytes, text
    return text


def fold(text):
    """Tira os acentos (fora das tags); mantem o que a fonte 8x8 tem (· ♥ £)."""
    out = []
    for tok in re.split(r"(<[^>]*>)", text):
        if tok.startswith("<"):
            out.append(tok)
            continue
        out.append("".join(unicodedata.normalize("NFD", c)[0] if c in CHAR and CHAR[c] >= 0x4F else c for c in tok))
    return "".join(out)


def apply_extra(out, extra):
    """Complementos (translation/<lang>/extra.json): tabelas e bancos do jogo; falas do projeto (data/story/text) e
    personagens novos (data/story/characters_new.json) vao para <out>/project."""
    n = 0
    for kind, sub in (("tables", "tables/{}.json"), ("banks", "bank_{:02d}.json")):
        for key, rows in extra.get(kind, {}).items():
            f = out / sub.format(int(key) if kind == "banks" else key)
            d = json.loads(f.read_text(encoding="utf-8"))
            for i, t in rows.items():
                if not 0 <= int(i) < len(d["messages"]):
                    raise SystemExit(f"extra {kind}/{key}[{i}]: fora da tabela ({len(d['messages'])} entradas)")
                d["messages"][int(i)] = t
                n += 1
            f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    proj = out / "project"
    for bank, rows in extra.get("project", {}).items():
        src = ROOT / f"data/story/text/bank_{int(bank)}.json"
        d = json.loads(src.read_text(encoding="utf-8"))
        if len(rows) != len(d["messages"]):
            raise SystemExit(f"extra project/{bank}: {len(rows)} falas, o projeto tem {len(d['messages'])}")
        d["messages"] = [rows[str(i)] for i in range(len(d["messages"]))]
        proj.mkdir(exist_ok=True)
        (proj / src.name).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        n += len(rows)
    if extra.get("characters"):
        proj.mkdir(exist_ok=True)
        (proj / "characters.json").write_text(json.dumps(extra["characters"], ensure_ascii=False, indent=1) + "\n",
                                              encoding="utf-8")
        n += len(extra["characters"])
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(TRANSLATIONS), help="pasta com as linguas (translation/)")
    ap.add_argument("--lang", default="pt-BR", help="pasta translation/<lang> (toolkit_game_text.json, extra.json)")
    ap.add_argument("--base", default=str(ROOT / "data/story/text_game"), help="texto extraido da USA (text_game.py)")
    a = ap.parse_args()
    lang = Path(a.root) / a.lang
    a.toolkit_json = lang / "toolkit_game_text.json"
    a.extra = lang / "extra.json" if (lang / "extra.json").exists() else None
    base, out = Path(a.base), lang / "text"
    if not (base / "bank_00.json").exists():
        raise SystemExit(f"{base}: rode antes py -3.12 tools/text_game.py --extract")
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(base, out)
    tk = json.loads(Path(a.toolkit_json).read_text(encoding="utf-8"))["tables"]
    tg = targets(out)
    used = set()
    report = []
    for name, t in tk.items():
        st = sorted(t["strings"], key=lambda x: x["index"])
        if not st or not any(x.get("translation") and x["translation"] != x["original"] for x in st):
            report.append(f"  {name}: sem traducao, pulada")
            continue
        # casa pelo texto original: tabela nossa com o mesmo numero de entradas (ou uma a menos/mais) e mais iguais
        best = None
        for f, end, raws in tg:
            if f in used or abs(len(raws) - len(st)) > 1:
                continue
            hits = 0
            for x, r in zip(st, raws):
                body = split_end(r)[0]
                try:
                    hits += split_end(tk_encode(x["original"], fa_args(body)))[0] == body
                except ValueError:
                    pass
            if best is None or hits > best[0]:
                best = (hits, f, end, raws)
        if not best or best[0] < len(st) // 2:
            report.append(f"  {name}: sem tabela correspondente (melhor: {best[0] if best else 0}/{len(st)}), pulada")
            continue
        hits, f, end, raws = best
        used.add(f)
        d = json.loads(f.read_text(encoding="utf-8"))
        n_tr = n_diff = 0
        problems = []
        for x in st:
            i = x["index"]
            tr = x.get("translation") or ""
            if i >= len(raws) or not tr or tr == x["original"]:
                continue
            body_us, end_us = split_end(raws[i])
            try:
                if split_end(tk_encode(x["original"], fa_args(body_us)))[0] != body_us:
                    n_diff += 1          # original da EU diferente da USA: traduz assim mesmo (mesmo indice)
                body = split_end(tk_encode(tr, fa_args(body_us)))[0]
                if end == "FE":
                    end_us = b"\xFE"
                d["messages"][i] = to_text(body, end_us, end)
                n_tr += 1
            except (ValueError, AssertionError) as e:
                problems.append(f"{i}: {e}")
        f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        rel = f.relative_to(out).as_posix()
        report.append(f"  {name} -> {rel}: {n_tr} traduzidas (original bate com a USA em {hits}/{len(st)}; "
                      f"{n_diff} traduzidas com original diferente)" + (f"; PROBLEMAS: {problems[:5]}" if problems else ""))
    print("\n".join(report))
    if a.extra:
        print(f"  complementos ({a.extra}): {apply_extra(out, json.loads(Path(a.extra).read_text(encoding='utf-8')))}")
    folded = 0
    for label in LABEL_TABLES:
        f = out / "tables" / f"{label}.json"
        d = json.loads(f.read_text(encoding="utf-8"))
        new = [fold(t) for t in d["messages"]]
        folded += sum(x != y for x, y in zip(d["messages"], new))
        d["messages"] = new
        f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"  rotulos sem acento (fonte 8x8): {folded}")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
