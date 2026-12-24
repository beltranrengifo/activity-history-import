import shutil
import zipfile

import pytest
from conftest import browser, make_fit

from activity_history_import import __version__, app, cli
from activity_history_import.app import App
from activity_history_import.config import PROJECT_ROOT, load_config, update_local_config
from activity_history_import.errors import ImportStopped
from activity_history_import.setup_wizard import GARMIN_EXPORT_URL, STRAVA_APP_URL, run_setup


@pytest.fixture
def config(strava, tmp_path, monkeypatch):
    """Versioned settings pointing to the fake Strava and a temporary folder."""
    folder = tmp_path / "config"
    folder.mkdir()
    shutil.copy(PROJECT_ROOT / "config" / "settings.ini", folder)
    config = load_config(folder)
    config["strava"].update(api_url=strava.url, token_url=strava.url + "/token", callback_port="0")
    config["upload"]["poll_interval_seconds"] = "0"
    config["paths"].update(export_dir=str(tmp_path / "export"), state_file=str(tmp_path / "state.json"))
    monkeypatch.setattr(cli, "load_config", lambda: config)
    monkeypatch.setattr(app, "keep_awake", lambda: None)
    return config


@pytest.fixture
def typed_credentials(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda _: "123")
    monkeypatch.setattr("getpass.getpass", lambda _: "secret")


class Conversation:
    """Answer each wizard question in order."""

    def __init__(self, *answers):
        self.answers = list(answers)

    def __call__(self, question):
        return self.answers.pop(0)


class Browser:
    """Record opened pages and accept the Strava authorization."""

    def __init__(self):
        self.pages = []

    def __call__(self, url):
        self.pages.append(url)
        if "oauth" in url:
            browser(code="c", scope="read,activity:write")(url)


def make_export(path, count=1):
    with zipfile.ZipFile(path, "w") as archive:
        for number in range(count):
            archive.writestr(f"{number}.fit", make_fit())
    return path


def test_scan_reports_years_and_exclusions(tmp_path, capsys):
    (tmp_path / "a.fit").write_bytes(make_fit("2018-01-01"))
    (tmp_path / "b.fit").write_bytes(make_fit("2024-01-01"))
    (tmp_path / "c.fit").write_bytes(make_fit(file_type=32))
    assert cli.main(["scan", str(tmp_path), "--before", "2020-01-01"]) == 0
    output = capsys.readouterr().out
    assert "Files to upload: 1" in output
    assert "2018: 1" in output
    assert "not_activity: 1" in output
    assert "out_of_range: 1" in output


def test_missing_folder(tmp_path, capsys):
    assert cli.main(["scan", str(tmp_path / "missing")]) == 1
    assert "not found" in capsys.readouterr().err


def test_limit_must_be_positive():
    with pytest.raises(SystemExit):
        cli.main(["upload", "--limit", "0"])


def test_version(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--version"])
    assert __version__ in capsys.readouterr().out


def test_local_config_overrides_defaults(tmp_path):
    shutil.copy(PROJECT_ROOT / "config" / "settings.ini", tmp_path)
    (tmp_path / "local.ini").write_text("[paths]\nexport_dir = /elsewhere\n")
    update_local_config("credentials", {"lastpass_entry": "My app"}, tmp_path)
    config = load_config(tmp_path)
    assert config["paths"]["export_dir"] == "/elsewhere"
    assert config["credentials"]["lastpass_entry"] == "My app"
    assert config["strava"]["api_url"].startswith("https://www.strava.com")


def test_whole_session(config, typed_credentials, strava, tmp_path, capsys, monkeypatch, isolated_secrets):
    monkeypatch.setattr(cli, "App", lambda settings: App(settings, Browser()))
    (tmp_path / "export").mkdir()
    make_export(tmp_path / "export" / "garmin.zip", count=2)
    assert cli.main(["login"]) == 0
    assert cli.main(["upload", "--limit", "1"]) == 0
    assert cli.main(["upload"]) == 0
    assert cli.main(["status"]) == 0
    assert capsys.readouterr().out.endswith("Saved progress:\n  ok: 2\n")
    assert strava.methods() == ["POST", "GET", "POST", "GET"]
    assert len(isolated_secrets.values) == 2
    assert cli.main(["logout"]) == 0
    assert isolated_secrets.values == {}


def test_interruption(config, monkeypatch, capsys):
    def interrupt(_):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "run", interrupt)
    assert cli.main(["status"]) == 130
    assert "resume" in capsys.readouterr().err


def test_setup_from_scratch(config, typed_credentials, strava, tmp_path):
    archive = make_export(tmp_path / "my export.zip", count=7)
    pages = Browser()
    dropped = str(archive).replace(" ", "\\ ")
    run_setup(App(config, pages), Conversation("nope.zip", dropped, "", "", "y", "y"))
    assert pages.pages[0] == STRAVA_APP_URL
    assert (tmp_path / "export" / "my export.zip").exists()
    assert strava.methods().count("POST") == 7


def test_setup_without_export_yet(config, typed_credentials, strava, capsys):
    pages = Browser()
    run_setup(App(config, pages), Conversation("", "", "1"))
    assert pages.pages[:2] == [GARMIN_EXPORT_URL, STRAVA_APP_URL]
    assert strava.requests == []
    assert "run setup again" in capsys.readouterr().out


def test_setup_does_not_upload_without_a_yes(config, typed_credentials, strava, tmp_path):
    (tmp_path / "export").mkdir()
    make_export(tmp_path / "export" / "garmin.zip", count=7)
    application = App(config, Browser())
    run_setup(application, Conversation("", "", ""))
    assert strava.requests == []
    run_setup(application, Conversation("y", ""))
    assert strava.methods().count("POST") == 5
    run_setup(application, Conversation("y", "y"))
    assert strava.methods().count("POST") == 7
    run_setup(application, Conversation("y"))
    assert strava.methods().count("POST") == 7


def test_setup_with_a_password_manager(config, strava):
    saved = {}
    answers = Conversation("", "", "3", "echo my-id", "", "echo my-secret")
    run_setup(App(config, Browser()), answers, lambda section, values: saved.update({section: values}))
    assert saved == {
        "credentials": {"client_id_command": "echo my-id", "client_secret_command": "echo my-secret"}
    }
    assert strava.token_forms[0]["client_id"] == "my-id"


def test_setup_with_lastpass_saves_only_the_entry_name(config, monkeypatch):
    saved = {}
    monkeypatch.setattr(App, "login", lambda self: None)
    answers = Conversation("", "", "2", "My app")
    run_setup(App(config, Browser()), answers, lambda section, values: saved.update(values))
    assert saved == {"lastpass_entry": "My app"}


def test_setup_needs_a_terminal(config, monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    with pytest.raises(ImportStopped, match="terminal"):
        run_setup(App(config))
