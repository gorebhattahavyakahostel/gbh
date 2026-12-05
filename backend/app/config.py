import os
from datetime import timedelta
from dotenv import load_dotenv

_backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_env_path = os.path.join(_backend_dir, ".env")
if os.path.exists(_env_path):
    load_dotenv(_env_path)
else:
    load_dotenv()

class Config:
    PORT = int(os.environ.get("PORT", 5000))
    DEBUG = os.environ.get("DEBUG", "False").lower() in ("true", "1", "yes")
    # The fallbacks are public (this repository is public): with them anyone can sign a valid
    # Admin login token. create_app() refuses to start in production while they are in use.
    SECRET_KEY = os.environ.get("SECRET_KEY", "fallback_gbh_insecure_key")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "fallback_gbh_jwt_key")
    INSECURE_DEFAULT_SECRETS = {"fallback_gbh_insecure_key", "fallback_gbh_jwt_key", "", "change_me", "changeme"}
    JWT_EXPIRY = timedelta(hours=int(os.environ.get("JWT_EXPIRY_HOURS", 24)))
    
    # MongoDB
    MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/gbh_db")
    MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "gbh_db")
    # When MongoDB is unreachable at startup, fall back to an in-memory mongomock database
    # (handy for local demos, but nothing is persisted). Off unless DEBUG or explicitly enabled:
    # in production a Mongo outage silently served an empty database seeded with the public
    # demo Admin password, so anyone could log in as Admin.
    MONGO_ALLOW_MOCK_FALLBACK = os.environ.get("MONGO_ALLOW_MOCK_FALLBACK", str(DEBUG)).lower() in ("true", "1", "yes")
    # Demo accounts/expenses with published passwords on a brand-new install: default only for
    # in-memory or DEBUG databases. Set SEED_DEMO_DATA=true/false to force either way.
    SEED_DEMO_DATA = os.environ.get("SEED_DEMO_DATA")
    # Password shared by all demo accounts. No password is written in the code (the repository
    # is public): if unset, a random one is generated and written once to the server log.
    DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "")
    # Password for the first Admin account of a brand-new production database. If unset, a
    # random one is generated and written once to the server log.
    ADMIN_INITIAL_PASSWORD = os.environ.get("ADMIN_INITIAL_PASSWORD", "")
    # Use an in-memory database without attempting a real connection (automated tests).
    USE_MOCK_DB = False
    
    # Timezone
    TIMEZONE = os.environ.get("TIMEZONE", "Asia/Kolkata")
    
    # Storage
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    UPLOAD_DIR = os.path.join(BASE_DIR, os.environ.get("UPLOAD_DIR", "uploads"))
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", 10 * 1024 * 1024)) # 10MB
    ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
    
    # Fallback address for admin password-reset / data-purge OTPs when an admin account has
    # no personal e-mail on record (it was referenced but never defined -> AttributeError).
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "")

    # Brevo Mail API (Transactional Email)
    BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
    MAIL_FROM = os.environ.get("MAIL_FROM") or os.environ.get("BREVO_SENDER_EMAIL", "amsubbaraya2029@gmail.com")
    MAIL_FROM_NAME = os.environ.get("MAIL_FROM_NAME") or os.environ.get("BREVO_SENDER_NAME", "GBH")
    BREVO_SENDER_EMAIL = MAIL_FROM
    BREVO_SENDER_NAME = MAIL_FROM_NAME

    # SMTP (Fallback if Brevo is not configured)
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", 587))
    SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_FROM = os.environ.get("SMTP_FROM", "GBH Hostel Mess <no-reply@gbh.local>")
    SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "True").lower() in ("true", "1")
    SMTP_USE_SSL = os.environ.get("SMTP_USE_SSL", "False").lower() in ("true", "1")
    
    # Security Policies
    LOGIN_MAX_ATTEMPTS = int(os.environ.get("LOGIN_MAX_ATTEMPTS", 5))
    LOGIN_LOCKOUT_MINUTES = int(os.environ.get("LOGIN_LOCKOUT_MINUTES", 15))
    OTP_EXPIRY_MINUTES = int(os.environ.get("OTP_EXPIRY_MINUTES", 10))
    OTP_RESEND_COOLDOWN_SECONDS = int(os.environ.get("OTP_RESEND_COOLDOWN_SECONDS", 60))
    OTP_MAX_ATTEMPTS = int(os.environ.get("OTP_MAX_ATTEMPTS", 3))
    
    # Business Rules
    MIN_REDUCTION_DAYS = int(os.environ.get("MIN_REDUCTION_DAYS", 4))
    REPORT_WINDOW_DAYS_BEFORE_END = int(os.environ.get("REPORT_WINDOW_DAYS_BEFORE_END", 3))
    
    CORS_ORIGIN = os.environ.get("CORS_ORIGIN", "*")
    # Base URL used in activation links e-mailed to students
    FRONTEND_URL = os.environ.get("FRONTEND_URL", "https://gorebhattahavyakahostel.pages.dev")

    # External Scheduler & Automated Monthly PDF Archiving (Google Drive)
    SCHEDULER_SECRET = os.environ.get("SCHEDULER_SECRET", "")
    MONTHLY_ARCHIVE_APPROVAL_DAYS = int(os.environ.get("MONTHLY_ARCHIVE_APPROVAL_DAYS", 5))
    MONTHLY_ARCHIVE_REMINDER_HOURS = int(os.environ.get("MONTHLY_ARCHIVE_REMINDER_HOURS", 24))
    MONTHLY_ARCHIVE_MAX_UPLOAD_RETRIES = int(os.environ.get("MONTHLY_ARCHIVE_MAX_UPLOAD_RETRIES", 3))

    # Google Drive Integration (Service Account JSON or Institutional OAuth2 Refresh Token)
    GOOGLE_DRIVE_ENABLED = os.environ.get("GOOGLE_DRIVE_ENABLED", "False").lower() in ("true", "1", "yes")
    GOOGLE_DRIVE_FOLDER_NAME = os.environ.get("GOOGLE_DRIVE_FOLDER_NAME", "GBH_INSTITUTIONAL_ARCHIVE")
    GOOGLE_DRIVE_PARENT_FOLDER_ID = os.environ.get("GOOGLE_DRIVE_PARENT_FOLDER_ID", "")
    GOOGLE_DRIVE_SHARED_DRIVE_ID = os.environ.get("GOOGLE_DRIVE_SHARED_DRIVE_ID", "")
    GOOGLE_SERVICE_ACCOUNT_JSON = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    GOOGLE_SERVICE_ACCOUNT_JSON_B64 = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON_B64", "")
    GOOGLE_SERVICE_ACCOUNT_EMAIL = os.environ.get("GOOGLE_SERVICE_ACCOUNT_EMAIL", "")
    GOOGLE_SERVICE_ACCOUNT_PRIVATE_KEY = os.environ.get("GOOGLE_SERVICE_ACCOUNT_PRIVATE_KEY", "")
    GOOGLE_OAUTH_CLIENT_ID = os.environ.get("GOOGLE_OAUTH_CLIENT_ID", "")
    GOOGLE_OAUTH_CLIENT_SECRET = os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET", "")
    GOOGLE_OAUTH_REFRESH_TOKEN = os.environ.get("GOOGLE_OAUTH_REFRESH_TOKEN", "")
