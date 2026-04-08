# THEORY.md — Cold Mailer Architecture Deep Dive

> How every layer of the cold mailer actually works, from raw TCP bytes to your WhatsApp notification.
> Written for re-reading. Every step is real, every status code is accurate.

---

## Table of Contents

1. [The Big Picture](#1-the-big-picture)
2. [TCP — The Foundation Everything Runs On](#2-tcp--the-foundation-everything-runs-on)
3. [SMTP — How Emails Are Sent](#3-smtp--how-emails-are-sent)
   - 3.1 Port 587 vs Port 25 vs Port 465
   - 3.2 The Full SMTP Conversation, Line by Line
   - 3.3 STARTTLS — Unencrypted to Encrypted, Explained
   - 3.4 AUTH LOGIN — How the Token Is Verified
   - 3.5 MIME — How the Email Body Is Structured
4. [IMAP — How Replies Are Read](#4-imap--how-replies-are-read)
   - 4.1 Port 993 vs Port 143
   - 4.2 The Full IMAP Conversation, Line by Line
   - 4.3 SSL from Byte Zero — How It Differs from STARTTLS
   - 4.4 SEARCH UNSEEN — How Unread Detection Works
   - 4.5 FETCH RFC822 — Getting the Raw Email
   - 4.6 Parsing the email.message Object in Python
5. [SQLite — How State Is Maintained](#5-sqlite--how-state-is-maintained)
   - 5.1 What SQLite Actually Is (No Server, Just a File)
   - 5.2 The Schema and Why Each Column Exists
   - 5.3 The Status State Machine
   - 5.4 Key Queries and When They Fire
   - 5.5 UNIQUE Constraint — Preventing Duplicate Leads
6. [TLS/SSL — The Encryption Layer](#6-tlsssl--the-encryption-layer)
   - 6.1 What TLS Actually Does
   - 6.2 The TLS Handshake, Step by Step
   - 6.3 Symmetric vs Asymmetric Encryption in TLS
   - 6.4 Why Your Token Is Safe After STARTTLS
7. [The Notification Layer](#7-the-notification-layer)
   - 7.1 Twilio WhatsApp — How the API Call Works
   - 7.2 AppleScript + iMessage — How the Mac Bridge Works
8. [The Polling Loop — The Heartbeat of the System](#8-the-polling-loop--the-heartbeat-of-the-system)
9. [The Access Token — Why It Works and Its Limits](#9-the-access-token--why-it-works-and-its-limits)
10. [Full End-to-End Flow, Narrated](#10-full-end-to-end-flow-narrated)

---

## 1. The Big Picture

Your cold mailer is not one thing — it is five distinct systems talking to each other using five different protocols. Understanding each layer separately is the key to debugging it when things go wrong.

```
coldmailer.py
    │
    ├── smtplib ────────────────► SMTP server (smtp-auth.iitb.ac.in:587)
    │                                  │
    │                                  ▼
    │                          recipient's mail server
    │                                  │
    │                                  ▼
    │                          recipient's inbox
    │
    ├── imaplib ────────────────► IMAP server (imap.iitb.ac.in:993)
    │       (polls every 300s)         │
    │                                  ▼
    │                          reads reply from inbox
    │                                  │
    │                                  ▼
    ├── sqlite3 ─────────────────  coldmailer.db
    │       (reads/writes state)
    │
    ├── twilio ──────────────────► Twilio API (api.twilio.com:443)
    │                                  │
    │                                  ▼
    │                          WhatsApp message → your phone
    │
    └── subprocess ──────────────► macOS Messages.app (AppleScript)
                                       │
                                       ▼
                               iMessage → iPhone (via iCloud sync)
```

Each arrow above is a real network connection or system call with its own handshake, authentication, and data format. This document explains all of them.

---

## 2. TCP — The Foundation Everything Runs On

Before any SMTP, IMAP, or HTTPS conversation can happen, a TCP connection must be established. TCP is the transport layer — it is how two computers agree to have a conversation.

### The TCP Three-Way Handshake

When Python runs `smtplib.SMTP("smtp-auth.iitb.ac.in", 587)`, this is what happens at the network level:

```
Your machine                          IITB SMTP Server
     │                                      │
     │ ── SYN ──────────────────────────► │
     │   "I want to connect"               │
     │                                      │
     │ ◄── SYN-ACK ───────────────────── │
     │   "OK, I acknowledge, ready"        │
     │                                      │
     │ ── ACK ──────────────────────────► │
     │   "Acknowledged, connection open"   │
     │                                      │
     │      [TCP connection established]    │
     │                                      │
```

SYN = synchronise. ACK = acknowledge. Only after this three-way handshake does any SMTP, IMAP, or TLS conversation begin. Every protocol in this system sits on top of TCP.

Port 587 means: "I want to connect to the process on the server that is listening on port number 587." The server has many processes — port 25 is one mail server process, port 587 is another, port 993 is the IMAP process. Ports are like apartment numbers in a building.

---

## 3. SMTP — How Emails Are Sent

SMTP stands for Simple Mail Transfer Protocol. It was designed in 1982 and the core of it has not changed. It is a text-based protocol — every command and response is a human-readable string. This is why you can understand exactly what is happening.

### 3.1 Port 587 vs Port 25 vs Port 465

| Port | Name | Who uses it | Encryption |
|------|------|-------------|------------|
| 25   | SMTP | Server-to-server relay | None (or optional STARTTLS) |
| 587  | Submission | Mail clients (like your script) | STARTTLS (starts plain, upgrades) |
| 465  | SMTPS | Legacy clients | SSL from the first byte |

You use port 587 because IITB's server is configured to accept mail from authenticated clients on that port. Port 25 would be rejected — ISPs block outbound port 25 to prevent spam. Port 465 is older and being phased out in favour of 587.

### 3.2 The Full SMTP Conversation, Line by Line

After the TCP handshake, here is the exact conversation that happens. `S:` is the server speaking. `C:` is your script speaking.

```
[TCP connection established on port 587]

S: 220 smtp-auth.iitb.ac.in ESMTP Postfix
```
The `220` status code means "Service ready." This is the server greeting. ESMTP means "Extended SMTP" — it supports modern extensions like STARTTLS and AUTH.

```
C: EHLO localhost
```
`EHLO` is "Extended Hello" (older servers use `HELO`). Your script introduces itself. The name after EHLO does not matter much — `localhost` is fine.

```
S: 250-smtp-auth.iitb.ac.in
S: 250-PIPELINING
S: 250-SIZE 52428800
S: 250-STARTTLS
S: 250-AUTH LOGIN PLAIN
S: 250 8BITMIME
```
The server responds with a list of everything it supports. The `250` code means "OK." Each line is a capability:
- `PIPELINING` — can send multiple commands without waiting
- `SIZE 52428800` — maximum email size (50 MB)
- `STARTTLS` — supports encryption upgrade
- `AUTH LOGIN PLAIN` — accepts these authentication methods
- `8BITMIME` — can handle UTF-8 content

Your script reads this list and sees `STARTTLS`. It now knows it can upgrade the connection.

```
C: STARTTLS
```
Your script requests the encryption upgrade.

```
S: 220 2.0.0 Ready to start TLS
```
The server agrees. At this exact moment, both sides drop into a TLS handshake (explained fully in Section 6). After the TLS handshake completes, the TCP pipe is now encrypted. All bytes flowing through it are ciphertext that only your machine and the server can read.

```
C: EHLO localhost
```
Your script sends EHLO again. This is required — you must re-introduce yourself after the TLS upgrade because the encrypted session is technically a new context.

```
S: 250-smtp-auth.iitb.ac.in
S: 250-AUTH LOGIN PLAIN
S: 250 8BITMIME
```
Note: the server now does NOT list `STARTTLS` in the capabilities — because you are already encrypted. It would be redundant.

```
C: AUTH LOGIN
```
Your script requests to authenticate using the LOGIN method.

```
S: 334 VXNlcm5hbWU6
```
`334` means "server challenge." The string `VXNlcm5hbWU6` is Base64 for `Username:` — the server is asking for your username.

```
C: MjEwMDUweHl6
```
Your LDAP ID encoded in Base64. For example `210050xyz` becomes `MjEwMDUweHl6`.

```
S: 334 UGFzc3dvcmQ6
```
Base64 for `Password:` — the server now wants the password.

```
C: eW91ci10b2tlbi1oZXJl
```
Your access token, Base64 encoded. This is safe because the connection is now encrypted via TLS — the Base64 is not security, it is just encoding.

```
S: 235 2.7.0 Authentication successful
```
`235` means authentication succeeded. The server has verified your LDAP ID and token against its database. Your session is now authenticated.

```
C: MAIL FROM:<210050xyz@iitb.ac.in>
```
Declare who the email is from.

```
S: 250 2.1.0 Ok
```

```
C: RCPT TO:<john@company.com>
```
Declare who the email is going to.

```
S: 250 2.1.5 Ok
```

```
C: DATA
```
Tell the server you are about to send the email body.

```
S: 354 End data with <CR><LF>.<CR><LF>
```
`354` means "go ahead, end with a dot on its own line."

```
C: From: 210050xyz@iitb.ac.in
C: To: john@company.com
C: Subject: Quick question about Acme
C: MIME-Version: 1.0
C: Content-Type: text/plain; charset=utf-8
C:
C: Hi John,
C: I came across Acme and wanted to reach out...
C: .
```
The email headers and body. The single `.` on its own line signals end of data.

```
S: 250 2.0.0 Ok: queued as A1B2C3D4
```
The server has accepted and queued the email. It will now relay it to John's mail server.

```
C: QUIT
```

```
S: 221 2.0.0 Bye
```
TCP connection closes. The email is in IITB's outbound queue.

### 3.3 STARTTLS — Unencrypted to Encrypted, Explained

This is the most important security mechanism in the whole system. Here is exactly what happens at the moment of the STARTTLS upgrade:

```
Before STARTTLS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Your machine ──── plain TCP bytes ──── IITB server
              [EHLO, 250, STARTTLS all visible]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

After "220 Ready to start TLS":
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[TLS Handshake happens — see Section 6 for full detail]

Your machine ──── encrypted bytes ──── IITB server
              [AUTH LOGIN, token, email — all encrypted]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

The key insight: the same TCP socket is reused. There is no new connection. TLS wraps around the existing socket and from that point on, Python's `smtplib` is writing encrypted bytes into it, and `ssl` is handling the encryption/decryption transparently. Your code does not see this — `server.sendmail()` just works, the TLS is invisible to you.

### 3.4 AUTH LOGIN — How the Token Is Verified

When you call `server.login(LDAP_ID, ACCESS_TOKEN)`, smtplib does:
1. Sends `AUTH LOGIN`
2. Receives the Base64 challenge for username
3. Sends your LDAP ID, Base64 encoded
4. Receives the Base64 challenge for password
5. Sends your access token, Base64 encoded

On the server side, IITB's SMTP server (likely Postfix with SASL) takes your LDAP ID and token, and checks them against the SSO/LDAP database. The access token was generated as a scoped credential tied to your LDAP ID specifically for the email service — the server verifies this binding. If the token does not match the LDAP ID, the server returns `535 Authentication credentials invalid` and your script raises `smtplib.SMTPAuthenticationError`.

Base64 is NOT encryption. It is just encoding — any `base64.b64decode()` call reverses it instantly. The reason AUTH LOGIN is safe here is that TLS encryption is already active before AUTH LOGIN is sent. So the Base64 string, while easily decodable, is itself inside an encrypted tunnel that nobody can read.

### 3.5 MIME — How the Email Body Is Structured

When you send an email with `MIMEMultipart` and `MIMEText`, you are building an RFC 2822 message. This is what the raw email looks like when transmitted:

```
From: 210050xyz@iitb.ac.in
To: john@company.com
Subject: Quick question about Acme
MIME-Version: 1.0
Content-Type: multipart/mixed; boundary="===============1234567890=="
Message-ID: <unique-id@iitb.ac.in>
Date: Tue, 07 Apr 2026 12:04:15 +0530

--===============1234567890==
Content-Type: text/plain; charset="utf-8"
Content-Transfer-Encoding: 7bit

Hi John,

I came across Acme and wanted to reach out...

Best,
Your Name

--===============1234567890==--
```

The `boundary` string separates MIME parts. If you attach a file, another `--boundary` section appears with `Content-Type: application/pdf` and the file's bytes encoded in Base64. The receiving mail server knows to split on the boundary and reconstruct each part.

---

## 4. IMAP — How Replies Are Read

IMAP stands for Internet Message Access Protocol. Where SMTP pushes mail out, IMAP pulls mail in. It lets you inspect and manage a mailbox on a remote server without downloading everything permanently.

### 4.1 Port 993 vs Port 143

| Port | Encryption | Notes |
|------|------------|-------|
| 143  | STARTTLS (optional) | Plain text until upgrade requested |
| 993  | SSL/TLS from byte zero | Encrypted from the first moment |

You use port 993 because `imaplib.IMAP4_SSL` opens an SSL socket immediately, before any IMAP protocol bytes are exchanged. This is more secure than port 143 where, if STARTTLS is not requested, credentials can leak in plain text.

### 4.2 The Full IMAP Conversation, Line by Line

```
[SSL handshake happens first — encrypted channel established]

S: * OK Dovecot ready
```
`*` is an IMAP untagged response — it is information, not a direct reply. `OK` means the server is ready. Dovecot is IITB's IMAP server software.

IMAP uses tags. Each command your client sends starts with a tag (like `a001`, `a002`) so responses can be matched back to the right command even if they arrive out of order.

```
C: a001 LOGIN 210050xyz your-access-token
```

```
S: a001 OK [CAPABILITY IMAP4rev1 SASL-IR SORT ...] Logged in
```
`a001 OK` — the command tagged `a001` succeeded. The server also tells you its capabilities in brackets.

```
C: a002 SELECT INBOX
```
Open the INBOX mailbox. You could SELECT any folder — `Sent`, `Drafts`, custom folders etc.

```
S: * 47 EXISTS
S: * 3 RECENT
S: * OK [UNSEEN 45] First unseen
S: * FLAGS (\Answered \Flagged \Deleted \Seen \Draft)
S: a002 OK [READ-WRITE] Select completed
```
The server tells you:
- `47 EXISTS` — 47 total emails in this mailbox
- `3 RECENT` — 3 arrived since last session
- `UNSEEN 45` — message 45 is the first unread one
- `FLAGS` — these are the flags emails can have
- `READ-WRITE` — you can modify this mailbox (mark read, delete etc.)

```
C: a003 SEARCH UNSEEN
```
Find all emails with the `\Seen` flag NOT set — i.e., unread emails.

```
S: * SEARCH 45 46 47
S: a003 OK Search completed
```
Messages 45, 46, and 47 are unread. These are sequence numbers (their position in the mailbox). Your Python code gets back a list `[b'45 46 47']`.

```
C: a004 FETCH 47 (RFC822)
```
Fetch message 47, RFC822 format — that means the full raw email including all headers and the body.

```
S: * 47 FETCH (RFC822 {2847})
S: Received: from mail.company.com by imap.iitb.ac.in...
S: From: John Smith <john@company.com>
S: To: 210050xyz@iitb.ac.in
S: Subject: Re: Quick question about Acme
S: Date: Tue, 07 Apr 2026 12:09:02 +0530
S: MIME-Version: 1.0
S: Content-Type: text/plain
S:
S: Hi, thanks for reaching out...
S: )
S: a004 OK Fetch completed
```
`{2847}` is the byte count of the message. The full raw RFC822 email follows. Python's `imaplib` returns this as `(b'47 (RFC822 {2847})', b'...full email bytes...')`.

```
C: a005 LOGOUT
```

```
S: * BYE Logging out
S: a005 OK Logout completed
```

### 4.3 SSL from Byte Zero — How It Differs from STARTTLS

With IMAP on port 993, the TLS handshake happens before any IMAP bytes are sent:

```
Port 993 (IMAP4_SSL):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[TCP SYN/SYN-ACK/ACK]
[TLS Handshake — full details in Section 6]
[Encrypted channel ready]
S: * OK Dovecot ready        ← first IMAP byte, already encrypted
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Port 143 with STARTTLS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[TCP SYN/SYN-ACK/ACK]
S: * OK Dovecot ready        ← plain text, visible to anyone
C: a001 CAPABILITY
S: * CAPABILITY STARTTLS...  ← still plain text
C: a002 STARTTLS
[TLS Handshake]
[Encrypted channel ready]
C: a003 LOGIN ...            ← now encrypted
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

The difference is meaningful: with port 143, if something goes wrong with STARTTLS negotiation and the client falls back to plain text, your credentials go over the wire unencrypted. Port 993 makes this impossible — there is no plain text mode.

### 4.4 SEARCH UNSEEN — How Unread Detection Works

When IITB's mail server receives a reply from John, it stores the message in your INBOX and sets its flags to nothing — it has no `\Seen` flag. When your script runs `SEARCH UNSEEN`, the IMAP server scans all messages, finds ones without `\Seen`, and returns their sequence numbers.

When you call `mail.fetch(eid, "(RFC822)")` — note: your code does NOT automatically mark the message as read. If you want to mark it as read (so you don't process it again), you add:

```python
mail.store(eid, '+FLAGS', '\\Seen')
```

This sets the `\Seen` flag on the server. The next `SEARCH UNSEEN` will not return this message. This is the right way to track what you have already processed — let the IMAP server track it via flags, rather than maintaining your own set of seen IDs.

### 4.5 FETCH RFC822 — Getting the Raw Email

`RFC822` is a standard that defines the format of an email message — headers, blank line separator, body. The raw bytes your script receives look like this:

```
Return-Path: <john@company.com>
Received: from mail.company.com (mail.company.com [203.0.113.5])
        by imap.iitb.ac.in with ESMTPS
        for <210050xyz@iitb.ac.in>; Tue, 07 Apr 2026 12:09:01 +0530
From: John Smith <john@company.com>
To: 210050xyz@iitb.ac.in
Subject: Re: Quick question about Acme
Date: Tue, 07 Apr 2026 12:09:02 +0530
In-Reply-To: <original-message-id@iitb.ac.in>
References: <original-message-id@iitb.ac.in>
MIME-Version: 1.0
Content-Type: text/plain; charset=utf-8

Hi, thanks for reaching out! I am interested.

On Tue, 07 Apr 2026 at 12:04, 210050xyz@iitb.ac.in wrote:
> I came across Acme and wanted to reach out...
```

The `In-Reply-To` header contains the Message-ID of the original email — this is how email clients thread conversations. Your script can use this to match a reply to the specific email you sent.

### 4.6 Parsing the email.message Object in Python

```python
import email
from email import policy

raw_bytes = msg_data[0][1]
parsed = email.message_from_bytes(raw_bytes, policy=policy.default)

from_address = parsed['From']          # "John Smith <john@company.com>"
subject       = parsed['Subject']      # "Re: Quick question about Acme"
in_reply_to   = parsed['In-Reply-To']  # original message ID
date          = parsed['Date']

# Getting the body (handles plain text emails)
if parsed.is_multipart():
    for part in parsed.walk():
        if part.get_content_type() == "text/plain":
            body = part.get_content()
            break
else:
    body = parsed.get_content()
```

The `From` header often includes the display name — `"John Smith <john@company.com>"`. To extract just the email address:

```python
from email.utils import parseaddr
name, address = parseaddr(parsed['From'])
# name    = "John Smith"
# address = "john@company.com"
```

Then `address` is what you look up in your SQLite leads table.

---

## 5. SQLite — How State Is Maintained

### 5.1 What SQLite Actually Is

SQLite is not a database server. It is a C library that your Python process links against directly. When you call `sqlite3.connect("coldmailer.db")`, Python opens the file `coldmailer.db` in the current directory and memory-maps it. All reads and writes go directly to that file — there is no socket, no network, no authentication. The "database server" is your own Python process.

This makes SQLite:
- Instant to set up — no configuration
- Perfectly fast for this use case (hundreds to thousands of leads)
- Portable — the `.db` file contains everything and can be opened by any SQLite-compatible tool (DB Browser for SQLite is a great GUI for this)

### 5.2 The Schema and Why Each Column Exists

```sql
CREATE TABLE leads (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT,
    email            TEXT UNIQUE,
    company          TEXT,
    status           TEXT DEFAULT 'pending',
    sent_at          TIMESTAMP,
    replied_at       TIMESTAMP,
    followup_sent_at TIMESTAMP,
    reply_content    TEXT,
    notes            TEXT,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**`id INTEGER PRIMARY KEY AUTOINCREMENT`**
Every row gets a unique integer ID automatically. SQLite manages this — you never set it manually. `AUTOINCREMENT` ensures IDs never repeat, even if you delete rows.

**`email TEXT UNIQUE`**
The `UNIQUE` constraint means SQLite will reject any INSERT that tries to add an email that already exists. This is enforced at the database level, not in Python code, so it is bulletproof. When you do:
```python
try:
    conn.execute("INSERT INTO leads (name, email, ...) VALUES (?, ?, ...)", ...)
except sqlite3.IntegrityError:
    pass  # duplicate, skip silently
```
The `IntegrityError` is SQLite telling you the UNIQUE constraint was violated.

**`status TEXT DEFAULT 'pending'`**
The default value means you do not have to specify it on INSERT — a new lead always starts as `pending` automatically.

**`TIMESTAMP` columns**
SQLite does not have a native date type. `TIMESTAMP` is just a TEXT column with a convention. When you store `datetime.now()` as a string, SQLite stores it as `"2026-04-07 12:04:15.234567"`. The magic is that SQLite's `datetime()` and comparison functions understand this format:

```sql
-- Find leads sent more than 3 days ago with no reply
SELECT * FROM leads
WHERE status = 'sent'
AND sent_at < datetime('now', '-3 days');
```

This works because SQLite compares timestamp strings lexicographically — and ISO format timestamps (YYYY-MM-DD HH:MM:SS) happen to sort correctly as strings.

**`reply_content TEXT`**
You store the first 500 characters of the reply body here. This lets you see what the person said without opening your email client. Truncate to 500 so you do not blow up the DB with huge email threads.

### 5.3 The Status State Machine

A state machine is a system where something can be in exactly one state at a time, and it transitions between states only when specific events happen.

```
[pending]
    │
    │ send_email() called
    ▼
[sent]
    │                    │
    │ reply detected     │ 3 days pass, no reply
    ▼                    ▼
[replied]          [followup_sent]
    │                    │
    │ manual update      │ reply detected
    ▼                    ▼
[converted]          [replied]
```

The transitions are:
- `pending → sent`: Your script calls SMTP, email is delivered, `sent_at` is recorded
- `sent → replied`: IMAP polling detects a reply from this email, `replied_at` and `reply_content` are recorded
- `sent → followup_sent`: 3 days have passed with no reply, a follow-up email is sent
- `followup_sent → replied`: The lead eventually replies after the follow-up
- `replied → converted`: You manually update this in the CLI when a deal closes

The `status` column is your single source of truth. Never infer state from timestamps — always check `status`.

### 5.4 Key Queries and When They Fire

**On startup — send pending:**
```sql
SELECT name, email, company FROM leads WHERE status = 'pending';
```

**Every poll — check for overdue follow-ups:**
```sql
SELECT name, email, company FROM leads
WHERE status = 'sent'
AND sent_at < datetime('now', '-3 days');
```

**When a reply is detected from IMAP:**
```sql
UPDATE leads
SET status = 'replied',
    replied_at = ?,
    reply_content = ?
WHERE email = ?;
```

**Dashboard stats:**
```sql
SELECT status, COUNT(*) as count FROM leads GROUP BY status;
```

**Export:**
```sql
SELECT name, email, company, status, sent_at, replied_at FROM leads;
```

### 5.5 UNIQUE Constraint — Preventing Duplicate Leads

If you run your script twice with the same CSV, or accidentally add the same person twice, the UNIQUE constraint on email is the safety net. SQLite's constraint is checked at write time, is atomic, and cannot be bypassed. No amount of concurrent processes or timing can insert the same email twice.

---

## 6. TLS/SSL — The Encryption Layer

TLS (Transport Layer Security) is the protocol that encrypts the connection. SSL was the older name — they are the same thing conceptually, TLS is the modern version. When someone says SSL, they usually mean TLS 1.2 or TLS 1.3.

### 6.1 What TLS Actually Does

TLS does three things:
1. **Authentication** — proves you are talking to the real IITB server, not an impostor
2. **Confidentiality** — encrypts all data so nobody in between can read it
3. **Integrity** — ensures data has not been tampered with in transit

### 6.2 The TLS Handshake, Step by Step

This happens after the `220 Ready to start TLS` in SMTP, or immediately on connection for IMAP port 993:

```
Your machine                              IITB Server
     │                                         │
     │ ── ClientHello ───────────────────────► │
     │   "I support TLS 1.3, here are          │
     │    the cipher suites I can use"          │
     │                                         │
     │ ◄── ServerHello ─────────────────────── │
     │   "Let's use TLS 1.3 with               │
     │    AES-256-GCM cipher"                  │
     │                                         │
     │ ◄── Certificate ─────────────────────── │
     │   Server sends its TLS certificate       │
     │   (contains its public key)              │
     │                                         │
     │   [Your machine verifies the certificate]│
     │   [checks it is signed by a trusted CA] │
     │   [checks hostname matches]             │
     │                                         │
     │ ── KeyExchange ──────────────────────► │
     │   Both sides compute a shared secret    │
     │   using Diffie-Hellman key exchange     │
     │                                         │
     │   [Both sides now have the same         │
     │    symmetric session key — never        │
     │    transmitted over the network]        │
     │                                         │
     │ ── Finished ─────────────────────────► │
     │ ◄── Finished ─────────────────────────  │
     │   Both sides confirm handshake done     │
     │                                         │
     │   [ALL subsequent bytes are encrypted   │
     │    with the shared session key]         │
```

### 6.3 Symmetric vs Asymmetric Encryption in TLS

**Asymmetric encryption** (RSA, Diffie-Hellman): uses a public key and a private key. What one encrypts, only the other can decrypt. Used during the handshake to exchange keys securely.

**Symmetric encryption** (AES-256-GCM): uses a single shared key. Both sides encrypt and decrypt with the same key. Much faster than asymmetric — used for all actual data.

TLS uses both: asymmetric to securely establish a shared symmetric key, then symmetric for everything after. This is called a "hybrid" approach. The shared session key is generated fresh for every connection and is never transmitted over the network — both sides derive it independently using Diffie-Hellman math. This is called **Perfect Forward Secrecy** — even if someone records all your encrypted traffic today and steals your private key tomorrow, they cannot decrypt past sessions.

### 6.4 Why Your Token Is Safe After STARTTLS

Your token is sent during `AUTH LOGIN`. By that point:
1. The TLS handshake is complete
2. A fresh symmetric session key exists only in memory on your machine and the server
3. Your token (Base64 encoded) is encrypted with AES-256 before leaving your network card
4. Even someone who can see all packets between you and the server sees only random ciphertext

The chain of trust: your machine has Python's built-in `certifi` certificate store, which contains certificates from trusted Certificate Authorities (CAs). IITB's server has a certificate signed by one of these CAs. When Python sees the certificate during the handshake, it verifies the signature chain. If anything is wrong (expired cert, wrong hostname, self-signed), Python raises `ssl.SSLCertVerificationError` and the connection is refused.

---

## 7. The Notification Layer

### 7.1 Twilio WhatsApp — How the API Call Works

When you call `client.messages.create(...)`, the Twilio Python library makes an HTTPS POST request to `https://api.twilio.com/2010-04-01/Accounts/{SID}/Messages.json`.

The actual HTTP request looks like:

```
POST /2010-04-01/Accounts/ACxxxxxxxx/Messages.json HTTP/1.1
Host: api.twilio.com
Authorization: Basic {Base64(AccountSID:AuthToken)}
Content-Type: application/x-www-form-urlencoded

From=whatsapp%3A%2B14155238886&To=whatsapp%3A%2B919XXXXXXXXX&Body=Reply+from+john%40company.com
```

Twilio's server receives this, authenticates your Account SID and Auth Token, and routes the message through WhatsApp's Business API to your phone. Twilio has a direct commercial relationship with WhatsApp/Meta — you do not. Twilio is the bridge.

The response comes back as JSON:

```json
{
  "sid": "SMxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "status": "queued",
  "to": "whatsapp:+919XXXXXXXXX",
  "from": "whatsapp:+14155238886",
  "body": "Reply from john@company.com",
  "date_created": "2026-04-07T12:09:03Z"
}
```

`status: "queued"` means Twilio has accepted the message — it will be delivered shortly. The actual delivery status (sent, delivered, read) is tracked via webhooks if you configure them.

**The Twilio sandbox** (during development): The number `+14155238886` is Twilio's shared sandbox number. To use it, you first had to send a WhatsApp message saying "join [word]" to that number to opt in. In production, you would buy a dedicated Twilio WhatsApp number.

### 7.2 AppleScript + iMessage — How the Mac Bridge Works

```python
subprocess.run([
    "osascript", "-e",
    f'tell application "Messages" to send "Reply from {email}" to buddy "+91XXXXXXXXXX"'
])
```

`subprocess.run` creates a child process running `/usr/bin/osascript`. AppleScript is macOS's built-in automation language. `tell application "Messages"` instructs the Messages app to do something. `send "text" to buddy "phone"` finds the contact with that phone number and sends an iMessage.

The Messages app on your Mac has your Apple ID signed in. iMessage is tied to Apple ID — when you send a message, it goes to Apple's servers, which route it to all devices signed in with that Apple ID. Your iPhone, also signed in, receives it instantly via push notification over its persistent APNS (Apple Push Notification Service) connection.

This means the AppleScript runs on your Mac, messages.app sends it to Apple's iMessage infrastructure, and your iPhone receives it — all in under a second, for free, with no third-party service.

The limitation: your Mac must be running, logged in, and the Messages app must have iMessage active. If your Mac is asleep or closed when a reply comes in, the AppleScript will fail silently. This is why WhatsApp via Twilio is the more reliable primary notification — it works even when your Mac is off.

---

## 8. The Polling Loop — The Heartbeat of the System

```python
while True:
    check_replies(conn)
    send_followups(conn)
    time.sleep(300)
```

This is an infinite loop that:
1. Checks IMAP for new replies
2. Checks the DB for follow-up candidates
3. Sleeps for 300 seconds (5 minutes)
4. Repeats forever

### Why sleep() and not threading or async?

`time.sleep(300)` fully suspends the Python process. The OS scheduler removes it from the CPU entirely — it consumes zero CPU while sleeping. After 300 seconds, the OS wakes it up.

For this use case, this is the right choice:
- You do not need sub-second response times for cold email replies
- Threading would add complexity with no benefit here
- Async would require rewriting smtplib and imaplib
- A simple loop is easy to understand, debug, and modify

### IMAP IDLE — The Alternative

IMAP supports a command called `IDLE` which is push-based — the server pushes a notification to your client the moment a new email arrives. This eliminates the 5-minute delay. The downside is that it requires keeping an open, persistent IMAP connection — if the network drops, you need to reconnect and resume IDLE. For a cold mailer, 5 minutes is fast enough, and the simpler polling loop is more robust.

### One Connection Per Poll

Every time `check_replies()` runs, it opens a new IMAP connection, does the search, fetches messages, and logs out. This is intentional — IMAP connections on servers have idle timeouts (typically 30 minutes), and keeping a persistent connection while sleeping 300 seconds is asking for timeouts. Opening fresh is always clean.

---

## 9. The Access Token — Why It Works and Its Limits

The access token you generate at `sso.iitb.ac.in` is a **scoped credential**. IITB's SSO (Single Sign-On) system generates it specifically for the email service (what they call "CC-IITB Email Service"). This means:

**What it can do:**
- Authenticate to `smtp-auth.iitb.ac.in` for sending email
- Authenticate to `imap.iitb.ac.in` for reading your mailbox
- Nothing else in the IITB ecosystem

**What it cannot do:**
- Log into IITB's intranet, Moodle, ERP, or any other system
- Send email as anyone other than your own LDAP ID
- Be used by anyone whose LDAP ID does not match it

**What happens if it expires or is revoked:**
- SMTP returns `535 Authentication credentials invalid`
- IMAP returns `NO Authentication failed`
- Both raise exceptions in Python that you should catch and log
- You visit `sso.iitb.ac.in`, regenerate a new token, and update your `.env` file

**Security recommendation:** Store the token in an environment variable:
```python
import os
ACCESS_TOKEN = os.environ.get("IITB_TOKEN")
```
And set it in your shell:
```bash
export IITB_TOKEN="your-token-here"
```
Or in a `.env` file that is in your `.gitignore`. Never hardcode it in source code.

---

## 10. Full End-to-End Flow, Narrated

Here is the complete journey of one cold email and its reply, from start to notification:

**T=0:00 — Script starts**
- `init_db()` opens or creates `coldmailer.db`. If the leads table does not exist, it is created. If it does, it is opened.
- Leads are inserted (skipping duplicates via UNIQUE constraint).

**T=0:01 — First email send**
- `send_email(conn, "John", "john@company.com", "Acme")` is called.
- Python opens a TCP socket to `smtp-auth.iitb.ac.in` on port 587.
- TCP three-way handshake completes.
- SMTP server sends `220` greeting.
- Script sends `EHLO`, receives capability list including `STARTTLS`.
- Script sends `STARTTLS`.
- TLS handshake: server certificate verified, Diffie-Hellman key exchange, session key established.
- Script sends `EHLO` again (post-TLS).
- Script sends `AUTH LOGIN`, sends LDAP ID Base64, sends token Base64.
- Server returns `235 Authentication successful`.
- Script sends `MAIL FROM`, `RCPT TO`, `DATA`, email body, `.`
- Server returns `250 Ok: queued`.
- SQLite UPDATE: John's status → `sent`, `sent_at = now`.

**T=0:31 — Second email send**
- Same process for the next lead. 30 second delay between sends (`time.sleep(30)`) to avoid rate limiting or spam detection.

**T=5:00 — First poll**
- `check_replies()` runs.
- Python opens SSL socket to `imap.iitb.ac.in` on port 993.
- TLS handshake from byte zero (no STARTTLS needed).
- IMAP `LOGIN` with LDAP ID and token — `OK Logged in`.
- `SELECT INBOX` — server returns EXISTS count and UNSEEN pointer.
- `SEARCH UNSEEN` — returns no new messages (John hasn't replied yet).
- `LOGOUT`. Connection closed.
- `send_followups()` runs — finds no leads older than 3 days yet.
- `time.sleep(300)`.

**T=~120 — John replies in his email client**
- John's mail server sends the reply to IITB's incoming mail server.
- IITB's server stores it in your INBOX folder.
- The message has no `\Seen` flag.

**T=300 — Second poll**
- `check_replies()` opens a fresh IMAP SSL connection.
- `SEARCH UNSEEN` returns `[47]` — one new message.
- `FETCH 47 RFC822` returns the full raw email bytes.
- Python's `email.message_from_bytes()` parses it.
- `parseaddr(parsed['From'])` extracts `"john@company.com"`.
- SQLite SELECT: find lead with this email — found, status is `sent`.
- SQLite UPDATE: status → `replied`, `replied_at = now`, `reply_content = first 500 chars`.
- `notify_whatsapp("john@company.com")`: Twilio HTTPS POST → WhatsApp → your phone.
- `notify_imessage("john@company.com")`: `osascript` subprocess → Messages.app → Apple servers → your iPhone.
- Both notifications arrive on your iPhone within seconds.
- IMAP `STORE 47 +FLAGS \Seen` — mark as read so next poll skips it.
- `LOGOUT`.

**T=3 days+300s — Follow-up check**
- `send_followups()` queries:
  `SELECT ... WHERE status = 'sent' AND sent_at < datetime('now', '-3 days')`
- If any leads match, a follow-up email is sent (same SMTP flow).
- SQLite UPDATE: status → `followup_sent`, `followup_sent_at = now`.

---

*End of THEORY.md — you now know exactly what happens at every layer of this system.*
