"""release_layout.py - Write the layout file of a release ROM, for tools that patch the release binary (translations).

Usage: py -3.12 tools/release_layout.py --map TREE/medabots_rokusho.map --rom TREE/medabots_rokusho.gba
                                        --out layout_beta4.json [--name "beta 4"]

The file says, for that exact ROM (sha1/crc32/size):
  symbols        name -> ROM file offset (0x08xxxxxx symbols of the .map: code and data)
  pointer_slots  name -> file offsets of the 4-byte aligned words that hold that symbol's address (literal pools and
                 pointer tables), so a tool can redirect an asset without knowing the build's offsets
A tool reads offsets by name instead of hard-coding them; each release ships its own file.
"""
import argparse
import hashlib
import json
import re
import struct
import zlib
from collections import defaultdict
from pathlib import Path

GBA = 0x08000000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", required=True)
    ap.add_argument("--rom", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default="")
    a = ap.parse_args()
    rom = Path(a.rom).read_bytes()
    text = Path(a.map).read_text(encoding="utf-8", errors="replace")
    symbols = {}
    for addr, name in re.findall(r"^\s+0x(08[0-9a-f]{6})\s+([A-Za-z_]\w*)\s*$", text, re.M):
        off = int(addr, 16) - GBA
        if off < len(rom):
            symbols.setdefault(name, off)
    by_addr = defaultdict(list)
    for name, off in symbols.items():
        by_addr[off + GBA].append(name)
    slots = defaultdict(list)
    for at in range(0, len(rom) - 3, 4):
        v = struct.unpack_from("<I", rom, at)[0]
        if v in by_addr:
            for name in by_addr[v]:
                slots[name].append(at)
    out = {
        "release": a.name,
        "rom": {"size": len(rom), "crc32": f"{zlib.crc32(rom):08X}", "sha1": hashlib.sha1(rom).hexdigest()},
        "base": GBA,
        "symbols": dict(sorted(symbols.items(), key=lambda kv: kv[1])),
        "pointer_slots": {k: slots[k] for k in sorted(slots, key=lambda k: symbols[k])},
    }
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"{a.out}: {len(symbols)} symbols, {sum(map(len, slots.values()))} pointer slots, "
          f"CRC32 {out['rom']['crc32']}")


if __name__ == "__main__":
    main()
