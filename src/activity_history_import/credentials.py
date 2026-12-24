"""Secrets: where the app credentials come from and where the tokens are kept."""

from __future__ import annotations

import getpass
import json
import os
import shlex
import subprocess
import sys
from collections.abc import Mapping

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

from .errors import AuthError

TOKENS_ACCOUNT = "strava-tokens"
CREDENTIALS_ACCOUNT = "strava-app"


class KeychainStore:
    """One JSON value in the system keychain."""

    def __init__(self, service: str, account: str):
        self._service = service
        self._account = account

    def load(self) -> dict | None:
        try:
            value = keyring.get_password(self._service, self._account)
        except KeyringError as error:
            raise _keychain_error(error) from error
        return json.loads(value) if value else None

    def save(self, value: dict) -> None:
        try:
            keyring.set_password(self._service, self._account, json.dumps(value))
        except KeyringError as error:
            raise _keychain_error(error) from error

    def delete(self) -> None:
        try:
            keyring.delete_password(self._service, self._account)
        except PasswordDeleteError:
            pass  # nothing was saved
        except KeyringError as error:
            raise _keychain_error(error) from error


def _keychain_error(error: KeyringError) -> AuthError:
    return AuthError(f"The system keychain is not available ({type(error).__name__}).")


class AppCredentials:
    """Client ID and Client Secret of the user's Strava app.

    Sources, in order: environment, configured commands, LastPass, keychain, prompt.
    """

    def __init__(self, settings: Mapping[str, str], store: KeychainStore):
        self._settings = settings
        self._store = store
        self._value: tuple[str, str] | None = None
        self._typed = False

    def get(self) -> tuple[str, str]:
        if self._value is None:
            self._value = self._find()
        return self._value

    def remember(self) -> None:
        """Keep credentials typed by hand; other sources already store them."""
        if self._typed and self._value:
            self._store.save({"client_id": self._value[0], "client_secret": self._value[1]})

    def are_available(self) -> bool:
        """Whether some source other than typing them is set up."""
        return bool(
            _from_environment()
            or self._settings["client_id_command"]
            or self._settings["lastpass_entry"]
            or self._store.load()
        )

    def _find(self) -> tuple[str, str]:
        found = _from_environment()
        if found:
            return found

        id_command = self._settings["client_id_command"]
        secret_command = self._settings["client_secret_command"]
        if bool(id_command) != bool(secret_command):
            raise AuthError("Set both client_id_command and client_secret_command, or neither.")
        if id_command:
            return (
                _read_from_command(shlex.split(id_command), "client_id_command"),
                _read_from_command(shlex.split(secret_command), "client_secret_command"),
            )

        entry = self._settings["lastpass_entry"]
        if entry:
            return (
                _read_from_command(["lpass", "show", "--username", entry], "the LastPass username"),
                _read_from_command(["lpass", "show", "--password", entry], "the LastPass password"),
            )

        saved = self._store.load()
        if saved:
            return saved["client_id"], saved["client_secret"]
        return self._prompt()

    def _prompt(self) -> tuple[str, str]:
        if not sys.stdin.isatty():
            raise AuthError(
                "No Strava app credentials found. Run './activity-history-import login' in your own terminal."
            )
        client_id = input("Strava Client ID: ").strip()
        client_secret = getpass.getpass("Strava Client Secret (hidden): ").strip()
        if not client_id or not client_secret:
            raise AuthError("Both the Client ID and the Client Secret are needed.")
        self._typed = True
        return client_id, client_secret


def _from_environment() -> tuple[str, str] | None:
    client_id = os.environ.get("STRAVA_CLIENT_ID")
    client_secret = os.environ.get("STRAVA_CLIENT_SECRET")
    return (client_id, client_secret) if client_id and client_secret else None


def _read_from_command(command: list[str], source: str) -> str:
    """Run a password manager. Its output is a secret, so it never reaches an error message."""
    try:
        # stderr is not captured: password managers use it to ask for unlocking.
        output = subprocess.run(command, stdout=subprocess.PIPE, text=True, check=True)
    except FileNotFoundError:
        raise AuthError(f"Could not read {source}: '{command[0]}' is not installed.") from None
    except subprocess.CalledProcessError:
        raise AuthError(f"Could not read {source}. Unlock '{command[0]}' and check the entry name.") from None
    value = output.stdout.strip()
    if not value:
        raise AuthError(f"Could not read {source}: it is empty.")
    return value
