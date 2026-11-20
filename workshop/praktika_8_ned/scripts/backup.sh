#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_DIR="${COMPOSE_DIR:-$SCRIPT_DIR/../../praktika_7_ned}"
COMPOSE_FILE="${COMPOSE_FILE:-$COMPOSE_DIR/docker-compose.yml}"
BACKUP_DIR="${BACKUP_DIR:-$SCRIPT_DIR/../backups}"
POSTGRES_SERVICE="${POSTGRES_SERVICE:-postgres}"
POSTGRES_USER="${POSTGRES_USER:-app}"
POSTGRES_DB="${POSTGRES_DB:-shop}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"

if [ ! -f "$COMPOSE_FILE" ]; then
  echo "не найден compose-файл: $COMPOSE_FILE" >&2
  exit 1
fi

COMPOSE_FILE="$(cd "$(dirname "$COMPOSE_FILE")" && pwd)/$(basename "$COMPOSE_FILE")"

mkdir -p "$BACKUP_DIR"
BACKUP_DIR="$(cd "$BACKUP_DIR" && pwd)"

timestamp="$(date +%Y%m%d-%H%M%S)"
backup_file="$BACKUP_DIR/${POSTGRES_DB}_${timestamp}.dump"
trap 'rm -f "$backup_file"' ERR

echo "бэкап базы $POSTGRES_DB из $POSTGRES_SERVICE"
docker compose -f "$COMPOSE_FILE" exec -T "$POSTGRES_SERVICE" \
  pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom \
  > "$backup_file"

if [ "$(head -c 5 "$backup_file")" != "PGDMP" ]; then
  echo "pg_dump вернул некорректный файл" >&2
  exit 1
fi

sha256sum "$backup_file" > "$backup_file.sha256"
find "$BACKUP_DIR" -name "${POSTGRES_DB}_*.dump*" -mtime +"$RETENTION_DAYS" -delete

echo "готово: $backup_file ($(du -h "$backup_file" | cut -f1))"
echo "восстановление: docker compose -f $COMPOSE_FILE exec -T $POSTGRES_SERVICE pg_restore -U $POSTGRES_USER -d $POSTGRES_DB --clean --if-exists < $backup_file"
