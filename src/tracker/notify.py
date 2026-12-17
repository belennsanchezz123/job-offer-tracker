"""Send yourself an email with the best new offers, or an alert if a run fails.

Settings come from .env (never from the code):
    EMAIL_TO        where to send it (your own address)
    SMTP_HOST       e.g. smtp.gmail.com
    SMTP_PORT       465 (SSL)
    SMTP_USER       the account that sends it
    SMTP_PASSWORD   for Gmail, an "app password", not your normal password

The email only contains the validated fields and the score's reason,
never the raw offer text, so nothing hidden in an offer reaches your inbox.
"""

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

from .models import JobOffer, MatchResult

log = logging.getLogger("tracker.notify")

REQUIRED = ("EMAIL_TO", "SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD")


def email_configured() -> bool:
    return all(os.getenv(name) for name in REQUIRED)


def format_offers(rows: list[tuple[JobOffer, MatchResult]]) -> str:
    lines = []
    for i, (offer, match) in enumerate(rows, start=1):
        salary = offer.salary or "salary not given"
        link = f"\n   {offer.url}" if offer.url and offer.url.startswith("https://") else ""
        lines.append(f"{i}. {offer.title} - {offer.company} ({offer.location})\n"
                     f"   Score: {match.score}/100 | {salary}\n"
                     f"   {match.reason}{link}")
    return "\n\n".join(lines)


def send_email(subject: str, body: str, smtp_factory=smtplib.SMTP_SSL) -> bool:
    """Send a plain-text email. Returns False (and logs) instead of crashing."""
    if not email_configured():
        log.info("Email not configured in .env; skipping notification")
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = os.environ["SMTP_USER"]
    msg["To"] = os.environ["EMAIL_TO"]
    msg.set_content(body)
    try:
        port = int(os.getenv("SMTP_PORT", "465"))
        with smtp_factory(os.environ["SMTP_HOST"], port, context=ssl.create_default_context()) as smtp:
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(msg)
        log.info("Notification sent to %s", os.environ["EMAIL_TO"])
        return True
    except Exception as exc:  # a failed email must not lose the results
        log.warning("Could not send the email: %s", exc)
        return False


def notify_new_offers(rows: list[tuple[JobOffer, MatchResult]], min_score: int, top: int,
                      smtp_factory=smtplib.SMTP_SSL) -> bool:
    """Email the best new offers above min_score. Sends nothing if there are none."""
    best = sorted((r for r in rows if r[1].score >= min_score), key=lambda r: r[1].score, reverse=True)[:top]
    if not best:
        log.info("No new offers scored %d or more; no email sent", min_score)
        return False
    subject = f"Job tracker: {len(best)} new offer(s) for you"
    return send_email(subject, format_offers(best), smtp_factory=smtp_factory)
