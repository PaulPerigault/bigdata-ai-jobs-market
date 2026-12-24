"""The gate in front of the real dataset: only the expected bytes get in. No network."""

import hashlib
import http.client

import pytest
import verify_raw

GOOD = b"id,title\n1,a\n"


@pytest.fixture(autouse=True)
def expected(monkeypatch):
    monkeypatch.setattr(verify_raw, "SHA256", hashlib.sha256(GOOD).hexdigest())
    monkeypatch.setattr(verify_raw, "BYTES", len(GOOD))
    monkeypatch.setattr(verify_raw, "LINES", GOOD.count(b"\n"))


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "source.csv"
    path.write_bytes(GOOD)
    return path


def test_fetch_writes_the_expected_file(tmp_path, source):
    target = tmp_path / "raw" / "data.csv"
    assert verify_raw.fetch(target, source.as_uri()) == 0
    assert target.read_bytes() == GOOD
    assert [p.name for p in target.parent.iterdir()] == ["data.csv"]


def test_fetch_reports_a_cut_answer(tmp_path, monkeypatch, capsys):
    def cut(*_args, **_kwargs):
        raise http.client.IncompleteRead(b"id,")

    monkeypatch.setattr(verify_raw.urllib.request, "urlopen", cut)
    assert verify_raw.fetch(tmp_path / "data.csv") == 1
    assert "IncompleteRead" in capsys.readouterr().err


@pytest.mark.parametrize("content", [b"", GOOD[:-1], GOOD + b"2,b\n", b"<html>log in</html>"])
def test_fetch_refuses_another_content(tmp_path, source, content, capsys):
    source.write_bytes(content)
    target = tmp_path / "raw" / "data.csv"
    assert verify_raw.fetch(target, source.as_uri()) == 1
    assert not target.exists()
    assert "refused" in capsys.readouterr().err


def test_fetch_reports_a_source_that_does_not_answer(tmp_path):
    missing = (tmp_path / "absent.csv").as_uri()
    assert verify_raw.fetch(tmp_path / "data.csv", missing) == 1


def test_fetch_never_replaces_a_file(tmp_path, source):
    target = tmp_path / "data.csv"
    target.write_bytes(b"mine")
    assert verify_raw.fetch(target, source.as_uri()) == 1
    assert target.read_bytes() == b"mine"


def test_check(tmp_path, source):
    assert verify_raw.main(["verify_raw", str(source)]) == 0
    assert verify_raw.main(["verify_raw", str(tmp_path / "absent.csv")]) == 1
    source.write_bytes(GOOD.replace(b"a", b"b"))
    assert verify_raw.main(["verify_raw", str(source)]) == 1
