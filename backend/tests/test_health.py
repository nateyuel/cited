from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from cited import app as app_module
from cited.app import create_app


def test_health_reports_ok_when_the_database_is_ready() -> None:
    response = TestClient(create_app()).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_reports_unavailable_when_the_database_is_not_ready(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setattr(app_module, "database_ready", lambda: False)

    response = TestClient(create_app()).get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}
