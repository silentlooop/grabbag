"""
Notifier module for coldmailer.
Sends iMessage notifications via AppleScript when leads reply.
Works on macOS only. Fails gracefully if Messages app is unavailable.
Supports multi-language notifications (English and Japanese).
"""

import subprocess
import time
from typing import Callable, Optional
from config import YOUR_PHONE


def notify_imessage(
    email: str,
    name: Optional[str] = None,
    notification_count: int = 0,
    log_callback: Callable[[str, str], None] = None,
) -> None:
    """
    Send an iMessage notification via AppleScript when a reply is detected.
    Alternates between English and Japanese based on notification_count.
    Attempts to open Messages if not running.
    Falls back gracefully if Mac is unavailable.

    Args:
        email: Sender email address
        name: Lead name (used instead of email if provided)
        notification_count: Number of previous notifications (for language alternation)
        log_callback: Function to log messages
    """
    if log_callback is None:
        log_callback = lambda tag, msg: print(f"[{tag}] {msg}")

    try:
        # Use name if provided, otherwise email
        sender = name if name else email

        # Alternate between English and Japanese
        # Even count (0, 2, 4...) = English
        # Odd count (1, 3, 5...) = Japanese
        is_english = (notification_count % 2) == 0

        if is_english:
            # English message
            message = f"Reply from {sender}\nCheck your inbox!"
        else:
            # Japanese message
            message = f"返信がありました\n{sender}さんからです\nメールをチェック"

        # Build AppleScript using account-based approach (more reliable)
        script = f"""
tell application "Messages"
    set targetBuddy to "{YOUR_PHONE}"
    set targetService to 1st account whose service type = iMessage
    send "{message}" to participant targetBuddy of targetService
end tell
"""

        # Try to run osascript
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            timeout=5,
        )

        if result.returncode == 0:
            lang = "EN" if is_english else "JP"
            log_callback("iMSG", f"imessage sent [{lang}] - {sender}")
        else:
            log_callback("WARN", "imessage failed - mac may be unavailable")

    except subprocess.TimeoutExpired:
        # Silent timeout - Mac may be asleep
        log_callback("WARN", "imessage timeout - mac may be asleep")
    except FileNotFoundError:
        # osascript not available (not macOS)
        log_callback("WARN", "imessage not available - not on macOS")
    except Exception as e:
        # Any other error
        log_callback("WARN", f"imessage failed - {str(e)}")


def notify_all(
    email: str,
    name: Optional[str] = None,
    notification_count: int = 0,
    log_callback: Callable[[str, str], None] = None,
) -> None:
    """
    Send notifications via iMessage.
    Single entry point for all notification channels.

    Args:
        email: Sender email address
        name: Lead name (used in message)
        notification_count: Number of previous notifications (for language alternation)
        log_callback: Function to log messages
    """
    notify_imessage(email, name, notification_count, log_callback)
