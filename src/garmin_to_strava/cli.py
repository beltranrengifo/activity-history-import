"""Upload a Garmin Connect data export to Strava."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from .config import load_config, resolve_path
from .credentials import CREDENTIALS_ACCOUNT, TOKENS_ACCOUNT, AppCredentials, KeychainStore
from .errors import ImportStopped
from .importer import Importer, exclusion_reason, iter_with_metadata
from .oauth import TokenManager
from .rate_limits import RateLimiter
from .strava_client import StravaClient
from .upload_state import UploadState


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="garmin-to-strava", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan", help="count activities; works offline and uploads nothing")
    upload = commands.add_parser("upload", help="upload activities to Strava")
    for command in (scan, upload):
        command.add_argument("folder", nargs="?", help="export folder (default: export_dir in config)")
        command.add_argument("--before", type=date.fromisoformat, metavar="YYYY-MM-DD",
                             help="only activities before this date")
    upload.add_argument("--limit", type=positive_int, help="stop after this many files")
    commands.add_parser("login", help="authorize the Strava app")
    commands.add_parser("logout", help="forget the tokens and credentials saved in the keychain")
    commands.add_parser("status", help="show saved progress")
    return parser


def print_counts(counts: Counter) -> None:
    for name, count in sorted(counts.items()):
        print(f"  {name}: {count}")


def scan_export(root: Path, before, exclude_folders) -> None:
    years, excluded = Counter(), Counter()
    for activity, metadata in iter_with_metadata(root):
        reason = exclusion_reason(activity, metadata, before, exclude_folders)
        if reason:
            excluded[reason] += 1
        else:
            years[str(metadata.day.year) if metadata.day else "unknown date"] += 1
    print(f"Files to upload: {sum(years.values())}")
    print_counts(years)
    if excluded:
        print("Excluded:")
        print_counts(excluded)


def run(args: argparse.Namespace) -> None:
    config = load_config()
    strava, upload = config["strava"], config["upload"]
    exclude_folders = [name.strip() for name in upload["exclude_folders"].split(",") if name.strip()]
    if args.command in ("scan", "upload"):
        root = Path(args.folder).expanduser() if args.folder else resolve_path(config["paths"]["export_dir"])
        if not root.is_dir():
            raise ImportStopped(f"Export folder not found: {root}")
    if args.command == "scan":
        scan_export(root, args.before, exclude_folders)
        return

    state = UploadState(resolve_path(config["paths"]["state_file"]))
    if args.command == "status":
        print("Saved progress:")
        print_counts(state.counts())
        return

    service = config["credentials"]["keychain_service"]
    token_store = KeychainStore(service, TOKENS_ACCOUNT)
    credentials_store = KeychainStore(service, CREDENTIALS_ACCOUNT)
    if args.command == "logout":
        token_store.delete()
        credentials_store.delete()
        print("Removed from the keychain. To revoke the app itself: https://www.strava.com/settings/apps")
        return

    credentials = AppCredentials(config["credentials"], credentials_store)
    timeout = strava.getfloat("request_timeout_seconds")
    tokens = TokenManager(
        token_store,
        strava["token_url"],
        credentials.get,
        timeout,
    )
    if args.command == "login":
        tokens.login(strava["authorize_url"], strava["scope"], strava.getint("callback_port"),
                     strava.getfloat("login_timeout_seconds"))
        credentials.remember()
        print("Logged in.")
        return

    limiter = RateLimiter(upload.getint("rate_limit_margin"))
    client = StravaClient(strava["api_url"], tokens.access_token, limiter, timeout)
    importer = Importer(client, state, upload.getfloat("poll_interval_seconds"), upload.getint("poll_attempts"))
    counts = importer.run(root, args.before, args.limit, exclude_folders)
    print("Done:")
    print_counts(counts)


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        run(args)
    except ImportStopped as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted. Progress is saved; run the same command to resume.", file=sys.stderr)
        return 130
    return 0
