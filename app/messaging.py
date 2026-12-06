from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, abort, flash, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Conversation, Message, Report
from app.utils import to_wib

messaging_bp = Blueprint("messaging", __name__, url_prefix="/messages")

def participant(conversation):
    return current_user.id in (conversation.user_one_id, conversation.user_two_id)

@messaging_bp.get("/")
@login_required
def inbox():
    conversations = Conversation.query.filter(db.or_(Conversation.user_one_id == current_user.id, Conversation.user_two_id == current_user.id)).order_by(Conversation.last_message_at.desc()).all()
    unread = {c.id: Message.query.filter(Message.conversation_id == c.id, Message.sender_id != current_user.id, Message.read_at.is_(None)).count() for c in conversations}
    return render_template("messages.html", conversations=conversations, unread=unread, active=None, messages=[])

@messaging_bp.route("/start/<int:report_id>", methods=["GET", "POST"])
@login_required
def start(report_id):
    if current_user.role != "student":
        abort(403)
    if not current_user.verified:
        flash("Akun harus terverifikasi untuk memulai percakapan.", "error")
        return redirect(url_for("reports.detail", report_id=report_id))
    report = db.get_or_404(Report, report_id)
    if report.owner_id == current_user.id:
        flash("Ini laporan milikmu. Pengguna lain dapat menghubungimu dari halaman ini.", "info")
        return redirect(url_for("reports.detail", report_id=report.id))
    a, b = sorted((current_user.id, report.owner_id))
    conversation = Conversation.query.filter_by(report_id=report.id, user_one_id=a, user_two_id=b).first()
    if not conversation:
        conversation = Conversation(report_id=report.id, user_one_id=a, user_two_id=b)
        db.session.add(conversation); db.session.commit()
    return redirect(url_for("messaging.chat", conversation_id=conversation.id))

@messaging_bp.get("/<int:conversation_id>")
@login_required
def chat(conversation_id):
    conversation = db.get_or_404(Conversation, conversation_id)
    if not participant(conversation): abort(403)
    Message.query.filter_by(conversation_id=conversation.id).filter(Message.sender_id != current_user.id, Message.read_at.is_(None)).update({Message.read_at: datetime.utcnow()}, synchronize_session=False)
    db.session.commit()
    conversations = Conversation.query.filter(db.or_(Conversation.user_one_id == current_user.id, Conversation.user_two_id == current_user.id)).order_by(Conversation.last_message_at.desc()).all()
    unread = {c.id: Message.query.filter(Message.conversation_id == c.id, Message.sender_id != current_user.id, Message.read_at.is_(None)).count() for c in conversations}
    return render_template("messages.html", conversations=conversations, unread=unread, active=conversation, messages=conversation.messages)

@messaging_bp.post("/<int:conversation_id>/send")
@login_required
def send(conversation_id):
    conversation = db.get_or_404(Conversation, conversation_id)
    if not participant(conversation):
        abort(403)
    
    body = ""
    if request.is_json:
        body = (request.json.get("body") or "").strip()
    elif request.form:
        body = (request.form.get("body") or "").strip()

    is_ajax = (
        request.is_json
        or request.headers.get("X-Requested-With") == "fetch"
        or "application/json" in request.headers.get("Accept", "")
    )

    if not body or len(body) > 2000:
        error_msg = "Pesan wajib diisi dan maksimal 2000 karakter."
        if is_ajax:
            return jsonify({"error": error_msg}), 400
        flash(error_msg, "error")
        return redirect(url_for("messaging.chat", conversation_id=conversation.id) + "#latest")

    msg = Message(conversation_id=conversation.id, sender_id=current_user.id, body=body)
    conversation.last_message_at = datetime.utcnow()
    db.session.add(msg)
    db.session.commit()

    if is_ajax:
        return jsonify({
            "success": True,
            "message": {
                "id": msg.id,
                "sender_id": msg.sender_id,
                "body": msg.body,
                "time": to_wib(msg.created_at, "%H:%M")
            }
        })

    return redirect(url_for("messaging.chat", conversation_id=conversation.id) + "#latest")

@messaging_bp.get("/<int:conversation_id>/updates")
@login_required
def updates(conversation_id):
    conversation = db.get_or_404(Conversation, conversation_id)
    if not participant(conversation):
        abort(403)
    after = request.args.get("after", type=int, default=0)
    rows = Message.query.filter_by(conversation_id=conversation.id).filter(Message.id > after).order_by(Message.id.asc()).limit(100).all()
    if rows:
        Message.query.filter_by(conversation_id=conversation.id).filter(
            Message.sender_id != current_user.id,
            Message.read_at.is_(None)
        ).update({Message.read_at: datetime.utcnow()}, synchronize_session=False)
        db.session.commit()
    return jsonify([{"id": m.id, "sender_id": m.sender_id, "body": m.body, "time": to_wib(m.created_at, "%H:%M")} for m in rows])
