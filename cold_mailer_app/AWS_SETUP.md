# AWS EC2 Setup Guide - coldmailer

Quick reference for running coldmailer 24/7 on AWS.

---

## Directory Structure (Actual Setup)

Your code is located at:
```
/home/ubuntu/IITB_Projects/cold_mailer_app/
├─ .env                          (your credentials)
├─ resume.pdf                    (your resume)
├─ cold_mailing_list.csv         (your leads)
├─ coldmailer.db                 (database - auto-created)
├─ Dockerfile                    (Docker configuration)
├─ docker-compose.yml            (not used, running manual docker)
├─ main.py                       (app entry point)
├─ config.py, db.py, mailer.py   (app code)
└─ ... (other files)
```

---

## Initial Setup (One-Time)

### Step 1: SSH Into Instance
```bash
ssh -i ~/Downloads/coldmailer-key.pem ubuntu@YOUR_INSTANCE_IP
```

### Step 2: Install Docker
```bash
sudo apt update
sudo apt install docker.io -y
sudo usermod -aG docker ubuntu
exit  # Log out and back in
ssh -i ~/Downloads/coldmailer-key.pem ubuntu@YOUR_INSTANCE_IP
```

### Step 3: Clone Code
```bash
cd ~
git clone https://github.com/YOUR_USERNAME/cold_mailer_app.git IITB_Projects/cold_mailer_app
cd ~/IITB_Projects/cold_mailer_app
```

### Step 4: Upload Files (From Your Mac)
```bash
scp -i ~/Downloads/coldmailer-key.pem resume.pdf ubuntu@YOUR_INSTANCE_IP:~/IITB_Projects/cold_mailer_app/
scp -i ~/Downloads/coldmailer-key.pem cold_mailing_list.csv ubuntu@YOUR_INSTANCE_IP:~/IITB_Projects/cold_mailer_app/
```

### Step 5: Configure .env
```bash
cp .env.example .env
nano .env
# Fill in: LDAP_ID, IITB_TOKEN, YOUR_PHONE, SENDER_NAME, SENDER_BRANCH, SENDER_YEAR
# Save: Ctrl+X, Y, Enter
```

### Step 6: Build Docker Image
```bash
cd ~/IITB_Projects/cold_mailer_app
docker build -t coldmailer .
```

### Step 7: Start Docker Container
```bash
docker run -d --name coldmailer --restart unless-stopped \
  -v $(pwd)/.env:/app/.env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer

# Verify it's running
docker logs -f coldmailer
```

---

## Daily Use Commands

### Check If Container is Running
```bash
docker ps
# Should show 'coldmailer' with status 'Up'
```

### View Logs (Real-time)
```bash
docker logs -f coldmailer
# Press Ctrl+C to exit
```

### View Last 50 Lines of Logs
```bash
docker logs --tail 50 coldmailer
```

### Check Database Stats
```bash
cd ~/IITB_Projects/cold_mailer_app
docker exec coldmailer sqlite3 coldmailer.db "SELECT COUNT(*) as total, SUM(CASE WHEN status = 'replied' THEN 1 ELSE 0 END) as replied FROM leads;"
```

### View All Leads
```bash
docker exec coldmailer sqlite3 coldmailer.db "SELECT name, email, status FROM leads;"
```

### Upload New Batch of Leads (From Mac)
```bash
scp -i ~/Downloads/coldmailer-key.pem new_leads.csv ubuntu@YOUR_INSTANCE_IP:~/IITB_Projects/cold_mailer_app/cold_mailing_list.csv
```

### Update Code (After git push)
```bash
cd ~/IITB_Projects/cold_mailer_app
git pull origin main
docker build -t coldmailer .
docker restart coldmailer
```

### Stop Container
```bash
docker stop coldmailer
```

### Start Container (After Stopping)
```bash
docker start coldmailer
```

### Restart Container
```bash
docker restart coldmailer
```

---

## Common Issues & Solutions

### Issue 1: ".env file not found"

**Problem:** App can't find .env file

**Solution:** Mount the .env file as a volume in Docker command:
```bash
docker run -d --name coldmailer --restart unless-stopped \
  -v $(pwd)/.env:/app/.env \        # ← Make sure this line is there
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer
```

The `-v` flag **mounts** the actual .env file into the container.

---

### Issue 2: "unable to open database file"

**Problem:** Permission denied when creating/writing database

**Solutions:**

**Option A: Create empty database with correct permissions**
```bash
# Stop container
docker stop coldmailer
docker rm coldmailer

# Remove old database (if exists)
rm -rf ~/IITB_Projects/cold_mailer_app/coldmailer.db

# Create as file (not directory)
touch ~/IITB_Projects/cold_mailer_app/coldmailer.db

# Give permissions
chmod 666 ~/IITB_Projects/cold_mailer_app/coldmailer.db

# Run container again
cd ~/IITB_Projects/cold_mailer_app
docker run -d --name coldmailer --restart unless-stopped \
  -v $(pwd)/.env:/app/.env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer
```

**Option B: Check if coldmailer.db is a directory (not a file)**
```bash
ls -la ~/IITB_Projects/cold_mailer_app/coldmailer.db

# If it shows "d" at start (drwx...), it's a directory - remove it:
rm -rf ~/IITB_Projects/cold_mailer_app/coldmailer.db

# Create as file:
touch ~/IITB_Projects/cold_mailer_app/coldmailer.db
chmod 666 ~/IITB_Projects/cold_mailer_app/coldmailer.db

# Restart container
docker restart coldmailer
```

---

### Issue 3: "python3: command not found"

**Problem:** Docker image doesn't have python3 in PATH

**Solution:** Update Dockerfile CMD to use correct Python path

Edit `Dockerfile`:
```dockerfile
# Change this:
CMD ["python", "main.py"]

# To this:
CMD ["python3", "main.py"]
```

Then rebuild:
```bash
cd ~/IITB_Projects/cold_mailer_app
docker build -t coldmailer .
docker stop coldmailer
docker rm coldmailer
docker run -d --name coldmailer --restart unless-stopped \
  -v $(pwd)/.env:/app/.env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer
```

---

### Issue 4: "EOFError: EOF when reading a line"

**Problem:** App expects interactive input but running in background

**Solution:** The container should auto-select option 3 (polling loop). Make sure your Dockerfile CMD is:
```dockerfile
CMD ["bash", "-c", "echo 3 | python3 main.py"]
```

This automatically selects polling loop without needing manual input.

---

### Issue 5: Directory/File Permission Errors

**Problem:** `rm: cannot remove: Is a directory` or permission denied

**Solution:**
```bash
# Fix directory permissions
sudo chown -R ubuntu:ubuntu ~/IITB_Projects/cold_mailer_app/
chmod -R 755 ~/IITB_Projects/cold_mailer_app/

# Verify
ls -la ~/IITB_Projects/cold_mailer_app/
# Should show: drwxr-xr-x ... ubuntu ubuntu
```

---

## Cost Breakdown

```
AWS Free Tier (12 months):
- EC2 t2.micro: $0
- Storage: $0
- Data transfer: $0
- TOTAL: $0

After 12 months:
- EC2 t2.micro: ~$3-5/month
- Storage: ~$0.10/month
- Data transfer: ~$0.50/month
- TOTAL: ~$4-6/month
```

---

## Quick Reference Sheet

| Task | Command |
|------|---------|
| Check status | `docker ps` |
| View logs | `docker logs -f coldmailer` |
| Stop | `docker stop coldmailer` |
| Start | `docker start coldmailer` |
| Restart | `docker restart coldmailer` |
| View database | `docker exec coldmailer sqlite3 coldmailer.db "SELECT..."` |
| Upload CSV | `scp -i key.pem file.csv ubuntu@IP:~/IITB_Projects/cold_mailer_app/` |
| SSH in | `ssh -i key.pem ubuntu@IP` |

---

## Notes

- **Always run from directory:** `cd ~/IITB_Projects/cold_mailer_app/`
- **Always use `$(pwd)`:** This expands to the current directory path
- **Container auto-restarts:** If it crashes, Docker automatically restarts it
- **Database persists:** coldmailer.db volume mount keeps data even if container stops
- **Logs are helpful:** Check `docker logs coldmailer` when things go wrong

---

## Useful Links

- AWS Console: https://console.aws.amazon.com
- EC2 Dashboard: https://console.aws.amazon.com/ec2
- Your Instance IP: Check EC2 Dashboard under "Public IPv4 address"
- GitHub: Push code there, then `git pull` on AWS to deploy
