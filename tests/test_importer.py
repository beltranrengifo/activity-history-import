import json
import zipfile
from datetime import date

import pytest
from conftest import make_fit

from activity_history_import.errors import AuthError, DailyLimitReached, ImportStopped
from activity_history_import.importer import Importer
from activity_history_import.rate_limits import RateLimiter
from activity_history_import.strava_client import StravaClient, UploadResult
from activity_history_import.upload_state import UploadState

LIMITS = {"X-RateLimit-Limit": "200,2000", "X-ReadRateLimit-Limit": "100,1000"}


def usage(overall="1,1", read="1,1"):
    return {**LIMITS, "X-RateLimit-Usage": overall, "X-ReadRateLimit-Usage": read}


@pytest.fixture
def setup(strava, tmp_path):
    export = tmp_path / "export"
    export.mkdir()
    waits = []

    def importer(poll_attempts=3):
        limiter = RateLimiter(5, sleep=waits.append, clock=lambda: 1000.0)
        client = StravaClient(strava.url, lambda: "token", limiter, timeout=5)
        return Importer(
            client, UploadState(tmp_path / "data" / "state.json"), 0, poll_attempts, sleep=lambda _: None
        )

    return strava, export, importer, waits


def test_uploads_then_skips_finished_files(setup):
    strava, export, importer, _ = setup
    (export / "a.fit").write_bytes(make_fit())
    (export / "b.fit").write_bytes(make_fit())
    strava.errors["b.fit"] = "b.fit duplicate of activity 21234316"
    assert importer().run(export) == {"ok": 1, "duplicate": 1}
    assert strava.requests[0] == ("POST", "/uploads", "Bearer token")
    assert make_fit() in strava.bodies[0]
    assert b'name="data_type"\r\n\r\nfit\r\n' in strava.bodies[0]
    sent = len(strava.requests)
    assert importer().run(export) == {"already_done": 2}
    assert len(strava.requests) == sent


def test_html_in_messages_is_cleaned(setup, capsys):
    strava, export, importer, _ = setup
    (export / "a.fit").write_bytes(make_fit())
    strava.errors["a.fit"] = (
        "a.fit duplicate of <a href='/activities/123' target='_blank'>Excursi&oacute;n</a>"
    )
    assert importer().run(export) == {"duplicate": 1}
    assert "a.fit duplicate of Excursión (/activities/123)" in capsys.readouterr().out


def test_errors_are_retried_on_next_run(setup):
    strava, export, importer, _ = setup
    (export / "a.fit").write_bytes(make_fit())
    strava.errors["a.fit"] = "The file is malformed."
    assert importer().run(export) == {"error": 1}
    strava.errors.clear()
    assert importer().run(export) == {"ok": 1}


def test_http_400_is_an_error_and_import_continues(setup):
    strava, export, importer, _ = setup
    (export / "a.fit").write_bytes(make_fit())
    (export / "b.fit").write_bytes(make_fit())
    strava.replies.append((400, {}, {"id": None, "error": None, "status": "Bad file"}))
    assert importer().run(export) == {"error": 1, "ok": 1}


def test_filters_and_limit(setup):
    strava, export, importer, _ = setup
    (export / "a.fit").write_bytes(make_fit("2018-01-01"))
    (export / "b.fit").write_bytes(make_fit("2024-01-01"))
    (export / "c.fit").write_bytes(make_fit("2018-01-01", file_type=32))
    (export / "d.fit").write_bytes(make_fit("2018-01-02"))
    counts = importer().run(export, before=date(2020, 1, 1), limit=1)
    assert counts == {"ok": 1, "out_of_range": 1, "not_activity": 1}
    assert list(strava.uploads.values()) == ["a.fit"]


def test_excluded_folders_are_not_uploaded(setup):
    strava, export, importer, _ = setup
    (export / "INREACH").mkdir()
    (export / "INREACH" / "track.fit").write_bytes(make_fit())
    (export / "inreach.fit").write_bytes(make_fit())
    with zipfile.ZipFile(export / "all.zip", "w") as archive:
        archive.writestr("INREACH/deep/track.fit", make_fit())
    assert importer().run(export, exclude_folders=["inreach"]) == {"ok": 1, "excluded_folder": 2}
    assert list(strava.uploads.values()) == ["inreach.fit"]


def test_slow_upload_is_resumed_without_uploading_again(setup):
    strava, export, importer, _ = setup
    (export / "a.fit").write_bytes(make_fit())
    assert importer(poll_attempts=0).run(export) == {"pending": 1}
    assert importer().run(export) == {"ok": 1}
    assert strava.methods() == ["POST", "GET"]


def test_daily_read_limit_stops_and_keeps_the_upload(setup):
    strava, export, importer, _ = setup
    (export / "a.fit").write_bytes(make_fit())
    strava.headers = usage(read="50,996")
    with pytest.raises(DailyLimitReached):
        importer().run(export)
    strava.headers = {}
    assert importer().run(export) == {"ok": 1}
    assert strava.methods() == ["POST", "GET"]


def test_short_limit_waits_for_next_window(setup):
    strava, export, importer, waits = setup
    (export / "a.fit").write_bytes(make_fit())
    strava.headers = usage(read="96,100")
    assert importer().run(export) == {"ok": 1}
    assert waits == [805.0]  # from t=1000 to t=1800, plus 5s


@pytest.mark.parametrize("blank", ["", ",", "1,", "1"])
def test_blank_limit_headers_are_ignored(setup, blank):
    strava, export, importer, waits = setup
    (export / "a.fit").write_bytes(make_fit())
    strava.headers = usage(overall=blank, read=blank)
    assert importer().run(export) == {"ok": 1}
    assert waits == []


def test_429_short_window_retries(setup):
    strava, export, importer, waits = setup
    (export / "a.fit").write_bytes(make_fit())
    strava.replies.append((429, {}, {"message": "Rate Limit Exceeded"}))
    assert importer().run(export) == {"ok": 1}
    assert len(waits) == 1


def test_429_daily_limit_stops_without_waiting(setup):
    strava, export, importer, waits = setup
    (export / "a.fit").write_bytes(make_fit())
    strava.replies.append((429, usage(overall="10,2001"), {"message": "Rate Limit Exceeded"}))
    with pytest.raises(DailyLimitReached):
        importer().run(export)
    assert waits == []


def test_rejected_token_stops_the_import(setup):
    strava, export, importer, _ = setup
    (export / "a.fit").write_bytes(make_fit())
    (export / "b.fit").write_bytes(make_fit())
    strava.replies.append((401, {}, {"message": "Authorization Error"}))
    with pytest.raises(AuthError):
        importer().run(export)
    assert len(strava.requests) == 1


def test_network_failure_stops_the_import(setup, tmp_path):
    _, export, _, _ = setup
    (export / "a.fit").write_bytes(make_fit())
    client = StravaClient("http://127.0.0.1:1", lambda: "token", RateLimiter(5), timeout=1)
    with pytest.raises(ImportStopped):
        Importer(client, UploadState(tmp_path / "s.json"), 0, 1).run(export)


def test_state_keeps_only_what_resuming_needs(tmp_path):
    path = tmp_path / "state.json"
    path.write_text(json.dumps({"old": {"status": "ok", "upload_id": "1", "activity_id": 5, "detail": None}}))
    state = UploadState(path)
    state.save("new", UploadResult("pending", upload_id="2"))
    assert json.loads(path.read_text()) == {
        "old": {"status": "ok"},
        "new": {"status": "pending", "upload_id": "2"},
    }


@pytest.mark.parametrize("body", [[], {"status": "The created activity has been deleted."}])
def test_unexpected_responses_are_errors(setup, body):
    strava, export, importer, _ = setup
    (export / "a.fit").write_bytes(make_fit())
    strava.replies.append((201, {}, body))
    assert importer().run(export) == {"error": 1}


def test_repeated_429_stops(setup):
    strava, export, importer, _ = setup
    (export / "a.fit").write_bytes(make_fit())
    strava.replies += [(429, {}, {})] * 3
    with pytest.raises(ImportStopped, match="429"):
        importer().run(export)
