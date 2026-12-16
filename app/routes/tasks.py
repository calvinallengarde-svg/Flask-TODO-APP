from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import inspect, text

from app import db
from app.models import Task, User

tasks_bp = Blueprint("tasks", __name__)

ADMIN_USERS = {"calvinallen", "admin"}


def is_admin_user():
    username = session.get("user", "")
    return username.lower() in ADMIN_USERS


def ensure_deadline_column():
    inspector = inspect(db.engine)
    if "task" in inspector.get_table_names():
        columns = [col["name"] for col in inspector.get_columns("task")]
        if "deadline" not in columns:
            with db.engine.begin() as conn:
                conn.execute(text("ALTER TABLE task ADD COLUMN deadline VARCHAR(20)"))


@tasks_bp.route("/")
def view_tasks():
    if "user" not in session:
        return redirect(url_for("auth.login"))

    ensure_deadline_column()
    user = User.query.filter_by(username=session["user"]).first()
    if not user:
        flash("User not found. Please log in again.", "error")
        return redirect(url_for("auth.logout"))
    tasks = Task.query.filter_by(user_id=user.id).all()
    return render_template("tasks.html", tasks=tasks, is_admin=is_admin_user())


@tasks_bp.route("/add", methods=["POST"])
def add_task():
    if "user" not in session:
        return redirect(url_for("auth.login"))

    ensure_deadline_column()
    title = request.form.get("title")
    deadline = request.form.get("deadline") or None
    if title:
        user = User.query.filter_by(username=session["user"]).first()
        new_task = Task(
            title=title,
            status="Pending",
            deadline=deadline,
            user_id=user.id,
        )
        db.session.add(new_task)
        db.session.commit()
        flash("Task added successfully!", "success")
    return redirect(url_for("tasks.view_tasks"))


@tasks_bp.route("/database")
def view_database():
    if "user" not in session:
        return redirect(url_for("auth.login"))

    if not is_admin_user():
        flash("Access denied. Admin privileges required.", "error")
        return redirect(url_for("tasks.view_tasks"))

    ensure_deadline_column()
    users = User.query.all()
    tasks = Task.query.all()
    return render_template("database.html", users=users, tasks=tasks)


@tasks_bp.route("/toggle/<int:task_id>", methods=["POST"])
def toggle_status(task_id):
    user = User.query.filter_by(username=session["user"]).first()
    task = Task.query.filter_by(id=task_id, user_id=user.id).first()
    if task:
        if task.status.lower() == "pending":
            task.status = "Working"
        elif task.status.lower() == "working":
            task.status = "Done"
        else:
            task.status = "Pending"
        db.session.commit()
    return redirect(url_for("tasks.view_tasks"))


@tasks_bp.route("/clear", methods=["POST"])
def clear_tasks():
    user = User.query.filter_by(username=session["user"]).first()
    Task.query.filter_by(user_id=user.id).delete()
    db.session.commit()
    flash("All tasks cleared!", "info")
    return redirect(url_for("tasks.view_tasks"))


@tasks_bp.route("/delete/<int:task_id>", methods=["POST"])
def delete_task(task_id):
    if "user" not in session:
        return redirect(url_for("auth.login"))
    user = User.query.filter_by(username=session["user"]).first()
    if not user:
        flash("User not found. Please log in again.", "error")
        return redirect(url_for("auth.logout"))
    task = Task.query.filter_by(id=task_id, user_id=user.id).first()
    if task:
        db.session.delete(task)
        db.session.commit()
        flash("Task deleted.", "info")
    else:
        flash("Task not found or not authorized.", "error")
    return redirect(url_for("tasks.view_tasks"))
