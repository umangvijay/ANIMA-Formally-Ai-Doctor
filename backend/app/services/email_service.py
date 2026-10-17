"""Email delivery via SMTP. Degrades gracefully: with no SMTP configured,
emails are logged (and links surfaced in API responses outside production)
so local development keeps working without a mail server."""
from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.core.config import get_settings
from app.core.logging import logger


def smtp_configured() -> bool:
    return bool(get_settings().smtp_host)


def send_email(to: str, subject: str, html: str) -> bool:
    s = get_settings()
    if not smtp_configured():
        logger.info("email (SMTP not configured — logged only) to=%s subject=%s", to, subject)
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = s.smtp_from
        msg["To"] = to
        msg.attach(MIMEText(html, "html", "utf-8"))
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as server:
            server.starttls()
            if s.smtp_user:
                server.login(s.smtp_user, s.smtp_password)
            server.sendmail(s.smtp_from, [to], msg.as_string())
        return True
    except Exception as e:
        logger.error("email send failed to=%s: %s", to, e)
        return False


def _wrap(title: str, body: str, cta_text: str = "", cta_url: str = "") -> str:
    cta = (
        f'<a href="{cta_url}" style="display:inline-block;background:#14584A;color:#f6f1e7;'
        f'padding:11px 22px;border-radius:8px;text-decoration:none;font-weight:600;'
        f'font-family:monospace;letter-spacing:.08em;font-size:13px;">{cta_text}</a>'
        if cta_url else ""
    )
    return f"""<div style="font-family:Segoe UI,system-ui,sans-serif;max-width:520px;margin:0 auto;
      background:#f6f1e7;border:1px solid #e2d8c3;border-radius:14px;padding:30px;color:#22302b;">
      <div style="font-family:monospace;letter-spacing:.14em;font-weight:600;">VITALENS<span style="color:#c77e32">.</span></div>
      <h2 style="font-family:Georgia,serif;margin:16px 0 8px;">{title}</h2>
      <div style="line-height:1.6;color:#55645e;font-size:14px;">{body}</div>
      <div style="margin:22px 0 10px;">{cta}</div>
      <div style="color:#8a968f;font-size:11px;margin-top:24px;line-height:1.5;">
        Auscula is an informational AI system, not a medical device. Always consult a qualified
        healthcare provider. In an emergency, contact local emergency services.</div>
    </div>"""


def send_verification_email(to: str, token: str) -> bool:
    s = get_settings()
    url = f"{s.frontend_url}/verify-email?token={token}"
    return send_email(
        to,
        "Verify your Auscula account",
        _wrap("Confirm your email", "One click and your account is fully active. This link expires in 48 hours.", "Verify email →", url),
    )


def send_password_reset(to: str, token: str) -> bool:
    s = get_settings()
    url = f"{s.frontend_url}/reset-password?token={token}"
    return send_email(
        to,
        "Reset your Auscula password",
        _wrap("Password reset", "Use the button below within 30 minutes. If you didn't request this, ignore this email — your account is untouched.", "Choose a new password →", url),
    )


def send_contact_notification(name: str, email: str, subject: str, message: str) -> bool:
    body = f"<b>{name}</b> ({email}) wrote under \u201c{subject}\u201d:<br><br>{message[:3000]}"
    return send_email(get_settings().founder_email, f"Auscula contact: {subject}", _wrap("New contact message", body))


