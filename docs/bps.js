// BPS patches (byuu's beat format) and CRC32, in the browser. The ROM never leaves the page.
const CRC_TABLE = Uint32Array.from({ length: 256 }, (_, n) => {
  for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1;
  return n >>> 0;
});

export function crc32(bytes) {
  let c = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

export const hex = (n) => n.toString(16).toUpperCase().padStart(8, "0");

export function applyBps(src, patch) {
  const view = new DataView(patch.buffer, patch.byteOffset, patch.byteLength);
  const end = patch.length - 12;
  if (String.fromCharCode(...patch.subarray(0, 4)) !== "BPS1") throw new Error("not a BPS patch");
  if (crc32(patch.subarray(0, -4)) !== view.getUint32(end + 8, true)) throw new Error("damaged patch download");
  if (crc32(src) !== view.getUint32(end, true)) throw new Error("wrong base ROM for this patch");

  let at = 4;
  const num = () => {
    let n = 0, shift = 1;
    for (;;) {
      const x = patch[at++];
      n += (x & 0x7f) * shift;
      if (x & 0x80) return n;
      shift *= 128;
      n += shift;
    }
  };
  const signed = () => {
    const n = num();
    return n & 1 ? -Math.floor(n / 2) : Math.floor(n / 2);
  };

  num(); // source size: the CRC32 above already settles it
  const out = new Uint8Array(num());
  const metadata = num(); // before touching at: num() moves it
  at += metadata;
  let pos = 0, srcAt = 0, outAt = 0;
  while (at < end) {
    const d = num(), len = Math.floor(d / 4) + 1;
    switch (d & 3) {
      case 0: // SourceRead
        out.set(src.subarray(pos, pos + len), pos);
        break;
      case 1: // TargetRead
        out.set(patch.subarray(at, at + len), pos);
        at += len;
        break;
      case 2: // SourceCopy
        srcAt += signed();
        out.set(src.subarray(srcAt, srcAt + len), pos);
        srcAt += len;
        break;
      case 3: // TargetCopy: may overlap what it is writing
        outAt += signed();
        for (let i = 0; i < len; i++) out[pos + i] = out[outAt++];
        break;
    }
    pos += len;
  }
  if (crc32(out) !== view.getUint32(end + 4, true)) throw new Error("the patched ROM came out wrong");
  return out;
}
