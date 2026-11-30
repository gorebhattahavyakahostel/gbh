import base64
import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from datetime import datetime, timezone
from flask import current_app
from app.config import Config
from app.extensions import mongo

def create_in_app_notification(
    recipient_email: str,
    recipient_role: str,
    title: str,
    message: str,
    category: str = "general",
    reduction_id: str = None,
    action_required: bool = False,
    proposed_modification: dict = None
):
    """Store an in-app notification for the user."""
    try:
        doc = {
            "recipient_email": recipient_email,
            "recipient_role": recipient_role,
            "title": title,
            "message": message,
            "category": category,
            "is_read": False,
            "created_at": datetime.now(timezone.utc)
        }
        if reduction_id:
            doc["reduction_id"] = reduction_id
        if action_required:
            doc["action_required"] = action_required
        if proposed_modification:
            doc["proposed_modification"] = proposed_modification
        mongo.db.notifications.insert_one(doc)
    except Exception as e:
        print(f"[NOTIFICATION ERROR] Failed to create in-app notification: {e}")

def send_email(to_email: str, subject: str, html_body: str, text_body: str = None, attachment_data: bytes = None, attachment_name: str = None) -> bool:
    """
    Send an email using configured Brevo API (preferred) or SMTP fallback.
    Supports optional file attachment (e.g. PDF statement).
    Logs success or failure to `email_logs` collection.
    Will not throw unhandled exception to prevent database transaction corruption.
    """
    now_utc = datetime.now(timezone.utc)
    to_email_clean = (to_email or "").strip()
    if not to_email_clean:
        return False

    # 1. Check if testing / mock mode or .local domain
    is_mock = getattr(mongo, "is_mock", False)
    is_testing = False
    try:
        if current_app and current_app.config.get("TESTING"):
            is_testing = True
    except Exception:
        pass

    if is_mock or is_testing or to_email_clean.lower().endswith(".local"):
        try:
            mongo.db.email_logs.insert_one({
                "recipient": to_email_clean,
                "subject": subject,
                "provider": "mock",
                "status": "mocked",
                "has_attachment": bool(attachment_data),
                "attachment_name": attachment_name,
                "body_snippet": text_body[:200] if text_body else html_body[:200],
                "timestamp": now_utc
            })
        except Exception:
            pass
        print(f"[MOCK EMAIL to {to_email_clean}] Subject: {subject} (Attachment: {attachment_name or 'None'})")
        return True

    # 2. Preferred: Brevo API v3
    brevo_api_key = getattr(Config, "BREVO_API_KEY", "").strip()
    if brevo_api_key:
        try:
            url = "https://api.brevo.com/v3/smtp/email"
            headers = {
                "accept": "application/json",
                "api-key": brevo_api_key,
                "content-type": "application/json"
            }
            sender_name = getattr(Config, "MAIL_FROM_NAME", None) or getattr(Config, "BREVO_SENDER_NAME", "GBH")
            sender_email = getattr(Config, "MAIL_FROM", None) or getattr(Config, "BREVO_SENDER_EMAIL", "amsubbaraya2029@gmail.com")

            payload = {
                "sender": {
                    "name": sender_name,
                    "email": sender_email
                },
                "to": [
                    {"email": to_email_clean}
                ],
                "subject": f"[GBH] {subject}",
                "htmlContent": html_body
            }
            if text_body:
                payload["textContent"] = text_body

            if attachment_data and attachment_name:
                payload["attachment"] = [
                    {
                        "name": attachment_name,
                        "content": base64.b64encode(attachment_data).decode("utf-8")
                    }
                ]

            resp = requests.post(url, headers=headers, json=payload, timeout=15)
            if resp.status_code in (200, 201):
                resp_data = resp.json() if resp.text else {}
                message_id = resp_data.get("messageId")
                try:
                    mongo.db.email_logs.insert_one({
                        "recipient": to_email_clean,
                        "subject": subject,
                        "provider": "brevo",
                        "status": "sent",
                        "has_attachment": bool(attachment_data),
                        "attachment_name": attachment_name,
                        "message_id": message_id,
                        "timestamp": now_utc
                    })
                except Exception:
                    pass
                print(f"[BREVO EMAIL SENT to {to_email_clean}] Subject: {subject}, messageId: {message_id}")
                return True
            else:
                error_msg = f"HTTP {resp.status_code}: {resp.text}"
                print(f"[BREVO ERROR to {to_email_clean}]: {error_msg}")
                try:
                    mongo.db.email_logs.insert_one({
                        "recipient": to_email_clean,
                        "subject": subject,
                        "provider": "brevo",
                        "status": "failed",
                        "error_message": error_msg,
                        "timestamp": now_utc
                    })
                except Exception:
                    pass
        except Exception as e:
            error_msg = f"Brevo Exception: {str(e)}"
            print(f"[BREVO EXCEPTION to {to_email_clean}]: {error_msg}")
            try:
                mongo.db.email_logs.insert_one({
                    "recipient": to_email_clean,
                    "subject": subject,
                    "provider": "brevo",
                    "status": "failed",
                    "error_message": error_msg,
                    "timestamp": now_utc
                })
            except Exception:
                pass

    # 3. SMTP Fallback if Brevo is not configured or failed
    if Config.SMTP_HOST:
        if attachment_data and attachment_name:
            msg = MIMEMultipart("mixed")
            alt_part = MIMEMultipart("alternative")
            if text_body:
                alt_part.attach(MIMEText(text_body, "plain"))
            alt_part.attach(MIMEText(html_body, "html"))
            msg.attach(alt_part)

            part = MIMEApplication(attachment_data, Name=attachment_name)
            part['Content-Disposition'] = f'attachment; filename="{attachment_name}"'
            msg.attach(part)
        else:
            msg = MIMEMultipart("alternative")
            if text_body:
                msg.attach(MIMEText(text_body, "plain"))
            msg.attach(MIMEText(html_body, "html"))

        msg["Subject"] = f"[GBH] {subject}"
        msg["From"] = Config.SMTP_FROM
        msg["To"] = to_email_clean

        if text_body:
            msg.attach(MIMEText(text_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        try:
            if Config.SMTP_USE_SSL:
                server = smtplib.SMTP_SSL(Config.SMTP_HOST, Config.SMTP_PORT, timeout=10)
            else:
                server = smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT, timeout=10)
                if Config.SMTP_USE_TLS:
                    server.starttls()
            
            smtp_pass = Config.SMTP_PASSWORD.replace(" ", "").strip()
            if Config.SMTP_USERNAME and smtp_pass:
                server.login(Config.SMTP_USERNAME, smtp_pass)
                
            server.sendmail(Config.SMTP_FROM, [to_email_clean], msg.as_string())
            server.quit()

            try:
                mongo.db.email_logs.insert_one({
                    "recipient": to_email_clean,
                    "subject": subject,
                    "provider": "smtp",
                    "status": "sent",
                    "timestamp": now_utc
                })
            except Exception:
                pass
            return True
        except Exception as e:
            error_msg = str(e)
            try:
                mongo.db.email_logs.insert_one({
                    "recipient": to_email_clean,
                    "subject": subject,
                    "provider": "smtp",
                    "status": "failed",
                    "error_message": error_msg,
                    "timestamp": now_utc
                })
            except Exception:
                pass
            print(f"[SMTP SEND ERROR] Failed to send email to {to_email_clean}: {error_msg}")
            return False

    # 4. Neither Brevo nor SMTP configured
    try:
        mongo.db.email_logs.insert_one({
            "recipient": to_email_clean,
            "subject": subject,
            "provider": "none",
            "status": "mocked",
            "body_snippet": text_body[:200] if text_body else html_body[:200],
            "timestamp": now_utc
        })
    except Exception:
        pass
    print(f"[UNCONFIGURED EMAIL to {to_email_clean}] Subject: {subject}")
    return True

def get_base_email_template(title: str, content_html: str) -> str:
    """Return standard responsive branded GBH email template."""
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; margin: 0; padding: 0; background-color: #f8fafc; color: #1e293b; }}
        .container {{ max-width: 600px; margin: 20px auto; background: #ffffff; border-radius: 8px; border: 1px solid #e2e8f0; overflow: hidden; }}
        .header {{ background-color: #0f172a; padding: 24px; text-align: center; color: #ffffff; }}
        .header h1 {{ margin: 0; font-size: 22px; letter-spacing: 1px; }}
        .header p {{ margin: 4px 0 0; color: #94a3b8; font-size: 14px; }}
        .body {{ padding: 28px; font-size: 15px; line-height: 1.6; }}
        .otp-box {{ background-color: #f1f5f9; border: 2px dashed #cbd5e1; border-radius: 8px; padding: 16px; text-align: center; font-size: 32px; font-weight: bold; letter-spacing: 6px; color: #0f172a; margin: 20px 0; }}
        .footer {{ background-color: #f8fafc; padding: 16px; text-align: center; font-size: 12px; color: #64748b; border-top: 1px solid #e2e8f0; }}
      </style>
    </head>
    <body>
      <div class="container">
        <div class="header">
          <h1>GBH</h1>
          <p>Hostel Mess Management System</p>
        </div>
        <div class="body">
          <h2 style="margin-top:0; color:#0f172a;">{title}</h2>
          {content_html}
        </div>
        <div class="footer">
          &copy; {datetime.now().year} GBH — Hostel Mess Management System. Confidential & Automated Notification.
        </div>
      </div>
    </body>
    </html>
    """
