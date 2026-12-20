"""Bloques de interfaz de la edición española y sus punteros en la beta 4."""

import struct

from direcciones import at as address_of

ROM_BASE = 0x08000000

MENU_ASSETS = (
    # Menú de campo.
    ((0x0285C, 0x5BE30), 0x5B86FC, 0x1B3),
    ((0x02864, 0x5BE38), 0x5B88B0, 0x169),
    ((0x0286C, 0x5BE40), 0x5B8A1C, 0x19F),
    ((0x02874, 0x5BC50, 0x5BE48), 0x5B8BBC, 0x127),
    # Objetos.
    ((0x613D8,), 0x792D18, 0x149F),
    ((0x613CC,), 0x7941B8, 0x133),
    ((0x613D0,), 0x7942EC, 0x1B1),
    ((0x613D4,), 0x7944A0, 0x314),
    # Guardar.
    ((0x61E94,), 0x7949B4, 0x119F),
    ((0x61E88,), 0x795B54, 0x1E2),
    ((0x61E8C,), 0x795D38, 0x124),
    ((0x61E90,), 0x795E5C, 0x2F1),
    # Medarreloj.
    ((0x03474, 0x03894), 0x5A3E30, 0x25B2),
    ((0x0347C, 0x038AC), 0x5B07F8, 0x2BB),
    # Medabots.
    ((0x03AE8,), 0x5A63E4, 0xBFE),
    ((0x03BB4,), 0x5B0420, 0x36),
    ((0x03BBC,), 0x5B0AB4, 0x6C),
    ((0x03BC4,), 0x5B14A4, 0x142),
    ((0x03BCC,), 0x5B2460, 0x191),
    # Ensamblar Medabot.
    ((0x041B8,), 0x5A6FE4, 0xB15),
    ((0x041F8,), 0x5B0458, 0x36),
    ((0x041FC,), 0x5B0B20, 0x6C),
    ((0x04200,), 0x5B15E8, 0x10E),
    ((0x04204,), 0x5B25F4, 0x191),
    # Lista de medallas.
    ((0x0781C,), 0x5A8160, 0xE84),
    ((0x0785C,), 0x5B0490, 0x36),
    ((0x07860,), 0x5B0CDC, 0x8B),
    ((0x07864,), 0x5B16F8, 0x1AF),
    ((0x07868,), 0x5B2788, 0x191),
    # Habilidad.
    ((0x07BF0,), 0x5A8FE4, 0x1056),
    ((0x07C10,), 0x5B04C8, 0x77),
    ((0x07C14,), 0x5B0D68, 0x10D),
    ((0x07C18,), 0x5B18A8, 0x132),
    ((0x07C1C,), 0x5B291C, 0x191),
    # Medafuerza.
    ((0x08034,), 0x5AA03C, 0xED4),
    ((0x0805C,), 0x5B0540, 0x77),
    ((0x08060,), 0x5B0E78, 0xA7),
    ((0x08064,), 0x5B19DC, 0x13C),
    ((0x08068,), 0x5B2AB0, 0x191),
    # Rotación.
    ((0x08438,), 0x5AAF10, 0xE32),
    ((0x08470,), 0x5B05B8, 0x75),
    ((0x08474,), 0x5B0F20, 0xB4),
    ((0x08478,), 0x5B1B18, 0x117),
    ((0x0847C,), 0x5B2C44, 0x18C),
    # Capacidad.
    ((0x089A8,), 0x5ABD44, 0x1340),
    ((0x089C8,), 0x5B0630, 0x78),
    ((0x089CC,), 0x5B0FD4, 0x185),
    ((0x089D0,), 0x5B1C30, 0x1F0),
    ((0x089D4,), 0x5B2DD4, 0x193),
    # Lista de piezas.
    ((0x0DC04,), 0x5AD084, 0xC73),
    ((0x0DC3C,), 0x5B06A8, 0x52),
    ((0x0DC44,), 0x5B1E20, 0xB1),
    ((0x0DC48,), 0x5B2F68, 0x191),
    # Ficha de pieza.
    ((0x0E204,), 0x5ADCF8, 0x9C3),
    ((0x0E244,), 0x5B06FC, 0x36),
    ((0x0E248,), 0x5B125C, 0xC1),
    ((0x0E24C,), 0x5B1ED4, 0x7D),
    ((0x0E250,), 0x5B30FC, 0x191),
    ((0x0E20C,), 0x5BB4C8, 0x3B0),
    # Tipos de piezas.
    ((0xDC0C,), 0x5BB0FC, 0x339),
    # Vehículos, atlas y mapa de nombres que las dos rutinas cargan juntos.
    ((0x5B82C, 0x5BE74), 0x789908, 0x370),
    ((0x5B844, 0x5BE84), 0x789C78, 0xE0),
    # Pantalla de estado, líder y premio de la robobatalla.
    ((0x141D0,), 0x5AE6BC, 0xA26),
    ((0x14208,), 0x5B0734, 0x89),
    ((0x1420C,), 0x5B1320, 0x6C),
    ((0x14210,), 0x5B1F54, 0x79),
    ((0x14214,), 0x5B3290, 0x189),
    ((0x3B00,), 0x5BF294, 0x219),
    ((0x10F20, 0x11B48), 0x5CF91C, 0x13B),
    ((0x10FD8, 0x11B54), 0x5CFA58, 0x203),
    # Banderas y notificaciones durante los turnos y al terminar.
    ((0x14508, 0x33F38, 0x3419C), 0x5C038C, 0x67E),
    ((0x21C90,), 0x5C1CA4, 0x239),
    ((0x20AD0, 0x21E70), 0x5C1EE0, 0x160),
    ((0x209B4, 0x298A0), 0x5C2040, 0x290),
    ((0x21418,), 0x5C2570, 0x497),
    ((0x21430,), 0x5C2A08, 0x3A0),
    ((0x21450,), 0x5C2DA8, 0x38B),
    ((0x21518,), 0x5C3134, 0x396),
    ((0x201F0,), 0x5C34CC, 0x28B),
    ((0x20228,), 0x5C3758, 0x272),
    ((0x20260,), 0x5C39CC, 0x274),
    ((0x202F4,), 0x5C3C40, 0x2B4),
    ((0x20024,), 0x5C3EF4, 0x242),
    ((0x20C04,), 0x5C4138, 0x232),
    ((0x2019C, 0x20920), 0x5C436C, 0x223),
    ((0x20CDC,), 0x5C94D4, 0x21A),
)


def rom_offset(rom, slot):
    return struct.unpack_from('<I', rom, slot)[0] - ROM_BASE


def redirect(result, slots, data):
    result.extend(bytes(-len(result) % 4))
    start = ROM_BASE + len(result)
    for slot in slots:
        struct.pack_into('<I', result, address_of(slot), start)
    result.extend(data)


def malias_unpack(rom, offset):
    if rom[offset:offset + 2] != b'Le':
        raise ValueError('Cabecera Malias inesperada.')
    size = int.from_bytes(rom[offset + 2:offset + 5], 'little')
    pos = offset + 6
    data = bytearray()
    while len(data) < size:
        flags = rom[pos]
        pos += 1
        for shift in range(0, 8, 2):
            mode = flags >> shift & 3
            if mode < 2:
                value = int.from_bytes(rom[pos:pos + 2 - mode], 'little')
                pos += 2 - mode
                distance, count = ((value & 0xFFF) + 5, (value >> 12) + 3) if mode == 0 else ((value & 3) + 1, (value >> 2) + 2)
                for _ in range(count):
                    data.append(data[-distance])
            else:
                count = 1 if mode == 2 else 3
                data.extend(rom[pos:pos + count])
                pos += count
            if len(data) >= size:
                break
    return data[:size]


def malias_store(data):
    # Cuatro literales de un byte por cada grupo de banderas, sin referencias hacia atrás.
    out = bytearray(b'Le' + len(data).to_bytes(3, 'little') + b'\0')
    for offset in range(0, len(data), 4):
        out.append(0xAA)
        out.extend(data[offset:offset + 4])
    return out


def tile_pixels(tiles, cell):
    start = (cell & 0x3FF) * 32
    data = tiles[start:start + 32]
    rows = [[v for byte in data[y:y + 4] for v in (byte & 15, byte >> 4)] for y in range(0, 32, 4)]
    if cell & 0x400:
        rows = [row[::-1] for row in rows]
    return rows[::-1] if cell & 0x800 else rows


def pack_tile(rows):
    return bytes(row[x] | row[x + 1] << 4 for row in rows for x in range(0, 8, 2))


def install_battlefield_box(spain, beta, result):
    tiles = malias_unpack(spain, 0x5A7AFC)
    tilemap = malias_unpack(spain, 0x5B0B8C)
    cells = list(struct.unpack_from('<1024H', tilemap, 16))
    original = cells[:]
    if struct.unpack_from('<II', tilemap) != (32, 32):
        raise ValueError('Dimensiones inesperadas en el recuadro de terreno.')

    # España pone «Campo de robobatalla» debajo del recuadro. Se centra dentro,
    # en dos líneas, y el nombre del terreno pasa al último renglón.
    for row in (3, 4, 5, 6):
        cells[row * 32:row * 32 + 10] = original[32 * 3:32 * 3 + 10]

    for source_row, target_row in ((5, 3), (6, 4)):
        source = [tile_pixels(tiles, cell) for cell in original[source_row * 32:source_row * 32 + 9]]
        backdrop = [tile_pixels(tiles, cell) for cell in cells[target_row * 32:target_row * 32 + 10]]
        rows = [[pixel for tile in source for pixel in tile[y]] for y in range(8)]
        ink = [(x, y, pixel) for y, line in enumerate(rows) for x, pixel in enumerate(line)
               if pixel in (5, 6, 7)]
        shift = (79 - min(x for x, _, _ in ink) - max(x for x, _, _ in ink)) // 2
        for x, y, pixel in ink:
            dest = x + shift
            backdrop[dest // 8][y][dest % 8] = pixel
        for x, tile in enumerate(backdrop):
            cells[target_row * 32 + x] = 0xA000 | len(tiles) // 32
            tiles.extend(pack_tile(tile))

    for x in range(10):
        tile = tile_pixels(tiles, cells[6 * 32 + x])
        top = tile_pixels(tiles, original[2 * 32 + x])
        tile[6] = [15 if pixel else 0 for pixel in top[7]]
        tile[7] = top[6]
        cells[6 * 32 + x] = 0xA000 | len(tiles) // 32
        tiles.extend(pack_tile(tile))

    if len(tiles) > 0x2000:
        raise ValueError('El recuadro de terreno excede la memoria de gráficos disponible.')
    struct.pack_into('<I', tilemap, 8, len(tiles) // 32)
    struct.pack_into('<1024H', tilemap, 16, *cells)
    redirect(result, (0x107DC, 0x11ACC, 0x41A50), malias_store(tiles))
    redirect(result, (0x10804, 0x11AF4, 0x41A70), malias_store(tilemap))
    for at in (0x1222E, 0x429CE):
        at = address_of(at)
        if beta[at:at + 2] != b'\x03\x23':
            raise ValueError('Coordenada inesperada en el nombre de terreno.')
        result[at] = 5


def install_battle_clock(spain, beta, result):
    slot = 0x1C21C
    tiles = malias_unpack(beta, rom_offset(beta, address_of(slot)))
    regional = malias_unpack(spain, 0x5BF4B0)
    if len(tiles) != len(regional):
        raise ValueError('Dimensiones inesperadas en los gráficos de la robobatalla.')
    # Se toma únicamente el reloj; el resto del atlas incluye la cruz de comandos de Medachange.
    tiles[0x54 * 32:0x58 * 32] = regional[0x54 * 32:0x58 * 32]
    redirect(result, (slot,), malias_store(tiles))


def install_status_flash(result):
    # La edición española conserva «STATUS». Se dibuja el rótulo completo en
    # los cuatro segmentos de 32×16 que usa la animación de estado.
    glyphs = {
        'A': ('01110', '10001', '10001', '11111', '10001', '10001', '10001'),
        'C': ('01111', '10000', '10000', '10000', '10000', '10000', '01111'),
        'D': ('11110', '10001', '10001', '10001', '10001', '10001', '11110'),
        'E': ('11111', '10000', '10000', '11110', '10000', '10000', '11111'),
        'F': ('11111', '10000', '10000', '11110', '10000', '10000', '10000'),
        'O': ('01110', '10001', '10001', '10001', '10001', '10001', '01110'),
        'S': ('01111', '10000', '10000', '01110', '00001', '00001', '11110'),
        'T': ('11111', '00100', '00100', '00100', '00100', '00100', '00100'),
    }
    label = 'EFECTO DE ESTADO'
    left = (128 - (len(label) * 7 - 2)) // 2
    stretch = (0, 0, 1, 2, 3, 3, 4, 5, 6, 6)
    ink = [(left + index * 7 + x, y + 3) for index, letter in enumerate(label) if letter != ' '
           for y, row in enumerate(stretch) for x, pixel in enumerate(glyphs[letter][row]) if pixel == '1']
    canvas = [bytearray(128) for _ in range(16)]
    for x, y in ink:
        canvas[y + 2][x + 2] = 8
    for x, y in ink:
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                canvas[y + dy][x + dx] = 1
    for x, y in ink:
        canvas[y][x] = min(2 + (y - 3) // 2, 7)
    tiles = b''.join(pack_tile([row[x:x + 8] for row in canvas[y:y + 8]])
                     for group in range(0, 128, 32) for y in (0, 8) for x in range(group, group + 32, 8))
    redirect(result, (0x21184,), malias_store(tiles))


def install_menu_graphics(spain, beta, result):
    for slots, offset, size in MENU_ASSETS:
        if len({rom_offset(beta, address_of(slot)) for slot in slots}) != 1:
            raise ValueError(f'Punteros de menú inesperados en {slots}.')
        redirect(result, slots, spain[offset:offset + size])

    # La expansión dibuja el contador ampliado de páginas sobre cuatro celdas de esta capa.
    part_map_slot = 0xDC40
    original = malias_unpack(beta, rom_offset(beta, address_of(part_map_slot)))
    translated = malias_unpack(spain, 0x5B115C)
    if original[:8] != translated[:8] or len(original) != len(translated):
        raise ValueError('Dimensiones inesperadas en la lista de piezas.')
    for row in (2, 3):
        start = 16 + 2 * (row * 32 + 14)
        translated[start:start + 4] = original[start:start + 4]
    redirect(result, (part_map_slot,), malias_store(translated))

    # El atlas español de tipos de piezas empieza 16 tiles antes. Los rótulos de 12 tiles
    # tienen un tile vacío a cada lado y se recortan a la anchura de 10 que usa beta 4.
    struct.pack_into('<I', result, address_of(0xDC10), 0x06005E00)
    for index in range(0x59, 0x5D):
        at = rom_offset(spain, 0x3B83CC + 4 * index)
        cells = spain[at + 2:at + 22] + spain[at + 26:at + 46]
        result.extend(bytes(-len(result) % 4))
        struct.pack_into('<I', result, address_of(0x3B93F8) + 4 * index, ROM_BASE + len(result))
        result.extend(cells)

    install_battlefield_box(spain, beta, result)
    install_battle_clock(spain, beta, result)
    install_status_flash(result)
