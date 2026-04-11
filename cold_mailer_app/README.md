# coldmailer

A Python cold email internship outreach tool for IITB students. Automates sending personalized emails to company recruiters, tracks replies, and sends follow-ups on a schedule.

## Prerequisites

- Python 3.10 or higher
- pip (Python package manager)
- macOS (for iMessage notifications)
- IITB email account (LDAP credentials)
- A resume.pdf file

## Installation

Choose one of the two installation methods below:

### Option 1: Traditional Installation (macOS/Linux/Windows)

1. Clone the repository:
```bash
git clone <repository_url>
cd cold_mailer_app
```

2. Create a virtual environment (optional but recommended):
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Setup steps (see below)

### Option 2: Docker Installation

If you have Docker installed, you can run coldmailer in a containerized environment. This ensures consistency across different machines and simplifies deployment.

#### Prerequisites for Docker:
- Docker and Docker Compose installed ([get Docker here](https://docs.docker.com/get-docker/))
- No need to install Python locally

#### Quick Start with Docker:

1. Clone the repository:
```bash
git clone <repository_url>
cd cold_mailer_app
```

2. Create `.env` and add your configuration (see setup steps below)

3. Place your `resume.pdf` in the project root

4. Create/edit `cold_mailing_list.csv` with your leads

5. Build and run the Docker container:
```bash
docker build -t coldmailer .
docker run -it --env-file .env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer
```

**Or use Docker Compose** (recommended):

Create a `docker-compose.yml` file in the project root:

```yaml
version: '3.8'

services:
  coldmailer:
    build: .
    container_name: coldmailer
    env_file: .env
    volumes:
      - ./resume.pdf:/app/resume.pdf
      - ./cold_mailing_list.csv:/app/cold_mailing_list.csv
      - ./coldmailer.db:/app/coldmailer.db
      - ./logs:/app/logs
    stdin_open: true
    tty: true
```

Then simply run:
```bash
docker-compose up
```

To stop: `docker-compose down`

**Note on iMessage notifications with Docker:**
- iMessage notifications will not work inside a Docker container running on Linux or non-macOS systems (as they require AppleScript on macOS)
- If you need notifications, run the tool directly on macOS instead, or consider using an alternative notification method (Telegram, email, etc.) in future versions

**For detailed Docker setup and advanced deployment options, see [DOCKER_SETUP.md](./DOCKER_SETUP.md).**

---

## Setup Steps

### a. Create .env file

```bash
cp .env.example .env
```

Then edit `.env` and fill in all values:

- `LDAP_ID`: Your IITB LDAP username (e.g., `20BXXXX@iitb.ac.in` without @iitb.ac.in)
- `IITB_TOKEN`: Your IITB access token from [sso.iitb.ac.in](https://sso.iitb.ac.in)
- `YOUR_PHONE`: Your phone number registered with iMessage (format: `+91XXXXXXXXXX`)
- `SENDER_NAME`: Your full name
- `SENDER_BRANCH`: Your branch (e.g., "CSE", "EE", "Mechanical")
- `SENDER_YEAR`: Your year (e.g., "2nd year", "3rd year", "4th year")
- `SENDER_COLLEGE`: Your college (defaults to "IITB")

Optional (adjust as needed):

- `FOLLOWUP_DAYS_1`: Days until first follow-up (default: 4)
- `FOLLOWUP_DAYS_2`: Days until second follow-up (default: 9)
- `SEND_COOLDOWN_MIN`: Min seconds between emails (default: 45)
- `SEND_COOLDOWN_MAX`: Max seconds between emails (default: 90)
- `DAILY_SEND_LIMIT`: Max emails per day (default: 40)
- `WORKING_HOUR_START`: Start of working hours in IST (default: 9)
- `WORKING_HOUR_END`: End of working hours in IST (default: 18)
- `TIMEZONE`: Timezone for scheduling (default: "Asia/Kolkata")

### b. Add your resume

Place your `resume.pdf` in the project root folder. This file will be attached to every email.

### c. Prepare leads

Create or edit `cold_mailing_list.csv` with your target leads. Format:

```csv
name,email,company,industry
John Smith,john@acme.com,Acme Inc.,Fintech
Sarah Johnson,sarah@techcorp.com,TechCorp,SaaS
```

Required columns:
- `name`: Full name of the person (first name is extracted automatically)
- `email`: Email address
- `company`: Company name
- `industry`: Industry (e.g., Fintech, SaaS, AI, etc.)

### d. Customize email templates

Edit these files with your own pitch:

- `template.txt` - Initial cold email
- `followup_1.txt` - First follow-up (sent at day 4 by default)
- `followup_2.txt` - Second follow-up (sent at day 9 by default)

All templates support these placeholders:
- `{name}` - First name extracted from CSV
- `{company}` - Company name
- `{industry}` - Industry
- `{sender_name}` - Your name
- `{sender_college}` - Your college
- `{sender_branch}` - Your branch
- `{sender_year}` - Your year

## Notifications setup

coldmailer uses iMessage to notify you when a reply is detected.
No third-party accounts or API keys needed.

Requirements:
- You must be running macOS
- Messages app must be open and signed in with your Apple ID
- iMessage must be enabled (Messages > Settings > iMessage)
- YOUR_PHONE in .env must be the phone number linked to your Apple ID

How it works:
- When a reply is detected via IMAP polling, the tool sends an iMessage to YOUR_PHONE via AppleScript
- The message says: "coldmailer - reply received - from: email"
- If your Mac is asleep or Messages is closed, the notification is skipped and logged as a warning - the reply is still recorded in the database, you just won't get a live ping
- To make notifications reliable: keep your Mac awake while the polling loop is running, or check the dashboard periodically

Tip: if you want notifications even when your Mac is off, consider adding a Telegram bot later - see the database management section for how to extend the notifier.

## Running the tool

Start the application:

```bash
python main.py
```

You'll see a menu with these options:

### [1] Import leads from cold_mailing_list.csv

Reads leads from `cold_mailing_list.csv` and adds them to the database. Skips duplicates automatically.

### [2] Send initial emails

Sends the initial cold email to all pending leads. Enforces a cooldown between emails and daily send limit. You control when this runs - there's no time restriction on initial sends.

Each send is logged with the recipient email and waiting time:
```
[SENT] -> john@acme.com (waiting 67s...)
```

### [3] Start polling loop

Starts a continuous loop that:
- Polls your inbox every 5 minutes for new replies
- Automatically sends follow-ups at the right time (only during working hours on working days)
- Notifies you via iMessage when someone replies

Press Ctrl+C to stop the polling loop.

### [4] View dashboard

Shows live statistics and recent activity log:
- Total leads, pending, sent, replied, ghosted
- Reply rate percentage
- Scrolling log of all actions with timestamps

### [5] View all leads

Displays all leads in a formatted table with their current status and timestamps.

### [6] Export leads to csv

Saves all leads to `leads_export.csv` with their current status.

### [7] Quit

Closes the application.

## Email templates

Templates have a simple format - first line must start with `SUBJECT:` followed by the subject line. The rest is the email body.

Example:
```
SUBJECT: Internship interest - {company}

Hi {name},

I'm interested in {company}...
```

## Status meanings

- `pending` - Not sent yet
- `sent` - Initial email sent
- `followup_1_sent` - First follow-up sent (day 4)
- `followup_2_sent` - Second follow-up sent (day 9)
- `replied` - Lead replied to any email
- `ghosted` - Completed all follow-ups with no reply

## Placeholder reference

| Placeholder | Source | Example |
|---|---|---|
| `{name}` | First name from CSV | John |
| `{company}` | Company from CSV | Acme Inc. |
| `{industry}` | Industry from CSV | Fintech |
| `{sender_name}` | SENDER_NAME from .env | Manthan Patil |
| `{sender_college}` | SENDER_COLLEGE from .env | IITB |
| `{sender_branch}` | SENDER_BRANCH from .env | CSE |
| `{sender_year}` | SENDER_YEAR from .env | 3rd year |

## Managing the database

### Viewing the database manually

Install [DB Browser for SQLite](https://sqlitebrowser.org/) (free GUI app) and open `coldmailer.db` to see and edit leads visually.

Or use the sqlite3 CLI:

```bash
sqlite3 coldmailer.db
```

### Useful manual queries

See all leads:
```sql
SELECT * FROM leads;
```

See only replied leads:
```sql
SELECT name, email, company, replied_at FROM leads WHERE status = 'replied';
```

Manually mark someone as replied:
```sql
UPDATE leads SET status = 'replied', replied_at = datetime('now') WHERE email = 'john@company.com';
```

Manually mark someone as ghosted:
```sql
UPDATE leads SET status = 'ghosted' WHERE email = 'john@company.com';
```

Reset a lead back to pending (re-send from scratch):
```sql
UPDATE leads SET status = 'pending', sent_at = NULL,
followup_1_sent_at = NULL, followup_2_sent_at = NULL,
replied_at = NULL, reply_content = NULL WHERE email = 'john@company.com';
```

Delete a lead entirely:
```sql
DELETE FROM leads WHERE email = 'john@company.com';
```

See today's send count:
```sql
SELECT COUNT(*) FROM leads WHERE sent_at >= date('now');
```

See your reply rate:
```sql
SELECT
  COUNT(*) as total_sent,
  SUM(CASE WHEN status = 'replied' THEN 1 ELSE 0 END) as replied,
  ROUND(100.0 * SUM(CASE WHEN status = 'replied' THEN 1 ELSE 0 END) / COUNT(*), 1) as reply_rate
FROM leads WHERE status != 'pending';
```

### Resetting the entire database to start fresh

Delete the database file and the tool will recreate it on next run:

```bash
rm coldmailer.db
```

Or clear all data while keeping the schema:

```bash
sqlite3 coldmailer.db "DELETE FROM leads;"
```

### Adding leads manually without a CSV

```sql
INSERT INTO leads (name, email, company, industry)
VALUES ('John Smith', 'john@company.com', 'Acme Inc.', 'Fintech');
```

### Changing the follow-up timing

Edit `FOLLOWUP_DAYS_1` and `FOLLOWUP_DAYS_2` in `.env`. Changes take effect immediately on the next poll - no restart needed.

### Changing the email template mid-campaign

Just edit `template.txt`, `followup_1.txt`, or `followup_2.txt` directly. Templates are read fresh on every send - no restart needed.

Leads that were already sent the initial email will receive the updated follow-up template on day 4.

### Changing the send cooldown or daily limit

Edit `SEND_COOLDOWN_MIN`, `SEND_COOLDOWN_MAX`, `DAILY_SEND_LIMIT` in `.env`. Changes take effect on the next send session.

## Important notes

- **Real identity**: The tool sends from your actual IITB email. Your recipients will know who you are.
- **Token expiry**: Your IITB token expires and needs to be regenerated at [sso.iitb.ac.in](https://sso.iitb.ac.in).
- **Daily limits**: The default limit is 40 emails/day. Do not raise it too high - SMTP servers have rate limits.
- **Follow-up timing**: Follow-ups only send during working hours (9AM-6PM IST) on working days. They skip weekends and Indian public holidays.
- **iMessage notifications**: Only works on macOS with Messages app running and signed in to iMessage. Fails silently if not available.
- **Never commit**: Do not commit `.env` or `.db` files to GitHub.

## Troubleshooting

### IMAP poll failed: SSLV3_ALERT_HANDSHAKE_FAILURE

This means Python's SSL library and IITB's IMAP server could not agree on a cipher suite during the TLS handshake. This is already handled in the code via `iitb_ssl.py` which sets a permissive cipher context. If you still see this error:

1. Check your Python version — use Python 3.10 or higher:
   ```bash
   python3 --version
   ```

2. Check your OpenSSL version:
   ```bash
   python3 -c "import ssl; print(ssl.OPENSSL_VERSION)"
   ```
   You need OpenSSL 1.1.1 or higher.

3. If on macOS and using system Python — switch to Homebrew Python:
   ```bash
   brew install python
   brew link python
   ```

4. Test the raw connection manually:
   ```bash
   nc -zv imap.iitb.ac.in 993
   ```
   If this times out, IITB's IMAP server may be temporarily down.

5. Regenerate your SSO access token at [sso.iitb.ac.in](https://sso.iitb.ac.in) — an expired token also causes handshake-looking errors.

### "SMTP connection failed"
- Check your LDAP_ID and IITB_TOKEN are correct
- Verify IITB email servers are reachable (try telnet)
- Token may have expired - regenerate at sso.iitb.ac.in
- Port 587 may be blocked on your current network (common on public Wi-Fi) - try on phone hotspot or IITB campus network

### "Resume not found"
- Place your `resume.pdf` in the project root
- Emails will still send without the attachment

### "No new replies"
- IMAP polling checks INBOX only - check that emails are going there
- Unseen emails will be marked as seen after checking

### iMessage not notifying
- Only works on macOS with Messages app running and signed in to iMessage
- Verify YOUR_PHONE in .env matches the number linked to your Apple ID (include country code: +91XXXXXXXXXX)
- If your Mac is asleep or Messages is closed, notifications are skipped (replies are still recorded in the database)
- Check the log panel for [iMSG] tags to see if notifications are being sent
- Open the Messages app manually before starting the polling loop

## CSV format details

The tool expects a CSV with exactly these columns (order matters):

```
name,email,company,industry
```

Example cold_mailing_list.csv:
```
name,email,company,industry
John Smith,john@acme.com,Acme Inc.,Fintech
Sarah Johnson,sarah@techcorp.com,TechCorp,SaaS
Alex Chen,alex@ailab.io,AI Lab,AI/ML
```

Notes:
- No role/title column
- Email must be unique (duplicates are skipped)
- First name is extracted from the name field automatically using split()[0]

## Deployment

### AWS EC2 Deployment

For detailed AWS setup instructions, see [AWS_SETUP.md](./AWS_SETUP.md).

### Docker Deployment to AWS

You can deploy the Docker container to AWS using several options:

#### Option 1: EC2 Instance with Docker

1. Launch an EC2 instance (Ubuntu 22.04 LTS)
2. Install Docker:
```bash
sudo apt update
sudo apt install docker.io -y
sudo usermod -aG docker ubuntu
```

3. Clone the repo and build:
```bash
git clone <repository_url>
cd cold_mailer_app
docker build -t coldmailer .
docker run -d --restart unless-stopped --env-file .env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer
```

#### Option 2: AWS ECS (Elastic Container Service)

For scalable production deployments, push your Docker image to AWS ECR and deploy via ECS.

#### Option 3: AWS App Runner

AWS App Runner can deploy directly from your Docker image with minimal configuration.

---

## Architecture

The tool is modular - each Python file handles one responsibility:

- `config.py` - Loads environment variables
- `db.py` - SQLite database operations
- `mailer.py` - SMTP sending logic
- `reader.py` - IMAP polling for replies
- `notifier.py` - iMessage notifications via AppleScript
- `scheduler.py` - Working hours and holiday logic
- `cli.py` - Terminal UI rendering
- `main.py` - Entry point and menu loop

## License

For educational use only. Use responsibly and follow all applicable email regulations and IITB policies.
