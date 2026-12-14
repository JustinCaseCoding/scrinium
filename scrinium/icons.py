from __future__ import annotations

import os
import struct
import sys
import zlib

SIZES = (16, 24, 32, 48, 64, 128, 256)

GRID = 240.0
RADIUS = 28.0
BASE_BOX = (20.0, 40.0, 200.0, 220.0)
SLICE_BOX = (124.0, 26.0, 214.0, 116.0)
NOTCH_X = 110.0
NOTCH_Y = 130.0

BASE_FROM = (30, 58, 138)
BASE_TO = (59, 130, 246)
SLICE_FROM = (56, 189, 248)
SLICE_TO = (129, 140, 248)


def _gradient(su: float, sv: float, box, start, end):
    x0, y0, x1, y1 = box
    t = ((su - x0) / (x1 - x0) + (y1 - sv) / (y1 - y0)) / 2.0
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    return tuple(start[i] + (end[i] - start[i]) * t for i in range(3))


def _in_round_rect(su: float, sv: float, box, r: float) -> bool:
    x0, y0, x1, y1 = box
    if su < x0 or su > x1 or sv < y0 or sv > y1:
        return False
    dx = max(x0 + r - su, su - (x1 - r), 0.0)
    dy = max(y0 + r - sv, sv - (y1 - r), 0.0)
    return dx * dx + dy * dy <= r * r


def _slice_hit(su: float, sv: float) -> bool:
    x0, y0, x1, y1 = SLICE_BOX
    if su < x0 or su > x1 or sv < y0 or sv > y1:
        return False
    if su > x1 - RADIUS and sv < y0 + RADIUS:
        dx = su - (x1 - RADIUS)
        dy = (y0 + RADIUS) - sv
        return dx * dx + dy * dy <= RADIUS * RADIUS
    return True


def _sample(su: float, sv: float):
    if _in_round_rect(su, sv, BASE_BOX, RADIUS) and not (su > NOTCH_X and sv < NOTCH_Y):
        return _gradient(su, sv, BASE_BOX, BASE_FROM, BASE_TO)
    if _slice_hit(su, sv):
        return _gradient(su, sv, SLICE_BOX, SLICE_FROM, SLICE_TO)
    return None


def _render(size: int) -> bytes:
    ss = 4
    step = GRID / (size * ss)
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            hits = 0
            acc = [0.0, 0.0, 0.0]
            for sy in range(ss):
                sv = (y * ss + sy + 0.5) * step
                for sx in range(ss):
                    su = (x * ss + sx + 0.5) * step
                    color = _sample(su, sv)
                    if color is None:
                        continue
                    hits += 1
                    acc[0] += color[0]
                    acc[1] += color[1]
                    acc[2] += color[2]
            if not hits:
                row += bytes((0, 0, 0, 0))
                continue
            row += bytes((int(acc[0] / hits + 0.5), int(acc[1] / hits + 0.5),
                          int(acc[2] / hits + 0.5),
                          int(round(255 * hits / (ss * ss)))))
        rows.append(bytes(row))
    return b"".join(rows)


def _chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def png_bytes(size: int) -> bytes:
    raw = _render(size)
    stride = size * 4
    raw = b"".join(b"\x00" + raw[i:i + stride] for i in range(0, len(raw), stride))
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(raw, 9)) + _chunk(b"IEND", b""))


def build_png(path: str, size: int = 512) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png_bytes(size))
    return path


def build_ico(path: str, sizes=SIZES) -> str:
    images = [(s, png_bytes(s)) for s in sizes]
    out = bytearray(struct.pack("<HHH", 0, 1, len(images)))
    offset = 6 + 16 * len(images)
    header_size = offset
    for size, png in images:
        out += struct.pack("<BBBBHHII",
                           0 if size >= 256 else size,
                           0 if size >= 256 else size,
                           0, 0, 1, 32, len(png), offset)
        offset += len(png)
    for _size, png in images:
        out += png
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(bytes(out))
    assert len(out) == header_size + sum(len(p) for _s, p in images)
    return path


def main() -> int:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assets = os.path.join(root, "assets")
    package = os.path.dirname(os.path.abspath(__file__))
    ico = build_ico(os.path.join(assets, "scrinium.ico"))
    png = build_png(os.path.join(assets, "scrinium.png"), 512)
    shipped = build_png(os.path.join(package, "scrinium.png"), 256)
    print(f"wrote {ico} ({os.path.getsize(ico)} bytes, {len(SIZES)} sizes)")
    print(f"wrote {png} ({os.path.getsize(png)} bytes, 512 px)")
    print(f"wrote {shipped} ({os.path.getsize(shipped)} bytes, 256 px)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
