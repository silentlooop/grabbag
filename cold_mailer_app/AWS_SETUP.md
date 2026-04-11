# AWS EC2 Setup Guide for coldmailer

---

## Table of Contents
1. [What is AWS EC2?](#what-is-aws-ec2)
2. [How It Works](#how-it-works)
3. [Step-by-Step Setup](#step-by-step-setup)
4. [Maintenance](#maintenance)
5. [Regular Commands](#regular-commands)
6. [Troubleshooting](#troubleshooting)

---

## What is AWS EC2?

**EC2 = Elastic Compute Cloud** (fancy name for "virtual computer in the cloud")

### Simple Analogy
Think of it like renting a computer that lives on the internet instead of your desk:

```
Your Mac:
  - Sits on your desk
  - Uses your electricity
  - You manage it
  - Turns off when you restart

AWS EC2 Instance:
  - Sits in Amazon's data center
  - Uses Amazon's electricity
  - Amazon maintains hardware
  - Runs 24/7 without your laptop
  - Costs money (but very cheap for your use case)
```

### Why Use It?

| Benefit | Why It Matters |
|---------|---|
| **24/7 Running** | Your polling loop never stops, even if your Mac sleeps |
| **No Laptop Needed** | You don't need to keep your Mac on |
| **Low Cost** | Free tier = $0 for 12 months, then ~$3-5/month |
| **Always On** | Instant notifications when replies come in |
| **Reliable** | Amazon's infrastructure is more stable than home internet |

---

## How It Works

### Architecture

```
┌─────────────────────────────────────────────────┐
│              YOUR LOCAL MAC                     │
│  (Create CSV, SSH in, upload files)             │
└────────────────┬────────────────────────────────┘
                 │
          SSH Connection (Secure)
                 │
┌────────────────▼────────────────────────────────┐
│         AWS EC2 INSTANCE (Linux)                │
│                                                 │
│  ┌──────────────────────────────────────────┐  │
│  │ coldmailer Application                   │  │
│  │                                          │  │
│  │  ┌─────────────────────────────────────┐ │  │
│  │  │ Polling Loop (Every 30 mins)        │ │  │
│  │  │ - Checks IMAP for replies           │ │  │
│  │  │ - Sends iMessage notifications      │ │  │
│  │  │ - Updates database                  │ │  │
│  │  └─────────────────────────────────────┘ │  │
│  │                                          │  │
│  │  ┌─────────────────────────────────────┐ │  │
│  │  │ Database (coldmailer.db)            │ │  │
│  │  │ - Stores leads                      │ │  │
│  │  │ - Tracks replies                    │ │  │
│  │  └─────────────────────────────────────┘ │  │
│  │                                          │  │
│  │  ┌─────────────────────────────────────┐ │  │
│  │  │ Logs (coldmailer.log)               │ │  │
│  │  │ - Records all activity              │ │  │
│  │  └─────────────────────────────────────┘ │  │
│  └──────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
          │
          │ IMAP/SMTP
          │
┌─────────▼─────────────────────────────────────┐
│     IITB MAIL SERVERS                         │
│  (imap.iitb.ac.in, smtp-auth.iitb.ac.in)    │
└───────────────────────────────────────────────┘
```

### Daily Flow

```
EC2 Instance Running 24/7:

├─ Every 30 minutes:
│  ├─ Check IMAP for new replies
│  ├─ If reply found:
│  │  ├─ Update database (status = replied)
│  │  └─ Send iMessage to your Mac
│  └─ Check if follow-ups are due
│     └─ Send follow-ups if needed
│
├─ When you SSH in & send new batch:
│  ├─ Upload new CSV
│  ├─ Import leads
│  ├─ Send emails
│  └─ Exit (polling keeps running)
│
└─ Logs everything to coldmailer.log
```

---

## Understanding Key Pairs (Theory)

### What Are Key Pairs?

A **key pair** is a security mechanism that allows you to securely connect to your AWS instance without needing a password. It works using **public-key cryptography** (like a digital lock and key).

#### Simple Analogy

```
Password Login (Less Secure):
  You: "It's me, let me in!"
  AWS: "Enter your password"
  ❌ Problem: Hackers can guess passwords

Key Pair Login (Very Secure):
  You: *present private key*
  AWS: *verifies it matches public key*
  ✅ Cryptographically impossible to crack
```

#### How It Works

AWS creates **two keys**:

1. **Public Key** (stored on AWS server)
   - AWS keeps this on the instance
   - Like a mailbox lock

2. **Private Key** (only you have, download as `.pem` file)
   - You keep this safe on your Mac
   - Like the mailbox key

When you SSH in, you provide your private key, AWS verifies it matches the public key, and grants access.

---

### RSA vs ED25519: Two Different Algorithms

When creating a key pair, AWS offers two **methods/algorithms** to generate the keys. They do the same job, just using different math:

#### RSA (Recommended for you)

- **Age:** 1977 (proven, traditional)
- **How it works:** Based on factoring large prime numbers
- **Key size:** 2048-4096 bits (larger files)
- **Security:** ✅ Very secure
- **Compatibility:** Works everywhere (older systems, tools, etc.)
- **Good for:** First-time AWS users, maximum compatibility

**Example RSA private key:**
```
-----BEGIN RSA PRIVATE KEY-----
MIIEpAIBAAKCAQEA1234567890abcdefghijklmnop...
[long encrypted text]
-----END RSA PRIVATE KEY-----
```

#### ED25519

- **Age:** 2011 (newer)
- **How it works:** Based on elliptic curve cryptography
- **Key size:** 256 bits (tiny files)
- **Security:** ✅ Even more secure than RSA
- **Speed:** Faster than RSA
- **Compatibility:** Requires newer SSH tools
- **Good for:** Modern infrastructure, better performance

**Example ED25519 private key:**
```
-----BEGIN OPENSSH PRIVATE KEY-----
b3BlbnNzaC1rZXktdjEAAAAABG5vbmUtbm9uZS1ub25lAA...
[shorter encrypted text]
-----END OPENSSH PRIVATE KEY-----
```

---

### Which Should You Choose?

| Your Situation | Recommendation | Why |
|---|---|---|
| **First AWS deployment** | RSA ✅ | More compatible, widely supported |
| **Tight deadline** | RSA ✅ | Less chance of compatibility issues |
| **Modern setup** | ED25519 | Newer, faster, smaller |
| **Need to use old servers** | RSA ✅ | Guaranteed to work everywhere |

**For coldmailer: Use RSA** - it's more compatible and you don't need the extra performance of ED25519.

---

### Keeping Your Private Key Safe

**IMPORTANT: Your `.pem` file is sensitive!**

```bash
# Do this:
✅ Download and keep it safe (e.g., ~/Downloads/)
✅ Use: chmod 400 coldmailer-key.pem
✅ Back it up in a safe location

# Never do this:
❌ Upload to GitHub
❌ Email to yourself
❌ Commit to git
❌ Share with anyone
❌ Forget where you saved it (you'll lose access to your instance!)
```

If you lose your private key:
- You **cannot SSH into the instance**
- You'll need to terminate the instance and create a new one
- That's why AWS recommends: *"Download the key pair before continuing"* - you can't download it again!

---

## Step-by-Step Setup

### Prerequisites
- AWS account (free tier)
- SSH key pair (AWS generates this - see theory section above)
- Your coldmailer code ready
- Terminal/SSH client (Mac has this built-in)

---

### Step 1: Create AWS Account

1. Go to [aws.amazon.com](https://aws.amazon.com)
2. Click **Create AWS Account**
3. Fill in email, password, account name
4. Add payment method (won't charge for free tier)
5. Verify identity (phone verification)
6. Choose **Basic support plan** (free)
7. Done!

**Time:** 10 minutes

---

### Step 2: Launch EC2 Instance

#### 2.1 Go to EC2 Dashboard
1. Log into AWS Console
2. Search for "EC2"
3. Click **EC2 Dashboard**

#### 2.2 Launch Instance
1. Click **Launch Instance** button
2. Choose AMI (Amazon Machine Image):
   - Select **Ubuntu 22.04 LTS** (free tier eligible)
3. Choose Instance Type:
   - Select **t2.micro** (free tier)
4. Click **Review and Launch**
5. Click **Launch**

#### 2.3 Create Key Pair

When prompted to create a key pair:

1. Click **Create a new key pair**
2. **Name it:** `coldmailer-key`
3. **Select key pair type:**
   - **RSA** ✅ (recommended - see [Understanding Key Pairs](#understanding-key-pairs-theory) section above)
   - ED25519 (also works, but RSA is more compatible)
4. Click **Create key pair**
5. **Download Key Pair** - Your browser will automatically download `coldmailer-key.pem`
6. **Save it somewhere safe:** 
   - Recommended: `~/Downloads/coldmailer-key.pem` (your Mac)
   - Do NOT lose this file! You cannot download it again from AWS.
7. Click **Launch Instances**

**⚠️ Important:** Keep your `.pem` file safe and never share it. See [Keeping Your Private Key Safe](#keeping-your-private-key-safe) above.

**Wait 2-3 minutes for instance to start**

#### 2.4 Get Your Instance IP
1. Go to **EC2 Instances**
2. Find your running instance
3. Copy the **Public IPv4 address** (looks like: `54.123.45.67`)

**Time:** 10 minutes

---

### Step 3: Connect to Your Instance

#### 3.1 Fix Key Permissions (Mac Only - Do Once)
```bash
chmod 400 ~/Downloads/coldmailer-key.pem
```

#### 3.2 SSH Into Instance
```bash
ssh -i ~/Downloads/coldmailer-key.pem ubuntu@YOUR_INSTANCE_IP
```

Replace `YOUR_INSTANCE_IP` with the IP from Step 2.4

**Example:**
```bash
ssh -i ~/Downloads/coldmailer-key.pem ubuntu@54.123.45.67
```

You should see:
```
ubuntu@ip-172-31-XX-XX:~$
```

Congratulations! You're now on your AWS instance! 🎉

**Time:** 5 minutes

---

### Step 4: Install Docker

On your AWS instance terminal, run:

```bash
# Update system packages
sudo apt update

# Install Docker and Docker Compose
sudo apt install docker.io docker-compose -y

# Add ubuntu user to docker group (so you don't need sudo every time)
sudo usermod -aG docker ubuntu

# Verify Docker installation
docker --version
docker-compose --version
```

**Log out and back in for group changes to take effect:**
```bash
exit  # Logout
ssh -i ~/Downloads/coldmailer-key.pem ubuntu@YOUR_INSTANCE_IP  # Log back in
```

**Time:** 5 minutes

---

### Step 5: Clone coldmailer & Build Docker Image

On AWS instance terminal:

```bash
# Go to home directory
cd ~

# Clone your repo (or download zip)
git clone https://github.com/YOUR_USERNAME/cold_mailer_app.git
cd cold_mailer_app

# Build the Docker image
docker build -t coldmailer .

# Verify image was created
docker images | grep coldmailer
```

You should see something like:
```
REPOSITORY    TAG       IMAGE ID      CREATED       SIZE
coldmailer    latest    a1b2c3d4e5f   5 seconds ago 150MB
```

**Time:** 3 minutes (depends on internet speed)

---

### Step 6: Upload Files to AWS Instance

Before configuring, upload your files from Mac to AWS instance:

```bash
# On your Mac (in the project directory):

# Upload cold_mailing_list.csv
scp -i ~/Downloads/coldmailer-key.pem cold_mailing_list.csv ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/

# Upload resume.pdf
scp -i ~/Downloads/coldmailer-key.pem resume.pdf ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/
```

Replace `YOUR_INSTANCE_IP` with your actual IP from Step 2.4

**Time:** 2 minutes

---

### Step 7: Configure .env

On AWS instance:

```bash
# Copy example to .env
cd ~/cold_mailer_app
cp .env.example .env

# Edit .env with your credentials
nano .env
```

In nano editor:
1. Fill in all values:
   - LDAP_ID
   - IITB_TOKEN
   - YOUR_PHONE
   - SENDER_NAME
   - SENDER_BRANCH
   - SENDER_YEAR
   - (Other optional settings as needed)
2. Press `Ctrl+X`
3. Press `Y`
4. Press `Enter`

**Time:** 5 minutes

---

### Step 8: Start Docker Container (Background)

On AWS instance terminal:

```bash
cd ~/cold_mailer_app

# Start the container in background (detached mode)
docker run -d --name coldmailer --restart unless-stopped \
  --env-file .env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer

# Verify it's running
docker ps

# You should see 'coldmailer' container listed with status 'Up'
```

**What this does:**
- `-d` = Run in background
- `--name coldmailer` = Name the container
- `--restart unless-stopped` = Auto-restart if crashes
- `--env-file .env` = Load your environment variables
- `-v` = Mount volumes (files persist on host)
- `coldmailer` = Use the image we built in Step 5

**Time:** 1 minute

---

### Step 9: Test It

Check that the container is running and working:

```bash
# View container status
docker ps

# View logs (real-time)
docker logs -f coldmailer

# You should see:
# [INFO] coldmailer initialised - db: coldmailer.db
# [POLL] checking replies...
# [INFO] No new emails
```

Press `Ctrl+C` to exit log viewer.

**Polling loop is now running 24/7!** ✓

**Time:** 2 minutes

---

## Maintenance

### Checking Container Status

```bash
# Check if container is running
docker ps

# See all containers (including stopped ones)
docker ps -a

# Get container stats (CPU, memory usage)
docker stats coldmailer
```

### Checking Logs

```bash
# View last 20 lines
docker logs --tail 20 coldmailer

# View live logs with timestamps (press Ctrl+C to stop)
docker logs -f --timestamps coldmailer

# View all logs
docker logs coldmailer
```

### Checking Database

```bash
# View all leads
docker exec coldmailer sqlite3 coldmailer.db "SELECT name, email, status FROM leads;"

# View replied leads only
docker exec coldmailer sqlite3 coldmailer.db "SELECT name, email, replied_at FROM leads WHERE status = 'replied';"

# View stats
docker exec coldmailer sqlite3 coldmailer.db "SELECT COUNT(*) as total, SUM(CASE WHEN status = 'replied' THEN 1 ELSE 0 END) as replied FROM leads;"
```

### Restarting Container

If you need to restart:

```bash
cd ~/cold_mailer_app

# Stop the container
docker stop coldmailer

# Remove the old container
docker rm coldmailer

# Start it again
docker run -d --name coldmailer --restart unless-stopped \
  --env-file .env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer

# Verify
docker ps
```

### Stopping Instance

When you want to save money (pause but keep data):

1. Go to AWS EC2 Dashboard
2. Select your instance
3. Click **Instance State** → **Stop**
4. Instance stops (no charges, data saved)
5. To resume: Click **Start**

---

## Regular Commands

### 1. SSH Into Your Instance

```bash
ssh -i ~/Downloads/coldmailer-key.pem ubuntu@YOUR_INSTANCE_IP
```

Save this as a shortcut. Replace `YOUR_INSTANCE_IP` with your actual IP.

---

### 2. Send New Batch (Most Frequent)

**On your Mac:**
```bash
# Create new_batch.csv with your leads
# name,email,company,industry
# John,john@company.com,Company,Industry
# ...

# Upload to AWS (replaces existing CSV)
scp -i ~/Downloads/coldmailer-key.pem new_batch.csv ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/cold_mailing_list.csv
```

**On AWS (via SSH):**
```bash
cd ~/cold_mailer_app

# Run the app inside the container
docker exec -it coldmailer python main.py

# Select [1] Import leads
# Select [2] Send initial emails
# Select [7] Quit
```

**Container keeps running in background!** ✓ Polling never stops.

---

### 3. Check Container Status

```bash
# Check if container is running
docker ps

# View live logs (press Ctrl+C to exit)
docker logs -f coldmailer

# View container stats (CPU, memory)
docker stats coldmailer
```

---

### 4. View Database Stats

```bash
cd ~/cold_mailer_app

# Quick stats
docker exec coldmailer sqlite3 coldmailer.db "SELECT COUNT(*) as total, SUM(CASE WHEN status = 'replied' THEN 1 ELSE 0 END) as replied FROM leads;"

# See all leads with details
docker exec coldmailer sqlite3 coldmailer.db "SELECT name, email, status, sent_at, replied_at FROM leads;"
```

---

### 5. Update Code (If You Make Changes)

```bash
cd ~/cold_mailer_app

# Pull latest from GitHub
git pull origin main

# Rebuild Docker image with new code
docker build -t coldmailer .

# Restart container with new image
docker stop coldmailer
docker rm coldmailer

docker run -d --name coldmailer --restart unless-stopped \
  --env-file .env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer

# Verify it's running
docker ps
```

---

### 6. Update Files (Resume, CSV, etc.)

```bash
# From your Mac, upload new files
scp -i ~/Downloads/coldmailer-key.pem resume_v2.pdf ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/resume.pdf

# Or upload new lead CSV
scp -i ~/Downloads/coldmailer-key.pem new_leads.csv ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/cold_mailing_list.csv

# Files are automatically available to container (mounted volumes)
```

---

### 7. Export Database Backup

```bash
# On your Mac, backup the database
scp -i ~/Downloads/coldmailer-key.pem ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/coldmailer.db ./coldmailer_backup.db

# Or view specific data
ssh -i ~/Downloads/coldmailer-key.pem ubuntu@YOUR_INSTANCE_IP "cd ~/cold_mailer_app && docker exec coldmailer sqlite3 coldmailer.db 'SELECT name, email, status FROM leads;'"
```

---

### 8. Create Alias (Optional but Useful)

Edit your Mac's `~/.zshrc` or `~/.bash_profile`:

```bash
# Add this line
alias ssh-coldmailer='ssh -i ~/Downloads/coldmailer-key.pem ubuntu@YOUR_INSTANCE_IP'
```

Then reload:
```bash
source ~/.zshrc
```

Now you can just type:
```bash
ssh-coldmailer
```

---

## Troubleshooting

### Issue: Can't SSH into Instance

**Problem:** `Connection refused` or `No route to host`

**Solution:**
1. Check instance is running (AWS Dashboard)
2. Check IP address is correct
3. Wait 2-3 minutes after launching (takes time to boot)
4. Check security group allows SSH (port 22)

---

### Issue: Container Not Running

**Problem:** `docker ps` shows nothing or container is not running

**Solution:**
```bash
# Check all containers (including stopped)
docker ps -a

# View container logs to see error
docker logs coldmailer

# Restart container
docker start coldmailer

# Or if needed, rebuild and run:
cd ~/cold_mailer_app
docker build -t coldmailer .
docker run -d --name coldmailer --restart unless-stopped \
  --env-file .env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer
```

---

### Issue: "Permission denied" when running Docker

**Problem:** `docker: permission denied while trying to connect to Docker daemon`

**Solution:**
```bash
# Check if you added user to docker group
groups ubuntu

# If docker not listed, add it:
sudo usermod -aG docker ubuntu

# Log out and back in
exit
ssh -i ~/Downloads/coldmailer-key.pem ubuntu@YOUR_INSTANCE_IP
```

---

### Issue: Running Out of Free Tier Hours

**Problem:** Approaching 750 hours

**Solution:**
1. Set AWS Billing Alert
2. Or manually stop instance when not needed
3. Or use advanced script (see Optional section below)

---

### Issue: Database Locked Error

**Problem:** "database is locked" in logs

**Solution:**
```bash
cd ~/cold_mailer_app

# Restart the container (cleanly stops and restarts)
docker restart coldmailer

# Verify it's running
docker ps
docker logs -f coldmailer
```

---

## Optional: Auto-Shutdown Before 750 Hours

If you want the instance to automatically stop on the 28th of each month (safety buffer):

1. Go to AWS Lambda (not EC2)
2. Create new function
3. Name: `stop-coldmailer`
4. Add trigger: CloudWatch Events
5. Rule: Cron expression: `0 23 28 * ? *` (11:59 PM on 28th)
6. Add code:
```python
import boto3
ec2 = boto3.client('ec2')

def lambda_handler(event, context):
    ec2.stop_instances(InstanceIds=['YOUR_INSTANCE_ID'])
    print('Instance stopped')
    return {'statusCode': 200}
```
7. Deploy

**Result:** Instance auto-stops on 28th, you manually restart on 1st.

---

## Summary (Docker Commands)

| Task | Command | When |
|------|---------|------|
| SSH in | `ssh -i ~/Downloads/coldmailer-key.pem ubuntu@IP` | Always first |
| Check status | `docker ps` | To verify container is running |
| View logs | `docker logs -f coldmailer` | When debugging |
| Send new batch | `scp` CSV, then `docker exec -it coldmailer python main.py` | Whenever you have new leads |
| Check database | `docker exec coldmailer sqlite3 coldmailer.db "SELECT..."` | To see results |
| Restart container | `docker restart coldmailer` | If it crashes |
| Rebuild image | `docker build -t coldmailer .` (after code changes) | When updating code |
| Stop instance | AWS Dashboard → Stop | To save money |

---

## Cost Breakdown

```
12 Months Free Tier:
- EC2 t2.micro: $0
- Data transfer: $0 (within limits)
- Storage: $0 (5GB free)
- TOTAL: $0

After 12 months:
- EC2 t2.micro: ~$3-5/month
- Storage: ~$0.10/month
- Data transfer: ~$0.50/month
- TOTAL: ~$4-6/month
```

**Very cheap for 24/7 running!**

---

## You're Done! 🎉

Your coldmailer is now:
- ✅ Running 24/7 on AWS
- ✅ Checking for replies every 30 minutes
- ✅ Sending iMessage notifications
- ✅ Tracking all replies in database
- ✅ Free for 12 months
- ✅ Only ~$5/month after

**Next steps:**
1. Set up AWS account & EC2 instance (today)
2. Deploy coldmailer (today)
3. Send first batch of 10 leads (today)
4. Wait for replies & enjoy notifications (ongoing)
5. Send new batches as needed (whenever)

---

## Questions?

If you get stuck on any step, the logs will tell you what went wrong:
```bash
tail -50 ~/cold_mailer_app/coldmailer.log
```

Good luck! 🚀
