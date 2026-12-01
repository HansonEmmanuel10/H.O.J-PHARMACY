import smtplib
from email.message import EmailMessage
import os


def send_alert_email(subject, body, recipient=None):
    """Send an SMTP alert. Disabled unless EMAIL_ENABLED=true."""
    enabled = os.getenv("EMAIL_ENABLED", "false").lower() in {"1", "true", "yes"}
    if not enabled:
        return False, "Email notifications disabled"

    recipient = recipient or os.getenv("EMAIL_TO")
    if not recipient:
        return False, "EMAIL_TO is not configured"

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = os.getenv("EMAIL_FROM", "alerts@example.com")
    message["To"] = recipient
    message.set_content(body)

    host = os.getenv("EMAIL_HOST")
    port = int(os.getenv("EMAIL_PORT", "2525"))
    username = os.getenv("EMAIL_USERNAME")
    password = os.getenv("EMAIL_PASSWORD")

    try:
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            smtp.starttls()
            if username:
                smtp.login(username, password or "")
            smtp.send_message(message)
        return True, "Alert email sent"
    except (smtplib.SMTPException, OSError) as exc:
        return False, f"Email delivery failed: {exc}"


def send_inventory_alerts(summary):
    body = "\n".join([
        f"Expired batches: {summary['expired_batches']}",
        f"Near-expiry batches: {summary['near_expiry_batches']}",
        f"Low-stock medicines: {summary['low_stock']}",
        f"Out-of-stock medicines: {summary['out_of_stock']}",
    ])
    return send_alert_email("JPMS inventory and expiry alerts", body)
