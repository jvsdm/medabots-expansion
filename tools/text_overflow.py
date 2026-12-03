"""text_overflow.py - Lista o que pode estourar num texto editado (data/story/text_game_*): compara cada texto com o
original da USA (data/story/text_game) e com o maior do jogo na mesma tabela.

Mede em pixels com as larguras da fonte (data/story/font/widths.json; <F8> alterna para o italico):
  - linha mais larga que o limite: nas falas (bancos) 0xD0 = 208 px do message.c; nas tabelas, a maior linha do jogo
    na tabela (ou a da propria fala original, se for maior);
  - caixa com mais de 2 linhas onde o ingles nao tinha tantas (a caixa rola, o jogo tem caixas de 3 a 5 linhas);
  - nome (tabela "FE") mais largo que o maior nome do jogo na tabela, ou com mais letras que o limite conhecido.
<F9 n> (nome do jogador / variavel) conta como VAR_PX pixels.

Uso: py -3.12 tools/text_overflow.py [--lang pt-BR]   (le translation/<lang>/text, escreve translation/<lang>/overflow.md)
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# traducoes: <raiz>/<lang>/ (projeto a parte, fora do git: o texto e do jogo); --root troca a raiz
TRANSLATIONS = ROOT.parent / "Medabots-Translation" / "translation"
import argparse
import json
import re

import text_build

VAR_PX = 48          # <F9 n>: nome do jogador/bot (ate 8 letras de ~6 px)
LABEL_TABLES = ("gMedalNames", "gAttributeNames", "gSkillTypeNames", "gSkillNames", "gLegTypeNames", "gBattlefieldNames",
                "gCommandRingNames", "gItemNames", "gOpponentNames", "gBattleMenuTexts", "gMedaforceNames")
# tabelas mostradas na caixa de fala (mesmo limite de 208 px das falas; se o jogo ja passa, vale o maior do jogo)
DIALOG_TABLES = ("gRoomExitMessages", "gSystemMessages", "gScriptItemMessages", "gWeeklyMessages", "gRaceMessages",
                 "gOpponentPreBattleMessages", "gOpponentAfterBattleMessages", "gTextTable", "gLinkMenuMessages",
                 "gStoryIntroTexts")
LINE_PX = 0xD0       # largura da linha da caixa de fala (src/text/message.c)
W = json.loads((ROOT / "data/story/font/widths.json").read_text(encoding="utf-8"))
CH = {c: i for i, c in enumerate(text_build.ENCODING)}
CH["$"] = 0x4C


def boxes(text):
    """Texto -> [[largura de cada linha] por caixa]."""
    out, box, line, italic = [], [], 0, False
    for tok in re.split(r"(<[0-9A-Fa-f ]+>|\|\||\|)", text):
        if not tok:
            continue
        if tok == "||":
            box.append(line); out.append(box); box, line = [], 0
        elif tok == "|":
            box.append(line); line = 0
        elif tok.startswith("<"):
            b = bytes.fromhex(tok[1:-1])
            if b[0] == 0xF8:
                italic = not italic
            elif b[0] == 0xF9:
                line += VAR_PX
        else:
            w = W["italic" if italic else "normal"]
            line += sum(w[2 * CH[c]] for c in tok if c in CH)
    box.append(line)
    out.append(box)
    return out


def files(folder):
    for f in sorted(folder.glob("bank_*.json")):
        yield f.relative_to(folder).as_posix(), "FF"
    for f in sorted((folder / "tables").glob("*.json")):
        yield f.relative_to(folder).as_posix(), json.loads(f.read_text(encoding="utf-8"))["end"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(ROOT / "data/story/text_game"))
    ap.add_argument("--root", default=str(TRANSLATIONS), help="pasta com as linguas (translation/)")
    ap.add_argument("--lang", default="pt-BR", help="pasta translation/<lang> (text/ gerado pelo porte)")
    a = ap.parse_args()
    lang = Path(a.root) / a.lang
    a.out = lang / "overflow.md"
    base, new = Path(a.base), lang / "text"
    md = ["# O que pode ter estourado", "",
          f"Gerado por tools/text_overflow.py: {new.name} contra o texto da USA. Largura em pixels da fonte do projeto "
          f"(<F9 n> = {VAR_PX} px). Limite: nas falas, 208 px (message.c); nas tabelas, a maior linha do jogo na mesma "
          "tabela. Passar dele nao garante estouro (o espaco real pode ser maior), mas e onde olhar primeiro.", ""]
    total = 0
    for rel, end in files(new):
        orig = json.loads((base / rel).read_text(encoding="utf-8"))["messages"]
        mine = json.loads((new / rel).read_text(encoding="utf-8"))["messages"]
        ob = [boxes(t) for t in orig]
        max_px = max((w for b in ob for box in b for w in box), default=0)
        label = Path(rel).stem
        rows = []
        for i, (o, t) in enumerate(zip(orig, mine)):
            if o == t:
                continue
            mb = boxes(t)
            px = max(w for box in mb for w in box)
            lines = max(len(box) for box in mb)
            own_px = max(w for box in ob[i] for w in box)
            own_lines = max(len(box) for box in ob[i])
            # falas (bancos): limite do message.c; tabelas: a maior linha do jogo na tabela
            box = rel.startswith("bank_") or label in DIALOG_TABLES
            limit = max(max(LINE_PX, max_px) if box else max_px, own_px)
            why = []
            if px > limit:
                why.append(f"{px} px (limite {limit})")
            if end == "FF" and lines > max(2, own_lines):
                why.append(f"{lines} linhas numa caixa (o ingles tinha {own_lines})")
            lim = text_build.NAME_LIMIT.get(label)
            if lim and len(text_build.encode_entry(t, end)) - 1 > lim:
                why.append(f"mais de {lim} letras (buffer do jogo)")
            if why:
                rows.append(f"| {i} | {'; '.join(why)} | `{t[:90]}` |")
        if rows:
            total += len(rows)
            md += [f"## {label} ({len(rows)})", "", "| # | por que | texto |", "|---|---|---|"] + rows + [""]
    # so para saber: nomes que ficaram mais largos que o proprio original (mas nao que o maior da tabela)
    info = []
    for rel, end in files(new):
        if end != "FE":
            continue
        orig = json.loads((base / rel).read_text(encoding="utf-8"))["messages"]
        mine = json.loads((new / rel).read_text(encoding="utf-8"))["messages"]
        for i, (o, t) in enumerate(zip(orig, mine)):
            po, pt = boxes(o)[0][0], boxes(t)[0][0]
            if o != t and pt > po:
                info.append(f"| {Path(rel).stem} | {i} | {o} | {t} | {po} -> {pt} px |")
    if info:
        md += ["## Nomes mais largos que o original (so para saber)", "",
               "Cabem no maior nome do jogo da mesma tabela; so estouram se o espaco na tela for medido por item.", "",
               "| tabela | # | ingles | traducao | largura |", "|---|---|---|---|---|"] + info + [""]
    # rotulos desenhados como sprite com a fonte 8x8 (so 0x01-0x4E, sem acento): letra acentuada desenha lixo
    acc = []
    for label in LABEL_TABLES:
        f = new / "tables" / f"{label}.json"
        if not f.exists():
            continue
        for i, t in enumerate(json.loads(f.read_text(encoding="utf-8"))["messages"]):
            hit = sorted({c for c in re.sub(r"<[^>]*>", "", t) if c in CH and CH[c] >= 0x4F})
            if hit:
                acc.append(f"| {label} | {i} | {t} | {' '.join(hit)} |")
    if acc:
        md += ["## Acento em rotulo (fonte 8x8 sem acento)", "",
               "Estas tabelas sao desenhadas (pelo menos em parte das telas) com a fonte 8x8 dos sprites, que so tem "
               "0x01-0x4E: letra acentuada sai como lixo nessas telas. A v3 do insert_text tirava os acentos delas.", "",
               "| tabela | # | texto | acentos |", "|---|---|---|---|"] + acc + [""]
    md.insert(4, f"Total: {total} textos para conferir; {len(acc)} rotulos com acento; {len(info)} nomes so para "
                 "saber, no fim.\n")
    Path(a.out).write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"{total} textos para conferir -> {a.out}")


if __name__ == "__main__":
    main()
