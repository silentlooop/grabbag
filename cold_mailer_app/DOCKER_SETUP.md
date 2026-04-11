# Docker Setup Guide for coldmailer

This guide walks you through running coldmailer using Docker. Docker packages your application and all dependencies into a container, ensuring consistency across different machines.

---

## Table of Contents

1. [What is Docker?](#what-is-docker)
2. [Prerequisites](#prerequisites)
3. [Quick Start](#quick-start)
4. [Docker Compose (Recommended)](#docker-compose-recommended)
5. [Building & Running](#building--running)
6. [Common Commands](#common-commands)
7. [Troubleshooting](#troubleshooting)
8. [AWS Deployment with Docker](#aws-deployment-with-docker)

---

## What is Docker?

**Docker = Containerization Tool** (think of it as packaging your app + all dependencies into a portable box)

### Simple Analogy

```
Traditional Installation:
  - Python 3.12 on your Mac
  - Python 3.11 on AWS
  - Python 3.10 on colleague's machine
  → Different versions = "works on my machine but not yours"

Docker:
  - App + Python + all libraries = sealed container
  - Same container on Mac, AWS, colleague's machine
  → Always works exactly the same
```

### Why Use Docker?

| Benefit | Why It Matters |
|---------|---|
| **Consistency** | Works the same on your Mac, AWS, Linux, anywhere |
| **No Installation Hassle** | Don't need Python, pip, dependencies installed locally |
| **Easy AWS Deployment** | Push image to AWS, run it anywhere |
| **Isolation** | Container doesn't interfere with your other projects |
| **Version Control** | Dockerfile becomes part of your code repo |

---

## Prerequisites

### Install Docker

**macOS:**
1. Download [Docker Desktop for Mac](https://www.docker.com/products/docker-desktop)
2. Install and open Docker Desktop
3. Verify installation:
```bash
docker --version
docker run hello-world
```

**Linux (Ubuntu):**
```bash
sudo apt update
sudo apt install docker.io -y
sudo usermod -aG docker $USER
docker --version
```

**Windows:**
1. Download [Docker Desktop for Windows](https://www.docker.com/products/docker-desktop)
2. Install and enable WSL 2
3. Verify: `docker --version`

---

## Quick Start

### 1. Clone the Repository

```bash
git clone <repository_url>
cd cold_mailer_app
```

### 2. Create Configuration Files

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your credentials
nano .env  # or use your editor
```

### 3. Add Required Files

- Place your `resume.pdf` in the project root
- Create/edit `cold_mailing_list.csv` with your leads

### 4. Run with Docker Compose (Easiest)

```bash
docker-compose up
```

That's it! The app is now running inside a container.

**To stop:** `docker-compose down`

**To run in background:** `docker-compose up -d`

---

## Docker Compose (Recommended)

Docker Compose is the easiest way to run coldmailer. A `docker-compose.yml` file is already provided.

### What's in docker-compose.yml?

```yaml
version: '3.8'
services:
  coldmailer:
    build: .                           # Build from Dockerfile
    container_name: coldmailer         # Container name
    env_file: .env                     # Load environment variables
    volumes:                           # Mount files from host to container
      - ./resume.pdf:/app/resume.pdf
      - ./cold_mailing_list.csv:/app/cold_mailing_list.csv
      - ./coldmailer.db:/app/coldmailer.db
    stdin_open: true                   # Keep interactive
    tty: true                          # Enable terminal
    restart: unless-stopped            # Auto-restart if crashes
```

### Using Docker Compose

```bash
# Build and start
docker-compose up

# Start in background
docker-compose up -d

# Stop
docker-compose down

# View logs
docker-compose logs -f

# Run command inside container
docker-compose exec coldmailer python main.py
```

---

## Building & Running

### Method 1: Using Docker Compose (Recommended)

```bash
# Build and run
docker-compose up

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

### Method 2: Manual Docker Commands

#### Build the Image

```bash
docker build -t coldmailer .
```

This creates a Docker image named `coldmailer` using the Dockerfile.

#### Run the Container

**Interactive mode** (see output in terminal):

```bash
docker run -it --env-file .env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer
```

**Background mode** (detached):

```bash
docker run -d --name coldmailer --restart unless-stopped \
  --env-file .env \
  -v $(pwd)/resume.pdf:/app/resume.pdf \
  -v $(pwd)/cold_mailing_list.csv:/app/cold_mailing_list.csv \
  -v $(pwd)/coldmailer.db:/app/coldmailer.db \
  coldmailer
```

#### View Logs

```bash
# View logs
docker logs coldmailer

# Follow logs in real-time
docker logs -f coldmailer

# Last 50 lines
docker logs --tail 50 coldmailer
```

#### Stop Container

```bash
# Stop gracefully
docker stop coldmailer

# Stop immediately
docker kill coldmailer

# Remove container
docker rm coldmailer
```

---

## Common Commands

### Image Management

```bash
# List images
docker images

# Remove image
docker rmi coldmailer

# Rebuild after code changes
docker build -t coldmailer . --no-cache
```

### Container Management

```bash
# List running containers
docker ps

# List all containers (including stopped)
docker ps -a

# View container details
docker inspect coldmailer

# Get container IP
docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' coldmailer
```

### Inside the Container

```bash
# Run command inside running container
docker exec -it coldmailer python main.py

# Open shell inside container
docker exec -it coldmailer /bin/bash

# View database
docker exec -it coldmailer sqlite3 coldmailer.db "SELECT * FROM leads;"

# View all leads
docker exec -it coldmailer sqlite3 coldmailer.db "SELECT name, email, status FROM leads;"
```

### Debugging

```bash
# Full logs with timestamps
docker logs --timestamps coldmailer

# Last 100 lines
docker logs --tail 100 coldmailer

# Follow logs with timestamps
docker logs -f --timestamps coldmailer

# Check resource usage
docker stats coldmailer
```

---

## Troubleshooting

### Issue: "docker: command not found"

**Problem:** Docker is not installed or not in PATH

**Solution:**
1. Install Docker Desktop (macOS/Windows) or `sudo apt install docker.io` (Linux)
2. Restart terminal or add Docker to PATH
3. Verify: `docker --version`

---

### Issue: "Permission denied" when running docker commands

**Problem:** User is not in docker group

**Solution (Linux only):**
```bash
sudo usermod -aG docker $USER
newgrp docker
docker ps  # Test
```

---

### Issue: Container exits immediately

**Problem:** Check logs for errors

**Solution:**
```bash
# View error logs
docker logs coldmailer

# Common issues:
# - Missing .env file
# - Missing resume.pdf
# - Missing cold_mailing_list.csv
# - Invalid environment variables
```

---

### Issue: "Volume bind mount permission denied"

**Problem:** Docker can't access files on host

**Solution:**
```bash
# Ensure files exist
ls -la resume.pdf cold_mailing_list.csv .env

# Check file permissions
chmod 644 resume.pdf cold_mailing_list.csv .env

# Try again
docker-compose up
```

---

### Issue: "Address already in use"

**Problem:** Container name or port already in use

**Solution:**
```bash
# Stop existing container
docker stop coldmailer
docker rm coldmailer

# Or use different name
docker run -d --name coldmailer2 ...
```

---

### Issue: Database locked errors

**Problem:** Multiple containers accessing same database

**Solution:**
```bash
# Ensure only one container is running
docker ps

# Stop other containers
docker stop <container_id>

# Restart
docker-compose down
docker-compose up
```

---

### Issue: Changes to code not reflected

**Problem:** Container is running old image

**Solution:**
```bash
# Rebuild the image
docker build -t coldmailer . --no-cache

# Stop old container
docker-compose down

# Start with new image
docker-compose up
```

---

## AWS Deployment with Docker

### Option 1: EC2 with Docker

#### Setup EC2 Instance

1. Launch Ubuntu 22.04 LTS t2.micro instance (free tier)
2. Get the public IP address

#### Connect and Install Docker

```bash
# SSH into instance
ssh -i key.pem ubuntu@YOUR_IP

# Install Docker
sudo apt update
sudo apt install docker.io docker-compose -y
sudo usermod -aG docker ubuntu

# Log out and back in for group changes
exit
ssh -i key.pem ubuntu@YOUR_IP
```

#### Deploy coldmailer

```bash
# Clone repo
git clone <repository_url>
cd cold_mailer_app

# Create .env
cp .env.example .env
nano .env  # Edit with your credentials

# Upload resume and CSV (from your Mac)
# scp -i key.pem resume.pdf ubuntu@YOUR_IP:~/cold_mailer_app/
# scp -i key.pem cold_mailing_list.csv ubuntu@YOUR_IP:~/cold_mailer_app/

# Start container in background
docker-compose up -d

# Check logs
docker logs -f coldmailer
```

#### Manage on EC2

```bash
# View logs
docker logs -f coldmailer

# View database
docker exec -it coldmailer sqlite3 coldmailer.db "SELECT name, email, status FROM leads;"

# Restart
docker-compose restart

# Stop
docker-compose down
```

---

### Option 2: AWS ECR + ECS (Advanced)

This requires pushing your Docker image to AWS Elastic Container Registry.

#### Push to ECR

1. Create ECR repository in AWS
2. Follow AWS instructions to push image:

```bash
# Login to AWS ECR
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com

# Tag image
docker tag coldmailer:latest \
  YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/coldmailer:latest

# Push
docker push YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/coldmailer:latest
```

#### Deploy via ECS

1. Create ECS cluster
2. Create task definition pointing to your ECR image
3. Create service to run tasks
4. AWS handles container orchestration

**Advantages:**
- Fully managed scaling
- Built-in monitoring
- High availability

**Cost:** ~$10-20/month

---

### Option 3: AWS App Runner (Easiest for Docker)

AWS App Runner simplifies Docker deployment.

1. Connect your GitHub repo
2. App Runner builds from Dockerfile
3. Auto-deploys on push
4. Automatic scaling

**Cost:** ~$7/month (includes 1M requests)

---

## Performance Tips

### Optimize Docker Image Size

```dockerfile
# Current Dockerfile uses slim base image (~150MB)
FROM python:3.12-slim

# For even smaller, use alpine (~100MB)
FROM python:3.12-alpine
# But alpine may need additional build tools for some packages
```

### Multi-stage Build (Advanced)

```dockerfile
# Stage 1: Build
FROM python:3.12-slim as builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --user -r requirements.txt

# Stage 2: Runtime (smaller)
FROM python:3.12-slim
WORKDIR /app
COPY --from=builder /root/.local /root/.local
COPY . .
ENV PATH=/root/.local/bin:$PATH
CMD ["python", "main.py"]
```

---

## Best Practices

1. **Always use .env for secrets** - don't hardcode in Dockerfile
2. **Use volumes for data persistence** - databases, logs, configs
3. **Set restart policy** - `restart: unless-stopped` for production
4. **Monitor logs** - regularly check `docker logs`
5. **Keep Dockerfile simple** - one responsibility per layer
6. **Version your images** - tag with version: `coldmailer:v1.0`

---

## Summary

| Task | Command |
|------|---------|
| Start | `docker-compose up` |
| Start in background | `docker-compose up -d` |
| Stop | `docker-compose down` |
| View logs | `docker-compose logs -f` |
| Inside container | `docker exec -it coldmailer bash` |
| View database | `docker exec coldmailer sqlite3 coldmailer.db "SELECT..."` |
| Rebuild | `docker build -t coldmailer .` |

---

## Next Steps

1. Install Docker
2. Run `docker-compose up`
3. Access the app as usual
4. Deploy to AWS EC2/ECS/App Runner when ready

Good luck! 🚀
