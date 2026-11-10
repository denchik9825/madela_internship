import json
import logging
from aiogram import Bot
from app.service.services import publish_message
from app.errors import TransientTelegramError

log = logging.getLogger(__name__)

ROUTING_KEYS = (
    "order.completed",
    "payment.succeeded",
    "payment.failed",
    "order.cancelled",
)

async def on_notifications_events(message, bot:Bot):
    async with message.process(requeue=True):
        rk = message.routing_key or ""
        try:
            body = json.loads(message.body.decode())
        except json.decoder.JSONDecodeError:
            log.warning("Плохое тело запроса по rk: %s", rk)
            return
        if not isinstance(body, dict):
            log.warning("Ожидался объект по rk=%s, получено %r", rk, type(body).__name__)
            return
        if rk not in ROUTING_KEYS:
            log.warning(
                "Unsupported routing key: %s",
                rk,
            )
            return
        try:
            await publish_message(
                rk,
                body,
                bot,
            )
        except TransientTelegramError:
            log.warning(
                "Transient Telegram error for %s, message requeued",
                rk,
            )
            raise
        except Exception:
            log.exception(
                "Failed to process %s, message requeued",
                rk,
            )
            raise