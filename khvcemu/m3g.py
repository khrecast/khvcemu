"""Minimal M3G (JSR-184) container reader/writer, enough to patch the plain-
text scene scripts Superscape stored inside KH's .m3g files.

File: 12-byte identifier, then sections:
    u8  compression (0 = none, 1 = zlib)
    u32 total section length (including these 9 bytes and the checksum)
    u32 uncompressed data length
    ... data ...
    u32 Adler-32 checksum over everything in the section before it
"""

from __future__ import annotations

import struct
import zlib

IDENT = b"\xabJSR184\xbb\r\n\x1a\n"
SWERVE_IDENT = b"\xbbSWERVE\xab\r\n\x1a\n"   # Superscape's own variant


def read_sections(data: bytes, limit: int | None = None):
    """Read sections, with strict validation and a per-section size cap when given a limit."""
    if not (data.startswith(IDENT) or data.startswith(SWERVE_IDENT)):
        raise ValueError("not an M3G file")
    if limit is not None and limit < 0:
        raise ValueError("M3G section size limit must be nonnegative")
    p = len(IDENT)
    out = []
    while p + 9 <= len(data):
        comp = data[p]
        total, unc = struct.unpack_from("<II", data, p + 1)
        end = p + total
        if limit is None:
            body = data[p + 9:end - 4]
            raw = zlib.decompress(body) if comp == 1 else body
        else:
            if total < 13 or end > len(data):
                raise ValueError("invalid M3G section length")
            if comp not in (0, 1):
                raise ValueError("invalid M3G section compression")
            if unc > limit:
                raise ValueError("declared M3G section size exceeds limit")

            section = memoryview(data)[p:end - 4]
            checksum, = struct.unpack_from("<I", data, end - 4)
            if zlib.adler32(section) != checksum:
                raise ValueError("invalid M3G section checksum")

            if comp == 1:
                stream = zlib.decompressobj()
                try:
                    raw = stream.decompress(section[9:], limit + 1)
                except zlib.error as exc:
                    raise ValueError("invalid compressed M3G section") from exc
                if len(raw) > limit:
                    raise ValueError("M3G section exceeds size limit")
                if not stream.eof or stream.unused_data or stream.unconsumed_tail:
                    raise ValueError("M3G section must contain one complete zlib stream")
            else:
                if len(section) - 9 > limit:
                    raise ValueError("M3G section exceeds size limit")
                raw = data[p + 9:end - 4]
            if len(raw) != unc:
                raise ValueError("M3G section size does not match its declaration")
        out.append((comp, raw))
        p = end
    if limit is not None and p != len(data):
        raise ValueError("trailing bytes after M3G sections")
    return out


def user_params(raw: bytes) -> list:
    """Return each Object3D's type, user ID, track indexes, parameters, and remaining data."""
    p = 0
    out = []
    while p < len(raw):
        if len(raw) - p < 5:
            raise ValueError("truncated M3G object header")
        obj_type, size = struct.unpack_from("<BI", raw, p)
        p += 5
        end = p + size
        if end > len(raw) or size < 12:
            raise ValueError("invalid M3G object length")

        user_id, track_count = struct.unpack_from("<II", raw, p)
        p += 8
        track_size = 4 * track_count
        if p + track_size + 4 > end:
            raise ValueError("M3G animation tracks exceed object length")
        tracks = list(struct.unpack_from(f"<{track_count}I", raw, p))
        p += track_size
        param_count, = struct.unpack_from("<I", raw, p)
        p += 4

        params = []
        for _ in range(param_count):
            if p + 8 > end:
                raise ValueError("M3G parameter header exceeds object length")
            param_id, size = struct.unpack_from("<II", raw, p)
            p += 8
            if p + size > end:
                raise ValueError("M3G parameter data exceeds object length")
            params.append((param_id, raw[p:p + size]))
            p += size
        out.append((obj_type, user_id, tracks, params, raw[p:end]))
        p = end
    return out


def write_sections(sections, ident: bytes = IDENT) -> bytes:
    out = bytearray(ident)
    for comp, raw in sections:
        body = zlib.compress(raw, 9) if comp == 1 else raw
        head = struct.pack("<BII", comp, 9 + len(body) + 4, len(raw))
        sec = head + body
        out += sec + struct.pack("<I", zlib.adler32(sec) & 0xFFFFFFFF)
    return bytes(out)


def replace_text(data: bytes, old: bytes, new: bytes) -> tuple:
    """Replace `old` with `new` (same length) inside every section.
    Returns (patched_bytes, count)."""
    if len(old) != len(new):
        raise ValueError("replacement must keep the same length")
    secs = read_sections(data)
    count = 0
    patched = []
    for comp, raw in secs:
        n = raw.count(old)
        if n:
            raw = raw.replace(old, new)
            count += n
        patched.append((comp, raw))
    return (write_sections(patched, data[:len(IDENT)]) if count else data), count
