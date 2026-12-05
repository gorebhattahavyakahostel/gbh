import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
import pytest

from app.config import Config
from app.extensions import mongo
from app.reports import archive_service, drive_service


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


class _FakeResp:
    def __init__(self, status_code: int, payload: dict = None, text: str = ""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text or json.dumps(self._payload)

    def json(self):
        return self._payload


class FakeGoogleDriveServer:
    """In-memory Drive v3 REST simulator to test folder tree creation, idempotent retries, and verification."""

    def __init__(self):
        self.files = {}  # id -> dict
        self._seq = 100
        self.fail_next_uploads = 0
        self.upload_posts = 0
        self.upload_patches = 0

    def _next_id(self, prefix="drv"):
        self._seq += 1
        return f"{prefix}_{self._seq}"

    def _extract_pdf_bytes(self, multipart_body: bytes) -> bytes:
        marker = b"Content-Type: application/pdf\r\n\r\n"
        idx = multipart_body.find(marker)
        assert idx != -1, "Multipart upload missing application/pdf part"
        tail = multipart_body[idx + len(marker):]
        end_idx = tail.rfind(b"\r\n--gbh_drive_")
        return tail[:end_idx] if end_idx != -1 else tail

    def _parse_metadata(self, multipart_body: bytes) -> dict:
        marker = b"Content-Type: application/json; charset=UTF-8\r\n\r\n"
        idx = multipart_body.find(marker)
        tail = multipart_body[idx + len(marker):]
        end_idx = tail.find(b"\r\n--gbh_drive_")
        return json.loads(tail[:end_idx].decode("utf-8"))

    def post(self, url, headers=None, params=None, data=None, json=None, timeout=30):
        if "oauth2.googleapis.com/token" in url:
            return _FakeResp(200, {"access_token": "fake_drive_token", "expires_in": 3600})

        if url == drive_service.DRIVE_FILES_URI:
            fid = self._next_id("fld")
            doc = {
                "id": fid,
                "name": json["name"],
                "mimeType": json["mimeType"],
                "parents": json.get("parents", []),
                "trashed": False,
            }
            self.files[fid] = doc
            return _FakeResp(201, {"id": fid, "name": doc["name"]})

        if url == drive_service.DRIVE_UPLOAD_URI:
            self.upload_posts += 1
            if self.fail_next_uploads > 0:
                self.fail_next_uploads -= 1
                return _FakeResp(503, {"error": "Transient Drive 503"}, text="Service Unavailable")
            meta = self._parse_metadata(data)
            pdf_bytes = self._extract_pdf_bytes(data)
            fid = self._next_id("pdf")
            md5 = hashlib.md5(pdf_bytes).hexdigest()
            doc = {
                "id": fid,
                "name": meta["name"],
                "mimeType": "application/pdf",
                "parents": meta.get("parents", []),
                "size": str(len(pdf_bytes)),
                "md5Checksum": md5,
                "webViewLink": f"https://drive.google.com/file/d/{fid}/view",
                "trashed": False,
                "content": pdf_bytes,
            }
            self.files[fid] = doc
            return _FakeResp(200, {k: v for k, v in doc.items() if k != "content"})

        return _FakeResp(404, {"error": f"Unknown URL {url}"})

    def patch(self, url, headers=None, params=None, data=None, timeout=30):
        if url.startswith(drive_service.DRIVE_UPLOAD_URI + "/"):
            self.upload_patches += 1
            if self.fail_next_uploads > 0:
                self.fail_next_uploads -= 1
                return _FakeResp(503, {"error": "Transient Drive PATCH 503"}, text="Service Unavailable")
            fid = url.rsplit("/", 1)[-1]
            meta = self._parse_metadata(data)
            pdf_bytes = self._extract_pdf_bytes(data)
            md5 = hashlib.md5(pdf_bytes).hexdigest()
            existing = self.files.get(fid, {"id": fid, "parents": [], "trashed": False})
            existing.update({
                "name": meta["name"],
                "mimeType": "application/pdf",
                "size": str(len(pdf_bytes)),
                "md5Checksum": md5,
                "webViewLink": f"https://drive.google.com/file/d/{fid}/view",
                "content": pdf_bytes,
            })
            self.files[fid] = existing
            return _FakeResp(200, {k: v for k, v in existing.items() if k != "content"})
        return _FakeResp(404, {})

    def get(self, url, headers=None, params=None, timeout=30):
        if url == drive_service.DRIVE_FILES_URI:
            q = (params or {}).get("q", "")
            name_m = re.search(r"name = '([^']+)'", q)
            parent_m = re.search(r"'([^']+)' in parents", q)
            mime_m = re.search(r"mimeType = '([^']+)'", q)
            matches = []
            for f in self.files.values():
                if f.get("trashed"):
                    continue
                if name_m and f["name"] != name_m.group(1):
                    continue
                if parent_m and parent_m.group(1) not in f.get("parents", []):
                    continue
                if mime_m and f.get("mimeType") != mime_m.group(1):
                    continue
                matches.append({k: v for k, v in f.items() if k != "content"})
            return _FakeResp(200, {"files": matches})

        if url.startswith(drive_service.DRIVE_FILES_URI + "/"):
            fid = url.rsplit("/", 1)[-1]
            f = self.files.get(fid)
            if not f:
                return _FakeResp(404, {"error": "Not found"})
            return _FakeResp(200, {k: v for k, v in f.items() if k != "content"})

        return _FakeResp(404, {})


@pytest.fixture
def fake_drive_and_config(monkeypatch, app):
    fake_drive = FakeGoogleDriveServer()
    monkeypatch.setattr(drive_service, "requests", fake_drive)
    monkeypatch.setattr(Config, "GOOGLE_DRIVE_ENABLED", True)
    monkeypatch.setattr(Config, "GOOGLE_DRIVE_FOLDER_NAME", "GBH_INSTITUTIONAL_ARCHIVE")
    monkeypatch.setattr(Config, "GOOGLE_DRIVE_PARENT_FOLDER_ID", "")
    monkeypatch.setattr(Config, "GOOGLE_DRIVE_SHARED_DRIVE_ID", "")
    monkeypatch.setattr(Config, "GOOGLE_OAUTH_CLIENT_ID", "test-client-id")
    monkeypatch.setattr(Config, "GOOGLE_OAUTH_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setattr(Config, "GOOGLE_OAUTH_REFRESH_TOKEN", "test-refresh-token")
    monkeypatch.setattr(Config, "SCHEDULER_SECRET", "super-secret-scheduler-token")
    monkeypatch.setattr(Config, "MONTHLY_ARCHIVE_APPROVAL_DAYS", 5)

    orig_archives = list(mongo.db.monthly_archive_reports.find({}))
    yield fake_drive

    mongo.db.monthly_archive_reports.delete_many({})
    if orig_archives:
        mongo.db.monthly_archive_reports.insert_many(orig_archives)
    mongo.db.monthly_expenses.delete_many({"billing_period": {"$in": ["2028-10", "2028-11", "2028-12"]}})
    mongo.db.reductions.delete_many({"billing_period": {"$in": ["2028-10", "2028-11", "2028-12"]}})


def test_monthly_report_generation_period_isolation_and_secure_bill_refs(client, admin_token, fake_drive_and_config):
    """
    Scenarios 1 & 2:
    - Generates comprehensive PDF for the previous calendar month with PENDING_APPROVAL and 5-day IST deadline.
    - Strictly includes only previous-month records, accurate totals, and secure bill refs (no UPLOAD_DIR leaks).
    """
    now_utc = datetime.now(timezone.utc)
    # Seed records exclusively in 2028-11 vs another month 2028-10
    mongo.db.monthly_expenses.insert_many([
        {
            "session_id": "MS-202811-206-TEST1",
            "room_number": 206,
            "billing_period": "2028-11",
            "month": 11,
            "year": 2028,
            "expense_date": "2028-11-12",
            "category": "Provisions",
            "description": "November Rice Bags",
            "vendor": "Havyaka Agro Store",
            "amount": 1500.0,
            "attachment": {
                "original_filename": "nov_rice_bill.pdf",
                "stored_filename": "secret_internal_uuid_999.pdf",
                "ext": "pdf",
            },
            "created_by": "rep206@gbh.local",
            "created_at": now_utc,
        },
        {
            "session_id": "MS-202810-205-OTHER",
            "room_number": 205,
            "billing_period": "2028-10",
            "month": 10,
            "year": 2028,
            "expense_date": "2028-10-15",
            "category": "Milk",
            "description": "October Excluded Milk",
            "amount": 900.0,
            "created_by": "rep205@gbh.local",
            "created_at": now_utc,
        },
    ])
    mongo.db.reductions.insert_one({
        "student_id": "GBH-TEST-102A",
        "student_name": "Shrikrishna Hegde",
        "billing_period": "2028-11",
        "from_date": "2028-11-05",
        "to_date": "2028-11-10",
        "total_days": 4,
        "reason": "Home visit",
        "status": "approved",
        "submitted_at": datetime(2028, 11, 4, 8, 0, tzinfo=timezone.utc),
    })

    # Dec 1, 2028 at 6:00 AM IST == 2028-12-01T00:30:00Z -> Previous calendar month = 2028-11
    res = client.post(
        "/api/v1/monthly-archives/scheduler/tick",
        headers={"X-Scheduler-Secret": "super-secret-scheduler-token"},
        json={"reference_now": "2028-12-01T00:30:00+00:00"},
    )
    assert res.status_code == 200
    tick_data = res.get_json()["data"]
    assert tick_data["generated_period"] == "2028-11"

    detail = client.get("/api/v1/monthly-archives/2028-11", headers=_auth(admin_token))
    assert detail.status_code == 200
    doc = detail.get_json()["data"]
    assert doc["status"] == "PENDING_APPROVAL"
    assert doc["filename"] == "GBH_Report_November_2028.pdf"
    assert doc["report_summary"]["expense_count"] == 1
    assert doc["report_summary"]["total_expenses"] == 1500.0
    assert doc["report_summary"]["uploaded_bills_count"] == 1
    assert doc["report_summary"]["reductions_count"] >= 1
    # Verify approval window = exactly 5 days
    gen_dt = datetime.fromisoformat(doc["generated_at"])
    due_dt = datetime.fromisoformat(doc["approval_deadline_at"])
    assert (due_dt - gen_dt) == timedelta(days=5)

    # Preview & download return valid PDF and never leak stored_filename or private upload path
    raw_doc = mongo.db.monthly_archive_reports.find_one({"period": "2028-11"})
    pdf_bytes = bytes(raw_doc["pdf_binary"])
    assert pdf_bytes.startswith(b"%PDF")
    assert b"secret_internal_uuid_999.pdf" not in pdf_bytes
    assert b"October Excluded Milk" not in pdf_bytes

    r_prev = client.get("/api/v1/monthly-archives/2028-11/preview", headers=_auth(admin_token))
    assert r_prev.status_code == 200 and r_prev.mimetype == "application/pdf"
    r_dl = client.get("/api/v1/monthly-archives/2028-11/download", headers=_auth(admin_token))
    assert r_dl.status_code == 200 and r_dl.mimetype == "application/pdf"


def test_admin_approve_before_deadline_uploads_to_hierarchy_and_prevents_duplicates(client, admin_token, fake_drive_and_config):
    """
    Scenarios 3, 8, & 10:
    - Admin approves before 5-day deadline -> immediate upload to GBH_INSTITUTIONAL_ARCHIVE/2028/November/GBH_Report_November_2028.pdf.
    - Duplicate monthly trigger produces zero duplicate DB records.
    - Archived report provides authorized Drive link and cannot be overwritten.
    """
    r_gen1 = client.post(
        "/api/v1/monthly-archives/generate",
        headers=_auth(admin_token),
        json={"period": "2028-11"},
    )
    assert r_gen1.status_code == 201

    # Duplicate trigger without regenerate=True returns existing doc (no duplicate report)
    r_gen2 = client.post(
        "/api/v1/monthly-archives/generate",
        headers=_auth(admin_token),
        json={"period": "2028-11"},
    )
    assert r_gen2.status_code == 200
    assert mongo.db.monthly_archive_reports.count_documents({"period": "2028-11"}) == 1

    # Admin clicks APPROVE & UPLOAD NOW
    r_app = client.post(
        "/api/v1/monthly-archives/2028-11/approve",
        headers=_auth(admin_token),
        json={"remarks": "Reviewed and approved by Warden"},
    )
    assert r_app.status_code == 200
    archived = r_app.get_json()["data"]
    assert archived["status"] == "ARCHIVED"
    assert archived["drive_folder_path"] == "GBH_INSTITUTIONAL_ARCHIVE/2028/November"
    assert archived["drive_file_name"] == "GBH_Report_November_2028.pdf"
    assert archived["drive_file_id"] in fake_drive_and_config.files
    assert archived["drive_web_view_link"].startswith("https://drive.google.com/file/d/")

    # Attempting to overwrite already ARCHIVED report -> 409 Conflict
    r_over = client.post(
        "/api/v1/monthly-archives/generate",
        headers=_auth(admin_token),
        json={"period": "2028-11", "regenerate": True},
    )
    assert r_over.status_code == 409


def test_five_day_auto_upload_and_rejection_protection(client, admin_token, fake_drive_and_config):
    """
    Scenarios 4, 5, & 7:
    - Scheduler recovers missed generation if backend was sleeping on Dec 1 (called Dec 2 -> still generates Nov report).
    - Sends deadline reminder inside 24h window before Day 6.
    - If Admin does nothing for 5 days -> automatic upload executes after deadline (ARCHIVED).
    - If Admin rejects -> auto-upload after 5 days is strictly skipped (stays REJECTED).
    """
    # Scenario 7: Backend was sleeping Dec 1; scheduler runs Dec 2 -> recovers 2028-11 generation
    r_rec = client.post(
        "/api/v1/monthly-archives/scheduler/tick",
        headers={"X-Scheduler-Secret": "super-secret-scheduler-token"},
        json={"reference_now": "2028-12-02T00:30:00+00:00"},
    )
    assert r_rec.status_code == 200
    assert r_rec.get_json()["data"]["generated_period"] == "2028-11"

    # Reminder triggers within 24 hours of 5-day deadline (Dec 6 12:30 PM -> Dec 7 00:30 UTC is > 5d, check Dec 6 08:00 IST)
    r_rem = client.post(
        "/api/v1/monthly-archives/scheduler/tick",
        headers={"X-Scheduler-Secret": "super-secret-scheduler-token"},
        json={"reference_now": "2028-12-06T03:00:00+00:00"},
    )
    assert r_rem.status_code == 200
    assert "2028-11" in r_rem.get_json()["data"]["reminders_sent"]

    # Scenario 4: Administrator does nothing -> Dec 7 (past 5 days from Dec 2) -> Auto-uploaded!
    r_auto = client.post(
        "/api/v1/monthly-archives/scheduler/tick",
        headers={"X-Scheduler-Secret": "super-secret-scheduler-token"},
        json={"reference_now": "2028-12-07T01:00:00+00:00"},
    )
    assert r_auto.status_code == 200
    assert any(x["period"] == "2028-11" and x["status"] == "ARCHIVED" for x in r_auto.get_json()["data"]["auto_uploaded"])

    # Scenario 5: Reject a separate month (2028-10) -> must NEVER auto-upload even past 5 days
    archive_service.generate_monthly_archive_report(
        period="2028-10",
        triggered_by="GITHUB_ACTIONS_SCHEDULER",
        reference_now=datetime(2028, 11, 1, 0, 30, tzinfo=timezone.utc),
    )
    r_rej = client.post(
        "/api/v1/monthly-archives/2028-10/reject",
        headers=_auth(admin_token),
        json={"reason": "Missing verified plumber receipt for October"},
    )
    assert r_rej.status_code == 200
    assert r_rej.get_json()["data"]["status"] == "REJECTED"

    r_after = client.post(
        "/api/v1/monthly-archives/scheduler/tick",
        headers={"X-Scheduler-Secret": "super-secret-scheduler-token"},
        json={"reference_now": "2028-11-10T00:30:00+00:00"},
    )
    assert r_after.status_code == 200
    assert "2028-10" in r_after.get_json()["data"]["skipped_rejected"]
    assert mongo.db.monthly_archive_reports.find_one({"period": "2028-10"})["status"] == "REJECTED"


def test_upload_failure_retry_without_duplicates_and_rbac(client, admin_token, active_rep_token, student1_token, fake_drive_and_config):
    """
    Scenarios 6 & 9:
    - When Google Drive upload fails temporarily -> status becomes FAILED; retry succeeds without duplicate Drive files.
    - Non-admin users (mess representative, student) and invalid scheduler secrets are strictly denied.
    """
    # Scenario 9: Security / RBAC enforcement
    client.post(
        "/api/v1/monthly-archives/generate",
        headers=_auth(admin_token),
        json={"period": "2028-12"},
    )

    for bad_token in (active_rep_token, student1_token):
        assert client.get("/api/v1/monthly-archives", headers=_auth(bad_token)).status_code == 403
        assert client.get("/api/v1/monthly-archives/2028-12/preview", headers=_auth(bad_token)).status_code == 403
        assert client.post("/api/v1/monthly-archives/2028-12/approve", headers=_auth(bad_token)).status_code == 403
        assert client.post("/api/v1/monthly-archives/2028-12/reject", headers=_auth(bad_token), json={"reason": "x"}).status_code == 403

    r_bad_secret = client.post(
        "/api/v1/monthly-archives/scheduler/tick",
        headers={"X-Scheduler-Secret": "wrong-secret"},
    )
    assert r_bad_secret.status_code == 401

    # Scenario 6: Simulate transient Drive failure on first upload, then clean retry
    fake_drive_and_config.fail_next_uploads = 1
    r_fail = client.post(
        "/api/v1/monthly-archives/2028-12/approve",
        headers=_auth(admin_token),
        json={"remarks": "Approve Dec"},
    )
    assert r_fail.status_code == 200
    assert r_fail.get_json()["data"]["status"] == "FAILED"

    r_retry = client.post(
        "/api/v1/monthly-archives/2028-12/retry-upload",
        headers=_auth(admin_token),
    )
    assert r_retry.status_code == 200
    retried = r_retry.get_json()["data"]
    assert retried["status"] == "ARCHIVED"

    # Confirm no duplicate PDF file exists in Google Drive folder
    pdf_files = [
        f for f in fake_drive_and_config.files.values()
        if f.get("mimeType") == "application/pdf" and f["name"] == "GBH_Report_December_2028.pdf"
    ]
    assert len(pdf_files) == 1


def test_two_pdfs_generated_uploaded_and_fifth_of_month_deadline(client, admin_token, fake_drive_and_config):
    """
    Both Monthly Expenses PDF and Complete Institutional Archive PDF are generated,
    previewable/downloadable via ?doc=expenses|report, uploaded to the same Drive folder,
    and production deadline aligns to the 5th of the following month (IST) when generated early.
    """
    from zoneinfo import ZoneInfo

    gen = client.post(
        "/api/v1/monthly-archives/generate",
        headers=_auth(admin_token),
        json={"period": "2028-11"},
    )
    assert gen.status_code == 201
    doc = gen.get_json()["data"]
    assert doc["filename"] == "GBH_Report_November_2028.pdf"
    assert doc["expenses_filename"] == "GBH_Monthly_Expenses_November_2028.pdf"

    # Both PDFs download cleanly
    r_main = client.get("/api/v1/monthly-archives/2028-11/download?doc=report", headers=_auth(admin_token))
    r_exp = client.get("/api/v1/monthly-archives/2028-11/download?doc=expenses", headers=_auth(admin_token))
    assert r_main.status_code == 200 and r_main.data.startswith(b"%PDF")
    assert r_exp.status_code == 200 and r_exp.data.startswith(b"%PDF")

    # Approve uploads BOTH PDFs into GBH_INSTITUTIONAL_ARCHIVE/2028/November
    app_res = client.post("/api/v1/monthly-archives/2028-11/approve", headers=_auth(admin_token), json={"remarks": "ok"})
    assert app_res.status_code == 200
    archived = app_res.get_json()["data"]
    assert archived["status"] == "ARCHIVED"
    assert archived["drive_file_name"] == "GBH_Report_November_2028.pdf"
    assert archived["expenses_drive_file_name"] == "GBH_Monthly_Expenses_November_2028.pdf"
    assert archived["expenses_drive_file_id"] in fake_drive_and_config.files

    # Verify 5-day approval deadline (never 30+ days)
    early_utc = datetime(2028, 12, 1, 0, 5, tzinfo=timezone.utc)
    due = archive_service._compute_approval_deadline("2028-11", early_utc, None, 5)
    assert (due - early_utc) == timedelta(days=5)

    # Verify duplicate approve / upload is strictly prohibited (409 Conflict + single Drive file each)
    dup_res = client.post("/api/v1/monthly-archives/2028-11/approve", headers=_auth(admin_token), json={"remarks": "dup"})
    assert dup_res.status_code == 409
    nov_files = [f for f in fake_drive_and_config.files.values() if f.get("mimeType") == "application/pdf"]
    assert sum(1 for f in nov_files if f["name"] == "GBH_Report_November_2028.pdf") == 1
    assert sum(1 for f in nov_files if f["name"] == "GBH_Monthly_Expenses_November_2028.pdf") == 1

    # Verify /api/v1/monthly-archives returns recent_uploaded capped at 3 newest ARCHIVED months
    for p in ("2028-08", "2028-09", "2028-10"):
        client.post("/api/v1/monthly-archives/generate", headers=_auth(admin_token), json={"period": p})
        client.post(f"/api/v1/monthly-archives/{p}/approve", headers=_auth(admin_token), json={"remarks": "ok"})
    listed = client.get("/api/v1/monthly-archives?status=PENDING_APPROVAL", headers=_auth(admin_token))
    assert listed.status_code == 200
    recent = listed.get_json()["data"]["recent_uploaded"]
    assert [r["period"] for r in recent] == ["2028-11", "2028-10", "2028-09"]

    # Verify production mode blocks manual /generate and active/current months
    monkeypatch_app_testing = client.application.config["TESTING"]
    try:
        client.application.config["TESTING"] = False
        r_manual = client.post("/api/v1/monthly-archives/generate", headers=_auth(admin_token), json={"period": "2026-11"})
        assert r_manual.status_code == 403
        with pytest.raises(archive_service.ArchiveWorkflowConflict):
            archive_service.generate_monthly_archive_report("2099-12")
    finally:
        client.application.config["TESTING"] = monkeypatch_app_testing
