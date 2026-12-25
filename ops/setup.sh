#!/usr/bin/env bash
# Creates .env with fresh secrets. Changes nothing else and never overwrites an existing .env.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -e .env ] && { echo ".env already exists, left as is."; exit 0; }
origin=${1:?usage: ops/setup.sh https://academy.example.com you@example.com [port]}
email=${2:?second argument: admin e-mail}
port=${3:-8088}
[[ $origin =~ ^https?://[^/]+$ ]] || { echo "origin must look like https://academy.example.com, without a trailing slash" >&2; exit 1; }
if command -v ss >/dev/null && ss -Hltn "sport = :$port" | grep -q .; then echo "port $port is already in use, pass another one" >&2; exit 1; fi
s() { python3 -c 'import secrets; print(secrets.token_hex(32))' 2>/dev/null || openssl rand -hex 32; }
sock=/var/run/docker.sock
pw=$(s | cut -c1-24)
umask 077
sed -e "s|^PUBLIC_ORIGIN=.*|PUBLIC_ORIGIN=$origin|" -e "s|^ADMIN_EMAIL=.*|ADMIN_EMAIL=$email|" -e "s|^ACADEMY_PORT=.*|ACADEMY_PORT=$port|" \
    -e "s|^COOKIE_SECURE=.*|COOKIE_SECURE=$([[ $origin == https* ]] && echo true || echo false)|" \
    -e "s|^ADMIN_PASSWORD=.*|ADMIN_PASSWORD=$pw|" -e "s|^DB_PASSWORD=.*|DB_PASSWORD=$(s)|" -e "s|^SECRET_KEY=.*|SECRET_KEY=$(s)|" \
    -e "s|^LAB_RUNNER_TOKEN=.*|LAB_RUNNER_TOKEN=$(s)|" -e "s|^LAB_TICKET_KEY=.*|LAB_TICKET_KEY=$(s)|" \
    -e "s|^LAB_DOCKER_GID=.*|LAB_DOCKER_GID=$(stat -c %g $sock 2>/dev/null || echo 999)|" .env.example > .env
mkdir -p backups && chmod 700 backups
echo "Wrote .env. First login: $email / $pw   (change it in Settings, then empty ADMIN_PASSWORD in .env)"
