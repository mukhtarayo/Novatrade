from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from .. import db
from ..models import User

auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter(User.email.ilike(email)).first()
        if user and check_password_hash(user.password, password):
            if user.is_suspended:
                flash("Your account is suspended.", "danger")
                return redirect(url_for("auth.login"))
            login_user(user)
            next_url = request.args.get("next") or url_for("core.dashboard")
            return redirect(next_url)
        flash("Invalid credentials.", "danger")
    return render_template("login.html")

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        if not email or not password:
            flash("Email and password required.", "danger")
            return redirect(url_for("auth.register"))
        exist = User.query.filter(User.email.ilike(email)).first()
        if exist:
            flash("Email already exists.", "danger")
            return redirect(url_for("auth.register"))
        user = User(email=email, password=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("register.html")

@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
