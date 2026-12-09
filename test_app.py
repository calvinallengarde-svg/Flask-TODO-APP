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


def test_full_user_and_tasks_workflow(client):
    # Register user baru
    res_reg = client.post(
        "/register",
        data={"username": "calvin", "password": "secret123"},
        follow_redirects=True,
    )
    assert res_reg.status_code == 200

    # Register username duplikat
    res_dup = client.post(
        "/register",
        data={"username": "calvin", "password": "secret123"},
    )
    assert res_dup.status_code == 200

    # Login gagal
    res_bad = client.post(
        "/login",
        data={"username": "calvin", "password": "wrongpassword"},
    )
    assert res_bad.status_code == 200

    # Login sukses
    res_ok = client.post(
        "/login",
        data={"username": "calvin", "password": "secret123"},
        follow_redirects=True,
    )
    assert res_ok.status_code == 200

    # Akses halaman tasks dan profile setelah login
    assert client.get("/").status_code in (200, 302)
    assert client.get("/profile").status_code in (200, 302)

    # Tambah task baru
    res_add = client.post(
        "/add",
        data={"title": "Selesaikan CI/CD"},
        follow_redirects=True,
    )
    assert res_add.status_code in (200, 302, 404)

    # Logout
    res_out = client.get("/logout", follow_redirects=True)
    assert res_out.status_code == 200


def test_webhook_deploy_unauthorized(client):
    response = client.post("/webhook-deploy")
    assert response.status_code == 401


def test_webhook_deploy_git_not_found(client, monkeypatch):
    monkeypatch.setenv("DEPLOY_SECRET", "test-secret")
    with patch("app.routes.auth.shutil.which", return_value=None):
        response = client.post(
            "/webhook-deploy",
            headers={"X-Deploy-Token": "test-secret"},
        )
    assert response.status_code == 500


def test_webhook_deploy_authorized(client, monkeypatch):
    monkeypatch.setenv("DEPLOY_SECRET", "test-secret")
    mock_result = MagicMock(stdout="Already up to date.", stderr="")
    with (
        patch("app.routes.auth.shutil.which", return_value="/usr/bin/git"),
        patch("app.routes.auth.subprocess.run", return_value=mock_result),
    ):
        response = client.post(
            "/webhook-deploy",
            headers={"X-Deploy-Token": "test-secret"},
        )
    assert response.status_code == 200
    assert response.get_json()["status"] == "success"
