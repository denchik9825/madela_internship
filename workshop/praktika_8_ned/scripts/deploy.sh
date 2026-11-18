#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_DIR="${COMPOSE_DIR:-$SCRIPT_DIR/../../praktika_7_ned}"
COMPOSE_FILE="${COMPOSE_FILE:-$COMPOSE_DIR/docker-compose.yml}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8000/health}"
HEALTH_TIMEOUT="${HEALTH_TIMEOUT:-120}"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker не установлен" >&2
  exit 1
fi

if [ ! -f "$COMPOSE_FILE" ]; then
  echo "не найден compose-файл: $COMPOSE_FILE" >&2
  exit 1
fi

COMPOSE_FILE="$(cd "$(dirname "$COMPOSE_FILE")" && pwd)/$(basename "$COMPOSE_FILE")"

echo "деплой: $COMPOSE_FILE"
docker compose -f "$COMPOSE_FILE" up -d --build --remove-orphans

echo "ждём $HEALTH_URL (до ${HEALTH_TIMEOUT}с)"
deadline=$((SECONDS + HEALTH_TIMEOUT))
until curl -fsS "$HEALTH_URL" >/dev/null 2>&1; do
  if [ "$SECONDS" -ge "$deadline" ]; then
    echo "сервис не ответил за ${HEALTH_TIMEOUT}с" >&2
    docker compose -f "$COMPOSE_FILE" ps
    docker compose -f "$COMPOSE_FILE" logs --tail=50
    exit 1
  fi
  sleep 2
done

docker compose -f "$COMPOSE_FILE" ps
echo "деплой завершён: $(curl -fsS "$HEALTH_URL")"
