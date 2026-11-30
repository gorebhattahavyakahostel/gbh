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
    SECRET_KEY = os.environ.get("SECRET_KEY", "fallback_gbh_insecure_key")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "fallback_gbh_jwt_key")
    JWT_EXPIRY = timedelta(hours=int(os.environ.get("JWT_EXPIRY_HOURS", 24)))
    
    # MongoDB
    MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/gbh_db")
    MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "gbh_db")
    # When MongoDB is unreachable at startup, fall back to an in-memory mongomock database
    # (handy for local demos, but nothing is persisted). Set to False in production.
    MONGO_ALLOW_MOCK_FALLBACK = os.environ.get("MONGO_ALLOW_MOCK_FALLBACK", "True").lower() in ("true", "1", "yes")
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
    FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173")
