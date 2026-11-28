import io
import pytest
from app import create_app, db
from app.constants import FACULTY_PROGRAMS
from app.models import User, Report
from app.utils import validate_and_save_photo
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
        db.session.add(User(full_name="Test Admin", nim="ADMINTEST", faculty="FTI", program="Teknik Informatika (S1)",
                            email="admin@test.local", password_hash=generate_password_hash("Password123!"), role="admin"))
        db.session.commit()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def test_faculty_program_mapping_has_expected_counts():
    assert {key: len(value) for key, value in FACULTY_PROGRAMS.items()} == {
        "FTI": 5, "FEB": 8, "FTCB": 2, "FKDK": 3, "FISSIG": 2
    }


def test_registration_rejects_mismatched_faculty_program(client):
    response = client.post("/auth/register", data={
        "full_name": "Test Student", "nim": "12345", "faculty": "FTI",
        "program": "Manajemen (S1)", "email": "student@test.local", "password": "Password123!"
    }, follow_redirects=True)
    assert "Pilihan fakultas dan program studi tidak sesuai" in response.get_data(as_text=True)
    with client.application.app_context():
        assert User.query.filter_by(email="student@test.local").first() is None


def test_valid_png_signature_saves_with_random_name(tmp_path):
    # Minimal signature check is intentional; image decodability is outside this dependency-free prototype validator.
    payload = b"\x89PNG\r\n\x1a\n" + b"prototype-test"
    uploaded = type("Upload", (), {})()
    uploaded.filename = "my-photo.png"
    uploaded.mimetype = "image/png"
    uploaded.stream = io.BytesIO(payload)
    uploaded.seek = uploaded.stream.seek
    uploaded.tell = uploaded.stream.tell
    uploaded.read = uploaded.stream.read
    uploaded.save = lambda destination: open(destination, "wb").write(uploaded.stream.read())
    filename, error = validate_and_save_photo(uploaded, tmp_path)
    assert error is None
    assert filename and filename != "my-photo.png"
    assert (tmp_path / filename).exists()


def test_rejects_disallowed_extension(tmp_path):
    uploaded = type("Upload", (), {"filename": "bad.html", "mimetype": "text/html"})()
    filename, error = validate_and_save_photo(uploaded, tmp_path)
    assert filename is None
    assert "Format tidak didukung" in error


def test_admin_can_verify_and_reject_student_account(client, app):
    with app.app_context():
        student = User(full_name="Test Student", nim="STU100", faculty="FTI", program="Teknik Informatika (S1)",
                       email="student-verify@test.local", password_hash=generate_password_hash("Password123!"),
                       role="student", verified=False, verification_status="pending")
        db.session.add(student)
        db.session.commit()
        student_id = student.id

    with client.session_transaction() as session:
        session["_user_id"] = "1"
        session["_fresh"] = True

    response = client.post(f"/admin/users/{student_id}/verify", follow_redirects=False)
    assert response.status_code == 302
    with app.app_context():
        student = db.session.get(User, student_id)
        assert student.verified is True
        assert student.verification_status == "verified"

    response = client.post(f"/admin/users/{student_id}/reject", follow_redirects=False)
    assert response.status_code == 302
    with app.app_context():
        student = db.session.get(User, student_id)
        assert student.verified is False
        assert student.verification_status == "rejected"
