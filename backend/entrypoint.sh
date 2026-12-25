#!/bin/sh
set -eu
alembic upgrade head
python -m app.cli bootstrap
python -m app.cli seed
# One worker on purpose: this is a personal instance. exec so uvicorn receives SIGTERM.
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-127.0.0.1}"
