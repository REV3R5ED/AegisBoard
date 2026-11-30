"""AegisBoard runner tests — safe subprocess execution and filename handling."""

from __future__ import annotations

from backend import runner


def test_sanitize_filename_keeps_safe_names():
    assert runner.sanitize_filename("report.eml") == "report.eml"
    assert runner.sanitize_filename("my file-1.txt") == "my_file-1.txt"


def test_sanitize_filename_blocks_traversal():
    assert runner.sanitize_filename("../evil.eml") == "evil.eml"
    assert runner.sanitize_filename("..\\..\\evil.eml") == "evil.eml"
    assert runner.sanitize_filename("/etc/passwd") == "passwd"
    assert runner.sanitize_filename("..") == "upload"
    assert runner.sanitize_filename("") == "upload"


def test_execute_runs_known_binary():
    result = runner.execute({"binary": "python3"}, {"argv": ["--version"]}, {}, {})
    assert result["ok"] is True
    assert result["exit_code"] == 0
    assert "Python 3" in result["stdout"]


def test_execute_unknown_binary_fails_closed():
    result = runner.execute(
        {"binary": "definitely-not-a-real-binary-xyz"}, {"argv": ["--version"]}, {}, {}
    )
    assert result["ok"] is False


def test_execute_traversal_filename_does_not_crash():
    result = runner.execute(
        {"binary": "python3"},
        {"argv": ["--version"]},
        {},
        {"eml": ("..\\..\\evil.eml", b"hello")},
    )
    assert result["ok"] is True
