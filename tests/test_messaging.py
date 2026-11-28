import pytest
from app import create_app, db
from app.models import User, Report, Conversation, Message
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

        user_a = User(
            full_name="Mahasiswa A (Pemilik)",
            nim="NIM001",
            faculty="FTI",
            program="Teknik Informatika (S1)",
            email="usera@test.local",
            password_hash=generate_password_hash("Password123!"),
            role="student",
            verified=True,
            verification_status="verified",
        )
        user_b = User(
            full_name="Mahasiswa B (Penemu)",
            nim="NIM002",
            faculty="FEB",
            program="Manajemen (S1)",
            email="userb@test.local",
            password_hash=generate_password_hash("Password123!"),
            role="student",
            verified=True,
            verification_status="verified",
        )
        user_c = User(
            full_name="Mahasiswa C (Pihak Luar)",
            nim="NIM003",
            faculty="FTCB",
            program="Bioteknologi (S1)",
            email="userc@test.local",
            password_hash=generate_password_hash("Password123!"),
            role="student",
            verified=True,
            verification_status="verified",
        )
        db.session.add_all([user_a, user_b, user_c])
        db.session.commit()

        # User A makes a lost report
        lost_report = Report(
            title="Kunci Motor Honda",
            kind="lost",
            category="Kunci",
            color="Hitam-Merah",
            location="Parkiran Gedung B",
            occurred_at="2026-10-17 09:00",
            description="Kunci motor ada gantungan gantungan kunci merah.",
            status="open",
            owner_id=user_a.id,
        )
        # User B makes a found report
        found_report = Report(
            title="Jaket Parasut",
            kind="found",
            category="Pakaian",
            color="Navy",
            location="Perpustakaan Lt 2",
            occurred_at="2026-10-17 11:30",
            description="Ditemukan di kursi dekat jendela.",
            status="open",
            owner_id=user_b.id,
        )
        db.session.add_all([lost_report, found_report])
        db.session.commit()

    yield application

    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, user_id):
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True


def test_full_chat_workflow_from_detail_page(client, app):
    # 1. User A is owner of lost report (id=1). User A views own report.
    login(client, 1)
    res_a = client.get("/reports/1")
    assert res_a.status_code == 200
    html_a = res_a.get_data(as_text=True)
    # Owner must NOT see the button to message themselves
    assert "Hubungi Pemilik Barang" not in html_a
    assert "Laporan Milik Anda" in html_a

    # 2. User B opens report 1 (lost item reported by User A)
    login(client, 2)
    res_b = client.get("/reports/1")
    assert res_b.status_code == 200
    html_b = res_b.get_data(as_text=True)
    # User B must see "Hubungi Pemilik Barang"
    assert "Hubungi Pemilik Barang" in html_b
    assert "Mahasiswa A (Pemilik)" in html_b

    # 3. User B clicks "Hubungi Pemilik Barang"
    res_start = client.get("/messages/start/1", follow_redirects=True)
    assert res_start.status_code == 200
    start_html = res_start.get_data(as_text=True)
    assert "Mahasiswa A (Pemilik)" in start_html
    assert "Kunci Motor Honda" in start_html

    with app.app_context():
        conv = Conversation.query.filter_by(report_id=1).first()
        assert conv is not None
        assert conv.report_id == 1
        assert sorted([conv.user_one_id, conv.user_two_id]) == [1, 2]
        conv_id = conv.id

    # 4. User B sends message to User A
    res_msg1 = client.post(
        f"/messages/{conv_id}/send",
        data={"body": "Halo kak, saya menemukan kunci motor di parkiran."},
        headers={"X-Requested-With": "fetch"},
    )
    assert res_msg1.status_code == 200
    json_data1 = res_msg1.get_json()
    assert json_data1["success"] is True
    assert json_data1["message"]["body"] == "Halo kak, saya menemukan kunci motor di parkiran."

    with app.app_context():
        msg_in_db = Message.query.filter_by(conversation_id=conv_id).first()
        assert msg_in_db is not None
        assert msg_in_db.sender_id == 2
        assert msg_in_db.body == "Halo kak, saya menemukan kunci motor di parkiran."

    # 5. User A logs in, opens Messages menu (/messages/)
    login(client, 1)
    res_inbox_a = client.get("/messages/")
    assert res_inbox_a.status_code == 200
    inbox_html_a = res_inbox_a.get_data(as_text=True)
    # Check conversation listing requirements: interlocutor, report title, last message, time
    assert "Mahasiswa B (Penemu)" in inbox_html_a
    assert "Kunci Motor Honda" in inbox_html_a
    assert "Halo kak, saya menemukan kunci motor" in inbox_html_a

    # User A opens the chat and replies
    res_chat_a = client.get(f"/messages/{conv_id}")
    assert res_chat_a.status_code == 200
    chat_html_a = res_chat_a.get_data(as_text=True)
    assert "Halo kak, saya menemukan kunci motor di parkiran." in chat_html_a

    res_reply = client.post(
        f"/messages/{conv_id}/send",
        data={"body": "Wah terima kasih banyak! Kapan bisa saya ambil?"},
        follow_redirects=True,
    )
    assert res_reply.status_code == 200
    assert "Wah terima kasih banyak!" in res_reply.get_data(as_text=True)

    with app.app_context():
        all_msgs = Message.query.filter_by(conversation_id=conv_id).order_by(Message.id).all()
        assert len(all_msgs) == 2
        assert all_msgs[0].sender_id == 2
        assert all_msgs[1].sender_id == 1

    # 6. Both users clicking contact again does NOT create duplicate conversation
    login(client, 2)
    res_start_again = client.get("/messages/start/1", follow_redirects=False)
    assert res_start_again.status_code == 302
    assert res_start_again.headers["Location"].endswith(f"/messages/{conv_id}")

    with app.app_context():
        assert Conversation.query.filter_by(report_id=1).count() == 1

    # Also detail page now links directly to the existing conversation
    res_detail_b = client.get("/reports/1")
    assert f"/messages/{conv_id}" in res_detail_b.get_data(as_text=True)


def test_found_report_shows_contact_finder_button(client):
    # Report 2 is a "found" item reported by User B (id=2).
    # User A (id=1) views report 2.
    login(client, 1)
    res = client.get("/reports/2")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    # Should display "Hubungi Penemu Barang"
    assert "Hubungi Penemu Barang" in html
    assert "Hubungi Pemilik Barang" not in html


def test_cannot_chat_with_self(client, app):
    # User A owns report 1. Trying to hit /messages/start/1 as User A:
    login(client, 1)
    res = client.get("/messages/start/1", follow_redirects=True)
    assert res.status_code == 200
    assert "Ini laporan milikmu" in res.get_data(as_text=True)

    with app.app_context():
        # No conversation created
        assert Conversation.query.filter_by(report_id=1).count() == 0


def test_unauthorized_user_cannot_access_chat(client, app):
    # Create conversation between User A and User B
    with app.app_context():
        conv = Conversation(report_id=1, user_one_id=1, user_two_id=2)
        db.session.add(conv)
        db.session.commit()
        conv_id = conv.id

    # User C (id=3) tries to view chat
    login(client, 3)
    res_view = client.get(f"/messages/{conv_id}")
    assert res_view.status_code == 403

    # User C tries to send message
    res_send = client.post(f"/messages/{conv_id}/send", data={"body": "Penyusup!"})
    assert res_send.status_code == 403

    # User C tries to fetch updates
    res_upd = client.get(f"/messages/{conv_id}/updates")
    assert res_upd.status_code == 403


def test_message_validation(client, app):
    with app.app_context():
        conv = Conversation(report_id=1, user_one_id=1, user_two_id=2)
        db.session.add(conv)
        db.session.commit()
        conv_id = conv.id

    login(client, 1)

    # Empty message
    res_empty = client.post(
        f"/messages/{conv_id}/send",
        data={"body": "   "},
        headers={"X-Requested-With": "fetch"},
    )
    assert res_empty.status_code == 400
    assert "Pesan wajib diisi" in res_empty.get_json()["error"]

    # Message exceeding 2000 chars
    res_long = client.post(
        f"/messages/{conv_id}/send",
        data={"body": "a" * 2001},
        headers={"X-Requested-With": "fetch"},
    )
    assert res_long.status_code == 400
    assert "Pesan wajib diisi dan maksimal 2000 karakter." in res_long.get_json()["error"]


def test_updates_endpoint_returns_new_messages_and_marks_read(client, app):
    with app.app_context():
        conv = Conversation(report_id=1, user_one_id=1, user_two_id=2)
        db.session.add(conv)
        db.session.commit()
        conv_id = conv.id

        m1 = Message(conversation_id=conv_id, sender_id=2, body="Pesan pertama")
        db.session.add(m1)
        db.session.commit()
        m1_id = m1.id

    # User 1 polls updates
    login(client, 1)
    res = client.get(f"/messages/{conv_id}/updates?after=0")
    assert res.status_code == 200
    data = res.get_json()
    assert len(data) == 1
    assert data[0]["id"] == m1_id
    assert data[0]["body"] == "Pesan pertama"

    with app.app_context():
        read_msg = db.session.get(Message, m1_id)
        assert read_msg.read_at is not None

    # Polling again with after=m1_id should return empty list
    res2 = client.get(f"/messages/{conv_id}/updates?after={m1_id}")
    assert res2.status_code == 200
    assert res2.get_json() == []


def test_inbox_empty_state_has_explore_link(client):
    # User C has no conversations
    login(client, 3)
    res = client.get("/messages/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "Belum ada percakapan" in html
    assert "Jelajahi Laporan" in html
