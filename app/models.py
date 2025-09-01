from datetime import datetime, timezone
from flask_login import UserMixin
from sqlalchemy.orm import relationship
from sqlalchemy import func
from . import db

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_suspended = db.Column(db.Boolean, default=False, nullable=False)
    balance_usd = db.Column(db.Numeric(18,2), default=0, nullable=False)

    # Profile
    username = db.Column(db.String(120))
    name = db.Column(db.String(120))

    # KYC
    kyc_level = db.Column(db.String(32))  # PENDING/APPROVED/REJECTED
    kyc_id_type = db.Column(db.String(64))
    kyc_id_number = db.Column(db.String(64))
    kyc_file = db.Column(db.String(512))

    # Wallets
    deposit_address = db.Column(db.String(255))         # BTC
    deposit_address_eth = db.Column(db.String(255))     # ETH
    deposit_address_usdt = db.Column(db.String(255))    # USDT

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    investments = relationship("Investment", backref="user", lazy=True)
    transactions = relationship("Transaction", backref="user", lazy=True)
    complaints = relationship("Complaint", backref="user", lazy=True)

class Investment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    principal_usd = db.Column(db.Numeric(18,2), nullable=False)
    target_return_usd = db.Column(db.Numeric(18,2), nullable=False)
    days = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_accrual_at = db.Column(db.DateTime)  # advances daily on visits
    completed_at = db.Column(db.DateTime)     # set when settled

    def percent_complete(self) -> float:
        if not self.started_at or not self.days or self.days <= 0:
            return 0.0
        days_done = (datetime.now(timezone.utc).date() - self.started_at.date()).days
        if days_done < 0:
            days_done = 0
        if days_done > self.days:
            days_done = self.days
        return round(100.0 * days_done / self.days, 2)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    asset = db.Column(db.String(16), nullable=False)  # BTC/ETH/USDT
    tx_type = db.Column(db.String(16), nullable=False)  # DEPOSIT/WITHDRAW
    status = db.Column(db.String(16), nullable=False, default="PENDING")
    amount = db.Column(db.Numeric(18,8), nullable=False)
    address = db.Column(db.String(255))
    note = db.Column(db.String(512))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class Complaint(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(16), default="OPEN", nullable=False)  # OPEN/RESOLVED
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
