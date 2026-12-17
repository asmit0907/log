# Deploying LoginGuardian

LoginGuardian is a Docker-first application.  
Pick the platform that suits you — all options produce the same result: a password-protected HTTPS dashboard reachable from any browser.

---

## Table of contents

1. [Before you start (all platforms)](#1-before-you-start-all-platforms)
2. [Option A — Render (easiest, free tier)](#option-a--render-easiest-free-tier)
3. [Option B — Railway](#option-b--railway)
4. [Option C — Fly.io](#option-c--flyio)
5. [Option D — Any Linux VPS (DigitalOcean, Linode, Hetzner, AWS EC2…)](#option-d--any-linux-vps)
6. [After deployment (all platforms)](#6-after-deployment-all-platforms)
7. [Updating the app](#7-updating-the-app)

---

## 1. Before you start (all platforms)

### Push to GitHub first

Every platform deploys from a Git repository.

```bash
# From the project folder on your Windows machine:
git init
git add .
git commit -m "initial commit"

# Create a new repo at github.com, then:
git remote add origin https://github.com/YOUR_USERNAME/loginguardian.git
git push -u origin main
```

> **Important:** `.env` is already in `.gitignore`.  
> Never commit passwords. You will set them as secret environment variables on the platform.

### Choose strong passwords

Run this locally to generate passwords — copy the output, you will need it in Step 2:

```bash
python scripts/setup.py
```

---

## Option A — Render (easiest, free tier)

Render gives you automatic HTTPS, a persistent disk, and a free tier.

### Step 1 — Create account

Go to **[render.com](https://render.com)** → Sign up (free).

### Step 2 — New Web Service

1. Click **New → Web Service**
2. Connect your GitHub account and select the `loginguardian` repository
3. Render detects `render.yaml` automatically — click **Apply**

### Step 3 — Set secret environment variables

In the Render dashboard → your service → **Environment** tab, add:

| Key | Value |
|-----|-------|
| `LG_ADMIN_PASSWORD` | (the admin password from `setup.py`) |
| `LG_USER_PASSWORD` | (the user password from `setup.py`) |
| `LG_ALLOWED_HOSTS` | `loginguardian.onrender.com` ← your Render subdomain |

### Step 4 — Deploy

Click **Save Changes** → Render builds the Docker image and deploys.  
Your app will be live at `https://loginguardian.onrender.com` (or your custom domain).

> **Free tier note:** The free tier spins the app down after 15 minutes of inactivity.  
> Upgrade to the Starter plan ($7/month) for always-on hosting.

---

## Option B — Railway

Railway gives you a persistent volume and generous free credits.

### Step 1 — Install Railway CLI

```bash
# macOS / Linux:
curl -fsSL https://railway.app/install.sh | sh

# Windows (PowerShell):
iwr https://railway.app/install.ps1 | iex
```

### Step 2 — Log in and create project

```bash
railway login
railway init           # select "Empty Project"
railway link           # link to the project you just created
```

### Step 3 — Add a volume

In the Railway dashboard → your project → **New → Volume** → mount path `/data`.

### Step 4 — Set environment variables

```bash
railway variables set \
  LG_ADMIN_PASSWORD="your-strong-password" \
  LG_USER_PASSWORD="another-strong-password" \
  LG_ALLOWED_HOSTS="loginguardian.up.railway.app" \
  LG_COOKIE_SECURE="true" \
  LG_BEHIND_PROXY="true" \
  LG_HOST="0.0.0.0" \
  LG_DB_PATH="/data/loginguardian.db"
```

### Step 5 — Deploy

```bash
railway up
```

Railway reads `railway.toml` and builds from the Dockerfile.  
Your app will be live at the domain shown in the dashboard.

---

## Option C — Fly.io

Fly.io runs containers globally with built-in HTTPS and persistent volumes.

### Step 1 — Install flyctl

```bash
# macOS / Linux:
curl -L https://fly.io/install.sh | sh

# Windows (PowerShell):
iwr https://fly.io/install.ps1 -useb | iex
```

### Step 2 — Log in

```bash
fly auth login
```

### Step 3 — Edit fly.toml

Open [`fly.toml`](fly.toml) and change:
- `app = "loginguardian"` → a globally unique name, e.g. `loginguardian-gautam`
- `primary_region = "iad"` → your nearest region (run `fly platform regions` to list them)

### Step 4 — Create the app and volume

```bash
fly apps create loginguardian-gautam
fly volumes create lg_data --region iad --size 1
```

### Step 5 — Set secrets

```bash
fly secrets set \
  LG_ADMIN_PASSWORD="your-strong-password" \
  LG_USER_PASSWORD="another-strong-password" \
  LG_ALLOWED_HOSTS="loginguardian-gautam.fly.dev"
```

### Step 6 — Deploy

```bash
fly deploy
```

Your app will be live at `https://loginguardian-gautam.fly.dev`.

---

## Option D — Any Linux VPS

This sets up Docker + nginx + free HTTPS (Let's Encrypt) on any Ubuntu/Debian server.

### Prerequisites

- A VPS running Ubuntu 22.04 or 24.04
- A domain name pointed at your server's IP (e.g. `loginguardian.example.com` → A record)
- SSH access as root or a sudo user

### Step 1 — Install Docker and nginx

```bash
# Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # log out and back in after this

# nginx + Certbot
sudo apt update
sudo apt install -y nginx certbot python3-certbot-nginx
```

### Step 2 — Copy the project to the server

```bash
# On your Windows machine:
git clone https://github.com/YOUR_USERNAME/loginguardian.git
scp -r loginguardian user@your-server-ip:/opt/loginguardian

# Or on the server directly:
git clone https://github.com/YOUR_USERNAME/loginguardian.git /opt/loginguardian
```

### Step 3 — Create .env on the server

```bash
cd /opt/loginguardian
python3 scripts/setup.py     # generates .env with random passwords
# Edit .env to set:
nano .env
```

Set these values in `.env`:

```
LG_ADMIN_PASSWORD=<strong-password>
LG_USER_PASSWORD=<strong-password>
LG_ALLOWED_HOSTS=loginguardian.example.com
LG_COOKIE_SECURE=true
LG_BEHIND_PROXY=true
LG_HOST=0.0.0.0
LG_DB_PATH=/data/loginguardian.db
```

### Step 4 — Start the app with Docker Compose

```bash
cd /opt/loginguardian
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build --wait
```

Verify it's running:

```bash
curl http://127.0.0.1:8000/healthz
# Should return: {"status":"ok","version":"1.1.0"}
```

### Step 5 — Configure nginx

```bash
# Copy the nginx config
sudo cp deploy/nginx.conf /etc/nginx/sites-available/loginguardian

# Edit it — replace yourdomain.com with your actual domain
sudo nano /etc/nginx/sites-available/loginguardian

# Enable the site
sudo ln -s /etc/nginx/sites-available/loginguardian /etc/nginx/sites-enabled/
sudo nginx -t          # test config — must say "syntax is ok"
sudo systemctl reload nginx
```

### Step 6 — Get a free HTTPS certificate

```bash
sudo certbot --nginx -d loginguardian.example.com
# Follow the prompts — choose to redirect HTTP → HTTPS
```

Certbot automatically renews certificates. Test renewal:

```bash
sudo certbot renew --dry-run
```

### Step 7 — Auto-start on reboot

```bash
sudo cp /opt/loginguardian/deploy/loginguardian.service /etc/systemd/system/
sudo sed -i 's|/opt/loginguardian|/opt/loginguardian|' /etc/systemd/system/loginguardian.service
sudo systemctl daemon-reload
sudo systemctl enable loginguardian
sudo systemctl start loginguardian
```

---

## 6. After deployment (all platforms)

### Open the dashboard

Go to your URL (e.g. `https://loginguardian.onrender.com`) and sign in with:

- **Username:** `admin`  
- **Password:** the `LG_ADMIN_PASSWORD` you set

### Create additional users (optional)

```bash
# On a VPS, run inside the container:
docker compose exec loginguardian python scripts/create_user.py bob --role user

# On Render/Railway/Fly.io, use the platform's shell/console feature,
# or set LG_USER_USERNAME / LG_USER_PASSWORD env vars for a second built-in account.
```

### Reset a password

```bash
docker compose exec loginguardian python scripts/reset_password.py admin
```

---

## 7. Updating the app

```bash
git pull origin main

# VPS:
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build --wait

# Railway:
railway up

# Fly.io:
fly deploy

# Render / Railway via GitHub:
# Push to main — the platform redeploys automatically.
```

---

## Environment variable reference

| Variable | Default | Description |
|----------|---------|-------------|
| `LG_ADMIN_PASSWORD` | _(empty — required)_ | Admin account password |
| `LG_USER_PASSWORD` | _(empty)_ | Built-in demo user password |
| `LG_ADMIN_USERNAME` | `admin` | Admin username |
| `LG_USER_USERNAME` | `alice` | Demo user username |
| `LG_HOST` | `127.0.0.1` | Bind address (`0.0.0.0` in Docker) |
| `LG_PORT` | `8000` | Listen port |
| `LG_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated trusted hostnames |
| `LG_COOKIE_SECURE` | `false` | **Set `true` on HTTPS** |
| `LG_BEHIND_PROXY` | `false` | **Set `true` on managed platforms / behind nginx** |
| `LG_DB_PATH` | `loginguardian.db` | SQLite database path |
| `LG_SESSION_MINUTES` | `60` | Session lifetime |
| `LG_FAILURE_WINDOW_MINUTES` | `15` | Window for failure counting |
| `LG_THROTTLE_ACCOUNT_IP` | `10` | Max failures per account+IP before block |
| `LG_THROTTLE_IP` | `30` | Max failures per IP before block |
| `LG_DEMO_ENABLED` | `true` | Set `false` to remove demo scenarios |
