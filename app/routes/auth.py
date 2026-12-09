import os
import shutil
import subprocess

from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app import db
from app.models import User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session["user"] = username
            flash("Login successful!", "success")
            return redirect(url_for("tasks.view_tasks"))
        else:
            flash("Invalid credentials, please try again.", "error")

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    session.pop("user", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        # Check if user exists
        if User.query.filter_by(username=username).first():
            flash("Username already taken, choose another.", "error")
        else:
            user = User(username=username)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash(
                f"Welcome, {username}! Registration successful. Please log in.",
                "success",
            )
            return redirect(url_for("auth.login"))
    return render_template("register.html")


@auth_bp.route("/webhook-deploy", methods=["POST"])
def webhook_deploy():
    token = request.headers.get("X-Deploy-Token")
    if not token or token != os.environ.get("DEPLOY_SECRET"):
        return jsonify({"status": "unauthorized"}), 401

    git_bin = shutil.which("git")
    if not git_bin:
        return jsonify({"status": "git not found"}), 500

    repo_dir = os.path.expanduser("~/Flask-TODO-APP")
    result = subprocess.run(
        [git_bin, "pull", "origin", "main"],
        check=False,
        cwd=repo_dir,
        capture_output=True,
        text=True,
    )
    return (
        jsonify(
            {
                "status": "success",
                "output": result.stdout,
                "error": result.stderr,
            }
        ),
        200,
    )
