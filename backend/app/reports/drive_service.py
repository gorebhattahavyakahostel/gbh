"""
Google Drive API v3 Integration for GBH Institutional Monthly Report Archiving.

Supports both:
  1. Google Cloud Service Account credentials (raw JSON, base64 JSON, or email+private_key)
     targeting a designated Google Drive folder or Shared Drive (`supportsAllDrives=True`).
  2. Institutional OAuth2 Client ID / Client Secret / Refresh Token credentials.

Uses PyJWT (RS256) + Cryptography + Requests directly so no heavy Google SDK dependency is needed
and all operations remain deterministic, idempotent, and cleanly mockable in tests.
"""

import base64
import hashlib
import json
import time
import uuid
import jwt
import requests

from app.config import Config

GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
DRIVE_FILES_URI = "https://www.googleapis.com/drive/v3/files"
DRIVE_UPLOAD_URI = "https://www.googleapis.com/upload/drive/v3/files"
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"


class DriveConfigurationError(RuntimeError):
    """Raised when Google Drive credentials or folder settings are missing/invalid."""


class DriveUploadError(RuntimeError):
    """Raised when Google Drive folder creation, upload, or post-upload verification fails."""


def _escape_drive_query(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace("'", "\\'")


def _parse_service_account_creds() -> dict | None:
    """Resolve Google Service Account credentials from backend environment variables."""
    raw_json = (Config.GOOGLE_SERVICE_ACCOUNT_JSON or "").strip()
    b64_json = (Config.GOOGLE_SERVICE_ACCOUNT_JSON_B64 or "").strip()

    if b64_json and not raw_json:
        try:
            raw_json = base64.b64decode(b64_json).decode("utf-8")
        except Exception as exc:
            raise DriveConfigurationError(f"Invalid GOOGLE_SERVICE_ACCOUNT_JSON_B64: {exc}")

    if raw_json:
        try:
            info = json.loads(raw_json)
        except Exception as exc:
            raise DriveConfigurationError(f"Invalid GOOGLE_SERVICE_ACCOUNT_JSON: {exc}")
        email = (info.get("client_email") or "").strip()
        key = (info.get("private_key") or "").replace("\\n", "\n").strip()
        if not email or not key:
            raise DriveConfigurationError("Service account JSON must contain client_email and private_key.")
        return {
            "client_email": email,
            "private_key": key,
            "token_uri": info.get("token_uri") or GOOGLE_TOKEN_URI,
        }

    email = (Config.GOOGLE_SERVICE_ACCOUNT_EMAIL or "").strip()
    key = (Config.GOOGLE_SERVICE_ACCOUNT_PRIVATE_KEY or "").replace("\\n", "\n").strip()
    if email and key:
        return {
            "client_email": email,
            "private_key": key,
            "token_uri": GOOGLE_TOKEN_URI,
        }
    return None


def _has_oauth_creds() -> bool:
    return bool(
        (Config.GOOGLE_OAUTH_CLIENT_ID or "").strip()
        and (Config.GOOGLE_OAUTH_CLIENT_SECRET or "").strip()
        and (Config.GOOGLE_OAUTH_REFRESH_TOKEN or "").strip()
    )


def get_drive_config_summary() -> dict:
    """Return non-secret Google Drive configuration state for Admin diagnostics."""
    sa_configured = bool(
        (Config.GOOGLE_SERVICE_ACCOUNT_JSON or "").strip()
        or (Config.GOOGLE_SERVICE_ACCOUNT_JSON_B64 or "").strip()
        or ((Config.GOOGLE_SERVICE_ACCOUNT_EMAIL or "").strip() and (Config.GOOGLE_SERVICE_ACCOUNT_PRIVATE_KEY or "").strip())
    )
    oauth_configured = _has_oauth_creds()
    return {
        "enabled": bool(Config.GOOGLE_DRIVE_ENABLED),
        "auth_mode": "service_account" if sa_configured else ("oauth2" if oauth_configured else "unconfigured"),
        "credentials_configured": sa_configured or oauth_configured,
        "root_folder_name": (Config.GOOGLE_DRIVE_FOLDER_NAME or "GBH_INSTITUTIONAL_ARCHIVE").strip(),
        "parent_folder_configured": bool((Config.GOOGLE_DRIVE_PARENT_FOLDER_ID or "").strip()),
        "shared_drive_configured": bool((Config.GOOGLE_DRIVE_SHARED_DRIVE_ID or "").strip()),
    }


def _obtain_access_token(timeout: int = 20) -> str:
    """Exchange Service Account JWT or institutional OAuth refresh token for a Drive access token."""
    if not Config.GOOGLE_DRIVE_ENABLED:
        raise DriveConfigurationError(
            "Google Drive archiving is disabled (set GOOGLE_DRIVE_ENABLED=true on the backend)."
        )

    sa = _parse_service_account_creds()
    if sa:
        now = int(time.time())
        assertion = jwt.encode(
            {
                "iss": sa["client_email"],
                "scope": DRIVE_SCOPE,
                "aud": sa["token_uri"],
                "iat": now,
                "exp": now + 3600,
            },
            sa["private_key"],
            algorithm="RS256",
        )
        if isinstance(assertion, bytes):
            assertion = assertion.decode("utf-8")
        resp = requests.post(
            sa["token_uri"],
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
            timeout=timeout,
        )
        if resp.status_code != 200:
            raise DriveUploadError(f"Service account OAuth token exchange failed ({resp.status_code}): {resp.text[:300]}")
        token = (resp.json() or {}).get("access_token")
        if not token:
            raise DriveUploadError("Google OAuth token response did not contain an access_token.")
        return token

    if _has_oauth_creds():
        resp = requests.post(
            GOOGLE_TOKEN_URI,
            data={
                "client_id": Config.GOOGLE_OAUTH_CLIENT_ID.strip(),
                "client_secret": Config.GOOGLE_OAUTH_CLIENT_SECRET.strip(),
                "refresh_token": Config.GOOGLE_OAUTH_REFRESH_TOKEN.strip(),
                "grant_type": "refresh_token",
            },
            timeout=timeout,
        )
        if resp.status_code != 200:
            raise DriveUploadError(f"Google OAuth refresh token exchange failed ({resp.status_code}): {resp.text[:300]}")
        token = (resp.json() or {}).get("access_token")
        if not token:
            raise DriveUploadError("Google OAuth refresh response did not contain an access_token.")
        return token

    raise DriveConfigurationError(
        "Google Drive credentials are not configured. Set GOOGLE_SERVICE_ACCOUNT_JSON (or base64/email+key) "
        "or institutional OAuth2 credentials on the backend."
    )


def _find_drive_item(
    token: str,
    name: str,
    parent_id: str | None = None,
    mime_type: str | None = None,
    shared_drive_id: str = "",
    timeout: int = 20,
) -> dict | None:
    """Find an existing non-trashed Drive folder or file by exact name and parent."""
    clauses = [f"name = '{_escape_drive_query(name)}'", "trashed = false"]
    if parent_id:
        clauses.append(f"'{_escape_drive_query(parent_id)}' in parents")
    if mime_type:
        clauses.append(f"mimeType = '{_escape_drive_query(mime_type)}'")

    params = {
        "q": " and ".join(clauses),
        "fields": "files(id,name,mimeType,webViewLink,md5Checksum,size,trashed)",
        "supportsAllDrives": "true",
        "includeItemsFromAllDrives": "true",
        "pageSize": 5,
    }
    if shared_drive_id and not parent_id:
        params["corpora"] = "drive"
        params["driveId"] = shared_drive_id

    resp = requests.get(
        DRIVE_FILES_URI,
        headers={"Authorization": f"Bearer {token}"},
        params=params,
        timeout=timeout,
    )
    if resp.status_code != 200:
        raise DriveUploadError(f"Failed querying Google Drive ({resp.status_code}): {resp.text[:300]}")

    files = (resp.json() or {}).get("files", [])
    return files[0] if files else None


def _ensure_folder(
    token: str,
    folder_name: str,
    parent_id: str | None = None,
    shared_drive_id: str = "",
    timeout: int = 20,
) -> str:
    """Find or create a folder in Google Drive (My Drive or Shared Drive) without duplicating it."""
    folder_mime = "application/vnd.google-apps.folder"
    effective_parent = parent_id or (shared_drive_id or None)

    existing = _find_drive_item(
        token=token,
        name=folder_name,
        parent_id=effective_parent,
        mime_type=folder_mime,
        shared_drive_id=shared_drive_id,
        timeout=timeout,
    )
    if existing and existing.get("id"):
        return existing["id"]

    metadata = {
        "name": folder_name,
        "mimeType": folder_mime,
    }
    if effective_parent:
        metadata["parents"] = [effective_parent]

    resp = requests.post(
        DRIVE_FILES_URI,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        params={"supportsAllDrives": "true", "fields": "id,name"},
        json=metadata,
        timeout=timeout,
    )
    if resp.status_code not in (200, 201):
        raise DriveUploadError(f"Failed creating Drive folder '{folder_name}' ({resp.status_code}): {resp.text[:300]}")
    folder_id = (resp.json() or {}).get("id")
    if not folder_id:
        raise DriveUploadError(f"Drive folder creation for '{folder_name}' returned no ID.")
    return folder_id


def _build_multipart_body(metadata: dict, pdf_bytes: bytes, boundary: str) -> bytes:
    meta_part = json.dumps(metadata).encode("utf-8")
    return b"".join([
        f"--{boundary}\r\n".encode("utf-8"),
        b"Content-Type: application/json; charset=UTF-8\r\n\r\n",
        meta_part,
        b"\r\n",
        f"--{boundary}\r\n".encode("utf-8"),
        b"Content-Type: application/pdf\r\n\r\n",
        pdf_bytes,
        f"\r\n--{boundary}--\r\n".encode("utf-8"),
    ])


def _verify_uploaded_file(token: str, file_id: str, expected_size: int, expected_md5: str, timeout: int = 20) -> dict:
    """Verify file integrity on Google Drive before marking report ARCHIVED."""
    resp = requests.get(
        f"{DRIVE_FILES_URI}/{file_id}",
        headers={"Authorization": f"Bearer {token}"},
        params={
            "supportsAllDrives": "true",
            "fields": "id,name,size,md5Checksum,webViewLink,trashed,parents",
        },
        timeout=timeout,
    )
    if resp.status_code != 200:
        raise DriveUploadError(f"Upload verification failed for file '{file_id}' ({resp.status_code}): {resp.text[:300]}")

    meta = resp.json() or {}
    if meta.get("trashed"):
        raise DriveUploadError(f"Uploaded file '{file_id}' is marked trashed in Google Drive.")

    remote_size = meta.get("size")
    if remote_size is not None and int(remote_size) != int(expected_size):
        raise DriveUploadError(
            f"Uploaded PDF size mismatch: expected {expected_size} bytes, Drive reports {remote_size} bytes."
        )

    remote_md5 = (meta.get("md5Checksum") or "").lower().strip()
    if remote_md5 and remote_md5 != expected_md5.lower():
        raise DriveUploadError(
            f"Uploaded PDF checksum mismatch: expected MD5 {expected_md5}, Drive reports {remote_md5}."
        )

    return meta


def upload_monthly_report_pdf(
    pdf_bytes: bytes,
    filename: str,
    year: int,
    month_name: str,
    existing_drive_file_id: str | None = None,
    timeout: int = 45,
) -> dict:
    """
    Idempotently upload a monthly institutional PDF to:
      GBH_INSTITUTIONAL_ARCHIVE/<year>/<month_name>/<filename>

    Never sets public ('anyone') Drive permissions.
    Updates existing file if retrying or matching filename exists in the target month folder,
    preventing duplicate files on retries. Verifies size and MD5 before returning.
    """
    if not pdf_bytes:
        raise DriveUploadError("Cannot upload empty PDF buffer.")

    expected_size = len(pdf_bytes)
    expected_md5 = hashlib.md5(pdf_bytes).hexdigest()
    token = _obtain_access_token(timeout=min(timeout, 25))

    root_folder_name = (Config.GOOGLE_DRIVE_FOLDER_NAME or "GBH_INSTITUTIONAL_ARCHIVE").strip()
    parent_id = (Config.GOOGLE_DRIVE_PARENT_FOLDER_ID or "").strip() or None
    shared_drive_id = (Config.GOOGLE_DRIVE_SHARED_DRIVE_ID or "").strip()

    # Create or reuse hierarchy: GBH_INSTITUTIONAL_ARCHIVE / <year> / <month_name>
    archive_root_id = _ensure_folder(token, root_folder_name, parent_id=parent_id, shared_drive_id=shared_drive_id)
    year_folder_id = _ensure_folder(token, str(year), parent_id=archive_root_id, shared_drive_id=shared_drive_id)
    month_folder_id = _ensure_folder(token, str(month_name), parent_id=year_folder_id, shared_drive_id=shared_drive_id)
    folder_path = f"{root_folder_name}/{year}/{month_name}"

    # Check if file already exists in target folder (idempotent retry protection)
    target_file_id = existing_drive_file_id
    if not target_file_id:
        existing_file = _find_drive_item(
            token=token,
            name=filename,
            parent_id=month_folder_id,
            mime_type="application/pdf",
            shared_drive_id=shared_drive_id,
        )
        if existing_file and existing_file.get("id"):
            # If identical file is already verified in Drive, skip re-upload and verify directly!
            if (
                existing_file.get("md5Checksum", "").lower() == expected_md5.lower()
                and existing_file.get("size") is not None
                and int(existing_file["size"]) == expected_size
            ):
                verified = _verify_uploaded_file(token, existing_file["id"], expected_size, expected_md5)
                return {
                    "drive_file_id": verified["id"],
                    "drive_file_name": verified.get("name", filename),
                    "drive_folder_id": month_folder_id,
                    "drive_folder_path": folder_path,
                    "drive_web_view_link": verified.get("webViewLink") or f"https://drive.google.com/file/d/{verified['id']}/view",
                    "verified_size": int(verified.get("size") or expected_size),
                    "verified_md5": verified.get("md5Checksum") or expected_md5,
                    "reused_existing": True,
                }
            target_file_id = existing_file["id"]

    boundary = f"gbh_drive_{uuid.uuid4().hex}"
    if target_file_id:
        # Update existing file content in-place (prevents duplicate files on retry/regeneration)
        metadata = {"name": filename, "mimeType": "application/pdf"}
        body = _build_multipart_body(metadata, pdf_bytes, boundary)
        resp = requests.patch(
            f"{DRIVE_UPLOAD_URI}/{target_file_id}",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": f"multipart/related; boundary={boundary}",
            },
            params={
                "uploadType": "multipart",
                "supportsAllDrives": "true",
                "fields": "id,name,webViewLink,md5Checksum,size",
            },
            data=body,
            timeout=timeout,
        )
    else:
        metadata = {
            "name": filename,
            "mimeType": "application/pdf",
            "parents": [month_folder_id],
        }
        body = _build_multipart_body(metadata, pdf_bytes, boundary)
        resp = requests.post(
            DRIVE_UPLOAD_URI,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": f"multipart/related; boundary={boundary}",
            },
            params={
                "uploadType": "multipart",
                "supportsAllDrives": "true",
                "fields": "id,name,webViewLink,md5Checksum,size",
            },
            data=body,
            timeout=timeout,
        )

    if resp.status_code not in (200, 201):
        raise DriveUploadError(f"Google Drive upload failed ({resp.status_code}): {resp.text[:350]}")

    uploaded = resp.json() or {}
    file_id = uploaded.get("id") or target_file_id
    if not file_id:
        raise DriveUploadError("Google Drive upload succeeded but returned no file ID.")

    verified = _verify_uploaded_file(token, file_id, expected_size, expected_md5)
    return {
        "drive_file_id": verified["id"],
        "drive_file_name": verified.get("name", filename),
        "drive_folder_id": month_folder_id,
        "drive_folder_path": folder_path,
        "drive_web_view_link": verified.get("webViewLink") or f"https://drive.google.com/file/d/{verified['id']}/view",
        "verified_size": int(verified.get("size") or expected_size),
        "verified_md5": verified.get("md5Checksum") or expected_md5,
        "reused_existing": False,
    }
