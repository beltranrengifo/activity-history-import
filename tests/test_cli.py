import shutil

import pytest
from conftest import make_fit

from garmin_to_strava import cli
from garmin_to_strava.config import PROJECT_ROOT, load_config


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


def test_local_config_overrides_defaults(tmp_path):
    shutil.copy(PROJECT_ROOT / "config" / "settings.ini", tmp_path)
    (tmp_path / "local.ini").write_text("[paths]\nexport_dir = /elsewhere\n")
    config = load_config(tmp_path)
    assert config["paths"]["export_dir"] == "/elsewhere"
    assert config["strava"]["api_url"].startswith("https://www.strava.com")
