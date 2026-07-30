# Crypto Pulse 2026 — Production SSL Deployment Guide

> Native HTTPS/WSS termination on an isolated Ubuntu VPS using Docker, Nginx, and
> Let's Encrypt. Designed for the exact architecture of this project: FastAPI backend,
> Astro frontend (nginx-proxied), MQTT broker, Ollama LLM engine, and Hummingbot
> micro-arbitrage engine — all behind a single Nginx SSL gateway.

---

## Table of Contents

1.  [Architecture Overview](#1-architecture-overview)
2.  [Prerequisites](#2-prerequisites)
3.  [File: `deploy/nginx.ssl.conf`](#3-file-deploynginxsslconf)
4.  [docker-compose.yml Changes](#4-docker-composeyml-changes)
5.  [Deployment Sequence](#5-deployment-sequence)
    - [Phase 1 — Bootstrap the Certificate](#phase-1--bootstrap-the-certificate)
    - [Phase 2 — Activate SSL](#phase-2--activate-ssl)
    - [Phase 3 — Zero-Downtime Automated Renewal](#phase-3--zero-downtime-automated-renewal)
6.  [Verification](#6-verification)
7.  [Rollback](#7-rollback)
8.  [Security Hardening Notes](#8-security-hardening-notes)

---

## 1. Architecture Overview

```
                         Internet
                            |
                     +------+------+
                     |  Port 443   |
                     |  Port 80    |
                     +------+------+
                            |
                    +-------+--------+
                    |  Frontend      |
                    |  (nginx)       |
                    |  SSL endpoint  |
                    +-------+--------+
                            |
          +-----------------+------------------+
          |                 |                  |
     +----+----+      +----+----+        +----+-----+
     |  API     |      | Mosquitto |      |  Ollama   |
     | FastAPI  |      |  MQTT     |      |  LLM      |
     +----+-----+      +----+-----+      +----+------+
          |                 |                  |
     +----+-----+      +----+-----+      +----+------+
     | Hummingbot |     |  Agent    |     |  Certbot   |
     | Execution  |     |  Swarm    |     |  (ephemeral)|
     +-----------+      +----------+      +-----------+
```

**SSL termination happens at the Frontend nginx container.** All internal
services (API, Mosquitto, Ollama) remain on Docker internal networks —
they never expose ports to the public internet. Only ports `80` and `443`
are open on the host.

| Component | Public | Internal | Protocol |
|---|---|---|---|
| Frontend (nginx) | `80` / `443` | — | HTTPS / WSS |
| API (FastAPI) | — | `8000` | HTTP / WS |
| Mosquitto (MQTT) | — | `1883` | MQTT |
| Ollama | — | `11434` | HTTP |
| Agent | — | N/A | N/A |
| Hummingbot | — | N/A | N/A |

---

## 2. Prerequisites

- A **registered domain** (e.g., `mydomain.com`) with DNS pointing to your
  VPS public IP (`A` record).
- An **isolated Ubuntu VPS** with Docker and Docker Compose installed.
- Ports **80** and **443** open in the VPS firewall (no other ports
  publicly exposed).
- Your existing `.env` file, `docker-compose.yml`, and project code on
  the VPS.
- Email address for Let's Encrypt registration (used for expiry
  notifications).

---

## 3. File: `deploy/nginx.ssl.conf`

This is the production Nginx config that replaces the development
`frontend/nginx.conf` at deploy time (via a Docker volume mount). It has
two server blocks:

- **Port 80**: serves ACME challenge tokens for Certbot, then redirects
  everything else to HTTPS.
- **Port 443**: terminates SSL, proxies API traffic, upgrades WebSocket
  connections to WSS, and serves static Astro assets.

```nginx
# Location: ./deploy/nginx.ssl.conf
# Replace `yourdomain.com` with your actual domain everywhere.

# ── Phase 1: HTTP Port 80 — ACME Challenge & HTTPS Redirect ──
server {
    listen 80;
    server_name yourdomain.com;

    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }

    location / {
        return 301 https://$host$request_uri;
    }
}

# ── Phase 2: HTTPS Port 443 — Secure Content & Reverse Proxy ──
server {
    listen 443 ssl;
    server_name yourdomain.com;

    ssl_certificate     /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 1h;

    # API Reverse Proxy — injects the shared API key for write endpoints
    location /api/ {
        proxy_pass http://api:8000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-API-Key "${API_SECRET_KEY}";
    }

    # Health check (internal, no auth needed)
    location /health {
        proxy_pass http://api:8000/health;
        proxy_set_header Host $host;
    }

    # WebSocket Stream — upgraded to WSS over port 443
    location /api/v1/stream {
        proxy_pass http://api:8000;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "Upgrade";

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 86400s;
        proxy_send_timeout 86400s;
    }

    # Static Astro Frontend (compiled build)
    location / {
        root /usr/share/nginx/html;
        try_files $uri $uri/ /index.html;
    }

    # Asset hashing — long cache for fingerprinted assets
    location /_astro/ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

### Why `envsubst` is safe here

The `Dockerfile.frontend` CMD runs:

```bash
envsubst '${API_SECRET_KEY}' < /etc/nginx/conf.d/default.conf > /tmp/default.conf
```

Only `${API_SECRET_KEY}` gets substituted — nginx variables like
`$host`, `$scheme`, `$remote_addr`, `$request_uri`, `$http_upgrade`,
and `$uri` are left entirely intact.

---

## 4. docker-compose.yml Changes

Three additions to your existing `docker-compose.yml`:

### 4a. Frontend — expose port 443 + mount certbot volumes

```yaml
frontend:
  build:
    context: .
    dockerfile: Dockerfile.frontend
  container_name: crypto-pulse-frontend
  ports:
    - "80:80"
    - "443:443"                     # <── ADD
  volumes:
    - ./deploy/nginx.ssl.conf:/etc/nginx/conf.d/default.conf:ro  # <── ADD
    - ./certbot/www:/var/www/certbot:ro                           # <── ADD
    - ./certbot/conf:/etc/letsencrypt:ro                          # <── ADD
```

### 4b. Certbot service (new block)

```yaml
certbot:
  image: certbot/certbot:latest
  container_name: crypto-pulse-certbot
  volumes:
    - ./certbot/www:/var/www/certbot:rw
    - ./certbot/conf:/etc/letsencrypt:rw
  networks:
    - frontend-net
  restart: unless-stopped
```

That's it. No config changes needed for the API, Agent, Ollama, Mosquitto,
or Hummingbot — they stay on their internal networks as before.

---

## 5. Deployment Sequence

### Phase 1 — Bootstrap the Certificate

Before any certificate exists, Nginx must not reference the `.pem` files
or it will crash on boot. The `deploy/nginx.ssl.conf` file has both the
port-80 and port-443 blocks. For bootstrap, you temporarily need only the
port-80 block active.

**Step 1 — Prepare the bootstrap config**

Comment out the entire `server { listen 443 ssl; ... }` block in
`deploy/nginx.ssl.conf` (lines starting at `# ── PHASE 2`). Only the
port-80 ACME challenge handler should remain.

The bootstrap state looks like:

```nginx
server {
    listen 80;
    server_name yourdomain.com;
    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }
    location / {
        return 301 https://$host$request_uri;
    }
}

# server { ... 443 block ... }  ← commented out for bootstrap
```

**Step 2 — Create certbot directories**

```bash
mkdir -p ./certbot/www ./certbot/conf
```

**Step 3 — Boot the stack**

Only the frontend and its dependencies need to be running:

```bash
docker compose up -d --build frontend api
```

Verify port 80 is reachable:

```bash
curl -I http://yourdomain.com
# Expected: 301 Moved Permanently (redirect to HTTPS, which will fail —
#           that's expected — we only need ACME challenge routing)
```

**Step 4 — Run Certbot**

```bash
docker compose run --rm certbot certonly \
  --webroot \
  --webroot-path=/var/www/certbot \
  --email your-email@example.com \
  --agree-tos \
  --no-eff-email \
  -d yourdomain.com
```

On success, certificates land in:

```
./certbot/conf/live/yourdomain.com/
├── cert.pem
├── chain.pem
├── fullchain.pem   ← referenced in nginx.ssl.conf
└── privkey.pem     ← referenced in nginx.ssl.conf
```

> `--no-eff-email` opts out of the EFF newsletter. Remove it if you
> want to receive updates.

Certificates are valid for **90 days**.

---

### Phase 2 — Activate SSL

**Step 5 — Restore the full nginx config**

Uncomment the port-443 server block in `deploy/nginx.ssl.conf` so both
blocks are active. The file is already mounted into the container, so
the new config will take effect on container restart.

**Step 6 — Rebuild and restart everything**

```bash
docker compose down
docker compose up -d --build
```

All six containers boot: frontend (now on `443`), api, agent, ollama,
mosquitto, hummingbot.

**Step 7 — Verify HTTPS**

```bash
curl -I https://yourdomain.com
# Expected: 200 OK with SSL certificate chain
```

---

### Phase 3 — Zero-Downtime Automated Renewal

Certificates expire every 90 days. The renewal script hot-reloads nginx
without dropping active connections.

**File:** `deploy/certbot_renew.sh`

```bash
#!/bin/bash
set -e
PROJECT_DIR="/home/giftmpho/crypto pulse 2026"
cd "$PROJECT_DIR"
docker compose run --rm certbot renew --quiet
docker compose exec -T frontend nginx -s reload
```

Make it executable:

```bash
chmod +x deploy/certbot_renew.sh
```

**Cron entry** (`crontab -e`):

```
30 4,16 * * * /bin/bash /home/giftmpho/crypto\ pulse\ 2026/deploy/certbot_renew.sh >> /var/log/certbot-cron.log 2>&1
```

Twice daily is standard for Let's Encrypt renewal checks. Certbot only
contacts the server if expiration is within 30 days, so most runs are
instant local checks.

---

## 6. Verification

### HTTPS

```bash
curl -I https://yourdomain.com
# Look for: HTTP/2 200

curl -v https://yourdomain.com 2>&1 | grep "SSL certificate verify ok"
# Expected: SSL certificate verify ok
```

### Certificate details

```bash
openssl s_client -connect yourdomain.com:443 -servername yourdomain.com \
  </dev/null 2>/dev/null | openssl x509 -noout -dates

# Output example:
# notBefore=Jul 30 00:00:00 2026 GMT
# notAfter=Oct 28 00:00:00 2026 GMT
```

### WSS (WebSocket Secure)

```bash
docker run --rm -it jmalloc/echo-client --host wss://yourdomain.com/api/v1/stream
# Connection should succeed without certificate errors
```

### Automatic HTTP→HTTPS redirect

```bash
curl -I http://yourdomain.com 2>&1 | grep Location
# Expected: Location: https://yourdomain.com/
```

### Renewal script dry-run

```bash
docker compose run --rm certbot renew --dry-run
```

This contacts Let's Encrypt staging and verifies the entire renewal
pipeline works, without modifying your live certificates.

### Logs

```bash
docker compose logs -f frontend | grep -E "GET|301|443"
docker compose logs certbot
```

---

## 7. Rollback

If SSL causes issues, revert to the HTTP-only development config:

```bash
docker compose down
```

Then in `docker-compose.yml`:
1. Remove the `./deploy/nginx.ssl.conf` volume mount from frontend
2. Remove port `443:443`
3. Remove the `certbot` service block entirely

Then rebuild:

```bash
docker compose up -d --build
```

The project returns to its original HTTP-only state. No data is lost;
the `./certbot/` directory can be cleaned up later or left for future
use.

---

## 8. Security Hardening Notes

| Measure | Status |
|---|---|
| TLS 1.2 / 1.3 only | Configured in `nginx.ssl.conf` |
| Strong ciphers (`HIGH:!aNULL:!MD5`) | Configured |
| SSL session cache (10m, 1h TTL) | Configured |
| HSTS (`Strict-Transport-Security`) | Optional — uncomment in nginx if desired |
| HTTP→HTTPS redirect (301) | Configured |
| CAA DNS record | Recommended — prevents rogue CA issuance |
| Automatic renewal | Cron job configured |
| Monitor expiry | Check `/certbot/logs/letsencrypt.log` |
| Firewall (only 80/443 open) | Configure at VPS level |

### Optional: HSTS

Add to the port-443 server block to tell browsers to always use HTTPS:

```nginx
add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload" always;
```

> ⚠ Only enable HSTS after verifying SSL works perfectly — it's
> irreversible for the `max-age` duration.

---

## Quick Reference

```bash
# Bootstrap (first time only)
mkdir -p certbot/www certbot/conf
# Comment out 443 block in deploy/nginx.ssl.conf
docker compose up -d --build frontend api
docker compose run --rm certbot certonly --webroot \
  --webroot-path=/var/www/certbot \
  --email admin@yourdomain.com \
  --agree-tos --no-eff-email \
  -d yourdomain.com
# Uncomment 443 block in deploy/nginx.ssl.conf
docker compose up -d --build

# Renew (cron or manual)
docker compose run --rm certbot renew
docker compose exec frontend nginx -s reload

# Rollback
docker compose down
# Remove SSL volumes and ports from docker-compose.yml
docker compose up -d --build
```

---

> **Next step after SSL**: move the `.env` `API_SECRET_KEY` to Docker
> secrets or a vault solution for production-grade secret management.
