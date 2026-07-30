#!/bin/bash
# Crypto Pulse 2026 — Automated Let's Encrypt Certificate Renewal
# ─────────────────────────────────────────────────────────────────
# Location: ./deploy/certbot_renew.sh
# Schedule: crontab (twice daily, 04:30 and 16:30)
#
# This script runs inside the project root directory. It renews
# certificates if they expire within 30 days, then hot-reloads the
# frontend nginx without dropping connections.

set -e

PROJECT_DIR="/home/giftmpho/crypto pulse 2026"

cd "$PROJECT_DIR"

# Renew certificates if due (silent, no output unless error)
docker compose run --rm certbot renew --quiet

# Hot-reload nginx — zero downtime, active connections preserved
docker compose exec -T frontend nginx -s reload
