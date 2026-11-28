"""The production entry point must expose a working WSGI application."""

from __future__ import annotations

from wsgi import app, application


def test_application_is_the_flask_app() -> None:
    assert application is app


def test_application_serves_health() -> None:
    client = application.test_client()
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_application_serves_the_ui() -> None:
    client = application.test_client()
    response = client.get("/")

    assert response.status_code == 200
    assert b"HTML ID Generator" in response.data
