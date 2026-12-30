"""Pixel-level comparison for browser PNGs. File integrity always uses the exact PNG hash."""

from __future__ import annotations

import hashlib
import struct
import zlib
from itertools import combinations

from tools.protocol import require

from .spec import SPEC

POLICY = SPEC["visual"]
MAX_PIXELS = 32_000_000
MAX_FILE = 64 * 1024 * 1024
STATES = ("initial", "changed", "narrow")


def load_image(path, fingerprint):
    """Decode only the bounded, non-interlaced RGB(A) format used by the capture API."""
    require(0 < path.stat().st_size <= MAX_FILE, "invalid screenshot size")
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == fingerprint, "screenshot hash mismatch")
    require(data[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "invalid screenshot")
    offset = 8
    compressed = bytearray()
    meta = []
    while offset < len(data):
        require(offset + 12 <= len(data), "truncated PNG chunk")
        length, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + length
        require(
            end + 4 <= len(data)
            and zlib.crc32(data[offset + 4 : end]) == int.from_bytes(data[end : end + 4], "big"),
            "invalid PNG checksum",
        )
        value = data[offset + 8 : end]
        if kind == b"IHDR":
            require(offset == 8 and length == 13, "duplicate PNG header")
            width, height, depth, mode, compression, filters, interlace = struct.unpack(">IIBBBBB", value)
            require(
                width >= 320
                and height >= 100
                and width * height <= MAX_PIXELS
                and mode in (2, 6)
                and depth == 8
                and not any((compression, filters, interlace)),
                "expected 8-bit, non-interlaced browser RGB(A) PNG",
            )
            channels = 3 if mode == 2 else 4
        elif kind == b"IDAT":
            compressed.extend(value)
        elif kind == b"IEND":
            require(length == 0 and end + 4 == len(data), "invalid PNG ending")
            break
        else:
            require(
                kind in (b"sRGB", b"eXIf", b"gAMA", b"cHRM", b"pHYs", b"iCCP", b"cICP"),
                "unexpected PNG metadata",
            )
            meta.append((kind, value))
        offset = end + 4
    else:
        raise ValueError("missing PNG ending")
    stride = width * channels + 1
    size = stride * height
    inflater = zlib.decompressobj()
    try:
        pixels = inflater.decompress(compressed, size + 1)
    except zlib.error as error:
        raise ValueError("invalid PNG stream") from error
    require(
        len(pixels) == size and inflater.eof and not inflater.unused_data and max(pixels[::stride]) <= 4,
        "invalid PNG scanlines",
    )
    return (width, height, channels, meta), pixels


def scanlines(image):
    """Reverse the five PNG prediction filters one scanline at a time."""
    (width, height, channels, _), data = image
    stride = width * channels + 1
    previous = bytes(stride - 1)
    for y in range(height):
        start = y * stride
        mode = data[start]
        row = bytearray(data[start + 1 : start + stride])
        if mode:
            for i, value in enumerate(row):
                left = row[i - channels] if i >= channels else 0
                above = previous[i]
                if mode == 1:
                    base = left
                elif mode == 2:
                    base = above
                elif mode == 3:
                    base = (left + above) // 2
                else:
                    corner = previous[i - channels] if i >= channels else 0
                    predict = left + above - corner
                    a, b, c = abs(predict - left), abs(predict - above), abs(predict - corner)
                    base = left if a <= b and a <= c else above if b <= c else corner
                row[i] = (value + base) & 255
        yield row
        previous = row


def difference(first, second):
    require(first[0] == second[0], "screenshot dimensions, colour format or metadata differ")
    width, height, channels, _ = first[0]
    budget = min(POLICY["max_pixels"], width * height * POLICY["pixels_per_million"] // 1_000_000)
    changed = maximum = 0
    for y, (a, b) in enumerate(zip(scanlines(first), scanlines(second), strict=True)):
        if a == b:
            continue
        for i in range(0, len(a), channels):
            if a[i : i + channels] == b[i : i + channels]:
                continue
            changed += 1
            delta = max(abs(a[i + k] - b[i + k]) for k in range(3))
            maximum = max(maximum, delta)
            require(
                (channels != 4 or a[i + 3] == b[i + 3])
                and delta <= POLICY["max_rgb_delta"]
                and changed <= budget,
                f"screenshots differ at ({i // channels}, {y}), RGB delta {delta}, {changed} pixels, limit {budget}",
            )
    return changed, maximum


def compare(proofs, folders):
    """Compare each distinct pair. A chain of near matches cannot hide a larger change."""
    stats = {}
    for state in STATES:
        unique = {}
        for key, proof in proofs.items():
            unique.setdefault(proof["images"][state], key)
        require(len(unique) == 1 or folders is not None, "screenshots differ, raw files required")
        if folders is None:
            continue
        largest = maximum = 0
        if len(unique) == 1:
            fingerprint, key = next(iter(unique.items()))
            shape, _ = load_image(folders[key] / (state + ".png"), fingerprint)
        else:
            for (left, one), (right, two) in combinations(unique.items(), 2):
                try:
                    a = load_image(folders[one] / (state + ".png"), left)
                    b = load_image(folders[two] / (state + ".png"), right)
                    shape = a[0]
                    count, delta = difference(a, b)
                    largest = max(largest, count)
                    maximum = max(maximum, delta)
                except ValueError as error:
                    raise ValueError(f"{state} · {one} and {two} · {error}") from error
        stats[state] = dict(
            width=shape[0],
            height=shape[1],
            variants=len(unique),
            max_changed_pixels=largest,
            max_rgb_delta=maximum,
        )
    return stats
