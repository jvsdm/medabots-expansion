"""save_nae.py - Devolve a medalha da Nae a um save que pulou a luta dela no Medalink.

No original (e no beta-1, com o terminal tapado pela revanche) falar com o Dr. Armond (roteiro 1008) antes de usar o
terminal (6,10) da area 88 punha o 1005 em 4: a luta da Nae (que libera 1 das 6 medalhas do laboratorio dela) sumia.
A partir do beta-2 a luta e o roteiro 2297 (nasce ativo em todo save, fase 4): quem esta na fase 4 so precisa ir ao
terminal. Este script e para quem ja passou da fase 4: libera a escolha de medalha na sala da Nae (area 27), igual ao
que o roteiro 216 faz depois da luta (236..241 = 1 e o bloqueio 230 da saida do laboratorio).

Uso:
  python tools/save_nae.py SAVE.sav            so mostra o estado
  python tools/save_nae.py SAVE.sav --fix      corrige (backup em SAVE.sav.bak-<data>)

Formato (EEPROM do mGBA): blocos de 8 B invertidos; assinatura "MEDAROT2 Ver.KWG"; checksum u16 = soma dos bytes de
toda a SaveData com o campo zerado. Com mais de 252 bots (id de 16 bits) cada TeamSlot cresce de 8 para 16 B: o
checksum sai de +0xFF4 para +0x103C (o script testa os dois; o tamanho da SaveData muda com o numero de bots e e
achado pela soma). gFieldWork logo depois do checksum (+4): flags de evento no inicio (1 nibble por evento: id par =
nibble alto; bit alto = removido, 3 bits = contador), fase da historia em +0x7FF.
"""
import argparse
import datetime
import shutil
import struct
import sys

MAGIC = b"MEDAROT2 Ver."   # KBT (Metabee) ou KWG (Rokusho)
CHECKSUMS = (0x103C, 0xFF4)   # ids de 16 bits (expansao > 252 bots) / original
CHECKSUM = FIELD = PHASE = 0  # definidos por layout()
MEDALS = range(236, 242)      # Bat, Kappa, Mouse, Chameleon, Rabbit, Monkey (sala da Nae, area 27)


def swap8(data):
    return bytearray(b"".join(bytes(data[i:i + 8][::-1]) for i in range(0, len(data), 8)))


def layout(buf):
    """Acha o campo do checksum e o tamanho da SaveData (menor tamanho que fecha a soma)."""
    global CHECKSUM, FIELD, PHASE
    for c in CHECKSUMS:
        want = struct.unpack_from("<H", buf, c)[0]
        start = c + 4 + 0xCC0 + 4
        s = sum(buf[:start]) - buf[c] - buf[c + 1]
        for size in range(start, len(buf) + 1):
            if s & 0xFFFF == want:
                CHECKSUM, FIELD = c, c + 4
                PHASE = FIELD + 0x7FF
                return size
            if size < len(buf):
                s += buf[size]
    raise SystemExit("checksum nao bate; save de outra ROM?")


def ev(buf, i):
    b = buf[FIELD + (i >> 1)]
    n = b >> 4 if i % 2 == 0 else b & 0xF
    return bool(n & 8), n & 7          # (removido, contador)


def set_ev(buf, i, removed, count):
    at = FIELD + (i >> 1)
    n = (8 if removed else 0) | (count & 7)
    buf[at] = (buf[at] & 0x0F) | (n << 4) if i % 2 == 0 else (buf[at] & 0xF0) | n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sav")
    ap.add_argument("--fix", action="store_true")
    a = ap.parse_args()
    raw = open(a.sav, "rb").read()
    buf = swap8(raw)
    if buf[:len(MAGIC)] != MAGIC:
        raise SystemExit("assinatura do save nao encontrada")
    size = layout(buf)
    phase = buf[PHASE]
    show = lambda i: "removido" if ev(buf, i)[0] else f"ativo, contador {ev(buf, i)[1]}"
    print(f"fase {phase}; 1005 (terminal): {show(1005)}; 2297 (luta da Nae nova): {show(2297)}; "
          f"216 (presente da Nae): {show(216)}")
    print("  medalhas na sala da Nae: " + ", ".join(f"{i}: {show(i)}" for i in MEDALS))
    nae_done = ev(buf, 2297)[0]
    if phase == 4 and not nae_done:
        print("Fase 4: basta usar o terminal (6,10) do Medalink, a luta da Nae aparece la (beta-2).")
        return
    if all(ev(buf, i)[0] for i in MEDALS):
        print("As 6 medalhas da sala da Nae ja foram pegas; nada a fazer.")
        return
    pending = [i for i in MEDALS if not ev(buf, i)[0] and ev(buf, i)[1] == 1]
    if pending:
        print("A escolha de medalha ja esta liberada na sala da Nae; nada a fazer.")
        return
    if not a.fix:
        print("Use --fix para liberar a escolha de 1 medalha na sala da Nae (area 27).")
        return
    for i in MEDALS:
        rem, _ = ev(buf, i)
        if not rem:
            set_ev(buf, i, False, 1)
    set_ev(buf, 230, False, ev(buf, 230)[1])
    set_ev(buf, 2297, True, 0)
    t = bytearray(buf[:size])
    t[CHECKSUM:CHECKSUM + 2] = b"\0\0"
    struct.pack_into("<H", buf, CHECKSUM, sum(t) & 0xFFFF)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(a.sav, f"{a.sav}.bak-{stamp}")
    open(a.sav, "wb").write(bytes(swap8(buf)) + raw[len(buf):])
    print(f"Corrigido: escolha de medalha liberada na sala da Nae. Backup em {a.sav}.bak-{stamp}")


if __name__ == "__main__":
    sys.exit(main())
