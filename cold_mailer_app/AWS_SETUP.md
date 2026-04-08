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

## Step-by-Step Setup

### Prerequisites
- AWS account (free tier)
- SSH key pair (AWS generates this)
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
When prompted:
1. Click **Create a new key pair**
2. Name it: `coldmailer-key`
3. Click **Download Key Pair**
4. Save it somewhere safe (e.g., `~/Downloads/coldmailer-key.pem`)
5. Click **Launch Instances**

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

### Step 4: Install Dependencies

On your AWS instance terminal, run:

```bash
# Update system packages
sudo apt update
sudo apt upgrade -y

# Install Python and pip
sudo apt install python3 python3-pip -y

# Install git
sudo apt install git -y

# Verify installations
python3 --version
pip3 --version
```

**Time:** 5 minutes

---

### Step 5: Clone coldmailer & Install Requirements

On AWS instance terminal:

```bash
# Go to home directory
cd ~

# Clone your repo (or download zip)
git clone https://github.com/YOUR_USERNAME/cold_mailer_app.git
cd cold_mailer_app

# Install Python dependencies
pip3 install -r requirements.txt
```

**Time:** 3 minutes

---

### Step 6: Configure .env

On AWS instance:

```bash
# Copy example to .env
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
2. Press `Ctrl+X`
3. Press `Y`
4. Press `Enter`

**Time:** 5 minutes

---

### Step 7: Upload Initial CSV & Resume

On your Mac (not AWS), upload files:

```bash
# Upload cold_mailing_list.csv
scp -i ~/Downloads/coldmailer-key.pem cold_mailing_list.csv ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/

# Upload resume.pdf
scp -i ~/Downloads/coldmailer-key.pem resume.pdf ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/
```

**Time:** 2 minutes

---

### Step 8: Start Polling Loop (Background)

On AWS instance terminal:

```bash
cd ~/cold_mailer_app

# Start polling loop in background
nohup python3 main.py > coldmailer.log 2>&1 &

# Verify it's running
ps aux | grep python

# You should see the python process listed
```

**Time:** 1 minute

---

### Step 9: Test It

On AWS instance:

```bash
# Check logs
tail -f coldmailer.log

# You should see:
# [INFO] coldmailer initialised - db: coldmailer.db
# [POLL] checking replies...
# [INFO] No new emails
```

Press `Ctrl+C` to exit log viewer.

Polling loop is now **running 24/7!** ✓

**Time:** 2 minutes

---

## Maintenance

### Checking Logs

```bash
# View last 20 lines
tail -20 ~/cold_mailer_app/coldmailer.log

# View live logs (press Ctrl+C to stop)
tail -f ~/cold_mailer_app/coldmailer.log

# View all logs
cat ~/cold_mailer_app/coldmailer.log
```

### Checking Database

```bash
cd ~/cold_mailer_app

# View all leads
sqlite3 coldmailer.db "SELECT name, email, status FROM leads;"

# View replied leads only
sqlite3 coldmailer.db "SELECT name, email, replied_at FROM leads WHERE status = 'replied';"

# View stats
sqlite3 coldmailer.db "SELECT COUNT(*) as total, SUM(CASE WHEN status = 'replied' THEN 1 ELSE 0 END) as replied FROM leads;"
```

### Restarting Polling Loop

If you need to restart:

```bash
cd ~/cold_mailer_app

# Kill existing process
pkill -f "python3 main.py"

# Start again
nohup python3 main.py > coldmailer.log 2>&1 &

# Verify
ps aux | grep python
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

# Upload to AWS
scp -i ~/Downloads/coldmailer-key.pem new_batch.csv ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/cold_mailing_list.csv
```

**On AWS (via SSH):**
```bash
cd ~/cold_mailer_app
python3 main.py
# Select [1] Import leads
# Select [2] Send initial emails
# Select [7] Quit
```

Polling keeps running! ✓

---

### 3. Check Polling Status

```bash
# Check if process is running
ps aux | grep python

# View live logs
tail -f ~/cold_mailer_app/coldmailer.log

# Press Ctrl+C to exit
```

---

### 4. View Database Stats

```bash
cd ~/cold_mailer_app

# Quick stats
sqlite3 coldmailer.db "SELECT COUNT(*) as total, SUM(CASE WHEN status = 'replied' THEN 1 ELSE 0 END) as replied FROM leads;"

# See all leads
sqlite3 coldmailer.db "SELECT name, email, status, sent_at, replied_at FROM leads;"
```

---

### 5. Update Code (If You Make Changes)

```bash
cd ~/cold_mailer_app

# Pull latest from GitHub
git pull origin main

# Restart polling loop
pkill -f "python3 main.py"
nohup python3 main.py > coldmailer.log 2>&1 &
```

---

### 6. Upload New Files

```bash
# From your Mac, upload any file
scp -i ~/Downloads/coldmailer-key.pem LOCAL_FILE ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/

# Example: new resume
scp -i ~/Downloads/coldmailer-key.pem resume_v2.pdf ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/resume.pdf
```

---

### 7. Download Logs (Backup)

```bash
# On your Mac
scp -i ~/Downloads/coldmailer-key.pem ubuntu@YOUR_INSTANCE_IP:~/cold_mailer_app/coldmailer.log ./coldmailer_backup.log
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

### Issue: Process Not Running

**Problem:** `ps aux | grep python` shows nothing

**Solution:**
```bash
# Check logs for errors
tail -100 ~/cold_mailer_app/coldmailer.log

# Restart
nohup python3 main.py > coldmailer.log 2>&1 &
ps aux | grep python  # Verify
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

**Problem:** "database is locked"

**Solution:**
```bash
cd ~/cold_mailer_app

# Kill process
pkill -f "python3 main.py"

# Wait 5 seconds
sleep 5

# Restart
nohup python3 main.py > coldmailer.log 2>&1 &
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

## Summary

| Task | Command | When |
|------|---------|------|
| SSH in | `ssh -i ~/Downloads/coldmailer-key.pem ubuntu@IP` | Always first |
| Send new batch | Upload CSV, run `python3 main.py`, select [1] [2] [7] | Whenever you have new leads |
| Check status | `tail -f coldmailer.log` | When debugging |
| Check database | `sqlite3 coldmailer.db "SELECT..."` | To see results |
| Restart polling | `pkill -f python3` then `nohup python3 main.py...` | If it crashes |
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
