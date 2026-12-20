"""Genera la adaptación al español mexicano de una versión oficial de la expansión."""

import argparse
import hashlib
import json
import re
import struct
import unicodedata
import zlib
from collections import Counter
from pathlib import Path

from direcciones import at as address_of, use
from graficos_menus import install_menu_graphics


BASE = 0x08000000
TEXT_CORRECTIONS = {
    ('bank_00', 76): '<FB 01 00 08>¡Ups!||¡Se me olvidó lo más importante!||<FB 01 00 05><F8>Snif... snif...<F8>',
    ('gStoryIntroTexts', 1): '<F8>¡ZAS! ¡BUM!<F8>||¡No manches! ¿Eso se puede hacer?||¡Un momento! ¿Qué le hiciste|a mi Medabot?||¡Un Medabot Kuwagata no tiene|los datos para hacer esa técnica!||¡Me voy a hacer pipí!',
    ('gRoomExitMessages', 141): '<FB 01 00 04>Se puede ver información detallada|de los Medabots.',
}
WORDING = {
    '¡Transportad a vuestros Medabots!': '¡Transporten a sus Medabots!',
    'Tengo que ir a casa pitando': 'Tengo que ir a casa volando',
    'Tengo que ir pitando': 'Tengo que ir volando',
    'salió pitando': 'salió corriendo',
    'Me voy pitando': 'Me voy volando',
    'salir de aquí pitando': 'salir de aquí corriendo',
    'Fantasma Renegado': 'Renegado Fantasma',
    'Vale, vale': 'Bueno, bueno',
    'Vale, de acuerdo': 'De acuerdo',
    '¡He dicho que vale ya!': '¡Ya dije que basta!',
    '¡Es asombroso, es GUAY!': '¡Es increíble, está padrísimo!',
    '¡Eres muy guay!': '¡Eres a todo dar!',
    '¡Qué hamster más guay!': '¡Qué hámster tan padre!',
    'el más guay': 'el mejor',
    'mucho más guay que tú': 'mucho más buena onda que tú',
    'tan guay, tan súperrr': 'tan buena onda, tan genial',
    'Sí, lo cierto es que soy un tío guay': 'Sí, soy buena onda, ¿verdad?',
    'tío guay': 'tipo buena onda',
    'Es un tío raro.': 'Es un tipo raro.',
    '¡Eres un tío genial!': '¡Eres a todo dar!',
    '¿No crees que jugar con espadas es guay?': '¿A poco no está padre jugar con espadas?',
    '¡Cómo mola esta': '¡Qué padre está esta',
    '¿No te mola sentarte': '¿No te gusta sentarte',
    '¡Mola mucho más!': '¡Está mucho más padre!',
    'Ahora molan más las Robobatallas.': 'Las Robobatallas están más padres.',
    'no tienes la pasta': 'no tienes dinero',
    'Un ordenador asombroso': 'Una computadora impresionante',
    'del ordenador': 'de la computadora',
    'al ordenador': 'a la computadora',
    'el ordenador': 'la computadora',
    'un ordenador': 'una computadora',
    'este ordenador': 'esta computadora',
    'dorsal tan chulo': 'número tan padre',
}
REGIONAL_WORDS = {
    'guay': 'padre', 'chaval': 'chavo', 'chavales': 'chavos',
    'zumo': 'jugo', 'zumos': 'jugos', 'ordenador': 'computadora',
    'frigorífico': 'refrigerador', 'ficheros': 'archivos',
    'coche': 'carro', 'coches': 'carros', 'enhorabuena': 'felicidades',
    'pelis': 'películas',
    'euro': 'dólar', 'euros': 'dólares',
}
REGIONAL_PATTERN = re.compile(r'\b(?:' + '|'.join(REGIONAL_WORDS) + r')\b', re.IGNORECASE)
AFFIRMATIVE_VALE = re.compile(r'(^ *|(?<=[.!?¡¿,·]) *)(va-vale|vale)\b(?=\s*[,!.?·]|$)', re.IGNORECASE)
LABEL_LIMITS = {
    'gBattlefieldNames': 10, 'gCommandRingNames': 11, 'gBattleMenuTexts': 13,
    'gSkillNames': 13, 'gSkillTypeNames': 13, 'gPartKindNames': 13, 'gOpponentNames': 17,
}
LABEL_CORRECTIONS = {
    ('gBattlefieldNames', 9): 'Bajo agua',
    ('gBattleMenuTexts', 0): 'Averiada',
    ('gCommandRingNames', 2): 'Estado',
}
USA_SHA1 = 'c4572428ea97b302f699a3b4eba2a1f0e87c1c9c'
SPAIN_SHA1 = '90fe7f2927c592aabc9b33d0df00d92046c5cb92'
BANKS = 0x48DAE4
BANK_COUNTS = (389, 237, 303, 323, 286, 295, 259, 263, 281, 256, 277, 180, 233, 293, 323, 276)
ARGS = {0xF7: 1, 0xF9: 1, 0xFA: 1, 0xFB: 3, 0xFF: 1}
GLYPHS = (' ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789·'
          '.,\'-/:?!"()♥$&%õÄäÁáÂâÈèÉéÊêËëÎîÏïÍíÖöÔôÓóÜüÛûÙùÚúßÇçÑñ¡¿ÀàÆæÃãÕ')
# Fuente de cuatro píxeles de ancho para conservar las cuatro filas de opciones de beta 4.
OPTION_FONT = dict(zip('ACEGIJLMNOPRSTUÍÚ', (
    '699F99', '798897', 'F8E88F', '798B97', 'E4444E', '111996', '88888F',
    '9FF999', '9DDBB9', '699996', 'E99E88', 'E99EA9', '78861E', 'F44444',
    '999996', '20E444E', '2099996',
)))

# Número de entradas, terminador y offsets de los punteros en USA, España y beta 4.
# Los de la beta 4 se convierten a los de cada versión con `direcciones.py`.
TABLES = (
    ('gMenuMessages', 23, 255, 0x3B53F8, 0x3B8D54, 0x3B9D10),
    ('gMedalNames', 34, 254, 0x3B6410, 0x3B9D6C, 0x3BAD28),
    ('gAttributeNames', 27, 254, 0x3B656C, 0x3B9EE8, 0x3BAE84),
    ('gAttributeHelpMessages', 27, 255, 0x3B69C8, 0x3BA4D4, 0x3BB2E0),
    ('gAbilityHelpMessages', 26, 255, 0x3B6E24, 0x3BAAD8, 0x3BB73C),
    ('gSkillTypeNames', 8, 254, 0x3B6EC8, 0x3BAB80, 0x3BB7E0),
    ('gSkillTypeHelpMessages', 8, 255, 0x3B70AC, 0x3BAD70, 0x3BB9C4),
    ('gMedaforceNames', 52, 254, 0x3B7338, 0x3BAFF8, 0x3BBC50),
    ('gMedaforceDescMessages', 53, 255, 0x3B7C00, 0x3BBA4C, 0x3BC518),
    ('gMedaforceTypeHelpMessages', 5, 255, 0x3B7F40, 0x3BBD98, 0x3BC858),
    ('gMedaforceSkillHelpMessages', 8, 255, 0x3B8170, 0x3BBFE8, 0x3BCA88),
    ('gRotationActionMessages', 8, 255, 0x3B825C, 0x3BC0EC, 0x3BCB74),
    ('gMedapartsHelpMessages', 11, 255, 0x3BD884, 0x3C0244, 0x3C219C),
    ('gMedapartDetailHelpMessages', 60, 255, 0x3BE3E4, 0x3C0E54, 0x3C2CFC),
    ('gSkillNames', 60, 254, 0x3BE6E8, 0x3C1174, 0x3C3000),
    ('gMedapartLegDetailHelpMessages', 7, 255, 0x3BE92C, 0x3C13D8, 0x3C3244),
    ('gLegTypeNames', 7, 254, 0x3BE97C, 0x3C142C, 0x3C3294),
    ('gBattlefieldNames', 11, 254, 0x3BE9E8, 0x3C14A0, 0x3C3300),
    ('gOpponentPreBattleMessages', 96, 255, 0x3C2BBC, 0x3C57E8, 0x488994),
    ('gOpponentAfterBattleMessages', 96, 255, 0x3C3984, 0x3C66CC, 0x488B8C),
    ('gOpponentNames', 96, 254, 0x3C3F38, 0x3C6CBC, 0x4887F8),
    ('gCommandRingNames', 6, 254, 0x3C466C, 0x3C73F4, 0x3C8F84),
    ('gBattleMenuTexts', 8, 254, 0x3C4A10, 0x3C7454, 0x3C9328),
    ('gBattleMessages', 176, 255, 0x3C65C4, 0x3C9170, 0x3CAEDC),
    ('gPartKindNames', 4, 254, 0x3C6DE8, 0x3C9994, 0x3CB700),
    ('gLinkMessages', 32, 255, 0x3CF3B0, 0x3D1F98, 0x3D3CC8),
    ('gRoomExitMessages', 202, 255, 0x411D54, 0x486DF4, 0x41666C),
    ('gScriptItemMessages', 33, 255, 0x47E8C4, 0x484394, 0x48320C),
    ('gItemNames', 64, 254, 0x484444, 0x487AF0, 0x4FBCD0),
    ('gItemDescriptions', 64, 255, 0x4851CC, 0x4887F4, 0x4FCA58),
    ('gTownMapPlaceNames', 10, 255, 0x485504, 0x488B70, 0x4FCD90),
    ('gSystemMessages', 19, 255, 0x485788, 0x488E24, 0x4FD014),
    ('gLinkMenuMessages', 28, 255, 0x485BD8, 0x48932C, 0x4FD464),
    ('gRaceMessages', 31, 255, 0x4864E8, 0x489D1C, 0x4FDD74),
    ('gStoryIntroTexts', 12, 255, 0x486EEC, 0x48A808, 0x4FE778),
    ('gWeeklyMessages', 19, 255, 0x4872DC, 0x48AC24, 0x4FEB68),
)


def check_rom(path, expected):
    data = path.read_bytes()
    if hashlib.sha1(data).hexdigest() != expected:
        raise ValueError(f'La huella de {path} no coincide con la versión esperada.')
    return data


def pointer(blob, offset):
    return struct.unpack_from('<I', blob, offset)[0] - BASE


def put_pointer(blob, offset, target):
    struct.pack_into('<I', blob, offset, BASE + target)


def tokens(blob, offset=0):
    while offset < len(blob):
        code = blob[offset]
        size = 1 + ARGS.get(code, 0)
        token = bytes(blob[offset:offset + size])
        if len(token) != size or 0x80 <= code < 0xF7:
            raise ValueError(f'Código inválido en {offset:#x}.')
        yield token
        if code in (254, 255):
            return
        offset += size
    raise ValueError('Texto sin terminador.')


def message(blob, slot, end):
    offset = pointer(blob, slot)
    if not 0 <= offset < len(blob):
        raise ValueError(f'Puntero inválido en {slot:#x}.')
    data = list(tokens(blob, offset))
    if data[-1][0] != end:
        raise ValueError(f'Terminador inesperado en {slot:#x}.')
    return data


def control_sequence(data, match_boxes=False):
    ignored = {0xFD} if match_boxes else {0xFD, 0xFC}
    return [t[:1] if t[0] == 0xFB else t for t in data if t[0] >= 0xF7 and t[0] not in ignored]


def adapt(english, spanish, current):
    # La expansión cambia algunos retratos. Si también cambió el texto, se revisa a mano.
    without_portraits = lambda data: [t for t in data if t[0] != 0xFB]
    if without_portraits(english) != without_portraits(current):
        return None, 'texto modificado por la expansión'
    if control_sequence(spanish) != control_sequence(current):
        return None, 'códigos de control distintos'
    replacement = iter(t for t in current if t[0] == 0xFB)
    return [next(replacement) if t[0] == 0xFB else t for t in spanish], None


def compact_label(data):
    out = bytearray()
    for token in data:
        if 0x4F <= token[0] <= 0x7F:
            plain = unicodedata.normalize('NFD', GLYPHS[token[0]])[0]
            if plain not in GLYPHS[:0x4F]:
                raise ValueError('Glifo incompatible con la fuente de 8×8.')
            out.append(GLYPHS.index(plain))
        else:
            out.extend(token)
    return bytes(out)


def match_case(word, replacement):
    if word.isupper():
        return replacement.upper()
    if word[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def mexican_text(text):
    for original, localized in WORDING.items():
        text = text.replace(original, localized)
    text = REGIONAL_PATTERN.sub(lambda m: match_case(m[0], REGIONAL_WORDS[m[0].lower()]), text)
    return AFFIRMATIVE_VALE.sub(
        lambda m: m[1] + match_case(m[2], 'sa-sale' if '-' in m[2] else 'sale'), text,
    )


def localize_wording(data):
    out = bytearray()
    text = []
    for token in data:
        if token[0] < 0x80:
            text.append(GLYPHS[token[0]])
            continue
        out.extend(GLYPHS.index(c) for c in mexican_text(''.join(text)))
        out.extend(token)
        text.clear()
    return bytes(out)


def apply_table(roms, result, group, count, end, slots, omitted, totals):
    for i in range(count):
        current_slot = slots[2] + 4 * i
        try:
            usa, esp, beta = (message(blob, slot + 4 * i, end) for blob, slot in zip(roms, slots))
            correction = TEXT_CORRECTIONS.get((group, i))
            if correction is None:
                adapted, reason = adapt(usa, esp, beta)
                if reason:
                    raise ValueError(reason)
            else:
                adapted = list(tokens(encode(correction)))
                if [t for t in adapted if t[0] >= 0xF7 and t[0] != 0xFD] != [t for t in beta if t[0] >= 0xF7 and t[0] != 0xFD]:
                    raise ValueError('La corrección cambia los códigos del mensaje.')
            data = compact_label(adapted) if end == 254 else localize_wording(adapted)
            if end == 254:
                if (label := LABEL_CORRECTIONS.get((group, i))) is not None:
                    data = encode(label)[:-2] + b'\xfe'
                limit = LABEL_LIMITS.get(group, len(beta) - 1)
                if len(data) - 1 > limit:
                    raise ValueError(f'rótulo de más de {limit} caracteres')
        except ValueError as error:
            omitted.append((group, i, str(error)))
            continue
        if data != b''.join(beta):
            put_pointer(result, current_slot, len(result))
            result.extend(data)
            totals[group] += 1


def encode(text):
    out = bytearray()
    for part in re.split(r'(<[^<>]+>|\|\||\|)', text):
        if part.startswith('<'):
            out.extend(bytes.fromhex(part[1:-1]))
        elif part in ('||', '|'):
            out.append(0xFC if part == '||' else 0xFD)
        else:
            out.extend(GLYPHS.index(c) for c in part)
    if not re.search(r'<FF [0-9A-Fa-f]{2}>$', text):
        out.extend(b'\xff\x00')
    return bytes(out)


def decode(data):
    return ''.join(GLYPHS[t[0]] if t[0] < 0x80 else {0xFC: '||', 0xFD: '|'}.get(t[0], f"<{t.hex(' ').upper()}>") for t in data)


def project_lines(beta):
    """Los diálogos propios de la expansión (banco 16), en inglés."""
    bank = pointer(beta, address_of(BANKS) + 4 * 16)
    lines = []
    while True:
        try:
            lines.append((bank + 4 * len(lines), message(beta, bank + 4 * len(lines), 255)))
        except (ValueError, struct.error):
            return lines


def apply_project(beta, result, omitted):
    folder = Path(__file__).with_name('es-MX')
    translations = json.loads((folder / 'bank_16.json').read_text(encoding='utf-8'))
    sources = json.loads((folder / 'bank_16_en.json').read_text(encoding='utf-8'))
    total = 0
    for index, (slot, english) in enumerate(project_lines(beta)):
        line = translations.get(str(index))
        if line is None or sources.get(str(index)) != decode(english):
            # Se queda en inglés hasta que alguien revise la traducción.
            omitted.append(('bank_16', index, 'diálogo nuevo sin traducir' if line is None else 'cambió el texto en inglés'))
            continue
        translated = encode(line)
        if control_sequence(english, match_boxes=True) != control_sequence(tokens(translated), match_boxes=True):
            raise ValueError(f'Banco 16, entrada {index}: cambiaron los códigos de control.')
        put_pointer(result, slot, len(result))
        result.extend(translated)
        total += 1
    return total


def localize_part_names(beta, result):
    table = address_of(0x881E4C)
    translations = {'ANTENNA': 'ANTENA', 'SWORD': 'ESPADA', 'SNIPE RIFLE': 'RIFLE PRECISO'}
    for index in range(480):
        at = table + 4 * index
        original = ''.join(GLYPHS[t[0]] for t in message(beta, at, 254)[:-1])
        if original in translations:
            put_pointer(result, at, len(result))
            result.extend(encode(translations[original])[:-2] + b'\xfe')


def decompress(data, at):
    if data[at] != 0x10:
        raise ValueError(f'Cabecera de gráficos inesperada en {at:#x}.')
    size = int.from_bytes(data[at + 1:at + 4], 'little')
    i = at + 4
    out = bytearray()
    while len(out) < size:
        flags = data[i]
        i += 1
        for bit in range(7, -1, -1):
            if flags & (1 << bit):
                word = int.from_bytes(data[i:i + 2], 'big')
                i += 2
                for _ in range((word >> 12) + 3):
                    out.append(out[-((word & 0xFFF) + 1)])
            else:
                out.append(data[i])
                i += 1
            if len(out) >= size:
                break
    if len(out) != size:
        raise ValueError('Tamaño de gráficos inesperado.')
    return out


def title_prompt(usa, esp, beta, result):
    source = decompress(esp, 0x7DE404)
    original = decompress(usa, 0x7ADDDC)
    active = pointer(beta, address_of(0x71FA8))
    expanded = decompress(beta, active)
    tiles = (0xE0, 0x100, 0x101, 0x104, 0x106, 0x108, 0x10B, 0x10C)
    for tile in tiles:
        start = tile * 32
        end = start + 32
        if expanded[start:end] != original[start:end]:
            raise ValueError('El gráfico de inicio de la beta 4 presenta un cambio inesperado.')
        expanded[start:end] = source[start:end]
    # El bloque activo de beta 4 usa LZ77 sin referencias. Se conservan su tamaño y sus punteros.
    for start in range(0, len(expanded), 8):
        offset = active + 4 + start // 8 * 9
        if beta[offset] != 0:
            raise ValueError('Formato inesperado en el gráfico de inicio de la beta 4.')
        data = expanded[start:start + 8]
        result[offset + 1:offset + 1 + len(data)] = data
    if decompress(result, active) != expanded:
        raise ValueError('El gráfico modificado no se pudo verificar.')


def append_graphics(result, slot, graphics):
    result.extend(b'\0' * (-len(result) % 4))
    offset = len(result)
    put_pointer(result, slot, offset)
    result.extend(b'\x10' + len(graphics).to_bytes(3, 'little'))
    for start in range(0, len(graphics), 8):
        result.extend(b'\0')
        result.extend(graphics[start:start + 8])
    if decompress(result, offset) != graphics:
        raise ValueError('No se pudo verificar el bloque gráfico del menú de inicio.')


def title_menu(esp, beta, result):
    spanish_tiles = decompress(esp, 0x796350)
    tiles = decompress(beta, pointer(beta, address_of(0x608C8)))
    indices = {bytes(tiles[i:i + 32]): i // 32 for i in range(0, len(tiles), 32)}
    for beta_slot, spanish_map in ((address_of(0x608B8), 0x797AEC), (address_of(0x608BC), 0x797CF8)):
        layout = decompress(beta, pointer(beta, beta_slot))
        labels = decompress(esp, spanish_map)
        if layout[:8] != labels[:8] or layout[:8] != struct.pack('<II', 32, 32):
            raise ValueError('Dimensiones inesperadas en el menú de inicio.')
        # Los tres rótulos ocupan las filas 1–2, 4–5 y 7–8. El panel comienza en la 9.
        for at in range(16, 16 + 9 * 32 * 2, 2):
            value = struct.unpack_from('<H', labels, at)[0]
            tile = (value & 0x3FF) * 32
            pixels = bytes(spanish_tiles[tile:tile + 32])
            if len(pixels) != 32:
                raise ValueError('El menú español hace referencia a un tile inválido.')
            if pixels not in indices:
                indices[pixels] = len(tiles) // 32
                tiles.extend(pixels)
            struct.pack_into('<H', layout, at, (value & 0xFC00) | indices[pixels])
        append_graphics(result, beta_slot, layout)
    if len(tiles) > 512 * 32:
        raise ValueError('Los rótulos nuevos invaden el espacio del panel de opciones.')
    append_graphics(result, address_of(0x608C8), tiles)


def option_text(text, centered=False):
    ink_width = 5 * len(text) + 1
    width = (ink_width + 7) // 8 * 8
    inset = (width - ink_width) // 2 if centered else 0
    pixels = bytearray(width * 8)
    ink = {}
    for index, letter in enumerate(text):
        glyph = OPTION_FONT[letter]
        for y, bits in enumerate(glyph, 7 - len(glyph)):
            for x in range(4):
                if int(bits, 16) & (8 >> x):
                    ink[inset + 5 * index + x + 1, y] = 1 if y < 5 else 2
    # El color 3 es el contorno tanto en los rótulos como en los valores seleccionables.
    for x, y in ink:
        for outline_y in range(max(0, y - 1), min(8, y + 2)):
            for outline_x in range(x - 1, x + 2):
                pixels[outline_y * width + outline_x] = 3
    for (x, y), color in ink.items():
        pixels[y * width + x] = color
    for x in range(0, width, 8):
        yield bytes(pixels[y * width + xx] | pixels[y * width + xx + 1] << 4
                    for y in range(8) for xx in range(x, x + 8, 2))


def options_panel(beta, result):
    atlas = pointer(beta, address_of(0x60520))
    size = pointer(beta, address_of(0x60528))
    layout_at = pointer(beta, address_of(0x6052C))
    masks_at = pointer(beta, address_of(0x6044C))
    tiles = bytearray(beta[atlas:atlas + struct.unpack_from('<I', beta, size)[0]])
    layout = list(struct.unpack_from('<171H', beta, layout_at))
    masks = list(struct.unpack_from('<12H', beta, masks_at))
    indices = {bytes(tiles[i:i + 32]): i // 32 + 512 for i in range(0, len(tiles), 32)}
    choices = (
        ('TIEMPO', ((6, 'LARGO'), (10, 'NORMAL'), (15, 'CORTO'))),
        ('MENSAJES', ((12, 'SÍ'), (16, 'NO'))),
        ('MÚSICA', ()),
        ('ESCENAS', ((12, 'SÍ'), (16, 'NO'))),
    )
    for row, (label, values) in enumerate(choices):
        at = row * 38
        clear_until = 9 if not values else 19
        layout[at + 2:at + clear_until] = [0x4000] * (clear_until - 2)
        for x, text, value_index in [(2, label, None)] + [(x, v, i) for i, (x, v) in enumerate(values)]:
            mask = 0
            for col, tile in enumerate(option_text(text, centered=value_index is not None), x):
                if col >= clear_until or layout[at + col] != 0x4000:
                    raise ValueError(f'El rótulo {text} se superpone en el panel de opciones.')
                if tile not in indices:
                    indices[tile] = len(tiles) // 32 + 512
                    tiles.extend(tile)
                layout[at + col] = (0x6000 if value_index is None else 0x8000) | indices[tile]
                if value_index is not None:
                    mask |= 0x8000 >> (col - 3)
            if value_index is not None:
                masks[row * 3 + value_index] = mask
    if len(tiles) > (896 - 512) * 32:
        raise ValueError('El panel de opciones excede la memoria de gráficos disponible.')
    result.extend(b'\0' * (-len(result) % 4))
    put_pointer(result, address_of(0x60520), len(result))
    result.extend(tiles)
    struct.pack_into('<I', result, size, len(tiles))
    struct.pack_into('<171H', result, layout_at, *layout)
    struct.pack_into('<12H', result, masks_at, *masks)


def confirmation_prompt(esp, beta, result):
    text_at = pointer(beta, address_of(0x610C4))
    data = encode('Si guardas una partida nueva,|perderás la anterior. ¿Continuar?<FF 04>')
    if len(data) > 0x53:
        raise ValueError('La confirmación de partida nueva no cabe en el búfer.')
    result[text_at:text_at + 0x53] = data.ljust(0x53, b'\0')
    # Etiquetas y mapa de Sí/No usan la misma ventana y el mismo formato en las dos ediciones.
    labels, layout = address_of(0x4FF1F8), address_of(0x4FFFA4)
    result[labels:labels + 0x6C] = esp[0x5B5310:0x5B537C]
    result[layout:layout + 0x2C] = esp[0x5B60E0:0x5B610C]


def name_entry(esp, beta, result):
    tile_slot, map_slot = address_of(0x62C80), address_of(0x62C74)
    tiles = decompress(beta, pointer(beta, tile_slot))
    layout = decompress(beta, pointer(beta, map_slot))
    spanish_tiles = decompress(esp, 0x79B760)
    spanish_layout = decompress(esp, 0x79D3DC)
    if layout[:8] != spanish_layout[:8] or layout[:8] != struct.pack('<II', 32, 32):
        raise ValueError('Dimensiones inesperadas en la pantalla de nombre.')
    indices = {bytes(tiles[i:i + 32]): i // 32 for i in range(0, len(tiles), 32)}
    # El teclado de España incluye teclas distintas. Solo se pasan encabezado, indicación y botones.
    regions = ((range(2), range(30)), (range(2, 6), range(16, 30)), (range(17, 20), range(3, 27)))
    for rows, columns in regions:
        for row in rows:
            for col in columns:
                at = 16 + 2 * (row * 32 + col)
                value = struct.unpack_from('<H', spanish_layout, at)[0]
                tile = 32 * (value & 0x3FF)
                pixels = bytes(spanish_tiles[tile:tile + 32])
                if len(pixels) != 32:
                    raise ValueError('La pantalla española hace referencia a un tile inválido.')
                if pixels not in indices:
                    indices[pixels] = len(tiles) // 32
                    tiles.extend(pixels)
                struct.pack_into('<H', layout, at, (value & 0xFC00) | indices[pixels])
    # El juego añade 0x1000 bytes de medallas tras el atlas, antes de los mapas de fondo.
    if len(tiles) + 0x1000 > 0xA800:
        raise ValueError('Los gráficos de nombre invaden el mapa de fondo.')
    append_graphics(result, tile_slot, tiles)
    append_graphics(result, map_slot, layout)


def build(usa, esp, beta):
    roms = usa, esp, beta
    result = bytearray(beta)
    omitted = []
    totals = Counter()
    for index, count in enumerate(BANK_COUNTS):
        slots = tuple(pointer(blob, table + 4 * index) for blob, table in zip(roms, (0x47E45C, 0x483E48, address_of(BANKS))))
        apply_table(roms, result, f'bank_{index:02d}', count, 255, slots, omitted, totals)
    for group, count, end, us, es, dest in TABLES:
        apply_table(roms, result, group, count, end, (us, es, address_of(dest)), omitted, totals)
    project = apply_project(beta, result, omitted)
    title_prompt(usa, esp, beta, result)
    title_menu(esp, beta, result)
    options_panel(beta, result)
    confirmation_prompt(esp, beta, result)
    name_entry(esp, beta, result)
    install_menu_graphics(esp, beta, result)
    localize_part_names(beta, result)
    if len(result) > 0x1000000:
        raise ValueError('La ROM supera el rango de direcciones del formato IPS.')
    return result, totals, omitted, project


def localize(usa, esp, beta, layout):
    """ROM en español de una versión, con los nombres de su `layout_*.json`."""
    if hashlib.sha1(beta).hexdigest() != layout['rom']['sha1']:
        raise ValueError('La ROM de la expansión no es la de ese archivo de layout.')
    use(beta, layout['symbols'])
    return build(usa, esp, beta)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('usa', type=Path)
    parser.add_argument('espana', type=Path)
    parser.add_argument('beta', type=Path, help='ROM oficial de la expansión en inglés')
    parser.add_argument('layout', type=Path, help='layout_*.json publicado con esa versión')
    parser.add_argument('salida', type=Path, help='carpeta nueva para la ROM y el informe')
    args = parser.parse_args()
    try:
        usa = check_rom(args.usa, USA_SHA1)
        esp = check_rom(args.espana, SPAIN_SHA1)
        beta = args.beta.read_bytes()
        result, totals, omitted, project = localize(usa, esp, beta, json.loads(args.layout.read_text(encoding='utf-8')))
        args.salida.mkdir(parents=True, exist_ok=False)
        (args.salida / f'{args.beta.stem}-es-MX.gba').write_bytes(result)
        report = ['# Cotejo de textos', '', f'Textos sustituidos desde España: {sum(totals.values())}.',
                  f'Diálogos de la expansión adaptados a español mexicano: {project}.',
                  f'Entradas pendientes por códigos, tamaño o diferencias entre versiones: {len(omitted)}.',
                  f'CRC32 de la versión de entrada: `{zlib.crc32(beta):08X}`.',
                  f'CRC32 ROM resultante: `{zlib.crc32(result):08X}`.', '', '## Sustituciones', '']
        report.extend(f'- `{group}` ({count})' for group, count in totals.items())
        report += ['', '## Entradas que requieren revisión', '',
                   'Quedan textos sueltos, algunos rótulos gráficos, nombres de piezas y cadenas añadidas fuera del banco 16.', '']
        report.extend(f'- `{group}[{index}]` {reason}' for group, index, reason in omitted)
        (args.salida / 'cotejo.md').write_text('\n'.join(report) + '\n', encoding='utf-8')
        print('\n'.join(report[:8]))
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
