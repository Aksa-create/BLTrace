from datetime import datetime
from flask import Blueprint, render_template, abort, redirect, url_for, flash
from flask_login import login_required, current_user
from app import db
from app.models import Report, Claim, User

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

def admin_only():
    if not current_user.is_authenticated or current_user.role != "admin":
        abort(403)

@admin_bp.route("/")
@login_required
def dashboard():
    admin_only()
    reports = Report.query.order_by(Report.created_at.desc()).all()
    claims = Claim.query.order_by(Claim.created_at.desc()).all()
    students = User.query.filter_by(role="student").order_by(User.created_at.desc()).all()
    stats = {"reports": Report.query.count(), "pending": Claim.query.filter_by(status="pending").count(),
             "returned": Report.query.filter_by(status="returned").count(), "users": User.query.count(),
             "pending_verification": User.query.filter_by(role="student", verification_status="pending").count()}
    return render_template("admin.html", reports=reports, claims=claims, students=students, stats=stats)

@admin_bp.route("/users/<int:user_id>/<action>", methods=["POST"])
@login_required
def review_user(user_id, action):
    admin_only()
    if action not in ("verify", "reject"):
        abort(400)
    user = db.get_or_404(User, user_id)
    if user.role != "student":
        abort(400)
    if action == "verify":
        user.verified = True
        user.verification_status = "verified"
        flash(f"Akun {user.full_name} berhasil diverifikasi.", "success")
    else:
        user.verified = False
        user.verification_status = "rejected"
        flash(f"Verifikasi akun {user.full_name} ditolak. Akun tetap tersimpan dan dapat ditinjau ulang.", "info")
    db.session.commit()
    return redirect(url_for("admin.dashboard") + "#verifikasi-akun")

@admin_bp.route("/claims/<int:claim_id>/<action>", methods=["POST"])
@login_required
def review_claim(claim_id, action):
    admin_only()
    claim = db.get_or_404(Claim, claim_id)
    if claim.status != "pending":
        flash("Klaim ini sudah diproses.", "info")
    elif action not in ("approve", "reject"):
        abort(400)
    else:
        claim.status = "approved" if action == "approve" else "rejected"
        claim.reviewed_at = datetime.utcnow()
        claim.reviewer_id = current_user.id
        if action == "reject": claim.report.status = "open"
        db.session.commit()
        flash("Klaim disetujui. Atur serah terima setelah barang diperiksa." if action == "approve" else "Klaim ditolak; laporan dibuka kembali.", "success")
    return redirect(url_for("admin.dashboard"))

@admin_bp.route("/reports/<int:report_id>/returned", methods=["POST"])
@login_required
def mark_returned(report_id):
    admin_only()
    report = db.get_or_404(Report, report_id)
    approved_claim = Claim.query.filter_by(report_id=report.id, status="approved").first()
    if not approved_claim:
        flash("Setujui klaim yang valid terlebih dahulu sebelum menandai barang dikembalikan.", "error")
    else:
        report.status = "returned"
        approved_claim.status = "completed"
        approved_claim.reviewed_at = datetime.utcnow()
        db.session.commit()
        flash("Serah terima dicatat. Status barang menjadi sudah dikembalikan.", "success")
    return redirect(url_for("admin.dashboard"))
