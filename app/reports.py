from pathlib import Path
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, current_app
from flask_login import login_required, current_user
from sqlalchemy import or_
from app import db
from app.models import Report, Claim, Conversation
from app.constants import CATEGORIES
from app.utils import validate_and_save_photo, remove_photo

reports_bp = Blueprint("reports", __name__)


def photo_url(report):
    if report.image_filename:
        path = Path(current_app.config["ITEM_UPLOAD_FOLDER"]) / report.image_filename
        if path.is_file():
            return url_for("static", filename=f"uploads/items/{report.image_filename}")
    return None


@reports_bp.app_context_processor
def inject_photo_helper():
    return {"report_photo_url": photo_url}


@reports_bp.route("/")
def index():
    total_lost = Report.query.filter_by(kind="lost", status="open").count()
    total_found = Report.query.filter_by(kind="found", status="open").count()
    total_returned = Report.query.filter_by(status="returned").count()
    query = Report.query
    q = request.args.get("q", "").strip()[:120]
    kind = request.args.get("kind", "")
    category = request.args.get("category", "")
    status = request.args.get("status", "open")
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Report.title.ilike(like), Report.description.ilike(like), Report.location.ilike(like)))
    if kind in ("lost", "found"):
        query = query.filter_by(kind=kind)
    if category in CATEGORIES:
        query = query.filter_by(category=category)
    if status in ("open", "claimed", "returned", "closed"):
        query = query.filter_by(status=status)
    reports = query.order_by(Report.created_at.desc()).all()
    return render_template("index.html", reports=reports, categories=CATEGORIES, q=q, kind=kind, category=category,
                           status=status, total_lost=total_lost, total_found=total_found, total_returned=total_returned)


@reports_bp.route("/reports/new", methods=["GET", "POST"])
@login_required
def create():
    if request.method == "POST":
        data = report_form_data()
        if data:
            filename, error = validate_and_save_photo(request.files.get("photo"), current_app.config["ITEM_UPLOAD_FOLDER"])
            if error:
                flash(error, "error")
            else:
                data["image_filename"] = filename
                report = Report(**data, owner_id=current_user.id)
                db.session.add(report)
                db.session.commit()
                flash("Laporan berhasil dibuat.", "success")
                return redirect(url_for("reports.detail", report_id=report.id))
    return render_template("report_form.html", report=None, categories=CATEGORIES)


@reports_bp.route("/reports/<int:report_id>")
def detail(report_id):
    report = db.get_or_404(Report, report_id)
    matching = []
    if report.status == "open":
        other_kind = "found" if report.kind == "lost" else "lost"
        candidates = Report.query.filter_by(kind=other_kind, status="open").filter(Report.id != report.id).all()
        for candidate in candidates:
            score = 0
            if candidate.category == report.category: score += 2
            if candidate.color.lower() == report.color.lower(): score += 1
            if candidate.location.lower() == report.location.lower(): score += 2
            if score >= 2: matching.append((candidate, score))
        matching.sort(key=lambda item: item[1], reverse=True)
    my_claim = None
    existing_conversation = None
    if current_user.is_authenticated:
        my_claim = Claim.query.filter_by(report_id=report.id, claimant_id=current_user.id).order_by(Claim.created_at.desc()).first()
        if current_user.id != report.owner_id:
            a, b = sorted((current_user.id, report.owner_id))
            existing_conversation = Conversation.query.filter_by(
                report_id=report.id, user_one_id=a, user_two_id=b
            ).first()
    return render_template("detail.html", report=report, matching=matching[:3], my_claim=my_claim, existing_conversation=existing_conversation)


@reports_bp.route("/reports/<int:report_id>/edit", methods=["GET", "POST"])
@login_required
def edit(report_id):
    report = db.get_or_404(Report, report_id)
    if current_user.id != report.owner_id and current_user.role != "admin": abort(403)
    if report.status == "returned":
        flash("Laporan yang sudah dikembalikan tidak bisa diedit.", "error")
        return redirect(url_for("reports.detail", report_id=report.id))
    if request.method == "POST":
        data = report_form_data()
        if data:
            new_filename, error = validate_and_save_photo(request.files.get("photo"), current_app.config["ITEM_UPLOAD_FOLDER"])
            if error:
                flash(error, "error")
            else:
                for key, value in data.items(): setattr(report, key, value)
                if new_filename:  # an omitted photo keeps the existing image
                    old_filename = report.image_filename
                    report.image_filename = new_filename
                    db.session.commit()
                    if old_filename and old_filename != new_filename:
                        remove_photo(old_filename, current_app.config["ITEM_UPLOAD_FOLDER"])
                else:
                    db.session.commit()
                flash("Laporan berhasil diperbarui.", "success")
                return redirect(url_for("reports.detail", report_id=report.id))
    return render_template("report_form.html", report=report, categories=CATEGORIES)


@reports_bp.route("/reports/<int:report_id>/delete", methods=["POST"])
@login_required
def delete(report_id):
    report = db.get_or_404(Report, report_id)
    if current_user.id != report.owner_id and current_user.role != "admin": abort(403)
    if report.status == "returned":
        flash("Laporan barang yang sudah dikembalikan tidak bisa dihapus.", "error")
    else:
        filename = report.image_filename
        db.session.delete(report)
        db.session.commit()
        if filename: remove_photo(filename, current_app.config["ITEM_UPLOAD_FOLDER"])
        flash("Laporan berhasil dihapus.", "success")
    return redirect(url_for("reports.index"))


@reports_bp.route("/reports/<int:report_id>/claim", methods=["POST"])
@login_required
def claim(report_id):
    report = db.get_or_404(Report, report_id)
    if report.kind != "found":
        flash("Klaim hanya dapat diajukan pada laporan barang temuan.", "error")
        return redirect(url_for("reports.detail", report_id=report.id))
    if report.status != "open":
        flash("Laporan ini tidak sedang menerima klaim.", "error")
        return redirect(url_for("reports.detail", report_id=report.id))
    if report.owner_id == current_user.id:
        flash("Kamu tidak bisa mengklaim laporan milik sendiri.", "error")
        return redirect(url_for("reports.detail", report_id=report.id))
    proof = request.form.get("proof", "").strip()
    if len(proof) < 10:
        flash("Jelaskan bukti kepemilikan dengan minimal 10 karakter.", "error")
    elif Claim.query.filter_by(report_id=report.id, claimant_id=current_user.id, status="pending").first():
        flash("Klaim kamu masih menunggu pemeriksaan.", "info")
    else:
        db.session.add(Claim(report_id=report.id, claimant_id=current_user.id, proof=proof[:2000]))
        report.status = "claimed"
        db.session.commit()
        flash("Klaim dikirim. Admin akan memeriksa bukti yang kamu berikan.", "success")
    return redirect(url_for("reports.detail", report_id=report.id))


def report_form_data():
    fields = {key: request.form.get(key, "").strip() for key in ["title", "kind", "category", "color", "location", "occurred_at", "description", "private_detail", "storage_location"]}
    required = [fields[k] for k in ["title", "kind", "category", "color", "location", "occurred_at", "description"]]
    if not all(required):
        flash("Lengkapi semua kolom wajib.", "error")
        return None
    if fields["kind"] not in ("lost", "found") or fields["category"] not in CATEGORIES:
        flash("Jenis atau kategori laporan tidak valid.", "error")
        return None
    if len(fields["title"]) > 120 or len(fields["description"]) > 2000 or len(fields["private_detail"]) > 2000 or len(fields["storage_location"]) > 160:
        flash("Nama barang maksimal 120 karakter; deskripsi maksimal 2000 karakter.", "error")
        return None
    if fields["kind"] == "lost":
        fields["storage_location"] = None
    return fields
