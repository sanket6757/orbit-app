"""
app.py - Main entry point for Orbit — Team Project Hub
Initializes Flask app, extensions, and registers all blueprints.
"""

import os
import secrets
from flask import Flask
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from models import db, User

# ── Blueprint imports ──────────────────────────────────────────────────────────
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.projects import projects_bp
from routes.tasks import tasks_bp
from routes.users import users_bp
from routes.api import api_bp


csrf = CSRFProtect()


def load_secret_key(app):
    """Use SECRET_KEY if set, else a random key kept in the instance folder."""
    if os.environ.get('SECRET_KEY'):
        return os.environ['SECRET_KEY']
    os.makedirs(app.instance_path, exist_ok=True)
    path = os.path.join(app.instance_path, 'secret_key')
    try:
        with open(path, 'x') as f:
            f.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    with open(path) as f:
        return f.read()


def create_app(config=None):
    """Application factory: creates and configures the Flask app."""
    app = Flask(__name__)

    # ── Configuration ──────────────────────────────────────────────────────────
    app.config['SECRET_KEY'] = load_secret_key(app)
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['REMEMBER_COOKIE_SAMESITE'] = 'Lax'

    # SQLite database stored in instance folder
    basedir = os.path.abspath(os.path.dirname(__file__))
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
        'DATABASE_URL',
        'sqlite:///' + os.path.join(basedir, 'orbit.db')
    )
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config.update(config or {})

    # ── Initialize extensions ──────────────────────────────────────────────────
    db.init_app(app)
    csrf.init_app(app)

    # Flask-Login setup
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'warning'

    @login_manager.user_loader
    def load_user(user_id):
        """Tell Flask-Login how to reload a user from the session."""
        return User.query.get(int(user_id))

    # ── Register blueprints ────────────────────────────────────────────────────
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(api_bp, url_prefix='/api')
    # The JSON API accepts only application/json bodies, which other sites
    # cannot send without CORS permission.
    csrf.exempt(api_bp)

    # ── Create tables and seed default admin ───────────────────────────────────
    with app.app_context():
        db.create_all()
        seed_default_admin()

    return app


def seed_default_admin():
    """
    Creates the first admin account if no users exist.
    The password comes from ADMIN_PASSWORD, or is generated and printed once.
    """
    if User.query.count() == 0:
        password = os.environ.get('ADMIN_PASSWORD')
        generated = not password
        if generated:
            password = secrets.token_urlsafe(12)
        admin = User(username='admin', email='admin@taskmanager.com', role='admin')
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        if generated:
            print(f"Admin account created. Username: admin  Password: {password}", flush=True)


# ── Run the app ────────────────────────────────────────────────────────────────
app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG') == '1'
    app.run(host='0.0.0.0', port=port, debug=debug)
