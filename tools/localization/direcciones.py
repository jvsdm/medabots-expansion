"""Traduce las direcciones de la beta 4 (51FD6409) a las de cualquier versión de la expansión.

El código usa las direcciones de la beta 4 como nombres. `anclas.json` guarda de cada una su
símbolo y, en las funciones, el símbolo al que apunta. El `layout_*.json` que acompaña a cada
versión dice dónde quedó ese símbolo.
"""

import bisect
import json
import struct
from pathlib import Path

ROM_BASE = 0x08000000
ANCHORS = Path(__file__).with_name('anclas.json')


class Layout:
    def __init__(self, rom, symbols):
        self.rom, self.symbols = rom, symbols
        ordered = sorted((at, name) for name, at in symbols.items())
        self.starts = [at for at, _ in ordered]
        self.names = [name for _, name in ordered]

    def name(self, at):
        index = bisect.bisect_right(self.starts, at) - 1
        return self.names[index], at - self.starts[index]

    def end(self, symbol):
        index = bisect.bisect_right(self.starts, self.symbols[symbol])
        return self.starts[index] if index < len(self.starts) else len(self.rom)

    def target(self, slot):
        """Símbolo al que apunta una palabra, o su valor si no apunta a la ROM."""
        value = struct.unpack_from('<I', self.rom, slot)[0]
        return list(self.name(value - ROM_BASE)) if 0 <= value - ROM_BASE < len(self.rom) else value


class Locator:
    def __init__(self, rom, symbols, anchors):
        self.layout, self.anchors = Layout(rom, symbols), anchors

    def __call__(self, address):
        anchor = self.anchors[f'{address:#x}']
        symbol = anchor['symbol']
        if symbol not in self.layout.symbols:
            raise ValueError(f'Esta versión no tiene el símbolo {symbol} ({address:#x}).')
        start = self.layout.symbols[symbol]
        guess = start + anchor['offset']
        if 'target' not in anchor:
            return guess
        end = self.layout.end(symbol)
        if guess + 4 <= end and self.layout.target(guess) == anchor['target']:
            return guess
        # La función cambió: se busca la misma constante, en el mismo orden.
        slots = [at for at in range((start + 3) & ~3, end - 3, 4) if self.layout.target(at) == anchor['target']]
        if len(slots) != anchor['of']:
            raise ValueError(f'No se encontró en {symbol} el puntero que estaba en {address:#x}.')
        return slots[anchor['nth']]


class Recorder(Layout):
    """Se usa solo con la beta 4, para escribir `anclas.json`."""

    def __init__(self, rom, symbols):
        super().__init__(rom, symbols)
        self.anchors = {}

    def __call__(self, address):
        symbol, offset = self.name(address)
        anchor = {'symbol': symbol, 'offset': offset}
        if not symbol.startswith('g') and address % 4 == 0:
            target, start = self.target(address), self.symbols[symbol]
            slots = [at for at in range((start + 3) & ~3, self.end(symbol) - 3, 4) if self.target(at) == target]
            anchor.update(target=target, nth=slots.index(address), of=len(slots))
        self.anchors[f'{address:#x}'] = anchor
        return address


_locate = None


def use(rom, symbols, record=False):
    global _locate
    _locate = Recorder(rom, symbols) if record else Locator(rom, symbols, json.loads(ANCHORS.read_text(encoding='utf-8')))
    return _locate


def at(address):
    return _locate(address)
