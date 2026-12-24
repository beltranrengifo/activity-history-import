"""Upload every pending activity of an export."""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Collection, Iterator
from datetime import date
from pathlib import Path
from typing import Callable

from .activity_files import ActivityFile, iter_activity_files
from .activity_metadata import ActivityMetadata, read_metadata
from .strava_client import StravaClient, UploadResult
from .upload_state import UploadState

FINISHED = ("ok", "duplicate")


def iter_with_metadata(root: Path) -> Iterator[tuple[ActivityFile, ActivityMetadata]]:
    for activity in iter_activity_files(root):
        yield activity, read_metadata(activity.data_type, activity.content)


def exclusion_reason(
    activity: ActivityFile,
    metadata: ActivityMetadata,
    before: date | None,
    exclude_folders: Collection[str] = (),
) -> str | None:
    if activity.is_inside(exclude_folders):
        return "excluded_folder"
    if metadata.is_activity is False:
        return "not_activity"
    if before and metadata.day and metadata.day >= before:
        return "out_of_range"
    return None


class Importer:
    def __init__(
        self,
        client: StravaClient,
        state: UploadState,
        poll_interval: float,
        poll_attempts: int,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._client = client
        self._state = state
        self._poll_interval = poll_interval
        self._poll_attempts = poll_attempts
        self._sleep = sleep

    def run(
        self,
        root: Path,
        before: date | None = None,
        limit: int | None = None,
        exclude_folders: Collection[str] = (),
    ) -> Counter:
        counts = Counter()
        processed = 0
        for activity, metadata in iter_with_metadata(root):
            reason = exclusion_reason(activity, metadata, before, exclude_folders)
            if reason:
                counts[reason] += 1
                continue
            previous = self._state.get(activity.key)
            if previous and previous.status in FINISHED:
                counts["already_done"] += 1
                continue
            if limit is not None and processed >= limit:
                break
            result = self._process(activity, previous)
            processed += 1
            counts[result.status] += 1
            extra = result.activity_id or result.detail or ""
            print(
                f"{metadata.day or 'unknown date'}  {activity.name}: {result.status} {extra}".rstrip(),
                flush=True,
            )
        return counts

    def _process(self, activity: ActivityFile, previous: UploadResult | None) -> UploadResult:
        if previous and previous.status == "pending":
            result = previous
        else:
            result = self._client.create_upload(activity)
            # Saved before polling: an interruption must not lose the upload id.
            self._state.save(activity.key, result)
        for _ in range(self._poll_attempts):
            if result.status != "pending":
                break
            self._sleep(self._poll_interval)
            result = self._client.get_upload(result.upload_id)
        self._state.save(activity.key, result)
        return result
