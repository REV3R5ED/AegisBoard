"""AegisBoard API tests — routing, unknown tool/action handling, history."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app import app

client = TestClient(app)


def test_list_tools_returns_eight_engines():
    response = client.get("/api/tools")
    assert response.status_code == 200
    tools = response.json()["tools"]
    assert len(tools) == 8
    assert {t["id"] for t in tools} == {
        "phishscope",
        "metatrace",
        "huntforge",
        "loglens",
        "netscope",
        "sentinelkit",
        "aegisforge",
        "autoops",
    }


def test_run_unknown_tool_returns_404():
    response = client.post("/api/run", data={"tool": "nope", "action": "analyze"})
    assert response.status_code == 404
    assert response.json() == {"ok": False, "error": "unknown tool/action"}


def test_run_unknown_action_returns_404():
    response = client.post("/api/run", data={"tool": "phishscope", "action": "nope"})
    assert response.status_code == 404
    assert response.json() == {"ok": False, "error": "unknown tool/action"}


def test_history_starts_empty():
    response = client.get("/api/history")
    assert response.status_code == 200
    assert response.json() == {"runs": []}


def test_run_upload_over_limit_returns_413(monkeypatch):
    # Shrink the limit for the test so no 25 MB payload is needed.
    import backend.app as app_module

    monkeypatch.setattr(app_module, "MAX_UPLOAD_BYTES", 10)
    response = client.post(
        "/api/run",
        data={"tool": "netscope", "action": "address"},
        files={"files": ("big.bin", b"x" * 11)},
    )
    assert response.status_code == 413
    assert response.json()["ok"] is False


def test_run_upload_under_limit_is_accepted(monkeypatch):
    import backend.app as app_module

    monkeypatch.setattr(app_module, "MAX_UPLOAD_BYTES", 10)
    response = client.post(
        "/api/run",
        data={
            "tool": "netscope",
            "action": "address",
            "payload": '{"address": "203.0.113.44"}',
        },
        files={"files": ("small.bin", b"x" * 5)},
    )
    # 413 must not fire; the run itself fails closed (binary not installed).
    assert response.status_code == 200
    assert response.json()["ok"] is False


def test_run_upload_field_name_reaches_runner(monkeypatch):
    # Regression test: the frontend sends each file under its field name
    # (e.g. "eml"), and the runner's argv templates expect that name as
    # the key. The old `files` list param dropped those parts entirely.
    seen: dict = {}

    def fake_execute(tool_def, action_def, fields, uploads):
        seen.update(uploads)
        return {"ok": True, "exit_code": 0}

    monkeypatch.setattr("backend.app.runner.execute", fake_execute)
    response = client.post(
        "/api/run",
        data={"tool": "phishscope", "action": "analyze"},
        files={"eml": ("test.eml", b"hello")},
    )
    assert response.status_code == 200
    assert seen["eml"] == ("test.eml", b"hello")


def test_run_missing_binary_fails_closed_without_crash():
    # NetScope is not installed in the test environment (CI installs only
    # the AegisBoard requirements), so the run must fail closed, not crash.
    response = client.post(
        "/api/run",
        data={
            "tool": "netscope",
            "action": "address",
            "payload": '{"address": "203.0.113.44"}',
        },
    )
    assert response.status_code == 200
    assert response.json()["ok"] is False
