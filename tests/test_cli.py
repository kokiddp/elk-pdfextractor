from __future__ import annotations

import pytest

from elk_pdfextractor import __version__
from elk_pdfextractor.__main__ import main


def test_version_argument_prints_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--version"]) == 0

    captured = capsys.readouterr()
    assert captured.out == f"ELK PDF Extractor {__version__}\n"
    assert captured.err == ""


def test_self_test_argument_runs_self_test(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    called = False

    def fake_self_test() -> None:
        nonlocal called
        called = True
        print("fake self-test")

    monkeypatch.setattr("elk_pdfextractor.self_test.run_self_test", fake_self_test)

    assert main(["--self-test"]) == 0
    assert called
    assert capsys.readouterr().out == "fake self-test\n"
