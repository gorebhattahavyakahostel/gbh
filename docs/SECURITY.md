# GBH — Application Security Architecture

## 1. Authentication Security
- **Password Storage**: Argon2id hashing via `argon2-cffi` (`hasher.hash(password)`), with bcrypt fallback compatibility. Plaintext passwords are never stored or logged.
- **Student Activation OTP Verification**: When an Admin or Mess Representative creates a student account, the student cannot simply set a password without proving identity. A cryptographically secure 6-digit OTP is dispatched to the student's registered email via SMTP. The student must verify this OTP while creating and confirming their password.
- **Token Security**: Signed JWT (`HS256`) with configurable expiry (`JWT_EXPIRY_HOURS`), issuer binding, and verified active status from MongoDB on every request. Tokens issued before a password change (student reset, dual-OTP mess recovery, admin reset) are rejected.
- **OTP Delivery**: OTPs are sent only by e-mail, never stored in plain text or copied into in-app notifications. Resends are throttled by `OTP_RESEND_COOLDOWN_SECONDS`, and every OTP allows `OTP_MAX_ATTEMPTS` guesses.
- **Brute Force Protection**: IP and email-based rate limiting (5 failed attempts trigger a 15-minute lockout).

## 2. Server-Side Active Room Authorization
The most critical authorization rule in GBH is enforced in `app/common/auth_middleware.py`:
- For every protected mess operation, Flask queries MongoDB for the single room where `is_current_active == True`.
- If the caller's assigned room does not match, the request is rejected with safe HTTP 403: `"Unauthorized: Room is not currently active for mess operations."`
- Inactive rooms cannot view students, manage reductions, record expenses, download attachments, or initiate mess password recovery.

## 3. Special Two-Student Mess Account Recovery (Section 8)
- A Mess Representative cannot reset passwords using a single OTP.
- The room must be currently active.
- Two distinct registered students residing in the room must be selected.
- Two cryptographically secure OTPs are generated and salted with the session ID (`hash_otp`).
- Each student receives their individual OTP via email.
- The system independently verifies both OTPs before permitting password reset.

## 4. File Attachment Upload Security
- Attachments are stored outside the public document root in private storage (`backend/uploads`).
- Random UUID-based filenames prevent predictable file paths and path traversal.
- File magic bytes header inspection (`validate_file_signature`) checks real binary signatures for PDF (`%PDF`), PNG, and JPEG.
- Maximum upload size is strictly capped at 10MB.
- Downloads require active room or Admin authorization.

## 5. Audit Logging
Every sensitive action records:
- Actor email & role
- Action identifier
- Target resource & ID
- Previous values & new values (passwords, tokens, and OTPs are strictly excluded)
- Client IP address and timestamp (UTC)
