import re
import html
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timezone
from app.config import Config
from app.extensions import mongo

def esc(value) -> str:
    """HTML-escape user-supplied values before placing them in e-mail bodies."""
    return html.escape(str(value if value is not None else ""))

def _html_to_text(html_body: str) -> str:
    text = re.sub(r"(?is)<(style|script)[^>]*>.*?</\1>", " ", html_body)
    text = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h\d>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)

def create_in_app_notification(recipient_email, recipient_role: str, title: str, message: str, category: str = "general"):
    """
    Store an in-app notification. Pass recipient_email=None to broadcast to everyone with
    `recipient_role` (e.g. all admins). Never put secrets such as OTPs in notifications.
    """
    try:
        mongo.db.notifications.insert_one({
            "recipient_email": recipient_email,
            "recipient_role": recipient_role,
            "title": title,
            "message": message,
            "category": category,
            "is_read": False,
            "created_at": datetime.now(timezone.utc)
        })
    except Exception as e:
        print(f"[NOTIFICATION ERROR] Failed to create in-app notification: {e}")

def send_email(to_email: str, subject: str, html_body: str, text_body: str = None) -> bool:
    """
    Send an email using configured SMTP settings.
    Logs success or failure to `email_logs` collection.
    Will not throw unhandled exception to prevent database transaction corruption.
    """
    now_utc = datetime.now(timezone.utc)
    
    # Check if SMTP is configured
    if not Config.SMTP_HOST:
        # Mock/development mode: log email and mark as mocked
        mongo.db.email_logs.insert_one({
            "recipient": to_email,
            "subject": subject,
            "status": "mocked",
            "body_snippet": text_body[:200] if text_body else html_body[:200],
            "timestamp": now_utc
        })
        # SMTP is not configured (local development): print the message to the server
        # console so OTPs and activation links can still be used.
        console_message = (
            f"[MOCK EMAIL - SMTP not configured] To: {to_email} | Subject: {subject}\n"
            f"{text_body or _html_to_text(html_body)}\n[END MOCK EMAIL]"
        )
        try:
            print(console_message, flush=True)
        except Exception:
            # A non-UTF-8 console (common on Windows) must never turn an e-mail into an HTTP 500
            try:
                print(console_message.encode("ascii", "replace").decode("ascii"), flush=True)
            except Exception:
                pass
        return True

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[GBH] {subject}"
    msg["From"] = Config.SMTP_FROM
    msg["To"] = to_email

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
            
        server.sendmail(Config.SMTP_FROM, [to_email], msg.as_string())
        server.quit()

        mongo.db.email_logs.insert_one({
            "recipient": to_email,
            "subject": subject,
            "status": "sent",
            "timestamp": now_utc
        })
        return True
    except Exception as e:
        error_msg = str(e)
        mongo.db.email_logs.insert_one({
            "recipient": to_email,
            "subject": subject,
            "status": "failed",
            "error_message": error_msg,
            "timestamp": now_utc
        })
        print(f"[SMTP SEND ERROR] Failed to send email to {to_email}: {error_msg}")
        return False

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

def send_activation_email(name: str, email: str, activation_url: str) -> bool:
    """E-mail a student the link to verify their address and set an account password."""
    url = esc(activation_url)
    body = f"""
    <p>Welcome {esc(name)},</p>
    <p>Your GBH Hostel student profile has been created.</p>
    <p>Please click the button below to verify your email and set your account password:</p>
    <div style="text-align: center; margin: 25px 0;">
      <a href="{url}" style="background-color: #2563eb; color: #ffffff; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">
        Activate GBH Account
      </a>
    </div>
    <p style="font-size:12px; color:#64748b;">Or paste this link into your browser:<br/>{url}</p>
    """
    return send_email(email, "Activate Your GBH Student Account", get_base_email_template("Account Activation", body))
