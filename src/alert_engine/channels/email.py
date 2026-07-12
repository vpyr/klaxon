"""Email channel via SMTP. Config comes from the app settings."""
from __future__ import annotations

import smtplib
from email.message import EmailMessage

from ..models import Alert


class EmailChannel:
    name = "email"

    def __init__(self, host: str, port: int, user: str, password: str,
                 sender: str, recipients: list[str]):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.sender = sender
        self.recipients = recipients

    async def send(self, alert: Alert) -> None:
        msg = EmailMessage()
        msg["Subject"] = f"[alert] {alert.rule_id}"
        msg["From"] = self.sender
        msg["To"] = ", ".join(self.recipients)
        msg.set_content(alert.message)
        # smtplib is blocking; fine for a per-alert send. For high volume,
        # move to aiosmtplib (documented upgrade path in the README).
        with smtplib.SMTP(self.host, self.port) as smtp:
            smtp.starttls()
            smtp.login(self.user, self.password)
            smtp.send_message(msg)
