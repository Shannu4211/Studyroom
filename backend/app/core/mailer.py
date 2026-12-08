"""Sending email through Brevo's free HTTP API (300 emails a day, no domain needed: you verify one
sender address, e.g. your Gmail). Used only for password-reset links (update #15).

Render's free servers block normal email (SMTP) ports, so an HTTP API is used instead. Standard
library only (urllib), so no new package is needed.
"""
import json
import logging
import urllib.error
import urllib.request

from app.core.config import settings

log = logging.getLogger(__name__)
BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def send_email(to: str, subject: str, text: str, html: str) -> bool:
    """Send one email. Returns True if Brevo accepted it. Never raises (the caller shows the same
    message either way, so nobody can find out which emails have accounts)."""
    body = json.dumps(
        {
            "sender": {"email": settings.mail_from, "name": settings.mail_from_name},
            "to": [{"email": to}],
            "subject": subject,
            "textContent": text,
            "htmlContent": html,
        }
    ).encode()
    request = urllib.request.Request(
        BREVO_URL,
        data=body,
        method="POST",
        headers={"api-key": settings.brevo_api_key, "content-type": "application/json", "accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return 200 <= response.status < 300
    except (urllib.error.URLError, TimeoutError) as e:
        log.warning("Email to %s failed: %s", to.split("@")[-1], e)  # log only the domain, never the address
        return False
