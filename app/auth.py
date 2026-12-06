from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, current_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from email_validator import validate_email, EmailNotValidError
from app import db
from app.models import User
from app.constants import FACULTIES, FACULTY_PROGRAMS
from sqlalchemy import func
from urllib.parse import urlsplit
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("reports.index"))
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        nim = request.form.get("nim", "").strip()
        faculty = request.form.get("faculty", "").strip()
        program = request.form.get("program", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not all([full_name, nim, faculty, program, email, password]):
            flash("Semua kolom wajib diisi.", "error")
        elif faculty not in FACULTIES or program not in FACULTY_PROGRAMS.get(faculty, []):
            flash("Pilihan fakultas dan program studi tidak sesuai.", "error")
        elif len(full_name) > 120 or len(nim) > 40:
            flash("Nama maksimal 120 karakter dan NIM maksimal 40 karakter.", "error")
        elif len(password) < 8:
            flash("Password minimal 8 karakter.", "error")
        else:
            try:
                validate_email(email, check_deliverability=False)
                if User.query.filter((User.email == email) | (User.nim == nim)).first():
                    flash("Email atau NIM sudah terdaftar.", "error")
                else:
                    user = User(full_name=full_name, nim=nim, faculty=faculty, program=program,
                                email=email, password_hash=generate_password_hash(password), role="student",
                                verified=False, verification_status="pending")
                    db.session.add(user)
                    db.session.commit()
                    login_user(user)
                    flash("Akun berhasil dibuat. Status verifikasi masih menunggu pemeriksaan admin.", "success")
                    return redirect(url_for("reports.index"))
            except EmailNotValidError:
                flash("Format email tidak valid.", "error")
    return render_template("register.html", faculties=FACULTIES, faculty_programs=FACULTY_PROGRAMS)



@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("reports.index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter(
            func.lower(User.email) == email
        ).first()

        if user and check_password_hash(user.password_hash, password):
            login_user(user, remember=False)
            flash("Berhasil login.", "success")

            next_url = request.args.get("next", "")
            next_path = urlsplit(next_url).path

            # Jangan redirect ke endpoint logout atau URL eksternal.
            if (
                next_url.startswith("/")
                and not next_url.startswith("//")
                and next_path != url_for("auth.logout")
            ):
                return redirect(next_url)

            return redirect(url_for("reports.index"))

        flash("Email atau password salah.", "error")

    return render_template("login.html")



@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("Kamu sudah logout.", "info")
    return redirect(url_for("reports.index"))

@auth_bp.route("/profile")
@login_required
def profile():
    return render_template("profile.html")
