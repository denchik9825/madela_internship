import json
import logging
import os
from typing import Any, Literal

from redis.exceptions import RedisError

from app.redis_client import redis

log = logging.getLogger("inventory.idempotency")

TTL_DONE = int(os.getenv("IDEMPOTENCY_TTL", 24 * 60 * 60))   # 24 часа
TTL_LOCK = int(os.getenv("IDEMPOTENCY_LOCK_TTL", 120))       # на время обработки
PREFIX = os.getenv("IDEMPOTENCY_PREFIX", "idem:inv:")

State = Literal["owner", "replay", "busy", "off"]


def _rkey(kind: str, key: str) -> str:
    return f"{PREFIX}{kind}:{key}"


async def begin(kind: str, key: str | None) -> tuple[State, dict[str, Any] | None]:
    """Занять ключ или вернуть сохранённый ранее ответ."""
    if not key:
        return "off", None

    rkey = _rkey(kind, key)
    lock = json.dumps({"state": "in_progress"})

    try:
        if await redis.set(rkey, lock, nx=True, ex=TTL_LOCK):
            return "owner", None

        raw = await redis.get(rkey)
        if raw is None:
            if await redis.set(rkey, lock, nx=True, ex=TTL_LOCK):
                return "owner", None
            return "busy", None
    except RedisError:
        log.exception("Redis недоступен — обрабатываем без идемпотентности")
        return "off", None

    try:
        record = json.loads(raw)
    except json.JSONDecodeError:
        log.warning("Повреждённая запись по ключу %s — перехватываем", rkey)
        try:
            await redis.set(rkey, lock, ex=TTL_LOCK)
        except RedisError:
            return "off", None
        return "owner", None

    if record.get("state") == "done":
        return "replay", record.get("response")

    return "busy", None


async def finish(kind: str, key: str | None, response: dict[str, Any]) -> None:
    """Сохранить итоговый ответ операции на 24 часа."""
    if not key:
        return

    try:
        await redis.set(
            _rkey(kind, key),
            json.dumps({"state": "done", "response": response}, default=str),
            ex=TTL_DONE,
        )
    except RedisError:
        log.exception("Не удалось сохранить идемпотентный ответ")


async def abort(kind: str, key: str | None) -> None:
    """Снять лок, чтобы сообщение можно было обработать повторно."""
    if not key:
        return

    try:
        await redis.delete(_rkey(kind, key))
    except RedisError:
        log.exception("Не удалось освободить идемпотентный ключ")
