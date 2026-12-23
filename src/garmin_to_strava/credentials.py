"""Secrets: the app credentials live in LastPass, the tokens in the macOS Keychain."""

from __future__ import annotations

import getpass
import json
import os
import subprocess
from typing import Optional, Tuple

import keyring

from .errors import AuthError

KEYCHAIN_ACCOUNT = "strava-tokens"


def get_client_credentials(lastpass_entry: str) -> Tuple[str, str]:
    """Return (client_id, client_secret) from the environment, LastPass or a prompt."""
    client_id = os.environ.get("STRAVA_CLIENT_ID")
    client_secret = os.environ.get("STRAVA_CLIENT_SECRET")
    if client_id and client_secret:
        return client_id, client_secret
    if lastpass_entry:
        return _lastpass("--username", lastpass_entry), _lastpass("--password", lastpass_entry)
    return input("Strava Client ID: ").strip(), getpass.getpass("Strava Client Secret (hidden): ").strip()


def _lastpass(field: str, entry: str) -> str:
    try:
        output = subprocess.run(["lpass", "show", field, entry], capture_output=True, text=True, check=True)
    except FileNotFoundError:
        raise AuthError("The LastPass CLI (lpass) is not installed.") from None
    except subprocess.CalledProcessError:
        raise AuthError("Could not read the LastPass entry. Run 'lpass login' and check its name.") from None
    value = output.stdout.strip()
    if not value:
        raise AuthError("The LastPass entry needs the Client ID as username and the Client Secret as password.")
    return value


class KeychainTokenStore:
    def __init__(self, service: str):
        self._service = service

    def load(self) -> Optional[dict]:
        value = keyring.get_password(self._service, KEYCHAIN_ACCOUNT)
        return json.loads(value) if value else None

    def save(self, tokens: dict) -> None:
        keyring.set_password(self._service, KEYCHAIN_ACCOUNT, json.dumps(tokens))
