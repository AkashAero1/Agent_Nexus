#!/bin/sh
# Container entrypoint: seed the demo, then serve API + UI on $PORT.
set -e

if [ -z "$GOOGLE_API_KEY" ]; then
  echo "WARNING: GOOGLE_API_KEY is not set; the agent cannot answer until it is." >&2
fi

# Secrets nobody needs to know in a demo: random per start unless provided.
# (A new JWT secret just signs visitors in again; demo mode does that automatically.)
export JWT_SECRET="${JWT_SECRET:-$(python -c 'import secrets; print(secrets.token_hex(32))')}"
export DEMO_PASSWORD="${DEMO_PASSWORD:-$(python -c 'import secrets; print(secrets.token_urlsafe(18))')}"

python -m scripts.seed

exec uvicorn backend.app.main:app \
  --host 0.0.0.0 --port "${PORT:-7860}" \
  --proxy-headers --forwarded-allow-ips='*'
