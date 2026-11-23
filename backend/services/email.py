"""Email delivery and verification code generation service using Gmail SMTP."""

from __future__ import annotations

import logging
import secrets
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from core.config import get_settings

logger = logging.getLogger(__name__)


def generate_verification_code() -> str:
    """Generate a cryptographically secure 6-digit numeric OTP code."""
    return f"{secrets.randbelow(900000) + 100000}"


def _build_html(username: str, code: str, expire_minutes: int, app_name: str) -> str:
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Verification Code</title></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0f172a;color:#f8fafc;padding:32px 16px;margin:0;">
  <div style="max-width:500px;margin:0 auto;background:#1e293b;border-radius:12px;border:1px solid #334155;padding:32px;box-shadow:0 10px 25px rgba(0,0,0,0.5);">
    <div style="text-align:center;margin-bottom:24px;">
      <h2 style="color:#6366f1;margin:0 0 8px 0;font-size:24px;">🤖 {app_name}</h2>
      <p style="color:#94a3b8;font-size:14px;margin:0;">Email Verification</p>
    </div>
    <p style="color:#cbd5e1;font-size:15px;line-height:1.5;">Hello <strong>{username}</strong>,</p>
    <p style="color:#cbd5e1;font-size:15px;line-height:1.5;">Enter the following 6-digit code to activate your account:</p>
    <div style="background:#0f172a;border:1px solid #475569;border-radius:8px;padding:18px;text-align:center;margin:24px 0;">
      <span style="font-size:32px;font-weight:700;letter-spacing:8px;color:#38bdf8;font-family:'Courier New',monospace;">{code}</span>
    </div>
    <p style="color:#94a3b8;font-size:13px;line-height:1.4;">
      ⏱️ Expires in <strong>{expire_minutes} minutes</strong>.<br>
      If you did not create an account, ignore this email.
    </p>
  </div>
</body>
</html>"""


def send_verification_email(to_email: str, username: str, code: str) -> bool:
    """Send a verification email via Gmail SMTP."""
    settings = get_settings()

    if not settings.smtp_host or not settings.smtp_user or not settings.smtp_password:
        logger.warning(
            "SMTP is not fully configured in backend/.env (requires SMTP_HOST, SMTP_USER, SMTP_PASSWORD)."
        )
        return False

    try:
        expire = settings.email_verification_expire_minutes
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"Your Verification Code — {settings.app_name}"
        msg["From"] = f"{settings.app_name} <{settings.smtp_from_email}>"
        msg["To"] = to_email

        msg.attach(MIMEText(
            f"Hello {username},\n\nYour verification code is: {code}\n\n"
            f"Expires in {expire} minutes.", "plain",
        ))
        msg.attach(MIMEText(_build_html(username, code, expire, settings.app_name), "html"))

        ctx = ssl.create_default_context()
        clean_pw = settings.smtp_password.replace(" ", "").strip()

        if settings.smtp_port == 465:
            with smtplib.SMTP_SSL(settings.smtp_host, 465, timeout=15, context=ctx) as server:
                server.login(settings.smtp_user, clean_pw)
                server.send_message(msg)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
                server.ehlo()
                if settings.smtp_tls:
                    server.starttls(context=ctx)
                    server.ehlo()
                server.login(settings.smtp_user, clean_pw)
                server.send_message(msg)

        logger.info("Verification email sent via SMTP to %s", to_email)
        return True

    except smtplib.SMTPAuthenticationError:
        logger.error(
            "SMTP authentication failed for %s. Verify SMTP_USER and SMTP_PASSWORD (App Password).",
            settings.smtp_user,
        )
        return False
    except Exception as exc:
        logger.error("SMTP delivery failed for %s: %s", to_email, exc)
        return False
