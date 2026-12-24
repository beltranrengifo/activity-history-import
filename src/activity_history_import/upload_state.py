"""Progress on disk, so an interrupted import can resume."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

from .strava_client import UploadResult


class UploadState:
    """Keeps only what resuming needs: Strava's terms limit how long its data may be stored."""

    def __init__(self, path: Path):
        self._path = path
        entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self._entries = {
            key: _minimal(entry["status"], entry.get("upload_id")) for key, entry in entries.items()
        }

    def get(self, key: str) -> UploadResult | None:
        entry = self._entries.get(key)
        return UploadResult(**entry) if entry else None

    def save(self, key: str, result: UploadResult) -> None:
        self._entries[key] = _minimal(result.status, result.upload_id)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_name(self._path.name + ".tmp")
        temporary.write_text(json.dumps(self._entries, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self._path)

    def counts(self) -> Counter:
        return Counter(entry["status"] for entry in self._entries.values())


def _minimal(status: str, upload_id: str | None) -> dict:
    return {"status": status, "upload_id": upload_id} if status == "pending" else {"status": status}
