from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from .. import db
from ..models import User, Investment, Transaction, Complaint

admin_bp = Blueprint("admin", __name__)

def _require_admin():
    if not current_user.is_authenticated or not current_user.is_admin:
        abort(403)

@admin_bp.before_request
def guard():
    # allow /admin to be linked even if it's just redirect
    pass

@admin_bp.route("/")
@login_required
def home():
    _require_admin()
    return redirect(url_for("admin.users"))

@admin_bp.route("/users")
@login_required
def users():
    _require_admin()
    items = User.query.order_by(User.id.desc()).all()
    return render_template("admin_users.html", items=items)

@admin_bp.route("/user/<int:uid>")
@login_required
def user_detail(uid):
    _require_admin()
    u = User.query.get_or_404(uid)
    txs = Transaction.query.filter_by(user_id=uid).order_by(Transaction.created_at.desc()).all()
    invs = Investment.query.filter_by(user_id=uid).order_by(Investment.started_at.desc()).all()
    comps = Complaint.query.filter_by(user_id=uid).order_by(Complaint.created_at.desc()).all()
    return render_template("admin_user_detail.html", u=u, txs=txs, invs=invs, comps=comps)

@admin_bp.route("/user/<int:uid>/suspend", methods=["POST"])
@login_required
def suspend(uid):
    _require_admin()
    u = User.query.get_or_404(uid)
    action = request.form.get("action", "toggle")
    if action == "suspend":
        u.is_suspended = True
    elif action == "unsuspend":
        u.is_suspended = False
    else:
        u.is_suspended = not u.is_suspended
    db.session.commit()
    flash("User suspension updated.", "success")
    return redirect(url_for("admin.user_detail", uid=uid))

@admin_bp.route("/user/<int:uid>/kyc", methods=["POST"])
@login_required
def set_kyc(uid):
    _require_admin()
    u = User.query.get_or_404(uid)
    level = request.form.get("kyc_level")
    if level not in ("APPROVED", "REJECTED", "PENDING"):
        flash("Invalid KYC level.", "danger")
        return redirect(url_for("admin.user_detail", uid=uid))
    u.kyc_level = level
    db.session.commit()
    flash("KYC updated.", "success")
    return redirect(url_for("admin.user_detail", uid=uid))

@admin_bp.route("/credit", methods=["POST"])
@login_required
def credit():
    _require_admin()
    uid = request.form.get("user_id")
    amount = request.form.get("amount")
    note = request.form.get("note")
    u = User.query.get_or_404(uid)
    try:
        amt = float(amount)
    except Exception:
        flash("Invalid amount", "danger")
        return redirect(url_for("admin.user_detail", uid=u.id))
    if amt <= 0:
        flash("Amount must be positive", "danger")
        return redirect(url_for("admin.user_detail", uid=u.id))
    u.balance_usd = (u.balance_usd or 0) + amt
    db.session.commit()
    flash("Balance credited.", "success")
    return redirect(url_for("admin.user_detail", uid=u.id))

@admin_bp.route("/withdrawals")
@login_required
def withdrawals():
    _require_admin()
    status = request.args.get("status", "PENDING").upper()
    items = Transaction.query.filter_by(tx_type="WITHDRAW", status=status).order_by(Transaction.created_at.desc()).all()
    return render_template("admin_withdrawals.html", items=items, status=status)

@admin_bp.route("/withdrawals/<int:txid>/approve", methods=["POST"])
@login_required
def withdrawals_approve(txid):
    _require_admin()
    t = Transaction.query.get_or_404(txid)
    if t.status != "PENDING":
        flash("Already processed.", "warning")
        return redirect(url_for("admin.withdrawals"))
    u = User.query.get_or_404(t.user_id)
    if float(u.balance_usd or 0) < float(t.amount or 0):
        t.status = "REJECTED"
        db.session.commit()
        flash("Insufficient balance; withdrawal rejected.", "danger")
        return redirect(url_for("admin.withdrawals"))
    u.balance_usd = float(u.balance_usd or 0) - float(t.amount or 0)
    t.status = "APPROVED"
    db.session.commit()
    flash("Withdrawal approved and balance deducted.", "success")
    return redirect(url_for("admin.withdrawals"))

@admin_bp.route("/withdrawals/<int:txid>/reject", methods=["POST"])
@login_required
def withdrawals_reject(txid):
    _require_admin()
    t = Transaction.query.get_or_404(txid)
    if t.status != "PENDING":
        flash("Already processed.", "warning")
        return redirect(url_for("admin.withdrawals"))
    t.status = "REJECTED"
    db.session.commit()
    flash("Withdrawal rejected.", "info")
    return redirect(url_for("admin.withdrawals"))

@admin_bp.route("/complaints")
@login_required
def complaints():
    _require_admin()
    status = request.args.get("status")
    q = Complaint.query
    if status:
        q = q.filter_by(status=status.upper())
    items = q.order_by(Complaint.created_at.desc()).all()
    return render_template("admin_complaints.html", items=items, status=status or "ALL")

@admin_bp.route("/complaints/<int:cid>/resolve", methods=["POST"])
@login_required
def complaints_resolve(cid):
    _require_admin()
    c = Complaint.query.get_or_404(cid)
    c.status = "RESOLVED"
    db.session.commit()
    flash("Complaint resolved.", "success")
    return redirect(url_for("admin.complaints"))

@admin_bp.route("/investment/start", methods=["POST"])
@login_required
def start_investment():
    _require_admin()
    uid = int(request.form.get("user_id"))
    principal = float(request.form.get("principal"))
    target = float(request.form.get("profit_total")) + float(principal)
    days = int(request.form.get("days"))
    inv = Investment(user_id=uid, principal_usd=principal, target_return_usd=target, days=days, is_active=True, started_at=datetime.utcnow(), last_accrual_at=datetime.utcnow())
    db.session.add(inv)
    db.session.commit()
    flash("Investment started for user.", "success")
    return redirect(url_for("admin.user_detail", uid=uid))

@admin_bp.route("/settle-due", methods=["POST"])
@login_required
def settle_due():
    _require_admin()
    # settle all investments that have reached their duration
    now = datetime.utcnow()
    due = Investment.query.filter(
        Investment.is_active.is_(True),
        Investment.started_at.isnot(None),
        Investment.days.isnot(None)
    ).all()
    settled = 0
    for inv in due:
        days_elapsed = (now.date() - inv.started_at.date()).days
        if days_elapsed >= inv.days:
            u = User.query.get(inv.user_id)
            if inv.completed_at:
                continue
            # credit final target amount
            u.balance_usd = float(u.balance_usd or 0) + float(inv.target_return_usd or 0)
            inv.is_active = False
            inv.completed_at = datetime.utcnow()
            settled += 1
    if settled:
        db.session.commit()
    flash(f"Settled {settled} matured investments.", "success")
    return redirect(url_for("admin.users"))
