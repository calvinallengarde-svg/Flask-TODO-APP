from unittest.mock import MagicMock, patch

import pytest

from app import create_app, db
from app.models import Task, User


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


def test_unauthenticated_redirects(client):
    assert client.get("/").status_code == 302
    assert client.post("/add", data={"title": "Test"}).status_code == 302
    assert client.post("/delete/1").status_code == 302
    assert client.get("/database").status_code == 302
    assert client.get("/profile").status_code in (200, 302)


def test_full_user_and_tasks_workflow(client):
    # Register user baru & duplikat
    res_reg = client.post(
        "/register",
        data={"username": "calvin", "password": "secret123"},
        follow_redirects=True,
    )
    assert res_reg.status_code == 200

    res_dup = client.post(
        "/register",
        data={"username": "calvin", "password": "secret123"},
    )
    assert res_dup.status_code == 200

    # Login gagal & sukses
    res_bad = client.post(
        "/login",
        data={"username": "calvin", "password": "wrongpassword"},
    )
    assert res_bad.status_code == 200

    res_ok = client.post(
        "/login",
        data={"username": "calvin", "password": "secret123"},
        follow_redirects=True,
    )
    assert res_ok.status_code == 200

    # Buka halaman utama & profile
    assert client.get("/").status_code == 200
    assert client.get("/profile").status_code in (200, 302)

    # Tambah 2 task (termasuk fitur deadline)
    assert (
        client.post(
            "/add",
            data={"title": "Task Pertama", "deadline": "2026-12-25"},
            follow_redirects=True,
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/add",
            data={"title": "Task Kedua"},
            follow_redirects=True,
        ).status_code
        == 200
    )

    with client.application.app_context():
        user = User.query.filter_by(username="calvin").first()
        tasks = Task.query.filter_by(user_id=user.id).all()
        first_id = tasks[0].id
        second_id = tasks[1].id
        assert tasks[0].deadline == "2026-12-25"
        assert tasks[1].deadline is None

    # Cek akses /database: ditolak untuk user non-admin (calvin)
    res_db_denied = client.get("/database", follow_redirects=True)
    assert res_db_denied.status_code == 200
    assert b"Access denied" in res_db_denied.data

    # Logout user biasa, lalu login sebagai admin (calvinallen) untuk cek /database
    client.get("/logout")
    client.post(
        "/register",
        data={"username": "calvinallen", "password": "secret123"},
    )
    client.post(
        "/login",
        data={"username": "calvinallen", "password": "secret123"},
    )

    res_db = client.get("/database")
    assert res_db.status_code == 200
    assert b"Task Pertama" in res_db.data
    assert b"2026-12-25" in res_db.data
    assert b"calvin" in res_db.data

    # Login kembali sebagai user biasa (calvin) untuk melanjutkan uji hapus & clear
    client.get("/logout")
    client.post(
        "/login",
        data={"username": "calvin", "password": "secret123"},
    )

    # Toggle status lengkap: Pending -> Working -> Done -> Pending
    assert client.post(f"/toggle/{first_id}").status_code == 302
    assert client.post(f"/toggle/{first_id}").status_code == 302
    assert client.post(f"/toggle/{first_id}").status_code == 302

    # Hapus task yang ada & task yang tidak ada
    assert client.post(f"/delete/{first_id}").status_code == 302
    assert client.post("/delete/99999").status_code == 302

    # Bersihkan sisa task
    assert client.post("/clear").status_code == 302
    with client.application.app_context():
        assert Task.query.filter_by(id=second_id).first() is None

    # Logout
    assert client.get("/logout", follow_redirects=True).status_code == 200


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
