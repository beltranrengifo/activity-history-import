"""Progress on disk, so an interrupted import can resume."""

from __future__ import annotations

import json
import os
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from .strava_client import UploadResult


class UploadState:
    def __init__(self, path: Path):
        self._path = path
        self._entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def get(self, key: str) -> Optional[UploadResult]:
        entry = self._entries.get(key)
        return UploadResult(**entry) if entry else None

    def save(self, key: str, result: UploadResult) -> None:
        self._entries[key] = asdict(result)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_name(self._path.name + ".tmp")
        temporary.write_text(json.dumps(self._entries, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self._path)

    def counts(self) -> Counter:
        return Counter(entry["status"] for entry in self._entries.values())
