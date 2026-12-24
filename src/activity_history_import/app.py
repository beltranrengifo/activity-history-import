"""The operations behind each command, shared by the command line and the setup wizard."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import webbrowser
from collections import Counter
from configparser import ConfigParser
from datetime import date
from pathlib import Path
from typing import Callable

from .config import resolve_path
from .credentials import CREDENTIALS_ACCOUNT, TOKENS_ACCOUNT, AppCredentials, KeychainStore
from .errors import ImportStopped
from .importer import Importer, exclusion_reason, iter_with_metadata
from .oauth import TokenManager
from .rate_limits import RateLimiter
from .strava_client import StravaClient
from .upload_state import UploadState


def print_counts(counts: Counter) -> None:
    for name, count in sorted(counts.items()):
        print(f"  {name}: {count}")


class App:
    def __init__(self, config: ConfigParser, open_browser: Callable[[str], object] = webbrowser.open):
        self.config = config
        self.open_browser = open_browser
        service = config["credentials"]["keychain_service"]
        self._token_store = KeychainStore(service, TOKENS_ACCOUNT)
        self._credentials_store = KeychainStore(service, CREDENTIALS_ACCOUNT)

    @property
    def export_folder(self) -> Path:
        return resolve_path(self.config["paths"]["export_dir"])

    def scan(self, root: Path, before: date | None = None) -> int:
        """Print what the export contains and return how many files would be uploaded."""
        _check_folder(root)
        years, excluded = Counter(), Counter()
        for activity, metadata in iter_with_metadata(root):
            reason = exclusion_reason(activity, metadata, before, self._exclude_folders())
            if reason:
                excluded[reason] += 1
            else:
                years[str(metadata.day.year) if metadata.day else "unknown date"] += 1
        total = sum(years.values())
        print("Source: Garmin data export")
        print(f"Files to upload: {total}")
        print_counts(years)
        if excluded:
            print("Excluded:")
            print_counts(excluded)
        return total

    def has_credentials(self) -> bool:
        return self._credentials().are_available()

    def is_authorized(self) -> bool:
        return self._token_store.load() is not None

    def login(self) -> None:
        strava = self.config["strava"]
        credentials = self._credentials()
        self._tokens(credentials).login(
            strava["authorize_url"],
            strava["scope"],
            strava.getint("callback_port"),
            strava.getfloat("login_timeout_seconds"),
            self.open_browser,
        )
        credentials.remember()
        print("Logged in.")

    def logout(self) -> None:
        self._token_store.delete()
        self._credentials_store.delete()
        print("Removed from the keychain. To revoke the app itself: https://www.strava.com/settings/apps")

    def upload(self, root: Path, before: date | None = None, limit: int | None = None) -> Counter:
        _check_folder(root)
        strava, upload = self.config["strava"], self.config["upload"]
        client = StravaClient(
            strava["api_url"],
            self._tokens(self._credentials()).access_token,
            RateLimiter(upload.getint("rate_limit_margin")),
            strava.getfloat("request_timeout_seconds"),
        )
        importer = Importer(
            client,
            self._state(),
            upload.getfloat("poll_interval_seconds"),
            upload.getint("poll_attempts"),
        )
        keep_awake()
        counts = importer.run(root, before, limit, self._exclude_folders())
        print("Done:")
        print_counts(counts)
        return counts

    def status(self) -> None:
        print("Saved progress:")
        print_counts(self._state().counts())

    def _state(self) -> UploadState:
        return UploadState(resolve_path(self.config["paths"]["state_file"]))

    def _exclude_folders(self) -> list[str]:
        return [name.strip() for name in self.config["upload"]["exclude_folders"].split(",") if name.strip()]

    def _credentials(self) -> AppCredentials:
        return AppCredentials(self.config["credentials"], self._credentials_store)

    def _tokens(self, credentials: AppCredentials) -> TokenManager:
        strava = self.config["strava"]
        return TokenManager(
            self._token_store,
            strava["token_url"],
            credentials.get,
            strava.getfloat("request_timeout_seconds"),
        )


def _check_folder(root: Path) -> None:
    if not root.is_dir():
        raise ImportStopped(f"Export folder not found: {root}")


def keep_awake() -> None:
    """On macOS, prevent idle sleep until this process ends."""
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
