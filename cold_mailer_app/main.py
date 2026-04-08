"""
coldmailer - Python cold email internship outreach tool.
Entry point and main event loop.

This module initializes the application, validates prerequisites,
and displays the main menu for all operations.
"""

import os
import sys
import time
from typing import Callable

from config import (
    LDAP_ID,
    DB_PATH,
    RESUME_PATH,
    LEADS_CSV_PATH,
    validate_config,
)
from db import Database
from mailer import run_send_session, run_followup_1, run_followup_2
from reader import check_replies
from scheduler import should_send_followup
from cli import (
    logger,
    console,
    print_header,
    print_main_menu,
    print_error,
    print_success,
    print_info,
    print_stats,
    print_logs_panel,
    print_leads_table,
    prompt_menu_choice,
)


def log_callback(tag: str, message: str) -> None:
    """
    Global log callback for all modules.

    Args:
        tag: Log tag
        message: Log message
    """
    logger.log(tag, message)


def check_prerequisites() -> bool:
    """
    Check that all required files and configuration exist.
    Returns False and prints error if any prerequisite is missing.

    Returns:
        True if all prerequisites met, False otherwise
    """
    errors = []

    # Check .env exists
    if not os.path.exists(".env"):
        errors.append(".env file not found. Please copy .env.example to .env and fill in values.")

    # Check resume.pdf exists
    if not os.path.exists(RESUME_PATH):
        errors.append(f"{RESUME_PATH} not found. Please add your resume to the project folder.")

    # Check cold_mailing_list.csv exists
    if not os.path.exists(LEADS_CSV_PATH):
        errors.append(f"{LEADS_CSV_PATH} not found. Please create it with your leads data.")

    # Check config validation
    is_valid, missing_keys = validate_config()
    if not is_valid:
        errors.append(f"Missing environment variables: {', '.join(missing_keys)}")

    if errors:
        print_error("Setup Error", "\n\n".join(errors))
        return False

    return True


def import_leads_menu(db: Database) -> None:
    """Handle leads import from CSV."""
    try:
        imported, skipped = db.import_leads(LEADS_CSV_PATH)
        msg = f"Imported {imported} leads"
        if skipped > 0:
            msg += f" (skipped {skipped} duplicates)"
        print_success("Import Complete", msg)
        log_callback("INFO", f"Imported {imported} leads from {LEADS_CSV_PATH}")
    except Exception as e:
        print_error("Import Failed", str(e))
        log_callback("ERROR", f"Import failed: {str(e)}")


def send_emails_menu(db: Database) -> None:
    """Handle sending initial emails."""
    print_info("Sending", "Starting initial email send session...")
    log_callback("INFO", "Send session initiated")

    count = run_send_session(db, log_callback)

    print_stats(db.get_stats())
    if count > 0:
        print_success("Send Complete", f"Sent {count} initial emails")
    else:
        print_info("Send Status", "No emails sent")


def polling_loop_menu(db: Database) -> None:
    """Handle the polling loop for replies."""
    print_info("Polling Loop", "Starting polling loop. Press Ctrl+C to stop.")
    log_callback("INFO", "Polling loop started")

    try:
        while True:
            log_callback("POLL", "checking replies...")

            # Check for replies
            reply_count = check_replies(db, log_callback)

            # Check if it's working time and send follow-ups if due
            if should_send_followup():
                fu1_count = run_followup_1(db, log_callback)
                fu2_count = run_followup_2(db, log_callback)
            else:
                fu1_count = 0
                fu2_count = 0

            # Print status
            stats = db.get_stats()
            if logger.logs:
                last_time = logger.logs[-1]['time']
            else:
                last_time = time.strftime("%H:%M:%S")
            console.print(f"[{last_time}]  [POLL]  Done. Next check in 5 mins. Stats: {stats['total']} total, {stats['replied']} replied")

            # Sleep 30 minutes before next poll
            try:
                time.sleep(1800)  # 30 minutes
            except KeyboardInterrupt:
                print_info("Polling Stopped", "Exiting polling loop.")
                log_callback("INFO", "Polling loop stopped by user")
                break

    except KeyboardInterrupt:
        print_info("Polling Stopped", "Exiting polling loop.")
        log_callback("INFO", "Polling loop stopped by user")


def dashboard_menu(db: Database) -> None:
    """Display dashboard with stats and logs."""
    stats = db.get_stats()

    console.clear()
    print_header(LDAP_ID)
    print_stats(stats)
    print_logs_panel()
    console.print()


def leads_table_menu(db: Database) -> None:
    """Display all leads in a table."""
    leads = db.get_all_leads()

    if not leads:
        print_info("Leads Table", "No leads in database yet. Use option [1] to import.")
        return

    console.clear()
    print_header(LDAP_ID)
    print_leads_table(leads)
    console.print()


def export_csv_menu(db: Database) -> None:
    """Export leads to CSV file."""
    export_path = "leads_export.csv"

    try:
        count = db.export_csv(export_path)
        print_success("Export Complete", f"Exported {count} leads to {export_path}")
        log_callback("INFO", f"Exported {count} leads to {export_path}")
    except Exception as e:
        print_error("Export Failed", str(e))
        log_callback("ERROR", f"Export failed: {str(e)}")


def main() -> None:
    """Main entry point and event loop."""
    # Check prerequisites
    if not check_prerequisites():
        sys.exit(1)

    # Initialize database
    db = Database()
    db.init_db()
    log_callback("INFO", f"coldmailer initialised - db: {DB_PATH}")

    # Main loop
    while True:
        console.clear()
        print_header(LDAP_ID)
        print_main_menu()

        choice = prompt_menu_choice()

        if choice == "1":
            import_leads_menu(db)
            input("Press Enter to continue...")

        elif choice == "2":
            send_emails_menu(db)
            input("Press Enter to continue...")

        elif choice == "3":
            polling_loop_menu(db)

        elif choice == "4":
            dashboard_menu(db)
            input("Press Enter to continue...")

        elif choice == "5":
            leads_table_menu(db)
            input("Press Enter to continue...")

        elif choice == "6":
            export_csv_menu(db)
            input("Press Enter to continue...")

        elif choice == "7":
            print_info("Goodbye", "coldmailer exiting.")
            log_callback("INFO", "Application closed")
            db.close()
            sys.exit(0)

        else:
            print_error("Invalid", "Please enter a valid option (1-7)")
            time.sleep(1)


if __name__ == "__main__":
    main()
