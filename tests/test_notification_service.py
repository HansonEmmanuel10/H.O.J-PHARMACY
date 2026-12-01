import os
from services.notification_service import send_alert_email


def test_email_service_disabled_without_configuration(monkeypatch):
    monkeypatch.setenv("EMAIL_ENABLED", "false")
    sent, message = send_alert_email("Test", "Test body")
    assert sent is False
    assert "disabled" in message.lower()
