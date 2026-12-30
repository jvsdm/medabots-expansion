"""text_codec.py - O texto unificado ES + JP: letras do jogo <-> bytes.

Duas paginas de letras, 1 byte por letra:
  pagina latina  0x00-0x7F  a fonte da USA/ES (medarom.ENCODING; 0x4C = "$" na USA)
  pagina kana    KANA (0xF6) liga / desliga; dentro dela, o codigo da fonte do Medarot 2 Core (J), 0x00-0xCF
A pagina volta a ser a latina no comeco de cada linha (FD), caixa (FC) e no fim (FE / FF): o codificador fecha a
pagina kana antes desses codigos e de qualquer byte cru <..>, e o motor tambem volta sozinho (por seguranca).
Uma letra que existe nas duas fontes (A-Z, 0-9, ♥, /, espaco) sai sempre da pagina latina.

Marcacao do texto (a mesma do text_build): | = FD, || = FC, <F9 00> = bytes crus.
Uso: encode(texto) -> bytes sem o fim; encode_name(texto, limite) -> bytes + FE; decode(bytes) -> texto.
"""
import re

from medarom import ENCODING

KANA = 0xF6
NL, BOX, NAME_END, MSG_END = 0xFD, 0xFC, 0xFE, 0xFF
ARGS = {0xF7: 1, 0xF9: 1, 0xFA: 1, 0xFB: 3}   # codigos com argumento (src/text/message.c); FF = fim + modo

LATIN = {c: i for i, c in enumerate(ENCODING)}
# o dinheiro e $ em toda lingua: o € da Espanha, o 円 da J e o £ da Europa saem no mesmo codigo
for _c in "$€円£¥":
    LATIN[_c] = 0x4C
LATIN_DEC = dict(enumerate(ENCODING))
LATIN_DEC[0x4C] = "$"     # o jogo e a USA/ES: 0x4C e o cifrao

# A fonte da J (lida da folha de glifos em 15/12/2026): codigo -> letra. 0x00 = espaco.
KANA_CHARS = (
    " アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンァ"
    "ィゥェォッャュョガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ"
    "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん"
    "ぁぃぅぇぉっゃゅょがぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽ"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "ー・♥/？！～「」円0123456789")
assert len(KANA_CHARS) == 0xD0
KANA_ENC = {c: i for i, c in enumerate(KANA_CHARS) if c not in LATIN}   # so o que a pagina latina nao tem
KANA_DEC = dict(enumerate(KANA_CHARS))


class CodecError(ValueError):
    pass


def encode(s, where=""):
    """Texto -> bytes (sem FF / FE no fim)."""
    out, kana = bytearray(), False

    def page(on):
        nonlocal kana
        if kana != on:
            out.append(KANA)
            kana = on

    for tok in re.split(r"(<[0-9A-Fa-f ]+>|\|\||\|)", s):
        if not tok:
            continue
        if tok == "||":
            page(False)
            out.append(BOX)
        elif tok == "|":
            page(False)
            out.append(NL)
        elif tok.startswith("<"):
            page(False)
            out += bytes.fromhex(tok[1:-1])
        else:
            for c in tok:
                if c in LATIN:
                    page(False)
                    out.append(LATIN[c])
                elif c in KANA_ENC:
                    page(True)
                    out.append(KANA_ENC[c])
                else:
                    raise CodecError(f"{where}: sem glifo nas duas fontes: {c!r} em {s!r}")
    page(False)
    return bytes(out)


def encode_name(s, limit, where=""):
    """Um nome (sem codigos) -> bytes + FE; limit = bytes do buffer sem o FE (jogador 15, medalha 13)."""
    if re.search(r"[|<>]", s):
        raise CodecError(f"{where}: nome com codigo: {s!r}")
    b = encode(s, where)
    if len(b) > limit:
        raise CodecError(f"{where}: {s!r} ocupa {len(b)} bytes, o buffer tem {limit}")
    return b + bytes([NAME_END])


def name_letters(b):
    """Letras visiveis de um nome em bytes (o limite de 10 da tela de nome conta estas, nao os bytes)."""
    return sum(1 for x in b if x not in (KANA, NAME_END))


def decode(b):
    """Bytes -> texto (para em FF modo / FE; os codigos que o texto nao escreve saem como <..>)."""
    out, kana, i = [], False, 0
    while i < len(b):
        x = b[i]
        if x == MSG_END:   # FF 00 e o fim que o text_build poe sozinho; outro modo fica escrito
            if i + 1 < len(b) and b[i + 1]:
                out.append(f"<FF {b[i + 1]:02X}>")
            break
        if x == NAME_END:
            break
        if x == KANA:
            kana = not kana
            i += 1
            continue
        if x in (NL, BOX):
            kana = False
            out.append("|" if x == NL else "||")
            i += 1
            continue
        if x >= 0xF7:
            n = ARGS.get(x, 0)
            out.append("<" + " ".join(f"{y:02X}" for y in b[i:i + 1 + n]) + ">")
            i += 1 + n
            continue
        table = KANA_DEC if kana else LATIN_DEC
        if x not in table:
            out.append(f"<{x:02X}>")
        else:
            out.append(table[x])
        i += 1
    return "".join(out)
