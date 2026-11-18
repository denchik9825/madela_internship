#!/usr/bin/env bash
set -euo pipefail

SSH_HOST="${SSH_HOST:?задай SSH_HOST}"
SSH_USER="${SSH_USER:-deploy}"
SSH_PORT="${SSH_PORT:-22}"
SSH_KEY="${SSH_KEY:-}"
LOCAL_PORT="${LOCAL_PORT:-15432}"
REMOTE_HOST="${REMOTE_HOST:-127.0.0.1}"
REMOTE_PORT="${REMOTE_PORT:-5432}"

if ! command -v ssh >/dev/null 2>&1; then
  echo "ssh не установлен" >&2
  exit 1
fi

if (exec 3<>"/dev/tcp/127.0.0.1/$LOCAL_PORT") 2>/dev/null; then
  echo "порт $LOCAL_PORT уже занят" >&2
  exit 1
fi

ssh_args=(
  -N
  -L "${LOCAL_PORT}:${REMOTE_HOST}:${REMOTE_PORT}"
  -p "$SSH_PORT"
  -o ExitOnForwardFailure=yes
  -o ServerAliveInterval=30
  -o ServerAliveCountMax=3
  -o StrictHostKeyChecking=accept-new
)

if [ -n "$SSH_KEY" ]; then
  ssh_args+=(-i "$SSH_KEY")
fi

echo "туннель: 127.0.0.1:${LOCAL_PORT} -> ${REMOTE_HOST}:${REMOTE_PORT} через ${SSH_USER}@${SSH_HOST}:${SSH_PORT}"
echo "подключение: psql -h 127.0.0.1 -p ${LOCAL_PORT} -U <user> -d <db>"
echo "остановка: Ctrl+C"

exec ssh "${ssh_args[@]}" "${SSH_USER}@${SSH_HOST}"
