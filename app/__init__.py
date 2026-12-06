
import os
from pathlib import Path

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import inspect, text

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


def create_app(config_class=Config):
    app = Flask(__name__)

    app.config.from_object(config_class)

    from app.utils import to_wib
    app.jinja_env.filters["wib"] = to_wib

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Silakan login terlebih dahulu."
    login_manager.login_message_category = "info"

    from app.models import User, Report, Claim, Conversation, Message
    from app.auth import auth_bp
    from app.reports import reports_bp
    from app.admin import admin_bp
    from app.messaging import messaging_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(messaging_bp)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.errorhandler(403)
    def forbidden(_error):
        from flask import render_template
        return render_template("403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        from flask import render_template
        return render_template("404.html"), 404

    @app.errorhandler(413)
    def payload_too_large(_error):
        from flask import flash, redirect, request, url_for

        flash(
            "Permintaan terlalu besar. Ukuran foto maksimal 5 MB.",
            "error"
        )

        return redirect(
            request.referrer or url_for("reports.index"),
            code=303
        )

    @app.context_processor
    def inject_globals():
        return {"Report": Report, "Claim": Claim}

    with app.app_context():
        db.create_all()
        migrate_schema_safely()

        app.config["ITEM_UPLOAD_FOLDER"] = str(
            Path(app.static_folder) / "uploads" / "items"
        )

        Path(app.config["ITEM_UPLOAD_FOLDER"]).mkdir(
            parents=True,
            exist_ok=True
        )

    @app.cli.command("create-admin")
    def create_admin():
        """Create an administrator account through CLI."""
        import click
        from werkzeug.security import generate_password_hash
        from app.models import User

        email = click.prompt("Email admin")
        existing = User.query.filter_by(email=email).first()

        if existing:
            click.echo("Email sudah terdaftar.")
            return

        full_name = click.prompt("Nama admin")
        nim = click.prompt("ID admin", default="ADMIN001")
        password = click.prompt(
            "Password",
            hide_input=True,
            confirmation_prompt=True
        )

        admin = User(
            full_name=full_name,
            nim=nim,
            faculty="Pengelola Kampus",
            program="Administrator",
            email=email,
            password_hash=generate_password_hash(password),
            role="admin",
            verified=True,
            verification_status="verified"
        )

        db.session.add(admin)
        db.session.commit()

        click.echo("Admin berhasil dibuat.")

    return app


def migrate_schema_safely():
    """
    Add newly introduced columns without dropping existing data.
    """

    inspector = inspect(db.engine)
    tables = inspector.get_table_names()

    if "report" in tables:
        report_columns = {
            column["name"]
            for column in inspector.get_columns("report")
        }

        if "image_filename" not in report_columns:
            db.session.execute(text(
                "ALTER TABLE report "
                "ADD COLUMN image_filename VARCHAR(255)"
            ))

        if "storage_location" not in report_columns:
            db.session.execute(text(
                "ALTER TABLE report "
                "ADD COLUMN storage_location VARCHAR(160)"
            ))

    if "user" in tables:
        user_columns = {
            column["name"]
            for column in inspector.get_columns("user")
        }

        if "verification_status" not in user_columns:
            db.session.execute(text(
                'ALTER TABLE "user" '
                'ADD COLUMN verification_status '
                "VARCHAR(20) NOT NULL DEFAULT 'pending'"
            ))

        if "verified" in user_columns:
            db.session.execute(text(
                'UPDATE "user" '
                "SET verification_status = 'verified' "
                "WHERE verified = TRUE "
                "AND verification_status != 'verified'"
            ))

            db.session.execute(text(
                'UPDATE "user" '
                "SET verification_status = 'pending' "
                "WHERE verified = FALSE "
                "AND verification_status IS NULL"
            ))

    db.session.commit()


def seed_demo_data():
    from werkzeug.security import generate_password_hash
    from app.models import User, Report

    admin = User.query.filter_by(
        email="admin@campuslost.test"
    ).first()

    if not admin:
        db.session.add(User(
            full_name="Admin BLTrace",
            nim="ADMIN001",
            faculty="Pengelola Kampus",
            program="Administrator",
            email="admin@campuslost.test",
            password_hash=generate_password_hash("AdminDemo123!"),
            role="admin",
            verified=True,
            verification_status="verified"
        ))

    student = User.query.filter_by(
        email="mahasiswa@campuslost.test"
    ).first()

    if not student:
        student = User(
            full_name="Nadia Putri (Demo)",
            nim="2026001001",
            faculty="Fakultas Teknologi Informasi",
            program="Teknik Informatika",
            email="mahasiswa@campuslost.test",
            password_hash=generate_password_hash("DemoMahasiswa123!"),
            role="student",
            verified=True,
            verification_status="verified"
        )

        db.session.add(student)
        db.session.flush()

    if not Report.query.first():
        db.session.add_all([
            Report(
                title="Dompet hitam",
                kind="found",
                category="Dompet",
                color="Hitam",
                location="Kantin",
                occurred_at="2026-10-14T10:15",
                description="Dompet ditemukan di dekat meja kantin.",
                private_detail="Ada kartu member warna merah di dalamnya.",
                status="open",
                owner_id=student.id
            ),
            Report(
                title="Kartu mahasiswa",
                kind="lost",
                category="Kartu identitas",
                color="Biru-putih",
                location="Perpustakaan",
                occurred_at="2026-10-13T14:30",
                description="Kartu mahasiswa hilang setelah belajar di perpustakaan.",
                private_detail="Nama pada kartu adalah data demo.",
                status="open",
                owner_id=student.id
            ),
            Report(
                title="Tumbler biru",
                kind="found",
                category="Botol minum",
                color="Biru",
                location="Ruang kelas",
                occurred_at="2026-10-12T11:00",
                description="Tumbler tertinggal di ruang kelas.",
                private_detail="Ada stiker kecil berbentuk bintang di bagian bawah.",
                status="returned",
                owner_id=student.id
            )
        ])

    db.session.commit()
