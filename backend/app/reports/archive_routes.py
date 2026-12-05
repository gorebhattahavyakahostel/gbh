"""
Protected REST API Routes for Automated Monthly Institutional PDF Reports & Google Drive Archiving.
"""

import hmac
import io
from datetime import datetime
from flask import Blueprint, g, request, send_file

from app.config import Config
from app.extensions import mongo
from app.audit.service import log_audit_event
from app.common.auth_middleware import jwt_required, roles_required
from app.common.response import error_response, success_response
from app.common.timezone import is_valid_period
from app.reports.drive_service import get_drive_config_summary
from app.reports.archive_service import (
    ArchiveNotFoundError,
    ArchiveWorkflowConflict,
    approve_and_upload_report,
    build_expenses_archive_filename,
    generate_monthly_archive_report,
    get_previous_calendar_period,
    reject_monthly_report,
    retry_failed_upload,
    run_scheduler_tick,
    serialize_archive_doc,
)
from app.reports.monthly_archive_pdf import generate_monthly_expenses_archive_pdf

monthly_archives_bp = Blueprint("monthly_archives", __name__)


def _parse_optional_ref_now(raw_val: str | None):
    if not raw_val:
        return None
    try:
        return datetime.fromisoformat(str(raw_val).replace("Z", "+00:00"))
    except ValueError:
        return None


@monthly_archives_bp.route("", methods=["GET"])
@jwt_required
@roles_required("admin")
def list_monthly_archives():
    """List all monthly archive reports (metadata only) and Drive configuration health."""
    year_filter = (request.args.get("year") or "").strip()
    status_filter = (request.args.get("status") or "").strip().upper()

    query = {}
    if year_filter and year_filter.lower() != "all":
        try:
            query["year"] = int(year_filter)
        except ValueError:
            return error_response("Invalid year filter.", 400)
    if status_filter and status_filter != "ALL":
        query["status"] = status_filter

    cursor = mongo.db.monthly_archive_reports.find(query, {"pdf_binary": 0, "expenses_pdf_binary": 0}).sort([("period", -1)])
    reports = [serialize_archive_doc(doc) for doc in cursor]

    recent_uploaded = [
        serialize_archive_doc(doc)
        for doc in mongo.db.monthly_archive_reports.find(
            {"status": "ARCHIVED"},
            {"pdf_binary": 0, "expenses_pdf_binary": 0},
        ).sort([("period", -1)]).limit(3)
    ]

    years = sorted(
        {doc["year"] for doc in mongo.db.monthly_archive_reports.find({}, {"year": 1}) if doc.get("year")},
        reverse=True,
    )

    return success_response({
        "reports": reports,
        "recent_uploaded": recent_uploaded,
        "years": years,
        "previous_calendar_period": get_previous_calendar_period(),
        "approval_window_days": int(Config.MONTHLY_ARCHIVE_APPROVAL_DAYS),
        "drive_config": get_drive_config_summary(),
    })


@monthly_archives_bp.route("/<period>", methods=["GET"])
@jwt_required
@roles_required("admin")
def get_monthly_archive_detail(period):
    """Retrieve full status, approval history, and upload attempts for a specific period ('YYYY-MM')."""
    if not is_valid_period(period):
        return error_response("Invalid period format. Expected YYYY-MM.", 400)

    doc = mongo.db.monthly_archive_reports.find_one({"period": period}, {"pdf_binary": 0, "expenses_pdf_binary": 0})
    if not doc:
        return error_response(f"Monthly archive report for {period} not found.", 404)
    return success_response(serialize_archive_doc(doc))


@monthly_archives_bp.route("/<period>/preview", methods=["GET"])
@jwt_required
@roles_required("admin")
def preview_monthly_archive_pdf(period):
    """Stream generated monthly PDF inline for authorized Admin preview."""
    return _serve_monthly_archive_pdf(period, as_attachment=False)


@monthly_archives_bp.route("/<period>/download", methods=["GET"])
@jwt_required
@roles_required("admin")
def download_monthly_archive_pdf(period):
    """Download generated monthly PDF for authorized Admin."""
    return _serve_monthly_archive_pdf(period, as_attachment=True)


def _serve_monthly_archive_pdf(period: str, as_attachment: bool):
    if not is_valid_period(period):
        return error_response("Invalid period format. Expected YYYY-MM.", 400)

    doc = mongo.db.monthly_archive_reports.find_one({"period": period})
    if not doc:
        return error_response(f"Monthly archive report for {period} not found.", 404)

    doc_type = (request.args.get("doc") or "report").strip().lower()
    if doc_type in ("expense", "expenses"):
        exp_raw = doc.get("expenses_pdf_binary")
        pdf_bytes = bytes(exp_raw) if exp_raw else generate_monthly_expenses_archive_pdf(period)
        filename = doc.get("expenses_filename") or build_expenses_archive_filename(period)
    else:
        if not doc.get("pdf_binary"):
            return error_response(f"Generated PDF is not available yet for {period}.", 404)
        pdf_bytes = bytes(doc["pdf_binary"])
        filename = doc.get("filename") or f"GBH_Report_{period}.pdf"
    admin_email = g.current_user["email"]

    log_audit_event(
        actor=admin_email,
        actor_role="admin",
        action="MONTHLY_ARCHIVE_DOWNLOADED" if as_attachment else "MONTHLY_ARCHIVE_PREVIEWED",
        target_type="monthly_archive_report",
        target_id=period,
        ip_address=request.remote_addr or "",
    )

    return send_file(
        io.BytesIO(pdf_bytes),
        as_attachment=as_attachment,
        download_name=filename,
        mimetype="application/pdf",
    )


@monthly_archives_bp.route("/generate", methods=["POST"])
@jwt_required
@roles_required("admin")
def admin_generate_monthly_archive():
    """Automated-only in production: manual draft generation is disabled outside test environments."""
    from flask import current_app
    if not current_app.config.get("TESTING"):
        return error_response(
            "Manual draft generation is disabled. Archive PDFs generate automatically once the billing month closes into read-only history.",
            403,
        )

    data = request.get_json(silent=True) or {}
    period = (data.get("period") or get_previous_calendar_period()).strip()
    regenerate = bool(data.get("regenerate", False))

    if not is_valid_period(period):
        return error_response("Invalid period format. Expected YYYY-MM.", 400)

    try:
        doc, created = generate_monthly_archive_report(
            period=period,
            triggered_by=g.current_user["email"],
            actor_role="admin",
            regenerate=regenerate,
            ip_address=request.remote_addr or "",
        )
    except ArchiveWorkflowConflict as exc:
        return error_response(str(exc), 409)
    except Exception as exc:
        return error_response(f"Failed generating monthly archive report: {exc}", 500)

    msg = (
        f"Monthly report draft for {doc.get('month_label', period)} generated and ready for approval."
        if created
        else f"Monthly report for {doc.get('month_label', period)} already exists ({doc.get('status')})."
    )
    return success_response(doc, msg, 201 if created else 200)


@monthly_archives_bp.route("/<period>/approve", methods=["POST"])
@jwt_required
@roles_required("admin")
def admin_approve_monthly_archive(period):
    """APPROVE & UPLOAD NOW: Admin approves the report and triggers immediate verified Drive upload."""
    if not is_valid_period(period):
        return error_response("Invalid period format. Expected YYYY-MM.", 400)

    data = request.get_json(silent=True) or {}
    remarks = (data.get("remarks") or "").strip()

    try:
        res_doc = approve_and_upload_report(
            period=period,
            admin_email=g.current_user["email"],
            remarks=remarks,
            ip_address=request.remote_addr or "",
        )
    except ArchiveNotFoundError as exc:
        return error_response(str(exc), 404)
    except ArchiveWorkflowConflict as exc:
        return error_response(str(exc), 409)

    if res_doc.get("status") == "ARCHIVED":
        return success_response(
            res_doc,
            f"Report for {res_doc.get('month_label', period)} approved, uploaded, and verified in Google Drive.",
        )
    return success_response(
        res_doc,
        f"Report approved, but Google Drive upload failed: {res_doc.get('last_error', 'Unknown error')}. You can retry without duplicating files.",
    )


@monthly_archives_bp.route("/<period>/reject", methods=["POST"])
@jwt_required
@roles_required("admin")
def admin_reject_monthly_archive(period):
    """REJECT WITH REASON: Admin rejects report and disables automatic 5-day upload."""
    if not is_valid_period(period):
        return error_response("Invalid period format. Expected YYYY-MM.", 400)

    data = request.get_json(silent=True) or {}
    reason = (data.get("reason") or "").strip()

    try:
        res_doc = reject_monthly_report(
            period=period,
            admin_email=g.current_user["email"],
            reason=reason,
            ip_address=request.remote_addr or "",
        )
    except ValueError as exc:
        return error_response(str(exc), 400)
    except ArchiveNotFoundError as exc:
        return error_response(str(exc), 404)
    except ArchiveWorkflowConflict as exc:
        return error_response(str(exc), 409)

    return success_response(
        res_doc,
        f"Report for {res_doc.get('month_label', period)} rejected. Automatic Drive upload disabled.",
    )


@monthly_archives_bp.route("/<period>/retry-upload", methods=["POST"])
@jwt_required
@roles_required("admin")
def admin_retry_archive_upload(period):
    """Retry Google Drive upload for FAILED or APPROVED reports without creating duplicate files."""
    if not is_valid_period(period):
        return error_response("Invalid period format. Expected YYYY-MM.", 400)

    try:
        res_doc = retry_failed_upload(
            period=period,
            actor_email=g.current_user["email"],
            actor_role="admin",
            ip_address=request.remote_addr or "",
        )
    except ArchiveNotFoundError as exc:
        return error_response(str(exc), 404)
    except ArchiveWorkflowConflict as exc:
        return error_response(str(exc), 409)

    if res_doc.get("status") == "ARCHIVED":
        return success_response(
            res_doc,
            f"Google Drive upload retry succeeded for {res_doc.get('month_label', period)}.",
        )
    return error_response(
        f"Google Drive upload retry failed: {res_doc.get('last_error', 'Unknown error')}",
        502,
    )


@monthly_archives_bp.route("/scheduler/tick", methods=["POST"])
def external_scheduler_tick():
    """
    External scheduler endpoint (e.g. GitHub Actions at 6:00 AM IST).
    Requires `X-Scheduler-Secret` matching backend `SCHEDULER_SECRET`.
    Can also be invoked by an authenticated Admin JWT (with Authorization header).
    """
    provided_secret = (request.headers.get("X-Scheduler-Secret") or "").strip()
    configured_secret = (Config.SCHEDULER_SECRET or "").strip()
    triggered_by = "GITHUB_ACTIONS_SCHEDULER"

    if provided_secret:
        if not configured_secret:
            return error_response("Scheduler endpoint unavailable: SCHEDULER_SECRET is not configured on backend.", 503)
        if not hmac.compare_digest(provided_secret, configured_secret):
            return error_response("Unauthorized: Invalid scheduler secret.", 401)
    else:
        # Admin fallback: run the same checks as every other Admin endpoint (account still
        # active, role from the database, token not revoked by a password change). Decoding the
        # token alone accepted tokens of deactivated admins and revoked sessions.
        if not request.headers.get("Authorization", "").startswith("Bearer "):
            return error_response("Unauthorized: Missing X-Scheduler-Secret or Admin Bearer token.", 401)
        denied = jwt_required(roles_required("admin")(lambda: None))()
        if denied is not None:
            return denied
        triggered_by = g.current_user["email"]

    data = request.get_json(silent=True) or {}
    target_period = (data.get("target_period") or "").strip() or None
    if target_period and not is_valid_period(target_period):
        return error_response("Invalid target_period format. Expected YYYY-MM.", 400)

    # Optional simulated clock override ONLY allowed in TESTING mode or by Admin explicitly
    ref_now = None
    if data.get("reference_now"):
        from flask import current_app
        if current_app.config.get("TESTING") or triggered_by != "GITHUB_ACTIONS_SCHEDULER":
            ref_now = _parse_optional_ref_now(data.get("reference_now"))

    result = run_scheduler_tick(
        reference_now=ref_now,
        ensure_target_period=target_period,
        triggered_by=triggered_by,
        ip_address=request.remote_addr or "",
    )
    return success_response(result, "Monthly archive scheduler sweep completed.")
