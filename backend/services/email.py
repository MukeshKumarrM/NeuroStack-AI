"""
Email service — sends verification emails, password resets, and notifications.
Uses SMTP with TLS. Falls back to logging when SMTP is not configured.
"""
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import settings

logger = logging.getLogger(__name__)


def _send(to: str, subject: str, html: str, text: str = "") -> bool:
    """Send an email. Returns True on success, False on failure."""
    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        logger.info(f"[EMAIL STUB] To: {to} | Subject: {subject}")
        logger.debug(f"[EMAIL CONTENT]\n{text or html}")
        return True  # Silently succeed in dev without SMTP config

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"NeuroStack AI <{settings.FROM_EMAIL}>"
        msg["To"] = to

        if text:
            msg.attach(MIMEText(text, "plain"))
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.FROM_EMAIL, to, msg.as_string())
        return True
    except Exception as e:
        logger.error(f"Email send failed to {to}: {e}")
        return False


def send_verification_email(to: str, full_name: str, token: str) -> bool:
    verify_url = f"{settings.FRONTEND_URL}/auth/verify-email?token={token}"
    html = f"""
    <div style="font-family:sans-serif;max-width:600px;margin:0 auto;padding:32px">
      <div style="background:#6366f1;padding:24px;border-radius:12px 12px 0 0;text-align:center">
        <h1 style="color:white;margin:0;font-size:24px">NeuroStack AI</h1>
      </div>
      <div style="background:#fff;padding:32px;border:1px solid #e5e7eb;border-top:none">
        <h2 style="color:#111827">Verify your email, {full_name}</h2>
        <p style="color:#6b7280">Click the button below to verify your email address.</p>
        <a href="{verify_url}" style="display:inline-block;background:#6366f1;color:white;
           padding:12px 32px;border-radius:8px;text-decoration:none;font-weight:600;margin:16px 0">
          Verify Email
        </a>
        <p style="color:#9ca3af;font-size:12px">This link expires in 24 hours.<br>
          If you did not create an account, ignore this email.</p>
      </div>
    </div>"""
    return _send(to, "Verify your NeuroStack AI account", html,
                 f"Hi {full_name},\n\nVerify your email: {verify_url}\n\nExpires in 24 hours.")


def send_password_reset_email(to: str, full_name: str, token: str) -> bool:
    reset_url = f"{settings.FRONTEND_URL}/auth/reset-password?token={token}"
    html = f"""
    <div style="font-family:sans-serif;max-width:600px;margin:0 auto;padding:32px">
      <div style="background:#6366f1;padding:24px;border-radius:12px 12px 0 0;text-align:center">
        <h1 style="color:white;margin:0">NeuroStack AI</h1>
      </div>
      <div style="background:#fff;padding:32px;border:1px solid #e5e7eb;border-top:none">
        <h2 style="color:#111827">Reset your password</h2>
        <p style="color:#6b7280">Hi {full_name}, click below to reset your password.</p>
        <a href="{reset_url}" style="display:inline-block;background:#6366f1;color:white;
           padding:12px 32px;border-radius:8px;text-decoration:none;font-weight:600;margin:16px 0">
          Reset Password
        </a>
        <p style="color:#9ca3af;font-size:12px">This link expires in 1 hour.<br>
          If you did not request a reset, ignore this email.</p>
      </div>
    </div>"""
    return _send(to, "Reset your NeuroStack AI password", html,
                 f"Hi {full_name},\n\nReset your password: {reset_url}\n\nExpires in 1 hour.")


def send_notification_email(to: str, full_name: str, title: str, message: str) -> bool:
    html = f"""
    <div style="font-family:sans-serif;max-width:600px;margin:0 auto;padding:32px">
      <div style="background:#6366f1;padding:24px;border-radius:12px 12px 0 0;text-align:center">
        <h1 style="color:white;margin:0">NeuroStack AI</h1>
      </div>
      <div style="background:#fff;padding:32px;border:1px solid #e5e7eb;border-top:none">
        <h2 style="color:#111827">{title}</h2>
        <p style="color:#6b7280;white-space:pre-line">{message}</p>
        <a href="{settings.FRONTEND_URL}/dashboard" style="display:inline-block;background:#6366f1;
           color:white;padding:12px 32px;border-radius:8px;text-decoration:none;font-weight:600">
          Go to Dashboard
        </a>
      </div>
    </div>"""
    return _send(to, f"[NeuroStack] {title}", html, f"{title}\n\n{message}")
