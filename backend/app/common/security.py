import re
import secrets
import hashlib
import time
import jwt
from datetime import datetime, timedelta, timezone
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import bcrypt
from app.config import Config

has_upper_re = re.compile(r"[A-Z]")
has_lower_re = re.compile(r"[a-z]")
has_digit_re = re.compile(r"[0-9]")
has_special_re = re.compile(r"[^A-Za-z0-9\s]")


def validate_strong_password(password: str):
    """
    Enforce strong password rules consistently across Admin, Mess Room Users, and Students:
    1. Minimum 6 characters.
    2. At least one uppercase letter (A-Z).
    3. At least one lowercase letter (a-z).
    4. At least one number (0-9).
    5. At least one special character (@, #, $, %, &, !, etc.).
    Returns (is_valid, failed_reasons, summary_message).
    """
    pwd = password or ""
    errors = []
    if len(pwd) < 6:
        errors.append("Minimum 6 characters required.")
    if not has_upper_re.search(pwd):
        errors.append("At least one uppercase letter (A-Z) is required.")
    if not has_lower_re.search(pwd):
        errors.append("At least one lowercase letter (a-z) is required.")
    if not has_digit_re.search(pwd):
        errors.append("At least one number (0-9) is required.")
    if not has_special_re.search(pwd):
        errors.append("At least one special character (@, #, $, %, &, !, etc.) is required.")

    if errors:
        return False, errors, "Password does not meet security requirements: " + " ".join(errors)
    return True, [], ""

hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)

# In-memory rate limiting tracker: key -> list of timestamps
_rate_limit_cache = {}

def hash_password(password: str) -> str:
    """Hash password using Argon2id with secure defaults."""
    return hasher.hash(password)

def verify_password(hashed: str, password: str) -> bool:
    """Verify password against Argon2id hash, with fallback to bcrypt."""
    try:
        if hashed.startswith("$argon2"):
            return hasher.verify(hashed, password)
        elif hashed.startswith("$2b$") or hashed.startswith("$2a$"):
            return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
        return False
    except (VerifyMismatchError, Exception):
        return False

def generate_otp(length: int = 6) -> str:
    """Generate a cryptographically secure numeric OTP."""
    digits = [str(secrets.randbelow(10)) for _ in range(length)]
    return "".join(digits)

def hash_otp(otp: str, session_id: str) -> str:
    """Hash an OTP bound to its session identifier."""
    salted = f"{otp}:{session_id}:{Config.SECRET_KEY}"
    return hashlib.sha256(salted.encode('utf-8')).hexdigest()

def verify_otp_hash(otp: str, session_id: str, stored_hash: str) -> bool:
    """Verify OTP against stored hash using constant-time comparison."""
    calculated = hash_otp(otp, session_id)
    return secrets.compare_digest(calculated, stored_hash)

def generate_jwt_token(payload: dict, expiry: timedelta = None) -> str:
    """Generate a signed JWT token (lifetime defaults to JWT_EXPIRY_HOURS)."""
    to_encode = payload.copy()
    now = datetime.now(timezone.utc)
    to_encode.update({
        "iat": now,
        "exp": now + (expiry or Config.JWT_EXPIRY),
        "iss": "gbh-auth-server"
    })
    return jwt.encode(to_encode, Config.JWT_SECRET_KEY, algorithm="HS256")

def decode_jwt_token(token: str) -> dict:
    """Decode and verify a signed JWT token."""
    return jwt.decode(token, Config.JWT_SECRET_KEY, algorithms=["HS256"], issuer="gbh-auth-server")

def is_rate_limited(key: str, max_attempts: int, window_seconds: int) -> bool:
    """Check if key has exceeded rate limits without incrementing."""
    now = time.time()
    cutoff = now - window_seconds
    timestamps = _rate_limit_cache.get(key, [])
    valid_timestamps = [t for t in timestamps if t > cutoff]
    _rate_limit_cache[key] = valid_timestamps
    return len(valid_timestamps) >= max_attempts

def record_rate_limit_attempt(key: str):
    """Record an attempt count for a key."""
    now = time.time()
    timestamps = _rate_limit_cache.get(key, [])
    timestamps.append(now)
    _rate_limit_cache[key] = timestamps

def check_rate_limit(key: str, max_attempts: int, window_seconds: int) -> bool:
    """
    Check if an action is within rate limits.
    Returns True if allowed, False if limit exceeded.
    """
    now = time.time()
    cutoff = now - window_seconds
    timestamps = _rate_limit_cache.get(key, [])
    # keep only recent
    valid_timestamps = [t for t in timestamps if t > cutoff]
    if len(valid_timestamps) >= max_attempts:
        _rate_limit_cache[key] = valid_timestamps
        return False
    valid_timestamps.append(now)
    _rate_limit_cache[key] = valid_timestamps
    return True

def reset_rate_limit(key: str):
    """Reset rate limit count after successful action."""
    if key in _rate_limit_cache:
        del _rate_limit_cache[key]

def password_change_fields(password_hash: str) -> dict:
    """
    Fields to $set whenever a password is (re)set: clears any login lockout and stamps
    password_changed_at, which revokes JWTs issued before the change.
    """
    now = datetime.now(timezone.utc)
    return {
        "password_hash": password_hash,
        "password_changed_at": now,
        "failed_login_attempts": 0,
        "lockout_until": None,
        "updated_at": now
    }

def check_otp_cooldown(key: str) -> bool:
    """
    Enforce OTP_RESEND_COOLDOWN_SECONDS between OTP e-mails for the same target.
    Returns True if a new OTP may be sent now.
    """
    return check_rate_limit(f"otp_cooldown:{key}", 1, Config.OTP_RESEND_COOLDOWN_SECONDS)
