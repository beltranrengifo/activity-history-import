import subprocess
import threading
import time
from urllib.parse import parse_qs, urlparse

import pytest
import requests

from garmin_to_strava import credentials
from garmin_to_strava.credentials import AppCredentials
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


@pytest.fixture
def no_environment(monkeypatch):
    monkeypatch.delenv("STRAVA_CLIENT_ID", raising=False)
    monkeypatch.delenv("STRAVA_CLIENT_SECRET", raising=False)


def app_credentials(store=None, **settings):
    defaults = {"client_id_command": "", "client_secret_command": "", "lastpass_entry": ""}
    return AppCredentials({**defaults, **settings}, store or MemoryStore())


def test_environment_wins(monkeypatch):
    monkeypatch.setenv("STRAVA_CLIENT_ID", "env-id")
    monkeypatch.setenv("STRAVA_CLIENT_SECRET", "env-secret")
    assert app_credentials(lastpass_entry="unused").get() == ("env-id", "env-secret")


def test_credentials_from_commands(no_environment):
    found = app_credentials(client_id_command="echo 123", client_secret_command="echo 'my secret'")
    assert found.get() == ("123", "my secret")


def test_only_one_command_is_an_error(no_environment):
    with pytest.raises(AuthError, match="both"):
        app_credentials(client_id_command="echo 123").get()


@pytest.mark.parametrize("command", ["false", "true", "command-that-does-not-exist"])
def test_failing_command_is_reported(no_environment, command):
    with pytest.raises(AuthError, match="client_id_command"):
        app_credentials(client_id_command=command, client_secret_command="echo x").get()


def test_credentials_from_lastpass(no_environment, monkeypatch):
    values = {"--username": "123\n", "--password": "secret\n"}
    monkeypatch.setattr(credentials.subprocess, "run",
                        lambda command, **_: subprocess.CompletedProcess(command, 0, stdout=values[command[2]]))
    assert app_credentials(lastpass_entry="Strava API").get() == ("123", "secret")


def test_typed_credentials_are_remembered(no_environment, monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda _: "123")
    monkeypatch.setattr(credentials.getpass, "getpass", lambda _: "secret")
    store = MemoryStore()
    typed = app_credentials(store)
    assert typed.get() == ("123", "secret")
    assert store.tokens is None  # only kept once the login works
    typed.remember()
    assert app_credentials(store).get() == ("123", "secret")


def test_without_a_terminal_it_explains_what_to_do(no_environment, monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    with pytest.raises(AuthError, match="own terminal"):
        app_credentials().get()
