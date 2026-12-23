"""Find activity files in a folder, including inside nested zip archives."""

from __future__ import annotations

import io
import re
import sys
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Collection, Iterator, Optional

DATA_TYPES = ("fit", "fit.gz", "gpx", "gpx.gz", "tcx", "tcx.gz")


@dataclass(frozen=True)
class ActivityFile:
    key: str  # stable identifier: path relative to the export root
    name: str
    data_type: str
    content: bytes

    def is_inside(self, folders: Collection[str]) -> bool:
        parents = {part.lower() for part in re.split(r"::|/", self.key)[:-1]}
        return any(folder.lower() in parents for folder in folders)


def data_type_for(name: str) -> Optional[str]:
    return next((kind for kind in DATA_TYPES if name.lower().endswith("." + kind)), None)


def _is_metadata(path: str) -> bool:
    parts = PurePosixPath(path).parts
    return "__MACOSX" in parts or (bool(parts) and parts[-1].startswith("._"))


def iter_activity_files(root: Path) -> Iterator[ActivityFile]:
    for path in sorted(root.rglob("*")):
        key = path.relative_to(root).as_posix()
        if path.is_file() and not _is_metadata(key):
            if path.suffix.lower() == ".zip":
                yield from _iter_zip(key, path)
            elif data_type_for(path.name):
                yield ActivityFile(key, path.name, data_type_for(path.name), path.read_bytes())


def _iter_zip(key: str, source) -> Iterator[ActivityFile]:
    try:
        archive = zipfile.ZipFile(source)
    except zipfile.BadZipFile:
        print(f"Warning: skipping unreadable zip {key}", file=sys.stderr)
        return
    with archive:
        for member in sorted(archive.namelist()):
            is_zip = member.lower().endswith(".zip")
            data_type = data_type_for(member)
            if _is_metadata(member) or not (is_zip or data_type):
                continue
            member_key = f"{key}::{member}"
            try:
                content = archive.read(member)
            except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError) as error:
                print(f"Warning: skipping {member_key}: {error}", file=sys.stderr)
                continue
            if is_zip:
                yield from _iter_zip(member_key, io.BytesIO(content))
            else:
                yield ActivityFile(member_key, PurePosixPath(member).name, data_type, content)
