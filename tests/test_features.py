
import io

import pytest

from app import create_app, db
from app.constants import FACULTY_PROGRAMS
from app.models import User, Report
from app.utils import validate_photo_upload
from werkzeug.security import generate_password_hash


class TestConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = False
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024


@pytest.fixture()
def app(tmp_path):
    class Config(TestConfig):
        ITEM_UPLOAD_FOLDER = str(tmp_path / "uploads")

    application = create_app(Config)
    application.config["ITEM_UPLOAD_FOLDER"] = str(tmp_path / "uploads")

    with application.app_context():
        db.drop_all()
        db.create_all()

        db.session.add(
            User(
                full_name="Test Admin",
                nim="ADMINTEST",
                faculty="FTI",
                program="Teknik Informatika (S1)",
                email="admin@test.local",
                password_hash=generate_password_hash("Password123!"),
                role="admin"
            )
        )

        db.session.commit()

    yield application

    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def test_faculty_program_mapping_has_expected_counts():
    assert {
        key: len(value)
        for key, value in FACULTY_PROGRAMS.items()
    } == {
        "FTI": 5,
        "FEB": 8,
        "FTCB": 2,
        "FKDK": 3,
        "FISSIG": 2
    }


def test_registration_rejects_mismatched_faculty_program(client):
    response = client.post(
        "/auth/register",
        data={
            "full_name": "Test Student",
            "nim": "12345",
            "faculty": "FTI",
            "program": "Manajemen (S1)",
            "email": "student@test.local",
            "password": "Password123!"
        },
        follow_redirects=True
    )

    assert "Pilihan fakultas dan program studi tidak sesuai" in response.get_data(
        as_text=True
    )

    with client.application.app_context():
        assert User.query.filter_by(
            email="student@test.local"
        ).first() is None


def test_valid_png_signature_returns_image_bytes():
    payload = b"\x89PNG\r\n\x1a\n" + b"prototype-test"

    uploaded = type("Upload", (), {})()
    uploaded.filename = "my-photo.png"
    uploaded.mimetype = "image/png"
    uploaded.stream = io.BytesIO(payload)
    uploaded.seek = uploaded.stream.seek
    uploaded.tell = uploaded.stream.tell
    uploaded.read = uploaded.stream.read

    image_data, mimetype, error = validate_photo_upload(uploaded)

    assert error is None
    assert image_data == payload
    assert mimetype == "image/png"


def test_rejects_disallowed_extension():
    uploaded = type(
        "Upload",
        (),
        {
            "filename": "bad.html",
            "mimetype": "text/html"
        }
    )()

    image_data, mimetype, error = validate_photo_upload(uploaded)

    assert image_data is None
    assert mimetype is None
    assert "Format tidak didukung" in error


def test_admin_can_verify_and_reject_student_account(client, app):
    with app.app_context():
        student = User(
            full_name="Test Student",
            nim="STU100",
            faculty="FTI",
            program="Teknik Informatika (S1)",
            email="student-verify@test.local",
            password_hash=generate_password_hash("Password123!"),
            role="student",
            verified=False,
            verification_status="pending"
        )

        db.session.add(student)
        db.session.commit()

        student_id = student.id

    with client.session_transaction() as session:
        session["_user_id"] = "1"
        session["_fresh"] = True

    response = client.post(
        f"/admin/users/{student_id}/verify",
        follow_redirects=False
    )

    assert response.status_code == 302

    with app.app_context():
        student = db.session.get(User, student_id)

        assert student.verified is True
        assert student.verification_status == "verified"

    response = client.post(
        f"/admin/users/{student_id}/reject",
        follow_redirects=False
    )

    assert response.status_code == 302

    with app.app_context():
        student = db.session.get(User, student_id)

        assert student.verified is False
        assert student.verification_status == "rejected"


def _login_as(client, user_id):
    with client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True


def test_student_can_create_report_with_photo(client, app):
    with app.app_context():
        student = User(
            full_name="Verified Student",
            nim="STU-UP1",
            faculty="FTI",
            program="Teknik Informatika (S1)",
            email="upload@test.local",
            password_hash=generate_password_hash("Password123!"),
            role="student",
            verified=True,
            verification_status="verified"
        )

        db.session.add(student)
        db.session.commit()

        student_id = student.id

    _login_as(client, student_id)

    png = b"\x89PNG\r\n\x1a\n" + b"valid-test-image"

    response = client.post(
        "/reports/new",
        data={
            "title": "Tas biru",
            "kind": "found",
            "category": "Tas",
            "color": "Biru",
            "location": "Perpustakaan",
            "occurred_at": "2026-12-06T10:30",
            "description": "Tas ditemukan di meja.",
            "private_detail": "Ada gantungan khusus.",
            "storage_location": "Pos satpam",
            "photo": (
                io.BytesIO(png),
                "tas.png",
                "image/png"
            ),
            "csrf_token": ""
        },
        content_type="multipart/form-data",
        follow_redirects=False
    )

    assert response.status_code == 302

    with app.app_context():
        report = Report.query.filter_by(
            title="Tas biru"
        ).first()

        assert report is not None
        assert report.image_data == png
        assert report.image_mimetype == "image/png"
        assert report.image_filename is None

        report_id = report.id

    # Test image retrieval from the database endpoint.
    photo_response = client.get(
        f"/reports/{report_id}/photo"
    )

    assert photo_response.status_code == 200
    assert photo_response.data == png
    assert photo_response.mimetype == "image/png"


def test_admin_cannot_open_student_create_report_route(client):
    _login_as(client, 1)

    response = client.get("/reports/new")

    assert response.status_code == 403


def test_utc_datetime_is_formatted_as_wib():
    from datetime import datetime
    from app.utils import to_wib

    assert to_wib(
        datetime(2026, 12, 6, 9, 0),
        "%Y-%m-%d %H:%M"
    ) == "2026-12-06 16:00"
