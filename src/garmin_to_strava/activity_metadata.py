"""Read the type and date of an activity file without external parsers."""

from __future__ import annotations

import gzip
import re
import struct
import zlib
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Optional

FIT_EPOCH = datetime(1989, 12, 31, tzinfo=timezone.utc)
FIT_ACTIVITY_TYPE = 4
FIT_FILE_ID_MESSAGE = 0
FIT_TYPE_FIELD = 0
FIT_TIME_CREATED_FIELD = 4
FIT_INVALID_UINT32 = 0xFFFFFFFF

XML_TIME = re.compile(rb"<(?:\w+:)?(?:Time|time|Id)>\s*(\d{4}-\d{2}-\d{2})T")


@dataclass(frozen=True)
class ActivityMetadata:
    # None means "could not tell"; such files are still uploaded.
    is_activity: Optional[bool]
    day: Optional[date]


UNKNOWN = ActivityMetadata(None, None)


def read_metadata(data_type: str, content: bytes) -> ActivityMetadata:
    try:
        if data_type.endswith(".gz"):
            content = gzip.decompress(content)
        if data_type.startswith("fit"):
            return _read_fit(content)
        match = XML_TIME.search(content)
        return ActivityMetadata(True, date.fromisoformat(match[1].decode()) if match else None)
    except (OSError, EOFError, zlib.error, struct.error, IndexError, ValueError):
        return UNKNOWN


def _read_fit(content: bytes) -> ActivityMetadata:
    """Decode the file_id message, which the FIT protocol puts first."""
    if content[8:12] != b".FIT":
        return UNKNOWN
    position = content[0]
    definitions = {}
    while position < len(content):
        header = content[position]
        position += 1
        if header & 0x80:  # compressed timestamp: never a file_id
            return UNKNOWN
        local_type = header & 0x0F
        if header & 0x40:
            order = ">" if content[position + 1] else "<"
            (message,) = struct.unpack_from(order + "H", content, position + 2)
            count = content[position + 4]
            position += 5
            fields = [
                (content[position + 3 * i], content[position + 3 * i + 1]) for i in range(count)
            ]
            position += 3 * count
            developer_size = 0
            if header & 0x20:
                developer_count = content[position]
                position += 1
                developer_size = sum(content[position + 3 * i + 1] for i in range(developer_count))
                position += 3 * developer_count
            definitions[local_type] = (order, message, fields, developer_size)
            continue
        if local_type not in definitions:
            return UNKNOWN
        order, message, fields, developer_size = definitions[local_type]
        if message == FIT_FILE_ID_MESSAGE:
            return _decode_file_id(content, position, order, fields)
        position += sum(size for _, size in fields) + developer_size
    return UNKNOWN


def _decode_file_id(content: bytes, position: int, order: str, fields) -> ActivityMetadata:
    file_type = None
    day = None
    for number, size in fields:
        if number == FIT_TYPE_FIELD:
            file_type = content[position]
        elif number == FIT_TIME_CREATED_FIELD and size == 4:
            (seconds,) = struct.unpack_from(order + "I", content, position)
            if seconds != FIT_INVALID_UINT32:
                day = (FIT_EPOCH + timedelta(seconds=seconds)).date()
        position += size
    return ActivityMetadata(None if file_type is None else file_type == FIT_ACTIVITY_TYPE, day)
