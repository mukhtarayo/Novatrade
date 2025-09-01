import os
from datetime import datetime
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from werkzeug.security import generate_password_hash

db = SQLAlchemy()
login_manager = LoginManager()

def _default_config(app: Flask):
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///novatrade.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["WITHDRAWALS_BLOCKED"] = os.getenv("WITHDRAWALS_BLOCKED", "0")
    app.config["AUTO_PROFIT_ACCRUAL"] = os.getenv("AUTO_PROFIT_ACCRUAL", "1")
    app.config["UPLOADS_DIR"] = os.getenv("UPLOADS_DIR", "uploads")
    app.config["APP_NAME"] = os.getenv("APP_NAME", "NovaTrade")
    app.config["CURRENCY"] = os.getenv("CURRENCY", "USD")

def _ensure_dirs(app: Flask):
    up = app.config["UPLOADS_DIR"]
    if not os.path.isabs(up):
        up = os.path.join(os.getcwd(), up)
    os.makedirs(up, exist_ok=True)

def _seed_admin(app: Flask):
    from .models import User
    admin_email = os.getenv("ADMIN_EMAIL")
    admin_pass = os.getenv("ADMIN_PASSWORD")
    if not admin_email or not admin_pass:
        return
    existing = User.query.filter(User.email.ilike(admin_email)).first()
    if existing:
        return
    u = User(
        email=admin_email,
        password=generate_password_hash(admin_pass),
        is_admin=True,
        is_suspended=False,
        created_at=datetime.utcnow(),
    )
    db.session.add(u)
    db.session.commit()

def create_app():
    app = Flask(__name__, static_folder="static", static_url_path="/static", template_folder="templates")
    _default_config(app)
    _ensure_dirs(app)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"

    from .models import User
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Blueprints
    from .core.routes import core_bp
    from .auth.routes import auth_bp
    from .admin.routes import admin_bp
    app.register_blueprint(core_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    # Context processors
    @app.context_processor
    def inject_defaults():
        # ensure 'rates' is always present
        return dict(
            app_name=app.config.get("APP_NAME", "NovaTrade"),
            currency=app.config.get("CURRENCY", "USD"),
            rates={"crypto": {}, "metals": {}, "stocks": {}},
        )

    with app.app_context():
        db.create_all()
        _seed_admin(app)

    return app
