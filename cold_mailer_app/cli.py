"""
CLI module for coldmailer.
Renders all terminal UI using Rich library.
Styling matches Claude Code aesthetic - dark, monospaced, no emoji.
"""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.layout import Layout
from rich.progress import Progress, BarColumn, TextColumn
from rich import box
from typing import List, Dict, Optional
from datetime import datetime
import os

# Initialize Rich console
console = Console()

# Colour scheme (Electric Yellow)
COLOR_PRIMARY = "white"         # electric yellow accent
COLOR_SECONDARY = "white"       # electric yellow highlights
COLOR_SUCCESS = "white"         # electric yellow
COLOR_WARN = "white"            # electric yellow
COLOR_ERROR = "red3"              # red for errors only
COLOR_INFO = "white"            # electric yellow info
COLOR_MUTED = "white"           # electric yellow dim
COLOR_TEXT = "white"            # electric yellow text
COLOR_BORDER = "white"          # electric yellow box borders


class Logger:
    """Manages logging output with tag colouring."""

    def __init__(self) -> None:
        """Initialize logger with empty log history."""
        self.logs: List[Dict[str, str]] = []

    def log(self, tag: str, message: str) -> None:
        """
        Log a message with a tag.

        Args:
            tag: Log tag like [SENT], [REPLY], [POLL], etc.
            message: Message content
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.logs.append({"time": timestamp, "tag": tag, "message": message})

        # Print to console immediately
        color = self._get_tag_color(tag)
        console.print(
            f"{timestamp}  [{tag:<7}]  {message}",
            style=color,
        )

    def _get_tag_color(self, tag: str) -> str:
        """Get Rich colour for a log tag."""
        color_map = {
            "INFO": COLOR_INFO,
            "OK": COLOR_SUCCESS,
            "SENT": COLOR_PRIMARY,
            "REPLY": COLOR_SUCCESS,
            "FOLLOWUP": COLOR_WARN,
            "POLL": COLOR_INFO,
            "iMSG": COLOR_SECONDARY,
            "WARN": COLOR_WARN,
            "ERROR": COLOR_ERROR,
        }
        return color_map.get(tag, COLOR_INFO)

    def get_recent(self, limit: int = 20) -> List[str]:
        """Get recent log lines for display."""
        recent = self.logs[-limit:]
        lines = []
        for entry in recent:
            color = self._get_tag_color(entry["tag"])
            time_text = Text(entry["time"], style=COLOR_INFO)
            tag_text = Text(f"[{entry['tag']:<7}]", style=color)
            msg_text = Text(entry["message"], style=COLOR_TEXT)
            line = f"{entry['time']}  [{entry['tag']:<7}]  {entry['message']}"
            lines.append(line)
        return lines


# Global logger instance
logger = Logger()


def print_header(ldap_id: str) -> None:
    """
    Print the header with app name, user email, and working directory.

    Args:
        ldap_id: User's LDAP ID
    """
    cwd = os.getcwd()
    user_email = f"{ldap_id}@iitb.ac.in"

    header_content = Text()
    header_content.append("coldmailer v1.0.0", style=f"bold {COLOR_PRIMARY}")
    header_content.append("  ", style=COLOR_TEXT)
    header_content.append(user_email, style=COLOR_INFO)
    header_content.append("  ", style=COLOR_TEXT)
    header_content.append(cwd, style=COLOR_INFO)

    panel = Panel(
        header_content,
        style=COLOR_BORDER,
        padding=(0, 1),
    )
    console.print(panel)


def print_main_menu() -> None:
    """Print the main menu."""
    menu_items = [
        "[1]  import leads from cold_mailing_list.csv",
        "[2]  send initial emails",
        "[3]  start polling loop",
        "[4]  view dashboard",
        "[5]  view all leads",
        "[6]  export leads to csv",
        "[7]  quit",
    ]

    content = "\n\n".join(menu_items) + "\n"

    panel = Panel(
        content,
        title=" coldmailer v1.0.0 ",
        style=COLOR_BORDER,
        expand=False,
    )
    console.print(panel)
    console.print()


def print_stats(stats: Dict[str, int]) -> None:
    """
    Print statistics panel.

    Args:
        stats: Dictionary with stats from db.get_stats()
    """
    total = stats.get("total", 0)
    replied = stats.get("replied", 0)
    reply_rate = (100 * replied / (total - stats.get("pending", 0))) if (total - stats.get("pending", 0)) > 0 else 0

    stats_text = f"""TOTAL    PENDING    SENT    REPLIED    GHOSTED    REPLY RATE
{str(total):>4}     {str(stats.get('pending', 0)):>4}      {str(stats.get('sent', 0)):>4}      {str(replied):>4}         {str(stats.get('ghosted', 0)):>4}        {reply_rate:>5.1f}%"""

    panel = Panel(
        stats_text,
        title=" stats ",
        style=COLOR_BORDER,
        expand=False,
    )
    console.print(panel)


def print_logs_panel() -> None:
    """Print recent logs in a panel."""
    recent = logger.get_recent(limit=10)
    logs_text = "\n".join(recent) if recent else "[no logs yet]"

    panel = Panel(
        logs_text,
        title=" log ",
        style=COLOR_BORDER,
        expand=False,
    )
    console.print(panel)


def print_leads_table(leads: List[Dict]) -> None:
    """
    Print leads in a formatted table.

    Args:
        leads: List of lead dictionaries from db.get_all_leads()
    """
    table = Table(box=box.SIMPLE, header_style=f"bold {COLOR_PRIMARY}")

    table.add_column("ID", style=COLOR_INFO)
    table.add_column("Name", style=COLOR_TEXT)
    table.add_column("Email", style=COLOR_TEXT)
    table.add_column("Company", style=COLOR_TEXT)
    table.add_column("Industry", style=COLOR_TEXT)
    table.add_column("Status", style=COLOR_TEXT)
    table.add_column("Sent At", style=COLOR_INFO)
    table.add_column("Replied At", style=COLOR_INFO)

    for i, lead in enumerate(leads):
        # Status colour
        status = lead.get("status", "pending")
        status_color = {
            "pending": COLOR_INFO,
            "sent": COLOR_PRIMARY,
            "followup_1_sent": COLOR_WARN,
            "followup_2_sent": COLOR_SECONDARY,
            "replied": COLOR_SUCCESS,
            "ghosted": f"{COLOR_ERROR} dim",
        }.get(status, COLOR_TEXT)

        # Format timestamps
        sent_at = lead.get("sent_at")
        sent_str = sent_at.split()[0] if sent_at else "-"

        replied_at = lead.get("replied_at")
        replied_str = replied_at.split()[0] if replied_at else "-"

        # Truncate long fields
        email_display = lead["email"][:30] + ".." if len(lead["email"]) > 30 else lead["email"]
        company_display = lead["company"][:20] + ".." if len(lead["company"]) > 20 else lead["company"]

        row_style = COLOR_TEXT

        table.add_row(
            str(i + 1),
            lead["name"],
            email_display,
            company_display,
            lead["industry"],
            Text(status, style=status_color),
            sent_str,
            replied_str,
            style=row_style,
        )

    console.print(table)


def print_error(title: str, message: str) -> None:
    """
    Print an error panel.

    Args:
        title: Error title
        message: Error message
    """
    panel = Panel(
        message,
        title=f" {title} ",
        style=f"bold {COLOR_ERROR}",
        expand=False,
    )
    console.print(panel)


def print_success(title: str, message: str) -> None:
    """
    Print a success panel.

    Args:
        title: Success title
        message: Success message
    """
    panel = Panel(
        message,
        title=f" {title} ",
        style=f"bold {COLOR_SUCCESS}",
        expand=False,
    )
    console.print(panel)


def print_info(title: str, message: str) -> None:
    """
    Print an info panel.

    Args:
        title: Info title
        message: Info message
    """
    panel = Panel(
        message,
        title=f" {title} ",
        style=COLOR_BORDER,
        expand=False,
    )
    console.print(panel)


def prompt_menu_choice() -> str:
    """
    Prompt user for a menu choice.

    Returns:
        User's input string
    """
    console.print()
    choice = console.input(f"[{COLOR_PRIMARY}]> [/{COLOR_PRIMARY}]")
    return choice.strip()


def progress_bar(description: str, total: int) -> Progress:
    """
    Create a progress bar for sending emails.

    Args:
        description: Description text
        total: Total number of items

    Returns:
        Rich Progress object
    """
    progress = Progress(
        TextColumn(description),
        BarColumn(bar_width=30, style=COLOR_PRIMARY),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
    )
    return progress
