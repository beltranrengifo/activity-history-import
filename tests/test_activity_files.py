import gzip
import io
import zipfile
from datetime import date

import pytest
from conftest import make_fit

from activity_history_import.activity_files import data_type_for, iter_activity_files
from activity_history_import.activity_metadata import read_metadata


def make_zip(members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return buffer.getvalue()


@pytest.mark.parametrize(
    "name, expected",
    [
        ("a.FIT", "fit"),
        ("a.fit.gz", "fit.gz"),
        ("a.gpx", "gpx"),
        ("a.tcx.gz", "tcx.gz"),
        ("a.json", None),
        ("fit", None),
        ("a.gz", None),
    ],
)
def test_data_type(name, expected):
    assert data_type_for(name) == expected


def test_finds_files_in_folders_and_nested_zips(tmp_path):
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    (tmp_path / "one" / "run.fit").write_bytes(b"1")
    (tmp_path / "one" / "notes.json").write_bytes(b"{}")
    inner = make_zip({"deep.tcx": "3"})
    (tmp_path / "one" / "part.zip").write_bytes(
        make_zip({"x/a.fit": "2", "inner.zip": inner, "__MACOSX/._a.fit": "-"})
    )
    (tmp_path / "two" / "part.zip").write_bytes(make_zip({"x/a.fit": "4"}))
    found = {item.key: (item.name, item.content) for item in iter_activity_files(tmp_path)}
    assert found == {
        "one/run.fit": ("run.fit", b"1"),
        "one/part.zip::x/a.fit": ("a.fit", b"2"),
        "one/part.zip::inner.zip::deep.tcx": ("deep.tcx", b"3"),
        "two/part.zip::x/a.fit": ("a.fit", b"4"),
    }


def test_corrupt_zip_is_reported_and_skipped(tmp_path, capsys):
    (tmp_path / "bad.zip").write_bytes(b"nope")
    (tmp_path / "run.fit").write_bytes(b"1")
    assert [item.key for item in iter_activity_files(tmp_path)] == ["run.fit"]
    assert "bad.zip" in capsys.readouterr().err


@pytest.mark.parametrize("order", ["<", ">"])
def test_fit_activity(order):
    metadata = read_metadata("fit", make_fit("2019-05-12", order=order))
    assert (metadata.is_activity, metadata.day) == (True, date(2019, 5, 12))


def test_fit_that_is_not_an_activity():
    assert read_metadata("fit", make_fit(file_type=32)).is_activity is False


def test_gzipped_fit():
    assert read_metadata("fit.gz", gzip.compress(make_fit())).day == date(2019, 5, 12)


@pytest.mark.parametrize(
    "data_type, content",
    [
        ("gpx", b"<gpx><metadata><time>2018-03-04T08:00:00Z</time></metadata></gpx>"),
        ("tcx", b"<Activity><Id>2018-03-04T08:00:00.000Z</Id></Activity>"),
    ],
)
def test_xml_date(data_type, content):
    assert read_metadata(data_type, content).day == date(2018, 3, 4)


@pytest.mark.parametrize(
    "data_type, content",
    [
        ("fit", b""),
        ("fit", b"garbage"),
        ("fit", make_fit()[:20]),
        ("fit.gz", b"not gzip"),
    ],
)
def test_unreadable_files_are_unknown(data_type, content):
    metadata = read_metadata(data_type, content)
    assert (metadata.is_activity, metadata.day) == (None, None)
