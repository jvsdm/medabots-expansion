"""make_bps.py - Patch BPS (formato do beat/Flips) de uma ROM de origem qualquer para a ROM montada.

O nosso jogo e montado inteiro pelo build; a ROM de origem so entra como base da diferenca. Por isso a mesma ROM final
sai de bases diferentes (Rokusho USA, Rokusho EU...). O BPS guarda o CRC32 da origem: o patcher (Flips, RomPatcher.js,
o do mGBA) recusa a ROM errada em vez de gerar um jogo que trava.

Uso:
  py -3.12 tools/make_bps.py ORIGEM.gba ALVO.gba SAIDA.bps     cria e confere (aplica de volta e compara)
  py -3.12 tools/make_bps.py --apply ORIGEM.gba PATCH.bps SAIDA.gba
"""
import sys
import zlib
from pathlib import Path

SOURCE_READ, TARGET_READ, SOURCE_COPY, TARGET_COPY = range(4)


def _num(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            return bytes(out)
        out.append(x)
        n -= 1


def _read_num(d, i):
    n, shift = 0, 1
    while True:
        x = d[i]
        i += 1
        n += (x & 0x7F) * shift
        if x & 0x80:
            return n, i
        shift <<= 7
        n += shift


def _signed(n):
    return _num((abs(n) << 1) | (1 if n < 0 else 0))


def create(src, dst, min_copy=8):
    """Linear: SourceRead onde o byte e igual na mesma posicao; SourceCopy quando um trecho do alvo ja existe em
    outro lugar da origem (busca por blocos de 32 B); senao TargetRead."""
    out = bytearray(b"BPS1" + _num(len(src)) + _num(len(dst)) + _num(0))
    index = {}
    BLK = 32
    for o in range(0, len(src) - BLK + 1, BLK):
        index.setdefault(src[o:o + BLK], o)
    i, n = 0, len(dst)
    lit_start = None
    src_rel = 0

    def flush_lit(end):
        nonlocal lit_start
        if lit_start is not None:
            out.extend(_num(((end - lit_start - 1) << 2) | TARGET_READ))
            out.extend(dst[lit_start:end])
            lit_start = None

    while i < n:
        # mesmo byte, mesma posicao
        j = i
        while j < n and j < len(src) and src[j] == dst[j]:
            j += 1
        if j - i >= min_copy:
            flush_lit(i)
            out.extend(_num(((j - i - 1) << 2) | SOURCE_READ))
            i = j
            continue
        # trecho igual em outra posicao da origem
        o = index.get(bytes(dst[i:i + BLK])) if i + BLK <= n else None
        if o is not None:
            k = BLK
            while i + k < n and o + k < len(src) and src[o + k] == dst[i + k]:
                k += 1
            flush_lit(i)
            out.extend(_num(((k - 1) << 2) | SOURCE_COPY))
            out.extend(_signed(o - src_rel))
            src_rel = o + k
            i += k
            continue
        if lit_start is None:
            lit_start = i
        i += 1
    flush_lit(n)
    out += zlib.crc32(src).to_bytes(4, "little") + zlib.crc32(dst).to_bytes(4, "little")
    out += zlib.crc32(out).to_bytes(4, "little")
    return bytes(out)


def apply(src, patch):
    if patch[:4] != b"BPS1":
        raise SystemExit("nao e BPS")
    if zlib.crc32(patch[:-4]) != int.from_bytes(patch[-4:], "little"):
        raise SystemExit("patch corrompido (CRC do patch)")
    want = int.from_bytes(patch[-12:-8], "little")
    if zlib.crc32(src) != want:
        raise SystemExit(f"ROM de origem errada: CRC32 {zlib.crc32(src):08X}, o patch pede {want:08X}")
    i = 4
    slen, i = _read_num(patch, i)
    tlen, i = _read_num(patch, i)
    mlen, i = _read_num(patch, i)
    i += mlen
    out = bytearray()
    src_rel = tgt_rel = 0
    end = len(patch) - 12
    while i < end:
        d, i = _read_num(patch, i)
        cmd, length = d & 3, (d >> 2) + 1
        if cmd == SOURCE_READ:
            out += src[len(out):len(out) + length]
        elif cmd == TARGET_READ:
            out += patch[i:i + length]
            i += length
        else:
            off, i = _read_num(patch, i)
            off = -(off >> 1) if off & 1 else off >> 1
            if cmd == SOURCE_COPY:
                src_rel += off
                out += src[src_rel:src_rel + length]
                src_rel += length
            else:
                tgt_rel += off
                for _ in range(length):
                    out.append(out[tgt_rel])
                    tgt_rel += 1
    if zlib.crc32(out) != int.from_bytes(patch[-8:-4], "little"):
        raise SystemExit("resultado com CRC errado")
    return bytes(out)


def main():
    a = sys.argv[1:]
    if a and a[0] == "--apply" and len(a) == 4:
        Path(a[3]).write_bytes(apply(Path(a[1]).read_bytes(), Path(a[2]).read_bytes()))
        return
    if len(a) != 3:
        raise SystemExit(__doc__)
    src, dst = Path(a[0]).read_bytes(), Path(a[1]).read_bytes()
    p = create(src, dst)
    assert apply(src, p) == dst, "o patch nao reproduz o alvo"
    Path(a[2]).write_bytes(p)
    print(f"{a[2]}: {len(p):,} B; origem CRC32 {zlib.crc32(src):08X}, alvo CRC32 {zlib.crc32(dst):08X} (conferido)")


if __name__ == "__main__":
    main()
