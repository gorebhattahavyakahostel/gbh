"""
Workflow Service for Automated Monthly PDF Report Generation,
5-Day Administrator Approval Window, Deadline Reminders, Automatic Upload,
Idempotent Retries, and Recovery after Backend Downtime.
"""

import hashlib
import threading
from datetime import datetime, timedelta, timezone
from bson.binary import Binary
from pymongo.errors import DuplicateKeyError

from app.config import Config
from app.extensions import mongo
from app.audit.service import log_audit_event
from app.common.timezone import LOCAL_TZ, as_utc
from app.notifications.service import create_in_app_notification, get_base_email_template, send_email, esc
from app.reports.drive_service import upload_monthly_report_pdf
from app.reports.monthly_archive_pdf import generate_monthly_archive_pdf, generate_monthly_expenses_archive_pdf

STATUS_SCHEDULED = "SCHEDULED"
STATUS_GENERATING = "GENERATING"
STATUS_PENDING_APPROVAL = "PENDING_APPROVAL"
STATUS_REJECTED = "REJECTED"
STATUS_APPROVED = "APPROVED"
STATUS_UPLOADING = "UPLOADING"
STATUS_ARCHIVED = "ARCHIVED"
STATUS_FAILED = "FAILED"

VALID_REPORT_STATUSES = {
    STATUS_SCHEDULED,
    STATUS_GENERATING,
    STATUS_PENDING_APPROVAL,
    STATUS_REJECTED,
    STATUS_APPROVED,
    STATUS_UPLOADING,
    STATUS_ARCHIVED,
    STATUS_FAILED,
}

_archive_lock = threading.RLock()


class ArchiveWorkflowConflict(Exception):
    """Raised when an invalid state transition is requested (e.g., overwriting ARCHIVED)."""


class ArchiveNotFoundError(Exception):
    """Raised when a reporting period archive record does not exist."""


def _now_utc(reference_now: datetime | None = None) -> datetime:
    if reference_now is None:
        return datetime.now(timezone.utc)
    return as_utc(reference_now)


def get_previous_calendar_period(reference_now: datetime | None = None) -> str:
    """Return previous calendar month ('YYYY-MM') in Asia/Kolkata timezone."""
    now_local = _now_utc(reference_now).astimezone(LOCAL_TZ)
    if now_local.month == 1:
        return f"{now_local.year - 1:04d}-12"
    return f"{now_local.year:04d}-{now_local.month - 1:02d}"


def build_archive_filename(period: str) -> tuple[int, int, str, str]:
    """Return (year, month, month_name, filename) e.g. (2026, 11, 'November', 'GBH_Report_November_2026.pdf')."""
    dt = datetime.strptime(period, "%Y-%m")
    month_name = dt.strftime("%B")
    return dt.year, dt.month, month_name, f"GBH_Report_{month_name}_{dt.year}.pdf"


def build_expenses_archive_filename(period: str) -> str:
    """Return expenses PDF filename e.g. 'GBH_Monthly_Expenses_November_2026.pdf'."""
    dt = datetime.strptime(period, "%Y-%m")
    return f"GBH_Monthly_Expenses_{dt.strftime('%B')}_{dt.year}.pdf"


def _compute_approval_deadline(
    period: str,
    now_utc: datetime,
    reference_now: datetime | None,
    approval_days: int,
) -> datetime:
    """Return the exact N-day (default 5-day) approval deadline from report generation."""
    return now_utc + timedelta(days=approval_days)


def _is_testing_context() -> bool:
    try:
        from flask import current_app, has_app_context
        return has_app_context() and bool(current_app.config.get("TESTING"))
    except Exception:
        return False


def _validate_period_closed_to_history(period: str, now_utc: datetime, reference_now: datetime | None):
    """
    Ensure monthly archive PDFs are only generated once a billing month is over and closed
    into read-only history (never for the active/current or future calendar month).
    """
    if _is_testing_context() and reference_now is None:
        return
    current_cal_period = now_utc.astimezone(LOCAL_TZ).strftime("%Y-%m")
    if period >= current_cal_period:
        raise ArchiveWorkflowConflict(
            f"Cannot generate archive for {period}: the current/future month is not over yet. "
            "Reports generate automatically once the month closes into read-only history."
        )
    if mongo.db.billing_periods.find_one({"period": period, "status": "active"}, {"_id": 1}):
        raise ArchiveWorkflowConflict(
            f"Cannot generate archive for {period}: billing period is still active and not closed to history."
        )
    if mongo.db.mess_sessions.find_one({"billing_period": period, "status": "active"}, {"_id": 1}):
        raise ArchiveWorkflowConflict(
            f"Cannot generate archive for {period}: mess session is still active and expenses are not read-only yet."
        )


def _fmt_ist(dt: datetime | None) -> str:
    if not dt:
        return "—"
    return as_utc(dt).astimezone(LOCAL_TZ).strftime("%d/%m/%Y %I:%M %p IST")


def _get_admin_notification_emails() -> list[str]:
    """Collect active Admin personal/notification email addresses without exposing credentials."""
    emails = []
    seen = set()
    for admin in mongo.db.users.find({"role": "admin", "is_active": True}, {"email": 1, "real_email": 1}):
        candidate = (admin.get("real_email") or "").strip()
        if not candidate:
            raw_email = (admin.get("email") or "").strip()
            if raw_email and not raw_email.lower().endswith((".admin", ".local")):
                candidate = raw_email
        if candidate and candidate.lower() not in seen:
            seen.add(candidate.lower())
            emails.append(candidate)

    fallback = (Config.ADMIN_EMAIL or "").strip()
    if fallback and fallback.lower() not in seen:
        seen.add(fallback.lower())
        emails.append(fallback)
    return emails


def _notify_admins(title: str, message: str, email_subject: str | None = None, email_html: str | None = None):
    """Send in-app admin broadcast notification and transactional email to registered Admins."""
    create_in_app_notification(None, "admin", title, message, category="reports")
    if email_subject and email_html:
        for recipient in _get_admin_notification_emails():
            send_email(
                recipient,
                email_subject,
                get_base_email_template(email_subject, email_html),
            )


def serialize_archive_doc(doc: dict | None) -> dict | None:
    """Serialize a monthly_archive_reports document cleanly (excluding raw pdf_binary)."""
    if not doc:
        return None
    out = dict(doc)
    out.pop("_id", None)
    out.pop("pdf_binary", None)
    out.pop("expenses_pdf_binary", None)
    for dt_key in (
        "generated_at",
        "approval_deadline_at",
        "reminder_sent_at",
        "approved_at",
        "rejected_at",
        "archived_at",
        "created_at",
        "updated_at",
        "last_upload_attempt_at",
    ):
        val = out.get(dt_key)
        if isinstance(val, datetime):
            utc_val = as_utc(val)
            out[dt_key] = utc_val.isoformat()
            out[f"{dt_key}_ist"] = _fmt_ist(utc_val)
    return out


def generate_monthly_archive_report(
    period: str,
    triggered_by: str = "SYSTEM_SCHEDULER",
    actor_role: str = "system",
    regenerate: bool = False,
    reference_now: datetime | None = None,
    ip_address: str = "",
) -> tuple[dict, bool]:
    """
    Generate (or idempotently return existing) Monthly Institutional Archive PDF for `period`.
    Returns `(serialized_doc, created_or_regenerated_bool)`.
    """
    now_utc = _now_utc(reference_now)
    _validate_period_closed_to_history(period, now_utc, reference_now)

    year, month, month_name, filename = build_archive_filename(period)
    expenses_filename = build_expenses_archive_filename(period)
    month_label = f"{month_name} {year}"
    approval_days = max(1, int(Config.MONTHLY_ARCHIVE_APPROVAL_DAYS))
    deadline_utc = _compute_approval_deadline(period, now_utc, reference_now, approval_days)

    with _archive_lock:
        existing = mongo.db.monthly_archive_reports.find_one({"period": period})
        if existing:
            cur_status = existing.get("status")
            if cur_status == STATUS_ARCHIVED and regenerate:
                raise ArchiveWorkflowConflict(
                    f"Monthly report for {month_label} is already ARCHIVED in Google Drive and cannot be overwritten."
                )
            if cur_status == STATUS_UPLOADING:
                raise ArchiveWorkflowConflict(
                    f"Monthly report for {month_label} is currently UPLOADING."
                )
            if not regenerate and cur_status != STATUS_SCHEDULED:
                return serialize_archive_doc(existing), False
        else:
            stub_doc = {
                "period": period,
                "year": year,
                "month": month,
                "month_name": month_name,
                "month_label": month_label,
                "filename": filename,
                "expenses_filename": expenses_filename,
                "status": STATUS_GENERATING,
                "triggered_by": triggered_by,
                "auto_upload_eligible": True,
                "approval_history": [],
                "upload_history": [],
                "retry_count": 0,
                "created_at": now_utc,
                "updated_at": now_utc,
            }
            try:
                mongo.db.monthly_archive_reports.insert_one(stub_doc)
            except DuplicateKeyError:
                doc = mongo.db.monthly_archive_reports.find_one({"period": period})
                if not regenerate:
                    return serialize_archive_doc(doc), False

        # Mark generating cleanly while preserving history if regenerating
        mongo.db.monthly_archive_reports.update_one(
            {"period": period},
            {"$set": {"status": STATUS_GENERATING, "updated_at": now_utc}},
        )

        try:
            pdf_bytes, summary = generate_monthly_archive_pdf(period)
            pdf_sha256 = hashlib.sha256(pdf_bytes).hexdigest()
            pdf_md5 = hashlib.md5(pdf_bytes).hexdigest()
            expenses_pdf_bytes = generate_monthly_expenses_archive_pdf(period)
            expenses_sha256 = hashlib.sha256(expenses_pdf_bytes).hexdigest()
            expenses_md5 = hashlib.md5(expenses_pdf_bytes).hexdigest()
            event_note = "Regenerated 2 monthly PDF drafts" if (existing and regenerate) else "Automated/authorized monthly PDF drafts generated (Report + Monthly Expenses)"
            history_entry = {
                "action": "REGENERATED" if (existing and regenerate) else "GENERATED",
                "actor": triggered_by,
                "role": actor_role,
                "remarks": event_note,
                "timestamp": now_utc.isoformat(),
                "timestamp_ist": _fmt_ist(now_utc),
            }

            mongo.db.monthly_archive_reports.update_one(
                {"period": period},
                {
                    "$set": {
                        "period": period,
                        "year": year,
                        "month": month,
                        "month_name": month_name,
                        "month_label": month_label,
                        "filename": filename,
                        "expenses_filename": expenses_filename,
                        "status": STATUS_PENDING_APPROVAL,
                        "generated_at": now_utc,
                        "approval_deadline_at": deadline_utc,
                        "reminder_sent_at": None,
                        "auto_upload_eligible": True,
                        "approval_mode": None,
                        "approved_by": None,
                        "approved_at": None,
                        "rejected_by": None,
                        "rejected_at": None,
                        "rejection_reason": None,
                        "drive_upload_status": "pending",
                        "last_error": None,
                        "pdf_binary": Binary(pdf_bytes),
                        "pdf_size_bytes": len(pdf_bytes),
                        "pdf_sha256": pdf_sha256,
                        "pdf_md5": pdf_md5,
                        "expenses_pdf_binary": Binary(expenses_pdf_bytes),
                        "expenses_pdf_size_bytes": len(expenses_pdf_bytes),
                        "expenses_pdf_sha256": expenses_sha256,
                        "expenses_pdf_md5": expenses_md5,
                        "report_summary": summary,
                        "triggered_by": triggered_by,
                        "updated_at": now_utc,
                    },
                    "$push": {"approval_history": history_entry},
                },
            )
        except Exception as exc:
            err_msg = f"Monthly PDF generation failed: {exc}"
            mongo.db.monthly_archive_reports.update_one(
                {"period": period},
                {
                    "$set": {
                        "status": STATUS_FAILED,
                        "last_error": err_msg,
                        "updated_at": now_utc,
                    }
                },
            )
            log_audit_event(
                actor=triggered_by,
                actor_role=actor_role,
                action="MONTHLY_ARCHIVE_GENERATION_FAILED",
                target_type="monthly_archive_report",
                target_id=period,
                remarks=err_msg,
                ip_address=ip_address,
            )
            raise

        updated = mongo.db.monthly_archive_reports.find_one({"period": period})

        log_audit_event(
            actor=triggered_by,
            actor_role=actor_role,
            action="MONTHLY_ARCHIVE_REGENERATED" if (existing and regenerate) else "MONTHLY_ARCHIVE_GENERATED",
            target_type="monthly_archive_report",
            target_id=period,
            new_values={
                "status": STATUS_PENDING_APPROVAL,
                "pdf_size_bytes": len(pdf_bytes),
                "approval_deadline_at": deadline_utc.isoformat(),
            },
            remarks=f"{month_label} institutional PDF awaiting Admin review until {_fmt_ist(deadline_utc)}.",
            ip_address=ip_address,
        )

        _notify_admins(
            title=f"Monthly Report Ready for Approval ({month_label})",
            message=(
                f"The {month_label} institutional report ({filename}) has been generated and is awaiting approval. "
                f"Review window closes on {_fmt_ist(deadline_utc)} (auto-upload executes if no action is taken)."
            ),
            email_subject=f"GBH Monthly Report Pending Approval – {month_label}",
            email_html=(
                f"<p>The monthly institutional archive report for <strong>{esc(month_label)}</strong> "
                f"(<code>{esc(filename)}</code>) has been generated.</p>"
                f"<ul>"
                f"<li><strong>Status:</strong> PENDING_APPROVAL</li>"
                f"<li><strong>Generated:</strong> {esc(_fmt_ist(now_utc))}</li>"
                f"<li><strong>Approval Deadline:</strong> {esc(_fmt_ist(deadline_utc))} ({approval_days} days)</li>"
                f"<li><strong>Total Expenses Included:</strong> Rs. {esc(summary.get('formatted_total_expenses', '0.00'))}</li>"
                f"</ul>"
                f"<p>Please log in to the GBH Admin Dashboard to <strong>Approve &amp; Upload Now</strong> or <strong>Reject with Reason</strong>.</p>"
            ),
        )

        return serialize_archive_doc(updated), True


def _execute_drive_upload(
    period: str,
    triggered_by: str,
    trigger_role: str,
    trigger_mode: str = "manual",
    reference_now: datetime | None = None,
    ip_address: str = "",
) -> dict:
    """
    Atomically upload a monthly report PDF to Google Drive and verify remote checksum/size
    before transitioning status to ARCHIVED. Idempotent across retries (no duplicate files).
    """
    now_utc = _now_utc(reference_now)

    with _archive_lock:
        doc = mongo.db.monthly_archive_reports.find_one({"period": period})
        if not doc:
            raise ArchiveNotFoundError(f"Monthly archive report for {period} was not found.")
        if doc.get("status") == STATUS_ARCHIVED:
            return serialize_archive_doc(doc)

        pdf_raw = doc.get("pdf_binary")
        if not pdf_raw:
            raise ArchiveWorkflowConflict(f"PDF binary missing for {period}; please regenerate the draft first.")
        pdf_bytes = bytes(pdf_raw)

        # Atomically claim upload lock so duplicate/concurrent uploads are strictly prohibited
        claimed = mongo.db.monthly_archive_reports.find_one_and_update(
            {
                "period": period,
                "status": {"$in": [STATUS_PENDING_APPROVAL, STATUS_APPROVED, STATUS_FAILED]},
            },
            {
                "$set": {
                    "status": STATUS_UPLOADING,
                    "drive_upload_status": "uploading",
                    "last_upload_attempt_at": now_utc,
                    "updated_at": now_utc,
                }
            },
        )
        if not claimed:
            latest = mongo.db.monthly_archive_reports.find_one({"period": period})
            if latest and latest.get("status") == STATUS_ARCHIVED:
                return serialize_archive_doc(latest)
            raise ArchiveWorkflowConflict(f"Upload for {period} is already in progress or blocked.")

        attempt_num = int(claimed.get("retry_count", 0)) + 1

        year = int(doc["year"])
        month_name = doc["month_name"]
        month_label = doc.get("month_label", period)
        filename = doc["filename"]
        expenses_filename = doc.get("expenses_filename") or build_expenses_archive_filename(period)
        expenses_raw = doc.get("expenses_pdf_binary")
        expenses_bytes = bytes(expenses_raw) if expenses_raw else generate_monthly_expenses_archive_pdf(period)

        try:
            drive_res = upload_monthly_report_pdf(
                pdf_bytes=pdf_bytes,
                filename=filename,
                year=year,
                month_name=month_name,
                existing_drive_file_id=doc.get("drive_file_id"),
            )
            expenses_drive_res = upload_monthly_report_pdf(
                pdf_bytes=expenses_bytes,
                filename=expenses_filename,
                year=year,
                month_name=month_name,
                existing_drive_file_id=doc.get("expenses_drive_file_id"),
            )
            completed_utc = _now_utc(reference_now)
            upload_record = {
                "attempt_number": attempt_num,
                "trigger": trigger_mode,
                "actor": triggered_by,
                "status": "ARCHIVED",
                "drive_file_id": drive_res["drive_file_id"],
                "expenses_drive_file_id": expenses_drive_res["drive_file_id"],
                "drive_folder_path": drive_res["drive_folder_path"],
                "verified_size": drive_res["verified_size"],
                "verified_md5": drive_res["verified_md5"],
                "expenses_verified_size": expenses_drive_res["verified_size"],
                "expenses_verified_md5": expenses_drive_res["verified_md5"],
                "reused_existing": drive_res.get("reused_existing", False),
                "started_at": now_utc.isoformat(),
                "completed_at": completed_utc.isoformat(),
            }
            mongo.db.monthly_archive_reports.update_one(
                {"period": period},
                {
                    "$set": {
                        "status": STATUS_ARCHIVED,
                        "drive_upload_status": "uploaded",
                        "archived_at": completed_utc,
                        "drive_file_id": drive_res["drive_file_id"],
                        "drive_file_name": drive_res["drive_file_name"],
                        "drive_folder_id": drive_res["drive_folder_id"],
                        "drive_folder_path": drive_res["drive_folder_path"],
                        "drive_web_view_link": drive_res["drive_web_view_link"],
                        "expenses_drive_file_id": expenses_drive_res["drive_file_id"],
                        "expenses_drive_file_name": expenses_drive_res["drive_file_name"],
                        "expenses_drive_web_view_link": expenses_drive_res["drive_web_view_link"],
                        "last_error": None,
                        "updated_at": completed_utc,
                    },
                    "$push": {
                        "upload_history": upload_record,
                        "approval_history": {
                            "action": "ARCHIVED",
                            "actor": triggered_by,
                            "role": trigger_role,
                            "remarks": f"Verified upload of both PDFs to Google Drive ({drive_res['drive_folder_path']}/{filename} & {expenses_filename}).",
                            "timestamp": completed_utc.isoformat(),
                            "timestamp_ist": _fmt_ist(completed_utc),
                        },
                    },
                },
            )
            log_audit_event(
                actor=triggered_by,
                actor_role=trigger_role,
                action="MONTHLY_ARCHIVE_UPLOADED",
                target_type="monthly_archive_report",
                target_id=period,
                new_values={
                    "status": STATUS_ARCHIVED,
                    "trigger": trigger_mode,
                    "drive_file_id": drive_res["drive_file_id"],
                    "drive_folder_path": drive_res["drive_folder_path"],
                },
                remarks=f"Report {filename} uploaded and verified in Google Drive ({trigger_mode}).",
                ip_address=ip_address,
            )
            _notify_admins(
                title=f"Monthly Report Archived to Google Drive ({month_label})",
                message=(
                    f"{month_label} report ({filename}) was successfully uploaded and verified in "
                    f"{drive_res['drive_folder_path']} ({'Auto-released after 5 days' if trigger_mode == 'auto_timeout' else 'Admin approved'})."
                ),
                email_subject=f"GBH Monthly Report Archived – {month_label}",
                email_html=(
                    f"<p>The monthly archive report <strong>{esc(filename)}</strong> for <strong>{esc(month_label)}</strong> "
                    f"has been uploaded and verified in Google Drive.</p>"
                    f"<ul>"
                    f"<li><strong>Folder Path:</strong> <code>{esc(drive_res['drive_folder_path'])}</code></li>"
                    f"<li><strong>Trigger:</strong> {esc('Automatic 5-day release' if trigger_mode == 'auto_timeout' else 'Administrator approval')}</li>"
                    f"<li><strong>Archived At:</strong> {esc(_fmt_ist(completed_utc))}</li>"
                    f"</ul>"
                ),
            )
        except Exception as exc:
            failed_utc = _now_utc(reference_now)
            err_msg = str(exc)
            upload_record = {
                "attempt_number": attempt_num,
                "trigger": trigger_mode,
                "actor": triggered_by,
                "status": "FAILED",
                "error": err_msg,
                "started_at": now_utc.isoformat(),
                "completed_at": failed_utc.isoformat(),
            }
            mongo.db.monthly_archive_reports.update_one(
                {"period": period},
                {
                    "$set": {
                        "status": STATUS_FAILED,
                        "drive_upload_status": "failed",
                        "last_error": err_msg,
                        "updated_at": failed_utc,
                    },
                    "$inc": {"retry_count": 1},
                    "$push": {"upload_history": upload_record},
                },
            )
            log_audit_event(
                actor=triggered_by,
                actor_role=trigger_role,
                action="MONTHLY_ARCHIVE_UPLOAD_FAILED",
                target_type="monthly_archive_report",
                target_id=period,
                remarks=err_msg,
                ip_address=ip_address,
            )
            _notify_admins(
                title=f"Google Drive Upload Failed ({month_label})",
                message=f"Upload attempt #{attempt_num} for {filename} failed: {err_msg}. Use 'Retry Upload' in Monthly Reports & Archives.",
                email_subject=f"ACTION REQUIRED: Google Drive Upload Failed – {month_label}",
                email_html=(
                    f"<p>Google Drive archiving failed on attempt #{attempt_num} for <strong>{esc(filename)}</strong> "
                    f"(<strong>{esc(month_label)}</strong>).</p>"
                    f"<p><strong>Error:</strong> {esc(err_msg)}</p>"
                    f"<p>You can retry cleanly without duplicating files from <strong>Admin Dashboard &rarr; Monthly Reports &amp; Archives</strong>.</p>"
                ),
            )

        return serialize_archive_doc(mongo.db.monthly_archive_reports.find_one({"period": period}))


def approve_and_upload_report(
    period: str,
    admin_email: str,
    remarks: str = "",
    reference_now: datetime | None = None,
    ip_address: str = "",
) -> dict:
    """Admin approves a PENDING_APPROVAL (or REJECTED/FAILED re-approved) report and triggers immediate Drive upload."""
    now_utc = _now_utc(reference_now)
    with _archive_lock:
        doc = mongo.db.monthly_archive_reports.find_one({"period": period})
        if not doc:
            raise ArchiveNotFoundError(f"Monthly archive report for {period} was not found.")
        cur_status = doc.get("status")
        if cur_status == STATUS_ARCHIVED:
            raise ArchiveWorkflowConflict(f"Monthly report for {period} is already ARCHIVED.")
        if cur_status == STATUS_UPLOADING:
            raise ArchiveWorkflowConflict(f"Monthly report for {period} is currently UPLOADING.")
        if cur_status not in (STATUS_PENDING_APPROVAL, STATUS_FAILED, STATUS_APPROVED):
            raise ArchiveWorkflowConflict(
                f"Report status is {cur_status}; only PENDING_APPROVAL or FAILED reports can be approved directly. Regenerate rejected drafts first."
            )

        note = (remarks or "").strip() or "Approved by Administrator for immediate institutional Drive archive."
        mongo.db.monthly_archive_reports.update_one(
            {"period": period},
            {
                "$set": {
                    "status": STATUS_APPROVED,
                    "approval_mode": "admin_approved",
                    "approved_by": admin_email,
                    "approved_at": now_utc,
                    "auto_upload_eligible": True,
                    "updated_at": now_utc,
                },
                "$push": {
                    "approval_history": {
                        "action": "APPROVED",
                        "actor": admin_email,
                        "role": "admin",
                        "remarks": note,
                        "timestamp": now_utc.isoformat(),
                        "timestamp_ist": _fmt_ist(now_utc),
                    }
                },
            },
        )
        log_audit_event(
            actor=admin_email,
            actor_role="admin",
            action="MONTHLY_ARCHIVE_APPROVED",
            target_type="monthly_archive_report",
            target_id=period,
            remarks=note,
            ip_address=ip_address,
        )
        _notify_admins(
            title=f"Monthly Report Approved ({doc.get('month_label', period)})",
            message=f"{admin_email} approved {doc.get('filename', period)}. Initiating Google Drive upload now.",
        )

    return _execute_drive_upload(
        period=period,
        triggered_by=admin_email,
        trigger_role="admin",
        trigger_mode="admin_approved",
        reference_now=now_utc,
        ip_address=ip_address,
    )


def reject_monthly_report(
    period: str,
    admin_email: str,
    reason: str,
    reference_now: datetime | None = None,
    ip_address: str = "",
) -> dict:
    """Admin rejects a monthly report with mandatory reason; blocks automatic 5-day upload."""
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValueError("Rejection reason is mandatory.")

    now_utc = _now_utc(reference_now)
    with _archive_lock:
        doc = mongo.db.monthly_archive_reports.find_one({"period": period})
        if not doc:
            raise ArchiveNotFoundError(f"Monthly archive report for {period} was not found.")
        cur_status = doc.get("status")
        if cur_status == STATUS_ARCHIVED:
            raise ArchiveWorkflowConflict(f"Monthly report for {period} is already ARCHIVED and cannot be rejected.")
        if cur_status == STATUS_UPLOADING:
            raise ArchiveWorkflowConflict(f"Monthly report for {period} is currently UPLOADING.")

        mongo.db.monthly_archive_reports.update_one(
            {"period": period},
            {
                "$set": {
                    "status": STATUS_REJECTED,
                    "auto_upload_eligible": False,
                    "rejected_by": admin_email,
                    "rejected_at": now_utc,
                    "rejection_reason": clean_reason,
                    "updated_at": now_utc,
                },
                "$push": {
                    "approval_history": {
                        "action": "REJECTED",
                        "actor": admin_email,
                        "role": "admin",
                        "remarks": clean_reason,
                        "timestamp": now_utc.isoformat(),
                        "timestamp_ist": _fmt_ist(now_utc),
                    }
                },
            },
        )
        updated = mongo.db.monthly_archive_reports.find_one({"period": period})
        month_label = doc.get("month_label", period)

        log_audit_event(
            actor=admin_email,
            actor_role="admin",
            action="MONTHLY_ARCHIVE_REJECTED",
            target_type="monthly_archive_report",
            target_id=period,
            remarks=clean_reason,
            ip_address=ip_address,
        )
        _notify_admins(
            title=f"Monthly Report Rejected ({month_label})",
            message=(
                f"{admin_email} rejected the {month_label} monthly report. "
                f"Automatic Drive upload is disabled. Reason: {clean_reason}"
            ),
            email_subject=f"GBH Monthly Report Rejected – {month_label}",
            email_html=(
                f"<p>The monthly report for <strong>{esc(month_label)}</strong> was rejected by "
                f"<strong>{esc(admin_email)}</strong>.</p>"
                f"<p><strong>Rejection Reason:</strong> {esc(clean_reason)}</p>"
                f"<p>Automatic upload after 5 days has been disabled. An authorized Administrator must regenerate and approve the draft before archiving.</p>"
            ),
        )
        return serialize_archive_doc(updated)


def retry_failed_upload(
    period: str,
    actor_email: str,
    actor_role: str = "admin",
    reference_now: datetime | None = None,
    ip_address: str = "",
) -> dict:
    """Retry Google Drive upload cleanly for FAILED or APPROVED reports without duplicating files."""
    with _archive_lock:
        doc = mongo.db.monthly_archive_reports.find_one({"period": period})
        if not doc:
            raise ArchiveNotFoundError(f"Monthly archive report for {period} was not found.")
        cur_status = doc.get("status")
        if cur_status == STATUS_ARCHIVED:
            return serialize_archive_doc(doc)
        if cur_status not in (STATUS_FAILED, STATUS_APPROVED):
            raise ArchiveWorkflowConflict(
                f"Only FAILED or APPROVED reports can retry Drive upload (current status: {cur_status})."
            )
    return _execute_drive_upload(
        period=period,
        triggered_by=actor_email,
        trigger_role=actor_role,
        trigger_mode="manual_retry" if actor_role == "admin" else "auto_retry",
        reference_now=reference_now,
        ip_address=ip_address,
    )


def run_scheduler_tick(
    reference_now: datetime | None = None,
    ensure_target_period: str | None = None,
    triggered_by: str = "GITHUB_ACTIONS_SCHEDULER",
    ip_address: str = "",
) -> dict:
    """
    Idempotent external-scheduler sweep executed by GitHub Actions (6:00 AM IST daily / on 1st):
      1. Ensures a draft exists for the previous calendar month (IST) — recovers even if day-1 missed due to downtime.
      2. Sends reminder notification if any PENDING_APPROVAL report is within MONTHLY_ARCHIVE_REMINDER_HOURS of deadline.
      3. Automatically releases & uploads any PENDING_APPROVAL report past its 5-day deadline (NEVER REJECTED reports!).
      4. Retries transient FAILED uploads that were already approved / auto-released (up to max auto retries).
    """
    now_utc = _now_utc(reference_now)
    target_period = ensure_target_period or get_previous_calendar_period(now_utc)
    reminder_window = timedelta(hours=max(1, int(Config.MONTHLY_ARCHIVE_REMINDER_HOURS)))
    max_retries = max(1, int(Config.MONTHLY_ARCHIVE_MAX_UPLOAD_RETRIES))

    actions = {
        "checked_at_utc": now_utc.isoformat(),
        "checked_at_ist": _fmt_ist(now_utc),
        "target_previous_period": target_period,
        "generated_period": None,
        "reminders_sent": [],
        "auto_uploaded": [],
        "retried": [],
        "skipped_rejected": [],
    }

    # Step 1: Ensure previous calendar month report has been initiated (recovery & day-1 trigger)
    # In production (reference_now is None), also backfill any completed historical billing periods
    # that moved to history without an archive draft yet.
    periods_to_ensure = [target_period]
    if reference_now is None:
        current_local_period = now_utc.astimezone(LOCAL_TZ).strftime("%Y-%m")
        for bp in mongo.db.billing_periods.find({"status": "completed"}, {"period": 1}):
            p = bp.get("period")
            if p and p < current_local_period and p not in periods_to_ensure:
                periods_to_ensure.append(p)

    for ensure_p in periods_to_ensure:
        existing_target = mongo.db.monthly_archive_reports.find_one({"period": ensure_p}, {"status": 1})
        if not existing_target or existing_target.get("status") == STATUS_SCHEDULED:
            _, created = generate_monthly_archive_report(
                period=ensure_p,
                triggered_by=triggered_by,
                actor_role="system",
                regenerate=False,
                reference_now=reference_now,
                ip_address=ip_address,
            )
            if created and ensure_p == target_period:
                actions["generated_period"] = ensure_p

    # Step 2: Check all pending approvals for reminders OR expired 5-day deadline
    pending_docs = list(mongo.db.monthly_archive_reports.find({"status": STATUS_PENDING_APPROVAL}))
    for doc in pending_docs:
        p = doc["period"]
        deadline = as_utc(doc.get("approval_deadline_at"))
        if not deadline:
            continue

        if now_utc >= deadline:
            if not doc.get("auto_upload_eligible", True):
                continue
            # 5-day deadline elapsed with no approval or rejection -> Auto-release & upload!
            mongo.db.monthly_archive_reports.update_one(
                {"period": p, "status": STATUS_PENDING_APPROVAL},
                {
                    "$set": {
                        "status": STATUS_APPROVED,
                        "approval_mode": "auto_timeout",
                        "approved_by": "SYSTEM_AUTO_RELEASE",
                        "approved_at": now_utc,
                        "updated_at": now_utc,
                    },
                    "$push": {
                        "approval_history": {
                            "action": "AUTO_APPROVED_DEADLINE_EXPIRED",
                            "actor": triggered_by,
                            "role": "system",
                            "remarks": f"5-day admin approval window expired at {_fmt_ist(deadline)}; automatically released for Google Drive archive.",
                            "timestamp": now_utc.isoformat(),
                            "timestamp_ist": _fmt_ist(now_utc),
                        }
                    },
                },
            )
            log_audit_event(
                actor=triggered_by,
                actor_role="system",
                action="MONTHLY_ARCHIVE_AUTO_RELEASED",
                target_type="monthly_archive_report",
                target_id=p,
                remarks=f"5-day approval deadline expired ({_fmt_ist(deadline)}); automatic Drive upload started.",
                ip_address=ip_address,
            )
            res_doc = _execute_drive_upload(
                period=p,
                triggered_by=triggered_by,
                trigger_role="system",
                trigger_mode="auto_timeout",
                reference_now=now_utc,
                ip_address=ip_address,
            )
            actions["auto_uploaded"].append({"period": p, "status": res_doc.get("status")})
        elif doc.get("reminder_sent_at") is None and (deadline - now_utc) <= reminder_window:
            mongo.db.monthly_archive_reports.update_one(
                {"period": p, "reminder_sent_at": None},
                {"$set": {"reminder_sent_at": now_utc, "updated_at": now_utc}},
            )
            month_label = doc.get("month_label", p)
            hours_left = max(1, int((deadline - now_utc).total_seconds() // 3600))
            _notify_admins(
                title=f"Reminder: Monthly Report Approval Deadline Approaching ({month_label})",
                message=(
                    f"{doc.get('filename', p)} will be automatically archived to Google Drive in ~{hours_left}h "
                    f"(Deadline: {_fmt_ist(deadline)}). Approve now or reject with reason if changes are needed."
                ),
                email_subject=f"REMINDER: GBH Monthly Report Approval Deadline – {month_label}",
                email_html=(
                    f"<p>This is an automated reminder that the approval window for <strong>{esc(month_label)}</strong> "
                    f"(<code>{esc(doc.get('filename', p))}</code>) expires on <strong>{esc(_fmt_ist(deadline))}</strong>.</p>"
                    f"<p>If no action is taken before the deadline, the system will automatically upload this report to Google Drive.</p>"
                ),
            )
            actions["reminders_sent"].append(p)

    # Record skipped REJECTED reports for visibility (never auto-uploaded)
    for rej in mongo.db.monthly_archive_reports.find({"status": STATUS_REJECTED}, {"period": 1}):
        actions["skipped_rejected"].append(rej["period"])

    # Step 3: Recover failed uploads for already-approved / auto-released reports
    failed_docs = list(
        mongo.db.monthly_archive_reports.find({
            "status": STATUS_FAILED,
            "approved_at": {"$ne": None},
            "auto_upload_eligible": True,
            "retry_count": {"$lt": max_retries},
        })
    )
    for fdoc in failed_docs:
        p = fdoc["period"]
        res_doc = retry_failed_upload(
            period=p,
            actor_email=triggered_by,
            actor_role="system",
            reference_now=now_utc,
            ip_address=ip_address,
        )
        actions["retried"].append({"period": p, "status": res_doc.get("status")})

    return actions
