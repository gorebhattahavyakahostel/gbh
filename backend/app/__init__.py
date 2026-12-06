import os
from flask import Flask, jsonify
from flask_cors import CORS
from app.config import Config
from app.extensions import mongo
from app.common.response import error_response

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Never run in production with the public fallback secrets: anyone could forge Admin tokens
    is_dev = app.config.get("TESTING") or app.config.get("DEBUG") or app.config.get("USE_MOCK_DB")
    # Also rejects the .env.example placeholders ("change_this_...") copied without editing
    weak = [k for k in ("SECRET_KEY", "JWT_SECRET_KEY")
            if (app.config.get(k) or "") in Config.INSECURE_DEFAULT_SECRETS
            or (app.config.get(k) or "").lower().startswith("change")]
    if weak and not is_dev:
        raise RuntimeError(
            f"Refusing to start: {', '.join(weak)} not set. Set them to long random values in the "
            "server environment (e.g. Render > Environment); the built-in fallbacks are public."
        )

    # Initialize CORS (CORS_ORIGIN may be "*" or a comma-separated list of origins).
    # Logins use a Bearer token, not cookies, so credentialed CORS is not needed (and with "*"
    # it would let any website make cookie-authenticated calls if cookies were ever added).
    cors_setting = (app.config.get("CORS_ORIGIN") or "*").strip()
    cors_origins = "*" if cors_setting == "*" else [o.strip() for o in cors_setting.split(",") if o.strip()]
    CORS(app, resources={r"/api/*": {"origins": cors_origins}}, supports_credentials=False)

    # Initialize DB
    mongo.init_app(app)

    # Only run automatic seeding in test / in-memory mock environments or when explicitly requested.
    # Running seed_database() on every production boot adds dozens of Atlas round-trips to cold starts.
    if app.config.get("USE_MOCK_DB") or app.config.get("TESTING") or os.environ.get("RUN_INIT_SEED", "").lower() == "true":
        with app.app_context():
            try:
                from app.seed import seed_database
                seed_database()
            except Exception as e:
                app.logger.warning(f"Database initialization/seeding warning: {e}")

    from app.rotations.session_service import start_rotation_scheduler
    start_rotation_scheduler(app)

    # Register Blueprints
    from app.auth.routes import auth_bp
    from app.students.routes import students_bp
    from app.reductions.routes import reductions_bp
    from app.expenses.routes import expenses_bp
    from app.rooms.routes import rooms_bp
    from app.rotations.routes import rotations_bp
    from app.reports.routes import reports_bp
    from app.reports.archive_routes import monthly_archives_bp
    from app.mess.routes import mess_bp
    from app.admin.routes import admin_bp
    from app.admin.storage_routes import storage_bp
    from app.notifications.routes import notifications_bp
    from app.bills.routes import bills_bp
    from app.feedback.routes import feedback_bp

    app.register_blueprint(auth_bp, url_prefix="/api/v1/auth")
    app.register_blueprint(students_bp, url_prefix="/api/v1/students")
    app.register_blueprint(reductions_bp, url_prefix="/api/v1/reductions")
    app.register_blueprint(expenses_bp, url_prefix="/api/v1/expenses")
    app.register_blueprint(rooms_bp, url_prefix="/api/v1/rooms")
    app.register_blueprint(rotations_bp, url_prefix="/api/v1/rotations")
    app.register_blueprint(reports_bp, url_prefix="/api/v1/reports")
    app.register_blueprint(monthly_archives_bp, url_prefix="/api/v1/monthly-archives")
    app.register_blueprint(mess_bp, url_prefix="/api/v1/mess")
    app.register_blueprint(admin_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(storage_bp, url_prefix="/api/v1/admin/storage")
    app.register_blueprint(notifications_bp, url_prefix="/api/v1/notifications")
    app.register_blueprint(bills_bp, url_prefix="/api/v1/bills")
    app.register_blueprint(feedback_bp, url_prefix="/api/v1/feedback")

    # Centralized Error Handlers
    from pymongo.errors import PyMongoError, ServerSelectionTimeoutError

    @app.errorhandler(ServerSelectionTimeoutError)
    @app.errorhandler(PyMongoError)
    def database_error(e):
        return error_response(
            "Database connection error. Please ensure your current IP address is whitelisted (or 0.0.0.0/0 allowed) in MongoDB Atlas Network Access.",
            503
        )

    @app.errorhandler(400)
    def bad_request(e):
        return error_response("Bad request.", 400)

    @app.errorhandler(401)
    def unauthorized(e):
        return error_response("Authentication required.", 401)

    @app.errorhandler(403)
    def forbidden(e):
        return error_response("Access forbidden.", 403)

    @app.errorhandler(404)
    def not_found(e):
        return error_response("Requested resource not found.", 404)

    @app.errorhandler(405)
    def method_not_allowed(e):
        return error_response("HTTP method not allowed.", 405)

    @app.errorhandler(500)
    def internal_error(e):
        return error_response("An internal server error occurred.", 500)

    @app.route("/", methods=["GET"])
    def home():
        return jsonify({
            "success": True,
            "message": "GBH Backend API is running",
            "status": "healthy"
        }), 200

        
    @app.route("/api/v1/health", methods=["GET"])
    def health_check():
        try:
            mongo.db.command("ping")

            return jsonify({
                "success": True,
                "status": "healthy",
                "application": "GBH Hostel Mess Management System",
                "version": "1.0.0",
                "database": "connected"
            }), 200

        except Exception:
            app.logger.exception("Health check database ping failed")

            return jsonify({
                "success": False,
                "status": "degraded",
                "application": "GBH Hostel Mess Management System",
                "version": "1.0.0",
                "database": "disconnected"
            }), 503

    return app