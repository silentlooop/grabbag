"""
Database module for coldmailer.
Handles all SQLite operations on the leads table.
No other module touches the database directly.
"""

import sqlite3
import csv
from datetime import datetime
from typing import Optional, List, Dict, Tuple
from config import DB_PATH


class Database:
    """Manages SQLite database operations for coldmailer."""

    def __init__(self, db_path: str = DB_PATH) -> None:
        """
        Initialize database connection.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.conn: Optional[sqlite3.Connection] = None

    def connect(self) -> None:
        """Open connection to database."""
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row

    def close(self) -> None:
        """Close database connection."""
        if self.conn:
            self.conn.close()

    def init_db(self) -> None:
        """Create leads table if it does not exist."""
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                company TEXT NOT NULL,
                industry TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                sent_at TIMESTAMP,
                followup_1_sent_at TIMESTAMP,
                followup_2_sent_at TIMESTAMP,
                replied_at TIMESTAMP,
                reply_content TEXT,
                notification_count INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """
        )
        self.conn.commit()

    def import_leads(self, csv_path: str) -> Tuple[int, int]:
        """
        Import leads from CSV file.
        Skips duplicates via UNIQUE constraint on email.

        Args:
            csv_path: Path to cold_mailing_list.csv file

        Returns:
            Tuple of (imported_count, skipped_count)
        """
        if not self.conn:
            self.connect()

        imported = 0
        skipped = 0

        try:
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                cursor = self.conn.cursor()

                for row in reader:
                    try:
                        cursor.execute(
                            """
                            INSERT INTO leads (name, email, company, industry, status)
                            VALUES (?, ?, ?, ?, 'pending')
                        """,
                            (row["name"], row["email"], row["company"], row["industry"]),
                        )
                        imported += 1
                    except sqlite3.IntegrityError:
                        # Email already exists (UNIQUE constraint)
                        skipped += 1

                self.conn.commit()
        except Exception:
            raise

        return imported, skipped

    def get_pending(self) -> List[Dict]:
        """
        Get all leads with status = 'pending'.

        Returns:
            List of lead dictionaries
        """
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM leads WHERE status = 'pending'")
        return [dict(row) for row in cursor.fetchall()]

    def get_followup_1_due(self) -> List[Dict]:
        """
        Get all leads eligible for follow-up 1.
        Status = 'sent' and sent_at is older than FOLLOWUP_DAYS_1.

        Returns:
            List of lead dictionaries
        """
        if not self.conn:
            self.connect()

        from config import FOLLOWUP_DAYS_1

        cursor = self.conn.cursor()
        cursor.execute(
            f"""
            SELECT * FROM leads
            WHERE status = 'sent'
            AND sent_at < datetime('now', '-{FOLLOWUP_DAYS_1} days')
        """
        )
        return [dict(row) for row in cursor.fetchall()]

    def get_followup_2_due(self) -> List[Dict]:
        """
        Get all leads eligible for follow-up 2.
        Status = 'followup_1_sent' and followup_1_sent_at is older than FOLLOWUP_DAYS_2.

        Returns:
            List of lead dictionaries
        """
        if not self.conn:
            self.connect()

        from config import FOLLOWUP_DAYS_2

        cursor = self.conn.cursor()
        cursor.execute(
            f"""
            SELECT * FROM leads
            WHERE status = 'followup_1_sent'
            AND followup_1_sent_at < datetime('now', '-{FOLLOWUP_DAYS_2} days')
        """
        )
        return [dict(row) for row in cursor.fetchall()]

    def mark_sent(self, email: str) -> None:
        """Mark lead as sent (initial email)."""
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()
        cursor.execute(
            """
            UPDATE leads
            SET status = 'sent', sent_at = datetime('now')
            WHERE email = ?
        """,
            (email,),
        )
        self.conn.commit()

    def mark_followup_1_sent(self, email: str) -> None:
        """Mark lead as follow-up 1 sent."""
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()
        cursor.execute(
            """
            UPDATE leads
            SET status = 'followup_1_sent', followup_1_sent_at = datetime('now')
            WHERE email = ?
        """,
            (email,),
        )
        self.conn.commit()

    def mark_followup_2_sent(self, email: str) -> None:
        """Mark lead as follow-up 2 sent."""
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()
        cursor.execute(
            """
            UPDATE leads
            SET status = 'followup_2_sent', followup_2_sent_at = datetime('now')
            WHERE email = ?
        """,
            (email,),
        )
        self.conn.commit()

    def mark_replied(self, email: str, content: str) -> None:
        """
        Mark lead as replied and store reply content (first 500 chars).

        Args:
            email: Lead email address
            content: Reply email body text
        """
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()
        cursor.execute(
            """
            UPDATE leads
            SET status = 'replied', replied_at = datetime('now'), reply_content = ?,
                notification_count = notification_count + 1
            WHERE email = ?
        """,
            (content[:500], email),
        )
        self.conn.commit()

    def mark_ghosted(self, email: str) -> None:
        """Mark lead as ghosted (no reply after all follow-ups)."""
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()
        cursor.execute(
            """
            UPDATE leads
            SET status = 'ghosted'
            WHERE email = ?
        """,
            (email,),
        )
        self.conn.commit()

    def get_stats(self) -> Dict[str, int]:
        """
        Get campaign statistics.

        Returns:
            Dictionary with total, pending, sent, replied, ghosted,
            followup_1_sent, followup_2_sent counts
        """
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()

        stats = {}
        stats["total"] = cursor.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        stats["pending"] = cursor.execute(
            "SELECT COUNT(*) FROM leads WHERE status = 'pending'"
        ).fetchone()[0]
        stats["sent"] = cursor.execute(
            "SELECT COUNT(*) FROM leads WHERE status = 'sent'"
        ).fetchone()[0]
        stats["replied"] = cursor.execute(
            "SELECT COUNT(*) FROM leads WHERE status = 'replied'"
        ).fetchone()[0]
        stats["ghosted"] = cursor.execute(
            "SELECT COUNT(*) FROM leads WHERE status = 'ghosted'"
        ).fetchone()[0]
        stats["followup_1_sent"] = cursor.execute(
            "SELECT COUNT(*) FROM leads WHERE status = 'followup_1_sent'"
        ).fetchone()[0]
        stats["followup_2_sent"] = cursor.execute(
            "SELECT COUNT(*) FROM leads WHERE status = 'followup_2_sent'"
        ).fetchone()[0]

        return stats

    def get_all_leads(self) -> List[Dict]:
        """
        Get all leads for table view.

        Returns:
            List of all lead dictionaries
        """
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM leads ORDER BY created_at DESC")
        return [dict(row) for row in cursor.fetchall()]

    def export_csv(self, path: str) -> int:
        """
        Export all leads to CSV file.

        Args:
            path: Path to output CSV file

        Returns:
            Number of leads exported
        """
        if not self.conn:
            self.connect()

        leads = self.get_all_leads()

        if not leads:
            return 0

        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                fieldnames = [
                    "name",
                    "email",
                    "company",
                    "industry",
                    "status",
                    "sent_at",
                    "followup_1_sent_at",
                    "followup_2_sent_at",
                    "replied_at",
                ]
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()

                for lead in leads:
                    writer.writerow(
                        {
                            "name": lead["name"],
                            "email": lead["email"],
                            "company": lead["company"],
                            "industry": lead["industry"],
                            "status": lead["status"],
                            "sent_at": lead["sent_at"],
                            "followup_1_sent_at": lead["followup_1_sent_at"],
                            "followup_2_sent_at": lead["followup_2_sent_at"],
                            "replied_at": lead["replied_at"],
                        }
                    )
        except Exception:
            raise

        return len(leads)

    def get_today_sent_count(self) -> int:
        """
        Get number of emails sent today.

        Returns:
            Count of emails sent since midnight IST
        """
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()
        result = cursor.execute(
            "SELECT COUNT(*) FROM leads WHERE sent_at >= date('now')"
        ).fetchone()
        return result[0] if result else 0

    def get_lead_by_email(self, email: str) -> Dict:
        """
        Get a single lead by email address.

        Args:
            email: Lead email address

        Returns:
            Lead dictionary or None if not found
        """
        if not self.conn:
            self.connect()

        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM leads WHERE email = ?", (email,))
        row = cursor.fetchone()
        return dict(row) if row else None
