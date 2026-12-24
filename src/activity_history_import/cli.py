"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from . import __doc__ as description
from . import __version__
from .app import App
from .config import load_config
from .errors import ImportStopped
from .setup_wizard import run_setup


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="activity-history-import", description=description)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="guided setup, step by step: start here")
    scan = commands.add_parser("scan", help="count activities; works offline and uploads nothing")
    commands.add_parser("login", help="authorize the Strava app")
    upload = commands.add_parser("upload", help="upload activities to Strava")
    commands.add_parser("status", help="show saved progress")
    commands.add_parser("logout", help="forget the tokens and credentials saved in the keychain")
    for command in (scan, upload):
        command.add_argument("folder", nargs="?", help="export folder (default: export_dir in config)")
        command.add_argument(
            "--before", type=date.fromisoformat, metavar="YYYY-MM-DD", help="only activities before this date"
        )
    upload.add_argument("--limit", type=positive_int, help="stop after this many files")
    return parser


def run(args: argparse.Namespace) -> None:
    app = App(load_config())
    if args.command == "setup":
        run_setup(app)
    elif args.command in ("scan", "upload"):
        root = Path(args.folder).expanduser() if args.folder else app.export_folder
        if args.command == "scan":
            app.scan(root, args.before)
        else:
            app.upload(root, args.before, args.limit)
    else:
        getattr(app, args.command)()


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
