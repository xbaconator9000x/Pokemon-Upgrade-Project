"""Apply a BPS or UPS patch: apply_patch.py <base> <patch> <out>. Checks the base CRC32 the patch expects."""
import sys
import zlib


def vlq(b, o):
    x, s = 0, 1
    while True:
        c = b[o]
        o += 1
        x += (c & 0x7F) * s
        if c & 0x80:
            return x, o
        s <<= 7
        x += s


def crc(d):
    return zlib.crc32(d) & 0xFFFFFFFF


def le32(b, o):
    return int.from_bytes(b[o:o + 4], "little")


def bps(src, p):
    o = 4
    ssz, o = vlq(p, o)
    tsz, o = vlq(p, o)
    msz, o = vlq(p, o)
    o += msz
    if len(src) != ssz or crc(src) != le32(p, len(p) - 12):
        raise SystemExit(f"wrong base ROM (patch wants {ssz} bytes, crc {le32(p, len(p) - 12):08x}; got {len(src)}, {crc(src):08x})")
    out = bytearray(tsz)
    w = sr = tr = 0
    end = len(p) - 12
    while o < end:
        v, o = vlq(p, o)
        a, n = v & 3, (v >> 2) + 1
        if a == 0:
            out[w:w + n] = src[w:w + n]
        elif a == 1:
            out[w:w + n] = p[o:o + n]
            o += n
        else:
            d, o = vlq(p, o)
            d = -(d >> 1) if d & 1 else d >> 1
            if a == 2:
                sr += d
                out[w:w + n] = src[sr:sr + n]
                sr += n
            else:
                tr += d
                for i in range(n):
                    out[w + i] = out[tr + i]
                tr += n
        w += n
    if crc(bytes(out)) != le32(p, len(p) - 8):
        raise SystemExit("patched ROM fails its checksum")
    return bytes(out)


def ups(src, p):
    o = 4
    ssz, o = vlq(p, o)
    tsz, o = vlq(p, o)
    if crc(src) != le32(p, len(p) - 12):
        raise SystemExit(f"wrong base ROM (patch wants crc {le32(p, len(p) - 12):08x}; got {crc(src):08x})")
    out = bytearray(src.ljust(max(ssz, tsz), b"\0"))
    pos, end = 0, len(p) - 12
    while o < end:
        d, o = vlq(p, o)
        pos += d
        while p[o]:
            out[pos] ^= p[o]
            pos += 1
            o += 1
        o += 1
        pos += 1
    return bytes(out[:tsz])


def ips(src, p):
    """IPS: records of (offset, size, data) or RLE (size 0); optional 3-byte truncate length after EOF."""
    out = bytearray(src)
    o = 5
    while p[o:o + 3] != b"EOF":
        off = int.from_bytes(p[o:o + 3], "big")
        n = int.from_bytes(p[o + 3:o + 5], "big")
        o += 5
        if n == 0:
            n = int.from_bytes(p[o:o + 2], "big")
            data = p[o + 2:o + 3] * n
            o += 3
        else:
            data = p[o:o + n]
            o += n
        if off + len(data) > len(out):
            out.extend(b"\xff" * (off + len(data) - len(out)))
        out[off:off + len(data)] = data
    if len(p) - o - 3 == 3:
        del out[int.from_bytes(p[o + 3:o + 6], "big"):]
    return bytes(out)


if __name__ == "__main__":
    base, patch, dest = sys.argv[1:4]
    s, p = open(base, "rb").read(), open(patch, "rb").read()
    res = bps(s, p) if p[:4] == b"BPS1" else ups(s, p) if p[:4] == b"UPS1" else ips(s, p) if p[:5] == b"PATCH" else sys.exit("not a BPS, UPS or IPS patch")
    open(dest, "wb").write(res)
    print("wrote", dest, len(res), "bytes")
