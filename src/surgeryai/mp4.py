"""Small dependency-free MP4 metadata reader.

It reads container indexes only; video payloads are never decoded. This keeps a
full 326 GB corpus audit practical on machines without FFmpeg or OpenCV.
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import BinaryIO, Iterator

Box = tuple[bytes, int, int, int]


def _boxes(stream: BinaryIO, start: int, end: int) -> Iterator[Box]:
    position = start
    while position + 8 <= end:
        stream.seek(position)
        header = stream.read(16)
        if len(header) < 8:
            return
        size, kind = struct.unpack(">I4s", header[:8])
        header_size = 8
        if size == 1:
            if len(header) < 16:
                return
            size = struct.unpack(">Q", header[8:16])[0]
            header_size = 16
        elif size == 0:
            size = end - position
        if size < header_size or position + size > end:
            return
        yield kind, position + header_size, position + size, size
        position += size


def _child(stream: BinaryIO, parent: tuple[int, int], kind: bytes) -> tuple[int, int] | None:
    for child_kind, start, end, _ in _boxes(stream, *parent):
        if child_kind == kind:
            return start, end
    return None


def _read(stream: BinaryIO, span: tuple[int, int] | None) -> bytes:
    if span is None:
        return b""
    stream.seek(span[0])
    return stream.read(span[1] - span[0])


def _media_header(data: bytes) -> tuple[int, int]:
    if not data:
        return 0, 0
    if data[0] == 1 and len(data) >= 32:
        return struct.unpack(">IQ", data[20:32])
    if len(data) >= 20:
        return struct.unpack(">II", data[12:20])
    return 0, 0


def probe_mp4(path: Path) -> dict[str, object]:
    """Return size, duration, dimensions, codec, frame count, and FPS."""
    size = path.stat().st_size
    result: dict[str, object] = {"bytes": size, "valid": False}
    try:
        with path.open("rb") as stream:
            top = list(_boxes(stream, 0, size))
            result["top_level_boxes"] = [kind.decode("ascii", "replace") for kind, *_ in top]
            moov = next(((start, end) for kind, start, end, _ in top if kind == b"moov"), None)
            if moov is None:
                result["error"] = "missing moov box"
                return result
            for kind, start, end, _ in _boxes(stream, *moov):
                if kind != b"trak":
                    continue
                track = (start, end)
                mdia = _child(stream, track, b"mdia")
                handler = _read(stream, _child(stream, mdia, b"hdlr")) if mdia else b""
                if len(handler) < 12 or handler[8:12] != b"vide":
                    continue
                tkhd = _read(stream, _child(stream, track, b"tkhd"))
                if len(tkhd) >= 8:
                    width, height = struct.unpack(">II", tkhd[-8:])
                    result.update(width=width / 65536, height=height / 65536)
                mdhd = _read(stream, _child(stream, mdia, b"mdhd"))
                timescale, duration_ticks = _media_header(mdhd)
                if timescale:
                    result["duration_seconds"] = duration_ticks / timescale
                minf = _child(stream, mdia, b"minf")
                stbl = _child(stream, minf, b"stbl") if minf else None
                stsd = _read(stream, _child(stream, stbl, b"stsd")) if stbl else b""
                if len(stsd) >= 16:
                    result["codec"] = stsd[12:16].decode("ascii", "replace")
                stts = _read(stream, _child(stream, stbl, b"stts")) if stbl else b""
                if len(stts) >= 8:
                    entry_count = struct.unpack(">I", stts[4:8])[0]
                    samples = ticks = 0
                    for index in range(entry_count):
                        offset = 8 + index * 8
                        if offset + 8 > len(stts):
                            break
                        count, delta = struct.unpack(">II", stts[offset : offset + 8])
                        samples += count
                        ticks += count * delta
                    result["frame_count"] = samples
                    if timescale and ticks:
                        result["fps"] = samples / (ticks / timescale)
                result["valid"] = True
                return result
            result["error"] = "missing video track"
    except (OSError, struct.error, StopIteration) as exc:
        result["error"] = str(exc)
    return result

