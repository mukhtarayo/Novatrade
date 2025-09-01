from datetime import datetime, timezone, timedelta
import os
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_from_directory, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from .. import db
from ..models import User, Investment, Transaction, Complaint

core_bp = Blueprint("core", __name__)

def _accrue_user_investments(user_id: int) -> None:
    auto = (current_app.config.get("AUTO_PROFIT_ACCRUAL") in ("1", 1, True, "true", "True"))
    if not auto:
        return
    items = Investment.query.filter_by(user_id=user_id, is_active=True).all()
    if not items:
        return

    now = datetime.now(timezone.utc)
    changed = False
    for inv in items:
        if not inv.started_at or not inv.days or inv.days <= 0:
            continue
        if inv.last_accrual_at is None:
            inv.last_accrual_at = inv.started_at

        days_passed = (now.date() - inv.last_accrual_at.date()).days
        if days_passed <= 0:
            # nothing to do today
            continue

        # Move last_accrual_at forward one day at a time until today or plan end
        for _ in range(days_passed):
            days_since_start = (inv.last_accrual_at.date() - inv.started_at.date()).days
            if days_since_start >= inv.days:
                inv.is_active = False
                break
            inv.last_accrual_at = inv.last_accrual_at + timedelta(days=1)
            changed = True

        total_days_done = (inv.last_accrual_at.date() - inv.started_at.date()).days
        if total_days_done >= inv.days:
            inv.is_active = False

    if changed:
        db.session.commit()

@core_bp.route("/")
def index():
    return render_template("index.html")

@core_bp.route("/faqs")
def faqs():
    return render_template("faqs.html")

@core_bp.route("/help")
def help_page():
    return render_template("help.html")

@core_bp.route("/terms")
def terms():
    return render_template("terms.html")

@core_bp.route("/healthz")
def healthz():
    return "OK", 200

@core_bp.route("/markets")
def markets():
    return render_template("markets.html")

@core_bp.route("/dashboard")
@login_required
def dashboard():
    _accrue_user_investments(current_user.id)
    txs = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.created_at.desc()).limit(10).all()
    return render_template("dashboard.html", txs=txs)

@core_bp.route("/investments")
@login_required
def investments():
    _accrue_user_investments(current_user.id)
    items = Investment.query.filter_by(user_id=current_user.id).order_by(Investment.started_at.desc()).all()
    return render_template("investments.html", items=items)

@core_bp.route("/kyc/submit", methods=["POST"])
@login_required
def kyc_submit():
    kyc_type = request.form.get("id_type") or request.form.get("kyc_type")
    kyc_number = request.form.get("id_number") or request.form.get("kyc_number")
    f = request.files.get("id_image")
    current_user.kyc_id_type = kyc_type
    current_user.kyc_id_number = kyc_number

    if f and f.filename:
        safe = secure_filename(f.filename)
        upload_dir = current_app.config["UPLOADS_DIR"]
        rel_dir = os.path.join(upload_dir, f"user_{current_user.id}", "kyc")
        os.makedirs(rel_dir, exist_ok=True)
        path = os.path.join(rel_dir, safe)
        f.save(path)
        current_user.kyc_file = path

    current_user.kyc_level = "PENDING"
    db.session.commit()
    flash("KYC submitted successfully. We'll notify you after review.", "success")
    return redirect(url_for("core.dashboard"))

@core_bp.route("/uploads/<path:filename>")
@login_required
def uploads(filename):
    base = current_app.config["UPLOADS_DIR"]
    return send_from_directory(base, filename)

@core_bp.route("/deposit")
@login_required
def deposit():
    if current_user.kyc_level != "APPROVED":
        flash("Complete KYC and wait for approval to view deposit addresses.", "warning")
        return redirect(url_for("core.dashboard"))
    # ensure addresses
    if not current_user.deposit_address:
        current_user.deposit_address = os.getenv("DEFAULT_DEPOSIT_ADDRESS_BTC")
    if not current_user.deposit_address_eth:
        current_user.deposit_address_eth = os.getenv("DEFAULT_DEPOSIT_ADDRESS_ETH")
    if not current_user.deposit_address_usdt:
        current_user.deposit_address_usdt = os.getenv("DEFAULT_DEPOSIT_ADDRESS_USDT")
    db.session.commit()
    flash("Deposit addresses are ready on your dashboard.", "info")
    return redirect(url_for("core.dashboard"))

@core_bp.route("/withdraw", methods=["POST"])
@login_required
def withdraw():
    if current_user.is_suspended:
        flash("Account suspended. Contact support.", "danger")
        return redirect(url_for("core.dashboard"))

    if str(current_app.config.get("WITHDRAWALS_BLOCKED", "0")) in ("1", "true", "True"):
        flash("Withdrawals are temporarily blocked. Try later.", "warning")
        return redirect(url_for("core.dashboard"))

    asset = (request.form.get("asset") or "").upper()
    amount = request.form.get("amount")
    address = request.form.get("address")
    note = request.form.get("note")

    try:
        amt = float(amount)
    except Exception:
        flash("Invalid amount.", "danger")
        return redirect(url_for("core.dashboard"))
    if amt <= 0:
        flash("Amount must be > 0.", "danger")
        return redirect(url_for("core.dashboard"))
    if asset not in ("BTC", "ETH", "USDT"):
        flash("Invalid asset.", "danger")
        return redirect(url_for("core.dashboard"))

    t = Transaction(user_id=current_user.id, asset=asset, tx_type="WITHDRAW", status="PENDING", amount=amt, address=address, note=note)
    db.session.add(t)
    db.session.commit()
    flash("Withdrawal submitted. Admin will review shortly.", "success")
    return redirect(url_for("core.dashboard"))

@core_bp.route("/complaints")
@login_required
def complaints():
    items = Complaint.query.filter_by(user_id=current_user.id).order_by(Complaint.created_at.desc()).all()
    return render_template("complaints.html", items=items)

@core_bp.route("/support/complaint", methods=["POST"])
@login_required
def support_complaint():
    subject = request.form.get("subject")
    message = request.form.get("message")
    if not subject or not message:
        flash("Fill subject and message.", "danger")
        return redirect(url_for("core.complaints"))
    c = Complaint(user_id=current_user.id, subject=subject, message=message, status="OPEN")
    db.session.add(c)
    db.session.commit()
    flash("Complaint submitted.", "success")
    return redirect(url_for("core.complaints"))
