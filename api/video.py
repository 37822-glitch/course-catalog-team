"""Private media storage and single byte ranges (VID-03, VID-04, SEC-14)."""

import logging
import re
from collections.abc import AsyncIterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

import anyio

from config import settings
from services import ServiceError

log = logging.getLogger(__name__)
CHUNK = 1024 * 1024


@dataclass(frozen=True)
class Upload:
    path: Path
    size: int
    kind: str


def video_type(header: bytes) -> str:
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    if header[4:8] == b"ftyp":
        return "mp4"
    raise ServiceError("UNSUPPORTED_VIDEO_TYPE", "Choose a valid MP4 or WebM video.")


def too_large() -> ServiceError:
    return ServiceError(
        "VIDEO_TOO_LARGE", f"Video exceeds {settings.max_video_mb} MiB."
    )


def remove_video(key: str | None) -> None:
    if key and Path(key).name == key and key not in (".", ".."):
        try:
            (settings.video_dir / key).unlink(missing_ok=True)
        except OSError:
            log.warning("Could not delete a stored video")


async def stage_upload(chunks: AsyncIterable[bytes], root: Path, limit: int) -> Upload:
    """Reserve a private name and publish only a complete, validated file."""
    root.mkdir(parents=True, exist_ok=True)
    temp = root / f"{uuid4()}.part"
    header = b""
    size = 0
    try:
        async with await anyio.open_file(temp, "xb") as out:
            async for chunk in chunks:
                size += len(chunk)
                if size > limit:
                    raise too_large()
                header += chunk[: 8 - len(header)]
                for start in range(0, len(chunk), CHUNK):
                    await out.write(chunk[start : start + CHUNK])
        kind = video_type(header)
        final = temp.with_suffix("." + kind)
        temp.rename(final)
        return Upload(final, size, kind)
    finally:
        temp.unlink(missing_ok=True)


def byte_range(header: str | None, size: int) -> tuple[int, int]:
    """Return inclusive bounds. Multipart and unsatisfiable ranges are refused."""
    if header is None:
        return 0, size - 1

    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", header, re.IGNORECASE)
    if match and (match[1] or match[2]):
        if match[1]:
            start = int(match[1])
            end = min(size - 1, int(match[2])) if match[2] else size - 1
        else:
            start = max(0, size - int(match[2]))
            end = size - 1
        if start <= end:
            return start, end

    raise ServiceError(
        "INVALID_RANGE",
        "Request one valid byte range.",
        headers={"Content-Range": f"bytes */{size}", "Accept-Ranges": "bytes"},
    )


def open_video(key: str | None, lesson_id: int) -> BinaryIO:
    if key and Path(key).name == key:
        try:
            return (settings.video_dir / key).open("rb")
        except FileNotFoundError:
            log.warning("Missing video for lesson %s", lesson_id)
    raise ServiceError("VIDEO_NOT_FOUND", "No video available for this lesson.")


def read_part(file: BinaryIO, start: int, length: int) -> Iterator[bytes]:
    with file:
        file.seek(start)
        while length:
            part = file.read(min(length, CHUNK))
            if not part:
                break
            yield part
            length -= len(part)
