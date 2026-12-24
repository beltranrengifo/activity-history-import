"""Shared fixtures: synthetic activity files and a local fake of the Strava API."""

import json
import struct
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import keyring
import pytest
import requests
from keyring.backend import KeyringBackend
from keyring.errors import PasswordDeleteError

from activity_history_import.activity_metadata import FIT_EPOCH


def make_fit(day="2019-05-12", file_type=4, order="<"):
    created = datetime.fromisoformat(day).replace(hour=10, tzinfo=timezone.utc)
    seconds = int((created - FIT_EPOCH).total_seconds())
    definition = bytes([0x40, 0, order == ">"]) + struct.pack(order + "HB", 0, 2)
    definition += bytes([0, 1, 0x00, 4, 4, 0x86])
    records = definition + bytes([0x00, file_type]) + struct.pack(order + "I", seconds)
    return struct.pack("<BBHI4sH", 14, 0x10, 2100, len(records), b".FIT", 0) + records + b"\0\0"


class FakeStrava:
    """Real HTTP server. Uploads finish on the first poll unless told otherwise."""

    def __init__(self):
        self.requests = []
        self.bodies = []
        self.errors = {}  # file name -> processing error
        self.replies = []  # queued (status, headers, body) that pre-empt normal behaviour
        self.headers = {}
        self.uploads = {}
        self.token_forms = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                if self.path == "/token":
                    form = {name: values[0] for name, values in parse_qs(body.decode()).items()}
                    fake.token_forms.append(form)
                    number = len(fake.token_forms)
                    self.reply(
                        200,
                        {},
                        {
                            "access_token": f"access-{number}",
                            "refresh_token": f"refresh-{number}",
                            "expires_at": 4102444800,
                        },
                    )
                    return
                fake.bodies.append(body)
                self.handle_api(lambda: fake.create(body))

            def do_GET(self):
                self.handle_api(lambda: fake.poll(self.path.rsplit("/", 1)[1]))

            def handle_api(self, normal):
                fake.requests.append((self.command, self.path, self.headers["Authorization"]))
                if fake.replies:
                    self.reply(*fake.replies.pop(0))
                else:
                    self.reply(201 if self.command == "POST" else 200, fake.headers, normal())

            def reply(self, status, headers, body):
                payload = json.dumps(body).encode()
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def create(self, body):
        name = body.split(b'filename="')[1].split(b'"')[0].decode()
        upload_id = str(len(self.uploads) + 1)
        self.uploads[upload_id] = name
        return {
            "id": int(upload_id),
            "id_str": upload_id,
            "error": None,
            "activity_id": None,
            "status": "Your activity is still being processed.",
        }

    def poll(self, upload_id):
        error = self.errors.get(self.uploads[upload_id])
        return {
            "id": int(upload_id),
            "id_str": upload_id,
            "error": error,
            "activity_id": None if error else 1000 + int(upload_id),
            "status": "There was an error processing your activity." if error else "Your activity is ready.",
        }

    def methods(self):
        return [request[0] for request in self.requests]


class MemoryKeyring(KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.values = {}

    def get_password(self, service, username):
        return self.values.get((service, username))

    def set_password(self, service, username, password):
        self.values[service, username] = password

    def delete_password(self, service, username):
        if (service, username) not in self.values:
            raise PasswordDeleteError
        del self.values[service, username]


@pytest.fixture(autouse=True)
def isolated_secrets(monkeypatch):
    """Tests never touch the real keychain or the user's credentials."""
    monkeypatch.delenv("STRAVA_CLIENT_ID", raising=False)
    monkeypatch.delenv("STRAVA_CLIENT_SECRET", raising=False)
    previous = keyring.get_keyring()
    memory = MemoryKeyring()
    keyring.set_keyring(memory)
    yield memory
    keyring.set_keyring(previous)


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


@pytest.fixture
def strava():
    fake = FakeStrava()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()
