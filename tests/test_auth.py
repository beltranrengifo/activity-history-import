import subprocess
import threading
import time
from urllib.parse import parse_qs, urlparse

import pytest
import requests

from garmin_to_strava import credentials
from garmin_to_strava.errors import AuthError
from garmin_to_strava.oauth import TokenManager


class MemoryStore:
    def __init__(self, tokens=None):
        self.tokens = tokens

    def load(self):
        return self.tokens

    def save(self, tokens):
        self.tokens = tokens


def manager(strava, store):
    return TokenManager(store, strava.url + "/token", lambda: ("id", "secret"), timeout=5)


def browser(**answer):
    """Simulate the user answering in the browser, with a favicon request first."""
    def open_url(url):
        params = {name: values[0] for name, values in parse_qs(urlparse(url).query).items()}
        callback = params["redirect_uri"]

        def visit():
            requests.get(callback.replace("/callback", "/favicon.ico"), timeout=5)
            requests.get(callback, params={"state": params["state"], **answer}, timeout=5)

        threading.Thread(target=visit, daemon=True).start()
    return open_url


def test_valid_token_is_reused(strava):
    store = MemoryStore({"access_token": "a", "refresh_token": "r", "expires_at": time.time() + 9999})
    assert manager(strava, store).access_token() == "a"
    assert strava.token_forms == []


def test_expired_token_is_refreshed_and_rotated(strava):
    store = MemoryStore({"access_token": "a", "refresh_token": "r", "expires_at": 0})
    assert manager(strava, store).access_token() == "access-1"
    assert strava.token_forms[0]["refresh_token"] == "r"
    assert store.tokens["refresh_token"] == "refresh-1"


def test_missing_login(strava):
    with pytest.raises(AuthError, match="login"):
        manager(strava, MemoryStore()).access_token()


def test_login(strava):
    store = MemoryStore()
    manager(strava, store).login("http://auth", "activity:write", 0, 5,
                                 browser(code="the-code", scope="read,activity:write"))
    assert strava.token_forms[0]["code"] == "the-code"
    assert store.tokens["access_token"] == "access-1"


@pytest.mark.parametrize("answer", [
    {"error": "access_denied"}, {"code": "c", "scope": "read"}, {"code": "c", "scope": "activity:write", "state": "forged"},
])
def test_login_rejected(strava, answer):
    store = MemoryStore()
    with pytest.raises(AuthError):
        manager(strava, store).login("http://auth", "activity:write", 0, 1.5, browser(**answer))
    assert store.tokens is None


def test_credentials_from_lastpass(monkeypatch):
    monkeypatch.delenv("STRAVA_CLIENT_ID", raising=False)
    monkeypatch.delenv("STRAVA_CLIENT_SECRET", raising=False)
    values = {"--username": "123\n", "--password": "secret\n"}
    monkeypatch.setattr(credentials.subprocess, "run",
                        lambda command, **_: subprocess.CompletedProcess(command, 0, stdout=values[command[2]]))
    assert credentials.get_client_credentials("Strava API") == ("123", "secret")
