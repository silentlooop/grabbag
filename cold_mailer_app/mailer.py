"""
Mailer module for coldmailer.
Handles SMTP send logic for initial emails and follow-ups.
Manages cooldown, daily send limits, and resume attachments.
"""

import smtplib
import imaplib
import os
import random
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from typing import Callable, Tuple, Optional
from db import Database
from iitb_ssl import iitb_ssl_context
from config import (
    LDAP_ID,
    IITB_TOKEN,
    SMTP_HOST,
    SMTP_PORT,
    IMAP_HOST,
    IMAP_PORT,
    SEND_COOLDOWN_MIN,
    SEND_COOLDOWN_MAX,
    DAILY_SEND_LIMIT,
    RESUME_PATH,
    SENDER_NAME,
    SENDER_COLLEGE,
    SENDER_BRANCH,
    SENDER_YEAR,
)


def load_template(path: str) -> Tuple[str, str]:
    """
    Load and parse a template file.
    First line must be "SUBJECT: ..." and rest is body.

    Args:
        path: Path to template .txt file

    Returns:
        Tuple of (subject, body)

    Raises:
        FileNotFoundError: If template file does not exist
        ValueError: If SUBJECT line is missing
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Template not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        content = f.read().strip()

    lines = content.split("\n")
    if not lines:
        raise ValueError("Template file is empty")

    # Find SUBJECT line
    subject = ""
    body_start = 0

    for i, line in enumerate(lines):
        if line.startswith("SUBJECT:"):
            subject = line.replace("SUBJECT:", "").strip()
            body_start = i + 1
            break

    if not subject:
        raise ValueError("Template missing SUBJECT: line")

    body = "\n".join(lines[body_start:]).strip()

    return subject, body


def fill_template(
    template: Tuple[str, str],
    lead: dict,
    sender_dict: dict,
) -> Tuple[str, str]:
    """
    Fill template placeholders with lead and sender data.

    Args:
        template: Tuple of (subject, body)
        lead: Dictionary with name, company, industry
        sender_dict: Dictionary with sender_name, sender_college, sender_branch, sender_year

    Returns:
        Tuple of (filled_subject, filled_body)
    """
    subject, body = template

    # Extract first name from full name
    first_name = lead.get("name", "").split()[0] if lead.get("name") else ""

    placeholders = {
        "{name}": first_name,
        "{company}": lead.get("company", ""),
        "{industry}": lead.get("industry", ""),
        "{sender_name}": sender_dict.get("sender_name", ""),
        "{sender_college}": sender_dict.get("sender_college", ""),
        "{sender_branch}": sender_dict.get("sender_branch", ""),
        "{sender_year}": sender_dict.get("sender_year", ""),
    }

    # Replace placeholders in subject
    for placeholder, value in placeholders.items():
        subject = subject.replace(placeholder, value)

    # Replace placeholders in body
    for placeholder, value in placeholders.items():
        body = body.replace(placeholder, value)

    return subject, body


def send_email(
    smtp_conn: smtplib.SMTP,
    to_email: str,
    subject: str,
    body: str,
    log_callback: Callable[[str, str], None],
) -> bool:
    """
    Send a single email via SMTP with optional resume attachment.

    Args:
        smtp_conn: Active SMTP connection
        to_email: Recipient email address
        subject: Email subject
        body: Email body (plain text)
        log_callback: Function to log messages

    Returns:
        True if send successful, False otherwise
    """
    try:
        msg = MIMEMultipart()
        msg["From"] = f"{LDAP_ID}@iitb.ac.in"
        msg["To"] = to_email
        msg["Subject"] = subject

        # Add authentication headers to prevent spam folder
        msg["List-Unsubscribe"] = "<mailto:noreply@iitb.ac.in>"
        msg["List-Help"] = "<mailto:noreply@iitb.ac.in>"
        msg["X-Mailer"] = "coldmailer"

        # Add body
        msg.attach(MIMEText(body, "plain"))

        # Attach resume if it exists
        if os.path.exists(RESUME_PATH):
            try:
                with open(RESUME_PATH, "rb") as attachment:
                    part = MIMEBase("application", "octet-stream")
                    part.set_payload(attachment.read())

                encoders.encode_base64(part)
                part.add_header(
                    "Content-Disposition",
                    f"attachment; filename= {os.path.basename(RESUME_PATH)}",
                )
                msg.attach(part)
            except Exception as e:
                log_callback("WARN", f"Could not attach resume: {str(e)}")
        else:
            log_callback("WARN", f"Resume not found at {RESUME_PATH} - sending without")

        # Send email
        smtp_conn.send_message(msg)

        # Save a copy to IMAP Sent folder
        _save_to_sent(msg, log_callback)

        return True

    except Exception as e:
        log_callback("ERROR", f"Failed to send to {to_email}: {str(e)}")
        return False


def _save_to_sent(
    msg: MIMEMultipart,
    log_callback: Callable[[str, str], None],
) -> None:
    """
    Save a copy of the sent email to IMAP Sent folder.
    This ensures the email appears in webmail's Sent section.

    Args:
        msg: MIMEMultipart message object
        log_callback: Function to log messages
    """
    try:
        # Connect to IMAP server
        imap_conn = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT, ssl_context=iitb_ssl_context())
        imap_conn.login(LDAP_ID, IITB_TOKEN)

        # Append to Sent folder
        imap_conn.append("Sent", "", imaplib.Time2Internaldate(time.time()), msg.as_bytes())

        imap_conn.logout()
    except Exception as e:
        # Log but don't crash - email was already sent successfully
        log_callback("WARN", f"Could not save to Sent folder: {str(e)}")


def run_send_session(
    db: Database,
    log_callback: Callable[[str, str], None],
) -> int:
    """
    Run a send session for all pending leads.
    Enforces cooldown between sends and daily send limit.

    Args:
        db: Database connection
        log_callback: Function to log messages

    Returns:
        Number of emails sent in this session
    """
    try:
        # Load template
        template = load_template("template.txt")
    except Exception as e:
        log_callback("ERROR", f"Could not load template: {str(e)}")
        return 0

    sender_dict = {
        "sender_name": SENDER_NAME,
        "sender_college": SENDER_COLLEGE,
        "sender_branch": SENDER_BRANCH,
        "sender_year": SENDER_YEAR,
    }

    # Get pending leads
    pending = db.get_pending()
    if not pending:
        log_callback("INFO", "No pending leads to send")
        return 0

    # Check daily limit
    today_sent = db.get_today_sent_count()
    remaining = DAILY_SEND_LIMIT - today_sent
    if remaining <= 0:
        log_callback("WARN", f"Daily send limit ({DAILY_SEND_LIMIT}) reached")
        return 0

    leads_to_send = pending[: min(len(pending), remaining)]

    # Connect to SMTP
    try:
        smtp_conn = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
        smtp_conn.starttls()
        smtp_conn.login(LDAP_ID, IITB_TOKEN)
        log_callback("OK", f"SMTP connected: {SMTP_HOST}:{SMTP_PORT}")
    except Exception as e:
        log_callback("ERROR", f"SMTP connection failed: {str(e)}")
        return 0

    sent_count = 0

    try:
        for i, lead in enumerate(leads_to_send):
            # Fill template
            subject, body = fill_template(template, lead, sender_dict)

            # Send email
            if send_email(smtp_conn, lead["email"], subject, body, log_callback):
                db.mark_sent(lead["email"])
                sent_count += 1
                log_callback("SENT", f"-> {lead['email']} (limit: {remaining - i}/{remaining})")

                # Cooldown between emails (except last one)
                if i < len(leads_to_send) - 1:
                    cooldown = random.uniform(SEND_COOLDOWN_MIN, SEND_COOLDOWN_MAX)
                    time.sleep(cooldown)
            else:
                log_callback("ERROR", f"Failed to send to {lead['email']}, continuing...")

    finally:
        smtp_conn.quit()
        log_callback("OK", f"SMTP disconnected")

    log_callback("INFO", f"Send session complete: {sent_count} emails sent")
    return sent_count


def run_followup_1(
    db: Database,
    log_callback: Callable[[str, str], None],
) -> int:
    """
    Send follow-up 1 emails to eligible leads.

    Args:
        db: Database connection
        log_callback: Function to log messages

    Returns:
        Number of follow-ups sent
    """
    try:
        template = load_template("followup_1.txt")
    except Exception as e:
        log_callback("ERROR", f"Could not load followup_1 template: {str(e)}")
        return 0

    sender_dict = {
        "sender_name": SENDER_NAME,
        "sender_college": SENDER_COLLEGE,
        "sender_branch": SENDER_BRANCH,
        "sender_year": SENDER_YEAR,
    }

    due = db.get_followup_1_due()
    if not due:
        return 0

    # Check daily limit
    today_sent = db.get_today_sent_count()
    remaining = DAILY_SEND_LIMIT - today_sent
    if remaining <= 0:
        log_callback("WARN", f"Daily send limit ({DAILY_SEND_LIMIT}) reached")
        return 0

    leads_to_send = due[: min(len(due), remaining)]

    try:
        smtp_conn = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
        smtp_conn.starttls()
        smtp_conn.login(LDAP_ID, IITB_TOKEN)
    except Exception as e:
        log_callback("ERROR", f"SMTP connection failed: {str(e)}")
        return 0

    sent_count = 0

    try:
        for i, lead in enumerate(leads_to_send):
            subject, body = fill_template(template, lead, sender_dict)

            if send_email(smtp_conn, lead["email"], subject, body, log_callback):
                db.mark_followup_1_sent(lead["email"])
                sent_count += 1
                log_callback("FOLLOWUP", f"-> {lead['email']} (followup_1)")

                if i < len(leads_to_send) - 1:
                    cooldown = random.uniform(SEND_COOLDOWN_MIN, SEND_COOLDOWN_MAX)
                    time.sleep(cooldown)

    finally:
        smtp_conn.quit()

    return sent_count


def run_followup_2(
    db: Database,
    log_callback: Callable[[str, str], None],
) -> int:
    """
    Send follow-up 2 emails to eligible leads.

    Args:
        db: Database connection
        log_callback: Function to log messages

    Returns:
        Number of follow-ups sent
    """
    try:
        template = load_template("followup_2.txt")
    except Exception as e:
        log_callback("ERROR", f"Could not load followup_2 template: {str(e)}")
        return 0

    sender_dict = {
        "sender_name": SENDER_NAME,
        "sender_college": SENDER_COLLEGE,
        "sender_branch": SENDER_BRANCH,
        "sender_year": SENDER_YEAR,
    }

    due = db.get_followup_2_due()
    if not due:
        return 0

    # Check daily limit
    today_sent = db.get_today_sent_count()
    remaining = DAILY_SEND_LIMIT - today_sent
    if remaining <= 0:
        log_callback("WARN", f"Daily send limit ({DAILY_SEND_LIMIT}) reached")
        return 0

    leads_to_send = due[: min(len(due), remaining)]

    try:
        smtp_conn = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
        smtp_conn.starttls()
        smtp_conn.login(LDAP_ID, IITB_TOKEN)
    except Exception as e:
        log_callback("ERROR", f"SMTP connection failed: {str(e)}")
        return 0

    sent_count = 0

    try:
        for i, lead in enumerate(leads_to_send):
            subject, body = fill_template(template, lead, sender_dict)

            if send_email(smtp_conn, lead["email"], subject, body, log_callback):
                db.mark_followup_2_sent(lead["email"])
                sent_count += 1
                log_callback("FOLLOWUP", f"-> {lead['email']} (followup_2)")

                if i < len(leads_to_send) - 1:
                    cooldown = random.uniform(SEND_COOLDOWN_MIN, SEND_COOLDOWN_MAX)
                    time.sleep(cooldown)

    finally:
        smtp_conn.quit()

    return sent_count
