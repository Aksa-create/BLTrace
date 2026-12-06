
from datetime import datetime
from flask_login import UserMixin
from app import db


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    nim = db.Column(db.String(40), unique=True, nullable=False)
    faculty = db.Column(db.String(120), nullable=False)
    program = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")
    verified = db.Column(db.Boolean, default=False, nullable=False)
    verification_status = db.Column(
        db.String(20),
        nullable=False,
        default="pending"
    )  # pending / verified / rejected

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    reports = db.relationship(
        "Report",
        backref="owner",
        lazy=True,
        cascade="all, delete-orphan"
    )


class Report(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(120), nullable=False)
    kind = db.Column(db.String(10), nullable=False)  # lost / found
    category = db.Column(db.String(60), nullable=False)
    color = db.Column(db.String(60), nullable=False)
    location = db.Column(db.String(120), nullable=False)
    occurred_at = db.Column(db.String(30), nullable=False)

    description = db.Column(db.Text, nullable=False)
    private_detail = db.Column(db.Text, nullable=True)

    # Legacy image storage (local filesystem)
    # Dipertahankan untuk kompatibilitas foto lama.
    image_filename = db.Column(
        db.String(255),
        nullable=True
    )

    # New image storage (PostgreSQL BYTEA)
    # Menyimpan data gambar langsung di database Neon.
    image_data = db.Column(
        db.LargeBinary,
        nullable=True
    )

    # MIME type gambar: image/jpeg, image/png, image/webp.
    image_mimetype = db.Column(
        db.String(50),
        nullable=True
    )

    storage_location = db.Column(
        db.String(160),
        nullable=True
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="open"
    )  # open / claimed / returned / closed

    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    claims = db.relationship(
        "Claim",
        backref="report",
        lazy=True,
        cascade="all, delete-orphan"
    )


class Claim(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    report_id = db.Column(
        db.Integer,
        db.ForeignKey("report.id"),
        nullable=False
    )

    claimant_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    proof = db.Column(db.Text, nullable=False)

    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending"
    )  # pending / approved / rejected / completed

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    reviewed_at = db.Column(db.DateTime, nullable=True)

    reviewer_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    claimant = db.relationship(
        "User",
        foreign_keys=[claimant_id],
        backref="claims_made"
    )

    reviewer = db.relationship(
        "User",
        foreign_keys=[reviewer_id]
    )


class Conversation(db.Model):
    __tablename__ = "conversation"

    id = db.Column(db.Integer, primary_key=True)

    report_id = db.Column(
        db.Integer,
        db.ForeignKey("report.id"),
        nullable=False,
        index=True
    )

    user_one_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    user_two_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    last_message_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    report = db.relationship(
        "Report",
        backref=db.backref("conversations", lazy=True)
    )

    user_one = db.relationship(
        "User",
        foreign_keys=[user_one_id]
    )

    user_two = db.relationship(
        "User",
        foreign_keys=[user_two_id]
    )

    messages = db.relationship(
        "Message",
        backref="conversation",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="Message.created_at"
    )


class Message(db.Model):
    __tablename__ = "message"

    id = db.Column(db.Integer, primary_key=True)

    conversation_id = db.Column(
        db.Integer,
        db.ForeignKey("conversation.id"),
        nullable=False,
        index=True
    )

    sender_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    body = db.Column(
        db.String(2000),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    read_at = db.Column(
        db.DateTime,
        nullable=True
    )

    sender = db.relationship(
        "User",
        foreign_keys=[sender_id]
    )
