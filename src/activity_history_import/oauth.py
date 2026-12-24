"""Strava OAuth: browser login and token refresh."""

from __future__ import annotations

import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Callable
from urllib.parse import parse_qs, urlencode, urlparse

import requests

from .errors import AuthError, ImportStopped

REFRESH_MARGIN_SECONDS = 120
REQUIRED_SCOPE = "activity:write"
CALLBACK_PATH = "/callback"


class TokenManager:
    def __init__(self, store, token_url: str, credentials: Callable[[], tuple[str, str]], timeout: float):
        self._store = store
        self._token_url = token_url
        self._credentials = credentials
        self._timeout = timeout
        self._tokens = None

    def access_token(self) -> str:
        if self._tokens is None:
            self._tokens = self._store.load()
        if self._tokens is None:
            raise AuthError("Not logged in. Run './activity-history-import login' first.")
        if self._tokens["expires_at"] < time.time() + REFRESH_MARGIN_SECONDS:
            self._request_tokens(
                self._credentials(), grant_type="refresh_token", refresh_token=self._tokens["refresh_token"]
            )
        return self._tokens["access_token"]

    def login(
        self,
        authorize_url: str,
        scope: str,
        port: int,
        wait_seconds: float,
        open_browser: Callable[[str], object] = webbrowser.open,
    ) -> None:
        credentials = self._credentials()
        code = _authorize(authorize_url, credentials[0], scope, port, wait_seconds, open_browser)
        self._request_tokens(credentials, grant_type="authorization_code", code=code)

    def _request_tokens(self, credentials: tuple[str, str], **grant) -> None:
        client_id, client_secret = credentials
        try:
            response = requests.post(
                self._token_url,
                data={"client_id": client_id, "client_secret": client_secret, **grant},
                timeout=self._timeout,
            )
        except requests.RequestException as error:
            raise ImportStopped(f"Could not reach Strava: {type(error).__name__}") from error
        if not response.ok:
            raise AuthError(
                f"Strava refused the token request (HTTP {response.status_code}). "
                "Check the credentials and run './activity-history-import login'."
            )
        body = response.json()
        # Strava rotates the refresh token and invalidates the old one: store it at once.
        self._tokens = {name: body[name] for name in ("access_token", "refresh_token", "expires_at")}
        self._store.save(self._tokens)


def _authorize(authorize_url, client_id, scope, port, wait_seconds, open_browser) -> str:
    state = secrets.token_urlsafe(16)
    answer = {}

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
            params = {name: values[0] for name, values in parse_qs(url.query).items()}
            # Ignore favicon requests and callbacks this login did not start.
            valid = url.path == CALLBACK_PATH and params.get("state") == state
            if valid:
                answer.update(params)
            self.send_response(200 if valid else 404)
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab." if valid else b"Not found")

        def log_message(self, *args):
            pass

    with HTTPServer(("localhost", port), CallbackHandler) as server:
        server.timeout = 1
        url = (
            authorize_url
            + "?"
            + urlencode(
                {
                    "client_id": client_id,
                    "redirect_uri": f"http://localhost:{server.server_port}{CALLBACK_PATH}",
                    "response_type": "code",
                    "approval_prompt": "force",
                    "scope": scope,
                    "state": state,
                }
            )
        )
        print(f"Authorize the app in your browser:\n{url}")
        open_browser(url)
        deadline = time.monotonic() + wait_seconds
        while not answer and time.monotonic() < deadline:
            server.handle_request()

    if not answer:
        raise AuthError("Timed out waiting for the authorization.")
    if "code" not in answer or REQUIRED_SCOPE not in answer.get("scope", "").split(","):
        raise AuthError(f"Authorization denied or permission {REQUIRED_SCOPE} not granted.")
    return answer["code"]
