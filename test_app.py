from unittest.mock import MagicMock, patch

import pytest

from app import create_app, db


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True

    with app.app_context():
        db.create_all()
        with app.test_client() as client:
            yield client
        db.session.remove()
        db.drop_all()


def test_app_creation():
    app = create_app()
    assert app is not None
    assert "auth" in app.blueprints
    assert "tasks" in app.blueprints
    assert "profile" in app.blueprints


def test_login_and_register_pages_accessible(client):
    res_login = client.get("/login")
    assert res_login.status_code in (200, 302)

    res_register = client.get("/register")
    assert res_register.status_code in (200, 302)


def test_tasks_route_requires_auth_or_loads(client):
    res = client.get("/")
    assert res.status_code in (200, 302)


def test_webhook_deploy_unauthorized(client):
    response = client.post("/webhook-deploy")
    assert response.status_code == 401


def test_webhook_deploy_authorized(client, monkeypatch):
    monkeypatch.setenv("DEPLOY_SECRET", "test-secret")
    mock_result = MagicMock(stdout="Already up to date.", stderr="")
    with patch("app.routes.auth.subprocess.run", return_value=mock_result):
        response = client.post(
            "/webhook-deploy",
            headers={"X-Deploy-Token": "test-secret"},
        )
    assert response.status_code == 200
    assert response.get_json()["status"] == "success"
