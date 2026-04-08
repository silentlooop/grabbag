"""
Reader module for coldmailer.
Handles IMAP polling to check for replies from leads.
Matches replies against database and triggers notifications.
"""

import imaplib
import email
from email import message_from_bytes
from email.message import Message
from email.utils import parseaddr
from typing import Callable, List
from db import Database
from config import LDAP_ID, IITB_TOKEN, IMAP_HOST, IMAP_PORT
from iitb_ssl import iitb_ssl_context


def extract_email_from_header(email_address: str) -> str:
    """
    Extract email address from a header which may contain "Name <email@domain>".

    Args:
        email_address: Header address string

    Returns:
        Just the email address part
    """
    # Use email.utils.parseaddr to handle "Name <email>" format
    name, address = parseaddr(email_address)
    return address if address else email_address


def extract_reply_body(msg: Message) -> str:
    """
    Extract plain text body from email message.

    Args:
        msg: email.message.Message object

    Returns:
        Plain text body string
    """
    body = ""

    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                try:
                    body = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                    break
                except Exception:
                    continue
    else:
        try:
            if msg.get_content_type() == "text/plain":
                body = msg.get_payload(decode=True).decode("utf-8", errors="ignore")
        except Exception:
            body = msg.get_payload()

    return body.strip()


def check_replies(
    db: Database,
    log_callback: Callable[[str, str], None],
) -> int:
    """
    Poll IMAP for unseen emails and check if any are replies from leads.
    Marks replies in database and triggers notifications.

    Args:
        db: Database connection
        log_callback: Function to log messages

    Returns:
        Number of new replies found
    """
    imap_conn = None

    try:
        # IITB's IMAP server uses older OpenSSL — permissive SSL context
        # required to avoid SSLV3_ALERT_HANDSHAKE_FAILURE on connect.
        # CERT_NONE is intentional here — IITB's internal CA is not in
        # Python's default trust store but the server is known/trusted.
        imap_conn = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT, ssl_context=iitb_ssl_context())
        imap_conn.login(LDAP_ID, IITB_TOKEN)

        # Select INBOX
        imap_conn.select("INBOX")

        # Search for unseen emails
        status, unseen_ids = imap_conn.search(None, "UNSEEN")
        if status != "OK":
            log_callback("ERROR", "Failed to search for unseen emails")
            return 0

        unseen_list = unseen_ids[0].split()
        if not unseen_list:
            log_callback("INFO", "No new emails")
            return 0

        # Get all leads that could have replied
        all_leads = db.get_all_leads()
        lead_emails = {
            lead["email"].lower(): lead for lead in all_leads
            if lead["status"] in ["sent", "followup_1_sent", "followup_2_sent"]
        }

        reply_count = 0

        for msg_id in unseen_list:
            try:
                # Fetch the full message
                status, msg_data = imap_conn.fetch(msg_id, "RFC822")
                if status != "OK":
                    continue

                msg = email.message_from_bytes(msg_data[0][1])

                # Extract From address
                from_header = msg.get("From", "")
                from_email = extract_email_from_header(from_header).lower()

                # Check if this sender is in our leads
                if from_email in lead_emails:
                    lead = lead_emails[from_email]
                    reply_body = extract_reply_body(msg)

                    # Get current notification count before marking replied
                    notification_count = lead.get("notification_count", 0)

                    # Mark as replied in database (this increments notification_count)
                    db.mark_replied(lead["email"], reply_body)
                    reply_count += 1

                    log_callback("REPLY", f"<- {lead['name']} replied")

                    # Trigger notifications with name and count
                    try:
                        import notifier
                        notifier.notify_all(
                            from_email,
                            name=lead["name"],
                            notification_count=notification_count,
                            log_callback=log_callback,
                        )
                    except Exception as e:
                        log_callback("WARN", f"Notification failed: {str(e)}")

                # Mark as seen regardless
                imap_conn.store(msg_id, "+FLAGS", r"\Seen")

            except Exception as e:
                log_callback("WARN", f"Error processing email {msg_id}: {str(e)}")
                continue

        return reply_count

    except Exception as e:
        error_msg = str(e)

        # Specific error messages
        if "SSLV3_ALERT_HANDSHAKE_FAILURE" in error_msg or "handshake failure" in error_msg:
            log_callback("WARN", "IMAP SSL handshake failed - IITB server may be temporarily unavailable")
            log_callback("WARN", "Check: 1) Internet connection 2) Credentials 3) IITB_TOKEN expiry at sso.iitb.ac.in")
        elif "authentication failed" in error_msg.lower() or "login" in error_msg.lower():
            log_callback("ERROR", f"IMAP login failed - check LDAP_ID and IITB_TOKEN in .env")
        else:
            log_callback("ERROR", f"IMAP poll failed: {error_msg}")

        return 0

    finally:
        if imap_conn:
            try:
                imap_conn.logout()
            except Exception:
                pass
