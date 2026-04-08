"""
Configuration module for coldmailer.
Loads environment variables from .env file and exports all config as constants.
Uses python-dotenv for secure credential management.
"""

import os
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# IITB Authentication
LDAP_ID: str = os.getenv("LDAP_ID", "")
IITB_TOKEN: str = os.getenv("IITB_TOKEN", "")

# Personal contact info
# YOUR_PHONE is used by iMessage via AppleScript — must be the number registered with iMessage on this Mac
YOUR_PHONE: str = os.getenv("YOUR_PHONE", "")

# Email campaign timing (days)
FOLLOWUP_DAYS_1: int = int(os.getenv("FOLLOWUP_DAYS_1", "4"))
FOLLOWUP_DAYS_2: int = int(os.getenv("FOLLOWUP_DAYS_2", "9"))

# Send rate limiting
SEND_COOLDOWN_MIN: int = int(os.getenv("SEND_COOLDOWN_MIN", "45"))
SEND_COOLDOWN_MAX: int = int(os.getenv("SEND_COOLDOWN_MAX", "90"))
DAILY_SEND_LIMIT: int = int(os.getenv("DAILY_SEND_LIMIT", "40"))

# Working hours (IST)
WORKING_HOUR_START: int = int(os.getenv("WORKING_HOUR_START", "9"))
WORKING_HOUR_END: int = int(os.getenv("WORKING_HOUR_END", "18"))
TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Kolkata")

# Sender profile
SENDER_NAME: str = os.getenv("SENDER_NAME", "")
SENDER_COLLEGE: str = os.getenv("SENDER_COLLEGE", "IITB")
SENDER_BRANCH: str = os.getenv("SENDER_BRANCH", "")
SENDER_YEAR: str = os.getenv("SENDER_YEAR", "")

# Database and file paths
DB_PATH: str = "coldmailer.db"
RESUME_PATH: str = "resume.pdf"
LEADS_CSV_PATH: str = "cold_mailing_list.csv"

# SMTP Configuration
SMTP_HOST: str = "smtp-auth.iitb.ac.in"
SMTP_PORT: int = 587

# IMAP Configuration
IMAP_HOST: str = "imap.iitb.ac.in"
IMAP_PORT: int = 993

# App version
APP_VERSION: str = "1.0.0"

# Validation function
def validate_config() -> tuple[bool, list[str]]:
    """
    Validate that all required environment variables are set.

    Returns:
        Tuple of (is_valid, list_of_missing_keys)
    """
    required_keys = [
        "LDAP_ID",
        "IITB_TOKEN",
        "YOUR_PHONE",
        "SENDER_NAME",
        "SENDER_BRANCH",
        "SENDER_YEAR",
    ]

    missing = []
    for key in required_keys:
        if not os.getenv(key):
            missing.append(key)

    return len(missing) == 0, missing
