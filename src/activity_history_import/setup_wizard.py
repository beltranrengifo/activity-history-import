"""Guided setup: from the Garmin export to the first upload. Safe to run again at any point."""

from __future__ import annotations

import shlex
import shutil
import sys
from pathlib import Path
from typing import Callable

from .app import App
from .config import update_local_config
from .errors import ImportStopped

GARMIN_EXPORT_URL = "https://www.garmin.com/account/datamanagement/"
STRAVA_APP_URL = "https://www.strava.com/settings/api"
TRIAL_SIZE = 5
ATTEMPTED = ("ok", "duplicate", "error", "pending")


def run_setup(
    app: App,
    ask: Callable[[str], str] = input,
    save_settings: Callable[[str, dict], None] = update_local_config,
) -> None:
    if ask is input and not sys.stdin.isatty():
        raise ImportStopped("setup asks questions: run it in your own terminal.")
    print("Welcome! Three steps: Garmin data, Strava app and upload.")
    print("Nothing is uploaded without asking. Stop with Ctrl+C and run setup again whenever you want.")

    has_export = _prepare_export(app, ask)
    _connect_strava(app, ask, save_settings)
    if not has_export:
        print("\nAll set. When the Garmin email arrives, run setup again to add the zip.")
        return
    _upload(app, ask)


def _prepare_export(app: App, ask) -> bool:
    print("\n1/3 Your Garmin data")
    folder = app.export_folder
    folder.mkdir(parents=True, exist_ok=True)
    if app.scan(folder):
        return True
    while True:
        answer = ask(
            "Drag the Garmin zip here and press Enter (just Enter if you do not have it yet): "
        ).strip()
        if not answer:
            print('Opening Garmin: choose "Export Your Data" and then "Request Data Export".')
            print("The email usually takes about 48 hours. Its download link expires in a few days.")
            app.open_browser(GARMIN_EXPORT_URL)
            return False
        archive = _dropped_path(answer)
        if archive is None or archive.suffix.lower() != ".zip" or not archive.is_file():
            print("That is not a zip file. Try again.")
            continue
        print(f"Copying it to {folder}...")
        shutil.copy2(archive, folder / archive.name)
        if app.scan(folder):
            return True
        print("That zip has no activities. Is it the full Garmin export?")


def _dropped_path(answer: str) -> Path | None:
    """Terminals escape or quote the path of a dropped file."""
    if Path(answer).expanduser().is_file():
        return Path(answer).expanduser()
    try:
        parts = shlex.split(answer)
    except ValueError:
        return None
    return Path(parts[0]).expanduser() if len(parts) == 1 else None


def _connect_strava(app: App, ask, save_settings) -> None:
    print("\n2/3 Your Strava app")
    if app.is_authorized():
        print("Already authorized.")
        return
    if not app.has_credentials():
        print("Strava needs you to create your own app (a Strava subscription is required). In the form:")
        print("  Application Name: any name without the word Strava")
        print("  Website: http://localhost")
        print("  Authorization Callback Domain: localhost")
        print("  Then upload any square image as the icon: the credentials stay hidden until you do.")
        ask("Press Enter to open the page: ")
        app.open_browser(STRAVA_APP_URL)
        _choose_credentials(app, ask, save_settings)
    print("Your browser will open: accept, and keep the permission to upload activities checked.")
    app.login()


def _choose_credentials(app: App, ask, save_settings) -> None:
    print("\nWhere do you want to keep the Client ID and Client Secret?")
    print("  1. System keychain: type them once (recommended)")
    print("  2. LastPass")
    print("  3. Another password manager, through a command")
    choice = ""
    while choice not in ("1", "2", "3"):
        choice = ask("Choose 1, 2 or 3 [1]: ").strip() or "1"
    if choice == "1":
        return  # login asks for them, with hidden input
    if choice == "2":
        print("Save the Client ID as username and the Client Secret as password, and run 'lpass login'.")
        values = {"lastpass_entry": _required(ask, "LastPass entry name: ")}
    else:
        print('Write the commands that print each value, such as: op read "op://Private/My app/username"')
        print("Do not paste the values themselves.")
        values = {
            "client_id_command": _required(ask, "Command for the Client ID: "),
            "client_secret_command": _required(ask, "Command for the Client Secret: "),
        }
    save_settings("credentials", values)
    app.config["credentials"].update(values)


def _required(ask, question: str) -> str:
    answer = ""
    while not answer:
        answer = ask(question).strip()
    return answer


def _upload(app: App, ask) -> None:
    print("\n3/3 Upload")
    print("Activities are created with your default Strava visibility, and there is no bulk undo.")
    print("Check that setting in Strava before continuing.")
    if not _confirm(ask, f"Upload {TRIAL_SIZE} activities as a trial?"):
        print("Nothing uploaded. Run setup again when you are ready.")
        return
    counts = app.upload(app.export_folder, limit=TRIAL_SIZE)
    if not any(counts[status] for status in ATTEMPTED):
        print("Everything was already uploaded.")
        return
    print("Look at them in Strava: date, sport and visibility.")
    if _confirm(ask, "All good? Upload the rest?"):
        print("About 95 activities every 15 minutes. Pauses are normal; keep the lid open.")
        app.upload(app.export_folder)
    else:
        print("Stopped here. Run setup again to continue.")


def _confirm(ask, question: str) -> bool:
    return ask(f"{question} [y/N]: ").strip().lower() in ("y", "yes", "s", "si", "sí")
